from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import Engine, func, select, update
from sqlalchemy.orm import Session

from app.bot.drafts import (
    AlreadyRegistered,
    CardNotConfigured,
    DraftIncomplete,
    DraftNotFound,
    DraftStore,
    Preview,
    draft_id,
    item_id,
)
from app.domain.enums import Category, EntryKind, PaymentMethod
from app.parsing.schema import ParsedExpense
from app.persistence import repository
from app.persistence.models import Card, Entry, ExpenseDraft, Reimbursement, Settlement

USER = 9_000_000_111
DRAFT = draft_id(1, USER, 1)
BOUGHT = date(2026, 12, 29)
PIX_ID = "E1823612020261229143512345678901"
OTHER_DRAFT = draft_id(2, USER, 2)


def expense(**changes: Any) -> ParsedExpense:
    return ParsedExpense(
        **{
            "description": "Mercado",
            "category": "Mercado",
            "payment_method": "Pix",
            "amount": Decimal("50"),
            "total_months": None,
            "purchase_date": BOUGHT,
            "person": None,
            **changes,
        }
    )


@pytest.fixture
def store(engine: Engine, db: Session) -> DraftStore:
    return DraftStore(engine)


def add_card(db: Session) -> None:
    db.add(
        Card(
            payment_method="Nubank",
            name="Nubank",
            bank="Nubank",
            color="purple",
            closing_day=3,
            due_day=10,
        )
    )
    db.commit()


def count(db: Session, table: Any) -> int:
    return db.scalar(select(func.count()).select_from(table)) or 0


def test_id_depends_on_update_chat_and_message() -> None:
    assert draft_id(1, 2, 3) == draft_id(1, 2, 3)
    assert len({draft_id(1, 2, 3), draft_id(2, 2, 3), draft_id(1, 3, 3), draft_id(1, 2, 4)}) == 4


def test_draft_is_not_an_entry(store: DraftStore, db: Session) -> None:
    preview = store.create(DRAFT, USER, expense())

    assert preview.expense == expense()
    assert preview.counts_on == BOUGHT
    assert count(db, Entry) == 0


def test_confirm_saves_a_paid_entry(store: DraftStore, db: Session) -> None:
    store.create(DRAFT, USER, expense())

    assert store.confirm(DRAFT, USER).counts_on == BOUGHT

    entry = db.scalars(select(Entry)).one()
    assert entry.id == DRAFT
    assert entry.kind is EntryKind.SINGLE
    assert (entry.start_month, entry.day) == (date(2026, 12, 1), 29)
    assert (entry.amount, entry.category, entry.payment_method) == (Decimal(50), "Mercado", "Pix")
    assert db.get(Settlement, (DRAFT, date(2026, 12, 1))) is not None
    assert count(db, ExpenseDraft) == 0


def test_card_purchase_goes_to_the_invoice(store: DraftStore, db: Session) -> None:
    add_card(db)
    store.create(
        DRAFT, USER, expense(payment_method="Nubank", amount=Decimal("33.33"), total_months=3)
    )

    assert store.confirm(DRAFT, USER).counts_on == date(2027, 1, 10)

    entry = db.scalars(select(Entry)).one()
    assert entry.kind is EntryKind.INSTALLMENT
    assert (entry.start_month, entry.day) == (date(2027, 1, 1), 10)
    assert entry.occurred_on == BOUGHT
    assert (entry.amount, entry.total_months, entry.paid_before) == (Decimal("33.33"), 3, 0)
    assert count(db, Settlement) == 0


@pytest.mark.parametrize(
    ("payment", "paid"),
    [
        ("Pix", 1),
        ("Débito", 1),
        ("Dinheiro", 1),
        ("Transferência", 1),
        ("Alelo", 1),
        ("Boleto", 0),
        ("Outro", 0),
    ],
)
def test_paid_or_pending(store: DraftStore, db: Session, payment: str, paid: int) -> None:
    store.create(DRAFT, USER, expense(payment_method=payment))
    store.confirm(DRAFT, USER)

    assert count(db, Settlement) == paid


def test_third_party_purchase_is_not_refunded(store: DraftStore, db: Session) -> None:
    store.create(DRAFT, USER, expense(person="João"))
    store.confirm(DRAFT, USER)

    assert db.scalars(select(Entry)).one().person == "João"
    assert count(db, Settlement) == 1
    assert count(db, Reimbursement) == 0


def test_missing_description_uses_the_category(store: DraftStore, db: Session) -> None:
    store.create(DRAFT, USER, expense(description=None))
    store.confirm(DRAFT, USER)

    assert db.scalars(select(Entry)).one().description == "Mercado"


def test_second_confirmation_saves_nothing(store: DraftStore, db: Session) -> None:
    store.create(DRAFT, USER, expense())
    store.confirm(DRAFT, USER)

    with pytest.raises(DraftNotFound):
        store.confirm(DRAFT, USER)
    assert count(db, Entry) == 1


def test_simultaneous_confirmations_save_once(store: DraftStore, db: Session) -> None:
    store.create(DRAFT, USER, expense())

    def confirm(_: int) -> bool:
        try:
            store.confirm(DRAFT, USER)
        except DraftNotFound:
            return False
        return True

    with ThreadPoolExecutor(4) as pool:
        assert sorted(pool.map(confirm, range(4))) == [False, False, False, True]
    assert count(db, Entry) == 1


def test_redelivered_message_after_confirming_does_not_duplicate(
    store: DraftStore, db: Session
) -> None:
    for _ in range(2):
        store.create(DRAFT, USER, expense())
        store.confirm(DRAFT, USER)

    assert count(db, Entry) == 1


def test_redelivered_message_keeps_the_edit(store: DraftStore, db: Session) -> None:
    store.create(DRAFT, USER, expense())
    store.set_category(DRAFT, USER, Category.PETS)

    assert store.create(DRAFT, USER, expense()).expense.category is Category.PETS
    assert count(db, ExpenseDraft) == 1


def test_confirm_keeps_the_pix_id(store: DraftStore, db: Session) -> None:
    store.create(DRAFT, USER, expense(), PIX_ID)
    store.confirm(DRAFT, USER)

    assert db.scalars(select(Entry.pix_id)).all() == [PIX_ID]


def test_saved_receipt_is_refused(store: DraftStore, db: Session) -> None:
    store.create(DRAFT, USER, expense(), PIX_ID)
    store.confirm(DRAFT, USER)

    # The other person of the shared account may be the one who sends it again.
    with pytest.raises(AlreadyRegistered) as error:
        store.create(OTHER_DRAFT, USER + 1, expense(description="Feira"), PIX_ID)

    saved = error.value
    assert (saved.description, saved.amount, saved.day) == ("Mercado", Decimal("50"), BOUGHT)
    assert (count(db, Entry), count(db, ExpenseDraft)) == (1, 0)


def test_two_drafts_of_one_receipt(store: DraftStore, db: Session) -> None:
    store.create(DRAFT, USER, expense(), PIX_ID)
    store.create(OTHER_DRAFT, USER, expense(), PIX_ID)
    store.confirm(DRAFT, USER)

    with pytest.raises(AlreadyRegistered):
        store.confirm(OTHER_DRAFT, USER)
    assert (count(db, Entry), count(db, ExpenseDraft)) == (1, 1)


def test_simultaneous_receipts_save_one(store: DraftStore, db: Session) -> None:
    ids = [draft_id(n, USER, n) for n in range(1, 5)]
    for id in ids:
        store.create(id, USER, expense(), PIX_ID)

    def confirm(id: UUID) -> bool:
        try:
            store.confirm(id, USER)
        except AlreadyRegistered:
            return False
        return True

    with ThreadPoolExecutor(4) as pool:
        assert sorted(pool.map(confirm, ids)) == [False, False, False, True]
    assert count(db, Entry) == 1


def test_race_lost_in_the_database_is_already_registered(
    store: DraftStore, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The other confirmation commits after this one looked for the receipt."""
    store.create(DRAFT, USER, expense(), PIX_ID)
    store.create(OTHER_DRAFT, USER, expense(), PIX_ID)
    create_entry = repository.create_entry

    def late(*args: Any, **options: Any) -> bool:
        monkeypatch.setattr(repository, "create_entry", create_entry)
        store.confirm(OTHER_DRAFT, USER)
        return create_entry(*args, **options)

    monkeypatch.setattr(repository, "create_entry", late)
    with pytest.raises(AlreadyRegistered):
        store.confirm(DRAFT, USER)
    assert (count(db, Entry), count(db, ExpenseDraft)) == (1, 1)


def test_receipts_without_id_do_not_conflict(store: DraftStore, db: Session) -> None:
    for id in (DRAFT, OTHER_DRAFT):
        store.create(id, USER, expense())
        store.confirm(id, USER)

    assert count(db, Entry) == 2


def test_deleted_entry_frees_the_receipt(store: DraftStore, db: Session) -> None:
    store.create(DRAFT, USER, expense(), PIX_ID)
    store.confirm(DRAFT, USER)
    db.delete(db.scalars(select(Entry)).one())
    db.commit()

    store.create(OTHER_DRAFT, USER, expense(), PIX_ID)
    store.confirm(OTHER_DRAFT, USER)
    assert count(db, Entry) == 1


def test_redelivered_receipt(store: DraftStore, db: Session) -> None:
    store.create(DRAFT, USER, expense(), PIX_ID)
    store.set_category(DRAFT, USER, Category.PETS)
    again = store.create(DRAFT, USER, expense(), PIX_ID)
    assert again.expense.category is Category.PETS

    store.confirm(DRAFT, USER)
    with pytest.raises(AlreadyRegistered):
        store.create(DRAFT, USER, expense(), PIX_ID)
    assert (count(db, Entry), count(db, ExpenseDraft)) == (1, 0)


def test_card_without_dates_keeps_the_draft(store: DraftStore, db: Session) -> None:
    preview = store.create(DRAFT, USER, expense(payment_method="Nubank"))
    assert preview.counts_on is None

    with pytest.raises(CardNotConfigured):
        store.confirm(DRAFT, USER)
    assert count(db, Entry) == 0

    add_card(db)
    assert store.confirm(DRAFT, USER).counts_on == date(2027, 1, 10)


def test_card_saved_without_dates_keeps_the_draft(store: DraftStore, db: Session) -> None:
    add_card(db)
    db.execute(update(Card).values(closing_day=None, due_day=None))
    db.commit()
    assert store.create(DRAFT, USER, expense(payment_method="Nubank")).counts_on is None

    with pytest.raises(CardNotConfigured):
        store.confirm(DRAFT, USER)
    assert (count(db, Entry), count(db, ExpenseDraft)) == (0, 1)


def test_card_keeps_its_due_day_after_a_short_month(store: DraftStore, db: Session) -> None:
    add_card(db)
    db.execute(update(Card).values(closing_day=20, due_day=31))
    db.commit()
    bought = expense(payment_method="Nubank", purchase_date=date(2026, 11, 2))

    assert store.create(DRAFT, USER, bought).counts_on == date(2026, 11, 30)
    store.confirm(DRAFT, USER)
    entry = db.scalars(select(Entry)).one()
    assert (entry.start_month, entry.day) == (date(2026, 11, 1), 31)


def test_confirmation_uses_the_current_card_dates(store: DraftStore, db: Session) -> None:
    add_card(db)
    preview = store.create(DRAFT, USER, expense(payment_method="Nubank"))
    assert preview.counts_on == date(2027, 1, 10)
    db.execute(update(Card).values(due_day=15))
    db.commit()

    assert store.confirm(DRAFT, USER).counts_on == date(2027, 1, 15)


@pytest.mark.parametrize("field", ["category", "payment_method"])
def test_incomplete_draft_is_not_saved(store: DraftStore, db: Session, field: str) -> None:
    store.create(DRAFT, USER, expense(**{field: None}))

    with pytest.raises(DraftIncomplete):
        store.confirm(DRAFT, USER)
    assert count(db, Entry) == 0


def test_missing_fields_can_be_filled(store: DraftStore) -> None:
    store.create(DRAFT, USER, expense(category=None, payment_method=None))
    store.set_category(DRAFT, USER, Category.GROCERIES)

    assert store.set_payment(DRAFT, USER, PaymentMethod.PIX).expense == expense()
    assert store.get(DRAFT, USER).expense == expense()


def test_only_expense_categories_are_accepted(store: DraftStore) -> None:
    store.create(DRAFT, USER, expense())

    with pytest.raises(ValueError):
        store.set_category(DRAFT, USER, Category.SALARY)


def test_cancel_discards_the_draft(store: DraftStore, db: Session) -> None:
    store.create(DRAFT, USER, expense())
    store.cancel(DRAFT, USER)

    assert (count(db, ExpenseDraft), count(db, Entry)) == (0, 0)


def test_other_people_cannot_touch_the_draft(store: DraftStore) -> None:
    store.create(DRAFT, USER, expense())
    other = USER + 1

    for action in (store.get, store.confirm, store.cancel):
        with pytest.raises(DraftNotFound):
            action(DRAFT, other)
    with pytest.raises(DraftNotFound):
        store.set_payment(DRAFT, other, PaymentMethod.CASH)
    assert store.get(DRAFT, USER).expense == expense()


def test_unknown_draft(store: DraftStore) -> None:
    with pytest.raises(DraftNotFound):
        store.get(UUID(int=0), USER)


def test_old_drafts_are_deleted(store: DraftStore, db: Session) -> None:
    store.create(DRAFT, USER, expense())
    db.execute(update(ExpenseDraft).values(created_at=datetime.now(UTC) - timedelta(days=31)))
    db.commit()
    store.create(draft_id(2, USER, 2), USER, expense())

    with pytest.raises(DraftNotFound):
        store.get(DRAFT, USER)


# Position 1 was not understood.
BATCH = [(0, expense()), (2, expense(description="Farmácia", amount=Decimal("30")))]


def descriptions(previews: list[Preview]) -> list[str | None]:
    return [preview.expense.description for preview in previews]


def test_batch_is_saved_once(store: DraftStore, db: Session) -> None:
    assert descriptions(store.create_batch(DRAFT, USER, BATCH)) == ["Mercado", "Farmácia"]
    assert count(db, Entry) == 0

    store.confirm_batch(DRAFT, USER)
    with pytest.raises(DraftNotFound):
        store.confirm_batch(DRAFT, USER)
    # Telegram delivers the message again after it was answered.
    store.create_batch(DRAFT, USER, BATCH)
    store.confirm_batch(DRAFT, USER)

    assert set(db.scalars(select(Entry.id))) == {item_id(DRAFT, 0), item_id(DRAFT, 2)}
    assert (count(db, Settlement), count(db, ExpenseDraft)) == (2, 0)


def test_simultaneous_batch_confirmations_save_once(store: DraftStore, db: Session) -> None:
    store.create_batch(DRAFT, USER, BATCH)

    def confirm(_: int) -> bool:
        try:
            store.confirm_batch(DRAFT, USER)
        except DraftNotFound:
            return False
        return True

    with ThreadPoolExecutor(4) as pool:
        assert sorted(pool.map(confirm, range(4))) == [False, False, False, True]
    assert count(db, Entry) == 2


def test_redelivered_batch_keeps_edits_and_removals(store: DraftStore) -> None:
    store.create_batch(DRAFT, USER, BATCH)
    store.cancel(item_id(DRAFT, 0), USER)
    store.set_category(item_id(DRAFT, 2), USER, Category.PETS)

    [left] = store.create_batch(DRAFT, USER, BATCH)
    assert (left.expense.category, left.batch_id) == (Category.PETS, DRAFT)


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"payment_method": "Nubank"}, CardNotConfigured),
        ({"category": None}, DraftIncomplete),
        ({"payment_method": None}, DraftIncomplete),
    ],
)
def test_batch_saves_all_or_nothing(
    store: DraftStore, db: Session, changes: dict[str, Any], error: type[Exception]
) -> None:
    store.create_batch(DRAFT, USER, [(0, expense()), (1, expense(**changes))])

    with pytest.raises(error):
        store.confirm_batch(DRAFT, USER)
    assert (count(db, Entry), count(db, ExpenseDraft)) == (0, 2)


def test_batch_payment_only_fills_what_is_missing(store: DraftStore) -> None:
    missing = expense(payment_method=None)
    store.create_batch(DRAFT, USER, [(0, missing), (1, expense()), (2, missing)])
    previews = store.set_batch_payment(DRAFT, USER, PaymentMethod.CASH)

    assert [p.expense.payment_method for p in previews] == ["Dinheiro", "Pix", "Dinheiro"]
    assert store.get_batch(DRAFT, USER) == previews


def test_cancel_discards_the_batch(store: DraftStore, db: Session) -> None:
    store.create(draft_id(2, USER, 2), USER, expense())
    store.create_batch(DRAFT, USER, BATCH)
    store.cancel_batch(DRAFT, USER)

    assert (count(db, ExpenseDraft), count(db, Entry)) == (1, 0)


def test_other_people_cannot_touch_the_batch(store: DraftStore) -> None:
    store.create_batch(DRAFT, USER, BATCH)

    for action in (store.get_batch, store.confirm_batch, store.cancel_batch):
        with pytest.raises(DraftNotFound):
            action(DRAFT, USER + 1)
    with pytest.raises(DraftNotFound):
        store.set_batch_payment(DRAFT, USER + 1, PaymentMethod.CASH)
