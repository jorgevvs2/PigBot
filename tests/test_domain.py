from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import pytest

from app.domain.enums import (
    EXPENSE_CATEGORIES,
    RETIRED_CATEGORIES,
    EntryKind,
    current_category,
    goal_category,
)
from app.domain.months import add_months, due_date, parse_month
from app.domain.schedule import installment_number, last_month, occurrence_date, occurrence_offset
from app.domain.summary import (
    VoucherCredit,
    VoucherRules,
    invested_balance,
    saved_by_category,
    summarize_month,
    voucher_balance,
)

DEC, JAN, FEB = date(2026, 12, 1), date(2027, 1, 1), date(2027, 2, 1)


@dataclass
class FakeEntry:
    kind: EntryKind
    amount: Decimal
    start_month: date = DEC
    total_months: int | None = None
    paid_before: int = 0
    category: str = "Outras"
    payment_method: str | None = "Pix"
    person: str | None = None
    day: int = 5
    occurred_on: date | None = None
    id: UUID = field(default_factory=uuid4)


def test_installments_count_only_what_is_left() -> None:
    phone = FakeEntry(EntryKind.INSTALLMENT, Decimal("200"), total_months=12, paid_before=5)

    assert occurrence_offset(phone, date(2026, 11, 1)) is None
    assert installment_number(phone, DEC) == 6
    assert last_month(phone) == date(2027, 6, 1)
    assert installment_number(phone, date(2027, 6, 1)) == 12
    assert occurrence_offset(phone, date(2027, 7, 1)) is None


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"occurred_on": date(2026, 12, 20), "payment_method": "Nubank"}, date(2026, 12, 20)),
        # Only the invoice is known.
        ({"payment_method": "Nubank"}, None),
        ({"payment_method": "Pix"}, date(2027, 2, 5)),
        ({"kind": EntryKind.INCOME, "payment_method": "Nubank"}, date(2027, 2, 5)),
        # Bought once, and repeated in every invoice.
        (
            {
                "kind": EntryKind.INSTALLMENT,
                "start_month": DEC,
                "total_months": 9,
                "paid_before": 1,
            },
            date(2026, 11, 5),
        ),
        # Happens again every month.
        (
            {"kind": EntryKind.FIXED, "start_month": DEC, "payment_method": "Nubank"},
            date(2027, 2, 5),
        ),
    ],
)
def test_date_an_entry_happened(changes: dict[str, Any], expected: date | None) -> None:
    entry = FakeEntry(
        **{"kind": EntryKind.SINGLE, "amount": Decimal("10"), "start_month": FEB, **changes}
    )

    assert occurrence_date(entry, FEB) == expected


def test_fixed_entry_without_duration_never_ends() -> None:
    rent = FakeEntry(EntryKind.FIXED, Decimal("500"))

    assert last_month(rent) is None
    assert occurrence_offset(rent, date(2040, 1, 1)) is not None


@pytest.mark.parametrize("kind", [EntryKind.SINGLE, EntryKind.INCOME, EntryKind.CONTRIBUTION])
def test_one_off_entries_happen_once(kind: EntryKind) -> None:
    entry = FakeEntry(kind, Decimal("10"))

    assert occurrence_offset(entry, DEC) == 0
    assert occurrence_offset(entry, JAN) is None


def test_due_date_uses_last_day_of_short_months() -> None:
    assert due_date(FEB, 31) == date(2027, 2, 28)
    assert due_date(date(2028, 2, 1), 30) == date(2028, 2, 29)


def test_add_months_crosses_years() -> None:
    assert add_months(DEC, 1) == JAN
    assert add_months(JAN, -1) == DEC


@pytest.mark.parametrize("value", ["2027", "2027-13", "2027-1", "27-01", "abcd-ef", "1999-12"])
def test_parse_month_rejects_invalid_values(value: str) -> None:
    with pytest.raises(ValueError):
        parse_month(value)


def test_month_balances() -> None:
    salary = FakeEntry(EntryKind.FIXED_INCOME, Decimal("1000"))
    rent = FakeEntry(EntryKind.FIXED, Decimal("300"))
    lunch = FakeEntry(EntryKind.SINGLE, Decimal("50.10"), payment_method="Alelo")
    saving = FakeEntry(EntryKind.CONTRIBUTION, Decimal("100"))
    loan = FakeEntry(EntryKind.SINGLE, Decimal("70"), person="Vizinho")
    opening = FakeEntry(EntryKind.OPENING_BALANCE, Decimal("5000"))
    entries = [salary, rent, lunch, saving, loan, opening]
    settled = {(e.id, DEC) for e in (salary, lunch, saving, loan, opening)}

    summary = summarize_month(entries, settled, DEC)

    assert summary.expenses == Decimal("350.10")
    assert summary.to_pay == Decimal("300")
    assert summary.forecast_balance == Decimal("600")
    assert summary.actual_balance == Decimal("900")
    assert summary.savings_rate == Decimal("1")
    assert summary.third_party == summary.third_party_fronted == Decimal("70")
    assert summary.third_party_received == 0

    refunded = summarize_month(entries, settled, DEC, {(loan.id, DEC)})
    assert refunded.third_party_received == Decimal("70")
    assert refunded.third_party_fronted == refunded.third_party_pending == 0
    assert refunded.actual_balance == summary.actual_balance


def test_purchases_are_grouped_by_payment_and_person() -> None:
    mine = FakeEntry(EntryKind.SINGLE, Decimal("10"), payment_method="Nubank")
    theirs = FakeEntry(EntryKind.SINGLE, Decimal("5"), payment_method="Nubank", person="Edu")

    summary = summarize_month([mine, theirs], set(), DEC, {(theirs.id, DEC)})

    card, person = summary.by_payment["Nubank"], summary.by_person["Edu"]
    assert (card.count, card.spent, card.third_party, card.total) == (2, 10, 5, 15)
    assert (person.count, person.total, person.pending) == (1, 5, 0)


def test_investments_leave_and_return_to_the_month_balance() -> None:
    salary = FakeEntry(EntryKind.INCOME, Decimal("1000"))
    invested = FakeEntry(EntryKind.INVESTMENT, Decimal("300"))
    earned = FakeEntry(EntryKind.YIELD, Decimal("7.50"))
    redeemed = FakeEntry(EntryKind.REDEMPTION, Decimal("100"), start_month=JAN)
    pending = FakeEntry(EntryKind.INVESTMENT, Decimal("50"), start_month=JAN)
    entries = [salary, invested, earned, redeemed, pending]
    settled = {(e.id, e.start_month) for e in (salary, invested, earned, redeemed)}

    december = summarize_month(entries, settled, DEC)
    january = summarize_month(entries, settled, JAN)

    assert december.forecast_balance == december.actual_balance == Decimal("700")
    assert (january.forecast_balance, january.actual_balance) == (50, 100)
    assert invested_balance(entries, settled, Decimal("20"), DEC) == Decimal("327.50")
    assert invested_balance(entries, settled, Decimal("20"), JAN) == Decimal("227.50")


def test_savings_count_up_to_the_month() -> None:
    first = FakeEntry(EntryKind.CONTRIBUTION, Decimal("10"), category="Meta: Casa")
    later = FakeEntry(EntryKind.CONTRIBUTION, Decimal("5"), category="Meta: Casa", start_month=JAN)
    pending = FakeEntry(EntryKind.CONTRIBUTION, Decimal("99"), category="Meta: Casa")
    settled = {(first.id, DEC), (later.id, JAN)}

    assert saved_by_category([first, later, pending], settled, DEC) == {"Meta: Casa": 10}
    assert saved_by_category([first, later, pending], settled) == {"Meta: Casa": 15}


@pytest.mark.parametrize(
    ("name", "taken", "expected"),
    [
        ("Carro", [], "Meta: Carro"),
        ("Carro", ["Meta: Carro", "Meta: Carro 2"], "Meta: Carro 3"),
        ("x" * 80, ["Meta: " + "x" * 44], "Meta: " + "x" * 42 + " 2"),
    ],
)
def test_goal_category_is_unique(name: str, taken: list[str], expected: str) -> None:
    assert goal_category(name, taken) == expected


def test_savings_rate_needs_income() -> None:
    assert summarize_month([], set(), DEC).savings_rate is None


def test_voucher_balance_carries_over() -> None:
    rules = VoucherRules(DEC, Decimal("100"), Decimal("500"), 23)
    lunch = FakeEntry(EntryKind.SINGLE, Decimal("80"), payment_method="Alelo")
    credits = {DEC: VoucherCredit(Decimal("500"), True), JAN: VoucherCredit(Decimal("450"), False)}

    january = voucher_balance(rules, credits, [lunch], {(lunch.id, DEC)}, JAN)

    assert january.opening == Decimal("520")
    assert january.available == Decimal("520")
    assert january.forecast == Decimal("970")
    assert voucher_balance(rules, credits, [], set(), date(2026, 11, 1)) is None


@pytest.mark.parametrize(
    ("old", "method", "new"),
    [
        ("Energia e água", "Boleto", "Casa"),
        ("Delivery", "Nubank", "Lazer"),
        ("Delivery", "Alelo", "Mercado"),
        ("Saúde", "Alelo", "Mercado"),
        ("Gatas", None, "Pets"),
        ("Presentes", "Pix", "Outras"),
        ("Meta: Casa", None, "Meta: Casa"),
        ("Saúde", "Pix", "Saúde"),
        # Only exists since the change, so it was never converted.
        ("Pets", "Alelo", "Pets"),
    ],
)
def test_retired_categories_become_the_ones_of_the_design(old, method, new) -> None:
    assert current_category(old, method) == new


def test_every_retired_category_has_a_destination() -> None:
    assert set(RETIRED_CATEGORIES.values()) <= set(EXPENSE_CATEGORIES)


def test_expense_categories_of_the_design() -> None:
    names = ["Casa", "Mercado", "Transporte", "Lazer", "Pets", "Saúde", "Educação", "Outras"]
    assert list(EXPENSE_CATEGORIES) == names
