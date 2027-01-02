from datetime import date
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.domain.cards import card_key, invoice_month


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


def card(name: str = "Viagens", **changes: Any) -> dict[str, Any]:
    data = {"name": name, "bank": "Banco", "color": "blue", "closing_day": 12, "due_day": 20}
    return data | changes


def add(client: TestClient, name: str = "Viagens", **changes: Any) -> str:
    response = client.post("/api/cards", json=card(name, **changes) | {"id": str(uuid4())})
    assert response.status_code == 201, response.text
    return response.json()["payment_method"]


def test_there_are_no_cards_at_first(client: TestClient) -> None:
    assert client.get("/api/cards").json() == []


def test_new_card_is_listed_by_name(client: TestClient) -> None:
    assert [add(client, name) for name in ("Viagens", "Itaú")] == ["Viagens", "Itaú"]

    first, second = client.get("/api/cards").json()

    assert first["payment_method"] == "Itaú"
    assert second == card() | {"payment_method": "Viagens", "inactive_since": None}


def test_card_can_be_changed(client: TestClient) -> None:
    add(client, "Nubank")
    for days in ({"closing_day": 28, "due_day": 5}, {"closing_day": None, "due_day": None}):
        data = card("Roxinho", color="purple", **days)
        assert client.put("/api/cards/Nubank", json=data).status_code == 204
        expected = data | {"payment_method": "Nubank", "inactive_since": None}
        assert client.get("/api/cards").json() == [expected]


@pytest.mark.parametrize(
    "changes",
    [
        {"closing_day": 0},
        {"due_day": 32},
        {"closing_day": None},
        {"due_day": None},
        {"name": "  "},
        {"bank": "  "},
        {"name": "x" * 81},
        {"color": "pink"},
    ],
)
def test_invalid_cards_are_rejected(client: TestClient, changes: dict[str, Any]) -> None:
    add(client)
    before = client.get("/api/cards").json()
    new = card(**changes) | {"id": str(uuid4())}
    assert client.post("/api/cards", json=new).status_code == 422
    assert client.put("/api/cards/Viagens", json=card(**changes)).status_code == 422
    assert client.get("/api/cards").json() == before


def test_names_are_trimmed(client: TestClient) -> None:
    assert add(client, "  Viagens ", bank=" Banco ") == "Viagens"
    [saved] = client.get("/api/cards").json()
    assert (saved["name"], saved["bank"]) == ("Viagens", "Banco")


def test_taken_names_get_a_number(client: TestClient) -> None:
    names = ("Nubank", "nubank", "Pix", "alelo")
    assert [add(client, name) for name in names] == ["Nubank", "nubank 2", "Pix 2", "alelo 2"]
    assert {c["name"] for c in client.get("/api/cards").json()} == set(names)


def test_unknown_card_is_not_found(client: TestClient) -> None:
    for method in ("Pix", "Nubank", "Inventado"):
        url = f"/api/cards/{method}"
        assert client.put(url, json=card()).status_code == 404
        assert client.put(f"{url}/active", json={"active": False}).status_code == 404
        assert client.get(f"{url}/entries").status_code == 404
        invoice = f"/api/invoices/{method}/2027-01"
        assert client.put(invoice, json={"paid": True}).status_code == 404


def test_cards_require_login(anonymous: TestClient) -> None:
    assert anonymous.get("/api/cards").status_code == 401
    assert anonymous.post("/api/cards", json={}).status_code == 401
    assert anonymous.put("/api/cards/Nubank", json={}).status_code == 401
    assert anonymous.put("/api/cards/Nubank/active", json={}).status_code == 401
    assert anonymous.get("/api/cards/Nubank/entries").status_code == 401
    assert anonymous.put("/api/invoices/Nubank/2027-01", json={}).status_code == 401


def test_card_key_does_not_depend_on_how_the_accent_was_typed(client: TestClient) -> None:
    composed, decomposed = "Cart\u00e3o", "Carta\u0303o"
    assert card_key(decomposed, ()) == composed
    assert card_key(composed, [decomposed]) == f"{composed} 2"
    assert card_key("Itau\u0301", ()) == "Itaú"
    assert [add(client, name) for name in (decomposed, composed)] == [composed, f"{composed} 2"]
