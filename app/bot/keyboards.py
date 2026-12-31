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
    # The id of these is the batch's, not an expense's.
    CONFIRM_ALL = "oa"
    CANCEL_ALL = "na"
    PICK_ITEM = "pi"
    BACK_TO_ALL = "ba"
    SET_PAYMENT_ALL = "pa"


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


def batch_confirmation(batch_id: UUID, count: int) -> InlineKeyboardMarkup:
    label = f"Confirmar os {count}" if count > 1 else "Confirmar"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [_button(label, Action.CONFIRM_ALL, batch_id)],
            [
                _button("Editar", Action.PICK_ITEM, batch_id),
                _button("Cancelar tudo", Action.CANCEL_ALL, batch_id),
            ],
        ]
    )


def item_options(batch_id: UUID, items: Iterable[tuple[UUID, str]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            *([_button(label, Action.EDIT, id)] for id, label in items),
            [_button("Voltar", Action.BACK_TO_ALL, batch_id)],
        ]
    )


def edit_menu(id: UUID, *, in_batch: bool = False) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                _button("Categoria", Action.PICK_CATEGORY, id),
                _button("Pagamento", Action.PICK_PAYMENT, id),
            ],
            *([[_button("Remover", Action.CANCEL, id)]] if in_batch else []),
            [_button("Voltar", Action.BACK, id)],
        ]
    )


def category_options(id: UUID, *, editing: bool) -> InlineKeyboardMarkup:
    return _options(id, Action.SET_CATEGORY, EXPENSE_CATEGORIES, editing)


def payment_options(id: UUID, *, editing: bool) -> InlineKeyboardMarkup:
    return _options(id, Action.SET_PAYMENT, PaymentMethod, editing)


def batch_category_options(id: UUID, batch_id: UUID) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            *_rows(id, Action.SET_CATEGORY, EXPENSE_CATEGORIES),
            [
                _button("Remover", Action.CANCEL, id),
                _button("Cancelar tudo", Action.CANCEL_ALL, batch_id),
            ],
        ]
    )


def batch_payment_options(batch_id: UUID) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            *_rows(batch_id, Action.SET_PAYMENT_ALL, PaymentMethod),
            [_button("Cancelar tudo", Action.CANCEL_ALL, batch_id)],
        ]
    )


def _options(
    id: UUID, action: Action, values: Iterable[StrEnum], editing: bool
) -> InlineKeyboardMarkup:
    # Without the field there is nothing to go back to.
    last = ("Voltar", Action.BACK) if editing else ("Cancelar", Action.CANCEL)
    return InlineKeyboardMarkup(inline_keyboard=[*_rows(id, action, values), [_button(*last, id)]])


def _rows(id: UUID, action: Action, values: Iterable[StrEnum]) -> list[list[InlineKeyboardButton]]:
    options = [_button(value.value, action, id, value.value) for value in values]
    return [options[start : start + 2] for start in range(0, len(options), 2)]


def _button(text: str, action: Action, id: UUID, option: str | None = None) -> InlineKeyboardButton:
    data = DraftButton(action=action, id=id, option=option).pack()
    return InlineKeyboardButton(text=text, callback_data=data)
