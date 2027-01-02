import json
import os
from decimal import Decimal
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, text

from tools.scratch_database import scratch_database

BEFORE, AFTER = "a8d4e6c1b527", "b2f7c1d9e034"


def upgrade(engine: Engine, revision: str) -> None:
    url = engine.url.render_as_string(hide_password=False)
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATABASE_URL", url)
        command.upgrade(Config("alembic.ini"), revision)


def test_existing_rows_move_to_the_categories_of_the_design() -> None:
    entries = {
        # description: (kind, category, payment method, category after)
        "vale": ("single", "Delivery", "Alelo", "Mercado"),
        "vale fixo": ("fixed", "Lazer", "Alelo", "Mercado"),
        "vale parcelado": ("installment", "Saúde", "Alelo", "Mercado"),
        "luz": ("fixed", "Energia e água", "Boleto", "Casa"),
        "casa": ("single", "Investimento para Casa", "Pix", "Casa"),
        "reserva": ("single", "Reserva de emergência", "Pix", "Outras"),
        "viagem": ("single", "Viagem", "Itaú", "Lazer"),
        "saúde": ("single", "Saúde", "Pix", "Saúde"),
        "extra": ("income", "Outros", "Alelo", "Outras"),
        "salário": ("fixed_income", "Salário", None, "Salário"),
        "fundo": ("investment", "Outros", None, "Outras"),
        "rendimento": ("yield", "Investimentos", None, "Investimentos"),
        "aporte": ("contribution", "Meta: Casa", None, "Meta: Casa"),
        "solto": ("opening_balance", "Guardado sem meta", None, "Guardado sem meta"),
    }
    batch = uuid4()
    drafts = [
        # data, batch, position, category after
        ({"category": "Gatas", "payment_method": None}, None, 0, "Pets"),
        ({"category": "Delivery", "payment_method": "Alelo"}, batch, 1, "Mercado"),
        ({"category": "Presentes", "payment_method": "Pix"}, batch, 2, "Outras"),
        ({"category": None, "payment_method": "Alelo"}, batch, 3, None),
        ({"category": "Transporte", "payment_method": "Débito"}, None, 0, "Transporte"),
    ]
    suffix = os.environ.get("TEST_DB_SUFFIX", "")
    with scratch_database(f"_migration{suffix}", BEFORE) as engine:
        with engine.begin() as db:
            for description, (kind, category, method, _) in entries.items():
                db.execute(
                    text(
                        "INSERT INTO entries (id, kind, description, category, payment_method, "
                        "amount, start_month, day, total_months, paid_before) VALUES "
                        "(:id, :kind, :description, :category, :method, 10, '2027-01-01', 5, "
                        ":total, 0)"
                    ),
                    {
                        "id": uuid4(),
                        "kind": kind,
                        "description": description,
                        "category": category,
                        "method": method,
                        "total": 3 if kind == "installment" else None,
                    },
                )
            db.execute(
                text(
                    "INSERT INTO category_limits (category, amount) VALUES ('Jogos', 50), "
                    "('Lazer', 100), ('Moradia', 1000), ('Internet e telefone', 200.50), "
                    "('Mercado', 800)"
                )
            )
            ids = [uuid4() for _ in drafts]
            for id_, (data, batch_id, position, _) in zip(ids, drafts, strict=True):
                db.execute(
                    text(
                        "INSERT INTO expense_drafts (id, user_id, data, batch_id, position) "
                        "VALUES (:id, 1, CAST(:data AS jsonb), :batch, :position)"
                    ),
                    {
                        "id": id_,
                        "data": json.dumps(data | {"amount": "10"}),
                        "batch": batch_id,
                        "position": position,
                    },
                )

        upgrade(engine, AFTER)

        with engine.connect() as db:
            found = db.execute(text("SELECT description, category FROM entries"))
            assert dict(found.all()) == {name: row[3] for name, row in entries.items()}
            limits = db.execute(text("SELECT category, amount FROM category_limits"))
            assert dict(limits.all()) == {
                "Casa": Decimal("1200.50"),
                "Lazer": Decimal("150.00"),
                "Mercado": Decimal("800.00"),
            }
            data = dict(db.execute(text("SELECT id, data FROM expense_drafts")).all())
        for id_, (before, _, _, after) in zip(ids, drafts, strict=True):
            assert data[id_] == before | {"amount": "10", "category": after}
