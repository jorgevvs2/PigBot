"""The bills of a month: fixed expenses outside the cards, and invoices."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from app.domain.cards import is_card
from app.domain.enums import EntryKind, PaymentMethod
from app.domain.invoices import Invoice
from app.domain.months import due_date, first_day, format_month
from app.domain.schedule import EntryLike, occurrences_until


class BillKind(StrEnum):
    FIXED = "fixed"
    INVOICE = "invoice"


@dataclass(frozen=True)
class Bill:
    key: str
    kind: BillKind
    entry_id: UUID | None  # Of a fixed expense.
    month: date  # The one in which it is confirmed.
    name: str
    category: str | None
    card: str | None
    due_on: date | None  # None for a card without dates.
    paid: bool
    paid_on: date | None  # None also when it was paid on an unknown day.
    amount: Decimal
    late: bool


def _fixed_bill(
    entry: EntryLike, month: date, confirmed: Mapping[tuple[UUID, date], date | None], today: date
) -> Bill:
    due_on = due_date(month, entry.day)
    paid = (entry.id, month) in confirmed
    return Bill(
        key=f"{BillKind.FIXED}:{entry.id}:{format_month(month)}",
        kind=BillKind.FIXED,
        entry_id=entry.id,
        month=month,
        name=entry.description,
        category=entry.category,
        card=None,
        due_on=due_on,
        paid=paid,
        paid_on=confirmed.get((entry.id, month)),
        amount=entry.amount,
        late=not paid and due_on < today,
    )


def _invoice_bill(invoice: Invoice, names: Mapping[str, str], today: date) -> Bill:
    # Without the dates, it is only known to be late after its month.
    deadline = invoice.due_on or due_date(invoice.month, 31)
    return Bill(
        key=f"{BillKind.INVOICE}:{invoice.card}:{format_month(invoice.month)}",
        kind=BillKind.INVOICE,
        entry_id=None,
        month=invoice.month,
        name=names.get(invoice.card, invoice.card),
        category=None,
        card=invoice.card,
        due_on=invoice.due_on,
        paid=invoice.paid,
        paid_on=invoice.paid_on,
        amount=invoice.total,
        late=not invoice.paid and deadline < today,
    )


def _is_fixed_bill(entry: EntryLike) -> bool:
    # The voucher pays at once, so nothing is left to confirm.
    return (
        entry.kind is EntryKind.FIXED
        and not is_card(entry.payment_method)
        and entry.payment_method != PaymentMethod.ALELO
    )


def month_bills(
    entries: Iterable[EntryLike],
    confirmed: Mapping[tuple[UUID, date], date | None],
    invoices: Iterable[Invoice],
    names: Mapping[str, str],
    month: date,
    today: date,
) -> list[Bill]:
    """Late, then next, then paid. The current month also has what was left from before it."""
    bills = [
        _fixed_bill(entry, due, confirmed, today)
        for entry in entries
        if _is_fixed_bill(entry)
        for due in occurrences_until(entry, month)
    ]
    bills += [_invoice_bill(invoice, names, today) for invoice in invoices if invoice.total > 0]
    current = month == first_day(today)
    shown = [b for b in bills if b.month == month or (current and b.month < month and not b.paid)]
    return sorted(
        shown,
        key=lambda b: (b.paid, not b.late, b.due_on or due_date(b.month, 31), b.name, b.key),
    )
