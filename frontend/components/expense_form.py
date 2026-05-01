"""Expense entry form.

Idempotency strategy
--------------------
A UUID is generated and stored in `st.session_state.pending_idempotency_key`
when the page loads. It is sent as the `Idempotency-Key` header on POST.

* Same key on retry (network timeout, user clicks again) -> backend returns
  the originally created expense, no duplicate row.
* The key is rotated only after a 2xx response, so a *failed* submission
  followed by a manual retry still re-uses the same key (safe).
"""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

import streamlit as st

from api_client import APIError, ExpenseAPIClient

CATEGORY_OPTIONS = [
    "Food",
    "Travel",
    "Bills",
    "Shopping",
    "Health",
    "Entertainment",
    "Other",
]


def _ensure_idempotency_key() -> str:
    if "pending_idempotency_key" not in st.session_state:
        st.session_state.pending_idempotency_key = str(uuid.uuid4())
    return st.session_state.pending_idempotency_key


def render_expense_form(client: ExpenseAPIClient) -> None:
    _ensure_idempotency_key()

    with st.form("expense_form", clear_on_submit=True, border=False):
        col1, col2 = st.columns(2)
        with col1:
            amount = st.number_input(
                "Amount (₹)",
                min_value=0.01,
                max_value=100_000_000.0,
                step=1.0,
                format="%.2f",
                help="Positive amount with up to 2 decimal places.",
            )
        with col2:
            category = st.selectbox("Category", CATEGORY_OPTIONS, index=0)

        description = st.text_input(
            "Description",
            max_chars=500,
            placeholder="What was this for?",
        )
        expense_date = st.date_input(
            "Date",
            value=date.today(),
            max_value=date.today(),
        )

        submitted = st.form_submit_button(
            "Add expense",
            type="primary",
            use_container_width=True,
        )

    if not submitted:
        return

    # Client-side validation (server still validates authoritatively).
    if amount <= 0:
        st.warning("Amount must be greater than zero.")
        return
    if not description.strip():
        st.warning("Description is required.")
        return

    payload = {
        # Send as a string to preserve exact decimal precision over JSON.
        "amount": f"{Decimal(str(amount)):.2f}",
        "category": category,
        "description": description.strip(),
        "date": expense_date.isoformat(),
    }
    idempotency_key = st.session_state.pending_idempotency_key

    try:
        with st.spinner("Saving…"):
            created = client.create_expense(payload, idempotency_key=idempotency_key)
    except APIError as e:
        st.error(f"Could not save: {e.message}")
        return
    except Exception:
        st.error(
            "Network error while saving. You can safely click 'Add expense' "
            "again — duplicate submissions are prevented."
        )
        return

    # Success: rotate the idempotency key so the next submission is a new op.
    st.session_state.pending_idempotency_key = str(uuid.uuid4())
    st.success(f"Saved expense for ₹{Decimal(str(created['amount'])):.2f}")
    st.rerun()
