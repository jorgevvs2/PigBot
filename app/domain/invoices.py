"""The invoice of a credit card. Its month is always the one in which it is due."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from app.domain.cards import CardDates, invoice_month
from app.domain.enums import EXPENSE_KINDS, EntryKind
from app.domain.months import add_months, due_date, first_day

# Stands for the payment day of an invoice that was paid, but nobody knows when.
UNKNOWN_DAY = date.min


class InvoiceStatus(StrEnum):
    OPEN = "open"
    CLOSED = "closed"
    PAID = "paid"
    LATE = "late"


@dataclass(frozen=True)
class InvoiceDates:
    closes_on: date
    due_on: date


def invoice_dates(month: date, closing_day: int, due_day: int) -> InvoiceDates:
    closing_month = month if due_day > closing_day else add_months(month, -1)
    return InvoiceDates(due_date(closing_month, closing_day), due_date(month, due_day))


def invoice_status(
    dates: InvoiceDates, paid_on: date | None, total: Decimal, today: date
) -> InvoiceStatus:
    """Without paid_on it was not paid. UNKNOWN_DAY counts as paid."""
    if paid_on is not None:
        return InvoiceStatus.PAID
    if today > dates.due_on and total > 0:
        return InvoiceStatus.LATE
    # A purchase on the closing day already belongs to the next invoice.
    return InvoiceStatus.CLOSED if today >= dates.closes_on else InvoiceStatus.OPEN


def invoice_progress(dates: InvoiceDates, closing_day: int, today: date) -> int:
    """How much of the time between the closing before it and its own has passed, in percent."""
    opened_on = due_date(add_months(first_day(dates.closes_on), -1), closing_day)
    passed, total = (today - opened_on).days, (dates.closes_on - opened_on).days
    return max(0, min(100, passed * 100 // total))


def plan_purchase(kind: EntryKind, bought: date, card: CardDates | None) -> tuple[date, int]:
    """The first month and the day of an entry. On a card, they are the ones of the invoice."""
    if card is None or kind not in EXPENSE_KINDS:
        return first_day(bought), bought.day
    # The card's own due day, so that day 31 is kept after a shorter month.
    return invoice_month(bought, card.closing_day, card.due_day), card.due_day
