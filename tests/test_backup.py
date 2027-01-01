import json
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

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


def test_backup_requires_login(anonymous: TestClient) -> None:
    assert anonymous.get("/api/backup").status_code == 401
    assert send(anonymous, FULL).status_code == 401


def test_exported_file_matches_the_imported_one(client: TestClient) -> None:
    assert send(client, FULL, replace=True).status_code == 200

    exported = export(client)

    expected = by_id(json.loads(json.dumps(FULL), parse_float=Decimal))
    assert by_id(exported) == expected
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
    for content, expected in ((b"{", 422), (b"\xff\xfe", 422), (b" " * 2_000_001, 413)):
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
