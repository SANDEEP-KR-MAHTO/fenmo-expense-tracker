"""Total + per-category breakdown for the currently visible expenses."""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import List

import streamlit as st


def render_summary(items: List[dict], total: Decimal) -> None:
    col1, col2 = st.columns([1, 2])
    with col1:
        st.metric("Total", f"₹ {Decimal(total):,.2f}")
        st.caption(f"{len(items)} expense{'s' if len(items) != 1 else ''}")

    if not items:
        return

    by_category: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for item in items:
        by_category[item["category"]] += Decimal(str(item["amount"]))

    with col2:
        with st.expander("Breakdown by category", expanded=False):
            for cat, amt in sorted(by_category.items(), key=lambda kv: kv[1], reverse=True):
                st.write(f"**{cat}** — ₹ {amt:,.2f}")
