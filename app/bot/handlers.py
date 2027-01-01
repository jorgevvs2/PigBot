import asyncio
import logging
from collections.abc import Awaitable, Callable, Sequence
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher, F
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message, PhotoSize, Update
from aiogram.utils.chat_action import ChatActionSender
from aiohttp import ClientError
from sqlalchemy.exc import SQLAlchemyError

from app.bot import keyboards
from app.bot.drafts import (
    AlreadyRegistered,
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
    ASK_ITEM,
    ASK_PAYMENT,
    CANCELLED_REPLY,
    CARD_NOTICE,
    DATABASE_NOTICE,
    DATABASE_REPLY,
    ERROR_REPLIES,
    GONE_NOTICE,
    HELP_REPLY,
    IMAGE_FILE_REPLY,
    INCOMPLETE_NOTICE,
    MAX_VOICE_SECONDS,
    PDF_REPLY,
    PHOTO_FAILED_REPLY,
    RECEIPT_REPLIES,
    SAVED_PREFIX,
    START_REPLY,
    TEXT_REPLY,
    UNAVAILABLE_REPLY,
    UNSUPPORTED_REPLY,
    VOICE_FAILED_REPLY,
    VOICE_OFF_REPLY,
    VOICE_SILENT_REPLY,
    VOICE_TOO_LONG_REPLY,
    already_registered,
    ask_batch_category,
    ask_batch_payment,
    batch_summary,
    header_in,
    heard,
    item_label,
    left_out,
    receipt_header,
    summary,
    unsupported,
)
from app.domain.enums import RETIRED_CATEGORIES, Category, PaymentMethod, current_category
from app.parsing.interpreter import Interpreter
from app.parsing.ollama import LLMUnavailable
from app.parsing.receipt import ReceiptError, ReceiptReader, check_caption
from app.parsing.schema import ParsedBatch, ParsingError
from app.voice.transcriber import Transcriber, TranscriptionUnavailable

logger = logging.getLogger(__name__)

TIMEZONE = ZoneInfo("America/Sao_Paulo")
# Larger photos would take too much of what the model can read at once.
MAX_PHOTO_SIDE = 1280

type Screen = tuple[str, InlineKeyboardMarkup | None]


def build_dispatcher(
    allowed_user_ids: frozenset[int],
    interpreter: Interpreter | None = None,
    drafts: DraftStore | None = None,
    transcriber: Transcriber | None = None,
    receipts: ReceiptReader | None = None,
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

    async def understand(text: str, message: Message, update: Update) -> list[Screen]:
        """Turns what the person wrote or said into drafts, or explains what went wrong."""
        assert interpreter is not None and drafts is not None
        today = message.date.astimezone(TIMEZONE).date()
        id = draft_id(update.update_id, message.chat.id, message.message_id)
        try:
            parsed = await interpreter.interpret(text, today)
            # In private chats, the chat's id is the person's id.
            user_id = message.chat.id
            if not isinstance(parsed, ParsedBatch):
                return [draft_screen(await asyncio.to_thread(drafts.create, id, user_id, parsed))]
            screens: list[Screen] = []
            if parsed.items:
                previews = await asyncio.to_thread(drafts.create_batch, id, user_id, parsed.items)
                screens.append(batch_screen(id, previews))
            if parsed.failures:
                screens.append((left_out(parsed.failures), None))
            return screens
        except ParsingError as error:
            return [(ERROR_REPLIES[error.reason], None)]
        except LLMUnavailable as error:
            logger.error("LLM indisponível: %s.", error)
            return [(UNAVAILABLE_REPLY, None)]
        except SQLAlchemyError as error:
            log_database_error(error)
            return [(DATABASE_REPLY, None)]

    @dispatcher.message(F.text)
    async def text(message: Message, bot: Bot, event_update: Update) -> None:
        if not ready:
            await message.answer(TEXT_REPLY)
            return
        async with ChatActionSender.typing(chat_id=message.chat.id, bot=bot):
            screens = await understand(message.text or "", message, event_update)
        for reply, keyboard in screens:
            await message.answer(reply, reply_markup=keyboard)

    async def understand_voice(message: Message, bot: Bot, update: Update) -> list[Screen]:
        assert transcriber is not None and message.voice is not None
        try:
            audio = await bot.download(message.voice)
            if audio is None:
                return [(VOICE_FAILED_REPLY, None)]
            transcript = await asyncio.to_thread(transcriber.transcribe, audio.read())
        except TranscriptionUnavailable as error:
            logger.error("Transcrição indisponível: %s.", error)
            return [(VOICE_FAILED_REPLY, None)]
        except (TelegramAPIError, ClientError, TimeoutError) as error:
            logger.error("Falha ao baixar o áudio: %s.", type(error).__name__)
            return [(VOICE_FAILED_REPLY, None)]
        if not transcript:
            return [(VOICE_SILENT_REPLY, None)]
        (reply, keyboard), *others = await understand(transcript, message, update)
        return [(heard(transcript) + reply, keyboard), *others]

    @dispatcher.message(F.voice)
    async def voice(message: Message, bot: Bot, event_update: Update) -> None:
        if not ready or transcriber is None:
            await message.answer(VOICE_OFF_REPLY)
            return
        if message.voice and message.voice.duration > MAX_VOICE_SECONDS:
            await message.answer(VOICE_TOO_LONG_REPLY)
            return
        async with ChatActionSender.typing(chat_id=message.chat.id, bot=bot):
            screens = await understand_voice(message, bot, event_update)
        for reply, keyboard in screens:
            await message.answer(reply, reply_markup=keyboard)

    async def understand_receipt(message: Message, bot: Bot, update: Update) -> Screen:
        assert receipts is not None and drafts is not None and message.photo is not None
        try:
            check_caption(message.caption)
            image = await bot.download(best_photo(message.photo))
            if image is None:
                return PHOTO_FAILED_REPLY, None
            today = message.date.astimezone(TIMEZONE).date()
            receipt = await receipts.read(image.read(), message.caption, today)
            id = draft_id(update.update_id, message.chat.id, message.message_id)
            reply, keyboard = draft_screen(
                await asyncio.to_thread(
                    drafts.create, id, message.chat.id, receipt.expense, receipt.pix_id
                )
            )
            return receipt_header(receipt) + reply, keyboard
        except ReceiptError as error:
            return RECEIPT_REPLIES[error.reason], None
        except AlreadyRegistered as error:
            return already_registered(error), None
        except LLMUnavailable as error:
            logger.error("LLM indisponível: %s.", error)
            return UNAVAILABLE_REPLY, None
        except SQLAlchemyError as error:
            log_database_error(error)
            return DATABASE_REPLY, None
        except (TelegramAPIError, ClientError, TimeoutError) as error:
            logger.error("Falha ao baixar a imagem: %s.", type(error).__name__)
            return PHOTO_FAILED_REPLY, None

    @dispatcher.message(F.photo)
    async def photo(message: Message, bot: Bot, event_update: Update) -> None:
        if not ready or receipts is None:
            await message.answer(UNSUPPORTED_REPLY)
            return
        async with ChatActionSender.typing(chat_id=message.chat.id, bot=bot):
            reply, keyboard = await understand_receipt(message, bot, event_update)
        await message.answer(reply, reply_markup=keyboard)

    @dispatcher.message()
    async def anything_else(message: Message) -> None:
        mime_type = (message.document and message.document.mime_type) or ""
        if ready and receipts is not None and mime_type == "application/pdf":
            await message.answer(PDF_REPLY)
        elif ready and receipts is not None and mime_type.startswith("image/"):
            await message.answer(IMAGE_FILE_REPLY)
        else:
            has_voice, has_receipts = transcriber is not None, receipts is not None
            await message.answer(
                unsupported(voice=ready and has_voice, receipts=ready and has_receipts)
            )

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
        except AlreadyRegistered as error:
            await callback.answer(already_registered(error), show_alert=True)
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
                header_in(previous) + reply,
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


def best_photo(sizes: Sequence[PhotoSize]) -> PhotoSize:
    """The sharpest version that fits or, if none does, the smallest."""

    def side(size: PhotoSize) -> int:
        return max(size.width, size.height)

    fitting = [size for size in sizes if side(size) <= MAX_PHOTO_SIDE]
    return max(fitting, key=side) if fitting else min(sizes, key=side)


def handle_tap(drafts: DraftStore, button: DraftButton, user_id: int) -> Screen:
    """Does what the button asks and returns what the message must show next."""
    id = button.id
    match button.action:
        case Action.CONFIRM:
            return SAVED_PREFIX + summary(drafts.confirm(id, user_id)), None
        case Action.CANCEL:
            batch_id = drafts.get(id, user_id).batch_id
            drafts.cancel(id, user_id)
            return left_in_batch(drafts, batch_id, user_id)
        case Action.SET_CATEGORY:
            option = button.option or ""
            if option in RETIRED_CATEGORIES:  # A button sent before the categories changed.
                method = drafts.get(id, user_id).expense.payment_method
                option = current_category(option, method)
            category = Category(option)
            return screen_of(drafts, drafts.set_category(id, user_id, category), user_id)
        case Action.SET_PAYMENT:
            method = PaymentMethod(button.option or "")
            return screen_of(drafts, drafts.set_payment(id, user_id, method), user_id)
        case Action.CONFIRM_ALL:
            return SAVED_PREFIX + batch_summary(drafts.confirm_batch(id, user_id)), None
        case Action.CANCEL_ALL:
            drafts.cancel_batch(id, user_id)
            return CANCELLED_REPLY, None
        case Action.SET_PAYMENT_ALL:
            method = PaymentMethod(button.option or "")
            return batch_screen(id, drafts.set_batch_payment(id, user_id, method))
        case Action.BACK_TO_ALL:
            return batch_screen(id, drafts.get_batch(id, user_id))
        case Action.PICK_ITEM:
            previews = drafts.get_batch(id, user_id)
            labels = [(p.id, item_label(number, p)) for number, p in enumerate(previews, 1)]
            text = f"Entendi {batch_summary(previews)}\n\n{ASK_ITEM}"
            return text, keyboards.item_options(id, labels)
    preview = drafts.get(id, user_id)
    match button.action:
        case Action.EDIT:
            in_batch = preview.batch_id is not None
            return summary(preview), keyboards.edit_menu(id, in_batch=in_batch)
        case Action.PICK_CATEGORY:
            return summary(preview), keyboards.category_options(id, editing=True)
        case Action.PICK_PAYMENT:
            return summary(preview), keyboards.payment_options(id, editing=True)
        case _:
            return screen_of(drafts, preview, user_id)


def screen_of(drafts: DraftStore, preview: Preview, user_id: int) -> Screen:
    """The expense's own screen or, if its message had several, the one with all of them."""
    if preview.batch_id is None:
        return draft_screen(preview)
    return batch_screen(preview.batch_id, drafts.get_batch(preview.batch_id, user_id))


def left_in_batch(drafts: DraftStore, batch_id: UUID | None, user_id: int) -> Screen:
    if batch_id is None:
        return CANCELLED_REPLY, None
    try:
        return batch_screen(batch_id, drafts.get_batch(batch_id, user_id))
    except DraftNotFound:
        return CANCELLED_REPLY, None  # That was the last one.


def draft_screen(preview: Preview) -> Screen:
    """Asks for what is missing, one thing at a time, and only then offers to confirm."""
    if preview.expense.category is None:
        options = keyboards.category_options(preview.id, editing=False)
        return f"{summary(preview)}\n\n{ASK_CATEGORY}", options
    if preview.expense.payment_method is None:
        options = keyboards.payment_options(preview.id, editing=False)
        return f"{summary(preview)}\n\n{ASK_PAYMENT}", options
    return summary(preview), keyboards.confirmation(preview.id)


def batch_screen(batch_id: UUID, previews: Sequence[Preview]) -> Screen:
    """Like draft_screen. The payment is asked once for every expense without one."""
    text = f"Entendi {batch_summary(previews)}"
    for number, preview in enumerate(previews, 1):
        if preview.expense.category is None:
            options = keyboards.batch_category_options(preview.id, batch_id)
            return f"{text}\n\n{ask_batch_category(number, preview)}", options
    unpaid = [n for n, p in enumerate(previews, 1) if p.expense.payment_method is None]
    if unpaid:
        question = ask_batch_payment(unpaid, len(previews))
        return f"{text}\n\n{question}", keyboards.batch_payment_options(batch_id)
    return text, keyboards.batch_confirmation(batch_id, len(previews))


def log_database_error(error: SQLAlchemyError) -> None:
    # Only the type: the error's text can include the expense.
    logger.error("Falha no banco: %s.", type(error).__name__)
