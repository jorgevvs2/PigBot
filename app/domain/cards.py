"""Credit cards, and the month in which the invoice of a purchase is due."""

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from app.domain.enums import PaymentMethod
from app.domain.months import add_months, due_date, first_day

CARD_METHODS = (PaymentMethod.ITAU, PaymentMethod.MERCADO_PAGO, PaymentMethod.NUBANK)
KEY_LENGTH = 30


class CardColor(StrEnum):
    ORANGE = "orange"
    BLUE = "blue"
    YELLOW = "yellow"
    PURPLE = "purple"
    GREEN = "green"


@dataclass(frozen=True)
class CardDates:
    closing_day: int
    due_day: int


def is_card(method: str | None) -> bool:
    """Whether it is a credit card. The ones created on the site are not in PaymentMethod."""
    return method is not None and (method not in PaymentMethod or method in CARD_METHODS)


def fold_key(key: str) -> str:
    """Two keys that only differ in letter case, or in how an accent was typed, are the same."""
    return unicodedata.normalize("NFC", key).casefold()


def card_key(name: str, taken: Iterable[str]) -> str:
    """The payment method of a new card: its name, with a number when that is taken.

    Whatever the letter case, it is never another card nor something like Pix, which is no card.
    """
    # The key goes in the address of the API, where a slash or only dots would not work.
    base = re.sub(r"[/\\]", "-", unicodedata.normalize("NFC", name))[:KEY_LENGTH].strip()
    if not any(character.isalnum() for character in base):
        base = "Cartão"
    used = {fold_key(key) for key in taken}
    used |= {method.casefold() for method in PaymentMethod if method not in CARD_METHODS}
    # The bot looks for the cards it knows by their exact name.
    key = next((card.value for card in CARD_METHODS if card.casefold() == base.casefold()), base)
    number = 2
    while key.casefold() in used:
        suffix = f" {number}"
        key = base[: KEY_LENGTH - len(suffix)].rstrip() + suffix
        number += 1
    return key


def invoice_month(purchase: date, closing_day: int, due_day: int) -> date:
    """First day of the month in which the purchase's invoice is due."""
    closing_month = first_day(purchase)
    # A purchase on the closing day already belongs to the next invoice.
    if purchase >= due_date(closing_month, closing_day):
        closing_month = add_months(closing_month, 1)
    return closing_month if due_day > closing_day else add_months(closing_month, 1)
