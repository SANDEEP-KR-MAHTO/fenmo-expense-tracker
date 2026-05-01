"""HTTP routes for the Expense resource."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Header, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.expense import (
    ExpenseCreate,
    ExpenseList,
    ExpenseRead,
    SortOption,
)
from app.services.expense_service import ExpenseService

router = APIRouter(prefix="/expenses", tags=["expenses"])


@router.post(
    "",
    response_model=ExpenseRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create an expense",
    responses={
        200: {"description": "Idempotent replay — existing expense returned."},
        201: {"description": "Expense created."},
        422: {"description": "Validation error."},
    },
)
def create_expense(
    payload: ExpenseCreate,
    response: Response,
    idempotency_key: Optional[str] = Header(
        default=None,
        alias="Idempotency-Key",
        max_length=100,
        description=(
            "Optional client-generated key. Sending the same key with the same "
            "request body returns the originally created expense instead of "
            "creating a duplicate. Use this to make submit-button retries safe."
        ),
    ),
    db: Session = Depends(get_db),
) -> ExpenseRead:
    service = ExpenseService(db)
    expense, created = service.create(payload, idempotency_key=idempotency_key)
    if not created:
        response.status_code = status.HTTP_200_OK
    return expense  # type: ignore[return-value]  # SQLAlchemy -> Pydantic via from_attributes


@router.get(
    "",
    response_model=ExpenseList,
    summary="List expenses",
)
def list_expenses(
    category: Optional[str] = Query(default=None, max_length=50, description="Filter by category."),
    sort: SortOption = Query(default="date_desc", description="Sort order."),
    db: Session = Depends(get_db),
) -> ExpenseList:
    service = ExpenseService(db)
    items = service.list(category=category, sort=sort)
    total = service.total(items)
    return ExpenseList(items=items, total=total, count=len(items))  # type: ignore[arg-type]
