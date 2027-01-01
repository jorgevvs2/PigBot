from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.cli import set_user
from app.main import app
from app.persistence.models import Entry


def payload(**changes: Any) -> dict[str, Any]:
    return {
        "id": str(uuid4()),
        "kind": "single",
        "description": "Mercado da semana",
        "category": "Mercado",
        "payment_method": "Pix",
        "amount": "0.10",
        "start_month": "2027-01",
        "day": 10,
    } | changes


def month(client: TestClient, value: str = "2027-01") -> dict[str, Any]:
    response = client.get(f"/api/months/{value}")
    assert response.status_code == 200, response.text
    return response.json()


def test_every_private_route_requires_login(anonymous: TestClient) -> None:
    paths = ["me", "options", "entries", "months/2027-01", "years/2027", "goals", "voucher"]
    for path in paths:
        assert anonymous.get(f"/api/{path}").status_code == 401, path
    assert anonymous.post("/api/entries", json=payload()).status_code == 401
    entry = f"/api/entries/{uuid4()}"
    assert anonymous.delete(entry).status_code == 401
    assert anonymous.put(f"{entry}/reimbursements/2027-01", json={}).status_code == 401
    assert anonymous.delete("/api/goals/Meta: Casa").status_code == 401
    assert anonymous.post("/api/goals", json={"name": "X", "target": None}).status_code == 401
    assert anonymous.put("/api/investments", json={"initial_balance": "1"}).status_code == 401
    assert anonymous.put(entry, json=payload()).status_code == 401
    assert anonymous.put("/api/limits/Lazer", json={"amount": "1"}).status_code == 401


def test_wrong_password_is_rejected(client: TestClient) -> None:
    for username in ("ana", "ninguem"):
        response = client.post("/api/login", json={"username": username, "password": "errada"})
        assert response.status_code == 401


def test_logout_ends_the_session(client: TestClient) -> None:
    token = client.cookies["pigbot_session"]
    client.post("/api/logout")
    with TestClient(app, cookies={"pigbot_session": token}) as other:
        assert other.get("/api/me").status_code == 401


def test_changing_the_password_ends_open_sessions(client: TestClient, db: Session) -> None:
    assert set_user(db, "ana", None, "outra-senha") is False
    assert client.get("/api/me").status_code == 401


def test_short_password_is_refused(client: TestClient, db: Session) -> None:
    with pytest.raises(ValueError, match="pelo menos 8 caracteres"):
        set_user(db, "ana", None, "1234567")
    assert client.get("/api/me").status_code == 200
    assert set_user(db, "ana", None, "12345678") is False


def test_month_tells_when_each_entry_was_registered(client: TestClient) -> None:
    for description, day in (("primeiro", 28), ("segundo", 3)):
        client.post("/api/entries", json=payload(description=description, day=day))

    by_time = sorted(month(client)["occurrences"], key=lambda o: o["created_at"])

    assert [o["description"] for o in by_time] == ["primeiro", "segundo"]


def test_entry_keeps_the_day_it_happened(client: TestClient) -> None:
    data = payload(payment_method="Nubank", occurred_on="2026-12-20")
    assert client.post("/api/entries", json=data).status_code == 201

    [item] = month(client)["occurrences"]
    assert (item["occurred_on"], item["due_date"]) == ("2026-12-20", "2027-01-10")

    client.put(f"/api/entries/{data['id']}", json=data | {"occurred_on": None})
    assert month(client)["occurrences"][0]["occurred_on"] is None


@pytest.mark.parametrize(
    "changes", [{"kind": "fixed", "occurred_on": "2026-12-20"}, {"occurred_on": "0206-12-20"}]
)
def test_invalid_day_of_an_entry_is_refused(client: TestClient, changes: dict[str, Any]) -> None:
    assert client.post("/api/entries", json=payload(**changes)).status_code == 422


def test_creating_the_same_entry_twice_keeps_one(client: TestClient) -> None:
    data = payload(settled=True)

    assert client.post("/api/entries", json=data).status_code == 201
    assert client.post("/api/entries", json=data).status_code == 201

    assert len(client.get("/api/entries").json()) == 1
    summary = month(client)["summary"]
    assert summary["expenses"] == summary["expenses_paid"] == "0.10"


def test_money_is_exact(client: TestClient) -> None:
    for amount in ("0.10", "0.20"):
        client.post("/api/entries", json=payload(amount=amount))
    assert month(client)["summary"]["expenses"] == "0.30"


def test_settling_is_idempotent_and_reversible(client: TestClient) -> None:
    data = payload(kind="fixed")
    client.post("/api/entries", json=data)
    url = f"/api/entries/{data['id']}/settlements/2027-03"

    for settled, expected in ((True, "0.10"), (True, "0.10"), (False, "0.00"), (False, "0.00")):
        assert client.put(url, json={"settled": settled}).status_code == 204
        assert month(client, "2027-03")["summary"]["expenses_paid"] == expected
    assert month(client, "2027-02")["summary"]["expenses_paid"] == "0.00"


def test_cannot_settle_a_month_outside_the_schedule(client: TestClient) -> None:
    data = payload()
    client.post("/api/entries", json=data)
    response = client.put(f"/api/entries/{data['id']}/settlements/2027-02", json={"settled": True})
    assert response.status_code == 422


def test_shortening_an_entry_forgets_later_settlements(client: TestClient) -> None:
    data = payload(kind="fixed")
    client.post("/api/entries", json=data)
    for value in ("2027-01", "2027-03"):
        client.put(f"/api/entries/{data['id']}/settlements/{value}", json={"settled": True})

    response = client.put(f"/api/entries/{data['id']}", json=data | {"total_months": 2})

    assert response.json()["last_month"] == "2027-02"
    assert response.json()["settled_count"] == 1


def test_editing_keeps_the_pix_id(client: TestClient, db: Session) -> None:
    data = payload()
    client.post("/api/entries", json=data)
    pix_id = "E1823612020261230143512345678901"
    db.execute(update(Entry).values(pix_id=pix_id))
    db.commit()

    response = client.put(f"/api/entries/{data['id']}", json=data | {"description": "Feira"})

    assert response.json()["description"] == "Feira"
    assert "pix_id" not in response.json()
    assert db.scalars(select(Entry.pix_id)).one() == pix_id


def test_deleting_an_entry(client: TestClient) -> None:
    data = payload(settled=True)
    client.post("/api/entries", json=data)
    assert client.delete(f"/api/entries/{data['id']}").status_code == 204
    assert client.delete(f"/api/entries/{data['id']}").status_code == 404
    assert month(client)["occurrences"] == []


@pytest.mark.parametrize(
    "changes",
    [
        {"amount": "0"},
        {"amount": "-5"},
        {"amount": "1.234"},
        {"amount": "NaN"},
        {"description": "   "},
        {"day": 32},
        {"category": "Inventada"},
        {"category": "Salário"},
        {"payment_method": None},
        {"kind": "installment"},
        {"kind": "installment", "total_months": 3, "paid_before": 3},
        {"total_months": 3},
        {"kind": "income", "category": "Salário", "person": "Vizinho"},
        {"kind": "contribution", "category": "Mercado"},
        {"kind": "contribution", "category": "Meta: Inexistente"},
        {"kind": "investment", "category": "Mercado"},
        {"start_month": "2027-13"},
    ],
)
def test_invalid_entries_are_rejected(client: TestClient, changes: dict[str, Any]) -> None:
    assert client.post("/api/entries", json=payload(**changes)).status_code == 422
    assert client.get("/api/entries").json() == []


def test_installments_show_their_number(client: TestClient) -> None:
    client.post(
        "/api/entries", json=payload(kind="installment", total_months=12, paid_before=5, day=31)
    )
    [item] = month(client, "2027-02")["occurrences"]
    assert (item["installment"], item["total_months"]) == (7, 12)
    assert item["due_date"] == "2027-02-28"


def test_limits(client: TestClient) -> None:
    client.post("/api/entries", json=payload())
    client.put("/api/limits/Mercado", json={"amount": "900"})
    assert month(client)["categories"][0] == {
        "category": "Mercado",
        "spent": "0.10",
        "limit": "900.00",
    }
    client.put("/api/limits/Mercado", json={"amount": None})
    assert month(client)["categories"][0]["limit"] is None
    assert client.put("/api/limits/Salário", json={"amount": "1"}).status_code == 422


def test_voucher(client: TestClient) -> None:
    assert month(client)["voucher"] is None
    config = {
        "start_month": "2027-01",
        "opening_balance": "10",
        "monthly_credit": "100",
        "credit_day": 23,
    }
    client.put("/api/voucher", json=config)
    client.put("/api/voucher/2027-01", json={"amount": "90", "received": True})
    assert month(client)["voucher"]["available"] == "100.00"
    assert month(client, "2027-02")["voucher"]["forecast"] == "200.00"


def test_goals_count_only_confirmed_savings(client: TestClient) -> None:
    saving = {"kind": "contribution", "category": "Meta: Casa", "payment_method": None}
    client.post("/api/entries", json=payload(**saving, amount="50", settled=True))
    client.post("/api/entries", json=payload(**saving, amount="70"))
    client.put("/api/goals/Meta: Casa", json={"name": "Apartamento", "target": "1000"})

    goals = client.get("/api/goals").json()

    assert goals["goals"][0] == {
        "category": "Meta: Casa",
        "name": "Apartamento",
        "target": "1000.00",
        "initial": "0.00",
        "saved": "50.00",
    }
    assert goals["total"] == "50.00"


def goal(client: TestClient, name: str) -> dict[str, Any]:
    [found] = [g for g in client.get("/api/goals").json()["goals"] if g["name"] == name]
    return found


def test_goals_can_be_created_renamed_and_deleted(client: TestClient) -> None:
    data = {"name": "Carro/Moto", "target": "100", "initial": "40"}
    assert client.post("/api/goals", json=data).status_code == 201
    assert client.post("/api/goals", json=data).status_code == 409
    category = goal(client, "Carro/Moto")["category"]
    saving = {"kind": "contribution", "category": category, "payment_method": None}
    client.post("/api/entries", json=payload(**saving, amount="60", settled=True))
    url = f"/api/goals/{category}"

    assert client.put(url, json=data | {"name": "Casa"}).status_code == 409
    assert client.put(url, json=data | {"name": "Moto"}).status_code == 204
    assert goal(client, "Moto")["saved"] == "100.00"
    assert month(client)["occurrences"][0]["category"] == "Moto"
    assert client.get("/api/goals").json()["completed"] == 1

    assert client.delete(url).status_code == 204
    assert client.delete(url).status_code == 404
    goals = client.get("/api/goals").json()
    assert (goals["without_goal"], goals["total"]) == ("60.00", "60.00")
    assert client.post("/api/entries", json=payload(**saving)).status_code == 422


def test_goals_up_to_a_month(client: TestClient) -> None:
    saving = {"kind": "contribution", "category": "Meta: Casa", "payment_method": None}
    client.post("/api/entries", json=payload(**saving, settled=True))
    assert client.get("/api/goals?month=2026-12").json()["total"] == "0.00"
    assert client.get("/api/goals?month=2027-01").json()["total"] == "0.10"
    assert month(client, "2026-12")["saved"] == "0.00"


def test_refund_is_confirmed_apart_from_the_payment(client: TestClient) -> None:
    data = payload(person="Edu", settled=True)
    client.post("/api/entries", json=data)
    url = f"/api/entries/{data['id']}/reimbursements/2027-01"
    assert month(client)["summary"]["third_party_fronted"] == "0.10"

    for received, pending in ((True, "0.00"), (True, "0.00"), (False, "0.10"), (True, "0.00")):
        assert client.put(url, json={"settled": received}).status_code == 204
        result = month(client)
        assert result["people"] == [
            {"person": "Edu", "count": 1, "total": "0.10", "pending": pending}
        ]
        assert result["occurrences"][0]["settled"] is True

    # Without a person there is nothing to refund, even if the person comes back.
    for person in (None, "Edu"):
        client.put(f"/api/entries/{data['id']}", json=data | {"person": person})
    assert month(client)["summary"]["third_party_received"] == "0.00"


def test_only_other_peoples_purchases_are_refunded(client: TestClient) -> None:
    data = payload(reimbursed=True)
    client.post("/api/entries", json=data)
    url = f"/api/entries/{data['id']}/reimbursements"
    assert client.put(f"{url}/2027-01", json={"settled": True}).status_code == 422


def test_investments(client: TestClient) -> None:
    data = {"category": "Investimentos", "payment_method": None, "settled": True}
    client.put("/api/investments", json={"initial_balance": "10"})
    client.post("/api/entries", json=payload(kind="investment", amount="5", **data))
    client.post("/api/entries", json=payload(kind="yield", amount="1", **data))

    result = month(client)
    assert (result["invested"], result["initial_investment"]) == ("16.00", "10.00")
    assert result["summary"]["actual_balance"] == "-5.00"
    year = client.get("/api/years/2027").json()
    assert [m["invested"] for m in year] == ["16.00"] * 12


def test_standard_voucher_credit_follows_the_configuration(client: TestClient) -> None:
    config = {
        "start_month": "2027-01",
        "opening_balance": "0",
        "monthly_credit": "100",
        "credit_day": 23,
    }
    client.put("/api/voucher", json=config)
    client.put("/api/voucher/2027-01", json={"amount": "100", "received": True})
    client.put("/api/voucher/2027-02", json={"amount": "70", "received": True})
    client.put("/api/voucher", json=config | {"monthly_credit": "120"})
    assert month(client)["voucher"]["available"] == "120.00"
    assert month(client, "2027-02")["voucher"]["available"] == "190.00"


def test_year_has_twelve_months(client: TestClient) -> None:
    client.post("/api/entries", json=payload(kind="fixed", start_month="2027-06"))
    year = client.get("/api/years/2027").json()
    assert [m["expenses"] for m in year] == ["0.00"] * 5 + ["0.10"] * 7
