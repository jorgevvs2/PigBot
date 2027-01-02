from collections.abc import Iterable
from datetime import date
from decimal import Decimal

import pytest

from app.domain.cards import is_card
from app.domain.enums import EntryKind
from app.domain.money import MoneyMonth, money_timeline, voucher_month
from app.domain.months import add_months
from app.domain.schedule import counted_occurrence, counting_shift
from app.domain.summary import VoucherCredit, VoucherRules
from tests.fakes import FakeEntry

SEP, OCT, NOV, DEC = (date(2026, month, 1) for month in (9, 10, 11, 12))
JAN, FEB, MAR = (date(2027, month, 1) for month in (1, 2, 3))
TODAY = date(2026, 10, 18)


def income(amount: str, month: date = OCT, day: int = 5, **changes) -> FakeEntry:
    return FakeEntry(EntryKind.INCOME, Decimal(amount), start_month=month, day=day, **changes)


def salary(amount: str, month: date = OCT, day: int = 5, **changes) -> FakeEntry:
    values = {"start_month": month, "day": day, "category": "Salário", **changes}
    return FakeEntry(EntryKind.FIXED_INCOME, Decimal(amount), **values)


def expense(amount: str, month: date = OCT, **changes) -> FakeEntry:
    return FakeEntry(EntryKind.SINGLE, Decimal(amount), start_month=month, **changes)


def confirmed(*entries: FakeEntry) -> set:
    return {(entry.id, entry.start_month) for entry in entries}


def month_of(
    entries: Iterable[FakeEntry], month: date = OCT, today: date = TODAY, settled=frozenset()
) -> MoneyMonth:
    return money_timeline(entries, set(settled), month, today)[month]


# When a purchase counts


@pytest.mark.parametrize(
    ("method", "expected"),
    [
        ("Nubank", True),
        ("Itaú", True),
        ("Cartão da loja", True),
        ("Pix", False),
        ("Alelo", False),
        ("Outro", False),
        (None, False),
    ],
)
def test_cards_include_the_ones_created_on_the_site(method: str | None, expected: bool) -> None:
    assert is_card(method) is expected


def test_card_purchase_counts_when_it_is_made() -> None:
    bought = FakeEntry(
        EntryKind.SINGLE,
        Decimal("90"),
        start_month=NOV,
        payment_method="Nubank",
        occurred_on=date(2026, 10, 10),
    )
    assert counted_occurrence(bought, OCT) == NOV
    assert counted_occurrence(bought, NOV) is None


def test_each_installment_counts_once() -> None:
    bought = FakeEntry(
        EntryKind.INSTALLMENT,
        Decimal("50"),
        start_month=NOV,
        total_months=3,
        payment_method="Nubank",
        occurred_on=date(2026, 10, 10),
    )
    months = [add_months(date(2026, 9, 1), n) for n in range(6)]
    assert [m for m in months if counted_occurrence(bought, m)] == [OCT, NOV, DEC]


def test_installments_paid_before_keep_the_same_shift() -> None:
    bought = FakeEntry(
        EntryKind.INSTALLMENT,
        Decimal("50"),
        start_month=NOV,
        total_months=5,
        paid_before=2,
        payment_method="Nubank",
        occurred_on=date(2026, 8, 10),
    )
    assert counting_shift(bought) == 1
    assert counted_occurrence(bought, OCT) == NOV


def test_boleto_counts_when_it_is_due() -> None:
    bill = FakeEntry(
        EntryKind.SINGLE,
        Decimal("90"),
        start_month=NOV,
        payment_method="Boleto",
        occurred_on=date(2026, 10, 10),
    )
    assert counted_occurrence(bill, NOV) == NOV


@pytest.mark.parametrize(
    ("bought_on", "invoice", "counted"),
    [
        (date(2026, 12, 30), FEB, DEC),  # Closed already: two invoices later, across the year.
        (date(2026, 12, 31), JAN, DEC),
        (date(2027, 1, 1), JAN, JAN),
        (date(2027, 1, 31), MAR, JAN),
        (None, JAN, JAN),
        (date(2027, 2, 3), JAN, JAN),  # A date after the invoice never delays the purchase.
    ],
)
def test_card_purchase_near_the_turn_of_the_month(
    bought_on: date | None, invoice: date, counted: date
) -> None:
    bought = expense("90", invoice, payment_method="Nubank", occurred_on=bought_on)
    months = [add_months(NOV, n) for n in range(6)]

    assert {m: counted_occurrence(bought, m) for m in months if counted_occurrence(bought, m)} == {
        counted: invoice
    }


def test_partly_paid_installments_near_the_turn_of_the_month_count_once_each() -> None:
    # Bought on October 31st, first invoice in December. Two of five were already paid.
    bought = FakeEntry(
        EntryKind.INSTALLMENT,
        Decimal("50"),
        start_month=FEB,
        total_months=5,
        paid_before=2,
        payment_method="Nubank",
        occurred_on=date(2026, 10, 31),
    )
    months = [add_months(OCT, n) for n in range(9)]
    counted = {m: counted_occurrence(bought, m) for m in months if counted_occurrence(bought, m)}

    assert counted == {DEC: FEB, JAN: MAR, FEB: date(2027, 4, 1)}
    timeline = money_timeline([bought], set(), MAR, date(2027, 3, 10))
    assert [(m, money.installments) for m, money in timeline.items()] == [
        (DEC, 50),
        (JAN, 50),
        (FEB, 50),
        (MAR, 0),
    ]


def test_fixed_card_expense_ends_as_early_as_it_starts() -> None:
    course = FakeEntry(
        EntryKind.FIXED,
        Decimal("40"),
        start_month=NOV,
        total_months=3,
        payment_method="Nubank",
        occurred_on=date(2026, 10, 10),
    )
    months = [add_months(SEP, n) for n in range(6)]

    assert [counted_occurrence(course, m) for m in months] == [None, NOV, DEC, JAN, None, None]


# The money we have


def test_money_of_the_design() -> None:
    bought = FakeEntry(
        EntryKind.INSTALLMENT,
        Decimal("600"),
        start_month=NOV,
        total_months=2,
        category="Casa",
        payment_method="Nubank",
        occurred_on=date(2026, 10, 10),
    )
    rent = FakeEntry(EntryKind.FIXED, Decimal("1500"), start_month=OCT, category="Casa", day=28)
    saving = FakeEntry(EntryKind.CONTRIBUTION, Decimal("200"), start_month=OCT)
    entries = [
        income("420", SEP),
        salary("3800", day=5),
        salary("2400", day=20),
        income("300", day=10),
        saving,
        rent,
        bought,
        expense("760", category="Mercado"),
    ]

    money = month_of(entries, settled=confirmed(saving))

    assert money == MoneyMonth(
        month=OCT,
        carried=Decimal("420"),
        salary=Decimal("3800"),
        salary_pending=Decimal("2400"),
        extra=Decimal("300"),
        saved=Decimal("200"),
        fixed=Decimal("1500"),
        installments=Decimal("600"),
        single=Decimal("760"),
        by_category={"Casa": Decimal("2100"), "Mercado": Decimal("760")},
        forecast=False,
    )
    assert (money.received, money.spent, money.balance) == (4100, 2860, 1460)


@pytest.mark.parametrize(
    ("today", "received", "pending"),
    [(date(2026, 10, 19), 0, 2400), (date(2026, 10, 20), 2400, 0)],
)
def test_salary_enters_on_its_day(today: date, received: int, pending: int) -> None:
    money = month_of([salary("2400", day=20)], today=today)

    assert (money.salary, money.salary_pending, money.balance) == (received, pending, received)


@pytest.mark.parametrize(("today", "received"), [(date(2027, 2, 27), 0), (date(2027, 2, 28), 2400)])
def test_salary_of_day_31_enters_on_the_last_day_of_a_short_month(
    today: date, received: int
) -> None:
    assert month_of([salary("2400", FEB, day=31)], FEB, today).salary == received


def test_income_with_its_own_date_enters_on_it() -> None:
    gift = income("50", day=1, occurred_on=date(2026, 10, 20))

    assert month_of([gift]).balance == 0
    assert month_of([gift], today=date(2026, 10, 20)).extra == 50


def test_what_is_left_goes_to_the_next_month() -> None:
    entries = [income("1000", SEP), expense("300.10", SEP), expense("200", OCT)]

    timeline = money_timeline(entries, set(), OCT, TODAY)

    assert list(timeline) == [SEP, OCT]
    assert timeline[SEP].carried == 0
    assert timeline[SEP].balance == timeline[OCT].carried == Decimal("699.90")
    assert timeline[OCT].balance == Decimal("499.90")


def test_negative_balance_goes_to_the_next_month() -> None:
    entries = [expense("300", SEP), income("100", OCT)]

    money = month_of(entries)

    assert (money.carried, money.balance) == (-300, -200)


def test_month_without_entries_keeps_the_balance() -> None:
    timeline = money_timeline([income("100", date(2026, 7, 1))], set(), OCT, TODAY)

    assert len(timeline) == 4
    assert timeline[OCT].carried == timeline[OCT].balance == 100


def test_future_month_expects_every_salary() -> None:
    entries = [
        salary("3800", day=5),
        salary("2400", day=20),
        FakeEntry(EntryKind.FIXED, Decimal("1000"), start_month=OCT),
    ]

    timeline = money_timeline(entries, set(), DEC, TODAY)

    october, november, december = timeline.values()
    assert (october.forecast, november.forecast, december.forecast) == (False, True, True)
    assert (october.balance, october.salary_pending) == (2800, 2400)
    assert (november.carried, november.salary, november.salary_pending) == (5200, 6200, 0)
    assert november.balance == december.carried == 10400
    assert december.balance == 15600


def test_extra_money_that_did_not_arrive_is_not_lost_in_the_forecast() -> None:
    late = income("50", SEP, occurred_on=date(2026, 10, 25))
    timeline = money_timeline([late, income("30", OCT, day=30)], set(), NOV, TODAY)

    assert timeline[OCT].balance == 0
    assert timeline[OCT].salary_pending == 30
    assert timeline[NOV].carried == 80


def test_other_people_and_voucher_stay_out() -> None:
    entries = [
        income("100"),
        expense("70", SEP, person="Vizinho"),
        expense("40", person="Vizinho", payment_method="Nubank"),
        expense("30", SEP, payment_method="Alelo"),
    ]

    timeline = money_timeline(entries, set(), OCT, TODAY)

    assert list(timeline) == [OCT]
    assert (timeline[OCT].spent, timeline[OCT].by_category) == (0, {})
    assert timeline[OCT].balance == 100


def test_accumulated_money_does_not_leave_the_month() -> None:
    accumulated = FakeEntry(EntryKind.OPENING_BALANCE, Decimal("5000"), start_month=SEP)
    earned = FakeEntry(EntryKind.YIELD, Decimal("7"), start_month=SEP)
    entries = [accumulated, earned, income("100")]

    timeline = money_timeline(entries, confirmed(accumulated, earned), OCT, TODAY)

    assert list(timeline) == [OCT]
    assert (timeline[OCT].saved, timeline[OCT].balance) == (0, 100)


def test_only_confirmed_savings_leave_the_month() -> None:
    saving = FakeEntry(EntryKind.CONTRIBUTION, Decimal("100"), start_month=OCT)
    invested = FakeEntry(EntryKind.INVESTMENT, Decimal("60"), start_month=OCT)
    redeemed = FakeEntry(EntryKind.REDEMPTION, Decimal("20"), start_month=OCT)
    planned = FakeEntry(EntryKind.CONTRIBUTION, Decimal("999"), start_month=SEP)
    entries = [income("500"), saving, invested, redeemed, planned]

    timeline = money_timeline(entries, confirmed(saving, invested, redeemed), OCT, TODAY)

    assert list(timeline) == [OCT]
    assert (timeline[OCT].saved, timeline[OCT].balance) == (140, 360)


def test_timeline_starts_when_the_first_purchase_was_made() -> None:
    bought = expense("90", NOV, payment_method="Nubank", occurred_on=date(2026, 9, 30))

    assert list(money_timeline([bought], set(), OCT, TODAY)) == [SEP, OCT]
    assert money_timeline([bought], set(), date(2026, 8, 1), TODAY) == {}
    assert money_timeline([], set(), OCT, TODAY) == {}


# Voucher


def test_voucher_credit_enters_alone() -> None:
    rules = VoucherRules(OCT, Decimal("92"), Decimal("600"), 1)
    lunch = expense("280", payment_method="Alelo")

    voucher = voucher_month(rules, {}, [lunch, expense("50")], OCT, TODAY)

    assert voucher is not None
    assert (voucher.carried, voucher.credit, voucher.spent) == (92, 600, 280)
    assert (voucher.credit_received, voucher.credit_day) == (True, 1)
    assert voucher.balance == 412
    assert voucher_month(rules, {}, [lunch], SEP, TODAY) is None


@pytest.mark.parametrize(
    ("today", "received", "balance"),
    [(date(2027, 2, 27), False, 10), (date(2027, 2, 28), True, 510)],
)
def test_voucher_credit_of_day_31_in_a_short_month(
    today: date, received: bool, balance: int
) -> None:
    rules = VoucherRules(FEB, Decimal("10"), Decimal("500"), 31)
    # Marked as received by hand, which no longer matters.
    credits = {FEB: VoucherCredit(Decimal("500"), not received)}

    voucher = voucher_month(rules, credits, [], FEB, today)

    assert (voucher.credit, voucher.credit_received, voucher.balance) == (500, received, balance)


def test_voucher_keeps_the_adjusted_credit_and_what_is_left() -> None:
    rules = VoucherRules(SEP, Decimal("0"), Decimal("500"), 1)
    credits = {SEP: VoucherCredit(Decimal("450"), False)}
    entries = [
        expense("100", SEP, payment_method="Alelo"),
        expense("20", SEP, payment_method="Alelo", person="Vizinho"),
    ]

    october = voucher_month(rules, credits, entries, OCT, TODAY)

    assert (october.carried, october.credit, october.balance) == (330, 500, 830)


def test_voucher_forecast_expects_every_credit() -> None:
    rules = VoucherRules(OCT, Decimal("92"), Decimal("600"), 25)

    october, november, december = (voucher_month(rules, {}, [], m, TODAY) for m in (OCT, NOV, DEC))

    assert (october.balance, october.credit_received) == (92, False)
    assert (november.carried, november.balance, november.credit_received) == (692, 1292, False)
    assert (december.carried, december.balance) == (1292, 1892)
