import asyncio
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from aiogram import Bot, Dispatcher
from aiogram.client.session.base import BaseSession
from aiogram.exceptions import TelegramBadRequest, TelegramUnauthorizedError
from aiogram.methods import (
    AnswerCallbackQuery,
    DeleteWebhook,
    EditMessageText,
    GetFile,
    GetMe,
    SendChatAction,
    SendMessage,
)
from aiogram.types import (
    CallbackQuery,
    Chat,
    Document,
    File,
    Message,
    PhotoSize,
    Update,
    User,
    Voice,
)
from pydantic import SecretStr
from sqlalchemy import Engine, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.bot import __main__ as bot_main
from app.bot.drafts import (
    AlreadyRegistered,
    CardNotConfigured,
    DraftIncomplete,
    DraftNotFound,
    DraftStore,
    Preview,
    draft_id,
)
from app.bot.handlers import (
    START_REPLY,
    TEXT_REPLY,
    UNSUPPORTED_REPLY,
    best_photo,
    build_dispatcher,
)
from app.bot.keyboards import Action, DraftButton
from app.bot.replies import (
    CANCELLED_REPLY,
    ERROR_REPLIES,
    HELP_REPLY,
    UNAVAILABLE_REPLY,
    ask_batch_payment,
    money,
)
from app.config import Settings
from app.domain.enums import EXPENSE_CATEGORIES, PaymentMethod
from app.parsing.ollama import LLMUnavailable
from app.parsing.receipt import ParsedReceipt, ReceiptError, ReceiptReader, ReceiptReason
from app.parsing.schema import ParsedBatch, ParsedExpense, ParsingError, Reason
from app.persistence.models import Card, Entry, ExpenseDraft, Settlement
from app.voice.transcriber import TranscriptionUnavailable

ALLOWED_ID = 111
UNKNOWN_ID = 999
PHOTO = [PhotoSize(file_id="f", file_unique_id="u", width=1, height=1)]


class RecordingSession(BaseSession):
    """Keeps the calls the bot makes, without reaching Telegram."""

    def __init__(self) -> None:
        super().__init__()
        self.sent: list[Any] = []

    async def make_request(self, bot: Bot, method: Any, timeout: int | None = None) -> Any:
        self.sent.append(method)
        if isinstance(method, GetFile):
            return File(file_id="v", file_unique_id="v", file_path="voice.ogg")
        return True

    async def close(self) -> None:
        pass

    async def stream_content(self, *args: Any, **kwargs: Any) -> Any:
        yield b"audio"


async def deliver(
    user_id: int,
    *,
    allowed: frozenset[int] = frozenset({ALLOWED_ID}),
    chat: Chat | None = None,
    interpreter: Any = None,
    drafts: Any = None,
    transcriber: Any = None,
    receipts: Any = None,
    sent_at: datetime | None = None,
    **content: Any,
) -> list[Any]:
    session = RecordingSession()
    message = Message(
        message_id=1,
        date=sent_at or datetime.now(UTC),
        chat=chat or Chat(id=user_id, type="private"),
        from_user=User(id=user_id, is_bot=False, first_name="Ana"),
        **content,
    )
    bot = Bot("123456:test", session=session)
    await build_dispatcher(allowed, interpreter, drafts, transcriber, receipts).feed_update(
        bot, Update(update_id=1, message=message)
    )
    return session.sent


def assert_single_reply(sent: list[Any], text: str) -> None:
    assert len(sent) == 1
    assert isinstance(sent[0], SendMessage)
    assert sent[0].chat_id == ALLOWED_ID
    assert sent[0].text == text


async def test_allowed_user_text_gets_reply() -> None:
    assert_single_reply(await deliver(ALLOWED_ID, text="mercado 50"), TEXT_REPLY)


async def test_start_explains_status() -> None:
    assert_single_reply(await deliver(ALLOWED_ID, text="/start"), START_REPLY)


async def test_non_text_gets_unsupported_reply() -> None:
    assert_single_reply(await deliver(ALLOWED_ID, photo=PHOTO), UNSUPPORTED_REPLY)


@pytest.mark.parametrize("text", ["mercado 50", "/start"])
async def test_unknown_user_is_ignored(text: str, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("DEBUG")

    assert await deliver(UNKNOWN_ID, text=text) == []
    assert str(UNKNOWN_ID) in caplog.text
    assert text not in caplog.text


async def test_empty_allowlist_blocks_everyone() -> None:
    assert await deliver(ALLOWED_ID, allowed=frozenset(), text="oi") == []


async def test_group_message_is_ignored() -> None:
    group = Chat(id=-5, type="group", title="Casa")

    assert await deliver(ALLOWED_ID, chat=group, text="oi") == []


class FakeInterpreter:
    def __init__(self, result: ParsedExpense | ParsedBatch | Exception) -> None:
        self.result = result
        self.calls: list[tuple[str, date]] = []

    async def interpret(self, text: str, today: date) -> ParsedExpense | ParsedBatch:
        self.calls.append((text, today))
        await asyncio.sleep(0.1)  # Lets the typing indicator start.
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def expense(**changes: Any) -> ParsedExpense:
    return ParsedExpense(
        **{
            "description": "Tênis",
            "category": "Outras",
            "payment_method": "Nubank",
            "amount": Decimal("100"),
            "total_months": 3,
            "purchase_date": date(2026, 12, 29),
            "person": None,
            **changes,
        }
    )


class FakeDrafts:
    """One draft in memory. The real rules are tested in test_drafts.py."""

    def __init__(self, preview: Preview, error: Exception | None = None) -> None:
        self.preview = preview
        self.error = error
        self.calls: list[str] = []

    def _do(self, name: str) -> Preview:
        self.calls.append(name)
        if self.error:
            raise self.error
        return self.preview

    def create(
        self, id: UUID, user_id: int, expense: ParsedExpense, pix_id: str | None = None
    ) -> Preview:
        assert (id, user_id) == (DRAFT, ALLOWED_ID)
        return self._do("create")

    def get(self, id: UUID, user_id: int) -> Preview:
        assert (id, user_id) == (DRAFT, ALLOWED_ID)
        return self._do("get")

    def confirm(self, id: UUID, user_id: int) -> Preview:
        return self._do("confirm")

    def cancel(self, id: UUID, user_id: int) -> None:
        self._do("cancel")

    def _update(self, **changes: Any) -> Preview:
        expense = self.preview.expense.model_copy(update=changes)
        self.preview = Preview(DRAFT, expense, self.preview.due_on)
        return self._do("set")

    def set_category(self, id: UUID, user_id: int, category: Any) -> Preview:
        return self._update(category=category)

    def set_payment(self, id: UUID, user_id: int, method: PaymentMethod) -> Preview:
        return self._update(payment_method=method)


DRAFT = draft_id(1, ALLOWED_ID, 1)


def preview(due_on: date | None = date(2027, 1, 10), **changes: Any) -> Preview:
    return Preview(DRAFT, expense(**changes), due_on)


async def interpreted(result: ParsedExpense | Exception, **options: Any) -> list[str]:
    options.setdefault("drafts", FakeDrafts(preview()))
    sent = await deliver(ALLOWED_ID, text="gasto", interpreter=FakeInterpreter(result), **options)
    return [method.text for method in sent if isinstance(method, SendMessage)]


def buttons(method: Any) -> dict[str, str]:
    rows = method.reply_markup.inline_keyboard if method.reply_markup else []
    return {button.text: button.callback_data for row in rows for button in row}


async def ask(drafts: FakeDrafts) -> SendMessage:
    """The bot's answer to an understood expense."""
    sent = await deliver(
        ALLOWED_ID, text="gasto", interpreter=FakeInterpreter(expense()), drafts=drafts
    )
    [message] = [method for method in sent if isinstance(method, SendMessage)]
    return message


async def tap(
    data: str, drafts: Any, *, user_id: int = ALLOWED_ID, session: Any = None, text: str = "x"
) -> list[Any]:
    session = session or RecordingSession()
    person = User(id=user_id, is_bot=False, first_name="Ana")
    message = Message(
        message_id=2, date=datetime.now(UTC), chat=Chat(id=user_id, type="private"), text=text
    )
    callback = CallbackQuery(
        id="1", from_user=person, chat_instance="1", message=message, data=data
    )
    dispatcher = build_dispatcher(frozenset({ALLOWED_ID}), FakeInterpreter(expense()), drafts)
    bot = Bot("123456:test", session=session)
    await dispatcher.feed_update(bot, Update(update_id=2, callback_query=callback))
    return session.sent


def edited(sent: list[Any]) -> EditMessageText:
    [edit] = [method for method in sent if isinstance(method, EditMessageText)]
    return edit


def notice(sent: list[Any]) -> str | None:
    [answer] = [method for method in sent if isinstance(method, AnswerCallbackQuery)]
    return answer.text


async def test_shows_what_was_understood() -> None:
    message = await ask(FakeDrafts(preview()))

    assert message.text == (
        "Tênis\n"
        "3x de R$ 100,00 (total R$ 300,00)\n"
        "Categoria: Outras\n"
        "Pagamento: Nubank\n"
        "Compra: 29/12/2026\n"
        "1ª fatura: vence em 10/01/2027"
    )
    assert list(buttons(message)) == ["Confirmar", "Editar", "Cancelar"]


async def test_single_card_purchase_shows_the_due_date() -> None:
    message = await ask(FakeDrafts(preview(total_months=None)))

    assert message.text.endswith("Compra: 29/12/2026\nFatura: vence em 10/01/2027")


async def test_purchase_counted_on_the_same_day_shows_one_date() -> None:
    draft = preview(date(2026, 12, 29), payment_method="Pix", person="João")
    message = await ask(FakeDrafts(draft))

    assert message.text.endswith("Data: 29/12/2026\nDe quem é: João")


async def test_warns_about_a_card_without_dates() -> None:
    message = await ask(FakeDrafts(preview(None)))

    assert "Cadastre o fechamento e o vencimento do Nubank" in message.text
    assert "Confirmar" in buttons(message)


async def test_asks_for_the_missing_payment() -> None:
    drafts = FakeDrafts(preview(payment_method=None))
    message = await ask(drafts)

    assert message.text.endswith("Como foi pago?")
    assert list(buttons(message)) == [*PaymentMethod, "Cancelar"]

    edit = edited(await tap(buttons(message)["Pix"], drafts))
    assert "Pagamento: Pix" in edit.text
    assert "Confirmar" in buttons(edit)


async def test_asks_for_the_category_first() -> None:
    drafts = FakeDrafts(preview(category=None, payment_method=None))
    message = await ask(drafts)

    assert message.text.endswith("Qual é a categoria?")
    assert list(buttons(message)) == [*EXPENSE_CATEGORIES, "Cancelar"]

    edit = edited(await tap(buttons(message)["Pets"], drafts))
    assert "Categoria: Pets" in edit.text
    assert edit.text.endswith("Como foi pago?")


@pytest.mark.parametrize(
    ("old", "method", "new"),
    [("Gatas", None, "Pets"), ("Delivery", "Alelo", "Mercado"), ("Jogos", "Pix", "Lazer")],
)
async def test_old_category_button_still_works(old: str, method: str | None, new: str) -> None:
    drafts = FakeDrafts(preview(category=None, payment_method=method))
    data = DraftButton(action=Action.SET_CATEGORY, id=DRAFT, option=old).pack()

    edit = edited(await tap(data, drafts))

    assert f"Categoria: {new}" in edit.text


async def test_edit_changes_category_or_payment() -> None:
    drafts = FakeDrafts(preview())
    menu = edited(await tap(buttons(await ask(drafts))["Editar"], drafts))
    assert list(buttons(menu)) == ["Categoria", "Pagamento", "Voltar"]

    back = edited(await tap(buttons(menu)["Voltar"], drafts))
    assert list(buttons(back)) == ["Confirmar", "Editar", "Cancelar"]

    options = edited(await tap(buttons(menu)["Pagamento"], drafts))
    assert list(buttons(options)) == [*PaymentMethod, "Voltar"]
    assert "Pagamento: Alelo" in edited(await tap(buttons(options)["Alelo"], drafts)).text

    options = edited(await tap(buttons(menu)["Categoria"], drafts))
    assert list(buttons(options)) == [*EXPENSE_CATEGORIES, "Voltar"]


async def test_confirm_shows_the_result_without_buttons() -> None:
    drafts = FakeDrafts(preview())
    edit = edited(await tap(buttons(await ask(drafts))["Confirmar"], drafts))

    assert drafts.calls[-1] == "confirm"
    assert edit.text.startswith("✅ Salvo\nTênis\n")
    assert buttons(edit) == {}


async def test_cancel_shows_the_result_without_buttons() -> None:
    drafts = FakeDrafts(preview())
    edit = edited(await tap(buttons(await ask(drafts))["Cancelar"], drafts))

    assert drafts.calls[-1] == "cancel"
    assert edit.text == "Cancelado. Nada foi salvo."
    assert buttons(edit) == {}


@pytest.mark.parametrize(
    ("error", "text"),
    [
        (DraftNotFound(), "já foi respondido"),
        (CardNotConfigured(), "Cadastre"),
        (DraftIncomplete(), "Falta"),
        (OperationalError("x", {}, Exception()), "Tente de novo"),
    ],
)
async def test_failed_confirmation_only_shows_a_notice(error: Exception, text: str) -> None:
    drafts = FakeDrafts(preview())
    confirm = buttons(await ask(drafts))["Confirmar"]
    drafts.error = error
    sent = await tap(confirm, drafts)

    assert text in (notice(sent) or "")
    assert not any(isinstance(method, EditMessageText) for method in sent)


async def test_database_error_when_receiving_a_message() -> None:
    drafts = FakeDrafts(preview(), OperationalError("x", {}, Exception()))
    [text] = await interpreted(expense(), drafts=drafts)

    assert "não consegui guardar" in text


class FakeTranscriber:
    def __init__(self, result: str | Exception) -> None:
        self.result = result
        self.heard: list[bytes] = []

    def transcribe(self, audio: bytes) -> str:
        self.heard.append(audio)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


async def speak(transcriber: Any, *, duration: int = 5, **options: Any) -> list[Any]:
    voice = Voice(file_id="v", file_unique_id="v", duration=duration)
    options.setdefault("interpreter", FakeInterpreter(expense()))
    options.setdefault("drafts", FakeDrafts(preview()))
    user_id = options.pop("user_id", ALLOWED_ID)
    return await deliver(user_id, voice=voice, transcriber=transcriber, **options)


def answer(sent: list[Any]) -> SendMessage:
    [message] = [method for method in sent if isinstance(method, SendMessage)]
    return message


async def test_voice_shows_what_was_heard_and_understood() -> None:
    transcriber, interpreter = FakeTranscriber("Tênis 300 em 3 vezes."), FakeInterpreter(expense())
    message = answer(await speak(transcriber, interpreter=interpreter))

    assert message.text.startswith('🎤 Ouvi: "Tênis 300 em 3 vezes."\n\nTênis\n3x de R$ 100,00')
    assert list(buttons(message)) == ["Confirmar", "Editar", "Cancelar"]
    assert transcriber.heard == [b"audio"]
    assert interpreter.calls[0][0] == "Tênis 300 em 3 vezes."


async def test_voice_shows_what_was_heard_when_it_is_not_an_expense() -> None:
    interpreter = FakeInterpreter(ParsingError(Reason.AMOUNT))
    message = answer(await speak(FakeTranscriber("Fui ao mercado."), interpreter=interpreter))

    assert message.text == f'🎤 Ouvi: "Fui ao mercado."\n\n{ERROR_REPLIES[Reason.AMOUNT]}'


async def test_long_voice_is_not_downloaded() -> None:
    sent = await speak(FakeTranscriber("x"), duration=61)

    assert "até 60 segundos" in answer(sent).text
    assert not any(isinstance(method, GetFile) for method in sent)


@pytest.mark.parametrize(
    ("transcriber", "text"),
    [
        (None, "Ainda não entendo áudio"),
        (FakeTranscriber(""), "Não ouvi nada"),
        (FakeTranscriber(TranscriptionUnavailable("falha")), "Não consegui transcrever"),
    ],
)
async def test_voice_that_cannot_be_used(transcriber: Any, text: str) -> None:
    drafts = FakeDrafts(preview())

    assert text in answer(await speak(transcriber, drafts=drafts)).text
    assert drafts.calls == []


async def test_failed_download_is_explained() -> None:
    class Broken(FakeTranscriber):
        def transcribe(self, audio: bytes) -> str:
            raise AssertionError("must not be called")

    original = RecordingSession.make_request

    async def fail(self: Any, bot: Bot, method: Any, timeout: int | None = None) -> Any:
        if isinstance(method, GetFile):
            raise TelegramBadRequest(method=method, message="file is too big")
        return await original(self, bot, method, timeout)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(RecordingSession, "make_request", fail)
        assert "Não consegui transcrever" in answer(await speak(Broken(""))).text


async def test_unknown_user_voice_is_not_downloaded() -> None:
    transcriber = FakeTranscriber("x")

    assert await speak(transcriber, user_id=UNKNOWN_ID) == []
    assert transcriber.heard == []


async def test_voice_is_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("DEBUG")
    await speak(FakeTranscriber("segredo"))

    assert "segredo" not in caplog.text


async def test_buttons_keep_what_was_heard() -> None:
    drafts = FakeDrafts(preview())
    message = answer(await speak(FakeTranscriber("Tênis."), drafts=drafts))
    for label in ("Editar", "Confirmar", "Cancelar"):
        edit = edited(await tap(buttons(message)[label], drafts, text=message.text))
        assert edit.text.startswith('🎤 Ouvi: "Tênis."\n\n')
        assert edit.text.count("Ouvi") == 1


async def test_voice_and_tap_save_the_entry(engine: Engine, db: Session) -> None:
    store = DraftStore(engine)
    interpreter = FakeInterpreter(expense(payment_method="Pix"))
    message = answer(await speak(FakeTranscriber("x"), interpreter=interpreter, drafts=store))
    await tap(buttons(message)["Confirmar"], store)

    assert db.scalars(select(Entry)).one().description == "Tênis"


PIX_ID = "E1823612020261229143512345678901"
RECIPIENT = "Padaria Bom Trigo Ltda"


def pix_expense(**changes: Any) -> ParsedExpense:
    values = {
        "description": "almoço",
        "category": "Lazer",
        "payment_method": "Pix",
        "amount": Decimal("47.90"),
        "total_months": None,
    }
    return expense(**values | changes)


def pix_receipt(
    recipient: str | None = RECIPIENT, other_amounts: bool = False, **changes: Any
) -> ParsedReceipt:
    return ParsedReceipt(pix_expense(**changes), recipient, PIX_ID, other_amounts)


class FakeReceipts:
    def __init__(self, result: ParsedReceipt | Exception) -> None:
        self.result = result
        self.calls: list[tuple[bytes, str | None]] = []

    async def read(self, image: bytes, caption: str | None, today: date) -> ParsedReceipt:
        self.calls.append((image, caption))
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


async def show(result: ParsedReceipt | Exception, **options: Any) -> list[Any]:
    """Sends a photo to the bot, which reads this result in it."""
    if isinstance(result, ParsedReceipt):
        found = Preview(DRAFT, result.expense, result.expense.purchase_date)
        options.setdefault("drafts", FakeDrafts(found))
    options.setdefault("drafts", FakeDrafts(preview()))
    options.setdefault("receipts", FakeReceipts(result))
    options.setdefault("interpreter", FakeInterpreter(expense()))
    if "document" not in options:
        options.setdefault("photo", PHOTO)
    return await deliver(options.pop("user_id", ALLOWED_ID), **options)


def downloads(sent: list[Any]) -> list[Any]:
    return [method for method in sent if isinstance(method, GetFile)]


async def test_photo_shows_the_receipt() -> None:
    receipts = FakeReceipts(pix_receipt())
    message = answer(await show(pix_receipt(), receipts=receipts, caption="almoço"))

    assert message.text == (
        "🧾 Comprovante: para Padaria Bom Trigo Ltda\n\n"
        "almoço\nR$ 47,90\nCategoria: Lazer\nPagamento: Pix\nData: 29/12/2026"
    )
    assert list(buttons(message)) == ["Confirmar", "Editar", "Cancelar"]
    assert receipts.calls == [(b"audio", "almoço")]


async def test_photo_without_caption_asks_the_category() -> None:
    message = answer(await show(pix_receipt(category=None, description=RECIPIENT)))

    assert message.text.endswith("Qual é a categoria?")


async def test_unread_recipient_has_a_shorter_header() -> None:
    message = answer(await show(pix_receipt(recipient=None)))

    assert message.text.startswith("🧾 Comprovante de Pix\n\nalmoço")


async def test_receipt_header_survives_taps() -> None:
    result = pix_receipt(other_amounts=True)
    drafts = FakeDrafts(Preview(DRAFT, result.expense, result.expense.purchase_date))
    message = answer(await show(result, drafts=drafts))
    header = f"🧾 Comprovante: para {RECIPIENT}\n⚠️ Há mais de um valor na imagem. Confira.\n\n"
    assert message.text.startswith(header)

    for label in ("Editar", "Confirmar", "Cancelar"):
        edit = edited(await tap(buttons(message)[label], drafts, text=message.text))
        assert edit.text.startswith(header)
        assert edit.text.count("🧾") == edit.text.count("Confira") == 1


@pytest.mark.parametrize(
    ("reason", "text"),
    [
        (ReceiptReason.NOT_PIX, "Não reconheci um comprovante de Pix nesta imagem."),
        (ReceiptReason.RECEIVED, "Só registro Pix enviados. Para dinheiro recebido, use o site."),
        (
            ReceiptReason.SCHEDULED,
            "Este Pix está agendado. Envie o comprovante depois do pagamento.",
        ),
        (
            ReceiptReason.UNREADABLE,
            'Não li o valor e a data com segurança. Escreva o gasto, como "mercado 50 no pix".',
        ),
    ],
)
async def test_refused_receipts(reason: ReceiptReason, text: str) -> None:
    drafts = FakeDrafts(preview())

    assert answer(await show(ReceiptError(reason), drafts=drafts)).text == text
    assert drafts.calls == []


async def test_long_caption_is_not_downloaded() -> None:
    sent = await show(pix_receipt(), caption="a" * 201)

    assert answer(sent).text == "A legenda é longa demais. Use até 200 caracteres."
    assert downloads(sent) == []


def test_best_photo() -> None:
    def sizes(*sides: int) -> list[PhotoSize]:
        return [
            PhotoSize(file_id=str(side), file_unique_id=str(side), width=side // 2, height=side)
            for side in sides
        ]

    assert best_photo(sizes(320, 1280, 2560)).file_id == "1280"
    assert best_photo(sizes(320, 800)).file_id == "800"
    assert best_photo(sizes(2560, 1600)).file_id == "1600"


@pytest.mark.parametrize(
    ("mime_type", "text"),
    [
        ("application/pdf", "Ainda não leio PDF. Envie uma captura de tela do comprovante."),
        ("image/png", "Envie a imagem como foto, não como arquivo."),
        ("text/plain", "Por enquanto, só entendo texto e fotos de comprovantes de Pix."),
        (None, "Por enquanto, só entendo texto e fotos de comprovantes de Pix."),
    ],
)
async def test_files_are_not_read(mime_type: str | None, text: str) -> None:
    file = Document(file_id="d", file_unique_id="d", mime_type=mime_type)
    sent = await show(pix_receipt(), document=file)

    assert answer(sent).text == text
    assert downloads(sent) == []


async def test_photo_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    assert answer(await show(LLMUnavailable("x"))).text == UNAVAILABLE_REPLY

    broken = FakeDrafts(preview(), OperationalError("x", None, Exception()))
    assert "o banco não respondeu" in answer(await show(pix_receipt(), drafts=broken)).text

    original = RecordingSession.make_request

    async def fail(self: Any, bot: Bot, method: Any, timeout: int | None = None) -> Any:
        if isinstance(method, GetFile):
            raise TelegramBadRequest(method=method, message="x")
        return await original(self, bot, method, timeout)

    monkeypatch.setattr(RecordingSession, "make_request", fail)
    assert "Não consegui baixar a imagem" in answer(await show(pix_receipt())).text


async def test_registered_receipt() -> None:
    entry = Entry(
        description="a" * 200, amount=Decimal("47.90"), start_month=date(2026, 12, 1), day=29
    )
    drafts = FakeDrafts(preview(), AlreadyRegistered(entry))

    text = answer(await show(pix_receipt(), drafts=drafts)).text
    assert text == f"Este comprovante já foi registrado: {'a' * 39}…, R$ 47,90, em 29/12/2026."

    drafts.error = None
    confirm = buttons(await ask(drafts))["Confirmar"]
    drafts.error = AlreadyRegistered(entry)
    [alert] = [m for m in await tap(confirm, drafts) if isinstance(m, AnswerCallbackQuery)]
    assert (alert.text, alert.show_alert) == (text, True)
    assert len(text) <= 200  # What Telegram accepts.


async def test_unknown_user_photo_is_not_downloaded() -> None:
    assert await show(pix_receipt(), user_id=UNKNOWN_ID) == []


async def test_receipt_is_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("DEBUG")
    await show(pix_receipt(), caption="almoço secreto")

    for private in (RECIPIENT, "47,90", "47.90", "almoço", PIX_ID):
        assert private not in caplog.text


async def test_photo_and_tap_save_the_entry(engine: Engine, db: Session) -> None:
    store = DraftStore(engine)
    message = answer(await show(pix_receipt(), drafts=store))
    await tap(buttons(message)["Confirmar"], store)

    entry = db.scalars(select(Entry)).one()
    assert (entry.description, entry.amount, entry.pix_id) == ("almoço", Decimal("47.90"), PIX_ID)
    assert db.get(Settlement, (entry.id, date(2026, 12, 1))) is not None


async def test_help_mentions_receipts() -> None:
    sent = await deliver(
        ALLOWED_ID, text="/start", interpreter=FakeInterpreter(expense()), drafts=object()
    )
    assert "foto de um comprovante de Pix" in answer(sent).text


async def test_unknown_user_cannot_tap() -> None:
    drafts = FakeDrafts(preview())
    confirm = buttons(await ask(drafts))["Confirmar"]
    drafts.calls.clear()

    assert await tap(confirm, drafts, user_id=UNKNOWN_ID) == []
    assert drafts.calls == []


async def test_unreadable_button_is_answered() -> None:
    assert notice(await tap("lixo", FakeDrafts(preview()))) is not None


async def test_repeated_tap_on_the_same_option_is_not_an_error() -> None:
    class SameText(RecordingSession):
        async def make_request(self, bot: Bot, method: Any, timeout: int | None = None) -> Any:
            await super().make_request(bot, method, timeout)
            if isinstance(method, EditMessageText):
                raise TelegramBadRequest(method=method, message="message is not modified")
            return True

    drafts = FakeDrafts(preview())
    sent = await tap(buttons(await ask(drafts))["Editar"], drafts, session=SameText())

    assert notice(sent) is None


async def test_message_and_tap_save_the_entry(engine: Engine, db: Session) -> None:
    store = DraftStore(engine)
    parsed = expense(payment_method="Pix")
    sent = await deliver(
        ALLOWED_ID, text="gasto", interpreter=FakeInterpreter(parsed), drafts=store
    )
    [message] = [method for method in sent if isinstance(method, SendMessage)]
    for data in buttons(message).values():
        assert len(data.encode()) <= 64

    await tap(buttons(message)["Confirmar"], store)
    assert db.scalars(select(Entry)).one().description == "Tênis"
    assert "já foi respondido" in (notice(await tap(buttons(message)["Confirmar"], store)) or "")


async def test_every_option_fits_in_the_button() -> None:
    for missing in ({"category": None}, {"payment_method": None}):
        message = await ask(FakeDrafts(preview(**missing)))
        assert all(len(data.encode()) <= 64 for data in buttons(message).values())


@pytest.mark.parametrize("reason", list(Reason))
async def test_explains_each_error(reason: Reason) -> None:
    assert await interpreted(ParsingError(reason)) == [ERROR_REPLIES[reason]]


async def test_reports_unavailable_llm() -> None:
    assert await interpreted(LLMUnavailable("tempo esgotado")) == [UNAVAILABLE_REPLY]


async def test_shows_typing_while_interpreting() -> None:
    interpreter = FakeInterpreter(expense())
    sent = await deliver(
        ALLOWED_ID, text="gasto", interpreter=interpreter, drafts=FakeDrafts(preview())
    )

    assert any(isinstance(method, SendChatAction) for method in sent)


async def test_today_is_the_brazilian_date_of_the_message() -> None:
    interpreter = FakeInterpreter(expense())
    sent_at = datetime(2027, 1, 1, 1, 30, tzinfo=UTC)
    await deliver(
        ALLOWED_ID,
        text="gasto",
        interpreter=interpreter,
        drafts=FakeDrafts(preview()),
        sent_at=sent_at,
    )

    assert interpreter.calls == [("gasto", date(2026, 12, 31))]


async def test_unknown_user_does_not_reach_the_llm() -> None:
    interpreter = FakeInterpreter(expense())

    assert await deliver(UNKNOWN_ID, text="gasto", interpreter=interpreter) == []
    assert interpreter.calls == []


async def test_start_explains_what_is_understood() -> None:
    interpreter = FakeInterpreter(expense())
    assert_single_reply(
        await deliver(
            ALLOWED_ID, text="/start", interpreter=interpreter, drafts=FakeDrafts(preview())
        ),
        HELP_REPLY,
    )
    assert interpreter.calls == []


MARKET = {
    "description": "Mercado",
    "category": "Mercado",
    "payment_method": "Pix",
    "amount": Decimal("50"),
    "total_months": None,
}
PHARMACY = {**MARKET, "description": "Farmácia", "category": "Saúde", "amount": Decimal("30")}


async def ask_batch(
    store: DraftStore, *items: dict[str, Any], failures: Any = (), voice: str | None = None
) -> list[SendMessage]:
    """The real store, because the screens depend on what is left in the batch."""
    batch = ParsedBatch(tuple(enumerate(expense(**item) for item in items)), failures)
    if voice:
        sent = await speak(FakeTranscriber(voice), interpreter=FakeInterpreter(batch), drafts=store)
    else:
        sent = await deliver(
            ALLOWED_ID, text="gastos", interpreter=FakeInterpreter(batch), drafts=store
        )
    return [method for method in sent if isinstance(method, SendMessage)]


@pytest.fixture
def store(engine: Engine, db: Session) -> DraftStore:
    return DraftStore(engine)


async def test_batch_is_listed_and_saved_with_one_tap(store: DraftStore, db: Session) -> None:
    [message] = await ask_batch(store, MARKET, PHARMACY)

    assert message.text == (
        "Entendi 2 gastos (total R$ 80,00)\n\n"
        "1. Mercado · R$ 50,00\n"
        "   Mercado · Pix · 29/12/2026\n"
        "2. Farmácia · R$ 30,00\n"
        "   Saúde · Pix · 29/12/2026"
    )
    assert list(buttons(message)) == ["Confirmar os 2", "Editar", "Cancelar tudo"]

    confirm = buttons(message)["Confirmar os 2"]
    edit = edited(await tap(confirm, store))
    assert edit.text.startswith("✅ Salvo\n2 gastos (total R$ 80,00)")
    assert buttons(edit) == {}
    assert set(db.scalars(select(Entry.description))) == {"Mercado", "Farmácia"}
    assert "já foi respondido" in (notice(await tap(confirm, store)) or "")


async def test_batch_shows_installments_and_people(store: DraftStore, db: Session) -> None:
    db.add(
        Card(
            payment_method="Nubank",
            name="Nubank",
            bank="Nubank",
            color="purple",
            closing_day=3,
            due_day=10,
        )
    )
    db.commit()
    [message] = await ask_batch(store, {}, {**MARKET, "payment_method": "Nubank", "person": "mãe"})

    assert "(total R$ 350,00)" in message.text
    assert "1. Tênis · 3x de R$ 100,00\n" in message.text
    assert "29/12/2026 · 1ª fatura vence em 10/01/2027\n" in message.text
    assert message.text.endswith("29/12/2026 · fatura vence em 10/01/2027 · de quem é: mãe")


async def test_batch_warns_once_about_a_card_without_dates(store: DraftStore, db: Session) -> None:
    [message] = await ask_batch(store, {}, {}, MARKET)
    assert message.text.count("Cadastre o fechamento e o vencimento do Nubank") == 1

    assert "Cadastre" in (notice(await tap(buttons(message)["Confirmar os 3"], store)) or "")
    assert db.scalars(select(Entry)).all() == []


async def test_edits_one_expense_of_the_batch(store: DraftStore) -> None:
    [message] = await ask_batch(store, MARKET, PHARMACY)
    items = edited(await tap(buttons(message)["Editar"], store))
    assert list(buttons(items)) == ["1. Mercado", "2. Farmácia", "Voltar"]
    assert edited(await tap(buttons(items)["Voltar"], store)).text == message.text

    menu = edited(await tap(buttons(items)["2. Farmácia"], store))
    assert menu.text.startswith("Farmácia\nR$ 30,00\n")
    assert list(buttons(menu)) == ["Categoria", "Pagamento", "Remover", "Voltar"]
    assert edited(await tap(buttons(menu)["Voltar"], store)).text == message.text

    options = edited(await tap(buttons(menu)["Pagamento"], store))
    changed = edited(await tap(buttons(options)["Alelo"], store))
    assert "   Mercado · Pix ·" in changed.text
    assert "   Saúde · Alelo ·" in changed.text
    assert "Confirmar os 2" in buttons(changed)


async def test_removes_expenses_until_none_is_left(store: DraftStore, db: Session) -> None:
    [message] = await ask_batch(store, MARKET, PHARMACY)
    items = buttons(edited(await tap(buttons(message)["Editar"], store)))
    first = buttons(edited(await tap(items["1. Mercado"], store)))
    left = edited(await tap(first["Remover"], store))
    assert left.text.startswith("Entendi 1 gasto (total R$ 30,00)\n\n1. Farmácia")
    assert "Confirmar" in buttons(left)

    second = buttons(edited(await tap(items["2. Farmácia"], store)))
    assert edited(await tap(second["Remover"], store)).text == CANCELLED_REPLY
    assert db.scalars(select(Entry)).all() == []


async def test_cancels_the_batch(store: DraftStore) -> None:
    [message] = await ask_batch(store, MARKET, PHARMACY)
    assert edited(await tap(buttons(message)["Cancelar tudo"], store)).text == CANCELLED_REPLY


async def test_batch_asks_for_what_is_missing(store: DraftStore) -> None:
    unpaid = {**PHARMACY, "payment_method": None}
    [message] = await ask_batch(store, MARKET, {**unpaid, "category": None}, unpaid)
    assert message.text.endswith("Qual é a categoria de 2. Farmácia?")
    assert list(buttons(message)) == [*EXPENSE_CATEGORIES, "Remover", "Cancelar tudo"]
    assert all(len(data.encode()) <= 64 for data in buttons(message).values())

    edit = edited(await tap(buttons(message)["Pets"], store))
    assert "Como foram pagos o 2 e o 3?" in edit.text
    assert list(buttons(edit)) == [*PaymentMethod, "Cancelar tudo"]
    assert all(len(data.encode()) <= 64 for data in buttons(edit).values())

    done = edited(await tap(buttons(edit)["Dinheiro"], store))
    assert (done.text.count("Dinheiro"), done.text.count("Pix")) == (2, 1)
    assert "Confirmar os 3" in buttons(done)


@pytest.mark.parametrize(
    ("numbers", "question"),
    [
        ([2], "Como foi pago o 2?"),
        ([1, 2, 4], "Como foram pagos o 1, o 2 e o 4?"),
        ([1, 2, 3, 4, 5], "Como foram pagos todos?"),
    ],
)
def test_payment_question_names_the_expenses(numbers: list[int], question: str) -> None:
    assert ask_batch_payment(numbers, 5).startswith(question)


async def test_what_was_not_understood_gets_its_own_message(store: DraftStore) -> None:
    failures = (("recebi 200", Reason.NOT_EXPENSE),)
    message, warning = await ask_batch(store, MARKET, failures=failures, voice="Mercado 50...")

    assert message.text.startswith('🎤 Ouvi: "Mercado 50..."\n\nEntendi 1 gasto')
    assert warning.text == (
        f'⚠️ Ficou de fora:\n\n"recebi 200"\n{ERROR_REPLIES[Reason.NOT_EXPENSE]}'
    )
    confirm = buttons(message)["Confirmar"]
    assert edited(await tap(confirm, store, text=message.text)).text.startswith("🎤 Ouvi")


async def test_nothing_understood_creates_no_drafts(store: DraftStore, db: Session) -> None:
    [warning] = await ask_batch(store, failures=(("pão", Reason.AMOUNT),))

    assert "Ficou de fora" in warning.text
    assert db.scalars(select(ExpenseDraft)).all() == []


def test_money_uses_the_brazilian_format() -> None:
    assert money(Decimal("1234567.8")) == "R$ 1.234.567,80"


def use_token(monkeypatch: pytest.MonkeyPatch, token: str | None) -> Settings:
    """Replaces the settings, so the developer's .env is never read."""
    # model_construct skips the environment and the .env file.
    settings = Settings.model_construct(
        telegram_bot_token=SecretStr(token) if token else None,
        telegram_allowed_user_ids=frozenset({ALLOWED_ID}),
        llm_model="modelo",
        database_url=SecretStr("postgresql+psycopg://u:p@127.0.0.1:1/x"),
    )
    monkeypatch.setattr(bot_main, "Settings", lambda: settings)
    return settings


def test_missing_token_exits_with_message(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    use_token(monkeypatch, None)

    assert bot_main.main() == 1
    assert "TELEGRAM_BOT_TOKEN" in capsys.readouterr().err


def test_missing_database_exits_with_message(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    use_token(monkeypatch, "123456:test").database_url = None

    assert bot_main.main() == 1
    assert "DATABASE_URL" in capsys.readouterr().err


def test_malformed_token_is_not_printed(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    use_token(monkeypatch, "segredo-sem-formato")

    assert bot_main.main() == 1
    error = capsys.readouterr().err
    assert "TELEGRAM_BOT_TOKEN" in error
    assert "segredo-sem-formato" not in error


def test_rejected_token_exits_with_message(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    async def rejected(settings: Settings) -> None:
        raise TelegramUnauthorizedError(method=GetMe(), message="Unauthorized")

    use_token(monkeypatch, "123456:test")
    monkeypatch.setattr(bot_main, "run", rejected)

    assert bot_main.main() == 1
    assert "recusou" in capsys.readouterr().err


async def test_run_removes_webhook_before_polling(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    async def call(self: Bot, method: Any, request_timeout: int | None = None) -> bool:
        assert isinstance(method, DeleteWebhook)
        assert method.drop_pending_updates is False
        calls.append("delete_webhook")
        return True

    async def start_polling(self: Dispatcher, *bots: Bot, **kwargs: Any) -> None:
        calls.append("start_polling")

    monkeypatch.setattr(Bot, "__call__", call)
    monkeypatch.setattr(Dispatcher, "start_polling", start_polling)

    await bot_main.run(use_token(monkeypatch, "123456:test"))

    assert calls == ["delete_webhook", "start_polling"]


async def test_run_reads_receipts_with_the_configured_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    given: list[Any] = []

    class FakeDispatcher:
        async def start_polling(self, bot: Bot) -> None:
            pass

    def build(*args: Any) -> FakeDispatcher:
        given.extend(args)
        return FakeDispatcher()

    async def call(self: Bot, method: Any, request_timeout: int | None = None) -> bool:
        return True

    monkeypatch.setattr(Bot, "__call__", call)
    monkeypatch.setattr(bot_main, "build_dispatcher", build)
    settings = use_token(monkeypatch, "123456:test").model_copy(
        update={
            "llm_model": "modelo",
            "database_url": SecretStr("postgresql+psycopg://x/x"),
            "whisper_model": None,
        }
    )
    await bot_main.run(settings)

    assert isinstance(given[-1], ReceiptReader)
