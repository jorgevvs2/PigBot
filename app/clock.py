"""The only source of today. The server may run in UTC, where the day changes earlier."""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

BRAZIL = ZoneInfo("America/Sao_Paulo")


def local_day(instant: datetime) -> date:
    return instant.astimezone(BRAZIL).date()


def local_today() -> date:
    return local_day(datetime.now(UTC))
