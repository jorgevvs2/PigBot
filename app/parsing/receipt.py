"""Pix receipts. What the LLM extracts only counts when it is also in the image's transcript."""

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import ValidationError

from app.domain.enums import PaymentMethod
from app.parsing.ollama import IncompleteAnswer, OllamaClient
from app.parsing.receipt_prompt import RawReceipt
from app.parsing.schema import ParsedExpense
from app.parsing.text import MONTHS, find_amounts, fold, mentions

MAX_CAPTION_LENGTH = 200
MAX_NAME_LENGTH = 200
ATTEMPTS = 2

_DIGIT = "[0-9⁰¹²³⁴-⁹]"
_AMOUNT = r"\d{1,3}(?:\.\d{3})+|\d+"
# With cents or with R$, so that pieces of documents and of the transaction's id do not count.
_MONEY = re.compile(
    rf"(?<![\d.,/-])(?P<cents>(?:{_AMOUNT}),\d{{2}})(?![\d,/-])"
    # Not when cents may follow: raised, apart, or alone in the next line.
    rf"|R\$\s*(?P<whole>{_AMOUNT})"
    rf"(?![^\S\n]*[.,]?[^\S\n]*{_DIGIT})(?!\s*[.,]?\s*{_DIGIT}{{2}}(?![\d/:.-]))"
)

# These run on folded text: lowercase, without accents.
_MONTHS = tuple(fold(month) for month in MONTHS)
_MONTH = "|".join(f"{month}|{month[:3]}" for month in _MONTHS)
_NUMERIC_DATE = re.compile(r"(?<![\d./-])(\d{1,2})([/.-])(\d{1,2})\2(\d{4}|\d{2})(?![\d/-])")
_NAMED_DATE = re.compile(
    rf"(?<![\d./-])(\d{{1,2}})(?: de |[ /-])({_MONTH})\b\.?(?: de |[ /-])(\d{{4}})(?!\d)"
)
_ISO_DATE = re.compile(r"(?<![\d-])(\d{4})-(\d{2})-(\d{2})(?![\d-])")

# E, the bank, the time in UTC and a sequence: 32 characters, which may be split into lines.
_PIX_ID = re.compile(
    r"(?<![A-Za-z0-9])E\s*(?:\d\s*){20}(?:[A-Za-z0-9]\s*){10}[A-Za-z0-9](?![A-Za-z0-9])"
)
# These run on words only, without line breaks and punctuation. When in doubt, they refuse: the
# person can still write the expense. "Recebido por" names who got a Pix that was sent.
_RECEIVED = re.compile(
    r"\b(?:pix|transferencia|pagamento)(?: (?:via|de|por))?(?: pix)? recebid[oa]\b"
    r"(?! (?:por|pel[oa])\b)"
    r"|\brecebid[oa] (?:via|de)\b"
    r"|\brecebimento (?:(?:de|do|via) )?(?:pix|transferencia|pagamento)\b"
    r"|\bcomprovante de recebimento\b"
    r"|\bvoce recebeu\b|\bte (?:enviou|mandou|transferiu|pagou)\b|\bpix para voce\b"
)
_SCHEDULED = re.compile(r"\bagendad[oa]\b|\bagendamento\b")


class ReceiptReason(StrEnum):
    NOT_PIX = "not_pix"
    RECEIVED = "received"
    SCHEDULED = "scheduled"
    UNREADABLE = "unreadable"
    CAPTION_TOO_LONG = "caption_too_long"


class ReceiptError(Exception):
    def __init__(self, reason: ReceiptReason) -> None:
        super().__init__(reason.value)
        self.reason = reason


@dataclass(frozen=True)
class ParsedReceipt:
    expense: ParsedExpense
    recipient: str | None
    # Identifies the transaction, whoever sends the receipt. None when it cannot be read.
    pix_id: str | None
    # The image also shows another amount, such as the balance.
    other_amounts: bool


def find_money(text: str) -> list[Decimal]:
    return [find_amounts(match["cents"] or match["whole"])[0] for match in _MONEY.finditer(text)]


def find_full_dates(text: str) -> set[date]:
    """Only dates with the year. Receipts have it, and guessing it is a risk."""
    text = fold(text)
    parts = [(m[4], m[3], m[1]) for m in _NUMERIC_DATE.finditer(text)]
    parts += [(m[3], _month(m[2]), m[1]) for m in _NAMED_DATE.finditer(text)]
    parts += [(m[1], m[2], m[3]) for m in _ISO_DATE.finditer(text)]
    found = set()
    for year, month, day in parts:
        try:
            found.add(date(int(year) if len(year) == 4 else 2000 + int(year), int(month), int(day)))
        except ValueError:
            continue
    return found


def _month(name: str) -> int:
    return [month[:3] for month in _MONTHS].index(name[:3]) + 1


def find_pix_id(text: str) -> str | None:
    for match in _PIX_ID.finditer(text):
        *start, end = match[0].split()
        # Otherwise an id that lost a character would borrow one from the next line.
        if not start or (len(end) >= 4 and re.search(r"\d", end)):
            return "".join([*start, end])
    return None


def check_kind(transcript: str) -> None:
    """Refuses what is not a Pix that was already sent."""
    if not mentions(transcript, "pix") and find_pix_id(transcript) is None:
        raise ReceiptError(ReceiptReason.NOT_PIX)
    words = " ".join(re.findall(r"\w+", fold(transcript)))
    if _RECEIVED.search(words):
        raise ReceiptError(ReceiptReason.RECEIVED)
    if _SCHEDULED.search(words):
        raise ReceiptError(ReceiptReason.SCHEDULED)


def validate_receipt(
    raw: RawReceipt, transcript: str, caption: str | None, today: date
) -> ParsedReceipt:
    check_kind(transcript)
    caption = _one_line(caption or "")
    amounts = find_money(transcript)
    amount = _amount(raw, amounts)
    recipient = _recipient(raw, transcript)
    try:
        expense = ParsedExpense(
            description=caption or recipient,
            # Without a caption, nothing says what the money was for.
            category=raw.category if caption else None,
            payment_method=PaymentMethod.PIX,
            amount=amount,
            total_months=None,
            purchase_date=_date(raw, transcript, today),
            person=None,
        )
    except ValidationError:
        raise ReceiptError(ReceiptReason.UNREADABLE) from None
    return ParsedReceipt(
        expense=expense,
        recipient=recipient,
        pix_id=find_pix_id(transcript),
        other_amounts=any(other not in (0, amount) for other in amounts),
    )


def _amount(raw: RawReceipt, amounts: list[Decimal]) -> Decimal:
    answered = find_amounts(raw.amount or "")
    if len(answered) != 1 or answered[0] not in amounts:
        raise ReceiptError(ReceiptReason.UNREADABLE)
    return answered[0]


def _date(raw: RawReceipt, transcript: str, today: date) -> date:
    try:
        day = date.fromisoformat(raw.date or "")
    except ValueError:
        raise ReceiptError(ReceiptReason.UNREADABLE) from None
    if day > today or day not in find_full_dates(transcript):
        raise ReceiptError(ReceiptReason.UNREADABLE)
    return day


def _recipient(raw: RawReceipt, transcript: str) -> str | None:
    name = _one_line(raw.recipient or "")
    found = name and len(name) <= MAX_NAME_LENGTH and mentions(_one_line(transcript), name)
    return name if found else None


def _one_line(text: str) -> str:
    return " ".join(text.split())


class ReceiptReader:
    def __init__(self, client: OllamaClient) -> None:
        self._client = client

    async def read(self, image: bytes, caption: str | None, today: date) -> ParsedReceipt:
        """Raises ReceiptError, or LLMUnavailable when the model cannot be reached."""
        check_caption(caption)
        try:
            transcript = await self._client.transcribe_receipt(image)
        except IncompleteAnswer:
            raise ReceiptError(ReceiptReason.UNREADABLE) from None
        # Before the second question, which would invent a receipt for an empty image.
        check_kind(transcript)
        for _ in range(ATTEMPTS):
            answer = await self._client.extract_receipt(image, caption)
            try:
                raw = RawReceipt.model_validate_json(answer)
            except ValidationError:
                continue
            return validate_receipt(raw, transcript, caption, today)
        raise ReceiptError(ReceiptReason.UNREADABLE)


def check_caption(caption: str | None) -> None:
    if len(caption or "") > MAX_CAPTION_LENGTH:
        raise ReceiptError(ReceiptReason.CAPTION_TOO_LONG)
