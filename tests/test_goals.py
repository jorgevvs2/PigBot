from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.domain.enums import EntryKind
from app.domain.goals import (
    Saving,
    months_left,
    percent_saved,
    remaining_amount,
    savings_history,
    total_by_account,
)
from tests.fakes import FakeEntry


@pytest.mark.parametrize(
    ("target", "saved", "remaining", "percent"),
    [
        ("5000", "3200", "1800", 64),
        ("1000", "4.99", "995.01", 0),
        ("1000", "5", "995", 1),  # Half goes up.
        ("3", "1", "2", 33),
        ("100", "100", "0", 100),
        ("100", "250", "0", 100),
        ("100", "0", "100", 0),
        (None, "50", None, None),
    ],
)
def test_progress(target: str | None, saved: str, remaining: str | None, percent: int) -> None:
    goal = None if target is None else Decimal(target)
    left = remaining_amount(goal, Decimal(saved))
    assert left == (None if remaining is None else Decimal(remaining))
    assert percent_saved(goal, Decimal(saved)) == percent


@pytest.mark.parametrize(
    ("remaining", "monthly", "months"),
    [
        ("1800", "200", 9),
        ("1801", "200", 10),
        ("1800.01", "200", 10),
        ("0.01", "200", 1),
        ("0", "200", 0),
        ("1800", None, None),
        (None, "200", None),
    ],
)
def test_months_left(remaining: str | None, monthly: str | None, months: int | None) -> None:
    values = (None if v is None else Decimal(v) for v in (remaining, monthly))
    assert months_left(*values) == months


def saving(kind: EntryKind = EntryKind.CONTRIBUTION, amount: str = "10", **changes) -> FakeEntry:
    return FakeEntry(kind, Decimal(amount), category="Meta: Casa", **changes)


def test_history_has_only_confirmed_savings_from_the_newest() -> None:
    first = saving(payment_method="Nubank", saved_from="Conta do Itaú", day=3)
    happened = saving(occurred_on=date(2026, 12, 20), payment_method=None)
    older = saving(EntryKind.OPENING_BALANCE, payment_method="Dinheiro", day=1)
    same_day = saving(day=3, created_at=datetime(2027, 1, 2, tzinfo=UTC))
    pending = saving()
    january = saving(start_month=date(2027, 1, 1))
    expense = FakeEntry(EntryKind.SINGLE, Decimal("1"))
    entries = [first, happened, older, same_day, pending, january, expense]
    settled = {(e.id, e.start_month) for e in entries if e is not pending}

    history = savings_history(entries, settled, date(2026, 12, 1))

    assert [item.entry_id for item in history] == [happened.id, same_day.id, first.id, older.id]
    assert history[2] == Saving(
        entry_id=first.id,
        date=date(2026, 12, 3),
        category="Meta: Casa",
        saved_from="Conta do Itaú",
        account="Nubank",
        amount=Decimal("10"),
    )
    assert (history[3].saved_from, history[3].account) == ("Dinheiro acumulado", "Dinheiro")
    assert (history[0].saved_from, history[0].account) == (None, None)
    assert savings_history(entries, settled, None)[0].entry_id == january.id


@pytest.mark.parametrize(
    ("method", "account"),
    [
        ("Nubank", "Nubank"),
        ("Viagens", "Viagens"),  # A card created on the site.
        ("Dinheiro", "Dinheiro"),
        # Ways to pay, not places that keep money.
        ("Pix", None),
        ("Alelo", None),
        ("Outro", None),
        (None, None),
    ],
)
def test_account_of_a_saving(method: str | None, account: str | None) -> None:
    entry = saving(payment_method=method)
    [item] = savings_history([entry], {(entry.id, entry.start_month)}, None)
    assert item.account == account


def test_total_by_account_puts_the_unknown_last() -> None:
    entries = [
        saving(amount="5", payment_method="Itaú"),
        saving(amount="7", payment_method="Nubank"),
        saving(amount="1", payment_method="Nubank"),
        saving(amount="2", payment_method=None),
    ]
    history = savings_history(entries, {(e.id, e.start_month) for e in entries}, None)

    assert total_by_account(history, Decimal("100")) == [("Nubank", 8), ("Itaú", 5), (None, 102)]
    assert total_by_account(history[:0], Decimal("0")) == []
