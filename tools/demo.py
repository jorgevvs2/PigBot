"""Records what the API answers about an invented year, for the public demo of the site.

uv run python -m tools.demo frontend/dist-demo/demo.json
"""

import argparse
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.persistence.database import get_db
from app.persistence.models import User
from app.web.auth import current_user
from tools.demo_data import (
    CARD_COLORS,
    CARDS,
    ENTRIES,
    GOALS,
    INITIAL_INVESTMENT,
    LIMITS,
    PERSON_NAME,
    TODAY,
    VOUCHER,
)
from tools.scratch_database import scratch_database

MONTHS = [f"{TODAY.year}-{number:02}" for number in range(1, 13)]


def _day_registered(entry: dict[str, Any]) -> str:
    return entry.get("occurred_on") or f"{entry['start_month']}-{entry['day']:02}"


def seed(client: TestClient) -> None:
    def send(method: str, path: str, body: Any) -> None:
        response = client.request(method, f"/api/{path}", json=body)
        if response.is_error:
            raise RuntimeError(f"{method} {path}: {response.text}")

    for name, target in GOALS.items():
        send("PUT", f"goals/Meta: {name}", {"name": name, "target": target})
    for number, entry in enumerate(sorted(ENTRIES, key=_day_registered)):
        send("POST", "entries", {"id": str(uuid5(NAMESPACE_URL, f"pigbot-demo-{number}")), **entry})
    for method, (closing_day, due_day) in CARDS.items():
        card = {
            "id": str(uuid5(NAMESPACE_URL, f"pigbot-demo-{method}")),
            "name": method,
            "bank": method,
            "color": CARD_COLORS[method],
            "closing_day": closing_day,
            "due_day": due_day,
        }
        send("POST", "cards", card)
    for category, amount in LIMITS.items():
        send("PUT", f"limits/{category}", {"amount": amount})
    send("PUT", "investments", {"initial_balance": INITIAL_INVESTMENT})
    send("PUT", "voucher", VOUCHER)

    current = f"{TODAY:%Y-%m}"
    for month in (m for m in MONTHS if m <= current):
        send("PUT", f"voucher/{month}", {"amount": VOUCHER["monthly_credit"], "received": True})
        for o in client.get(f"/api/months/{month}").json()["occurrences"]:
            if o["due_date"] <= TODAY.isoformat():
                send("PUT", f"entries/{o['entry_id']}/settlements/{month}", {"settled": True})
            # The refunds of the current month are still pending.
            if o["person"] and month < current:
                send("PUT", f"entries/{o['entry_id']}/reimbursements/{month}", {"settled": True})


def record(client: TestClient) -> dict[str, Any]:
    """The answer to every path the site reads."""

    def get(path: str) -> Any:
        response = client.get(f"/api/{path}")
        response.raise_for_status()
        return response.json()

    paths = ["me", "options", "entries", "cards", "voucher", "backup", f"years/{TODAY.year}"]
    paths += [f"months/{month}" for month in MONTHS]
    paths += [f"goals?month={month}" for month in MONTHS]
    paths += [f"entries/{entry['id']}" for entry in get("entries")]
    return {path: get(path) for path in paths}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output

    with scratch_database("_demo") as engine:

        def scratch_session() -> Iterator[Session]:
            with Session(engine) as session:
                yield session

        app.dependency_overrides[get_db] = scratch_session
        app.dependency_overrides[current_user] = lambda: User(
            username="demo", display_name=PERSON_NAME
        )
        client = TestClient(app)
        seed(client)
        recorded = record(client)

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(recorded, ensure_ascii=False), encoding="utf-8")
    print(f"{len(recorded)} respostas gravadas em {output}")


if __name__ == "__main__":
    main()
