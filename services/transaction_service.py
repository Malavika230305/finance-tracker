from __future__ import annotations

import csv
import io
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import and_
from sqlalchemy.orm import Session

from models.transaction import Transaction, TransactionType
from schemas.transaction import PaginatedTransactions, TransactionCreate, TransactionRead, TransactionUpdate


def create_transaction(db: Session, data: TransactionCreate, user_id: int) -> Transaction:
    tx = Transaction(**data.model_dump(), user_id=user_id)
    db.add(tx)
    db.commit()
    db.refresh(tx)
    return tx


def get_transaction(db: Session, tx_id: int, user_id: int) -> Transaction:
    tx = db.query(Transaction).filter(
        Transaction.id == tx_id, Transaction.user_id == user_id
    ).first()
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    return tx


def list_transactions(
    db: Session,
    user_id: int,
    tx_type: TransactionType | None = None,
    category: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = 1,
    per_page: int = 20,
) -> PaginatedTransactions:
    query = db.query(Transaction).filter(Transaction.user_id == user_id)

    filters = []
    if tx_type:
        filters.append(Transaction.type == tx_type)
    if category:
        filters.append(Transaction.category.ilike(f"%{category}%"))
    if date_from:
        filters.append(Transaction.date >= date_from)
    if date_to:
        filters.append(Transaction.date <= date_to)
    if filters:
        query = query.filter(and_(*filters))

    total = query.count()
    pages = max(1, (total + per_page - 1) // per_page)
    offset = (page - 1) * per_page
    items = query.order_by(Transaction.date.desc()).offset(offset).limit(per_page).all()

    return PaginatedTransactions(
        total=total,
        page=page,
        per_page=per_page,
        pages=pages,
        items=[TransactionRead.model_validate(t) for t in items],
    )


def update_transaction(
    db: Session, tx_id: int, user_id: int, data: TransactionUpdate
) -> Transaction:
    tx = get_transaction(db, tx_id, user_id)
    update_data = data.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")
    for field, value in update_data.items():
        setattr(tx, field, value)
    db.commit()
    db.refresh(tx)
    return tx


def delete_transaction(db: Session, tx_id: int, user_id: int) -> None:
    tx = get_transaction(db, tx_id, user_id)
    db.delete(tx)
    db.commit()


def export_transactions_csv(db: Session, user_id: int) -> str:
    transactions = db.query(Transaction).filter(
        Transaction.user_id == user_id
    ).order_by(Transaction.date.desc()).all()

    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=["id", "date", "type", "category", "amount", "notes"],
    )
    writer.writeheader()
    for tx in transactions:
        writer.writerow({
            "id": tx.id,
            "date": tx.date.isoformat(),
            "type": tx.type.value,
            "category": tx.category,
            "amount": tx.amount,
            "notes": tx.notes or "",
        })
    return output.getvalue()
