"""What the year page shows. Every month comes from the same timeline as the month pages."""

import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import NamedTuple

from app.domain.enums import INCOME_KINDS, Category, EntryKind
from app.domain.money import (
    MoneyMonth,
    already_counts,
    counts_as_money,
    empty_month,
    is_salary,
    money_timeline,
    pending_refunds,
    voucher_credit,
)
from app.domain.months import add_months, first_day, months_between
from app.domain.schedule import EntryLike, counted_occurrence
from app.domain.summary import ZERO, Settled, VoucherCredit, VoucherRules

NEXT_MONTHS = 3

# Words of a description that say more than the category does. Without accents.
_WORD_ICONS = {
    "energia": ("energia", "luz", "eletricidade"),
    "agua": ("agua", "saneamento"),
    "internet": ("internet", "wifi", "fibra"),
    "academia": ("academia", "gym", "crossfit", "pilates", "musculacao"),
    "tv": ("streaming", "tv", "netflix", "spotify", "disney", "hbo", "youtube", "globoplay"),
}
_CATEGORY_ICONS = {
    Category.HOME: "casa",
    Category.GROCERIES: "mercado",
    Category.TRANSPORT: "transporte",
    Category.LEISURE: "lazer",
    Category.PETS: "pets",
    Category.HEALTH: "saude",
}
_OTHER_ICON = "pontos"


class GroupKey(StrEnum):
    INCOME = "income"
    HOME = "home"
    OTHER = "other"


class MonthState(StrEnum):
    CLOSED = "closed"
    CURRENT = "current"
    FORECAST = "forecast"


class MonthAmount(NamedTuple):
    month: date
    amount: Decimal


@dataclass(frozen=True)
class Line:
    name: str
    icon: str
    until_today: Decimal
    monthly: Decimal
    until_december: Decimal
    separate: bool = False


@dataclass(frozen=True)
class Group:
    key: GroupKey
    lines: list[Line]

    def _total(self, name: str) -> Decimal:
        return sum((getattr(line, name) for line in self.lines if not line.separate), ZERO)

    @property
    def until_today(self) -> Decimal:
        return self._total("until_today")

    @property
    def monthly(self) -> Decimal:
        return self._total("monthly")

    @property
    def until_december(self) -> Decimal:
        return self._total("until_december")


@dataclass(frozen=True)
class YearMonth:
    money: MoneyMonth
    state: MonthState
    free: Decimal | None


@dataclass(frozen=True)
class YearCategory:
    category: str
    total: Decimal
    percent: int
    monthly: Decimal


@dataclass(frozen=True)
class UpcomingMonth:
    month: date
    free: Decimal
    committed: Decimal


@dataclass(frozen=True)
class YearOverview:
    carried: Decimal
    received: Decimal
    fixed: Decimal
    installments: Decimal
    single: Decimal
    saved: Decimal
    average: Decimal
    installments_average: Decimal
    most_expensive: MonthAmount | None
    cheapest: MonthAmount | None
    installment_share: int
    receivable: Decimal
    groups: list[Group]
    months: list[YearMonth]
    categories: list[YearCategory]
    upcoming: list[UpcomingMonth]

    @property
    def spent(self) -> Decimal:
        return self.fixed + self.installments + self.single

    @property
    def balance(self) -> Decimal:
        return self.carried + self.received - self.saved - self.spent


def _plain(text: str) -> str:
    """Without accents, letter case and outer spaces, to compare and to sort."""
    decomposed = unicodedata.normalize("NFD", text.strip().casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def expense_icon(description: str, category: str) -> str:
    words = set(re.findall(r"\w+", _plain(description)))
    for icon, known in _WORD_ICONS.items():
        if words.intersection(known):
            return icon
    return _CATEGORY_ICONS.get(category, _OTHER_ICON)


def shares(amounts: Sequence[Decimal]) -> list[int]:
    """Whole percentages that add up to 100. What rounding down leaves goes to the largest rests."""
    total = sum(amounts, ZERO)
    if not total:
        return [0] * len(amounts)
    parts = [divmod(amount * 100, total) for amount in amounts]
    percents = [int(whole) for whole, _ in parts]
    by_rest = sorted(range(len(parts)), key=lambda index: -parts[index][1])
    for index in by_rest[: 100 - sum(percents)]:
        percents[index] += 1
    return percents


def _per_month(total: Decimal, months: int) -> Decimal:
    return (total / months).quantize(ZERO, ROUND_HALF_UP) if months else ZERO


def _free(money: MoneyMonth) -> Decimal:
    """What is left of the expected salaries. What came from before is not in it."""
    return money.salary - _committed(money)


def _committed(money: MoneyMonth) -> Decimal:
    return money.fixed + money.installments


class _Tally:
    """A line while the year is read, from January to December."""

    def __init__(self) -> None:
        self.name = self.icon = ""
        self.until_today = self.until_december = self.first = ZERO
        self.first_month: date | None = None

    def add(self, name: str, icon: str, month: date, amount: Decimal, counts: bool) -> None:
        # The newest entry names the line.
        self.name, self.icon = name.strip(), icon
        self.until_december += amount
        if counts:
            self.until_today += amount
        if self.first_month in (None, month):
            self.first_month = month
            self.first += amount

    def line(self, elapsed: int, *, separate: bool = False) -> Line:
        average = _per_month(self.until_today, elapsed)
        return Line(
            name=self.name,
            icon=self.icon,
            until_today=self.until_today,
            monthly=average if self.until_today else self.first,
            until_december=self.until_december,
            separate=separate,
        )


def _place(entry: EntryLike) -> tuple[GroupKey, int, str, str]:
    """Its group, and the position, the name and the icon of its line there."""
    name = entry.description
    if entry.kind in INCOME_KINDS:
        if is_salary(entry):
            return GroupKey.INCOME, 0, name, "trabalho"
        return GroupKey.INCOME, 1, "Dinheiro extra", "dinheiro"
    if entry.kind is EntryKind.INSTALLMENT:
        return GroupKey.OTHER, 0, "Parcelas", "parcelas"
    group = GroupKey.HOME if entry.category == Category.HOME else GroupKey.OTHER
    return group, 1, name, expense_icon(name, entry.category)


def _groups(
    entries: Iterable[EntryLike],
    voucher: tuple[VoucherRules, Mapping[date, VoucherCredit]] | None,
    months: Sequence[date],
    elapsed: int,
    today: date,
) -> list[Group]:
    """Salaries, extra money and the voucher; the installments before the other expenses.

    Among themselves, from the largest until December, then by name.
    """
    shown = [
        entry
        for entry in entries
        if entry.kind in INCOME_KINDS or entry.kind in (EntryKind.FIXED, EntryKind.INSTALLMENT)
    ]
    tallies: dict[GroupKey, dict[tuple[int, str], _Tally]] = {
        key: defaultdict(_Tally) for key in GroupKey
    }
    for month in months:
        for entry in shown:
            if counted_occurrence(entry, month) is not None:
                group, position, name, icon = _place(entry)
                tallies[group][position, _plain(name)].add(
                    name, icon, month, entry.amount, already_counts(entry, month, today)
                )

    groups = []
    for key, found in tallies.items():
        ordered = sorted(
            found.items(), key=lambda item: (item[0][0], -item[1].until_december, item[0][1])
        )
        groups.append(Group(key, [tally.line(elapsed) for _, tally in ordered]))

    if voucher:
        rules, credits = voucher
        tally = _Tally()
        for month in months:
            if month >= rules.start_month:
                amount, received = voucher_credit(rules, credits, month, today)
                tally.add("Vale-alimentação", "vale", month, amount, received)
        if tally.until_december:
            groups[0].lines.append(tally.line(elapsed, separate=True))
    return groups


def _categories(months: Iterable[MoneyMonth], elapsed: int) -> list[YearCategory]:
    """From the largest, then by name. Only the ones with expenses."""
    totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for money in months:
        for category, spent in money.by_category.items():
            totals[category] += spent
    ordered = sorted(totals.items(), key=lambda item: (-item[1], _plain(item[0])))
    percents = shares([total for _, total in ordered])
    return [
        YearCategory(category, total, percent, _per_month(total, elapsed))
        for (category, total), percent in zip(ordered, percents, strict=True)
    ]


def _state(month: date, today: date) -> MonthState:
    if month > today:
        return MonthState.FORECAST
    return MonthState.CURRENT if month == first_day(today) else MonthState.CLOSED


def year_overview(
    entries: Sequence[EntryLike],
    settled: Settled,
    reimbursed: Settled,
    voucher: tuple[VoucherRules, Mapping[date, VoucherCredit]] | None,
    year: int,
    today: date,
) -> YearOverview:
    """The totals stop today. The lists are empty when no entry counts in the year."""
    current = first_day(today)
    months = [date(year, number, 1) for number in range(1, 13)]
    elapsed = max(0, min(12, months_between(months[0], current) + 1))
    # After today or, for a future year, from its January. A past year has none.
    before = max(current, add_months(months[0], -1))
    upcoming = [add_months(before, number) for number in range(1, NEXT_MONTHS + 1)]
    if current > months[-1]:
        upcoming = []

    timeline = money_timeline(entries, settled, max([months[-1], *upcoming]), today)

    def money_of(month: date) -> MoneyMonth:
        return timeline.get(month) or empty_month(month, today)

    monies = [money_of(month) for month in months]
    passed = monies[:elapsed]
    spent = sum((money.spent for money in passed), ZERO)
    installments = sum((money.installments for money in passed), ZERO)
    closed = [
        MonthAmount(money.month, money.spent)
        for money in passed
        if money.month < current and money.spent
    ]
    empty = not any(
        counted_occurrence(entry, month) is not None for entry in entries for month in months
    )
    counted = [entry for entry in entries if counts_as_money(entry, settled)]
    return YearOverview(
        carried=monies[0].carried,
        received=sum((money.received for money in passed), ZERO),
        fixed=sum((money.fixed for money in passed), ZERO),
        installments=installments,
        single=sum((money.single for money in passed), ZERO),
        saved=sum((money.saved for money in passed), ZERO),
        average=_per_month(spent, elapsed),
        installments_average=_per_month(installments, elapsed),
        # Of two equal months, the first.
        most_expensive=max(closed, key=lambda found: found.amount, default=None),
        cheapest=min(closed, key=lambda found: found.amount, default=None),
        installment_share=shares([installments, spent - installments])[0],
        receivable=sum(
            (
                entry.amount
                for entry, _ in pending_refunds(entries, reimbursed, min(current, months[-1]))
            ),
            ZERO,
        ),
        groups=[] if empty else _groups(counted, voucher, months, elapsed, today),
        months=[]
        if empty
        else [
            YearMonth(money, _state(money.month, today), _free(money) if money.forecast else None)
            for money in monies
        ],
        categories=_categories(passed, elapsed),
        upcoming=[]
        if empty
        else [
            UpcomingMonth(month, _free(money_of(month)), _committed(money_of(month)))
            for month in upcoming
        ],
    )
