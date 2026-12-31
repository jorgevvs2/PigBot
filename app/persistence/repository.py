from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.domain.schedule import occurrence_offset
from app.domain.summary import ZERO, Settled, VoucherCredit, VoucherRules
from app.persistence.models import (
    Entry,
    InvestmentConfig,
    Reimbursement,
    Settlement,
    VoucherConfig,
    VoucherCreditRow,
)


def load_entries(db: Session) -> list[Entry]:
    return list(
        db.scalars(
            select(Entry).order_by(
                Entry.start_month, Entry.day, Entry.created_at, Entry.description
            )
        )
    )


type Confirmation = type[Settlement] | type[Reimbursement]


def load_settled(db: Session, table: Confirmation = Settlement) -> Settled:
    return {(row.entry_id, row.month) for row in db.execute(select(table.entry_id, table.month))}


def set_settled(
    db: Session, entry_id: UUID, month: date, settled: bool, table: Confirmation = Settlement
) -> None:
    if settled:
        statement = insert(table).values(entry_id=entry_id, month=month)
        db.execute(statement.on_conflict_do_nothing())
    else:
        db.execute(delete(table).filter_by(entry_id=entry_id, month=month))


def create_entry(db: Session, values: dict[str, Any], *, settled: bool, reimbursed: bool) -> bool:
    """Returns False, and changes nothing, when the id already exists."""
    statement = insert(Entry).values(**values).on_conflict_do_nothing(index_elements=[Entry.id])
    if db.execute(statement.returning(Entry.id)).scalar_one_or_none() is None:
        return False
    if settled:
        set_settled(db, values["id"], values["start_month"], True)
    if reimbursed and values["person"]:
        set_settled(db, values["id"], values["start_month"], True, Reimbursement)
    return True


def drop_settlements_outside_schedule(db: Session, entry: Entry) -> None:
    """After an edit, forget confirmations the entry no longer accepts."""
    for table in (Settlement, Reimbursement):
        for row in db.scalars(select(table).filter_by(entry_id=entry.id)):
            refund_without_person = table is Reimbursement and entry.person is None
            if refund_without_person or occurrence_offset(entry, row.month) is None:
                db.delete(row)


def load_initial_investment(db: Session) -> Decimal:
    config = db.get(InvestmentConfig, 1)
    return config.initial_balance if config else ZERO


def load_voucher(db: Session) -> tuple[VoucherRules, dict[date, VoucherCredit]] | None:
    config = db.get(VoucherConfig, 1)
    if config is None:
        return None
    rules = VoucherRules(
        config.start_month, config.opening_balance, config.monthly_credit, config.credit_day
    )
    credits = {
        row.month: VoucherCredit(row.amount, row.received)
        for row in db.scalars(select(VoucherCreditRow))
    }
    return rules, credits
