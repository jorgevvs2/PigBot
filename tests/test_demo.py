from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.domain.cards import invoice_month
from tools.demo import record, seed
from tools.demo_data import CARDS, TODAY


@pytest.fixture
def recorded(client: TestClient) -> dict[str, Any]:
    seed(client)
    return record(client)


def test_every_section_has_data_today(recorded: dict[str, Any]) -> None:
    month = recorded[f"months/{TODAY:%Y-%m}"]
    kinds = {o["kind"] for o in month["occurrences"]}

    assert {"single", "installment", "fixed", "fixed_income", "contribution"} <= kinds
    assert {"investment", "yield"} <= kinds
    assert month["people"] and month["payments"]
    assert float(month["voucher"]["available"]) > 0
    assert float(month["summary"]["actual_balance"]) > 0
    assert float(month["summary"]["third_party_pending"]) > 0
    assert any(c["limit"] for c in month["categories"])
    assert all(float(g["saved"]) > 0 for g in recorded[f"goals?month={TODAY:%Y-%m}"]["goals"])
    assert any(card["closing_day"] for card in recorded["cards"])


def test_no_month_ends_in_the_red(recorded: dict[str, Any]) -> None:
    months = recorded[f"years/{TODAY.year}"]

    assert len(months) == 12
    assert [m["month"] for m in months if float(m["forecast_balance"]) < 0] == []
    for m in months:
        voucher = recorded[f"months/{m['month']}"]["voucher"]
        assert float(voucher["forecast"]) >= 0, m["month"]


def test_only_the_past_is_confirmed(recorded: dict[str, Any]) -> None:
    for number in range(1, 13):
        for o in recorded[f"months/{TODAY.year}-{number:02}"]["occurrences"]:
            assert o["settled"] == (o["due_date"] <= TODAY.isoformat()), o


def test_every_path_the_site_reads_is_recorded(recorded: dict[str, Any]) -> None:
    assert {"me", "options", "entries", "cards", "voucher", "backup"} <= recorded.keys()
    for entry in recorded["entries"]:
        assert recorded[f"entries/{entry['id']}"] == entry


def test_card_purchases_are_in_the_right_invoice(recorded: dict[str, Any]) -> None:
    purchases = [
        e
        for e in recorded["entries"]
        if e["payment_method"] in CARDS and e["kind"] in ("single", "installment")
    ]

    assert purchases
    for e in purchases:
        closing_day, due_day = CARDS[e["payment_method"]]
        invoice = invoice_month(date.fromisoformat(e["occurred_on"]), closing_day, due_day)
        months = int(e["start_month"][:4]) * 12 + int(e["start_month"][5:]) - e["paid_before"]
        assert (invoice.year * 12 + invoice.month, e["day"]) == (months, due_day), e
