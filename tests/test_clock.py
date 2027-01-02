from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from app.clock import local_day


@pytest.mark.parametrize(
    ("instant", "day"),
    [
        (datetime(2026, 10, 19, 1, 0, tzinfo=UTC), date(2026, 10, 18)),
        (datetime(2026, 10, 19, 2, 59, tzinfo=UTC), date(2026, 10, 18)),
        (datetime(2026, 10, 19, 3, 0, tzinfo=UTC), date(2026, 10, 19)),
        (datetime(2027, 1, 1, 1, 0, tzinfo=UTC), date(2026, 12, 31)),
    ],
)
def test_today_is_the_brazilian_day(instant: datetime, day: date) -> None:
    assert local_day(instant) == day


def test_the_clock_is_the_only_source_of_today() -> None:
    """The server runs in UTC, where the day changes three hours early."""
    app = Path(__file__).parent.parent / "app"
    users = [p.name for p in app.rglob("*.py") if ".today()" in p.read_text(encoding="utf-8")]
    assert users == []
