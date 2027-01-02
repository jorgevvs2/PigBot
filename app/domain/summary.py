"""Monthly totals, with the same rules as the reference spreadsheet."""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from uuid import UUID

from app.domain.enums import INCOME_KINDS, SAVING_KINDS, EntryKind, PaymentMethod
from app.domain.months import add_months
from app.domain.schedule import EntryLike, occurrence_offset

ZERO = Decimal("0.00")

Settled = set[tuple[UUID, date]]


@dataclass
class PaymentUse:
    """Purchases made with a payment method, for the family and for other people."""

    count: int = 0
    spent: Decimal = ZERO
    third_party: Decimal = ZERO

    @property
    def total(self) -> Decimal:
        return self.spent + self.third_party


@dataclass
class PersonDebt:
    count: int = 0
    total: Decimal = ZERO
    received: Decimal = ZERO

    @property
    def pending(self) -> Decimal:
        return self.total - self.received


@dataclass
class MonthSummary:
    month: date
    income: Decimal = ZERO
    income_received: Decimal = ZERO
    fixed: Decimal = ZERO
    installments: Decimal = ZERO
    single: Decimal = ZERO
    expenses_paid: Decimal = ZERO
    contributions: Decimal = ZERO
    contributions_done: Decimal = ZERO
    voucher_spent: Decimal = ZERO
    voucher_paid: Decimal = ZERO
    third_party: Decimal = ZERO
    third_party_received: Decimal = ZERO
    third_party_fronted: Decimal = ZERO  # Already paid by the family, and not refunded yet.
    investments: Decimal = ZERO
    investments_done: Decimal = ZERO
    redemptions: Decimal = ZERO
    redemptions_done: Decimal = ZERO
    by_category: dict[str, Decimal] = field(default_factory=lambda: defaultdict(lambda: ZERO))
    by_payment: dict[str, PaymentUse] = field(default_factory=lambda: defaultdict(PaymentUse))
    by_person: dict[str, PersonDebt] = field(default_factory=lambda: defaultdict(PersonDebt))

    @property
    def expenses(self) -> Decimal:
        return self.fixed + self.installments + self.single

    @property
    def to_pay(self) -> Decimal:
        return self.expenses - self.expenses_paid

    @property
    def to_receive(self) -> Decimal:
        return self.income - self.income_received

    @property
    def third_party_pending(self) -> Decimal:
        return self.third_party - self.third_party_received

    @property
    def forecast_balance(self) -> Decimal:
        # Voucher purchases are expenses, but they do not come out of the income.
        return (
            self.income
            - self.expenses
            - self.contributions
            + self.voucher_spent
            - self.investments
            + self.redemptions
        )

    @property
    def actual_balance(self) -> Decimal:
        return (
            self.income_received
            - self.expenses_paid
            - self.contributions_done
            + self.voucher_paid
            - self.investments_done
            + self.redemptions_done
        )

    @property
    def savings_rate(self) -> Decimal | None:
        if not self.income_received:
            return None
        saved = self.income_received - self.expenses_paid + self.voucher_paid
        return (saved / self.income_received).quantize(Decimal("0.0001"))


def summarize_month(
    entries: Iterable[EntryLike],
    settled: Settled,
    month: date,
    reimbursed: Settled | frozenset[tuple[UUID, date]] = frozenset(),
) -> MonthSummary:
    summary = MonthSummary(month)
    for entry in entries:
        if occurrence_offset(entry, month) is None:
            continue
        amount = entry.amount
        done = amount if (entry.id, month) in settled else ZERO

        if entry.kind in (EntryKind.OPENING_BALANCE, EntryKind.YIELD):
            continue  # They change what is saved or invested, not the money of the month.
        if entry.person:
            refund = amount if (entry.id, month) in reimbursed else ZERO
            summary.third_party += amount
            summary.third_party_received += refund
            if not refund:
                summary.third_party_fronted += done
            debt = summary.by_person[entry.person]
            debt.count += 1
            debt.total += amount
            debt.received += refund
            use = summary.by_payment[entry.payment_method or PaymentMethod.OTHER]
            use.count += 1
            use.third_party += amount
        elif entry.kind in INCOME_KINDS:
            summary.income += amount
            summary.income_received += done
        elif entry.kind is EntryKind.CONTRIBUTION:
            summary.contributions += amount
            summary.contributions_done += done
        elif entry.kind is EntryKind.INVESTMENT:
            summary.investments += amount
            summary.investments_done += done
        elif entry.kind is EntryKind.REDEMPTION:
            summary.redemptions += amount
            summary.redemptions_done += done
        else:
            if entry.kind is EntryKind.FIXED:
                summary.fixed += amount
            elif entry.kind is EntryKind.INSTALLMENT:
                summary.installments += amount
            else:
                summary.single += amount
            summary.expenses_paid += done
            summary.by_category[entry.category] += amount
            use = summary.by_payment[entry.payment_method or PaymentMethod.OTHER]
            use.count += 1
            use.spent += amount
            if entry.payment_method == PaymentMethod.ALELO:
                summary.voucher_spent += amount
                summary.voucher_paid += done
    return summary


def confirmed_savings[E: EntryLike](
    entries: Iterable[E], settled: Settled, until: date | None = None
) -> list[E]:
    """What was put in the goals, or saved without one, up to the given month."""
    return [
        entry
        for entry in entries
        if entry.kind in SAVING_KINDS
        and (until is None or entry.start_month <= until)
        and (entry.id, entry.start_month) in settled
    ]


def saved_by_category(
    entries: Iterable[EntryLike], settled: Settled, until: date | None = None
) -> dict[str, Decimal]:
    """Confirmed savings of each goal, up to the given month."""
    saved: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for entry in confirmed_savings(entries, settled, until):
        saved[entry.category] += entry.amount
    return saved


def invested_balance(
    entries: Iterable[EntryLike], settled: Settled, initial: Decimal, until: date | None = None
) -> Decimal:
    """Confirmed movements on top of what was already invested, up to the given month."""
    signs = {EntryKind.INVESTMENT: 1, EntryKind.YIELD: 1, EntryKind.REDEMPTION: -1}
    return initial + sum(
        (
            signs[entry.kind] * entry.amount
            for entry in entries
            if entry.kind in signs
            and (until is None or entry.start_month <= until)
            and (entry.id, entry.start_month) in settled
        ),
        ZERO,
    )


@dataclass(frozen=True)
class VoucherRules:
    start_month: date
    opening_balance: Decimal
    monthly_credit: Decimal
    credit_day: int


@dataclass(frozen=True)
class VoucherCredit:
    amount: Decimal
    received: bool


@dataclass(frozen=True)
class VoucherBalance:
    opening: Decimal
    credit: Decimal
    credit_received: bool
    credit_day: int
    spent: Decimal
    paid: Decimal
    available: Decimal
    forecast: Decimal


def voucher_balance(
    rules: VoucherRules,
    credits: Mapping[date, VoucherCredit],
    entries: Iterable[EntryLike],
    settled: Settled,
    month: date,
) -> VoucherBalance | None:
    """Carry the voucher balance from the first month up to the given one."""
    if month < rules.start_month:
        return None
    voucher_entries = [e for e in entries if e.payment_method == PaymentMethod.ALELO]
    available = forecast = rules.opening_balance
    current = rules.start_month
    while True:
        summary = summarize_month(voucher_entries, settled, current)
        credit = credits.get(current, VoucherCredit(rules.monthly_credit, False))
        opening = available
        available += (credit.amount if credit.received else ZERO) - summary.voucher_paid
        forecast += credit.amount - summary.voucher_spent
        if current == month:
            return VoucherBalance(
                opening=opening,
                credit=credit.amount,
                credit_received=credit.received,
                credit_day=rules.credit_day,
                spent=summary.voucher_spent,
                paid=summary.voucher_paid,
                available=available,
                forecast=forecast,
            )
        current = add_months(current, 1)
