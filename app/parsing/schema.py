from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, ValidationError

from app.domain.enums import EXPENSE_CATEGORIES, Category, EntryKind, PaymentMethod
from app.parsing.text import (
    find_amounts,
    find_date,
    find_installments,
    installment_value,
    mentions,
)
from app.web.schemas import Amount, CleanText

MAX_INSTALLMENTS = 120
MAX_BATCH = 8

# How each payment method shows up in messages. "Outro" is never inferred.
PAYMENT_TERMS = {
    PaymentMethod.PIX: ("pix",),
    PaymentMethod.DEBIT: ("débito",),
    PaymentMethod.CASH: ("dinheiro", "espécie"),
    PaymentMethod.BOLETO: ("boleto",),
    PaymentMethod.ITAU: ("itaú",),
    PaymentMethod.MERCADO_PAGO: ("mercado pago",),
    PaymentMethod.NUBANK: ("nubank", "nu", "roxinho"),
    PaymentMethod.ALELO: ("alelo",),
    PaymentMethod.TRANSFER: ("transferência", "transferi", "ted"),
}


class Reason(StrEnum):
    NOT_EXPENSE = "not_expense"
    MULTIPLE = "multiple"
    AMOUNT = "amount"
    INSTALLMENTS = "installments"
    DATE = "date"
    TOO_LONG = "too_long"
    INVALID = "invalid"


class ParsingError(Exception):
    def __init__(self, reason: Reason) -> None:
        super().__init__(reason.value)
        self.reason = reason


class RawExpense(BaseModel):
    """What the LLM answers. No defaults, so that the JSON Schema requires every field."""

    intent: Literal["expense", "multiple", "other"]
    description: str | None
    category: Literal[tuple(c.value for c in EXPENSE_CATEGORIES)] | None  # type: ignore[valid-type]
    payment_method: Literal[tuple(p.value for p in PaymentMethod)] | None  # type: ignore[valid-type]
    amount: str | None
    person: str | None


class RawSnippet(BaseModel):
    # The piece of the message, copied. It decides which amount, date and payment are whose.
    text: str


class RawItem(RawExpense, RawSnippet):
    """The snippet comes first in the JSON Schema, so the LLM copies it before the rest."""

    intent: Literal["expense", "other"]


class RawBatch(BaseModel):
    expenses: list[RawItem] = Field(max_length=MAX_BATCH)


class ParsedExpense(BaseModel):
    description: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
        | None
    )
    category: Category | None
    payment_method: PaymentMethod | None
    # Value of one installment, as in the entries table.
    amount: Amount
    total_months: int | None = Field(ge=2, le=MAX_INSTALLMENTS)
    purchase_date: date
    person: CleanText | None

    @property
    def kind(self) -> EntryKind:
        return EntryKind.SINGLE if self.total_months is None else EntryKind.INSTALLMENT

    @property
    def total(self) -> Decimal:
        return self.amount * (self.total_months or 1)


@dataclass(frozen=True)
class ParsedBatch:
    """Several expenses from the same message."""

    # Each one with its place in the message, which also counts the failures.
    items: tuple[tuple[int, ParsedExpense], ...]
    # The snippets that were not understood.
    failures: tuple[tuple[str, Reason], ...] = ()


def validate(raw: RawExpense, text: str, today: date) -> ParsedExpense:
    """Checks the LLM's answer against the message and computes what must be exact."""
    if raw.intent == "multiple":
        raise ParsingError(Reason.MULTIPLE)
    if raw.intent == "other":
        raise ParsingError(Reason.NOT_EXPENSE)

    installments = _installments(text)
    amount = _amount(raw, text, installments)
    purchase_date = find_date(text, today)
    if purchase_date is None:
        raise ParsingError(Reason.DATE)

    try:
        return ParsedExpense(
            description=(raw.description or "").strip() or None,
            category=raw.category,
            payment_method=_payment(raw, text),
            amount=amount,
            total_months=installments,
            purchase_date=purchase_date,
            person=_person(raw, text),
        )
    except ValidationError as error:
        fields = {part["loc"][0] for part in error.errors()}
        raise ParsingError(Reason.AMOUNT if "amount" in fields else Reason.INVALID) from None


def _installments(text: str) -> int | None:
    found = {number for number in find_installments(text) if number > 1}
    if len(found) > 1 or any(number > MAX_INSTALLMENTS for number in found):
        raise ParsingError(Reason.INSTALLMENTS)
    return found.pop() if found else None


def _amount(raw: RawExpense, text: str, installments: int | None) -> Decimal:
    """The value of each installment, or the whole amount when there are none."""
    if installments and (each := installment_value(text)) is not None:
        return each
    answered = find_amounts(raw.amount or "")
    if len(answered) != 1 or answered[0] not in find_amounts(text):
        raise ParsingError(Reason.AMOUNT)
    if installments and not mentions(text, "cada"):
        return (answered[0] / installments).quantize(Decimal("0.01"), ROUND_HALF_UP)
    return answered[0]


def named_payments(text: str) -> list[PaymentMethod]:
    return [
        method
        for method, terms in PAYMENT_TERMS.items()
        if any(mentions(text, term) for term in terms)
    ]


def _payment(raw: RawExpense, text: str) -> PaymentMethod | None:
    """The method named in the message. The LLM only decides when there is more than one."""
    named = named_payments(text)
    if len(named) == 1:
        return named[0]
    return next((method for method in named if method == raw.payment_method), None)


def _person(raw: RawExpense, text: str) -> str | None:
    person = (raw.person or "").strip()
    is_payment = any(mentions(person, term) for terms in PAYMENT_TERMS.values() for term in terms)
    return person if person and not is_payment and mentions(text, person) else None
