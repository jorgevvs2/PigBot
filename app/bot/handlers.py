import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher, F
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message, Update
from aiogram.utils.chat_action import ChatActionSender
from aiohttp import ClientError
from sqlalchemy.exc import SQLAlchemyError

from app.bot import keyboards
from app.bot.drafts import (
    CardNotConfigured,
    DraftIncomplete,
    DraftNotFound,
    DraftStore,
    Preview,
    draft_id,
)
from app.bot.keyboards import Action, DraftButton
from app.bot.replies import (
    ASK_CATEGORY,
    ASK_PAYMENT,
    CANCELLED_REPLY,
    CARD_NOTICE,
    DATABASE_NOTICE,
    DATABASE_REPLY,
    ERROR_REPLIES,
    GONE_NOTICE,
    HELP_REPLY,
    INCOMPLETE_NOTICE,
    MAX_VOICE_SECONDS,
    SAVED_PREFIX,
    START_REPLY,
    TEXT_REPLY,
    UNAVAILABLE_REPLY,
    UNSUPPORTED_REPLY,
    UNSUPPORTED_WITH_VOICE_REPLY,
    VOICE_FAILED_REPLY,
    VOICE_OFF_REPLY,
    VOICE_SILENT_REPLY,
    VOICE_TOO_LONG_REPLY,
    heard,
    heard_in,
    summary,
)
from app.domain.enums import Category, PaymentMethod
from app.parsing.interpreter import Interpreter
from app.parsing.ollama import LLMUnavailable
from app.parsing.schema import ParsingError
from app.voice.transcriber import Transcriber, TranscriptionUnavailable

logger = logging.getLogger(__name__)

TIMEZONE = ZoneInfo("America/Sao_Paulo")

type Screen = tuple[str, InlineKeyboardMarkup | None]


def build_dispatcher(
    allowed_user_ids: frozenset[int],
    interpreter: Interpreter | None = None,
    drafts: DraftStore | None = None,
    transcriber: Transcriber | None = None,
) -> Dispatcher:
    """Without an interpreter and a place for the drafts, the bot only acknowledges messages."""
    dispatcher = Dispatcher()
    ready = interpreter is not None and drafts is not None

    # Runs before every handler, so new handlers are protected by default.
    # Other update types need the same check when they are added.
    @dispatcher.message.outer_middleware()
    @dispatcher.callback_query.outer_middleware()
    async def only_allowed_users(
        handler: Callable[[Any, dict[str, Any]], Awaitable[Any]],
        event: Message | CallbackQuery,
        data: dict[str, Any],
    ) -> Any:
        message = event.message if isinstance(event, CallbackQuery) else event
        if message is None or message.chat.type != ChatType.PRIVATE or event.from_user is None:
            return None
        if event.from_user.id not in allowed_user_ids:
            # Only the id: the text of a stranger's message must not reach the log.
            logger.warning("Mensagem ignorada: id %s fora da allowlist.", event.from_user.id)
            return None
        return await handler(event, data)

    @dispatcher.message(CommandStart())
    async def start(message: Message) -> None:
        await message.answer(HELP_REPLY if ready else START_REPLY)

    async def understand(text: str, message: Message, update: Update) -> Screen:
        """Turns what the person wrote or said into a draft, or explains what went wrong."""
        assert interpreter is not None and drafts is not None
        today = message.date.astimezone(TIMEZONE).date()
        id = draft_id(update.update_id, message.chat.id, message.message_id)
        try:
            expense = await interpreter.interpret(text, today)
            # In private chats, the chat's id is the person's id.
            preview = await asyncio.to_thread(drafts.create, id, message.chat.id, expense)
        except ParsingError as error:
            return ERROR_REPLIES[error.reason], None
        except LLMUnavailable as error:
            logger.error("LLM indisponível: %s.", error)
            return UNAVAILABLE_REPLY, None
        except SQLAlchemyError as error:
            log_database_error(error)
            return DATABASE_REPLY, None
        return draft_screen(preview)

    @dispatcher.message(F.text)
    async def text(message: Message, bot: Bot, event_update: Update) -> None:
        if not ready:
            await message.answer(TEXT_REPLY)
            return
        async with ChatActionSender.typing(chat_id=message.chat.id, bot=bot):
            reply, keyboard = await understand(message.text or "", message, event_update)
        await message.answer(reply, reply_markup=keyboard)

    async def understand_voice(message: Message, bot: Bot, update: Update) -> Screen:
        assert transcriber is not None and message.voice is not None
        try:
            audio = await bot.download(message.voice)
            if audio is None:
                return VOICE_FAILED_REPLY, None
            transcript = await asyncio.to_thread(transcriber.transcribe, audio.read())
        except TranscriptionUnavailable as error:
            logger.error("Transcrição indisponível: %s.", error)
            return VOICE_FAILED_REPLY, None
        except (TelegramAPIError, ClientError, TimeoutError) as error:
            logger.error("Falha ao baixar o áudio: %s.", type(error).__name__)
            return VOICE_FAILED_REPLY, None
        if not transcript:
            return VOICE_SILENT_REPLY, None
        reply, keyboard = await understand(transcript, message, update)
        return heard(transcript) + reply, keyboard

    @dispatcher.message(F.voice)
    async def voice(message: Message, bot: Bot, event_update: Update) -> None:
        if not ready or transcriber is None:
            await message.answer(VOICE_OFF_REPLY)
            return
        if message.voice and message.voice.duration > MAX_VOICE_SECONDS:
            await message.answer(VOICE_TOO_LONG_REPLY)
            return
        async with ChatActionSender.typing(chat_id=message.chat.id, bot=bot):
            reply, keyboard = await understand_voice(message, bot, event_update)
        await message.answer(reply, reply_markup=keyboard)

    @dispatcher.message()
    async def unsupported(message: Message) -> None:
        has_voice = ready and transcriber is not None
        await message.answer(UNSUPPORTED_WITH_VOICE_REPLY if has_voice else UNSUPPORTED_REPLY)

    @dispatcher.callback_query(DraftButton.filter())
    async def tap(callback: CallbackQuery, callback_data: DraftButton, bot: Bot) -> None:
        if drafts is None or callback.message is None:
            await callback.answer(GONE_NOTICE)
            return
        try:
            reply, keyboard = await asyncio.to_thread(
                handle_tap, drafts, callback_data, callback.from_user.id
            )
        except (DraftNotFound, ValueError):
            await callback.answer(GONE_NOTICE, show_alert=True)
            return
        except CardNotConfigured:
            await callback.answer(CARD_NOTICE, show_alert=True)
            return
        except DraftIncomplete:
            await callback.answer(INCOMPLETE_NOTICE, show_alert=True)
            return
        except SQLAlchemyError as error:
            log_database_error(error)
            await callback.answer(DATABASE_NOTICE, show_alert=True)
            return
        await callback.answer()
        # Telegram does not send the text of messages that are too old.
        previous = callback.message.text if isinstance(callback.message, Message) else None
        try:
            await bot.edit_message_text(
                heard_in(previous) + reply,
                chat_id=callback.message.chat.id,
                message_id=callback.message.message_id,
                reply_markup=keyboard,
            )
        except TelegramBadRequest as error:
            # A repeated tap leads to the same screen, which Telegram refuses to redraw.
            if "message is not modified" not in error.message:
                raise

    @dispatcher.callback_query()
    async def unknown_button(callback: CallbackQuery) -> None:
        await callback.answer(GONE_NOTICE)

    return dispatcher


def handle_tap(drafts: DraftStore, button: DraftButton, user_id: int) -> Screen:
    """Does what the button asks and returns what the message must show next."""
    id = button.id
    match button.action:
        case Action.CONFIRM:
            return SAVED_PREFIX + summary(drafts.confirm(id, user_id)), None
        case Action.CANCEL:
            drafts.cancel(id, user_id)
            return CANCELLED_REPLY, None
        case Action.SET_CATEGORY:
            return draft_screen(drafts.set_category(id, user_id, Category(button.option or "")))
        case Action.SET_PAYMENT:
            return draft_screen(drafts.set_payment(id, user_id, PaymentMethod(button.option or "")))
    preview = drafts.get(id, user_id)
    match button.action:
        case Action.EDIT:
            return summary(preview), keyboards.edit_menu(id)
        case Action.PICK_CATEGORY:
            return summary(preview), keyboards.category_options(id, editing=True)
        case Action.PICK_PAYMENT:
            return summary(preview), keyboards.payment_options(id, editing=True)
        case _:
            return draft_screen(preview)


def draft_screen(preview: Preview) -> Screen:
    """Asks for what is missing, one thing at a time, and only then offers to confirm."""
    if preview.expense.category is None:
        options = keyboards.category_options(preview.id, editing=False)
        return f"{summary(preview)}\n\n{ASK_CATEGORY}", options
    if preview.expense.payment_method is None:
        options = keyboards.payment_options(preview.id, editing=False)
        return f"{summary(preview)}\n\n{ASK_PAYMENT}", options
    return summary(preview), keyboards.confirmation(preview.id)


def log_database_error(error: SQLAlchemyError) -> None:
    # Only the type: the error's text can include the expense.
    logger.error("Falha no banco: %s.", type(error).__name__)
