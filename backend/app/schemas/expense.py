"""Pydantic request/response schemas for the Expense API.

Validation rules enforced here:
- amount: positive, max 2 decimal places, capped at 10 crore.
- category / description: trimmed, non-blank, length-bounded.
- date: not in the future.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import List, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

CATEGORY_MAX_LENGTH = 50
DESCRIPTION_MAX_LENGTH = 500
AMOUNT_MAX = Decimal("100000000.00")  # 10 crore — sane upper bound

SortOption = Literal["date_desc", "date_asc"]


class ExpenseCreate(BaseModel):
    amount: Decimal = Field(..., gt=Decimal("0"), le=AMOUNT_MAX)
    category: str = Field(..., min_length=1, max_length=CATEGORY_MAX_LENGTH)
    description: str = Field(..., min_length=1, max_length=DESCRIPTION_MAX_LENGTH)
    date: date

    @field_validator("amount")
    @classmethod
    def enforce_two_decimals(cls, v: Decimal) -> Decimal:
        # Reject values like 1.234 instead of silently rounding.
        if v.as_tuple().exponent < -2:
            raise ValueError("amount must have at most 2 decimal places")
        return v.quantize(Decimal("0.01"))

    @field_validator("category")
    @classmethod
    def trim_category(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("category cannot be blank")
        return cleaned

    @field_validator("description")
    @classmethod
    def trim_description(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("description cannot be blank")
        return cleaned

    @field_validator("date")
    @classmethod
    def date_not_future(cls, v: date) -> date:
        if v > date.today():
            raise ValueError("date cannot be in the future")
        return v


class ExpenseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    amount: Decimal
    category: str
    description: str
    date: date
    created_at: datetime


class ExpenseList(BaseModel):
    items: List[ExpenseRead]
    total: Decimal
    count: int
