"""One-time import of the reference spreadsheet, checked against its own totals."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

from openpyxl import load_workbook
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.enums import (
    EXPENSE_KINDS,
    KIND_LABELS,
    SAVING_KINDS,
    Category,
    EntryKind,
    PaymentMethod,
    current_category,
)
from app.domain.months import add_months
from app.domain.summary import summarize_month, voucher_balance
from app.persistence import repository
from app.persistence.models import (
    CategoryLimit,
    Entry,
    Goal,
    Reimbursement,
    VoucherConfig,
    VoucherCreditRow,
)
from app.web.schemas import EntryData, blank_control_characters

FIRST_MONTH = date(2026, 12, 1)
MONTH_NAMES = (
    "Janeiro Fevereiro Março Abril Maio Junho Julho Agosto Setembro Outubro Novembro Dezembro"
).split()
SHEETS = {"Dezembro 2026": FIRST_MONTH} | {
    name: date(2027, i, 1) for i, name in enumerate(MONTH_NAMES, 1)
}
MONTHS = SHEETS | {"Dez/2026": FIRST_MONTH}
KINDS = {label: kind for kind, label in KIND_LABELS.items()}
SAVING_ALIASES = {
    "Investimento para Casa": Category.GOAL_HOUSE,
    "Renovação da casa": Category.GOAL_HOUSE,
    "Reserva de emergência": Category.GOAL_RESERVE,
    "Viagem": Category.GOAL_TRAVEL,
}
# Areas the site has no equivalent for, or that bypass the main sheet.
UNSUPPORTED = {"Extras": (658, 1207), "Programados": (128, 187), "Investimentos": (13, 172)}
CENTRAL_ROWS = range(11, 661)
CONTROL_ROWS = range(10, 660)


class PlannerError(Exception):
    """The spreadsheet cannot be imported as it is."""


@dataclass
class Check:
    month: date
    name: str
    sheet: Decimal
    site: Decimal

    @property
    def matches(self) -> bool:
        return self.sheet == self.site


def money(value: Any) -> Decimal:
    # Excel stores numbers as binary floats; str() gives back the typed value.
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def _text(value: Any) -> str | None:
    return blank_control_characters(str(value)).strip() or None if value is not None else None


def _reject_unsupported(workbook: Any) -> None:
    for name, (first, last) in UNSUPPORTED.items():
        for row in workbook[name].iter_rows(first, last, 2, 8, values_only=True):
            if any(v not in (None, "") and not str(v).startswith("=") for v in row):
                raise PlannerError(f"A aba {name} tem linhas manuais, que não são importadas.")


def _read_central(sheet: Any) -> dict[int, tuple[Entry, int, bool]]:
    """Entries by position in the main sheet, with their paid count and status."""
    result = {}
    for row in CENTRAL_ROWS:
        (
            month,
            day,
            description,
            label,
            category,
            method,
            amount,
            total,
            before,
            paid,
            state,
            who,
        ) = (sheet.cell(row, column).value for column in range(2, 14))
        if description is None:
            continue
        try:
            kind = KINDS[label]
            if kind in SAVING_KINDS:
                category = SAVING_ALIASES.get(category, category)
            else:
                if category == "Renovação da casa":
                    category = "Investimento para Casa"
                paid_with = method if kind in EXPENSE_KINDS else None
                # The name of before, so that a purchase with the voucher is converted too.
                category = current_category(category or "Outros", paid_with)
            data = EntryData(
                kind=kind,
                description=str(description),
                category=category or Category.OTHER,
                payment_method=None if method is None else PaymentMethod(method),
                amount=money(amount),
                start_month=MONTHS[month],
                day=int(day),
                total_months=int(total) if total else None,
                paid_before=int(before or 0),
                person=_text(who),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise PlannerError(f"Central, linha {row}: {error}") from error
        entry = Entry(id=uuid4(), **data.model_dump())
        result[row - CENTRAL_ROWS.start + 1] = (entry, int(paid or 0), state == "Confirmado")
    return result


def _read_checkboxes(sheet: Any) -> set[tuple[int, date]]:
    """(position in the main sheet, month) of every ticked 'Recebi?' box."""
    ticked = set()
    for row in CONTROL_ROWS:
        position = sheet.cell(row, 32).value
        if not isinstance(position, int | float) or sheet.cell(row, 2).value in (None, ""):
            continue
        for offset in range(13):
            column = 6 + 2 * offset
            if sheet.cell(row, column).value is True and sheet.cell(row, column - 1).value:
                ticked.add((int(position), add_months(FIRST_MONTH, offset)))
    return ticked


def _merge_limits(limits: dict[str, Decimal]) -> dict[Category, Decimal]:
    """By the category of today. Old categories that are now one add up."""
    merged: dict[Category, Decimal] = {}
    for name, amount in limits.items():
        category = Category(current_category(name))
        merged[category] = merged.get(category, 0) + amount
    return merged


def import_planner(db: Session, path: Path) -> list[Check]:
    """Load everything into the session. The caller decides whether to commit."""
    if db.scalar(select(func.count()).select_from(Entry)):
        raise PlannerError("O banco já tem lançamentos. A importação só roda em um banco vazio.")

    values = load_workbook(path, data_only=True)
    _reject_unsupported(load_workbook(path))

    central = _read_central(values["Central"])
    received = _read_checkboxes(values["Controle de receitas"]) | _read_checkboxes(
        values["Controle de reembolsos"]
    )
    db.add_all(entry for entry, _, _ in central.values())
    db.flush()
    for position, (entry, paid_count, confirmed) in central.items():
        if entry.person or entry.kind is EntryKind.FIXED_INCOME:
            months = [month for p, month in received if p == position]
        elif entry.kind in (EntryKind.FIXED, EntryKind.INSTALLMENT):
            months = [add_months(entry.start_month, i) for i in range(paid_count)]
        else:
            months = [entry.start_month] if confirmed else []
        for month in months:
            repository.set_settled(db, entry.id, month, True)
            if entry.person:
                # The spreadsheet only tells what was refunded, so it counts as paid too.
                repository.set_settled(db, entry.id, month, True, Reimbursement)

    first = values["Dezembro 2026"]
    db.add(
        VoucherConfig(
            id=1,
            start_month=FIRST_MONTH,
            opening_balance=money(first["B38"].value),
            monthly_credit=money(first["B40"].value),
            credit_day=23,
        )
    )
    for name, month in SHEETS.items():
        sheet = values[name]
        db.add(
            VoucherCreditRow(
                month=month,
                amount=money(sheet["B40"].value),
                received=sheet["F41"].value is True,
            )
        )

    # The site has one limit per category; the latest month that defines it wins.
    limits = {}
    for name in SHEETS:
        for row in range(41, 60):
            category, limit = (values[name].cell(row, column).value for column in (16, 17))
            if category and isinstance(limit, int | float) and limit > 0:
                category = category.replace("Renovação da casa", "Investimento para Casa")
                limits[category] = money(limit)
    db.add_all(CategoryLimit(category=c, amount=a) for c, a in _merge_limits(limits).items())

    goals = values["Metas"]
    for category, name_cell, target_cell in (
        (Category.GOAL_HOUSE, "E5", "F7"),
        (Category.GOAL_RESERVE, "H5", "I7"),
        (Category.GOAL_TRAVEL, "K5", "L7"),
    ):
        name = _text(goals[name_cell].value) or category.removeprefix("Meta: ")
        db.merge(Goal(category=category, name=name, target=money(goals[target_cell].value) or None))
    db.flush()
    return _compare(db, values)


def _compare(db: Session, values: Any) -> list[Check]:
    entries = repository.load_entries(db)
    settled = repository.load_settled(db)
    reimbursed = repository.load_settled(db, Reimbursement)
    rules, credits = repository.load_voucher(db)
    checks = []
    for name, month in SHEETS.items():
        summary = summarize_month(entries, settled, month, reimbursed)
        voucher = voucher_balance(rules, credits, entries, settled, month)
        for label, cell, site in (
            ("Entradas", "J8", summary.income),
            ("Recebido", "L41", summary.income_received),
            ("Fixos", "Z14", summary.fixed),
            ("Parcelas", "Z25", summary.installments),
            ("À vista", "S36", summary.single),
            ("Pago", "L42", summary.expenses_paid),
            ("Metas", "L8", summary.contributions),
            ("Saldo previsto", "O8", summary.forecast_balance),
            ("Saldo real", "P8", summary.actual_balance),
            ("Terceiros", "L56", summary.third_party),
            ("Terceiros recebido", "L57", summary.third_party_received),
            ("Alelo disponível", "B45", voucher.available),
            ("Alelo previsto", "B49", voucher.forecast),
        ):
            value = values[name][cell].value
            if isinstance(value, datetime):
                raise PlannerError(f"{name}!{cell}: valor inesperado.")
            checks.append(Check(month, label, money(value), site))
    return checks
