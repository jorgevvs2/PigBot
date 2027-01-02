"""Turns an entry into its monthly occurrences. Occurrences are computed, never stored."""

from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from typing import Protocol
from uuid import UUID

from app.domain.cards import is_card
from app.domain.enums import EXPENSE_KINDS, EntryKind
from app.domain.months import add_months, due_date, first_day, months_between

REPEATING_KINDS = frozenset({EntryKind.FIXED, EntryKind.FIXED_INCOME})


class EntryLike(Protocol):
    id: UUID
    kind: EntryKind
    description: str
    category: str
    payment_method: str | None
    amount: Decimal
    start_month: date
    day: int
    total_months: int | None
    paid_before: int
    person: str | None
    occurred_on: date | None


def occurrence_count(entry: EntryLike) -> int | None:
    """How many months the entry covers. None means it has no end."""
    if entry.kind is EntryKind.INSTALLMENT:
        return (entry.total_months or 0) - entry.paid_before
    if entry.kind in REPEATING_KINDS:
        return entry.total_months
    return 1


def occurrence_offset(entry: EntryLike, month: date) -> int | None:
    """Position of the month in the entry's schedule, or None when it does not occur."""
    offset = months_between(entry.start_month, month)
    count = occurrence_count(entry)
    if offset < 0 or (count is not None and offset >= count):
        return None
    return offset


def counting_shift(entry: EntryLike) -> int:
    """How many months a card purchase was made before its first invoice."""
    if (
        entry.kind not in EXPENSE_KINDS
        or not is_card(entry.payment_method)
        or entry.occurred_on is None
    ):
        return 0
    first_invoice = add_months(entry.start_month, -entry.paid_before)
    return max(0, months_between(first_day(entry.occurred_on), first_invoice))


def counted_occurrence(entry: EntryLike, month: date) -> date | None:
    """The scheduled month that counts in the given one. Confirmations are kept by the former."""
    scheduled = add_months(month, counting_shift(entry))
    return None if occurrence_offset(entry, scheduled) is None else scheduled


def occurrences_until(entry: EntryLike, month: date) -> Iterator[date]:
    """The scheduled months up to the given one."""
    count = occurrence_count(entry)
    until = months_between(entry.start_month, month) + 1
    for offset in range(until if count is None else min(until, count)):
        yield add_months(entry.start_month, offset)


def last_month(entry: EntryLike) -> date | None:
    count = occurrence_count(entry)
    return None if count is None else add_months(entry.start_month, count - 1)


def installment_number(entry: EntryLike, month: date) -> int | None:
    offset = occurrence_offset(entry, month)
    if entry.kind is not EntryKind.INSTALLMENT or offset is None:
        return None
    return entry.paid_before + offset + 1


def takes_day(kind: EntryKind, payment_method: str | None) -> bool:
    """Whether occurred_on makes sense. On a card, the one of a fixed expense is the first."""
    return kind not in REPEATING_KINDS or (kind is EntryKind.FIXED and is_card(payment_method))


def occurrence_date(entry: EntryLike, month: date) -> date | None:
    """The day it happened. None for a card purchase of which only the invoice is known."""
    if entry.kind is EntryKind.FIXED and entry.occurred_on and is_card(entry.payment_method):
        return due_date(add_months(month, -counting_shift(entry)), entry.occurred_on.day)
    if entry.kind not in REPEATING_KINDS:
        if entry.occurred_on is not None:
            return entry.occurred_on
        if entry.kind in EXPENSE_KINDS and is_card(entry.payment_method):
            return None
        if entry.kind is EntryKind.INSTALLMENT:
            # Installments already paid came before the first month.
            month = add_months(entry.start_month, -entry.paid_before)
    return due_date(month, entry.day)


def charge_date(entry: EntryLike, month: date) -> date | None:
    """Its day in a month in which it counts. None when only the invoice is known."""
    if entry.kind in EXPENSE_KINDS and is_card(entry.payment_method):
        return entry.occurred_on and due_date(month, entry.occurred_on.day)
    if entry.occurred_on and first_day(entry.occurred_on) == month:
        return entry.occurred_on
    return due_date(month, entry.day)
