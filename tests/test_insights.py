from datetime import date
from decimal import Decimal

import pytest

from app.domain.enums import EntryKind
from app.domain.insights import Mood, RemarkKind, daily_amount, find_mood, find_remarks
from app.domain.money import MoneyMonth, money_timeline
from tests.fakes import FakeEntry

SEP, OCT, NOV = (date(2026, month, 1) for month in (9, 10, 11))
TODAY = date(2026, 10, 18)
LIMITS = {
    "Casa": Decimal(1300),
    "Mercado": Decimal(700),
    "Transporte": Decimal(400),
    "Lazer": Decimal(300),
    "Pets": Decimal(250),
    "Saúde": Decimal(250),
}
SEPTEMBER = {"Casa": 1210, "Mercado": 610, "Transporte": 420, "Lazer": 380, "Pets": 240}
OCTOBER = {"Casa": 1210, "Mercado": 540, "Transporte": 390, "Lazer": 310, "Pets": 230}


@pytest.mark.parametrize(
    ("balance", "received", "carried", "spent", "mood"),
    [
        ("1460", "4100", "420", "2860", "calm"),
        ("180", "4100", "0", "3920", "sad"),
        ("410", "4100", "0", "3690", "sad"),
        ("410.01", "4100", "0", "3689.99", "neutral"),
        ("1025", "4100", "0", "3075", "neutral"),
        ("2460", "4100", "0", "1640", "calm"),
        ("2460.01", "4100", "0", "1639.99", "happy"),
        ("0", "4100", "0", "4100", "scared"),
        ("-5", "4100", "0", "4105", "scared"),
        ("0", "0", "0", "0", "calm"),
        ("420", "0", "420", "0", "calm"),
        ("-50", "0", "-50", "0", "scared"),
        ("100", "0", "1000", "900", "sad"),
        ("3000", "4100", "0", "1100", "happy"),
        # Only a redemption brought money in.
        ("400", "0", "0", "100", "happy"),
        ("40", "0", "-360", "100", "calm"),
    ],
)
def test_mood(balance: str, received: str, carried: str, spent: str, mood: str) -> None:
    found = find_mood(
        balance=Decimal(balance),
        received=Decimal(received),
        carried=Decimal(carried),
        spent=Decimal(spent),
    )
    assert found is Mood(mood)


@pytest.mark.parametrize(
    ("balance", "today", "amount"),
    [
        ("1460", date(2026, 10, 18), 112),
        ("1460", date(2026, 10, 30), 1460),
        ("1460.90", date(2026, 10, 31), 1460),
        ("280", date(2027, 2, 14), 20),
        ("5", date(2026, 10, 18), 0),
    ],
)
def test_daily_amount(balance: str, today: date, amount: int) -> None:
    assert str(daily_amount(Decimal(balance), today)) == f"{amount}.00"


def money(
    month: date, spent: dict[str, int], *, carried: str = "0", received: str = "4100"
) -> MoneyMonth:
    zero = Decimal(0)
    return MoneyMonth(
        month=month,
        carried=Decimal(carried),
        salary=Decimal(received),
        salary_pending=zero,
        extra=zero,
        saved=zero,
        fixed=zero,
        installments=zero,
        single=Decimal(sum(spent.values())),
        by_category={category: Decimal(amount) for category, amount in spent.items()},
        forecast=month > TODAY,
    )


def remarks(
    *months: MoneyMonth, limits: dict[str, Decimal] | None = None, month: date = OCT
) -> list[tuple]:
    timeline = {item.month: item for item in months}
    found = find_remarks(month, timeline, limits or {}, TODAY)
    return [(r.kind.value, r.category, r.amount, r.month) for r in found]


def test_remarks_of_the_design() -> None:
    october = money(OCT, OCTOBER | {"Saúde": 180}, carried="220")
    assert october.balance == 1460
    assert remarks(money(SEP, SEPTEMBER | {"Saúde": 190}), october, limits=LIMITS) == [
        ("over_limit", "Lazer", 10, None),
        ("per_day", None, 112, None),
        ("less_than_before", "Mercado", 70, SEP),
    ]


def test_at_most_three_remarks_by_weight() -> None:
    limits = {"Casa": Decimal(100), "Lazer": Decimal(100), "Pets": Decimal(100)}
    october = money(OCT, {"Casa": 110, "Lazer": 300, "Pets": 99})
    found = remarks(money(SEP, {"Casa": 200}), october, limits=limits)
    # 190 and 95, then 92 for what grew the most. What is left per day, 88, stays out.
    assert found == [
        ("over_limit", "Lazer", 200, None),
        ("over_limit", "Casa", 10, None),
        ("more_than_before", "Lazer", 300, SEP),
    ]


def test_near_limit_is_only_for_the_current_month() -> None:
    limits = {"Casa": Decimal(100)}
    near = ("near_limit", "Casa", 4, None)
    assert near in remarks(money(OCT, {"Casa": 96}), limits=limits)
    assert near not in remarks(money(OCT, {"Casa": 95}), limits=limits)
    assert remarks(money(NOV, {"Casa": 96}), limits=limits, month=NOV) == []


def test_money_that_is_over_comes_first() -> None:
    assert remarks(money(OCT, {"Casa": 4100})) == [("out_of_money", None, None, None)]


def test_closed_month() -> None:
    months = money(SEP, {"Casa": 1000}), money(OCT, {"Casa": 10})
    august = money(date(2026, 8, 1), {"Casa": 1200})
    assert remarks(august, *months, month=SEP) == [
        ("month_closed", None, 3100, OCT),
        ("less_than_before", None, 200, date(2026, 8, 1)),
    ]
    assert remarks(*months, month=SEP) == [("month_closed", None, 3100, OCT)]


def test_nothing_to_say_without_entries() -> None:
    for month in (SEP, OCT, NOV):
        assert remarks(month=month) == []
    idle = money(OCT, {}, received="0")
    assert remarks(idle) == []


def test_future_month_does_not_compare_nor_divide() -> None:
    assert remarks(money(OCT, {"Casa": 10}), money(NOV, {"Casa": 90}), month=NOV) == []


def test_remarks_use_what_the_timeline_counts() -> None:
    bought = FakeEntry(EntryKind.SINGLE, Decimal(90), start_month=OCT, category="Lazer")
    timeline = money_timeline([bought], set(), OCT, TODAY)
    [over, *_] = find_remarks(OCT, timeline, {"Lazer": Decimal(50)}, TODAY)
    # Without money the month is over, 99, but 40 above a limit of 50 weighs 130.
    assert (over.kind, over.amount) == (RemarkKind.OVER_LIMIT, 40)
