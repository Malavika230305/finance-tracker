from __future__ import annotations

"""
Seed the database with sample users and transactions.

Run with:  python seed.py

Creates:
  admin_user   / password123  (role: admin)
  analyst_user / password123  (role: analyst)
  viewer_user  / password123  (role: viewer)
"""

import random
from datetime import date, timedelta

from database import Base, SessionLocal, engine
from models.transaction import Transaction, TransactionType
from models.user import Role, User
from services.user_service import hash_password

CATEGORIES_INCOME = ["Salary", "Freelance", "Investment", "Bonus", "Gift"]
CATEGORIES_EXPENSE = [
    "Rent", "Groceries", "Utilities", "Transport",
    "Dining Out", "Entertainment", "Healthcare", "Shopping",
]


def random_date(days_back: int = 365) -> date:
    return date.today() - timedelta(days=random.randint(0, days_back))


def seed_users(db) -> list[User]:
    users = [
        User(username="admin_user",   email="admin@example.com",   hashed_password=hash_password("password123"), role=Role.admin),
        User(username="analyst_user", email="analyst@example.com", hashed_password=hash_password("password123"), role=Role.analyst),
        User(username="viewer_user",  email="viewer@example.com",  hashed_password=hash_password("password123"), role=Role.viewer),
    ]
    db.add_all(users)
    db.commit()
    for u in users:
        db.refresh(u)
    return users


def seed_transactions(db, users: list[User]) -> None:
    txs = []
    for user in users:
        # ~12 income entries
        for _ in range(12):
            txs.append(Transaction(
                amount=round(random.uniform(500, 5000), 2),
                type=TransactionType.income,
                category=random.choice(CATEGORIES_INCOME),
                date=random_date(),
                notes=random.choice([None, "Regular payment", "One-time", "Monthly transfer"]),
                user_id=user.id,
            ))
        # ~24 expense entries
        for _ in range(24):
            txs.append(Transaction(
                amount=round(random.uniform(10, 800), 2),
                type=TransactionType.expense,
                category=random.choice(CATEGORIES_EXPENSE),
                date=random_date(),
                notes=random.choice([None, "Recurring", "Unexpected", "Planned"]),
                user_id=user.id,
            ))
    db.add_all(txs)
    db.commit()


def main():
    print("Resetting database...")
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        print("Seeding users...")
        users = seed_users(db)
        print("Seeding transactions...")
        seed_transactions(db, users)
        print("\nDone! Seed credentials:")
        print("  admin_user   / password123  →  role: admin")
        print("  analyst_user / password123  →  role: analyst")
        print("  viewer_user  / password123  →  role: viewer")
    finally:
        db.close()


if __name__ == "__main__":
    main()
