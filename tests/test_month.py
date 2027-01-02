"""What GET /months/{month} tells the pages of the new site."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event, update
from sqlalchemy.orm import Session

from app.clock import local_today
from app.main import app
from app.persistence.models import Reimbursement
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


def pick(items: list[dict[str, Any]], *names: str) -> list[tuple]:
    return [tuple(item[name] for name in names) for item in items]


def test_empty_site(client: TestClient) -> None:
    for value in ("2000-01", "2026-09", "2026-10", "2026-11", "2100-12"):
        result = month(client, value)
        assert result["today"] == "2026-10-18"
        money = result["money"]
        assert (money["month"], money["balance"], money["mood"]) == (value, "0.00", "calm")
        assert money["forecast"] is (value > "2026-10")
        for name in ("salaries", "movements", "invoices", "receivables", "bills", "remarks"):
            assert result[name] == [], name
        assert result["vale"] is None
        assert {k["total"] for k in result["kinds"]} == {"0.00"}


def test_money_of_the_month(client: TestClient) -> None:
    add(client, kind="income", category="Outras", amount="420", start_month="2026-09")
    add(client, kind="fixed_income", category="Salário", description="Caio", amount="3000", day=5)
    add(client, kind="fixed_income", category="Salário", description="Ana", amount="800", day=20)
    add(client, kind="income", category="Outras", amount="300", day=10)
    save = {"kind": "contribution", "category": "Meta: Casa", "payment_method": None}
    add(client, **save, amount="200", settled=True)
    add(client, kind="fixed", category="Casa", amount="1480")
    add(client, kind="installment", category="Lazer", amount="520", total_months=2)
    add(client, category="Mercado", amount="60")

    result = month(client, "2026-10")

    assert result["money"] == {
        "month": "2026-10",
        "carried": "420.00",
        "salary": "3000.00",
        "salary_pending": "800.00",
        "extra": "300.00",
        "saved": "200.00",
        "fixed": "1480.00",
        "installments": "520.00",
        "single": "60.00",
        "by_category": {"Casa": "1480.00", "Lazer": "520.00", "Mercado": "60.00"},
        "forecast": False,
        "received": "3300.00",
        "spent": "2060.00",
        "balance": "1460.00",
        "mood": "calm",
    }
    assert pick(result["salaries"], "description", "amount", "due_date", "received") == [
        ("Caio", "3000.00", "2026-10-05", True),
        ("Ana", "800.00", "2026-10-20", False),
    ]
    november = month(client, "2026-11")
    assert november["money"]["carried"] == "2260.00"
    assert [s["received"] for s in november["salaries"]] == [False, False]
    assert month(client, "2026-08")["money"]["balance"] == "0.00"


def test_spending_against_the_limits(client: TestClient) -> None:
    client.put("/api/limits/Lazer", json={"amount": "300"})
    add(client, category="Lazer", amount="310.50")
    add(client, category="Casa", amount="20")
    # Neither of these leaves the money we have.
    add(client, category="Mercado", payment_method="Alelo")
    add(client, category="Mercado", person="Edu")

    spending = month(client, "2026-10")["spending"]

    assert spending[0] == {
        "category": "Lazer",
        "spent": "310.50",
        "limit": "300.00",
        "remaining": "-10.50",
    }
    assert pick(spending[1:3], "category", "spent", "remaining") == [
        ("Casa", "20.00", None),
        ("Mercado", "0.00", None),
    ]


def test_totals_by_kind(client: TestClient) -> None:
    names = {"Aluguel": "850", "Internet": "100", "Academia": "90", "Água": "80"}
    for name, amount in names.items():
        add(client, kind="fixed", description=name, amount=amount)
    add(client, kind="fixed", description="Água", amount="1", day=2)
    add(client, description="Pão", person="Edu")

    assert month(client, "2026-10")["kinds"] == [
        {
            "kind": "fixed",
            "total": "1121.00",
            "count": 5,
            "examples": ["Aluguel", "Internet", "Academia"],
        },
        {"kind": "installment", "total": "0.00", "count": 0, "examples": []},
        {"kind": "single", "total": "0.00", "count": 0, "examples": []},
    ]


def test_card_purchase_counts_when_it_is_made(client: TestClient) -> None:
    add_card(client, "Nubank", 23, 2)
    bought = add(
        client,
        payment_method="Nubank",
        kind="installment",
        total_months=2,
        start_month="2026-11",
        day=2,
        occurred_on="2026-10-10",
    )

    october = month(client, "2026-10")
    [movement] = october["movements"]
    assert movement["entry_id"] == bought["id"]
    assert pick([movement], "settle_month", "charged_on", "due_date", "installment") == [
        ("2026-11", "2026-10-10", "2026-11-02", 1)
    ]
    assert october["money"]["installments"] == "100.00"
    assert october["occurrences"] == []
    [invoice] = october["invoices"]
    assert (invoice["total"], invoice["entries"]) == ("0.00", [])

    [second] = month(client, "2026-11")["movements"]
    assert pick([second], "settle_month", "charged_on", "installment") == [
        ("2026-12", "2026-11-10", 2)
    ]

    # The confirmation of the movement is the one of its invoice.
    url = f"/api/entries/{bought['id']}/settlements/{movement['settle_month']}"
    assert client.put(url, json={"settled": True}).status_code == 204
    assert month(client, "2026-10")["movements"][0]["settled"] is True


def test_movements_by_day(client: TestClient) -> None:
    add(client, description="Sem data", payment_method="Nubank", day=20)
    add(client, description="Boleto", day=12, occurred_on="2026-10-03")
    add(client, description="Aluguel", kind="fixed", day=31, start_month="2026-09")
    add(client, description="Venceu depois", day=7, occurred_on="2026-09-28")
    saved = {"kind": "contribution", "category": "Meta: Casa", "payment_method": None}
    add(client, description="Guardado", **saved, day=9)

    found = month(client, "2026-10")["movements"]

    assert pick(found, "description", "charged_on", "due_date") == [
        ("Boleto", "2026-10-03", "2026-10-12"),
        ("Venceu depois", "2026-10-07", "2026-10-07"),
        ("Guardado", "2026-10-09", "2026-10-09"),
        ("Sem data", None, "2026-10-20"),
        ("Aluguel", "2026-10-31", "2026-10-31"),
    ]


def test_fixed_expense_on_a_card_starts_with_its_first_charge(client: TestClient) -> None:
    add_card(client, "Nubank", 8, 15)
    data = add(
        client,
        description="Streaming",
        kind="fixed",
        payment_method="Nubank",
        start_month="2026-11",
        day=15,
        occurred_on="2026-10-10",
    )
    assert client.get(f"/api/entries/{data['id']}").json()["occurred_on"] == "2026-10-10"

    for value, charged, settle in (
        ("2026-10", "2026-10-10", "2026-11"),
        ("2026-12", "2026-12-10", "2027-01"),
    ):
        [movement] = month(client, value)["movements"]
        names = ("charged_on", "occurred_on", "settle_month")
        assert pick([movement], *names) == [(charged, charged, settle)]
    assert month(client, "2026-10")["money"]["fixed"] == "100.00"
    [invoice] = month(client, "2026-11")["invoices"]
    assert pick(invoice["entries"], "description", "charged_on") == [("Streaming", "2026-10-10")]


@pytest.mark.parametrize("method", ["Pix", "Alelo"])
def test_first_charge_is_only_for_cards(client: TestClient, method: str) -> None:
    data = payload(kind="fixed", payment_method=method, occurred_on="2026-10-10")
    response = client.post("/api/entries", json=data)
    assert response.status_code == 422
    assert "Lançamentos fixos" in response.json()["detail"][0]["msg"]


def test_invoices(client: TestClient) -> None:
    add_card(client, "Itaú", 23, 30)
    add_card(client, "Mercado Pago", 15, 22)
    add_card(client, "Nubank", 8, 15)
    add_card(client, "Antigo", 8, 15)
    add(client, payment_method="Itaú", amount="640", day=30, occurred_on="2026-10-04")
    add(client, payment_method="Itaú", amount="85", day=30, person="Pedro")
    add(client, payment_method="Nubank", amount="520", day=15)
    client.put("/api/invoices/Nubank/2026-10", json={"paid": True})
    client.put("/api/cards/Antigo/active", json={"active": False})

    itau, mercado_pago, nubank = month(client, "2026-10")["invoices"]

    assert pick(itau.pop("entries"), "amount", "charged_on", "person") == [
        ("640.00", "2026-10-04", None),
        ("85.00", None, "Pedro"),
    ]
    assert itau == {
        "card": "Itaú",
        "month": "2026-10",
        "status": "open",
        "closes_on": "2026-10-23",
        "due_on": "2026-10-30",
        "paid_on": None,
        "progress": 83,
        "total": "725.00",
        "ours": "640.00",
        "others": "85.00",
    }
    assert pick([mercado_pago], "card", "status", "total") == [("Mercado Pago", "closed", "0.00")]
    assert pick([nubank], "status", "paid_on") == [("paid", "2026-10-18")]

    # An inactive card still has to show the purchases it was used for.
    add(client, payment_method="Antigo", day=15)
    invoices = month(client, "2026-10")["invoices"]
    assert pick(invoices[:1], "card", "status") == [("Antigo", "late")]


def test_voucher_of_the_month(client: TestClient) -> None:
    config = {"start_month": "2026-09", "opening_balance": "10", "monthly_credit": "100"}
    client.put("/api/voucher", json=config | {"credit_day": 20})
    add(client, payment_method="Alelo", amount="30")

    assert month(client, "2026-08")["vale"] is None
    assert month(client, "2026-10")["vale"] == {
        "carried": "110.00",
        "credit": "100.00",
        "credit_received": False,
        "credit_day": 20,
        "spent": "30.00",
        "balance": "80.00",
    }
    assert month(client, "2026-11")["vale"]["balance"] == "280.00"


def test_next_installments(client: TestClient) -> None:
    add(client, kind="installment", amount="120", total_months=3)
    add(client, kind="installment", amount="310", total_months=2)
    add(client, kind="installment", amount="999", total_months=9, person="Edu")

    def amounts(value: str) -> list[tuple]:
        return pick(month(client, value)["upcoming_installments"], "month", "amount")

    assert amounts("2026-10") == [
        ("2026-11", "430.00"),
        ("2026-12", "120.00"),
        ("2027-01", "0.00"),
    ]
    assert amounts("2026-07")[-1] == ("2026-10", "430.00")


def test_receivables(client: TestClient, db: Session) -> None:
    def refund(data: dict[str, Any], value: str, received_on: date | None) -> None:
        url = f"/api/entries/{data['id']}/reimbursements/{value}"
        assert client.put(url, json={"settled": True}).status_code == 204
        query = update(Reimbursement).where(Reimbursement.entry_id == data["id"])
        db.execute(query.values(settled_on=received_on))
        db.commit()

    old = {"start_month": "2026-08", "person": "Edu"}
    add(client, description="Devendo", **old)
    refund(add(client, description="Pagou agora", **old), "2026-08", TODAY)
    refund(add(client, description="Pagou antes", **old), "2026-08", date(2026, 9, 2))
    refund(add(client, description="Não se sabe", **old), "2026-08", None)
    refund(add(client, description="Sem dia", person="Lia"), "2026-10", None)
    add(client, description="Futuro", person="Lia", start_month="2026-11")
    refund(
        add(client, description="Adiantado", person="Lia", start_month="2026-12"), "2026-12", TODAY
    )
    add(client, description="Da família")
    add(
        client,
        description="No cartão",
        person="Ana",
        payment_method="Nubank",
        start_month="2026-11",
        occurred_on="2026-10-02",
    )

    found = month(client, "2026-10")["receivables"]

    names = ("description", "settle_month", "received", "received_on")
    assert pick(found, *names) == [
        ("Devendo", "2026-08", False, None),
        ("No cartão", "2026-11", False, None),
        ("Pagou agora", "2026-08", True, "2026-10-18"),
        ("Sem dia", "2026-10", True, None),
        ("Adiantado", "2026-12", True, "2026-10-18"),
    ]
    assert (found[1]["person"], found[1]["payment_method"]) == ("Ana", "Nubank")
    assert found[1]["amount"] == "100.00"
    assert pick(month(client, "2026-08")["receivables"], "description") == [
        ("Devendo",),
        ("Não se sabe",),
    ]


def test_remarks_reach_the_site(client: TestClient) -> None:
    client.put("/api/limits/Lazer", json={"amount": "50"})
    add(client, kind="income", category="Salário", amount="1400")
    add(client, category="Lazer")
    assert month(client, "2026-10")["remarks"] == [
        {"kind": "over_limit", "category": "Lazer", "amount": "50.00", "month": None},
        {"kind": "per_day", "category": None, "amount": "100", "month": None},
    ]


@contextmanager
def counted_queries(engine: Engine) -> Iterator[list[str]]:
    queries: list[str] = []

    def count(_connection, _cursor, statement: str, *_rest: Any) -> None:
        queries.append(statement)

    event.listen(engine, "before_cursor_execute", count)
    try:
        yield queries
    finally:
        event.remove(engine, "before_cursor_execute", count)


def test_number_of_queries_does_not_grow(client: TestClient, engine: Engine) -> None:
    config = {"start_month": "2026-01", "opening_balance": "0", "monthly_credit": "1"}
    client.put("/api/voucher", json=config | {"credit_day": 1})

    def queries() -> int:
        with counted_queries(engine) as found:
            month(client, "2026-10")
        return len(found)

    before = queries()
    for name in ("Itaú", "Nubank", "Viagens"):
        add_card(client, name, 8, 15)
        for start in ("2026-01", "2026-08"):
            on_card = {"payment_method": name, "start_month": start, "day": 15}
            add(client, kind="fixed", **on_card, settled=True)
            add(client, kind="installment", total_months=9, **on_card, person="Edu")
        client.put(f"/api/invoices/{name}/2026-09", json={"paid": True})
    add(client, kind="fixed", start_month="2020-01")

    assert queries() == before <= 15
