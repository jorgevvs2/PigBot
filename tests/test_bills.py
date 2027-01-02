from datetime import date
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.clock import local_today
from app.main import app
from app.persistence.models import InvoicePayment
from tests.test_api import month, new_card, payload

TODAY = date(2026, 10, 18)


@pytest.fixture(autouse=True)
def october_18(client: TestClient) -> None:
    app.dependency_overrides[local_today] = lambda: TODAY


def add(client: TestClient, **changes: Any) -> dict[str, Any]:
    data = payload(**({"start_month": "2026-10", "amount": "100"} | changes))
    response = client.post("/api/entries", json=data)
    assert response.status_code == 201, response.text
    return data


def add_card(client: TestClient, name: str, closing_day: int | None, due_day: int | None) -> None:
    card = new_card(name, closing_day=closing_day, due_day=due_day)
    assert client.post("/api/cards", json=card).status_code == 201


def bills(client: TestClient, value: str = "2026-10") -> list[tuple]:
    found = month(client, value)["bills"]
    return [(b["name"], b["due_on"], b["paid"], b["late"]) for b in found]


def test_late_bills_come_first(client: TestClient) -> None:
    add_card(client, "Itaú", 23, 30)
    add_card(client, "Nubank", 8, 15)
    add(client, kind="fixed", description="Água", day=25)
    add(client, kind="fixed", description="Energia", day=16)
    add(client, kind="fixed", description="Aluguel", day=5, settled=True)
    add(client, kind="fixed", description="Internet", day=18)
    add(client, payment_method="Itaú", day=30)
    add(client, payment_method="Nubank", day=15, person="Edu")

    assert bills(client) == [
        ("Nubank", "2026-10-15", False, True),
        ("Energia", "2026-10-16", False, True),
        ("Internet", "2026-10-18", False, False),
        ("Água", "2026-10-25", False, False),
        ("Itaú", "2026-10-30", False, False),
        ("Aluguel", "2026-10-05", True, False),
    ]


def test_only_bills_are_listed(client: TestClient) -> None:
    """Cards are paid by their invoice, and the voucher is paid at once."""
    add_card(client, "Nubank", 8, 15)
    add(client, description="Feira")
    add(client, kind="installment", total_months=3)
    add(client, kind="fixed", payment_method="Alelo")
    assert bills(client) == []
    add(client, kind="fixed", payment_method="Nubank", day=15)
    assert [b["kind"] for b in month(client, "2026-10")["bills"]] == ["invoice"]


def test_a_bill_says_how_to_pay_it(client: TestClient) -> None:
    add_card(client, "Nubank", 8, 15)
    rent = add(client, kind="fixed", description="Aluguel", category="Casa", day=5)
    add(client, payment_method="Nubank", day=15, amount="52.30")
    client.put(f"/api/entries/{rent['id']}/settlements/2026-10", json={"settled": True})

    invoice, fixed = month(client, "2026-10")["bills"]

    assert invoice == {
        "key": "invoice:Nubank:2026-10",
        "kind": "invoice",
        "entry_id": None,
        "month": "2026-10",
        "name": "Nubank",
        "category": None,
        "card": "Nubank",
        "due_on": "2026-10-15",
        "paid": False,
        "paid_on": None,
        "amount": "52.30",
        "late": True,
    }
    assert fixed == {
        "key": f"fixed:{rent['id']}:2026-10",
        "kind": "fixed",
        "entry_id": rent["id"],
        "month": "2026-10",
        "name": "Aluguel",
        "category": "Casa",
        "card": None,
        "due_on": "2026-10-05",
        "paid": True,
        "paid_on": "2026-10-18",
        "amount": "100.00",
        "late": False,
    }


def test_paying_a_bill_does_not_change_the_money(client: TestClient) -> None:
    add_card(client, "Nubank", 8, 15)
    rent = add(client, kind="fixed", day=5)
    add(client, payment_method="Nubank", day=15)
    before = month(client, "2026-10")["money"]

    client.put(f"/api/entries/{rent['id']}/settlements/2026-10", json={"settled": True})
    client.put("/api/invoices/Nubank/2026-10", json={"paid": True})

    assert [b["paid"] for b in month(client, "2026-10")["bills"]] == [True, True]
    assert month(client, "2026-10")["money"] == before


def test_unpaid_invoice_of_last_month_is_still_listed(client: TestClient) -> None:
    add_card(client, "Nubank", 8, 15)
    add(client, payment_method="Nubank", day=15, start_month="2026-09")
    late = ("Nubank", "2026-09-15", False, True)

    assert bills(client) == [late]
    assert bills(client, "2026-09") == [late]
    # Only the current month collects what was left behind.
    assert bills(client, "2026-11") == []

    client.put("/api/invoices/Nubank/2026-09", json={"paid": True})
    assert bills(client) == []
    assert bills(client, "2026-09") == [("Nubank", "2026-09-15", True, False)]


def test_unpaid_fixed_expense_of_past_months_is_listed_once_a_month(client: TestClient) -> None:
    add(client, kind="fixed", description="Aluguel", day=31, start_month="2026-08", settled=True)
    assert bills(client) == [
        ("Aluguel", "2026-09-30", False, True),
        ("Aluguel", "2026-10-31", False, False),
    ]


def test_invoice_of_a_card_without_dates(client: TestClient) -> None:
    add(client, payment_method="Itaú", start_month="2026-09")
    add(client, payment_method="Itaú")
    assert bills(client) == [("Itaú", None, False, True), ("Itaú", None, False, False)]
    [invoice] = month(client, "2026-10")["invoices"]
    assert {invoice[name] for name in ("status", "closes_on", "due_on", "progress")} == {None}


def test_unknown_payment_day_is_never_the_year_1(client: TestClient, db: Session) -> None:
    add_card(client, "Nubank", 8, 15)
    add(client, payment_method="Nubank", day=15)
    add(client, kind="fixed", settled=True, person="Edu", reimbursed=True)
    db.add(InvoicePayment(payment_method="Nubank", month=date(2026, 10, 1), paid_on=None))
    db.commit()

    response = client.get("/api/months/2026-10")

    assert "0001-" not in response.text
    [invoice] = response.json()["invoices"]
    assert (invoice["status"], invoice["paid_on"]) == ("paid", None)
    assert [(b["paid"], b["paid_on"]) for b in response.json()["bills"]] == [(True, None)] * 2
    assert response.json()["receivables"][0]["received_on"] is None


def test_bill_keys_are_unique(client: TestClient) -> None:
    for _ in range(2):
        add(client, kind="fixed", start_month="2026-08", id=str(uuid4()))
    keys = [b["key"] for b in month(client, "2026-10")["bills"]]
    assert len(set(keys)) == len(keys) == 6
