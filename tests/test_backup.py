import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.backup import MAX_BYTES
from app.clock import local_today
from app.main import app
from app.persistence.models import (
    Card,
    Entry,
    Goal,
    InvoicePayment,
    Reimbursement,
    Settlement,
)

PIX_ID = "E1823612020270108143512345678901"


def record(**changes: Any) -> dict[str, Any]:
    return {
        "id": "planner-1",
        "title": "Padaria",
        "type": "Gasto único",
        "category": "Mercado",
        "method": "Pix",
        "amount": 64.37,
        "date": "2027-01-08",
        "months": 1,
        "paidBefore": 0,
        "totalInstallments": 0,
        "paid": ["2027-01"],
        "reimbursed": [],
        "person": "",
    } | changes


def backup(*records: dict[str, Any], **changes: Any) -> dict[str, Any]:
    return {
        "format": "samyllab-finance-v1",
        "records": list(records),
        "goals": [],
        "alelo": {
            "start": "2026-12",
            "opening": 0,
            "monthly": 0,
            "day": 23,
            "received": [],
            "overrides": {},
        },
        "investInitial": 0,
        "categories": [],
        "accounts": [],
        "limits": [],
    } | changes


FULL = backup(
    record(source="Conciliação; compra em 2026-12-16"),
    record(
        id="planner-2",
        title="Geladeira",
        type="Parcelado",
        category="Casa",
        method="Itaú",
        amount=318.46,
        months=6,
        paidBefore=6,
        totalInstallments=12,
        paid=["2027-01", "2027-02"],
    ),
    record(
        id="54f0d754-0a5f-4ce7-94bc-40c0245acc48",
        title="Sofá",
        type="Parcelado",
        category="Outras",
        months=10,
        totalInstallments=10,
        person="Vizinha",
        reimbursed=["2027-01"],
    ),
    record(id="f", title="Aluguel", type="Fixo", category="Casa", amount=500, months=13),
    record(id="s", title="Salário", type="Receita fixa", category="Salário", months=360, paid=[]),
    record(id="d", title="Décimo terceiro", type="Receita avulsa", category="Salário"),
    record(id="g", title="guardado", type="Saldo inicial", category="Guardado sem meta"),
    record(id="m", title="Motor", type="Aporte", category="Motores meta", amount=0.1),
    record(id="i", title="Tesouro", type="Aplicação", category="Outras"),
    record(id="r", title="Volta", type="Resgate", category="Investimentos"),
    goals=[
        {
            "id": "1",
            "title": "Casa",
            "target": 20000,
            "initial": 0,
            "category": "Renovação da casa",
        },
        {"id": "2", "title": "Motores meta", "target": 0, "initial": 5, "category": "Motores meta"},
    ],
    investInitial=150.5,
    alelo={
        "start": "2026-12",
        "opening": 250.3,
        "monthly": 750.15,
        "day": 23,
        "received": ["2026-12"],
        "overrides": {"2027-01": 900.5},
    },
    limits=[{"category": "Mercado", "amount": 800}],
)


def send(client: TestClient, data: Any, **params: Any) -> Any:
    return client.post("/api/backup", params={"dry_run": False} | params, json=data)


def export(client: TestClient) -> dict[str, Any]:
    response = client.get("/api/backup")
    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    return json.loads(response.text, parse_float=Decimal)


def by_id(data: dict[str, Any]) -> dict[str, Any]:
    return {item["id"]: item for item in data["records"]}


def without_creation(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: v for k, v in item.items() if k != "createdAt"} for item in records]


def test_backup_requires_login(anonymous: TestClient) -> None:
    assert anonymous.get("/api/backup").status_code == 401
    assert send(anonymous, FULL).status_code == 401


def test_exported_file_matches_the_imported_one(client: TestClient) -> None:
    assert send(client, FULL, replace=True).status_code == 200

    exported = export(client)

    expected = by_id(json.loads(json.dumps(FULL), parse_float=Decimal))
    assert by_id({"records": without_creation(exported["records"])}) == expected
    assert exported["alelo"] == json.loads(json.dumps(FULL["alelo"]), parse_float=Decimal)
    assert exported["limits"] == [{"category": "Mercado", "amount": 800}]
    assert exported["investInitial"] == Decimal("150.5")
    goals = [(g["title"], g["target"], g["initial"]) for g in exported["goals"]]
    assert goals == [("Casa", 20000, 0), ("Motores meta", 0, 5)]


@pytest.mark.parametrize("replace", [False, True])
def test_importing_twice_changes_nothing(client: TestClient, replace: bool) -> None:
    first = send(client, FULL, replace=replace).json()
    before = export(client)
    second = send(client, FULL, replace=replace).json()

    assert (first["created"], first["updated"]) == (10, 0)
    assert (second["created"], second["updated"], second["removed"]) == (0, 10, 0)
    assert export(client) == before


def test_simultaneous_imports_do_not_conflict(client: TestClient) -> None:
    with ThreadPoolExecutor() as pool:
        responses = list(pool.map(lambda i: send(client, FULL, replace=i % 2 == 0), range(6)))
    assert [r.status_code for r in responses] == [200] * 6
    assert len(export(client)["records"]) == 10


def test_own_export_can_be_restored(client: TestClient) -> None:
    send(client, FULL)
    before = client.get("/api/backup")
    entries = client.get("/api/entries").json()

    client.delete(f"/api/entries/{entries[0]['id']}")
    response = client.post("/api/backup?dry_run=false&replace=true", content=before.content)

    assert response.status_code == 200
    assert client.get("/api/backup").text == before.text


def test_a_big_export_can_be_restored(client: TestClient) -> None:
    """The export has no limit, so the import must take what years of use produce."""
    records = [record(id=f"big-{number}", title=f"Compra {number}") for number in range(3_500)]
    assert send(client, backup(*records)).status_code == 200
    before = client.get("/api/backup")

    response = client.post("/api/backup?dry_run=false&replace=true", content=before.content)

    assert response.status_code == 200
    assert len(export(client)["records"]) == 3_500


def test_day_31_survives_a_short_first_month(client: TestClient) -> None:
    entry = {
        "id": "54f0d754-0a5f-4ce7-94bc-40c0245acc48",
        "kind": "fixed",
        "description": "Internet",
        "category": "Outras",
        "payment_method": "Pix",
        "amount": "10",
        "start_month": "2027-02",
        "day": 31,
    }
    client.post("/api/entries", json=entry)
    content = client.get("/api/backup").content
    client.post("/api/backup?dry_run=false&replace=true", content=content)

    [restored] = client.get("/api/entries").json()
    assert (restored["day"], restored["total_months"]) == (31, None)


def test_dry_run_is_the_default_and_writes_nothing(client: TestClient) -> None:
    response = client.post("/api/backup?replace=true", json=FULL)
    assert response.json()["created"] == 10
    assert export(client)["records"] == []


def test_merge_updates_and_keeps_the_rest(client: TestClient) -> None:
    send(client, backup(record(), record(id="outro", title="Feira")))

    result = send(client, backup(record(amount=10, paid=[]), record(id="novo"))).json()

    assert (result["created"], result["updated"], result["removed"]) == (1, 1, 0)
    records = by_id(export(client))
    assert set(records) == {"planner-1", "outro", "novo"}
    assert (records["planner-1"]["amount"], records["planner-1"]["paid"]) == (10, [])


def test_replace_leaves_only_the_file(client: TestClient) -> None:
    send(client, FULL)
    result = send(client, backup(record(id="novo")), replace=True).json()

    assert (result["created"], result["removed"]) == (1, 10)
    exported = export(client)
    assert set(by_id(exported)) == {"novo"}
    assert exported["goals"] == exported["limits"] == exported["alelo"]["received"] == []


def test_merge_warns_about_the_same_entry_under_another_id(client: TestClient) -> None:
    send(client, backup(record()))
    again = backup(record(id="outro-id"))
    assert send(client, again, dry_run=True).json()["possible_duplicates"] == 1
    assert send(client, again, dry_run=True, replace=True).json()["possible_duplicates"] == 0


def test_unknown_names_become_other_with_a_warning(client: TestClient) -> None:
    result = send(client, backup(record(category="Cripto", method="Inter"))).json()
    assert len(result["warnings"]) == 2
    [item] = export(client)["records"]
    assert (item["category"], item["method"]) == ("Outras", "Outro")


def test_any_number_of_goals(client: TestClient) -> None:
    goals = [{"id": str(i), "title": f"Meta {i}", "category": "Mesma"} for i in range(5)]
    saving = record(id="a", type="Aporte", category="Mesma")
    for _ in range(2):
        assert send(client, backup(saving, goals=goals), replace=True).status_code == 200
    stored = client.get("/api/goals").json()["goals"]
    assert [(g["name"], g["saved"]) for g in stored] == [("Meta 0", "64.37")] + [
        (f"Meta {i}", "0.00") for i in range(1, 5)
    ]


def test_goal_missing_from_the_file(client: TestClient) -> None:
    client.post("/api/goals", json={"name": "Carro", "target": None})
    result = send(client, backup(record(type="Aporte", category="Carro"))).json()
    assert result["warnings"] == []
    file = backup(record(type="Aporte", category="Reserva de emergência"))
    send(client, file, replace=True)
    [goal] = client.get("/api/goals").json()["goals"]
    assert (goal["name"], goal["saved"]) == ("Reserva", "64.37")


def test_amounts_are_exact(client: TestClient) -> None:
    send(client, backup(record(id="a", amount=0.1), record(id="b", amount=0.2)))
    summary = client.get("/api/months/2027-01").json()["summary"]
    assert summary["expenses"] == "0.30"


@pytest.mark.parametrize(
    "data",
    [
        [],
        {"format": "outro"},
        backup(record(), record()),
        backup(record(), record(id="x", amount=-1)),
        backup(record(), record(id="x", amount=1.234)),
        backup(record(), record(id="x", date="2027-02-30")),
        backup(record(), record(id="x", paid=["2027-13"])),
        backup(record(), record(id="x", type="Empréstimo")),
        backup(record(), record(id="x", title=" ")),
        backup(record(), "texto"),
        backup(record(title="a\0b")),
        backup(record(pixId=PIX_ID), record(id="x", pixId=PIX_ID)),
        backup(record(pixId=PIX_ID[:-1])),
        backup(record(), investInitial=-10),
        backup(record(), goals=[{"id": "1", "title": "Casa", "initial": -5}]),
    ],
)
def test_a_bad_file_changes_nothing(client: TestClient, data: Any) -> None:
    send(client, backup(record(id="antigo")))
    response = send(client, data, replace=True)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)
    assert set(by_id(export(client))) == {"antigo"}


def test_not_json_and_too_large(client: TestClient) -> None:
    for content, expected in ((b"{", 422), (b"\xff\xfe", 422), (b" " * (MAX_BYTES + 1), 413)):
        assert client.post("/api/backup", content=content).status_code == expected


@pytest.mark.parametrize("replace", [False, True])
def test_pix_id_survives_a_backup(client: TestClient, replace: bool) -> None:
    data = backup(record(pixId=PIX_ID), record(id="sem"))
    for _ in range(2):
        assert send(client, data, replace=replace).status_code == 200

    records = by_id(export(client))
    assert records["planner-1"]["pixId"] == PIX_ID
    assert "pixId" not in records["sem"]


def test_old_file_keeps_the_pix_id(client: TestClient) -> None:
    send(client, backup(record(pixId=PIX_ID)))
    send(client, backup(record(title="Feira")))

    [entry] = export(client)["records"]
    assert (entry["title"], entry["pixId"]) == ("Feira", PIX_ID)


def test_pix_id_of_another_entry(client: TestClient) -> None:
    send(client, backup(record(pixId=PIX_ID)))
    again = backup(record(id="outro", title="Feira", pixId=PIX_ID))

    preview = send(client, again, dry_run=True).json()
    response = send(client, again)

    assert response.status_code == 200
    assert response.json()["warnings"] == preview["warnings"]
    assert "Feira" in preview["warnings"][0]
    records = by_id(export(client))
    assert records["planner-1"]["pixId"] == PIX_ID
    assert "pixId" not in records["outro"]


def test_day_of_the_purchase_survives_the_backup(client: TestClient) -> None:
    bought = record(method="Nubank", occurredOn="2026-12-20")
    send(client, backup(bought))
    assert by_id(export(client))["planner-1"]["occurredOn"] == "2026-12-20"

    # A file from before this date existed does not erase it.
    send(client, backup(record(method="Nubank")))
    assert by_id(export(client))["planner-1"]["occurredOn"] == "2026-12-20"

    send(client, backup(record(method="Nubank")), replace=True)
    assert "occurredOn" not in by_id(export(client))["planner-1"]


OLD = backup(
    record(id="aluguel", type="Fixo", category="Moradia", months=360, paid=[]),
    record(id="luz", category="Energia e água"),
    record(id="casa", category="Renovação da casa"),
    record(id="vale", category="Saúde", method="Alelo"),
    record(id="extra", type="Receita avulsa", category="Outros", method="Alelo"),
    record(id="fundo", type="Aplicação", category="Outros"),
    limits=[
        {"category": "Moradia", "amount": 1000},
        {"category": "Energia e água", "amount": 200},
    ],
)


@pytest.mark.parametrize("replace", [False, True])
def test_importing_an_old_file_converts_categories_and_limits(
    client: TestClient, replace: bool
) -> None:
    first = send(client, OLD, replace=replace).json()
    before = export(client)
    second = send(client, OLD, replace=replace).json()

    assert first["warnings"] == second["warnings"] == []
    assert (first["created"], second["created"], second["removed"]) == (6, 0, 0)
    assert export(client) == before
    assert {id_: item["category"] for id_, item in by_id(before).items()} == {
        "aluguel": "Casa",
        "luz": "Casa",
        "casa": "Casa",
        "vale": "Mercado",
        "extra": "Outras",
        "fundo": "Outras",
    }
    assert before["limits"] == [{"category": "Casa", "amount": Decimal("1200.00")}]


def test_repeated_limit_of_an_old_category_keeps_the_last_amount(client: TestClient) -> None:
    amounts = (("Moradia", 1000), ("Energia e água", 200), ("Moradia", 900), ("Moradia", 0))
    limits = [{"category": name, "amount": amount} for name, amount in amounts]

    send(client, backup(limits=limits))

    assert export(client)["limits"] == [{"category": "Casa", "amount": Decimal("1100.00")}]


def test_old_file_warns_before_replacing_a_limit_that_joins_categories(client: TestClient) -> None:
    for category in ("Casa", "Mercado", "Pets"):
        client.put(f"/api/limits/{category}", json={"amount": "1200"})
    names = ("Moradia", "Mercado", "Gatas", "Delivery")
    old = backup(limits=[{"category": name, "amount": 1000} for name in names])
    warning = "O limite de “Casa” reúne categorias antigas e é trocado pelo do arquivo."

    assert send(client, old, dry_run=True, replace=True).json()["warnings"] == []
    assert send(client, old | {"categorySet": "design"}, dry_run=True).json()["warnings"] == []
    assert send(client, old, dry_run=True).json()["warnings"] == [warning]
    assert send(client, old).json()["warnings"] == [warning]
    # The same file again changes nothing, so there is nothing to warn about.
    assert send(client, old).json()["warnings"] == []


def test_own_export_keeps_what_was_paid_with_the_voucher(client: TestClient) -> None:
    for number, category in enumerate(("Lazer", "Transporte", "Saúde", "Educação")):
        entry = {
            "id": f"54f0d754-0a5f-4ce7-94bc-40c0245acc4{number}",
            "kind": "single",
            "description": category,
            "category": category,
            "payment_method": "Alelo",
            "amount": "10",
            "start_month": "2027-01",
            "day": 5,
        }
        assert client.post("/api/entries", json=entry).status_code == 201
    content = client.get("/api/backup").content

    for _ in range(2):
        response = client.post("/api/backup?dry_run=false&replace=false", content=content)
        assert (response.json()["created"], response.json()["warnings"]) == (0, [])
    client.post("/api/backup?dry_run=false&replace=true", content=content)

    entries = client.get("/api/entries").json()
    assert {e["description"]: e["category"] for e in entries} == {
        name: name for name in ("Lazer", "Transporte", "Saúde", "Educação")
    }
    again = client.post("/api/backup?dry_run=false", content=content).json()
    assert again["created"] == 0


@pytest.mark.parametrize(
    ("marker", "expected"),
    [({}, ("Mercado", "Mercado")), ({"categorySet": "design"}, ("Lazer", "Lazer"))],
)
def test_the_voucher_rule_is_only_for_old_files(
    client: TestClient, marker: dict[str, str], expected: tuple[str, str]
) -> None:
    file = backup(
        record(id="a", category="Lazer", method="Alelo"),
        record(id="b", category="Delivery", method="Alelo"),
        **marker,
    )

    send(client, file)

    records = by_id(export(client))
    assert (records["a"]["category"], records["b"]["category"]) == expected


@pytest.mark.parametrize("replace", [False, True])
def test_purchases_on_a_new_card(client: TestClient, replace: bool) -> None:
    file = backup(record(method="Viagens"), record(id="b", method="a\x01b"))
    params = {"dry_run": False, "replace": replace}

    # Without the card, the purchases are kept in another payment method.
    response = client.post("/api/backup", params=params, json=file)
    assert response.status_code == 200
    assert "O pagamento “Viagens” não existe aqui e vira “Outro”." in response.json()["warnings"]
    assert {e["payment_method"] for e in client.get("/api/entries").json()} == {"Outro"}

    card = {"name": "Viagens", "bank": "Banco", "color": "blue", "closing_day": 3, "due_day": 10}
    client.post("/api/cards", json=card | {"id": "54f0d754-0a5f-4ce7-94bc-40c0245acc48"})
    client.post("/api/backup", params=params, json=file)
    content = client.get("/api/backup").content
    response = client.post("/api/backup", params=params, content=content)
    assert response.json()["warnings"] == []
    methods = {r["method"] for r in by_id(export(client)).values()}
    assert methods == {"Viagens", "Outro"}


CARD = {
    "paymentMethod": "Viagens",
    "name": "Férias",
    "bank": "Banco",
    "color": "blue",
    "closingDay": 31,
    "dueDay": 10,
    "inactiveSince": "2026-12-05",
}
NO_DATES = CARD | {"paymentMethod": "Itaú", "name": "Itaú", "closingDay": None, "dueDay": None}
PAID = {"card": "Viagens", "month": "2027-01", "paidOn": "2027-01-09"}


def rows(db: Session, table: Any) -> list[dict[str, Any]]:
    db.rollback()
    columns = table.__table__.columns
    statement = select(*columns).order_by(*table.__table__.primary_key)
    return [dict(row) for row in db.execute(statement).mappings()]


def everything(db: Session) -> dict[str, list[dict[str, Any]]]:
    tables = (Entry, Goal, Settlement, Reimbursement, Card, InvoicePayment)
    return {table.__tablename__: rows(db, table) for table in tables}


@pytest.mark.parametrize("replace", [False, True])
def test_savings_origin_and_monthly_survive_a_round_trip(client: TestClient, replace: bool) -> None:
    goals = [{"id": "1", "title": "Carro", "target": 900, "monthly": 150.5, "category": "Carro"}]
    saving = record(type="Aporte", category="Carro", method="Nubank", savedFrom="Conta do Itaú")
    send(client, backup(saving, goals=goals), replace=True)
    content = client.get("/api/backup").content

    exported = export(client)
    assert exported["records"][0]["savedFrom"] == "Conta do Itaú"
    assert exported["goals"][0]["monthly"] == Decimal("150.5")
    for _ in range(2):
        response = client.post(
            "/api/backup", params={"dry_run": False, "replace": replace}, content=content
        )
        assert (response.json()["created"], response.json()["warnings"]) == (0, [])
        assert export(client) == exported

    # Without the fields, a merge keeps them and a replace leaves only what is in the file.
    del goals[0]["monthly"], saving["savedFrom"]
    send(client, backup(saving, goals=goals), replace=replace)
    exported = export(client)
    assert exported["records"][0].get("savedFrom") == (None if replace else "Conta do Itaú")
    assert exported["goals"][0]["monthly"] == (0 if replace else Decimal("150.5"))


def test_merging_can_clear_the_monthly_amount_of_a_goal(client: TestClient) -> None:
    goal = {"id": "1", "title": "Carro", "category": "Carro"}
    send(client, backup(goals=[goal | {"monthly": 150}]))
    send(client, backup(goals=[goal | {"monthly": 0}]))
    [carro] = [g for g in client.get("/api/goals").json()["goals"] if g["name"] == "Carro"]
    assert carro["monthly"] is None


def test_everything_survives_in_an_empty_database(client: TestClient, db: Session) -> None:
    card = {"name": "Viagens", "bank": "Banco", "color": "green", "closing_day": 3, "due_day": 31}
    client.post("/api/cards", json=card | {"id": "54f0d754-0a5f-4ce7-94bc-40c0245acc48"})
    no_dates = {"name": "Reserva", "closing_day": None, "due_day": None}
    client.post("/api/cards", json=card | no_dates | {"id": "54f0d754-0a5f-4ce7-94bc-40c0245acc49"})
    client.put("/api/cards/Reserva/active", json={"active": False})
    client.put("/api/invoices/Viagens/2027-01", json={"paid": True})
    db.add(InvoicePayment(payment_method="Viagens", month=date(2026, 12, 1), paid_on=None))
    db.commit()
    send(
        client,
        backup(
            record(method="Viagens", person="Edu", paid=[], type="Fixo", months=360),
            record(id="g", type="Aporte", category="Viagem", method="Viagens", savedFrom="Conta"),
        ),
    )
    nowhere = {
        "id": "54f0d754-0a5f-4ce7-94bc-40c0245acc50",
        "kind": "contribution",
        "description": "Sem conta",
        "category": "Guardado sem meta",
        "payment_method": None,
        "amount": "10",
        "start_month": "2027-01",
        "day": 5,
    }
    assert client.post("/api/entries", json=nowhere).status_code == 201
    other = {"kind": "income", "category": "Outras", "payment_method": "Outro"}
    other["id"] = "54f0d754-0a5f-4ce7-94bc-40c0245acc51"
    assert client.post("/api/entries", json=nowhere | other).status_code == 201
    entry_id = next(e["id"] for e in client.get("/api/entries").json() if e["person"])
    for path in ("settlements", "reimbursements"):
        for month in ("2027-01", "2027-03"):
            client.put(f"/api/entries/{entry_id}/{path}/{month}", json={"settled": True})
    db.execute(
        update(Settlement)
        .where(Settlement.month == date(2027, 3, 1))
        .values(settled_on=date(2027, 3, 7))
    )
    db.commit()
    before = everything(db)
    content = client.get("/api/backup").content

    # Merging its own file changes nothing, not even what the file does not carry.
    result = client.post("/api/backup?dry_run=false", content=content).json()
    assert (result["created"], result["warnings"]) == (0, [])
    assert everything(db) == before

    empty = backup(cards=[], invoicePayments=[])
    send(client, empty, replace=True)
    assert set(map(len, everything(db).values())) == {0}

    for created, replace in ((4, False), (0, False), (0, True)):
        response = client.post(
            "/api/backup", params={"dry_run": False, "replace": replace}, content=content
        )
        assert (response.json()["created"], response.json()["warnings"]) == (created, [])
        assert client.get("/api/backup").content == content
    after = everything(db)
    for row in (*before["cards"], *after["cards"]):
        del row["request_id"]
    assert after == before


def test_cards_and_invoices_of_the_file(client: TestClient, db: Session) -> None:
    unknown = {"card": "Itaú", "month": "2026-12", "paidOn": None}
    file = backup(record(method="Viagens"), cards=[CARD, NO_DATES], invoicePayments=[PAID, unknown])

    for created in (1, 0):
        result = send(client, file).json()
        assert (result["created"], result["warnings"]) == (created, [])
        exported = export(client)
        assert exported["cards"] == [CARD, NO_DATES]
        assert exported["invoicePayments"] == [unknown, PAID]
        assert exported["records"][0]["method"] == "Viagens"
        assert "Viagens" in exported["accounts"]


def test_dry_run_knows_the_cards_of_the_file(client: TestClient, db: Session) -> None:
    file = backup(record(method="Viagens"), cards=[CARD], invoicePayments=[PAID])
    for replace in (False, True):
        assert send(client, file, dry_run=True, replace=replace).json()["warnings"] == []
    assert rows(db, Card) == []


def test_merging_a_card_keeps_its_payments_and_request(client: TestClient, db: Session) -> None:
    request_id = "54f0d754-0a5f-4ce7-94bc-40c0245acc48"
    card = {"name": "Viagens", "bank": "Banco", "color": "green", "closing_day": 3, "due_day": 9}
    client.post("/api/cards", json=card | {"id": request_id})
    for month in ("2026-11", "2027-01"):
        client.put(f"/api/invoices/Viagens/{month}", json={"paid": True})
    db.execute(update(InvoicePayment).values(paid_on=date(2027, 1, 2)))
    db.commit()

    send(client, backup(cards=[CARD], invoicePayments=[PAID | {"paidOn": None}]))

    [stored] = rows(db, Card)
    assert (stored["name"], stored["color"]) == ("Férias", "blue")
    # An unknown day does not erase the one that is known.
    assert [(p["month"], p["paid_on"]) for p in rows(db, InvoicePayment)] == [
        (date(2026, 11, 1), date(2027, 1, 2)),
        (date(2027, 1, 1), date(2027, 1, 2)),
    ]
    # Sending the first request again still finds the card.
    client.post("/api/cards", json=card | {"id": request_id})
    assert len(rows(db, Card)) == 1


def test_replacing_cards(client: TestClient, db: Session) -> None:
    send(client, backup(cards=[CARD, NO_DATES], invoicePayments=[PAID]))

    # A file from before the cards existed says nothing about them.
    assert send(client, backup(record(method="Viagens")), replace=True).json()["warnings"] == []
    assert (len(rows(db, Card)), len(rows(db, InvoicePayment))) == (2, 1)

    # The card leaves together with its payments, so the purchase cannot use it.
    file = backup(record(method="Viagens"), cards=[NO_DATES], invoicePayments=[PAID])
    preview = send(client, file, replace=True, dry_run=True).json()
    assert send(client, file, replace=True).json()["warnings"] == preview["warnings"]
    assert len(preview["warnings"]) == 2
    assert [card["payment_method"] for card in rows(db, Card)] == ["Itaú"]
    assert rows(db, InvoicePayment) == []


def test_payment_of_an_unknown_card_is_left_out(client: TestClient, db: Session) -> None:
    result = send(client, backup(invoicePayments=[PAID])).json()
    assert result["warnings"] == [
        "As faturas pagas de “Viagens” ficam de fora: o cartão não existe aqui."
    ]
    assert rows(db, InvoicePayment) == []


def test_day_of_a_confirmation(client: TestClient, db: Session) -> None:
    item = record(
        type="Fixo",
        months=360,
        person="Edu",
        amount=64,
        paid=["2027-01", "2027-02"],
        paidOn={"2027-01": "2027-01-09"},
        reimbursed=["2027-01"],
        reimbursedOn={"2027-01": "2027-01-15"},
    )
    send(client, backup(item))
    assert without_creation(export(client)["records"]) == [item]

    old = {key: value for key, value in item.items() if key not in ("paidOn", "reimbursedOn")}
    send(client, backup(old))
    assert without_creation(export(client)["records"]) == [item]

    # No longer paid in the file, so the day goes away too.
    send(client, backup(old | {"paid": ["2027-02"]}))
    send(client, backup(old))
    assert [row["settled_on"] for row in rows(db, Settlement)] == [None, None]
    assert [row["settled_on"] for row in rows(db, Reimbursement)] == [date(2027, 1, 15)]

    send(client, backup(old), replace=True)
    assert [row["settled_on"] for row in rows(db, Reimbursement)] == [None]


@pytest.mark.parametrize(
    "data",
    [
        backup(cards=[CARD | {"color": "pink"}]),
        backup(cards=[CARD | {"closingDay": 32}]),
        backup(cards=[CARD | {"dueDay": None}]),
        backup(cards=[CARD | {"name": " "}]),
        backup(cards=[CARD | {"inactiveSince": "2027-02-30"}]),
        backup(cards=[CARD | {"inactiveSince": "0206-12-20"}]),
        backup(cards=[CARD | {"paymentMethod": "pix"}]),
        backup(cards=[CARD | {"paymentMethod": "a/b"}]),
        backup(cards=[CARD | {"paymentMethod": "x" * 31}]),
        backup(cards=[CARD, CARD]),
        backup(cards=[CARD, CARD | {"paymentMethod": "VIAGENS"}]),
        backup(record(createdAt="2027-02-30T10:00:00+00:00")),
        backup(record(createdAt="2027-01-08T10:00:00")),
        backup(record(createdAt="0206-12-20T10:00:00+00:00")),
        backup(invoicePayments=[PAID | {"month": "2027-13"}]),
        backup(invoicePayments=[PAID | {"paidOn": "ontem"}]),
        backup(record(paidOn={"2027-13": "2027-01-09"})),
        backup(record(paidOn={"2027-01": "0206-12-20"})),
        backup(record(reimbursedOn={"2027-01": "ontem"})),
        backup(record(savedFrom="Conta do Itaú")),
        backup(record(type="Aporte", savedFrom="x" * 81)),
        backup(goals=[{"id": "1", "title": "Casa", "monthly": -5}]),
    ],
)
def test_bad_new_fields_are_refused(client: TestClient, data: Any) -> None:
    response = send(client, data, replace=True)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)


def test_a_bad_card_is_named(client: TestClient) -> None:
    response = send(client, backup(cards=[CARD, NO_DATES | {"color": "pink"}]))
    assert response.json()["detail"] == "Cartão 2 (“Itaú”): o campo “color” é inválido."


@pytest.mark.parametrize("key", ["Viagens", "VIAGENS"])
def test_replacing_cards_without_the_invoices_keeps_them(
    client: TestClient, db: Session, key: str
) -> None:
    other = {"card": "Itaú", "month": "2027-01", "paidOn": None}
    send(client, backup(cards=[CARD, NO_DATES], invoicePayments=[PAID, other]))

    for _ in range(2):
        send(client, backup(cards=[CARD | {"paymentMethod": key}]), replace=True)
        assert [card["payment_method"] for card in rows(db, Card)] == [key]
        assert export(client)["invoicePayments"] == [PAID | {"card": key}]

    send(client, backup(cards=[CARD | {"paymentMethod": key}], invoicePayments=[]), replace=True)
    assert rows(db, InvoicePayment) == []


def test_cards_that_differ_only_in_letter_case(client: TestClient, db: Session) -> None:
    upper = CARD | {"paymentMethod": "VIAGENS", "name": "Outro nome"}
    response = send(client, backup(cards=[CARD, upper]))
    assert response.json()["detail"] == "O arquivo tem cartões repetidos: “Outro nome”."

    send(client, backup(cards=[CARD], invoicePayments=[PAID]))
    file = backup(
        record(method="VIAGENS"),
        cards=[upper],
        invoicePayments=[{"card": "VIAGENS", "month": "2027-02", "paidOn": None}],
    )
    for created in (1, 0):
        result = send(client, file).json()
        assert (result["created"], result["warnings"]) == (created, [])
        [card] = rows(db, Card)
        assert (card["payment_method"], card["name"]) == ("Viagens", "Outro nome")
        assert [p["payment_method"] for p in rows(db, InvoicePayment)] == ["Viagens"] * 2
        assert export(client)["records"][0]["method"] == "Viagens"


def test_empty_method_is_not_the_other_method(client: TestClient, db: Session) -> None:
    income = {"type": "Receita avulsa", "category": "Outras"}
    file = backup(
        record(id="old", method="Outro", **income),
        record(id="chosen", method="Outro", otherMethod=True, **income),
        record(id="unknown", method="Inter", **income),
    )

    result = send(client, file).json()

    assert result["warnings"] == ["O pagamento “Inter” não existe aqui e fica em branco."]
    methods = {row["external_id"]: row["payment_method"] for row in rows(db, Entry)}
    assert methods == {"old": None, "chosen": "Outro", "unknown": None}
    exported = by_id(export(client))
    assert {item["method"] for item in exported.values()} == {"Outro"}
    assert [id_ for id_, item in exported.items() if "otherMethod" in item] == ["chosen"]


def test_registration_time_survives(client: TestClient) -> None:
    def created() -> dict[str, str]:
        return {id_: item["createdAt"] for id_, item in by_id(export(client)).items()}

    first, second = "2027-01-08T10:00:00.123456+00:00", "2027-01-08T09:00:00+00:00"
    file = backup(record(id="a", createdAt=first), record(id="b", createdAt=second))
    send(client, file)
    assert created() == {"a": first, "b": second}
    assert [r["id"] for r in export(client)["records"]] == ["b", "a"]

    # A merge never changes it, nor does a file without it, even when replacing.
    send(client, backup(record(id="a", createdAt=second)))
    assert created()["a"] == first
    send(client, backup(record(id="a"), record(id="b")), replace=True)
    assert created() == {"a": first, "b": second}

    send(client, backup(record(id="a", createdAt=second)), replace=True)
    assert created() == {"a": second}


def test_entries_registered_together_have_a_fixed_order(client: TestClient) -> None:
    ids = [f"54f0d754-0a5f-4ce7-94bc-40c0245acc5{n}" for n in (3, 1, 4, 0, 2)]
    send(client, backup(*(record(id=id_) for id_ in ids)))
    assert [r["id"] for r in export(client)["records"]] == sorted(ids)


def test_first_charge_of_a_fixed_card_expense_survives_the_backup(client: TestClient) -> None:
    fixed = {"type": "Fixo", "method": "Nubank", "months": 360, "paid": []}
    send(client, backup(record(**fixed, occurredOn="2026-12-20")))
    assert by_id(export(client))["planner-1"]["occurredOn"] == "2026-12-20"

    # A file from before this date existed does not erase it.
    send(client, backup(record(**fixed)))
    assert by_id(export(client))["planner-1"]["occurredOn"] == "2026-12-20"

    # Out of the card, every month has its own date.
    assert send(client, backup(record(**fixed | {"method": "Pix"}))).status_code == 200
    assert "occurredOn" not in by_id(export(client))["planner-1"]


def test_fixed_expense_of_an_unknown_card_is_still_imported(client: TestClient) -> None:
    fixed = record(type="Fixo", method="Viagens", months=360, paid=[], occurredOn="2026-12-20")
    response = send(client, backup(fixed))
    assert response.status_code == 200, response.text
    assert "Viagens" in response.json()["warnings"][0]
    exported = by_id(export(client))["planner-1"]
    assert (exported["method"], exported.get("occurredOn")) == ("Outro", None)


def test_old_income_dated_in_another_month_is_still_imported(client: TestClient) -> None:
    gift = record(type="Receita avulsa", category="Outras", occurredOn="2027-02-10")
    assert send(client, backup(gift)).status_code == 200
    assert by_id(export(client))["planner-1"]["occurredOn"] == "2027-02-10"


def test_card_key_with_a_decomposed_accent_is_still_imported(
    client: TestClient, db: Session
) -> None:
    """Keys were saved as they were typed before."""
    typed, composed = "Carta\u0303o", "Cart\u00e3o"
    card = CARD | {"name": typed, "paymentMethod": typed}
    file = backup(record(method=typed), cards=[card], invoicePayments=[PAID | {"card": typed}])

    for _ in range(2):
        response = send(client, file)
        assert (response.status_code, response.json()["warnings"]) == (200, [])
        assert [c["payment_method"] for c in rows(db, Card)] == [composed]
        assert by_id(export(client))["planner-1"]["method"] == composed
        assert export(client)["invoicePayments"][0]["card"] == composed


def test_backup_is_dated_in_brazil(client: TestClient) -> None:
    app.dependency_overrides[local_today] = lambda: date(2026, 9, 30)
    exported = export(client)
    assert exported["source"]["modified"] == "2026-09-30"
    assert exported["alelo"]["start"] == "2026-09"


def test_control_characters_of_a_file_become_spaces(client: TestClient) -> None:
    saving = {"type": "Aporte", "category": "Carro\tnovo", "savedFrom": "Conta\tdo Itaú"}
    file = backup(
        record(person="Ana\nPaula"),
        record(id="guardado", **saving),
        goals=[{"id": "g", "title": "Carro\tnovo", "target": 10}],
    )
    for _ in range(2):
        response = send(client, file)
        assert response.status_code == 200, response.text
    records = by_id(export(client))
    assert records["planner-1"]["person"] == "Ana Paula"
    assert records["guardado"]["savedFrom"] == "Conta do Itaú"
    assert "Carro novo" in {goal["title"] for goal in export(client)["goals"]}
