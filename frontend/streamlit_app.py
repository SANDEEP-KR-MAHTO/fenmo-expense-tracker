"""Streamlit entrypoint for the Expense Tracker.

Reads the backend URL from st.secrets (Streamlit Cloud) or the BACKEND_API_URL
env var (local dev). The page is intentionally simple — the production-grade
work lives in the API and in how this UI handles retries, refreshes, and
duplicate submissions.
"""
from __future__ import annotations

import logging
import os
from decimal import Decimal

import streamlit as st

from api_client import APIError, ExpenseAPIClient
from components.expense_form import render_expense_form
from components.expense_table import render_expense_table
from components.summary import render_summary

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s :: %(message)s",
)
logger = logging.getLogger(__name__)


def get_backend_url() -> str:
    # st.secrets raises an exception if no secrets file is present locally.
    try:
        return st.secrets["BACKEND_API_URL"]
    except Exception:
        return os.environ.get("BACKEND_API_URL", "http://localhost:8000")


@st.cache_resource
def get_client() -> ExpenseAPIClient:
    return ExpenseAPIClient(get_backend_url())


def main() -> None:
    st.set_page_config(
        page_title="Expense Tracker",
        page_icon="₹",
        layout="centered",
    )
    st.title("Expense Tracker")
    st.caption("Record and review your personal expenses.")

    client = get_client()

    if not client.health():
        st.warning(
            "The backend isn't responding yet. Free-tier hosts can take "
            "~30 seconds to wake up — try again in a moment."
        )

    with st.container(border=True):
        st.subheader("Add an expense")
        render_expense_form(client)

    st.divider()

    st.subheader("Your expenses")
    f1, f2 = st.columns([2, 2])
    with f1:
        category_filter = st.text_input(
            "Filter by category", value="", placeholder="e.g., Food"
        )
    with f2:
        sort_label = st.selectbox("Sort", ["Newest first", "Oldest first"], index=0)
    sort = "date_desc" if sort_label == "Newest first" else "date_asc"

    try:
        with st.spinner("Loading expenses…"):
            data = client.list_expenses(
                category=category_filter.strip() or None, sort=sort
            )
    except APIError as e:
        st.error(f"Failed to load expenses: {e.message}")
        return
    except Exception:
        logger.exception("unexpected_error_listing_expenses")
        st.error("Something went wrong loading expenses. Please retry.")
        return

    items = data.get("items", [])
    total = Decimal(str(data.get("total", "0")))

    render_expense_table(items)
    render_summary(items, total)


if __name__ == "__main__":
    main()
