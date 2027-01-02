"""How the month is going: the mood of the piggy bank and what it says."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_FLOOR, Decimal
from enum import StrEnum

from app.domain.enums import EXPENSE_CATEGORIES
from app.domain.money import MoneyMonth
from app.domain.months import add_months, due_date, first_day
from app.domain.summary import ZERO

MAX_REMARKS = 3


class Mood(StrEnum):
    SCARED = "scared"
    SAD = "sad"
    NEUTRAL = "neutral"
    CALM = "calm"
    HAPPY = "happy"


# Up to which part of the money is left, for each mood. Above them all, it is happy.
_MOOD_LIMITS = (
    (Decimal("0.10"), Mood.SAD),
    (Decimal("0.25"), Mood.NEUTRAL),
    (Decimal("0.60"), Mood.CALM),
)


class RemarkKind(StrEnum):
    OVER_LIMIT = "over_limit"
    NEAR_LIMIT = "near_limit"
    PER_DAY = "per_day"
    OUT_OF_MONEY = "out_of_money"
    LESS_THAN_BEFORE = "less_than_before"
    MORE_THAN_BEFORE = "more_than_before"
    MONTH_CLOSED = "month_closed"


@dataclass(frozen=True)
class Remark:
    kind: RemarkKind
    category: str | None = None  # None when it is about the whole month.
    amount: Decimal | None = None
    month: date | None = None  # The other month it mentions.


def find_mood(*, balance: Decimal, received: Decimal, carried: Decimal, spent: Decimal) -> Mood:
    if not received and not spent and balance >= 0:
        return Mood.CALM
    if balance <= 0:
        return Mood.SCARED
    base = received if received > 0 else carried
    if base <= 0:
        # Only money taken out of the savings came in.
        base = balance + spent
    ratio = balance / base
    return next((mood for limit, mood in _MOOD_LIMITS if ratio <= limit), Mood.HAPPY)


def mood_of(money: MoneyMonth) -> Mood:
    return find_mood(
        balance=money.balance, received=money.received, carried=money.carried, spent=money.spent
    )


def daily_amount(balance: Decimal, today: date) -> Decimal:
    """What can be spent each day until the end of the month, rounded down to whole reais."""
    days = max(1, due_date(first_day(today), 31).day - today.day)
    return (balance / days).to_integral_value(ROUND_FLOOR).quantize(ZERO)


def find_remarks(
    month: date, timeline: Mapping[date, MoneyMonth], limits: Mapping[str, Decimal], today: date
) -> list[Remark]:
    """What is worth saying about the month, from the most important."""
    money = timeline.get(month)
    if money is None:
        return []
    current = month == first_day(today)
    weighed: list[tuple[Decimal | int, Remark]] = []

    for category in EXPENSE_CATEGORIES:
        limit = limits.get(category)
        if not limit:
            continue
        spent = money.by_category.get(category, ZERO)
        if spent > limit:
            remark = Remark(RemarkKind.OVER_LIMIT, category, spent - limit)
            weighed.append((90 + (spent - limit) / limit * 50, remark))
        elif current and spent / limit > Decimal("0.95"):
            weighed.append((60, Remark(RemarkKind.NEAR_LIMIT, category, limit - spent)))

    if current:
        daily = daily_amount(money.balance, today)
        if mood_of(money) is Mood.SCARED:
            weighed.append((99, Remark(RemarkKind.OUT_OF_MONEY)))
        elif daily > 0:
            weighed.append((88, Remark(RemarkKind.PER_DAY, amount=daily)))

    previous = timeline.get(add_months(month, -1))
    if current and previous:
        changes = [
            (money.by_category.get(c, ZERO) - previous.by_category.get(c, ZERO), c)
            for c in EXPENSE_CATEGORIES
        ]
        less, category = min(changes, key=lambda change: change[0])
        if less < 0:
            remark = Remark(RemarkKind.LESS_THAN_BEFORE, category, -less, previous.month)
            weighed.append((86, remark))
        more, category = max(changes, key=lambda change: change[0])
        if more > 0:
            remark = Remark(RemarkKind.MORE_THAN_BEFORE, category, more, previous.month)
            weighed.append((92, remark))
    elif month < today and not current:
        closed = Remark(RemarkKind.MONTH_CLOSED, amount=money.balance, month=add_months(month, 1))
        weighed.append((89, closed))
        if previous and (change := money.spent - previous.spent):
            kind = RemarkKind.MORE_THAN_BEFORE if change > 0 else RemarkKind.LESS_THAN_BEFORE
            weighed.append((85, Remark(kind, amount=abs(change), month=previous.month)))

    weighed.sort(key=lambda item: item[0], reverse=True)
    return [remark for _, remark in weighed[:MAX_REMARKS]]
