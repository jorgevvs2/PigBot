"""What the year page shows. Every month comes from the same timeline as the month pages."""

import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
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
    ended: bool = False  # Nothing more of it from the current month on, or in December.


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
        # With what ended, it would be above any real month: two jobs, or two rents.
        return sum(
            (line.monthly for line in self.lines if not line.separate and not line.ended), ZERO
        )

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
    text = _plain(description)
    # "Wi-Fi" is one word, and "água-luz" is two.
    words = {*re.findall(r"\w+", text), *re.findall(r"\w+", text.replace("-", ""))}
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
    """A line while its entries are read."""

    def __init__(self, name: str, icon: str) -> None:
        self.name, self.icon = name.strip(), icon
        self.expected: dict[date, Decimal] = defaultdict(lambda: ZERO)
        self.came: dict[date, Decimal] = defaultdict(lambda: ZERO)

    def add(self, month: date, amount: Decimal, came: bool) -> None:
        self.expected[month] += amount
        if came:
            self.came[month] += amount

    def line(self, elapsed: int | None = None, *, separate: bool = False) -> Line:
        """Without the elapsed months, it has its own: from the first to the last that came."""
        until_today = sum(self.came.values(), ZERO)
        if not self.came:
            monthly = self.expected[min(self.expected)]
        else:
            own = months_between(min(self.came), max(self.came)) + 1
            monthly = _per_month(until_today, elapsed or own)
        return Line(
            name=self.name,
            icon=self.icon,
            until_today=until_today,
            monthly=monthly,
            until_december=sum(self.expected.values(), ZERO),
            separate=separate,
        )


type _Scheduled = tuple[EntryLike, list[date]]  # An entry and its months in the year.


def _without_overlap(entries: Iterable[_Scheduled]) -> list[list[_Scheduled]]:
    """The entries of each line. Two that share a month are never together."""
    # When two end and two begin, the larger one goes on with the larger one.
    ordered = sorted(entries, key=lambda item: (item[1][0], -item[0].amount, str(item[0].id)))
    lines: list[list[_Scheduled]] = []
    for entry, its_months in ordered:
        line = next((line for line in lines if line[-1][1][-1] < its_months[0]), None)
        if line is None:
            lines.append(line := [])
        line.append((entry, its_months))
    return lines


def _tally(name: str, icon: str, entries: Iterable[_Scheduled], today: date) -> _Tally:
    tally = _Tally(name, icon)
    for entry, its_months in entries:
        for month in its_months:
            tally.add(month, entry.amount, already_counts(entry, month, today))
    return tally


def _spread_line(
    name: str, icon: str, entries: Iterable[_Scheduled], elapsed: int, today: date
) -> Line:
    """For what comes only once: a part in each month of the year, and nothing before its day."""
    line = _tally(name, icon, entries, today).line(elapsed)
    return line if line.until_today else replace(line, monthly=ZERO)


def _same_names(entries: Iterable[_Scheduled]) -> Iterator[list[_Scheduled]]:
    """The entries of each line, by name."""
    by_name: dict[str, list[_Scheduled]] = defaultdict(list)
    for item in entries:
        by_name[_plain(item[0].description)].append(item)
    for _, same_name in sorted(by_name.items()):
        yield from _without_overlap(same_name)


def _repeating_lines(entries: Iterable[_Scheduled], today: date) -> list[Line]:
    """One for each salary or fixed expense."""
    lines = []
    for together in _same_names(entries):
        newest, its_months = together[-1]
        income = newest.kind in INCOME_KINDS
        icon = "trabalho" if income else expense_icon(newest.description, newest.category)
        december = its_months[-1].replace(month=12)
        lines.append(
            replace(
                _tally(newest.description, icon, together, today).line(),
                ended=its_months[-1] < min(first_day(today), december),
            )
        )
    return lines


def _largest_first(lines: Iterable[Line]) -> list[Line]:
    """From the largest until December, then by name."""
    return sorted(lines, key=lambda line: (-line.until_december, _plain(line.name)))


def _voucher_lines(
    voucher: tuple[VoucherRules, Mapping[date, VoucherCredit]] | None,
    months: Sequence[date],
    today: date,
) -> list[Line]:
    if voucher is None:
        return []
    rules, credits = voucher
    tally = _Tally("Vale-alimentação", "vale")
    for month in months:
        if month >= rules.start_month:
            tally.add(month, *voucher_credit(rules, credits, month, today))
    return [tally.line(separate=True)] if any(tally.expected.values()) else []


def _groups(
    entries: Iterable[EntryLike],
    voucher: tuple[VoucherRules, Mapping[date, VoucherCredit]] | None,
    months: Sequence[date],
    elapsed: int,
    today: date,
) -> list[Group]:
    """Salaries, extra money and the voucher; the installments before the other expenses."""
    salaries: list[_Scheduled] = []
    one_off: list[_Scheduled] = []
    extra: list[_Scheduled] = []
    installments: list[_Scheduled] = []
    home: list[_Scheduled] = []
    other: list[_Scheduled] = []
    for entry in entries:
        its_months = [month for month in months if counted_occurrence(entry, month) is not None]
        if not its_months:
            continue
        if entry.kind is EntryKind.FIXED_INCOME:
            salaries.append((entry, its_months))
        elif entry.kind is EntryKind.INCOME:
            (one_off if is_salary(entry) else extra).append((entry, its_months))
        elif entry.kind is EntryKind.INSTALLMENT:
            installments.append((entry, its_months))
        elif entry.kind is EntryKind.FIXED:
            (home if entry.category == Category.HOME else other).append((entry, its_months))

    once = [
        _spread_line(together[-1][0].description, "trabalho", together, elapsed, today)
        for together in _same_names(one_off)
    ]
    extra_lines = (
        [_spread_line("Dinheiro extra", "dinheiro", extra, elapsed, today)] if extra else []
    )
    plans = (
        [_tally("Parcelas", "parcelas", installments, today).line(elapsed)] if installments else []
    )
    return [
        Group(
            GroupKey.INCOME,
            [
                *_largest_first([*_repeating_lines(salaries, today), *once]),
                *extra_lines,
                *_voucher_lines(voucher, months, today),
            ],
        ),
        Group(GroupKey.HOME, _largest_first(_repeating_lines(home, today))),
        Group(GroupKey.OTHER, [*plans, *_largest_first(_repeating_lines(other, today))]),
    ]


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
    # After today or, for a future year, from its January. A past year has none.
    before = max(current, add_months(months[0], -1))
    upcoming = [add_months(before, number) for number in range(1, NEXT_MONTHS + 1)]
    if current > months[-1]:
        upcoming = []

    timeline = money_timeline(entries, settled, max([months[-1], *upcoming]), today)

    def money_of(month: date) -> MoneyMonth:
        return timeline.get(month) or empty_month(month, today)

    monies = [money_of(month) for month in months]
    passed = [money for money in monies if money.month <= current]
    # Months before the first record would only lower the averages.
    elapsed = sum(money.month in timeline for money in passed)
    spent = sum((money.spent for money in passed), ZERO)
    installments = sum((money.installments for money in passed), ZERO)
    closed = [
        MonthAmount(money.month, money.spent)
        for money in passed
        if money.month < current and money.spent
    ]
    if len(closed) < 2:
        closed = []  # Nothing to compare.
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
