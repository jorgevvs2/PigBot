import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.clock import local_today
from app.config import Settings
from app.main import app
from app.persistence.database import get_db
from app.persistence.models import Base, Goal, User
from app.web.auth import hash_password
from tests.api_helpers import OCTOBER_18
from tests.ollama_server import serve  # noqa: F401
from tools.scratch_database import scratch_database

PASSWORD = "senha-de-teste"


@pytest.fixture(autouse=True)
def plain_http(monkeypatch: pytest.MonkeyPatch) -> None:
    """The test client uses HTTP, whatever the local .env says about secure cookies."""
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """A separate '<database>_test' database, built by the real migrations."""
    if Settings().database_url is None:
        pytest.fail("Defina DATABASE_URL no .env para rodar os testes de banco.")
    # Lets groups of tests run side by side, each with its own database.
    suffix = os.environ.get("TEST_DB_SUFFIX", "")
    try:
        with scratch_database(f"_test{suffix}") as engine:
            yield engine
    except OperationalError as error:
        pytest.fail(f"Banco inacessível. Rode 'docker compose up -d db'. {error}")


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    with engine.begin() as connection:
        tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    with Session(engine) as session:
        # The same goals the migrations create.
        session.add_all(Goal(category=f"Meta: {n}", name=n) for n in ("Casa", "Reserva", "Viagem"))
        session.commit()
        yield session


@pytest.fixture
def anonymous(engine: Engine, db: Session) -> Iterator[TestClient]:
    def override() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture(scope="session")
def password_hash() -> str:
    return hash_password(PASSWORD)


@pytest.fixture
def client(anonymous: TestClient, db: Session, password_hash: str) -> TestClient:
    db.add(User(username="ana", display_name="Ana", password_hash=password_hash))
    db.commit()
    response = anonymous.post("/api/login", json={"username": "ana", "password": PASSWORD})
    assert response.status_code == 200
    return anonymous


@pytest.fixture
def october_18(client: TestClient) -> None:
    app.dependency_overrides[local_today] = lambda: OCTOBER_18
