from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from openpyxl import Workbook
from sqlalchemy.orm import Session

from app.domain.enums import EntryKind
from app.importer import PlannerError, _merge_limits, _read_central, import_planner, money
from app.persistence.models import Entry


def test_import_refuses_a_database_with_entries(db: Session) -> None:
    db.add(
        Entry(
            id=uuid4(),
            kind=EntryKind.SINGLE,
            description="Já existe",
            category="Outras",
            payment_method="Pix",
            amount=Decimal("1"),
            start_month=date(2027, 1, 1),
            day=1,
        )
    )
    db.commit()

    with pytest.raises(PlannerError, match="banco vazio"):
        import_planner(db, Path("nao-chega-a-ser-lido.xlsx"))


def test_money_keeps_the_typed_value() -> None:
    assert money(64.37) == Decimal("64.37")
    assert money(0.1) + money(0.2) == Decimal("0.30")
    assert money(None) == Decimal("0.00")


def test_central_rows_get_the_categories_of_the_design() -> None:
    sheet = Workbook().active
    # Kind, category, payment method and the category expected.
    rows = [
        ("Gasto único", "Delivery", "Alelo", "Mercado"),
        ("Fixo", "Energia e água", "Boleto", "Casa"),
        ("Gasto único", "Renovação da casa", "Pix", "Casa"),
        ("Gasto único", None, "Pix", "Outras"),
        ("Gasto único", None, "Alelo", "Mercado"),
        ("Receita", "Outros", "Alelo", "Outras"),
        ("Receita fixa", "Salário", "Pix", "Salário"),
        ("Aporte", "Viagem", "Pix", "Meta: Viagem"),
    ]
    for number, (label, category, method, _) in enumerate(rows):
        values = ("Janeiro", 5, f"linha {number}", label, category, method, 10)
        for column, value in enumerate(values, 2):
            sheet.cell(11 + number, column, value)

    entries = [entry for entry, _, _ in _read_central(sheet).values()]

    assert [entry.category for entry in entries] == [row[3] for row in rows]


def test_unknown_payment_method_stops_the_import() -> None:
    sheet = Workbook().active
    for column, value in enumerate(("Janeiro", 5, "x", "Gasto único", None, "Cheque", 10), 2):
        sheet.cell(11, column, value)

    with pytest.raises(PlannerError, match="linha 11"):
        _read_central(sheet)


def test_limits_of_categories_that_are_now_one_add_up() -> None:
    old = {"Moradia": Decimal("1000"), "Energia e água": Decimal("200.50"), "Gatas": Decimal("3")}

    assert _merge_limits(old) == {"Casa": Decimal("1200.50"), "Pets": Decimal("3")}


def test_control_characters_become_spaces() -> None:
    sheet = Workbook().active
    values = ("Janeiro", 5, "x", "Gasto único", None, "Pix", 10, None, None, None, None)
    for number, person in enumerate(("Ana\tPaula", "Ana\nPaula", "\t")):
        for column, value in enumerate((*values, person), 2):
            sheet.cell(11 + number, column, value)

    entries = [entry for entry, _, _ in _read_central(sheet).values()]

    assert [entry.person for entry in entries] == ["Ana Paula", "Ana Paula", None]
