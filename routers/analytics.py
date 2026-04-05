from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database import get_db
from dependencies import require_analyst, require_viewer
from models.transaction import TransactionType
from models.user import User
from schemas.analytics import AnalyticsDashboard, CategoryBreakdown, MonthlyTotal, Summary
from schemas.transaction import TransactionRead
from services import analytics_service

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/summary", response_model=Summary)
def summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_viewer),
):
    """
    Return total income, total expenses, balance, and transaction count.
    Available to all roles.
    """
    return analytics_service.get_summary(db, current_user.id)


@router.get("/by-category", response_model=list[CategoryBreakdown])
def by_category(
    tx_type: TransactionType | None = Query(None, alias="type"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_analyst),
):
    """
    Breakdown of totals by category with percentage share.
    Analyst and Admin only. Optionally filter by transaction type.
    """
    return analytics_service.get_by_category(db, current_user.id, tx_type)


@router.get("/monthly", response_model=list[MonthlyTotal])
def monthly(
    year: int | None = Query(None, ge=2000, le=2100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_analyst),
):
    """
    Month-by-month income, expenses, and net totals.
    Analyst and Admin only. Optionally filter by year.
    """
    return analytics_service.get_monthly_totals(db, current_user.id, year)


@router.get("/recent", response_model=list[TransactionRead])
def recent(
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_viewer),
):
    """
    Return the N most recent transactions. Available to all roles.
    """
    return analytics_service.get_recent(db, current_user.id, limit)


@router.get("/dashboard", response_model=AnalyticsDashboard)
def dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_analyst),
):
    """
    Full dashboard: summary + categories + monthly + recent.
    Analyst and Admin only.
    """
    return analytics_service.get_dashboard(db, current_user.id)
