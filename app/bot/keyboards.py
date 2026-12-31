from collections.abc import Iterable
from enum import StrEnum
from uuid import UUID

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.domain.enums import EXPENSE_CATEGORIES, PaymentMethod


class Action(StrEnum):
    CONFIRM = "ok"
    CANCEL = "no"
    EDIT = "ed"
    BACK = "bk"
    PICK_CATEGORY = "pc"
    PICK_PAYMENT = "pp"
    SET_CATEGORY = "sc"
    SET_PAYMENT = "sp"


class DraftButton(CallbackData, prefix="d"):
    """Telegram accepts at most 64 bytes, which the longest category still respects."""

    action: Action
    id: UUID
    option: str | None = None


def confirmation(id: UUID) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_button("Confirmar", Action.CONFIRM, id)],
            [_button("Editar", Action.EDIT, id), _button("Cancelar", Action.CANCEL, id)],
        ]
    )


def edit_menu(id: UUID) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _button("Categoria", Action.PICK_CATEGORY, id),
                _button("Pagamento", Action.PICK_PAYMENT, id),
            ],
            [_button("Voltar", Action.BACK, id)],
        ]
    )


def category_options(id: UUID, *, editing: bool) -> InlineKeyboardMarkup:
    return _options(id, Action.SET_CATEGORY, EXPENSE_CATEGORIES, editing)


def payment_options(id: UUID, *, editing: bool) -> InlineKeyboardMarkup:
    return _options(id, Action.SET_PAYMENT, PaymentMethod, editing)


def _options(
    id: UUID, action: Action, values: Iterable[StrEnum], editing: bool
) -> InlineKeyboardMarkup:
    options = [_button(value.value, action, id, value.value) for value in values]
    rows = [options[start : start + 2] for start in range(0, len(options), 2)]
    # Without the field there is nothing to go back to.
    last = ("Voltar", Action.BACK) if editing else ("Cancelar", Action.CANCEL)
    return InlineKeyboardMarkup(inline_keyboard=[*rows, [_button(*last, id)]])


def _button(text: str, action: Action, id: UUID, option: str | None = None) -> InlineKeyboardButton:
    data = DraftButton(action=action, id=id, option=option).pack()
    return InlineKeyboardButton(text=text, callback_data=data)
