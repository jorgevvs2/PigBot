"""Requests that several tests of the API make."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import Engine, event

# The day of the fixture october_18, which is also the one of the design.
OCTOBER_18 = date(2026, 10, 18)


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


def new_card(name: str = "Viagens", **changes: Any) -> dict[str, Any]:
    data = {"name": name, "bank": "Banco", "color": "blue", "closing_day": 12, "due_day": 20}
    return data | {"id": str(uuid4())} | changes


def add(client: TestClient, **changes: Any) -> dict[str, Any]:
    data = payload(**({"start_month": "2026-10", "amount": "100"} | changes))
    response = client.post("/api/entries", json=data)
    assert response.status_code == 201, response.text
    return data


def add_card(client: TestClient, name: str, closing_day: int | None, due_day: int | None) -> None:
    card = new_card(name, closing_day=closing_day, due_day=due_day)
    assert client.post("/api/cards", json=card).status_code == 201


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
