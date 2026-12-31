from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.domain.cards import invoice_month


@pytest.mark.parametrize(
    ("closing", "due", "purchase", "month"),
    [
        (3, 10, date(2027, 1, 2), date(2027, 1, 1)),
        (3, 10, date(2027, 1, 3), date(2027, 2, 1)),
        (28, 5, date(2027, 1, 27), date(2027, 2, 1)),
        (28, 5, date(2027, 1, 28), date(2027, 3, 1)),
        (3, 10, date(2026, 12, 29), date(2027, 1, 1)),
        (28, 5, date(2026, 12, 30), date(2027, 2, 1)),
        # In February, day 31 is the 28th.
        (31, 10, date(2027, 2, 27), date(2027, 3, 1)),
        (31, 10, date(2027, 2, 28), date(2027, 4, 1)),
        (10, 10, date(2027, 1, 9), date(2027, 2, 1)),
    ],
)
def test_invoice_month(closing: int, due: int, purchase: date, month: date) -> None:
    assert invoice_month(purchase, closing, due) == month


def test_cards_start_without_dates(client: TestClient) -> None:
    assert client.get("/api/cards").json() == [
        {"payment_method": name, "closing_day": None, "due_day": None}
        for name in ("Itaú", "Mercado Pago", "Nubank")
    ]


def test_card_dates_can_be_set_and_changed(client: TestClient) -> None:
    for days in ({"closing_day": 3, "due_day": 10}, {"closing_day": 28, "due_day": 5}):
        assert client.put("/api/cards/Nubank", json=days).status_code == 204
        assert client.get("/api/cards").json()[2] == {"payment_method": "Nubank", **days}


@pytest.mark.parametrize(
    ("card", "closing", "due"), [("Pix", 3, 10), ("Nubank", 0, 10), ("Nubank", 3, 32)]
)
def test_invalid_cards_are_rejected(client: TestClient, card: str, closing: int, due: int) -> None:
    days = {"closing_day": closing, "due_day": due}
    assert client.put(f"/api/cards/{card}", json=days).status_code == 422


def test_cards_require_login(anonymous: TestClient) -> None:
    assert anonymous.get("/api/cards").status_code == 401
