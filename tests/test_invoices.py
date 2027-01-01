from datetime import date
from decimal import Decimal

import pytest

from app.domain.cards import CardDates, card_key, is_card
from app.domain.enums import EntryKind, PaymentMethod
from app.domain.invoices import (
    UNKNOWN_DAY,
    InvoiceDates,
    InvoiceStatus,
    invoice_dates,
    invoice_progress,
    invoice_status,
    plan_purchase,
)

OCT = date(2026, 10, 1)
TODAY = date(2026, 10, 18)


@pytest.mark.parametrize(
    ("closing", "due", "paid_on", "expected"),
    [
        (23, 30, None, InvoiceStatus.OPEN),
        (15, 22, None, InvoiceStatus.CLOSED),
        (18, 25, None, InvoiceStatus.CLOSED),  # Closes today.
        (8, 15, date(2026, 10, 14), InvoiceStatus.PAID),
        (8, 15, None, InvoiceStatus.LATE),
        (11, 18, None, InvoiceStatus.CLOSED),  # Due today, so not late yet.
        (8, 15, UNKNOWN_DAY, InvoiceStatus.PAID),
        (23, 30, TODAY, InvoiceStatus.PAID),  # Paid before it closed.
    ],
)
def test_invoice_status(
    closing: int, due: int, paid_on: date | None, expected: InvoiceStatus
) -> None:
    dates = invoice_dates(OCT, closing, due)
    assert invoice_status(dates, paid_on, Decimal("10"), TODAY) is expected


def test_empty_invoice_is_never_late() -> None:
    dates = invoice_dates(OCT, 8, 15)
    assert invoice_status(dates, None, Decimal("0.00"), TODAY) is InvoiceStatus.CLOSED


def test_progress_of_the_design() -> None:
    assert invoice_progress(invoice_dates(OCT, 23, 30), 23, TODAY) == 83


@pytest.mark.parametrize(
    ("today", "expected"),
    [
        (date(2026, 8, 1), 0),
        (date(2026, 9, 23), 0),
        (date(2026, 10, 22), 96),
        (date(2026, 10, 23), 100),
        (date(2026, 12, 1), 100),
    ],
)
def test_progress_stays_between_0_and_100(today: date, expected: int) -> None:
    assert invoice_progress(invoice_dates(OCT, 23, 30), 23, today) == expected


def test_progress_after_a_short_month() -> None:
    dates = invoice_dates(date(2027, 4, 1), 31, 10)
    assert dates.closes_on == date(2027, 3, 31)
    # The invoice before it closed on February 28, 31 days earlier.
    assert invoice_progress(dates, 31, date(2027, 3, 1)) == 3


def test_invoice_that_is_due_the_month_after_it_closes() -> None:
    assert invoice_dates(OCT, 28, 5) == InvoiceDates(date(2026, 9, 28), date(2026, 10, 5))
    assert invoice_dates(date(2027, 1, 1), 28, 5).closes_on == date(2026, 12, 28)


@pytest.mark.parametrize(
    ("closing", "due"), [(3, 10), (28, 5), (31, 10), (10, 10), (30, 31), (1, 31)]
)
def test_a_purchase_is_in_the_first_invoice_that_closes_after_it(closing: int, due: int) -> None:
    for day in range(365):
        bought = date.fromordinal(date(2027, 1, 1).toordinal() + day)
        month, due_day = plan_purchase(EntryKind.SINGLE, bought, CardDates(closing, due))
        dates = invoice_dates(month, closing, due)
        assert due_day == due
        assert bought < dates.closes_on
        assert invoice_progress(dates, closing, bought) < 100


@pytest.mark.parametrize("kind", [EntryKind.SINGLE, EntryKind.INSTALLMENT, EntryKind.FIXED])
def test_card_purchase_goes_to_the_invoice(kind: EntryKind) -> None:
    card = CardDates(closing_day=3, due_day=31)
    assert plan_purchase(kind, date(2027, 1, 30), card) == (date(2027, 2, 1), 31)


def test_other_entries_keep_their_own_day() -> None:
    day = date(2027, 1, 30)
    assert plan_purchase(EntryKind.SINGLE, day, None) == (date(2027, 1, 1), 30)
    assert plan_purchase(EntryKind.INCOME, day, CardDates(3, 10)) == (date(2027, 1, 1), 30)


@pytest.mark.parametrize(
    ("name", "taken", "expected"),
    [
        ("Viagens", [], "Viagens"),
        ("Viagens", ["Viagens"], "Viagens 2"),
        ("viagens", ["Viagens", "Viagens 2"], "viagens 3"),
        # The cards the bot knows keep the name it uses.
        ("Nubank", [], "Nubank"),
        ("nubank", [], "Nubank"),
        ("nubank", ["Nubank"], "nubank 2"),
        # Other payment methods are never a card.
        ("Pix", [], "Pix 2"),
        ("ALELO", [], "ALELO 2"),
        ("Outro", ["Outro 2"], "Outro 3"),
        ("Pix" + " " * 40 + "da Ana", [], "Pix 2"),
        # The key goes in the address of the API.
        ("Casa/Ana", [], "Casa-Ana"),
        ("..", [], "Cartão"),
        ("x" * 80, [], "x" * 30),
        ("x" * 80, ["x" * 30], "x" * 28 + " 2"),
    ],
)
def test_card_key(name: str, taken: list[str], expected: str) -> None:
    key = card_key(name, taken)
    assert key == expected
    assert is_card(key)


@pytest.mark.parametrize("method", list(PaymentMethod))
def test_no_name_turns_a_card_into_another_payment_method(method: PaymentMethod) -> None:
    for name in (method, method.upper(), method.lower()):
        assert is_card(card_key(name, []))
