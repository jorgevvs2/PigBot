"""The year page: the calculations, and GET /years/{year}/overview."""

from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from app.domain.enums import EXPENSE_CATEGORIES, EntryKind
from app.domain.money import pending_refunds
from app.domain.months import add_months
from app.domain.summary import VoucherCredit, VoucherRules
from app.domain.year import Group, Line, YearOverview, expense_icon, shares, year_overview
from tests.api_helpers import OCTOBER_18, add, add_card, counted_queries, month
from tests.fakes import FakeEntry

D = Decimal
VOUCHER = VoucherRules(date(2026, 1, 1), D(50), D(600), 1)


def entry(
    kind: str, amount: str, start: str = "2026-01", description: str = "Lançamento", **changes: Any
) -> FakeEntry:
    return FakeEntry(
        EntryKind(kind),
        D(amount),
        date.fromisoformat(f"{start}-01"),
        description=description,
        **changes,
    )


def salary(amount: str, start: str = "2026-01", name: str = "Caio", day: int = 5) -> FakeEntry:
    return entry("fixed_income", amount, start, name, category="Salário", day=day)


def overview(
    entries: Iterable[FakeEntry],
    year: int = 2026,
    today: date = OCTOBER_18,
    voucher: tuple | None = None,
    confirmed: bool = True,
) -> YearOverview:
    entries = list(entries)
    settled = {(e.id, e.start_month) for e in entries} if confirmed else set()
    return year_overview(entries, settled, set(), voucher, year, today)


def group(result: YearOverview, key: str) -> Group:
    return next(g for g in result.groups if g.key == key)


def amounts(item: Line | Group) -> tuple[Decimal, Decimal, Decimal]:
    return item.until_today, item.monthly, item.until_december


def test_year_totals_stop_today() -> None:
    result = overview(
        [
            entry("income", "150", "2025-12"),
            salary("3000"),
            salary("800", "2026-10", "Ana", day=20),
            entry("fixed", "1000", category="Casa"),
            entry("single", "500", "2026-10", day=31),
            entry("single", "70", "2026-11"),
            entry("installment", "100", "2026-09", total_months=4),
            entry("contribution", "200", "2026-03", category="Meta: Casa"),
            entry("redemption", "50", "2026-04", category="Investimentos"),
        ]
    )

    assert (result.carried, result.received) == (150, 30_000)
    assert (result.fixed, result.installments, result.single) == (10_000, 200, 500)
    assert (result.spent, result.saved) == (10_700, 150)
    assert result.balance == 150 + 30_000 - 10_700 - 150
    assert result.average == 1070
    assert result.installments_average == 20
    assert result.installment_share == 2  # 1.87%
    assert [m.state for m in result.months] == ["closed"] * 9 + ["current"] + ["forecast"] * 2
    assert result.months[9].money.balance == result.balance


def test_extremes_ignore_the_current_month() -> None:
    spent = {"2026-02": "300", "2026-04": "200", "2026-07": "300", "2026-08": "200"}
    singles = [entry("single", amount, start) for start, amount in spent.items()]
    for current in ("1", "9999"):
        result = overview([*singles, entry("single", current, "2026-10")])
        # The first of the months with the same amount. Months without expenses do not count.
        assert result.most_expensive == (date(2026, 2, 1), 300)
        assert result.cheapest == (date(2026, 4, 1), 200)


def test_extremes_need_two_closed_months() -> None:
    result = overview([entry("single", "90", "2026-10")])
    assert (result.most_expensive, result.cheapest) == (None, None)
    assert result.average == 90
    result = overview([entry("single", "90", "2026-08"), entry("single", "90", "2026-10")])
    assert (result.most_expensive, result.cheapest) == (None, None)


def test_january_has_one_month() -> None:
    january = date(2026, 1, 3)
    result = overview(
        [entry("single", "500", "2025-12"), entry("fixed", "90"), salary("3000")], today=january
    )

    assert (result.carried, result.received, result.spent) == (-500, 0, 90)
    assert (result.balance, result.average) == (-590, 90)
    assert (result.most_expensive, result.cheapest) == (None, None)
    assert [m.state for m in result.months] == ["current"] + ["forecast"] * 11
    assert [u.month.month for u in result.upcoming] == [2, 3, 4]
    assert amounts(group(result, "income")) == (0, 3000, 36_000)


def test_past_year_counts_from_its_first_record() -> None:
    result = overview([entry("single", "120", "2025-12"), entry("fixed", "12", "2025-07")], 2025)

    assert (result.spent, result.average, result.balance) == (192, 32, -192)
    assert {m.state for m in result.months} == {"closed"}
    assert result.most_expensive == (date(2025, 12, 1), 132)
    assert result.cheapest == (date(2025, 7, 1), 12)
    assert result.upcoming == []
    assert amounts(group(result, "other")) == (72, 12, 72)

    # Records from an earlier year: it is full from January.
    result = overview([entry("single", "1", "2024-12"), entry("single", "120", "2025-12")], 2025)
    assert result.average == 10


def test_year_with_only_its_last_month() -> None:
    entries = [
        salary("6000", "2026-12"),
        entry("fixed", "1200", "2026-12", "Aluguel", category="Casa"),
        entry("installment", "300", "2026-12", total_months=5),
        entry("single", "900", "2026-12", category="Mercado"),
        entry("income", "50", "2026-12"),
    ]
    for today in (date(2026, 12, 31), date(2027, 1, 1)):
        result = overview(entries, today=today)
        assert (result.average, result.installments_average) == (2400, 300)
        assert {c.category: c.monthly for c in result.categories} == {
            "Casa": 1200,
            "Mercado": 900,
            "Outras": 300,
        }
        lines = {line.name: line.monthly for g in result.groups for line in g.lines}
        assert lines == {"Caio": 6000, "Dinheiro extra": 50, "Aluguel": 1200, "Parcelas": 300}
        assert (result.most_expensive, result.cheapest) == (None, None)


@pytest.mark.parametrize("start", ["2026-09", "2026-10"])
def test_salary_that_starts_during_the_year(start: str) -> None:
    entries = [salary("3000"), salary("2400", start, "Ana", day=20)]
    arrived = 2400 if start == "2026-09" else 0
    for day, until_today in ((18, arrived), (20, arrived + 2400)):
        result = overview(entries, today=date(2026, 10, day))
        line = group(result, "income").lines[1]
        assert (line.name, line.until_today, line.monthly) == ("Ana", until_today, 2400)


def test_expense_that_ended_keeps_its_amount() -> None:
    gym = entry("fixed", "90", "2026-01", "Academia", total_months=6)
    result = overview([gym, salary("3000")])
    other = group(result, "other")
    assert (amounts(other.lines[0]), other.lines[0].ended) == ((540, 90, 540), True)
    # It is no longer part of a month.
    assert amounts(other) == (540, 0, 540)
    assert result.average == 54


def test_thirteenth_salary_is_spread_over_the_year() -> None:
    december = entry("income", "6000", "2026-12", "13º", category="Salário", day=20)
    for today, until_today, monthly in (
        (OCTOBER_18, 60_000, 0),
        (date(2026, 12, 19), 72_000, 0),
        (date(2026, 12, 20), 78_000, 500),
        (date(2027, 3, 1), 78_000, 500),
    ):
        income = group(overview([salary("6000"), december], today=today), "income")
        assert [(line.name, line.monthly, line.ended) for line in income.lines] == [
            ("Caio", 6000, False),
            ("13º", monthly, False),
        ]
        assert amounts(income) == (until_today, 6000 + monthly, 78_000)

    # One that came in June is still spread, and stays in the sum.
    june = entry("income", "6000", "2026-06", "Bônus", category="Salário")
    income = group(overview([salary("6000"), june], today=date(2027, 3, 1)), "income")
    assert income.monthly == 6500


def test_one_off_salary_never_joins_the_fixed_one() -> None:
    fixed = salary("6000", name="Salário")
    fixed.total_months = 11
    december = entry("income", "1200", "2026-12", "Salário", category="Salário")
    lines = group(overview([fixed, december], today=date(2027, 3, 1)), "income").lines
    assert [(line.monthly, line.ended) for line in lines] == [(6000, True), (100, False)]


@pytest.mark.parametrize("today", [date(2026, 7, 31), OCTOBER_18, date(2027, 3, 1)])
def test_monthly_total_leaves_out_what_ended(today: date) -> None:
    def job(amount: str, start: str, name: str, **changes: Any) -> FakeEntry:
        return entry("fixed_income", amount, start, name, category="Salário", **changes)

    def rent(amount: str, start: str, name: str, **changes: Any) -> FakeEntry:
        return entry("fixed", amount, start, name, category="Casa", **changes)

    entries = [
        job("5000", "2026-01", "Loja", total_months=6),
        job("7000", "2026-07", "Escola"),
        rent("2000", "2026-01", "Aluguel antigo", total_months=6),
        rent("2500", "2026-07", "Aluguel"),
    ]
    result = overview(entries, today=today)
    for key, ended, amount in (("income", 5000, 7000), ("home", 2000, 2500)):
        box = group(result, key)
        assert {(line.monthly, line.ended) for line in box.lines} == {
            (ended, True),
            (amount, False),
        }
        assert box.monthly == amount
        # The other totals still have every line.
        assert box.until_december == 6 * (ended + amount)
        assert box.until_today == sum(line.until_today for line in box.lines)


def test_line_ends_after_its_last_month() -> None:
    course = entry("fixed", "50", "2026-08", "Curso", total_months=3)
    for today, ended in ((OCTOBER_18, False), (date(2026, 11, 1), True), (date(2027, 1, 1), True)):
        assert group(overview([course], today=today), "other").lines[0].ended is ended
    course = entry("fixed", "50", "2027-01", "Curso", total_months=2)
    assert group(overview([course], 2027), "other").lines[0].ended is False


def test_future_year_has_no_average_nor_extremes() -> None:
    result = overview([salary("3000", "2026-10"), entry("fixed", "1000", "2026-10")], 2027)

    assert result.carried == result.months[0].money.carried == 3 * 2000
    assert (result.received, result.spent, result.saved, result.average) == (0, 0, 0, 0)
    assert result.balance == result.carried
    assert (result.most_expensive, result.cheapest) == (None, None)
    assert result.installment_share == 0
    assert result.categories == []
    assert {m.state for m in result.months} == {"forecast"}
    assert [(u.month, u.free) for u in result.upcoming] == [
        (date(2027, number, 1), 2000) for number in (1, 2, 3)
    ]
    assert amounts(group(result, "income").lines[0]) == (0, 3000, 36_000)


def test_year_without_entries() -> None:
    # What comes from other years does not fill it.
    other = entry("single", "90", "2025-03")
    for entries, carried in (([], 0), ([other], -90)):
        for year in (2026, 2027):
            result = overview(entries, year, voucher=(VOUCHER, {}))
            assert (result.carried, result.balance) == (carried, carried)
            assert (result.received, result.spent, result.saved, result.average) == (0, 0, 0, 0)
            assert (result.most_expensive, result.cheapest) == (None, None)
            assert result.installment_share == 0
            for name in ("groups", "months", "categories", "upcoming"):
                assert getattr(result, name) == [], name


def test_voucher_is_shown_but_not_added() -> None:
    credits = {date(2026, 2, 1): VoucherCredit(D(900), True)}
    lunch = entry("fixed", "40", category="Mercado", payment_method="Alelo")
    rules = VoucherRules(date(2026, 1, 1), D(50), D(600), 20)
    result = overview([salary("3000"), lunch], voucher=(rules, credits))

    income = group(result, "income")
    assert [(line.name, line.icon, line.separate) for line in income.lines] == [
        ("Caio", "trabalho", False),
        ("Vale-alimentação", "vale", True),
    ]
    # The credit of October comes on the 20th.
    assert amounts(income.lines[1]) == (8 * 600 + 900, D("633.33"), 11 * 600 + 900)
    assert amounts(income) == (30_000, 3000, 36_000)
    assert result.received == 30_000
    assert result.spent == 0
    assert group(result, "home").lines == group(result, "other").lines == []


def test_voucher_starts_in_its_month() -> None:
    rules = VoucherRules(date(2026, 11, 1), D(0), D(600), 1)
    result = overview([salary("1")], voucher=(rules, {}))
    assert amounts(group(result, "income").lines[1]) == (0, 600, 1200)
    earlier = overview([entry("income", "1", "2025-02")], 2025, voucher=(rules, {}))
    assert [line.name for line in group(earlier, "income").lines] == ["Dinheiro extra"]


def test_next_months_cross_the_year() -> None:
    result = overview([entry("installment", "100", "2026-10", total_months=3)])
    assert [(u.month, u.committed) for u in result.upcoming] == [
        (date(2026, 11, 1), 100),
        (date(2026, 12, 1), 100),
        (date(2027, 1, 1), 0),
    ]


def test_free_money_ignores_what_is_left() -> None:
    result = overview(
        [
            entry("income", "5000", "2026-09"),
            salary("3800"),
            salary("2400", "2026-10", "Ana", day=20),
            entry("fixed", "1480"),
            entry("installment", "430", "2026-11", total_months=1),
            # Neither of them is expected every month.
            entry("income", "70", "2026-11"),
            entry("single", "90", "2026-11"),
        ]
    )
    november = result.upcoming[0]
    assert (november.free, november.committed) == (6200 - 1910, 1910)
    assert [m.free for m in result.months[9:]] == [None, 4290, 4720]


def test_lines_of_each_group() -> None:
    result = overview(
        [
            salary("2400", "2026-10", "Salário da Ana", day=20),
            salary("3240", name="Salário do Caio"),
            entry("income", "500", "2026-07", "Venda do sofá"),
            entry("income", "600", "2026-09", "Presente"),
            entry("fixed", "80", description="Água", category="Casa"),
            entry("fixed", "850", description="Aluguel", category="Casa"),
            entry("fixed", "110", description="Internet", category="Casa"),
            entry("fixed", "42", description="Streaming", category="Lazer"),
            entry("fixed", "90", description="Academia", category="Saúde"),
            entry("installment", "30", "2026-02", "Sofá", category="Casa", total_months=3),
            entry("installment", "10", "2026-10", "Tênis", total_months=3),
            entry("fixed", "70", description="De outra pessoa", category="Casa", person="Edu"),
        ]
    )

    def lines(key: str) -> list[tuple]:
        return [(line.name, line.icon, *amounts(line)) for line in group(result, key).lines]

    assert [g.key for g in result.groups] == ["income", "home", "other"]
    assert lines("income") == [
        ("Salário do Caio", "trabalho", 32_400, 3240, 38_880),
        ("Salário da Ana", "trabalho", 0, 2400, 7200),
        ("Dinheiro extra", "dinheiro", 1100, 110, 1100),
    ]
    assert lines("home") == [
        ("Aluguel", "casa", 8500, 850, 10_200),
        ("Internet", "internet", 1100, 110, 1320),
        ("Água", "agua", 800, 80, 960),
    ]
    assert lines("other") == [
        ("Parcelas", "parcelas", 100, 10, 120),
        ("Academia", "academia", 900, 90, 1080),
        ("Streaming", "tv", 420, 42, 504),
    ]
    assert group(result, "income").until_today == result.received
    bills = group(result, "home").until_today + group(result, "other").until_today
    assert bills == result.fixed + result.installments


def test_line_that_has_not_come_uses_the_amount_of_the_entry() -> None:
    result = overview(
        [
            entry("fixed", "50", "2026-11", "Curso", total_months=1),
            entry("fixed", "60", "2026-12", "Curso"),
            entry("installment", "20", "2026-11", total_months=2),
            entry("installment", "15", "2026-11", total_months=2),
        ]
    )
    assert [(line.name, *amounts(line)) for line in group(result, "other").lines] == [
        ("Parcelas", 0, 35, 70),
        ("Curso", 0, 50, 110),
    ]


def test_extra_money_is_not_monthly_before_it_comes() -> None:
    bonus = entry("income", "5000", "2026-12")
    income = group(overview([salary("3000"), bonus]), "income")
    assert amounts(income.lines[1]) == (0, 0, 5000)
    assert income.monthly == 3000


def test_same_name_at_the_same_time_is_two_lines() -> None:
    first = salary("3000", name="Salário")
    first.total_months = 9
    raised = salary("3300", "2026-10", name="Salário")
    second = salary("2000", name="salario")
    for entries in ([first, raised, second], [second, raised, first]):
        lines = group(overview(entries), "income").lines
        assert [(line.name, *amounts(line)) for line in lines] == [
            ("Salário", 30_300, 3030, 36_900),
            ("salario", 20_000, 2000, 24_000),
        ]


def test_same_name_is_one_line() -> None:
    before = entry("fixed", "100", "2026-01", "agua ", category="Casa", total_months=6)
    now = entry("fixed", "120", "2026-07", "Água", category="Casa")
    for entries in ([before, now], [now, before]):
        [line] = group(overview(entries), "home").lines
        assert (line.name, *amounts(line)) == ("Água", 1080, 108, 1320)


def test_lines_with_the_same_amount_go_by_name() -> None:
    names = ["Zelo", "água", "Banho", "Abajur"]
    entries = [entry("fixed", "10", description=name, category="Casa") for name in names]
    for order in (entries, entries[::-1]):
        lines = group(overview(order), "home").lines
        assert [line.name for line in lines] == ["Abajur", "água", "Banho", "Zelo"]


def test_categories() -> None:
    spent = {"Pets": "100", "Mercado": "100", "Casa": "100.01", "Lazer": "0.01"}
    entries = [entry("single", v, "2026-03", category=c) for c, v in spent.items()]
    for order in (entries, entries[::-1]):
        future = entry("single", "9", "2026-11", category="Saúde")
        result = overview([*order, future, salary("1")])
        assert [(c.category, c.total, c.percent, c.monthly) for c in result.categories] == [
            ("Casa", D("100.01"), 34, D("10.00")),
            ("Mercado", 100, 33, 10),
            ("Pets", 100, 33, 10),
            ("Lazer", D("0.01"), 0, 0),
        ]


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ([13200, 6300, 4150, 3400, 2400, 2000], [42, 20, 13, 11, 8, 6]),  # The design.
        ([1, 1, 1], [34, 33, 33]),
        ([375, 375, 250], [38, 37, 25]),  # Rounding each one would give 101.
        ([5], [100]),
        ([], []),
        ([0, 0], [0, 0]),
    ],
)
def test_shares_add_up_to_100(values: list[int], expected: list[int]) -> None:
    assert shares([D(value) for value in values]) == expected


@pytest.mark.parametrize(
    ("description", "category", "icon"),
    [
        ("Conta de LUZ", "Casa", "energia"),
        ("Energia elétrica", "Casa", "energia"),
        ("Agua", "Casa", "agua"),
        ("Internet/fibra", "Casa", "internet"),
        ("Wi-Fi", "Casa", "internet"),
        ("Água-luz", "Casa", "energia"),
        ("Academia", "Saúde", "academia"),
        ("Netflix", "Lazer", "tv"),
        ("Aguardente", "Lazer", "lazer"),
        ("Aluguel", "Casa", "casa"),
    ],
)
def test_icon_of_a_line(description: str, category: str, icon: str) -> None:
    assert expense_icon(description, category) == icon


def test_every_category_has_an_icon() -> None:
    icons = {c: expense_icon("x", c) for c in EXPENSE_CATEGORIES}
    assert icons["Educação"] == icons["Outras"] == "pontos"
    assert len(set(icons.values())) == len(EXPENSE_CATEGORIES) - 1


def test_receivable_goes_until_today() -> None:
    lent = entry("fixed", "10", "2025-11", person="Edu")
    settled = {(lent.id, date(2025, 11, 1))}

    def receivable(year: int) -> Decimal:
        return year_overview([lent], set(), settled, None, year, OCTOBER_18).receivable

    assert [receivable(year) for year in (2024, 2025, 2026, 2027)] == [0, 10, 110, 110]
    assert len(pending_refunds([lent], settled, date(2026, 10, 1))) == 11


# The API


def year_of(client: TestClient, year: int = 2026) -> dict[str, Any]:
    response = client.get(f"/api/years/{year}/overview")
    assert response.status_code == 200, response.text
    return response.json()


def test_overview_requires_login(anonymous: TestClient) -> None:
    assert anonymous.get("/api/years/2026/overview").status_code == 401


@pytest.mark.usefixtures("october_18")
@pytest.mark.parametrize("year", ["1999", "2101", "x"])
def test_invalid_year_is_refused(client: TestClient, year: str) -> None:
    assert client.get(f"/api/years/{year}/overview").status_code == 422


@pytest.mark.usefixtures("october_18")
def test_empty_overview(client: TestClient) -> None:
    for year in (2000, 2026, 2100):
        assert year_of(client, year) == {
            "year": year,
            "today": "2026-10-18",
            **dict.fromkeys(("carried", "received", "spent", "fixed", "installments"), "0.00"),
            **dict.fromkeys(("single", "saved", "balance", "average"), "0.00"),
            **dict.fromkeys(("installments_average", "receivable"), "0.00"),
            "installment_share": 0,
            "most_expensive": None,
            "cheapest": None,
            **{name: [] for name in ("groups", "months", "categories", "upcoming")},
        }


@pytest.mark.usefixtures("october_18")
def test_overview_agrees_with_every_month(client: TestClient) -> None:
    add_card(client, "Viagens", 25, 5)
    config = {"start_month": "2025-06", "opening_balance": "30", "monthly_credit": "600"}
    assert client.put("/api/voucher", json=config | {"credit_day": 20}).status_code == 200
    card = {"payment_method": "Viagens", "category": "Lazer"}
    add(client, kind="income", category="Outras", amount="900", start_month="2025-11")
    add(client, kind="fixed_income", category="Salário", amount="3000", start_month="2025-12")
    ana = {"category": "Salário", "description": "Ana", "day": 20}
    add(client, kind="fixed_income", amount="800.10", **ana)
    add(client, kind="income", category="Outras", amount="45", day=30)
    add(client, kind="fixed", category="Casa", amount="1480", start_month="2025-12")
    # Bought in December, in the invoice of January or of February.
    add(client, amount="100", occurred_on="2025-12-10", day=5, **card | {"start_month": "2026-01"})
    plan = card | {"kind": "installment", "total_months": 4, "day": 5}
    add(client, amount="33.33", occurred_on="2025-12-28", start_month="2026-02", **plan)
    add(client, amount="50", occurred_on="2026-11-28", start_month="2027-01", **plan)
    add(client, kind="fixed", amount="42", occurred_on="2026-03-28", start_month="2026-05", **card)
    edu = {"person": "Edu", "amount": "70", "start_month": "2026-01"}
    add(client, occurred_on="2025-12-30", reimbursed=True, **edu, **card)
    add(client, kind="installment", total_months=12, **edu)
    add(client, payment_method="Alelo", amount="200", start_month="2026-09")
    save = {"kind": "contribution", "category": "Meta: Casa", "payment_method": None}
    add(client, **save, amount="200", settled=True, start_month="2026-04")
    add(client, **save, amount="999")

    for year in (2025, 2026, 2027):
        result = year_of(client, year)
        months = [month(client, f"{year}-{number:02}") for number in range(1, 13)]
        assert len(result["months"]) == 12
        for found, expected in zip(result["months"], months, strict=True):
            extra = {name: found.pop(name) for name in ("state", "free")}
            assert found == expected["money"]
            assert (extra["state"] == "forecast") is expected["money"]["forecast"]

        elapsed = [m for m in result["months"] if m["month"] <= "2026-10"]
        for name in ("received", "spent", "saved", "fixed", "installments", "single"):
            assert D(result[name]) == sum(D(m[name]) for m in elapsed), name
        assert result["carried"] == months[0]["money"]["carried"]
        last = elapsed[-1] if elapsed else None
        assert result["balance"] == (last["balance"] if last else result["carried"])
        until = months[len(elapsed) - 1] if elapsed else month(client, "2026-10")
        owed = [r for r in until["receivables"] if not r["received"]]
        assert D(result["receivable"]) == sum(D(r["amount"]) for r in owed)

        # The boxes of the page add up to the totals of its top.
        income, home, other = result["groups"]
        assert income["until_today"] == result["received"]
        bills = D(home["until_today"]) + D(other["until_today"])
        assert bills == D(result["fixed"]) + D(result["installments"])
        assert sum(D(c["total"]) for c in result["categories"]) == D(result["spent"])
        for box in result["groups"]:
            for name in ("until_today", "monthly", "until_december"):
                lines = [
                    D(line[name])
                    for line in box["lines"]
                    if not line["separate"] and not (name == "monthly" and line["ended"])
                ]
                assert D(box[name]) == sum(lines)
        expected_income = (D(m["received"]) + D(m["salary_pending"]) for m in result["months"])
        assert D(income["until_december"]) == sum(expected_income)

    assert [D(m["installments"]) for m in year_of(client, 2025)["months"]][-1] == D("33.33")


@pytest.mark.usefixtures("october_18")
def test_overview_has_a_constant_number_of_queries(client: TestClient, engine: Engine) -> None:
    config = {"start_month": "2026-01", "opening_balance": "0", "monthly_credit": "1"}
    client.put("/api/voucher", json=config | {"credit_day": 1})

    def queries() -> int:
        with counted_queries(engine) as found:
            year_of(client)
        return len(found)

    before = queries()
    for start in ("2020-01", "2026-01", "2026-08"):
        add(client, kind="fixed", start_month=start, settled=True)
        add(client, kind="installment", total_months=9, start_month=start, person="Edu")
    assert queries() == before <= 10


def test_months_after_the_last_year_are_read() -> None:
    result = overview([salary("1")], 2100, today=date(2100, 12, 5))
    assert [u.month for u in result.upcoming] == [
        add_months(date(2100, 12, 1), number) for number in (1, 2, 3)
    ]
