from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from fastapi import Path as PathParam
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app import backup
from app.config import Settings
from app.domain.cards import CARD_METHODS
from app.domain.enums import (
    EXPENSE_CATEGORIES,
    KIND_LABELS,
    SAVING_KINDS,
    Category,
    EntryKind,
    PaymentMethod,
    categories_for,
    goal_category,
)
from app.domain.months import due_date
from app.domain.schedule import (
    installment_number,
    last_month,
    occurrence_date,
    occurrence_offset,
)
from app.domain.summary import (
    ZERO,
    invested_balance,
    saved_by_category,
    summarize_month,
    voucher_balance,
)
from app.persistence import repository
from app.persistence.database import get_db
from app.persistence.models import (
    Card,
    CategoryLimit,
    Entry,
    Goal,
    InvestmentConfig,
    Reimbursement,
    User,
    VoucherConfig,
    VoucherCreditRow,
)
from app.web import auth, schemas

Db = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(auth.current_user)]

# Any fixed number, other than the lock of the imports.
GOALS_LOCK = 7_264_002

public = APIRouter(prefix="/api")
private = APIRouter(prefix="/api", dependencies=[Depends(auth.current_user)])


# Login


@public.post("/login")
def login(data: schemas.Credentials, response: Response, db: Db) -> schemas.UserOut:
    user = auth.authenticate(db, data.username, data.password)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuário ou senha incorretos.")
    response.set_cookie(
        auth.SESSION_COOKIE,
        auth.open_session(db, user),
        max_age=int(auth.SESSION_DURATION.total_seconds()),
        httponly=True,
        samesite="strict",
        secure=Settings().session_cookie_secure,
    )
    return schemas.UserOut.model_validate(user)


@public.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response,
    db: Db,
    token: Annotated[str | None, Cookie(alias=auth.SESSION_COOKIE)] = None,
) -> None:
    if token:
        auth.close_session(db, token)
    response.delete_cookie(auth.SESSION_COOKIE)


@private.get("/me")
def me(user: CurrentUser) -> schemas.UserOut:
    return schemas.UserOut.model_validate(user)


@private.get("/options")
def options(db: Db) -> schemas.OptionsOut:
    people = db.scalars(select(Entry.person).where(Entry.person.is_not(None)).distinct())
    goals = load_goals(db)

    def categories(kind: EntryKind) -> list[str]:
        return [*(goals if kind in SAVING_KINDS else ()), *categories_for(kind)]

    return schemas.OptionsOut(
        kinds=[
            schemas.KindOption(value=k, label=KIND_LABELS[k], categories=categories(k))
            for k in EntryKind
        ],
        payment_methods=list(PaymentMethod),
        people=sorted(p for p in people if p),
        goal_names={category: goal.name for category, goal in goals.items()},
    )


# Entries


def load_goals(db: Session) -> dict[str, Goal]:
    return {goal.category: goal for goal in db.scalars(select(Goal).order_by(Goal.name))}


def check_goal(db: Session, data: schemas.EntryData) -> None:
    if (
        data.kind in SAVING_KINDS
        and data.category != Category.SAVED_NO_GOAL
        and db.get(Goal, data.category, with_for_update={"read": True}) is None
    ):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Esta meta não existe mais.")


def find_entry(db: Session, entry_id: UUID) -> Entry:
    entry = db.get(Entry, entry_id)
    if entry is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lançamento não encontrado.")
    return entry


def entry_out(entry: Entry, settled_count: int) -> schemas.EntryOut:
    return schemas.EntryOut(
        **{name: getattr(entry, name) for name in schemas.EntryData.model_fields},
        id=entry.id,
        last_month=last_month(entry),
        settled_count=settled_count,
    )


def count_settled(db: Session, entry_id: UUID) -> int:
    return sum(1 for settled_id, _ in repository.load_settled(db) if settled_id == entry_id)


@private.get("/entries")
def list_entries(db: Db) -> list[schemas.EntryOut]:
    counts: dict[UUID, int] = {}
    for entry_id, _ in repository.load_settled(db):
        counts[entry_id] = counts.get(entry_id, 0) + 1
    return [entry_out(e, counts.get(e.id, 0)) for e in repository.load_entries(db)]


@private.get("/entries/{entry_id}")
def get_entry(entry_id: UUID, db: Db) -> schemas.EntryOut:
    return entry_out(find_entry(db, entry_id), count_settled(db, entry_id))


@private.post("/entries", status_code=status.HTTP_201_CREATED)
def create_entry(data: schemas.EntryCreate, db: Db) -> schemas.EntryOut:
    check_goal(db, data)
    values = data.model_dump(exclude={"settled", "reimbursed"})
    repository.create_entry(db, values, settled=data.settled, reimbursed=data.reimbursed)
    db.commit()
    return get_entry(data.id, db)


@private.put("/entries/{entry_id}")
def update_entry(entry_id: UUID, data: schemas.EntryData, db: Db) -> schemas.EntryOut:
    entry = find_entry(db, entry_id)
    check_goal(db, data)
    for name, value in data.model_dump().items():
        setattr(entry, name, value)
    repository.drop_settlements_outside_schedule(db, entry)
    db.commit()
    return get_entry(entry_id, db)


@private.delete("/entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entry(entry_id: UUID, db: Db) -> None:
    db.delete(find_entry(db, entry_id))
    db.commit()


@private.put("/entries/{entry_id}/settlements/{month}", status_code=status.HTTP_204_NO_CONTENT)
def settle(entry_id: UUID, month: schemas.Month, data: schemas.SettlementIn, db: Db) -> None:
    entry = find_entry(db, entry_id)
    if occurrence_offset(entry, month) is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Este lançamento não acontece neste mês."
        )
    repository.set_settled(db, entry_id, month, data.settled)
    db.commit()


@private.put("/entries/{entry_id}/reimbursements/{month}", status_code=status.HTTP_204_NO_CONTENT)
def reimburse(entry_id: UUID, month: schemas.Month, data: schemas.SettlementIn, db: Db) -> None:
    entry = find_entry(db, entry_id)
    if entry.person is None or occurrence_offset(entry, month) is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Não há reembolso a receber neste mês."
        )
    repository.set_settled(db, entry_id, month, data.settled, Reimbursement)
    db.commit()


# Monthly and yearly views


@private.get("/months/{month}")
def get_month(month: schemas.Month, db: Db) -> schemas.MonthOut:
    entries = repository.load_entries(db)
    settled = repository.load_settled(db)
    reimbursed = repository.load_settled(db, Reimbursement)
    summary = summarize_month(entries, settled, month, reimbursed)
    goals = load_goals(db)
    initial_investment = repository.load_initial_investment(db)
    limits = {row.category: row.amount for row in db.scalars(select(CategoryLimit))}
    voucher = repository.load_voucher(db)

    occurrences = [
        schemas.OccurrenceOut(
            entry_id=entry.id,
            kind=entry.kind,
            description=entry.description,
            category=goals[entry.category].name if entry.category in goals else entry.category,
            payment_method=entry.payment_method,
            amount=entry.amount,
            due_date=due_date(month, entry.day),
            occurred_on=occurrence_date(entry, month),
            installment=installment_number(entry, month),
            total_months=entry.total_months,
            person=entry.person,
            settled=(entry.id, month) in settled,
            reimbursed=(entry.id, month) in reimbursed,
            created_at=entry.created_at,
        )
        for entry in entries
        if occurrence_offset(entry, month) is not None
    ]
    categories = [
        schemas.CategoryTotal(
            category=c, spent=summary.by_category.get(c, ZERO), limit=limits.get(c)
        )
        for c in EXPENSE_CATEGORIES
    ]
    return schemas.MonthOut(
        summary=schemas.SummaryOut.model_validate(summary),
        occurrences=sorted(occurrences, key=lambda o: o.due_date),
        categories=sorted(categories, key=lambda c: c.spent, reverse=True),
        payments=[
            schemas.PaymentTotal(
                payment_method=method,
                count=use.count,
                spent=use.spent,
                third_party=use.third_party,
                total=use.total,
            )
            for method, use in sorted(
                summary.by_payment.items(), key=lambda item: item[1].total, reverse=True
            )
        ],
        people=[
            schemas.PersonTotal(
                person=person, count=debt.count, total=debt.total, pending=debt.pending
            )
            for person, debt in sorted(summary.by_person.items())
        ],
        voucher=voucher and voucher_balance(*voucher, entries, settled, month),
        saved=sum(
            (goal.initial for goal in goals.values()),
            sum(saved_by_category(entries, settled, month).values(), ZERO),
        ),
        invested=invested_balance(entries, settled, initial_investment, month),
        initial_investment=initial_investment,
    )


@private.get("/years/{year}")
def get_year(
    year: Annotated[int, PathParam(ge=2000, le=2100)], db: Db
) -> list[schemas.YearMonthOut]:
    entries = repository.load_entries(db)
    settled = repository.load_settled(db)
    reimbursed = repository.load_settled(db, Reimbursement)
    initial = repository.load_initial_investment(db)

    def month_out(month: date) -> schemas.YearMonthOut:
        summary = summarize_month(entries, settled, month, reimbursed)
        return schemas.YearMonthOut(
            **schemas.SummaryOut.model_validate(summary).model_dump(),
            invested=invested_balance(entries, settled, initial, month),
        )

    return [month_out(date(year, m, 1)) for m in range(1, 13)]


# Backup


async def uploaded_backup(request: Request) -> backup.BackupFile:
    content = bytearray()
    async for chunk in request.stream():
        content += chunk
        if len(content) > backup.MAX_BYTES:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "O arquivo passa de 2 MB.")
    try:
        return backup.read_backup(bytes(content))
    except backup.BackupError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error


@private.get("/backup")
def download_backup(db: Db) -> Response:
    return Response(
        backup.export_backup(db),
        media_type="application/json",
        headers={
            "Content-Disposition": 'attachment; filename="PigBot_financas_backup.json"',
            "Cache-Control": "no-store",
        },
    )


@private.post("/backup")
def upload_backup(
    file: Annotated[backup.BackupFile, Depends(uploaded_backup)],
    db: Db,
    replace: bool = False,
    dry_run: bool = True,
) -> backup.ImportResult:
    """Without dry_run=false, only tells what would change."""
    try:
        result = backup.import_backup(db, file, replace=replace, dry_run=dry_run)
    except backup.BackupError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    db.commit()
    return result


# Voucher, investments, limits and goals


@private.get("/voucher")
def get_voucher_config(db: Db) -> schemas.VoucherConfigData | None:
    config = db.get(VoucherConfig, 1)
    return config and schemas.VoucherConfigData.model_validate(config)


@private.put("/voucher")
def put_voucher_config(data: schemas.VoucherConfigData, db: Db) -> schemas.VoucherConfigData:
    current = db.get(VoucherConfig, 1)
    if current:
        # Months with the standard credit follow it. The others keep their own amount.
        db.execute(
            update(VoucherCreditRow)
            .where(VoucherCreditRow.amount == current.monthly_credit)
            .values(amount=data.monthly_credit)
        )
    db.merge(VoucherConfig(id=1, **data.model_dump()))
    db.commit()
    return data


@private.get("/cards")
def get_cards(db: Db) -> list[schemas.CardOut]:
    saved = {card.payment_method: card for card in db.scalars(select(Card))}
    return [
        schemas.CardOut(
            payment_method=method,
            closing_day=saved[method].closing_day if method in saved else None,
            due_day=saved[method].due_day if method in saved else None,
        )
        for method in CARD_METHODS
    ]


@private.put("/cards/{payment_method}", status_code=status.HTTP_204_NO_CONTENT)
def put_card(payment_method: PaymentMethod, data: schemas.CardIn, db: Db) -> None:
    if payment_method not in CARD_METHODS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Esta forma de pagamento não é um cartão."
        )
    db.merge(Card(payment_method=payment_method.value, **data.model_dump()))
    db.commit()


@private.put("/investments", status_code=status.HTTP_204_NO_CONTENT)
def put_investment_config(data: schemas.InvestmentConfigData, db: Db) -> None:
    db.merge(InvestmentConfig(id=1, **data.model_dump()))
    db.commit()


@private.put("/voucher/{month}", status_code=status.HTTP_204_NO_CONTENT)
def put_voucher_credit(month: schemas.Month, data: schemas.VoucherCreditIn, db: Db) -> None:
    db.merge(VoucherCreditRow(month=month, **data.model_dump()))
    db.commit()


@private.put("/limits/{category}", status_code=status.HTTP_204_NO_CONTENT)
def put_limit(category: Category, data: schemas.LimitIn, db: Db) -> None:
    if category not in EXPENSE_CATEGORIES:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Só categorias de gasto têm limite."
        )
    if data.amount is None:
        existing = db.get(CategoryLimit, category)
        if existing:
            db.delete(existing)
    else:
        db.merge(CategoryLimit(category=category, amount=data.amount))
    db.commit()


@private.get("/goals")
def get_goals(db: Db, month: schemas.Month | None = None) -> schemas.GoalsOut:
    """Goals with what had been saved by the end of the month, or in total without one."""
    saved = saved_by_category(repository.load_entries(db), repository.load_settled(db), month)
    goals = [
        schemas.GoalOut(
            category=goal.category,
            name=goal.name,
            target=goal.target,
            initial=goal.initial,
            saved=goal.initial + saved.pop(goal.category, ZERO),
        )
        for goal in load_goals(db).values()
    ]
    without_goal = sum(saved.values(), ZERO)
    return schemas.GoalsOut(
        goals=goals,
        without_goal=without_goal,
        total=sum((goal.saved for goal in goals), without_goal),
        completed=sum(goal.target is not None and goal.saved >= goal.target for goal in goals),
    )


def check_goal_name(db: Session, name: str, category: str | None = None) -> None:
    same_name = select(Goal.category).where(func.lower(Goal.name) == name.lower())
    if any(other != category for other in db.scalars(same_name)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma meta com este nome.")


@private.post("/goals", status_code=status.HTTP_201_CREATED)
def create_goal(data: schemas.GoalIn, db: Db) -> None:
    # One at a time, so that sending the same goal twice creates it once.
    db.execute(select(func.pg_advisory_xact_lock(GOALS_LOCK)))
    check_goal_name(db, data.name)
    category = goal_category(data.name, load_goals(db))
    db.add(Goal(category=category, **data.model_dump()))
    db.commit()


# The category is a path because the name of a goal may have a slash.
@private.put("/goals/{category:path}", status_code=status.HTTP_204_NO_CONTENT)
def put_goal(category: str, data: schemas.GoalIn, db: Db) -> None:
    db.execute(select(func.pg_advisory_xact_lock(GOALS_LOCK)))
    goal = find_goal(db, category)
    check_goal_name(db, data.name, category)
    for name, value in data.model_dump().items():
        setattr(goal, name, value)
    db.commit()


@private.delete("/goals/{category:path}", status_code=status.HTTP_204_NO_CONTENT)
def delete_goal(category: str, db: Db) -> None:
    """The savings stay, without a goal."""
    goal = find_goal(db, category)
    db.execute(
        update(Entry).where(Entry.category == category).values(category=Category.SAVED_NO_GOAL)
    )
    db.delete(goal)
    db.commit()


def find_goal(db: Session, category: str) -> Goal:
    goal = db.get(Goal, category, with_for_update=True)
    if goal is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Meta não encontrada.")
    return goal
