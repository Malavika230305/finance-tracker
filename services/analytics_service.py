from __future__ import annotations

import calendar
from datetime import date

from sqlalchemy import extract, func
from sqlalchemy.orm import Session

from models.transaction import Transaction, TransactionType
from schemas.analytics import AnalyticsDashboard, CategoryBreakdown, MonthlyTotal, Summary
from schemas.transaction import TransactionRead


def get_summary(db: Session, user_id: int) -> Summary:
    results = (
        db.query(Transaction.type, func.sum(Transaction.amount), func.count(Transaction.id))
        .filter(Transaction.user_id == user_id)
        .group_by(Transaction.type)
        .all()
    )

    totals = {row[0]: (row[1] or 0.0, row[2]) for row in results}
    income_amt, income_count = totals.get(TransactionType.income, (0.0, 0))
    expense_amt, expense_count = totals.get(TransactionType.expense, (0.0, 0))

    return Summary(
        total_income=round(income_amt, 2),
        total_expenses=round(expense_amt, 2),
        balance=round(income_amt - expense_amt, 2),
        transaction_count=income_count + expense_count,
    )


def get_by_category(
    db: Session,
    user_id: int,
    tx_type: TransactionType | None = None,
) -> list[CategoryBreakdown]:
    query = db.query(
        Transaction.category,
        func.sum(Transaction.amount).label("total"),
        func.count(Transaction.id).label("count"),
    ).filter(Transaction.user_id == user_id)

    if tx_type:
        query = query.filter(Transaction.type == tx_type)

    rows = query.group_by(Transaction.category).order_by(func.sum(Transaction.amount).desc()).all()

    grand_total = sum(r.total for r in rows) or 1  # avoid div-by-zero
    return [
        CategoryBreakdown(
            category=r.category,
            total=round(r.total, 2),
            count=r.count,
            percentage=round((r.total / grand_total) * 100, 1),
        )
        for r in rows
    ]


def get_monthly_totals(
    db: Session,
    user_id: int,
    year: int | None = None,
) -> list[MonthlyTotal]:
    query = db.query(
        extract("year", Transaction.date).label("year"),
        extract("month", Transaction.date).label("month"),
        Transaction.type,
        func.sum(Transaction.amount).label("total"),
    ).filter(Transaction.user_id == user_id)

    if year:
        query = query.filter(extract("year", Transaction.date) == year)

    rows = query.group_by("year", "month", Transaction.type).order_by("year", "month").all()

    # Pivot income/expense into one row per month
    month_map: dict[tuple, dict] = {}
    for row in rows:
        key = (int(row.year), int(row.month))
        if key not in month_map:
            month_map[key] = {"income": 0.0, "expenses": 0.0}
        if row.type == TransactionType.income:
            month_map[key]["income"] = round(row.total, 2)
        else:
            month_map[key]["expenses"] = round(row.total, 2)

    return [
        MonthlyTotal(
            year=yr,
            month=mo,
            month_name=calendar.month_name[mo],
            income=vals["income"],
            expenses=vals["expenses"],
            net=round(vals["income"] - vals["expenses"], 2),
        )
        for (yr, mo), vals in sorted(month_map.items())
    ]


def get_recent(db: Session, user_id: int, limit: int = 10) -> list[TransactionRead]:
    txs = (
        db.query(Transaction)
        .filter(Transaction.user_id == user_id)
        .order_by(Transaction.date.desc(), Transaction.created_at.desc())
        .limit(limit)
        .all()
    )
    return [TransactionRead.model_validate(t) for t in txs]


def get_dashboard(db: Session, user_id: int) -> AnalyticsDashboard:
    return AnalyticsDashboard(
        summary=get_summary(db, user_id),
        by_category=get_by_category(db, user_id),
        monthly=get_monthly_totals(db, user_id),
        recent=get_recent(db, user_id, limit=5),
    )
