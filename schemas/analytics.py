from __future__ import annotations

from pydantic import BaseModel

from schemas.transaction import TransactionRead


class Summary(BaseModel):
    total_income: float
    total_expenses: float
    balance: float
    transaction_count: int


class CategoryBreakdown(BaseModel):
    category: str
    total: float
    count: int
    percentage: float


class MonthlyTotal(BaseModel):
    year: int
    month: int
    month_name: str
    income: float
    expenses: float
    net: float


class AnalyticsDashboard(BaseModel):
    summary: Summary
    by_category: list[CategoryBreakdown]
    monthly: list[MonthlyTotal]
    recent: list[TransactionRead]
