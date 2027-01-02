"""How far each goal is, and where the savings came from and are kept."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from typing import Protocol
from uuid import UUID

from app.domain.cards import is_card
from app.domain.enums import EntryKind, PaymentMethod
from app.domain.schedule import EntryLike, occurrence_date
from app.domain.summary import ZERO, Settled, confirmed_savings

# Where an opening balance comes from: it was saved before, so it does not leave the month.
ACCUMULATED = "Dinheiro acumulado"


class SavingLike(EntryLike, Protocol):
    saved_from: str | None
    created_at: datetime


@dataclass(frozen=True)
class Saving:
    entry_id: UUID
    date: date
    category: str
    saved_from: str | None  # None when nobody said.
    account: str | None
    amount: Decimal


def remaining_amount(target: Decimal | None, saved: Decimal) -> Decimal | None:
    return None if target is None else max(target - saved, ZERO)


def percent_saved(target: Decimal | None, saved: Decimal) -> int | None:
    if target is None:
        return None
    percent = (saved * 100 / target).quantize(Decimal(1), ROUND_HALF_UP)
    return max(0, min(100, int(percent)))


def months_left(remaining: Decimal | None, monthly: Decimal | None) -> int | None:
    if remaining is None or monthly is None:
        return None
    return int((remaining / monthly).to_integral_value(ROUND_CEILING))


def _account(entry: EntryLike) -> str | None:
    """Banks and cash keep money. Pix and the like are only ways to move it."""
    method = entry.payment_method
    return method if is_card(method) or method == PaymentMethod.CASH else None


def savings_history(
    entries: Iterable[SavingLike], settled: Settled, until: date | None
) -> list[Saving]:
    """Confirmed savings up to the given month, from the newest to the oldest."""
    dated = [
        (occurrence_date(entry, entry.start_month), entry)
        for entry in confirmed_savings(entries, settled, until)
    ]
    dated.sort(key=lambda item: (item[0], item[1].created_at), reverse=True)
    return [
        Saving(
            entry_id=entry.id,
            date=day,
            category=entry.category,
            saved_from=ACCUMULATED if entry.kind is EntryKind.OPENING_BALANCE else entry.saved_from,
            account=_account(entry),
            amount=entry.amount,
        )
        for day, entry in dated
    ]


def total_by_account(
    history: Iterable[Saving], unknown: Decimal
) -> list[tuple[str | None, Decimal]]:
    """The largest first. What is in an unknown account, given and found, comes last."""
    totals: dict[str | None, Decimal] = {None: unknown}
    for saving in history:
        totals[saving.account] = totals.get(saving.account, ZERO) + saving.amount
    return sorted(
        ((account, total) for account, total in totals.items() if total),
        key=lambda item: (item[0] is None, -item[1], item[0]),
    )
