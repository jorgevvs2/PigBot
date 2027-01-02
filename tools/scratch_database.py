"""A temporary database next to the configured one, for the tests and the demo."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from unittest.mock import patch

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, make_url, text

from app.config import Settings


@contextmanager
def scratch_database(suffix: str, revision: str = "head") -> Iterator[Engine]:
    """Creates '<database><suffix>' with the real migrations, and drops it at the end."""
    if not suffix.startswith("_"):
        raise ValueError("The suffix keeps the real database safe, so it is required.")
    configured = Settings().database_url
    if configured is None:
        raise RuntimeError("Defina DATABASE_URL no .env.")
    url = make_url(configured.get_secret_value())
    scratch = url.set(database=f"{url.database}{suffix}")
    drop = text(f'DROP DATABASE IF EXISTS "{scratch.database}" WITH (FORCE)')
    admin = create_engine(url, isolation_level="AUTOCOMMIT", connect_args={"connect_timeout": 5})
    try:
        with admin.connect() as connection:
            connection.execute(drop)
            connection.execute(text(f'CREATE DATABASE "{scratch.database}"'))
        engine = create_engine(scratch)
        try:
            rendered = scratch.render_as_string(hide_password=False)
            with patch.dict(os.environ, DATABASE_URL=rendered):
                command.upgrade(Config("alembic.ini"), revision)
                if revision == "head":
                    command.check(Config("alembic.ini"))
            yield engine
        finally:
            engine.dispose()
            with admin.connect() as connection:
                connection.execute(drop)
    finally:
        admin.dispose()
