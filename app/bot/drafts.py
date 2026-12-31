"""Expenses sent to the bot, kept out of the month until the person confirms them."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid5

from sqlalchemy import Engine, delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.domain.cards import CARD_METHODS, invoice_month
from app.domain.enums import EXPENSE_CATEGORIES, Category, PaymentMethod
from app.domain.months import due_date, first_day
from app.parsing.schema import ParsedExpense
from app.persistence import repository
from app.persistence.models import Card, ExpenseDraft
from app.web.schemas import EntryCreate

DRAFT_NAMESPACE = UUID("6d0c3f52-5f0e-4c1b-9d57-0b1f6a6f2f11")
MAX_AGE = timedelta(days=30)
# Paid later. "Outro" is here because nothing says that it was already paid.
PENDING_METHODS = frozenset({*CARD_METHODS, PaymentMethod.BOLETO, PaymentMethod.OTHER})


class DraftNotFound(Exception):
    """Already confirmed, cancelled, expired, or from someone else."""


class DraftIncomplete(Exception):
    pass


class CardNotConfigured(Exception):
    pass


@dataclass(frozen=True)
class Preview:
    id: UUID
    expense: ParsedExpense
    # When the expense, or its first installment, counts. None without the card's dates.
    counts_on: date | None


def draft_id(update_id: int, chat_id: int, message_id: int) -> UUID:
    """The same message always gets the same id, which becomes the id of the entry.

    Telegram may restart update_id after a quiet week, so it is not enough by itself.
    """
    return uuid5(DRAFT_NAMESPACE, f"{update_id}:{chat_id}:{message_id}")


class DraftStore:
    """Synchronous. The bot calls it in a thread."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def create(self, id: UUID, user_id: int, expense: ParsedExpense) -> Preview:
        """Keeps the existing draft when Telegram delivers the same message again."""
        with Session(self._engine) as db, db.begin():
            db.execute(
                delete(ExpenseDraft).where(ExpenseDraft.created_at < datetime.now(UTC) - MAX_AGE)
            )
            db.execute(
                insert(ExpenseDraft)
                .values(id=id, user_id=user_id, data=expense.model_dump(mode="json"))
                .on_conflict_do_nothing()
            )
        return self.get(id, user_id)

    def get(self, id: UUID, user_id: int) -> Preview:
        with self._locked(id, user_id) as (db, draft):
            return _preview(db, draft)

    def set_category(self, id: UUID, user_id: int, category: Category) -> Preview:
        if category not in EXPENSE_CATEGORIES:
            raise ValueError("Not an expense category.")
        return self._change(id, user_id, category=category)

    def set_payment(self, id: UUID, user_id: int, method: PaymentMethod) -> Preview:
        return self._change(id, user_id, payment_method=method)

    def confirm(self, id: UUID, user_id: int) -> Preview:
        """Creates the entry and deletes the draft, in the same transaction."""
        with self._locked(id, user_id) as (db, draft):
            preview = _preview(db, draft)
            expense = preview.expense
            if expense.category is None or expense.payment_method is None:
                raise DraftIncomplete
            if preview.counts_on is None:
                raise CardNotConfigured
            entry = EntryCreate(
                id=draft.id,
                kind=expense.kind,
                description=expense.description or expense.category.value,
                category=expense.category,
                payment_method=expense.payment_method,
                amount=expense.amount,
                start_month=first_day(preview.counts_on),
                day=_day(db, expense),
                total_months=expense.total_months,
                person=expense.person,
                settled=expense.payment_method not in PENDING_METHODS,
            )
            repository.create_entry(
                db,
                entry.model_dump(exclude={"settled", "reimbursed"}),
                settled=entry.settled,
                reimbursed=False,
            )
            db.delete(draft)
            return preview

    def cancel(self, id: UUID, user_id: int) -> None:
        with self._locked(id, user_id) as (db, draft):
            db.delete(draft)

    def _change(self, id: UUID, user_id: int, **changes: Any) -> Preview:
        with self._locked(id, user_id) as (db, draft):
            expense = ParsedExpense.model_validate(draft.data).model_copy(update=changes)
            draft.data = expense.model_dump(mode="json")
            return _preview(db, draft)

    @contextmanager
    def _locked(self, id: UUID, user_id: int) -> Iterator[tuple[Session, ExpenseDraft]]:
        """The lock makes a second tap wait, and then find that the draft is gone."""
        with Session(self._engine) as db, db.begin():
            draft = db.scalars(
                select(ExpenseDraft).filter_by(id=id, user_id=user_id).with_for_update()
            ).one_or_none()
            if draft is None:
                raise DraftNotFound
            yield db, draft


def _card(db: Session, expense: ParsedExpense) -> Card | None:
    return db.get(Card, expense.payment_method.value) if expense.payment_method else None


def _day(db: Session, expense: ParsedExpense) -> int:
    """The card's own due day, so that day 31 is kept after a shorter month."""
    card = _card(db, expense)
    return card.due_day if card else expense.purchase_date.day


def _preview(db: Session, draft: ExpenseDraft) -> Preview:
    expense = ParsedExpense.model_validate(draft.data)
    counts_on: date | None = expense.purchase_date
    if expense.payment_method in CARD_METHODS:
        card = _card(db, expense)
        counts_on = card and due_date(
            invoice_month(expense.purchase_date, card.closing_day, card.due_day), card.due_day
        )
    return Preview(draft.id, expense, counts_on)
