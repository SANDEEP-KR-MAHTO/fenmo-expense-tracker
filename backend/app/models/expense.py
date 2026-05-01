"""SQLAlchemy ORM model for an Expense."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, Date, DateTime, Index, Numeric, String

from app.core.database import Base


def _new_uuid() -> str:
    return str(uuid.uuid4())


class Expense(Base):
    """An expense record.

    `amount` is stored as Numeric(12, 2) — never float — so currency arithmetic
    is exact. `idempotency_key` lets the API safely de-duplicate retries.
    """

    __tablename__ = "expenses"

    id = Column(String(36), primary_key=True, default=_new_uuid)
    amount = Column(Numeric(12, 2), nullable=False)
    category = Column(String(50), nullable=False, index=True)
    description = Column(String(500), nullable=False)
    date = Column(Date, nullable=False)
    idempotency_key = Column(String(100), unique=True, nullable=True, index=True)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        Index("ix_expenses_date", "date"),
        Index("ix_expenses_category_date", "category", "date"),
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Expense id={self.id} amount={self.amount} category={self.category}>"
