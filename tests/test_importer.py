from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.domain.enums import EntryKind
from app.importer import PlannerError, import_planner, money
from app.persistence.models import Entry


def test_import_refuses_a_database_with_entries(db: Session) -> None:
    db.add(
        Entry(
            id=uuid4(),
            kind=EntryKind.SINGLE,
            description="Já existe",
            category="Outros",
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
