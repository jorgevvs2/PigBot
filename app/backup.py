"""Backup file with every financial record, in the same format as the Samyllab site."""

import json
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError
from pydantic.alias_generators import to_camel
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.domain.cards import card_key, fold_key
from app.domain.enums import (
    EXPENSE_CATEGORIES,
    EXPENSE_KINDS,
    GOAL_PREFIX,
    INVESTMENT_KINDS,
    JOINED_CATEGORIES,
    KIND_LABELS,
    SAVING_KINDS,
    Category,
    EntryKind,
    PaymentMethod,
    categories_for,
    current_category,
    goal_category,
)
from app.domain.months import due_date, first_day, format_month
from app.domain.schedule import occurrence_count, occurrence_offset, takes_day
from app.persistence import repository
from app.persistence.models import (
    Card,
    CategoryLimit,
    Entry,
    Goal,
    InvestmentConfig,
    InvoicePayment,
    Reimbursement,
    Settlement,
    VoucherConfig,
    VoucherCreditRow,
)
from app.web.schemas import (
    AmountOrZero,
    CardIn,
    CleanText,
    Day,
    EntryData,
    Month,
    blank_control_characters,
)

FORMAT = "samyllab-finance-v1"
MAX_BYTES = 2_000_000
# Marks a file whose categories are already the ones of the design.
CATEGORY_SET = "design"
# The format always has a duration; its maximum stands for entries that never end.
NO_END = 360
# Any fixed number: imports hold this database lock, so they run one at a time.
IMPORT_LOCK = 7_264_001

LABELS = KIND_LABELS | {EntryKind.INCOME: "Receita avulsa"}
KINDS = {label: kind for kind, label in LABELS.items()}
HOUSE_IN_FILE = "Renovação da casa"
# The expense category with that name in the file, before the categories of the design.
HOUSE_EXPENSE = "Investimento para Casa"
# The first goals already had another name in the file. The rest only lose the prefix.
GOAL_NAMES_IN_FILE = {
    Category.GOAL_HOUSE: HOUSE_IN_FILE,
    Category.GOAL_RESERVE: "Reserva de emergência",
    Category.GOAL_TRAVEL: "Viagem",
}
GOAL_ALIASES = {
    HOUSE_EXPENSE: Category.GOAL_HOUSE,
    **{name: category for category, name in GOAL_NAMES_IN_FILE.items()},
    **{category.value: category for category in GOAL_NAMES_IN_FILE},
}


Instant = Annotated[
    AwareDatetime,
    Field(ge=datetime(2000, 1, 1, tzinfo=UTC), le=datetime(2100, 12, 31, tzinfo=UTC)),
]


class BackupError(Exception):
    """The file cannot be imported. Nothing is written."""


class Record(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    title: str
    type: str
    category: str = ""
    method: str = ""
    amount: Decimal
    date: date
    months: int = Field(default=1, ge=1, le=NO_END)
    paidBefore: int = Field(default=0, ge=0, le=NO_END)
    paid: list[Month] = []
    reimbursed: list[Month] = []
    person: str = ""
    source: str | None = Field(default=None, max_length=200)
    # Only in our files: the due day, when the first month is too short to show it.
    day: int | None = Field(default=None, ge=1, le=31)
    # Only in our files: when it happened, if it is known.
    occurredOn: date | None = None
    # Only in our files: the Pix transaction, which keeps its receipt from being saved twice.
    pixId: str | None = Field(default=None, pattern=r"^E[0-9]{20}[A-Za-z0-9]{11}$")
    # Only in our files: where the money of a contribution came from.
    savedFrom: CleanText | None = None
    # Only in our files: the day of each confirmation, by month, when it is known.
    paidOn: dict[Month, Day] = {}
    reimbursedOn: dict[Month, Day] = {}
    # Only in our files: somebody chose "Outro", which also stands for no method at all.
    otherMethod: bool = False
    # Only in our files: when it was registered.
    createdAt: Instant | None = None


class GoalRecord(BaseModel):
    id: str
    title: CleanText
    target: AmountOrZero = Decimal(0)
    initial: AmountOrZero = Decimal(0)
    category: str = ""
    # Only in our files. Zero means none, as in the target.
    monthly: AmountOrZero | None = None


class CardRecord(CardIn):
    model_config = ConfigDict(alias_generator=to_camel)

    name: CleanText
    bank: CleanText
    payment_method: str
    inactive_since: Day | None = None


class InvoicePaymentRecord(BaseModel):
    card: str
    month: Month
    paidOn: Day | None = None  # None when it was paid on an unknown day.


class Alelo(BaseModel):
    start: Month
    opening: AmountOrZero = Decimal(0)
    monthly: AmountOrZero = Decimal(0)
    day: int = Field(default=23, ge=1, le=31)
    received: list[Month] = []
    overrides: dict[Month, AmountOrZero] = {}

    @property
    def configured(self) -> bool:
        return bool(self.opening or self.monthly or self.received or self.overrides)


class Limit(BaseModel):
    category: str
    amount: AmountOrZero


class Source(BaseModel):
    name: str = ""


class BackupFile(BaseModel):
    format: Literal["samyllab-finance-v1"]
    categorySet: str | None = None  # Only in our files.
    records: Annotated[list[Record], Field(max_length=3000)]
    goals: Annotated[list[GoalRecord], Field(max_length=100)]
    alelo: Alelo | None = None
    investInitial: AmountOrZero = Decimal(0)
    limits: Annotated[list[Limit], Field(max_length=100)] = []
    source: Source | None = None
    # Only in our files. None in the ones from before the cards, which say nothing about them.
    cards: Annotated[list[CardRecord], Field(max_length=300)] | None = None
    invoicePayments: Annotated[list[InvoicePaymentRecord], Field(max_length=10_000)] | None = None


class ImportResult(BaseModel):
    name: str
    entries: int
    goals: int
    created: int
    updated: int
    removed: int
    possible_duplicates: int
    first_month: Month | None
    warnings: list[str]


def _explain(error: ValidationError, raw: Any = None) -> str:
    """First problem of the file, naming the record so that it can be found."""
    problem = error.errors()[0]
    reason = (
        problem["msg"].removeprefix("Value error, ")
        if problem["type"] == "value_error"
        else f"o campo “{problem['loc'][-1] if problem['loc'] else 'raiz'}” é inválido."
    )
    match problem["loc"]:
        case ("records", int(index), *_):
            item = raw["records"][index]
            title = item.get("title") if isinstance(item, dict) else None
            return f"Lançamento {index + 1} (“{title or 'sem título'}”): {reason}"
        case ("goals", int(index), *_):
            return f"Meta {index + 1}: {reason}"
        case ("cards", int(index), *_):
            item = raw["cards"][index]
            name = item.get("name") if isinstance(item, dict) else None
            return f"Cartão {index + 1} (“{name or 'sem nome'}”): {reason}"
        case ("invoicePayments", int(index), *_):
            return f"Fatura paga {index + 1}: {reason}"
    return f"No arquivo, {reason}"


def read_backup(content: bytes) -> BackupFile:
    try:
        # Amounts are plain JSON numbers in this format, and must not become floats.
        raw = json.loads(content, parse_float=Decimal)
    except (ValueError, RecursionError) as error:
        raise BackupError("O arquivo não é um JSON válido.") from error
    if b"\\u0000" in content:  # PostgreSQL cannot store it.
        raise BackupError("O arquivo tem caracteres inválidos.")
    if not isinstance(raw, dict) or raw.get("format") != FORMAT:
        raise BackupError("Escolha um backup financeiro do Pig Bot ou do Samyllab.")
    try:
        return BackupFile.model_validate(raw)
    except ValidationError as error:
        raise BackupError(_explain(error, raw)) from error


# Export

type _Days = dict[str, date | None]  # By month. None when the day is unknown.


def export_backup(db: Session, today: date) -> str:
    # json only writes floats, so amounts go as marked text and lose the quotes afterwards.
    mark = uuid4().hex

    def number(amount: Decimal | None) -> str:
        return f"{mark}{amount or 0}"

    def days_by_entry(table: repository.Confirmation) -> dict[UUID, _Days]:
        result: dict[UUID, _Days] = {}
        for (entry_id, month), day in repository.load_confirmations(db, table).items():
            result.setdefault(entry_id, {})[format_month(month)] = day
        return result

    settled, reimbursed = days_by_entry(Settlement), days_by_entry(Reimbursement)
    cards = repository.load_cards(db)
    payments = db.scalars(
        select(InvoicePayment).order_by(InvoicePayment.month, InvoicePayment.payment_method)
    )
    goals = list(db.scalars(select(Goal).order_by(Goal.name)))
    records = [
        _record(entry, settled.get(entry.id, {}), reimbursed.get(entry.id, {}), number)
        for entry in repository.load_entries(db)
    ]
    config = db.get(VoucherConfig, 1)
    credits = list(db.scalars(select(VoucherCreditRow).order_by(VoucherCreditRow.month)))
    data = {
        "format": FORMAT,
        "categorySet": CATEGORY_SET,
        "records": records,
        "goals": [
            {
                "id": f"pigbot-{_goal_in_file(goal.category)}",
                "title": goal.name,
                "target": number(goal.target),
                "initial": number(goal.initial),
                "monthly": number(goal.monthly),
                "category": _goal_in_file(goal.category),
            }
            for goal in goals
        ],
        "cards": [
            {to_camel(name): getattr(card, name) for name in CardRecord.model_fields}
            | {"inactiveSince": card.inactive_since and card.inactive_since.isoformat()}
            for card in cards
        ],
        "invoicePayments": [
            {
                "card": payment.payment_method,
                "month": format_month(payment.month),
                "paidOn": payment.paid_on and payment.paid_on.isoformat(),
            }
            for payment in payments
        ],
        "alelo": {
            "start": format_month(config.start_month if config else first_day(today)),
            "opening": number(config and config.opening_balance),
            "monthly": number(config and config.monthly_credit),
            "day": config.credit_day if config else 23,
            "received": [format_month(c.month) for c in credits if c.received],
            "overrides": {
                format_month(c.month): number(c.amount)
                for c in credits
                if config is None or c.amount != config.monthly_credit
            },
        },
        "investInitial": number(repository.load_initial_investment(db)),
        "categories": list(
            dict.fromkeys(
                [Category.SALARY, *EXPENSE_CATEGORIES, Category.SAVED_NO_GOAL]
                + [record["category"] for record in records]
                + [_goal_in_file(goal.category) for goal in goals]
            )
        ),
        "accounts": list(dict.fromkeys([*PaymentMethod, *(card.payment_method for card in cards)])),
        "limits": [
            {"category": limit.category, "amount": number(limit.amount)}
            for limit in db.scalars(select(CategoryLimit).order_by(CategoryLimit.category))
        ],
        "source": {"name": "Pig Bot", "modified": today.isoformat()},
    }
    text = json.dumps(data, ensure_ascii=False, indent=2)
    return re.sub(rf'"{mark}(\d+(?:\.\d+)?)"', r"\1", text)


def _goal_in_file(category: str) -> str:
    return GOAL_NAMES_IN_FILE.get(category) or category.removeprefix(GOAL_PREFIX)


def _record(entry: Entry, paid: _Days, reimbursed: _Days, number: Callable) -> dict[str, Any]:
    start = due_date(entry.start_month, entry.day)
    category = _goal_in_file(entry.category) if entry.kind in SAVING_KINDS else entry.category
    record = {
        "id": entry.external_id or str(entry.id),
        "title": entry.description,
        "type": LABELS[entry.kind],
        "category": category,
        "method": entry.payment_method or PaymentMethod.OTHER,
        "amount": number(entry.amount),
        "date": start.isoformat(),
        "months": occurrence_count(entry) or NO_END,
        "paidBefore": entry.paid_before,
        "totalInstallments": entry.total_months if entry.kind is EntryKind.INSTALLMENT else 0,
        "paid": list(paid),
        "reimbursed": list(reimbursed),
        "person": entry.person or "",
    }
    if entry.source:
        record["source"] = entry.source
    if start.day != entry.day:
        record["day"] = entry.day
    if entry.occurred_on:
        record["occurredOn"] = entry.occurred_on.isoformat()
    if entry.pix_id:
        record["pixId"] = entry.pix_id
    if entry.saved_from:
        record["savedFrom"] = entry.saved_from
    if entry.kind not in EXPENSE_KINDS and entry.payment_method == PaymentMethod.OTHER:
        record["otherMethod"] = True
    record["createdAt"] = entry.created_at.astimezone(UTC).isoformat()
    for name, days in (("paidOn", paid), ("reimbursedOn", reimbursed)):
        known = {month: day.isoformat() for month, day in days.items() if day}
        if known:
            record[name] = known
    return record


# Import


@dataclass
class _Translation:
    """What the file calls each thing, in the site's terms."""

    goals: dict[str, str] = field(default_factory=dict)
    warnings: dict[str, None] = field(default_factory=dict)  # Ordered and without repetition.
    # Old files get the voucher rule. In newer ones, the person chose the category.
    voucher_rule: bool = True
    # The key of each card, by its fold_key.
    cards: dict[str, str] = field(default_factory=dict)

    def warn(self, text: str) -> None:
        self.warnings[text] = None

    def category(self, kind: EntryKind, name: str, method: str) -> str:
        if kind in SAVING_KINDS:
            # A goal without its own category is known by its title, which was cleaned.
            category = (
                self.goals.get(name)
                or self.goals.get(blank_control_characters(name))
                or GOAL_ALIASES.get(name)
            )
            if category is None and name == Category.SAVED_NO_GOAL:
                category = Category.SAVED_NO_GOAL
            fallback = Category.SAVED_NO_GOAL
        else:
            if kind in EXPENSE_KINDS:
                name = HOUSE_EXPENSE if name == HOUSE_IN_FILE else name
                name = current_category(name, method if self.voucher_rule else None)
            else:
                name = current_category(name)
            category = Category(name) if name in categories_for(kind) else None
            fallback = Category.OTHER
            if kind in INVESTMENT_KINDS and category is None:
                return Category.INVESTMENTS
        if category is None:
            self.warn(f"A categoria “{name}” não existe aqui e vira “{fallback}”.")
        return category or fallback

    def method(self, kind: EntryKind, record: Record) -> str | None:
        name = record.method or PaymentMethod.OTHER
        # Only expenses need a method, but the file always has one.
        unknown = PaymentMethod.OTHER if kind in EXPENSE_KINDS else None
        if name == PaymentMethod.OTHER:
            return PaymentMethod.OTHER if record.otherMethod else unknown
        if name in PaymentMethod:
            return name
        card = self.cards.get(fold_key(name))
        if card is None:
            becomes = f"vira “{unknown}”" if unknown else "fica em branco"
            self.warn(f"O pagamento “{name}” não existe aqui e {becomes}.")
        return card or unknown


def _translate_goals(goals: list[GoalRecord], translation: _Translation) -> dict[str, Goal]:
    result: dict[str, Goal] = {}
    for goal in goals:
        name = goal.category or goal.title
        category = GOAL_ALIASES.get(name)
        if category is None or category in result:
            # Two goals with the same category in the file: the savings go to the first one.
            own_name = goal.title if name in translation.goals else name
            category = goal_category(own_name, {*result, *GOAL_NAMES_IN_FILE})
        result[category] = Goal(
            category=category, name=goal.title, target=goal.target or None, initial=goal.initial
        )
        if goal.monthly is not None:  # Left unset, a merge keeps the one that is stored.
            result[category].monthly = goal.monthly or None
        translation.goals.setdefault(name, category)
    return result


def _entry_id(value: str) -> UUID:
    try:
        return UUID(value)
    except ValueError:
        # Always the same for the same text, so that importing twice does not duplicate.
        return uuid5(NAMESPACE_URL, f"pigbot:{value}")


def _translate_record(record: Record, translation: _Translation) -> Entry:
    kind = KINDS.get(record.type)
    if kind is None:
        raise BackupError(f"“{record.title}” é do tipo “{record.type}”, que o Pig Bot não conhece.")
    person = blank_control_characters(record.person).strip() or None
    if person and kind not in EXPENSE_KINDS:
        translation.warn(f"“{record.title}” não é um gasto, então perde o nome “{person}”.")
        person = None
    total = None
    if kind is EntryKind.INSTALLMENT:
        total = record.paidBefore + record.months
    elif kind in (EntryKind.FIXED, EntryKind.FIXED_INCOME) and record.months != NO_END:
        total = record.months
    method = translation.method(kind, record)
    occurred_on = record.occurredOn
    if method != record.method and not takes_day(kind, method):
        occurred_on = None  # Its card is not here, and without one there is no first charge.
    try:
        data = EntryData(
            kind=kind,
            description=record.title,
            category=translation.category(kind, record.category, record.method),
            payment_method=method,
            amount=record.amount,
            start_month=first_day(record.date),
            day=record.day or record.date.day,
            total_months=total,
            paid_before=record.paidBefore if kind is EntryKind.INSTALLMENT else 0,
            person=person,
            occurred_on=occurred_on,
            saved_from=record.savedFrom,
        )
    except ValidationError as error:
        raise BackupError(f"“{record.title}”: {_explain(error)}") from error
    entry_id = _entry_id(record.id)
    entry = Entry(
        id=entry_id,
        external_id=None if record.id == str(entry_id) else record.id,
        source=(record.source or "").strip() or None,
        pix_id=record.pixId,
        **data.model_dump(),
    )
    if record.createdAt:
        entry.created_at = record.createdAt
    return entry


def _translate_cards(cards: list[CardRecord], stored: dict[str, str]) -> dict[str, Card]:
    """By the fold_key: cards that differ only in what it ignores are the same one."""
    result: dict[str, Card] = {}
    for card in cards:
        # Older files have the key as it was typed.
        key = unicodedata.normalize("NFC", card.payment_method)
        if card_key(key, ()) != key:
            raise BackupError(f"O cartão “{card.name}” não pode ter o código “{key}”.")
        folded = fold_key(key)
        if folded in result:
            raise BackupError(f"O arquivo tem cartões repetidos: “{card.name}”.")
        # What the file does not say stays unset, and a merge keeps it.
        values = card.model_dump(exclude_unset=True)
        result[folded] = Card(**values | {"payment_method": stored.get(folded, key)})
    return result


def _save_invoice_payments(db: Session, payments: dict[tuple[str, date], date | None]) -> None:
    for (method, month), paid_on in payments.items():
        current = db.get(InvoicePayment, (method, month))
        if current is None:
            db.add(InvoicePayment(payment_method=method, month=month, paid_on=paid_on))
        else:
            current.paid_on = paid_on or current.paid_on


def _signature(entry: Entry) -> tuple[Any, ...]:
    return entry.kind, entry.description.casefold(), entry.amount, entry.start_month


def _settle_pix_ids(
    entries: dict[UUID, Entry], current: dict[UUID, Entry], translation: _Translation
) -> None:
    """When merging: an old file does not erase an id, and an id stays with its first entry."""
    owners = {entry.pix_id: id_ for id_, entry in current.items() if entry.pix_id}
    for id_, entry in entries.items():
        if entry.pix_id is None:
            entry.pix_id = current[id_].pix_id if id_ in current else None
        elif owners.get(entry.pix_id, id_) != id_:
            translation.warn(f"O Pix de “{entry.description}” já está em outro lançamento.")
            entry.pix_id = current[id_].pix_id if id_ in current else None


def import_backup(
    db: Session, file: BackupFile, *, replace: bool, dry_run: bool = False
) -> ImportResult:
    """Load everything into the session. The caller decides whether to commit.

    Replacing leaves only what is in the file. Otherwise, records with the same id are updated,
    new ones are added and the rest stays as it is.
    """
    stored_cards: dict[str, str] = {}
    if not replace or file.cards is None:
        stored_cards = {fold_key(key): key for key in db.scalars(select(Card.payment_method))}
    cards = _translate_cards(file.cards or [], stored_cards)
    known_cards = stored_cards | {key: card.payment_method for key, card in cards.items()}
    translation = _Translation(voucher_rule=file.categorySet != CATEGORY_SET, cards=known_cards)
    payments: dict[tuple[str, date], date | None] = {}
    for payment in file.invoicePayments or []:
        if card := known_cards.get(fold_key(payment.card)):
            payments[card, payment.month] = payment.paidOn
        else:
            translation.warn(
                f"As faturas pagas de “{payment.card}” ficam de fora: o cartão não existe aqui."
            )
    goals = _translate_goals(file.goals, translation)
    if not replace:
        for category in db.scalars(select(Goal.category)):
            translation.goals.setdefault(_goal_in_file(category), category)
    entries: dict[UUID, Entry] = {}
    pix_ids: set[str | None] = set()
    confirmations: list[Settlement | Reimbursement] = []
    for record in file.records:
        entry = _translate_record(record, translation)
        if entry.id in entries:
            raise BackupError(f"O arquivo tem lançamentos repetidos: “{record.title}”.")
        if entry.pix_id and entry.pix_id in pix_ids:
            raise BackupError(f"O arquivo repete o Pix de “{record.title}”.")
        pix_ids.add(entry.pix_id)
        entries[entry.id] = entry
        for table, months, days in (
            (Settlement, record.paid, record.paidOn),
            (Reimbursement, record.reimbursed if entry.person else [], record.reimbursedOn),
        ):
            confirmations += [
                table(entry_id=entry.id, month=month, settled_on=days.get(month))
                for month in set(months)
                if occurrence_offset(entry, month) is not None
            ]
    amounts: dict[str, Decimal] = {}
    for limit in file.limits:
        name = HOUSE_EXPENSE if limit.category == HOUSE_IN_FILE else limit.category
        if current_category(name) not in EXPENSE_CATEGORIES:
            translation.warn(f"O limite de “{name}” fica de fora: a categoria não existe aqui.")
        elif limit.amount:
            amounts[name] = limit.amount
    limits: dict[Category, Decimal] = {}
    for name, amount in amounts.items():
        # Old categories that are now one add up.
        category = Category(current_category(name))
        limits[category] = limits.get(category, 0) + amount

    if not dry_run:
        db.execute(select(func.pg_advisory_xact_lock(IMPORT_LOCK)))
    current = {entry.id: entry for entry in repository.load_entries(db)}
    untouched = {_signature(entry) for id_, entry in current.items() if id_ not in entries}
    for id_, entry in entries.items():
        # When replacing, the file decides. Without the time in it, the stored one stays.
        if id_ in current and (not replace or entry.created_at is None):
            entry.created_at = current[id_].created_at
    if not replace:
        if file.categorySet != CATEGORY_SET:
            for limit in db.scalars(select(CategoryLimit).order_by(CategoryLimit.category)):
                new = limits.get(limit.category, limit.amount)
                if limit.category in JOINED_CATEGORIES and new != limit.amount:
                    translation.warn(
                        f"O limite de “{limit.category}” reúne categorias antigas "
                        "e é trocado pelo do arquivo."
                    )
        _settle_pix_ids(entries, current, translation)
        for id_, entry in entries.items():
            # Files from before these fields existed do not erase them.
            if id_ in current and takes_day(entry.kind, entry.payment_method):
                entry.occurred_on = entry.occurred_on or current[id_].occurred_on
            if id_ in current and entry.kind is EntryKind.CONTRIBUTION:
                entry.saved_from = entry.saved_from or current[id_].saved_from
    result = ImportResult(
        name=(file.source and file.source.name) or "Backup financeiro",
        entries=len(entries),
        goals=len(goals),
        created=sum(id_ not in current for id_ in entries),
        updated=sum(id_ in current for id_ in entries),
        removed=sum(id_ not in entries for id_ in current) if replace else 0,
        possible_duplicates=0
        if replace
        else sum(id_ not in current and _signature(e) in untouched for id_, e in entries.items()),
        first_month=file.records[0].date if file.records else None,
        warnings=list(translation.warnings),
    )
    if dry_run:
        return result

    if replace:
        for table in (
            Entry,
            CategoryLimit,
            Goal,
            InvestmentConfig,
            VoucherConfig,
            VoucherCreditRow,
        ):
            db.execute(delete(table))
        if file.cards is not None:
            if file.invoicePayments is None:
                # The file says nothing about them, so the cards that stay keep theirs.
                for payment in db.scalars(select(InvoicePayment)):
                    if card := known_cards.get(fold_key(payment.payment_method)):
                        payments[card, payment.month] = payment.paid_on
            db.execute(delete(Card))  # Their payments go along.
        if file.invoicePayments is not None:
            db.execute(delete(InvoicePayment))
        db.expunge_all()
    else:
        for table in (Settlement, Reimbursement):
            days = repository.load_confirmations(db, table)
            for row in confirmations:
                if isinstance(row, table):
                    row.settled_on = row.settled_on or days.get((row.entry_id, row.month))
            db.execute(delete(table).where(table.entry_id.in_(entries)))
    for row in (*entries.values(), *goals.values(), *cards.values()):
        db.merge(row)
    db.flush()
    db.add_all(confirmations)
    _save_invoice_payments(db, payments)
    # A record can mention one of the first goals without the file listing it.
    for category in {entry.category for entry in entries.values() if entry.kind in SAVING_KINDS}:
        if category != Category.SAVED_NO_GOAL and db.get(Goal, category) is None:
            db.add(Goal(category=category, name=category.removeprefix(GOAL_PREFIX)))
    if file.investInitial:
        db.merge(InvestmentConfig(id=1, initial_balance=file.investInitial))
    for category, amount in limits.items():
        db.merge(CategoryLimit(category=category, amount=amount))
    if file.alelo and file.alelo.configured:
        alelo = file.alelo
        db.merge(
            VoucherConfig(
                id=1,
                start_month=alelo.start,
                opening_balance=alelo.opening,
                monthly_credit=alelo.monthly,
                credit_day=alelo.day,
            )
        )
        # Months left out of the file go back to the standard credit, not yet received.
        db.execute(delete(VoucherCreditRow))
        db.expire_all()
        for month in {*alelo.received, *alelo.overrides}:
            db.add(
                VoucherCreditRow(
                    month=month,
                    amount=alelo.overrides.get(month, alelo.monthly),
                    received=month in alelo.received,
                )
            )
    db.flush()
    return result
