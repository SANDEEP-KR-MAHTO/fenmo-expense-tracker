"""Business logic for expenses, decoupled from the HTTP layer.

Keeping the service layer separate makes the code testable without spinning
up FastAPI and enforces a clean read/write boundary.
"""
from __future__ import annotations

from decimal import Decimal
from typing import List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.expense import Expense
from app.schemas.expense import ExpenseCreate, SortOption

logger = get_logger(__name__)


class ExpenseService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        payload: ExpenseCreate,
        idempotency_key: Optional[str] = None,
    ) -> Tuple[Expense, bool]:
        """Create an expense, idempotently when a key is supplied.

        Returns
        -------
        (expense, created)
            `created` is False when the request was a replay of an earlier one.
        """
        if idempotency_key:
            existing = self._find_by_idempotency_key(idempotency_key)
            if existing is not None:
                logger.info(
                    "idempotent_replay",
                    extra={"idempotency_key": idempotency_key, "expense_id": existing.id},
                )
                return existing, False

        expense = Expense(
            amount=payload.amount,
            category=payload.category,
            description=payload.description,
            date=payload.date,
            idempotency_key=idempotency_key,
        )
        self.db.add(expense)
        try:
            self.db.commit()
        except IntegrityError:
            # A concurrent request inserted with the same idempotency_key.
            self.db.rollback()
            if idempotency_key:
                existing = self._find_by_idempotency_key(idempotency_key)
                if existing is not None:
                    logger.warning(
                        "idempotent_race_resolved",
                        extra={"idempotency_key": idempotency_key},
                    )
                    return existing, False
            raise
        self.db.refresh(expense)
        logger.info(
            "expense_created",
            extra={"expense_id": expense.id, "amount": str(expense.amount)},
        )
        return expense, True

    def list(
        self,
        category: Optional[str] = None,
        sort: SortOption = "date_desc",
    ) -> List[Expense]:
        stmt = select(Expense)
        if category:
            stmt = stmt.where(Expense.category == category.strip())
        if sort == "date_desc":
            stmt = stmt.order_by(Expense.date.desc(), Expense.created_at.desc())
        else:
            stmt = stmt.order_by(Expense.date.asc(), Expense.created_at.asc())
        return list(self.db.execute(stmt).scalars().all())

    @staticmethod
    def total(expenses: List[Expense]) -> Decimal:
        # Decimal sum, never float. start=Decimal('0.00') keeps scale.
        return sum((e.amount for e in expenses), Decimal("0.00"))

    # -- internal helpers -------------------------------------------------

    def _find_by_idempotency_key(self, key: str) -> Optional[Expense]:
        return self.db.execute(
            select(Expense).where(Expense.idempotency_key == key)
        ).scalar_one_or_none()
