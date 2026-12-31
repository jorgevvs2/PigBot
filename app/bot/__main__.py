import asyncio
import logging
import sys

from aiogram import Bot
from aiogram.exceptions import TelegramUnauthorizedError
from aiogram.utils.token import TokenValidationError
from sqlalchemy import create_engine

from app.bot.drafts import DraftStore
from app.bot.handlers import build_dispatcher
from app.config import Settings
from app.parsing.interpreter import Interpreter
from app.parsing.ollama import OllamaClient
from app.parsing.receipt import ReceiptReader
from app.voice.transcriber import Transcriber, TranscriptionUnavailable

logger = logging.getLogger("app.bot")


async def run(settings: Settings) -> None:
    if settings.telegram_bot_token is None:
        raise ValueError("Defina TELEGRAM_BOT_TOKEN no .env com o token do @BotFather.")
    if not settings.telegram_allowed_user_ids:
        logger.warning(
            "TELEGRAM_ALLOWED_USER_IDS está vazio: ninguém será atendido. Envie uma mensagem "
            "ao bot, copie o id que aparecer aqui para o .env e reinicie."
        )
    interpreter = drafts = receipts = None
    if settings.llm_model:
        if settings.database_url is None:
            raise ValueError("Defina DATABASE_URL no .env. O bot salva os gastos no banco.")
        drafts = DraftStore(
            create_engine(settings.database_url.get_secret_value(), pool_pre_ping=True)
        )
        client = OllamaClient(
            settings.llm_base_url, settings.llm_model, idle_minutes=settings.idle_minutes
        )
        interpreter = Interpreter(client)
        receipts = ReceiptReader(client)
    else:
        logger.warning("LLM_MODEL está vazio: o bot responde, mas não interpreta gastos.")
    transcriber = None
    if interpreter and settings.whisper_model:
        transcriber = Transcriber(
            settings.whisper_model,
            settings.whisper_model_dir,
            device=settings.whisper_device,
            idle_seconds=settings.idle_minutes * 60,
        )
    async with Bot(settings.telegram_bot_token.get_secret_value()) as bot:
        # Telegram refuses polling while a webhook is registered.
        await bot.delete_webhook(drop_pending_updates=False)
        dispatcher = build_dispatcher(
            settings.telegram_allowed_user_ids, interpreter, drafts, transcriber, receipts
        )
        # In the background: text messages do not wait for it.
        loading = asyncio.create_task(load_voice(transcriber)) if transcriber else None
        await dispatcher.start_polling(bot)
        if loading:
            await loading


async def load_voice(transcriber: Transcriber) -> None:
    try:
        await asyncio.to_thread(transcriber.load)
        logger.info("Transcrição de áudio pronta.")
    except TranscriptionUnavailable as error:
        logger.error("Transcrição indisponível: %s. Tento de novo no próximo áudio.", error)


def main() -> int:
    # Its INFO messages include the signed addresses of the model download.
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    try:
        asyncio.run(run(Settings()))
    except TokenValidationError:
        print("TELEGRAM_BOT_TOKEN não tem o formato de um token do Telegram.", file=sys.stderr)
        return 1
    except TelegramUnauthorizedError:
        print("O Telegram recusou o TELEGRAM_BOT_TOKEN. Confira no @BotFather.", file=sys.stderr)
        return 1
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
