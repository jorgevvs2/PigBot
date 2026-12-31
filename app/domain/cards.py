"""When a credit card purchase counts: in the month its invoice is due."""

from datetime import date

from app.domain.enums import PaymentMethod
from app.domain.months import add_months, due_date, first_day

CARD_METHODS = (PaymentMethod.ITAU, PaymentMethod.MERCADO_PAGO, PaymentMethod.NUBANK)


def invoice_month(purchase: date, closing_day: int, due_day: int) -> date:
    """First day of the month in which the purchase's invoice is due."""
    closing_month = first_day(purchase)
    # A purchase on the closing day already belongs to the next invoice.
    if purchase >= due_date(closing_month, closing_day):
        closing_month = add_months(closing_month, 1)
    return closing_month if due_day > closing_day else add_months(closing_month, 1)
