"""Credit cards, and the month in which the invoice of a purchase is due."""

from datetime import date

from app.domain.enums import PaymentMethod
from app.domain.months import add_months, due_date, first_day

CARD_METHODS = (PaymentMethod.ITAU, PaymentMethod.MERCADO_PAGO, PaymentMethod.NUBANK)


def is_card(method: str | None) -> bool:
    """Whether it is a credit card. The ones created on the site are not in PaymentMethod."""
    return method is not None and (method not in PaymentMethod or method in CARD_METHODS)


def invoice_month(purchase: date, closing_day: int, due_day: int) -> date:
    """First day of the month in which the purchase's invoice is due."""
    closing_month = first_day(purchase)
    # A purchase on the closing day already belongs to the next invoice.
    if purchase >= due_date(closing_month, closing_day):
        closing_month = add_months(closing_month, 1)
    return closing_month if due_day > closing_day else add_months(closing_month, 1)
