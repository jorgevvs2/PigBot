import calendar
from datetime import date


def first_day(value: date) -> date:
    return value.replace(day=1)


def add_months(month: date, count: int) -> date:
    index = month.year * 12 + month.month - 1 + count
    return date(index // 12, index % 12 + 1, 1)


def months_between(start: date, end: date) -> int:
    return (end.year - start.year) * 12 + end.month - start.month


def due_date(month: date, day: int) -> date:
    """Day of the month, or the month's last day when it is shorter."""
    return month.replace(day=min(day, calendar.monthrange(month.year, month.month)[1]))


def parse_month(value: str) -> date:
    """Parse 'YYYY-MM' into the first day of that month."""
    year, separator, month = value.partition("-")
    if not (separator and len(year) == 4 and len(month) == 2 and (year + month).isascii()):
        raise ValueError("Use o formato AAAA-MM.")
    parsed = date(int(year), int(month), 1)
    if not 2000 <= parsed.year <= 2100:
        raise ValueError("O ano deve estar entre 2000 e 2100.")
    return parsed


def format_month(month: date) -> str:
    return f"{month:%Y-%m}"
