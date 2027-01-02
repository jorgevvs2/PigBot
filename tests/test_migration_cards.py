import os
from datetime import date
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, Engine, text

from tools.scratch_database import scratch_database

BEFORE, AFTER = "b2f7c1d9e034", "c6a3e8f2b751"


def migrate(engine: Engine, revision: str) -> None:
    url = engine.url.render_as_string(hide_password=False)
    run = command.downgrade if revision == BEFORE else command.upgrade
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATABASE_URL", url)
        run(Config("alembic.ini"), revision)


def set_clock(engine: Engine, now: str) -> None:
    """Connections opened from now on see this time, because public comes before pg_catalog."""
    with engine.begin() as db:
        db.execute(
            text(
                "CREATE OR REPLACE FUNCTION public.now() RETURNS timestamptz LANGUAGE sql "
                f"AS $$ SELECT timestamptz '{now}' $$"
            )
        )
        name = engine.url.database
        db.execute(text(f'ALTER DATABASE "{name}" SET search_path = public, pg_catalog'))


def add_entry(
    db: Connection,
    method: str | None,
    *settled: str,
    kind: str = "fixed",
    person: str | None = None,
) -> UUID:
    id_ = uuid4()
    db.execute(
        text(
            "INSERT INTO entries (id, kind, description, category, payment_method, amount, "
            "start_month, day, paid_before, person) VALUES "
            "(:id, :kind, 'teste', 'Outras', :method, 10, '2026-01-01', 5, 0, :person)"
        ),
        {"id": id_, "kind": kind, "method": method, "person": person},
    )
    for month in settled:
        db.execute(
            text("INSERT INTO settlements (entry_id, month) VALUES (:id, :month)"),
            {"id": id_, "month": date.fromisoformat(f"{month}-01")},
        )
    return id_


def cards(engine: Engine) -> dict[str, tuple]:
    with engine.connect() as db:
        rows = db.execute(
            text(
                "SELECT payment_method, name, bank, color, closing_day, due_day, inactive_since, "
                "request_id FROM cards"
            )
        )
        return {row[0]: tuple(row[1:]) for row in rows}


def invoices(engine: Engine) -> dict[tuple[str, str], date | None]:
    with engine.connect() as db:
        rows = db.execute(text("SELECT payment_method, month, paid_on FROM invoice_payments"))
        return {(method, f"{month:%Y-%m}"): paid_on for method, month, paid_on in rows}


def test_cards_and_past_invoices() -> None:
    suffix = os.environ.get("TEST_DB_SUFFIX", "")
    with scratch_database(f"_cards{suffix}", BEFORE) as engine:
        # Already January in UTC, still December in Brazil.
        set_clock(engine, "2027-01-01 01:00+00")
        with engine.begin() as db:
            db.execute(
                text(
                    "INSERT INTO cards (payment_method, closing_day, due_day) "
                    "VALUES ('Nubank', 24, 31), ('Mercado Pago', 3, 10)"
                )
            )
            add_entry(db, "Nubank", "2026-02", "2026-11", "2026-12", "2027-01")
            add_entry(db, "Nubank", "2026-11")  # A second purchase of the same invoice.
            add_entry(db, "Nubank", "2026-06", person="Vizinha")
            add_entry(db, "Nubank", "2026-07", kind="fixed_income")
            add_entry(db, "Mercado Pago")  # Nothing confirmed.
            add_entry(db, "Itaú", "2026-10")
            add_entry(db, "Pix", "2026-10")
            add_entry(db, "Alelo", "2026-10")
            add_entry(db, None, "2026-10", kind="contribution")

        migrate(engine, AFTER)

        expected_cards = {
            "Itaú": ("Itaú", "Itaú", "orange", None, None, None, None),
            "Mercado Pago": ("Mercado Pago", "Mercado Pago", "yellow", 3, 10, None, None),
            "Nubank": ("Nubank", "Nubank", "purple", 24, 31, None, None),
        }
        expected_invoices = {
            ("Nubank", "2026-02"): date(2026, 2, 28),
            ("Nubank", "2026-06"): date(2026, 6, 30),
            ("Nubank", "2026-11"): date(2026, 11, 30),
            ("Itaú", "2026-10"): None,  # Paid, but the card has no due day.
        }
        assert cards(engine) == expected_cards
        assert invoices(engine) == expected_invoices
        with engine.connect() as db:
            assert db.scalar(text("SELECT count(*) FROM settlements")) == 11
            assert db.scalar(text("SELECT count(settled_on) FROM settlements")) == 0

        with engine.begin() as db:
            db.execute(
                text(
                    "INSERT INTO cards (payment_method, name, bank, color, closing_day, due_day) "
                    "VALUES ('Viagens', 'Viagens', 'Banco', 'blue', 12, 20)"
                )
            )
            created_later = add_entry(db, "Viagens", "2026-10")

        migrate(engine, BEFORE)

        with engine.connect() as db:
            # The version before this one needs the dates and only knows its own methods.
            rows = db.execute(text("SELECT payment_method, closing_day, due_day FROM cards"))
            assert {tuple(row) for row in rows} == {("Nubank", 24, 31), ("Mercado Pago", 3, 10)}
            method = text("SELECT payment_method FROM entries WHERE id = :id")
            assert db.scalar(method, {"id": created_later}) == "Outro"
            assert db.scalar(text("SELECT count(*) FROM settlements")) == 12

        migrate(engine, "head")

        assert cards(engine) == expected_cards
        assert invoices(engine) == expected_invoices


def test_new_database_has_no_cards() -> None:
    suffix = os.environ.get("TEST_DB_SUFFIX", "")
    with scratch_database(f"_cards{suffix}") as engine:
        assert cards(engine) == {}
        assert invoices(engine) == {}
