"""Loads what the year page shows. The calculations are in app/domain/year.py."""

from datetime import date

from sqlalchemy.orm import Session

from app.domain.year import MonthAmount, YearOverview, year_overview
from app.persistence import repository
from app.persistence.models import Reimbursement
from app.web import schemas
from app.web.month import money_out


def year_out(db: Session, year: int, today: date) -> schemas.YearOverviewOut:
    overview: YearOverview = year_overview(
        repository.load_entries(db),
        repository.load_settled(db),
        repository.load_settled(db, Reimbursement),
        repository.load_voucher(db),
        year,
        today,
    )
    return schemas.YearOverviewOut(
        year=year,
        today=today,
        carried=overview.carried,
        received=overview.received,
        spent=overview.spent,
        fixed=overview.fixed,
        installments=overview.installments,
        single=overview.single,
        saved=overview.saved,
        balance=overview.balance,
        average=overview.average,
        installments_average=overview.installments_average,
        most_expensive=_amount(overview.most_expensive),
        cheapest=_amount(overview.cheapest),
        installment_share=overview.installment_share,
        receivable=overview.receivable,
        groups=[schemas.GroupOut.model_validate(group) for group in overview.groups],
        months=[
            schemas.YearMonthMoneyOut(
                **dict(money_out(month.money)), state=month.state, free=month.free
            )
            for month in overview.months
        ],
        categories=[schemas.YearCategoryOut.model_validate(c) for c in overview.categories],
        upcoming=[schemas.UpcomingMonthOut.model_validate(u) for u in overview.upcoming],
    )


def _amount(found: MonthAmount | None) -> schemas.MonthAmountOut | None:
    return found and schemas.MonthAmountOut(month=found.month, amount=found.amount)
