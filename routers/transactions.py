from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from database import get_db
from dependencies import require_admin, require_viewer
from models.transaction import TransactionType
from models.user import User
from schemas.transaction import PaginatedTransactions, TransactionCreate, TransactionRead, TransactionUpdate
from services import transaction_service

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.post("/", response_model=TransactionRead, status_code=status.HTTP_201_CREATED)
def create(
    data: TransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Create a new transaction. Admin only."""
    return transaction_service.create_transaction(db, data, current_user.id)


@router.get("/", response_model=PaginatedTransactions)
def list_all(
    tx_type: TransactionType | None = Query(None, alias="type"),
    category: str | None = Query(None),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_viewer),
):
    """
    List transactions with optional filters.
    - Viewer/Analyst/Admin: can view their own transactions.
    - Filter by type, category (partial match), and date range.
    - Paginated — default 20 per page, max 100.
    """
    return transaction_service.list_transactions(
        db,
        user_id=current_user.id,
        tx_type=tx_type,
        category=category,
        date_from=date_from,
        date_to=date_to,
        page=page,
        per_page=per_page,
    )


@router.get("/export", response_class=Response)
def export_csv(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_viewer),
):
    """Export all transactions as a CSV file."""
    csv_data = transaction_service.export_transactions_csv(db, current_user.id)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=transactions.csv"},
    )


@router.get("/{tx_id}", response_model=TransactionRead)
def get_one(
    tx_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_viewer),
):
    """Get a single transaction by ID."""
    return transaction_service.get_transaction(db, tx_id, current_user.id)


@router.patch("/{tx_id}", response_model=TransactionRead)
def update(
    tx_id: int,
    data: TransactionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Update a transaction (partial). Admin only."""
    return transaction_service.update_transaction(db, tx_id, current_user.id, data)


@router.delete("/{tx_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete(
    tx_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Delete a transaction. Admin only."""
    transaction_service.delete_transaction(db, tx_id, current_user.id)
