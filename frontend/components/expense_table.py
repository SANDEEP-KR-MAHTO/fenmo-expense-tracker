"""Render the expense list as a sortable, formatted table."""
from __future__ import annotations

from decimal import Decimal
from typing import List

import pandas as pd
import streamlit as st


def render_expense_table(items: List[dict]) -> None:
    if not items:
        st.info("No expenses yet. Add one above to get started.")
        return

    df = pd.DataFrame(
        [
            {
                "Date": item["date"],
                "Category": item["category"],
                "Description": item["description"],
                "Amount (₹)": float(Decimal(str(item["amount"]))),
            }
            for item in items
        ]
    )

    st.dataframe(
        df,
        hide_index=True,
        use_container_width=True,
        column_config={
            "Date": st.column_config.DateColumn(format="DD MMM YYYY"),
            "Amount (₹)": st.column_config.NumberColumn(format="₹ %.2f"),
            "Description": st.column_config.TextColumn(width="large"),
        },
    )
