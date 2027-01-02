"""Puts together everything the site shows about a month. The calculations are in app/domain."""

from collections.abc import Iterable, Mapping
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.bills import month_bills
from app.domain.enums import (
    EXPENSE_CATEGORIES,
    EXPENSE_KINDS,
    INCOME_KINDS,
    EntryKind,
    PaymentMethod,
)
from app.domain.insights import find_remarks, mood_of
from app.domain.invoices import Invoice, build_invoice, purchases_by_invoice
from app.domain.money import (
    MoneyMonth,
    counts_as_money,
    empty_month,
    is_salary,
    money_timeline,
    voucher_month,
)
from app.domain.months import add_months, due_date, first_day
from app.domain.schedule import (
    charge_date,
    counted_occurrence,
    counting_shift,
    installment_number,
    occurrence_date,
    occurrence_offset,
    occurrences_until,
)
from app.domain.summary import (
    ZERO,
    MonthSummary,
    Settled,
    invested_balance,
    saved_by_category,
    summarize_month,
    voucher_balance,
)
from app.persistence import repository
from app.persistence.models import (
    Card,
    CategoryLimit,
    Entry,
    Goal,
    Reimbursement,
    Settlement,
)
from app.web import schemas

# In the order of the page.
KINDS = (EntryKind.FIXED, EntryKind.INSTALLMENT, EntryKind.SINGLE)
MAX_EXAMPLES = 3
NEXT_MONTHS = 3

type Days = dict[tuple[UUID, date], date | None]


def month_out(db: Session, month: date, today: date) -> schemas.MonthOut:
    entries = repository.load_entries(db)
    settled = repository.load_confirmations(db, Settlement)
    reimbursed = repository.load_confirmations(db, Reimbursement)
    goals = repository.load_goals(db)
    cards = repository.load_cards(db)
    limits = {row.category: row.amount for row in db.scalars(select(CategoryLimit))}
    voucher = repository.load_voucher(db)
    initial_investment = repository.load_initial_investment(db)
    confirmed, refunded = set(settled), set(reimbursed)

    next_months = [add_months(month, number) for number in range(1, NEXT_MONTHS + 1)]
    timeline = money_timeline(entries, confirmed, next_months[-1], today)
    money = timeline.get(month) or empty_month(month, today)
    invoices = _invoices(entries, cards, repository.load_invoice_payments(db), month, today)
    counted = [
        (entry, scheduled)
        for entry in entries
        if (scheduled := counted_occurrence(entry, month)) is not None
    ]

    def movement(entry: Entry, scheduled: date) -> schemas.MovementOut:
        counted_in = add_months(scheduled, -counting_shift(entry))
        return schemas.MovementOut(
            **_occurrence(entry, scheduled, goals, confirmed, refunded),
            settle_month=scheduled,
            charged_on=charge_date(entry, counted_in),
        )

    summary = summarize_month(entries, confirmed, month, refunded)
    return schemas.MonthOut(
        summary=schemas.SummaryOut.model_validate(summary),
        occurrences=sorted(
            (
                schemas.OccurrenceOut(**_occurrence(entry, month, goals, confirmed, refunded))
                for entry in entries
                if occurrence_offset(entry, month) is not None
            ),
            key=lambda o: o.due_date,
        ),
        **_old_totals(summary, limits),
        voucher=voucher and voucher_balance(*voucher, entries, confirmed, month),
        saved=sum(
            (goal.initial for goal in goals.values()),
            sum(saved_by_category(entries, confirmed, month).values(), ZERO),
        ),
        invested=invested_balance(entries, confirmed, initial_investment, month),
        initial_investment=initial_investment,
        today=today,
        money=_money(money),
        salaries=_salaries(counted, month, today),
        movements=sorted(
            (movement(entry, scheduled) for entry, scheduled in counted),
            key=lambda m: m.charged_on or m.due_date,
        ),
        spending=_spending(money, limits),
        kinds=_kinds(entry for entry, _ in counted if counts_as_money(entry, confirmed)),
        invoices=[
            schemas.InvoiceOut(
                **{
                    name: getattr(invoice, name)
                    for name in schemas.InvoiceOut.model_fields
                    if name != "entries"
                },
                entries=sorted(
                    (movement(entry, month) for entry in invoice.entries),
                    key=lambda m: m.charged_on or m.due_date,
                ),
            )
            for invoice in invoices
            if invoice.month == month
        ],
        vale=voucher and voucher_month(*voucher, entries, month, today),
        upcoming_installments=[
            schemas.MonthAmountOut(
                month=later, amount=timeline[later].installments if later in timeline else ZERO
            )
            for later in next_months
        ],
        receivables=_receivables(entries, reimbursed, month),
        bills=[
            schemas.BillOut.model_validate(bill)
            for bill in month_bills(
                entries,
                settled,
                invoices,
                {card.payment_method: card.name for card in cards},
                month,
                today,
            )
        ],
        remarks=[
            schemas.RemarkOut.model_validate(remark)
            for remark in find_remarks(month, timeline, limits, today)
        ],
    )


def _occurrence(
    entry: Entry, month: date, goals: Mapping[str, Goal], settled: Settled, reimbursed: Settled
) -> dict[str, object]:
    return {
        "entry_id": entry.id,
        "kind": entry.kind,
        "description": entry.description,
        "category": goals[entry.category].name if entry.category in goals else entry.category,
        "payment_method": entry.payment_method,
        "amount": entry.amount,
        "due_date": due_date(month, entry.day),
        "occurred_on": occurrence_date(entry, month),
        "installment": installment_number(entry, month),
        "total_months": entry.total_months,
        "person": entry.person,
        "settled": (entry.id, month) in settled,
        "reimbursed": (entry.id, month) in reimbursed,
        "created_at": entry.created_at,
    }


def _old_totals(summary: MonthSummary, limits: Mapping[str, Decimal]) -> dict[str, list]:
    """Only for the site from before the redesign."""
    categories = [
        schemas.CategoryTotal(
            category=c, spent=summary.by_category.get(c, ZERO), limit=limits.get(c)
        )
        for c in EXPENSE_CATEGORIES
    ]
    payments = [
        schemas.PaymentTotal(
            payment_method=method,
            count=use.count,
            spent=use.spent,
            third_party=use.third_party,
            total=use.total,
        )
        for method, use in summary.by_payment.items()
    ]
    return {
        "categories": sorted(categories, key=lambda c: c.spent, reverse=True),
        "payments": sorted(payments, key=lambda p: p.total, reverse=True),
        "people": [
            schemas.PersonTotal(
                person=person, count=debt.count, total=debt.total, pending=debt.pending
            )
            for person, debt in sorted(summary.by_person.items())
        ],
    }


def _money(money: MoneyMonth) -> schemas.MoneyOut:
    values = {
        name: getattr(money, name) for name in schemas.MoneyOut.model_fields if name != "mood"
    }
    return schemas.MoneyOut(**values, mood=mood_of(money))


def _salaries(
    counted: Iterable[tuple[Entry, date]], month: date, today: date
) -> list[schemas.SalaryOut]:
    salaries = []
    for entry, scheduled in counted:
        if entry.kind in INCOME_KINDS and is_salary(entry):
            day = occurrence_date(entry, scheduled) or due_date(month, entry.day)
            salaries.append(
                schemas.SalaryOut(
                    entry_id=entry.id,
                    description=entry.description,
                    amount=entry.amount,
                    due_date=day,
                    received=day <= today,
                )
            )
    return sorted(salaries, key=lambda s: s.due_date)


def _spending(money: MoneyMonth, limits: Mapping[str, Decimal]) -> list[schemas.SpendingOut]:
    spending = []
    for category in EXPENSE_CATEGORIES:
        spent, limit = money.by_category.get(category, ZERO), limits.get(category)
        remaining = None if limit is None else limit - spent
        spending.append(
            schemas.SpendingOut(category=category, spent=spent, limit=limit, remaining=remaining)
        )
    return sorted(spending, key=lambda s: s.spent, reverse=True)


def _kinds(counted: Iterable[Entry]) -> list[schemas.KindTotalOut]:
    by_kind: dict[EntryKind, list[Entry]] = {kind: [] for kind in KINDS}
    for entry in counted:
        if entry.kind in by_kind:
            by_kind[entry.kind].append(entry)
    result = []
    for kind, entries in by_kind.items():
        largest = sorted(entries, key=lambda entry: entry.amount, reverse=True)
        names = dict.fromkeys(entry.description for entry in largest)
        result.append(
            schemas.KindTotalOut(
                kind=kind,
                total=sum((entry.amount for entry in entries), ZERO),
                count=len(entries),
                examples=list(names)[:MAX_EXAMPLES],
            )
        )
    return result


def _invoices(
    entries: Iterable[Entry],
    cards: Iterable[Card],
    payments: Mapping[tuple[str, date], date],
    month: date,
    today: date,
) -> list[Invoice]:
    """Up to the month. An invoice without purchases is there only in it, for active cards."""
    purchases = purchases_by_invoice(entries, month)
    dates = {}
    for card in cards:
        dates[card.payment_method] = card.dates
        if card.inactive_since is None:
            purchases.setdefault((card.payment_method, month), [])
    return [
        build_invoice(card, dates.get(card), due, bought, payments.get((card, due)), today)
        for (card, due), bought in sorted(purchases.items(), key=lambda item: item[0])
    ]


def _receivables(
    entries: Iterable[Entry], reimbursed: Days, month: date
) -> list[schemas.ReceivableOut]:
    """What is still to come, of purchases counted up to the month, and what came during it."""
    lent = {entry.id: entry for entry in entries if entry.person and entry.kind in EXPENSE_KINDS}
    pending = [
        (entry, scheduled)
        for entry in lent.values()
        for scheduled in occurrences_until(entry, add_months(month, counting_shift(entry)))
        if (entry.id, scheduled) not in reimbursed
    ]
    received = []
    for (entry_id, scheduled), day in reimbursed.items():
        if entry := lent.get(entry_id):
            # On an unknown day, it stays in the month of the purchase.
            counted_in = add_months(scheduled, -counting_shift(entry))
            if (first_day(day) if day else counted_in) == month:
                received.append((entry, scheduled))

    return [
        schemas.ReceivableOut(
            entry_id=entry.id,
            settle_month=scheduled,
            person=entry.person,
            description=entry.description,
            payment_method=entry.payment_method or PaymentMethod.OTHER,
            amount=entry.amount,
            received=(entry.id, scheduled) in reimbursed,
            received_on=reimbursed.get((entry.id, scheduled)),
        )
        for group in (pending, received)
        for entry, scheduled in sorted(group, key=lambda item: (item[1], item[0].description))
    ]
