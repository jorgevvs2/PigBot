"""The money we have: what is left of each month goes on to the next one."""

from collections import defaultdict
from collections.abc import Container, Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from app.domain.enums import (
    EXPENSE_KINDS,
    INCOME_KINDS,
    Category,
    EntryKind,
    PaymentMethod,
)
from app.domain.months import add_months, due_date
from app.domain.schedule import (
    EntryLike,
    counted_occurrence,
    counting_shift,
    occurrence_date,
    occurrences_until,
)
from app.domain.summary import ZERO, Settled, VoucherCredit, VoucherRules

# What each kind takes from the money of the month and puts in the savings.
_SAVED_SIGNS = {EntryKind.CONTRIBUTION: 1, EntryKind.INVESTMENT: 1, EntryKind.REDEMPTION: -1}


@dataclass(frozen=True)
class MoneyMonth:
    month: date
    carried: Decimal
    salary: Decimal
    salary_pending: Decimal  # Every income whose day has not come, extra money included.
    extra: Decimal
    saved: Decimal
    fixed: Decimal
    installments: Decimal
    single: Decimal
    by_category: dict[str, Decimal]
    forecast: bool  # The month has not started, so every income already counts.

    @property
    def received(self) -> Decimal:
        return self.salary + self.extra

    @property
    def spent(self) -> Decimal:
        return self.fixed + self.installments + self.single

    @property
    def balance(self) -> Decimal:
        return self.carried + self.received - self.saved - self.spent


@dataclass(frozen=True)
class VoucherMonth:
    carried: Decimal
    credit: Decimal
    credit_received: bool  # Its day has come. In a future month the balance counts it anyway.
    credit_day: int
    spent: Decimal
    balance: Decimal


def counts_as_money(entry: EntryLike, settled: Settled) -> bool:
    """Whether the entry changes the money we have."""
    if entry.kind in EXPENSE_KINDS:
        return not entry.person and entry.payment_method != PaymentMethod.ALELO
    if entry.kind in INCOME_KINDS:
        return True
    return entry.kind in _SAVED_SIGNS and (entry.id, entry.start_month) in settled


def is_salary(entry: EntryLike) -> bool:
    return entry.kind is EntryKind.FIXED_INCOME or entry.category == Category.SALARY


def already_counts(entry: EntryLike, month: date, today: date) -> bool:
    """Whether it changed the money until today. Only an income waits for its day."""
    if entry.kind in INCOME_KINDS and occurrence_date(entry, month) > today:
        return False
    return month <= today


def pending_refunds[E: EntryLike](
    entries: Iterable[E], reimbursed: Container[tuple[UUID, date]], month: date
) -> list[tuple[E, date]]:
    """What other people still have to give back, of purchases counted up to the month."""
    return [
        (entry, scheduled)
        for entry in entries
        if entry.person and entry.kind in EXPENSE_KINDS
        for scheduled in occurrences_until(entry, add_months(month, counting_shift(entry)))
        if (entry.id, scheduled) not in reimbursed
    ]


def _money_month(
    entries: Iterable[EntryLike], month: date, carried: Decimal, today: date
) -> MoneyMonth:
    forecast = month > today
    salary = pending = extra = saved = ZERO
    spent = dict.fromkeys(EXPENSE_KINDS, ZERO)
    by_category: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for entry in entries:
        if counted_occurrence(entry, month) is None:
            continue
        if entry.kind in EXPENSE_KINDS:
            spent[entry.kind] += entry.amount
            by_category[entry.category] += entry.amount
        elif entry.kind in _SAVED_SIGNS:
            saved += _SAVED_SIGNS[entry.kind] * entry.amount
        elif not forecast and not already_counts(entry, month, today):
            pending += entry.amount
        elif is_salary(entry):
            salary += entry.amount
        else:
            extra += entry.amount
    return MoneyMonth(
        month=month,
        carried=carried,
        salary=salary,
        salary_pending=pending,
        extra=extra,
        saved=saved,
        fixed=spent[EntryKind.FIXED],
        installments=spent[EntryKind.INSTALLMENT],
        single=spent[EntryKind.SINGLE],
        by_category=dict(by_category),
        forecast=forecast,
    )


def money_timeline(
    entries: Iterable[EntryLike], settled: Settled, until: date, today: date
) -> dict[date, MoneyMonth]:
    """Every month from the first one with something that counts. Empty when none does."""
    counted = [entry for entry in entries if counts_as_money(entry, settled)]
    timeline: dict[date, MoneyMonth] = {}
    if not counted:
        return timeline
    month = min(add_months(entry.start_month, -counting_shift(entry)) for entry in counted)
    carried = pending = ZERO
    while month <= until:
        if month > today:
            # A forecast starts from everything that is still to come before it.
            carried, pending = carried + pending, ZERO
        money = timeline[month] = _money_month(counted, month, carried, today)
        carried = money.balance
        pending += money.salary_pending
        month = add_months(month, 1)
    return timeline


def empty_month(month: date, today: date) -> MoneyMonth:
    """A month that the timeline does not have."""
    return _money_month((), month, ZERO, today)


def voucher_credit(
    rules: VoucherRules, credits: Mapping[date, VoucherCredit], month: date, today: date
) -> tuple[Decimal, bool]:
    """The credit of a month, and whether its day has come."""
    adjusted = credits.get(month)
    amount = adjusted.amount if adjusted else rules.monthly_credit
    return amount, due_date(month, rules.credit_day) <= today


def voucher_month(
    rules: VoucherRules,
    credits: Mapping[date, VoucherCredit],
    entries: Iterable[EntryLike],
    month: date,
    today: date,
) -> VoucherMonth | None:
    """The voucher in a month, or None before it started. Purchases for other people use it too."""
    if month < rules.start_month:
        return None
    purchases = [
        entry
        for entry in entries
        if entry.kind in EXPENSE_KINDS and entry.payment_method == PaymentMethod.ALELO
    ]
    current, balance, pending = rules.start_month, rules.opening_balance, ZERO
    while True:
        credit, received = voucher_credit(rules, credits, current, today)
        carried = balance
        if current > today:
            carried, pending = carried + pending, ZERO
        spent = sum(
            (entry.amount for entry in purchases if counted_occurrence(entry, current)), ZERO
        )
        balance = carried - spent
        if received or current > today:
            balance += credit
        else:
            pending = credit
        if current == month:
            return VoucherMonth(
                carried=carried,
                credit=credit,
                credit_received=received,
                credit_day=rules.credit_day,
                spent=spent,
                balance=balance,
            )
        current = add_months(current, 1)
