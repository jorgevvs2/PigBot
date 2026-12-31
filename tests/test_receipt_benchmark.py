import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from app.parsing.receipt import ParsedReceipt, ReceiptError, ReceiptReason
from app.parsing.receipt_benchmark import run, score
from app.parsing.schema import ParsedExpense

VALID = {"file": "a.jpg", "amount": "47.90", "date": "2026-12-30"}
REFUSABLE = {"file": "b.jpg", "error": "received"}


def read(amount: str = "47.90", day: int = 30) -> ParsedReceipt:
    expense = ParsedExpense(
        description="segredo",
        category=None,
        payment_method="Pix",
        amount=Decimal(amount),
        total_months=None,
        purchase_date=date(2026, 12, day),
        person=None,
    )
    return ParsedReceipt(expense, "segredo", None, False)


@pytest.mark.parametrize(
    ("case", "actual", "expected"),
    [
        (VALID, read(), "right"),
        (VALID, read(amount="47.09"), "wrong"),
        (VALID, read(day=29), "wrong"),
        (VALID, ReceiptError(ReceiptReason.UNREADABLE), "refused"),
        (REFUSABLE, read(), "wrong"),
        (REFUSABLE, ReceiptError(ReceiptReason.RECEIVED), "right"),
        (REFUSABLE, ReceiptError(ReceiptReason.UNREADABLE), "right"),
    ],
)
def test_score(case: Any, actual: Any, expected: str) -> None:
    assert score(case, actual) == expected


class FakeReader:
    def __init__(self, *results: ParsedReceipt | ReceiptError) -> None:
        self.results = list(results)

    async def read(self, image: bytes, caption: str | None, today: date) -> ParsedReceipt:
        result = self.results.pop(0)
        if isinstance(result, ReceiptError):
            raise result
        return result


UNREADABLE = ReceiptError(ReceiptReason.UNREADABLE)


@pytest.mark.parametrize(
    ("results", "code"),
    [
        ([read()] * 4 + [UNREADABLE], 0),
        ([read()] * 3 + [UNREADABLE] * 2, 1),
        ([read()] * 4 + [read(amount="1")], 1),
    ],
)
async def test_exit_code(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], results: list[Any], code: int
) -> None:
    (tmp_path / "a.jpg").write_bytes(b"x")
    (tmp_path / "expected.json").write_text(json.dumps([VALID] * 5), encoding="utf-8")

    assert await run(FakeReader(*results), tmp_path, date(2026, 12, 31)) == code
    # The output may be shared, so it has no personal data.
    output = capsys.readouterr().out
    assert "segredo" not in output
    assert "47.90" not in output
