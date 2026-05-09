"""KPI 4-카드 그리드."""
from __future__ import annotations

import streamlit as st

from src.utils.formatting import format_currency


def render_kpi_cards(summary: dict) -> None:
    cols = st.columns(4)
    ret = summary["total_return_pct"]
    pl = summary["total_pl"]

    with cols[0]:
        st.metric("총 수익률 (세전)", f"{ret:+.2f}%")
    with cols[1]:
        st.metric("총 손익 (세전)", format_currency(pl))
    with cols[2]:
        st.metric("보유 종목", f"{summary['stock_count']}개")
    with cols[3]:
        if summary["stock_count"] > 0:
            st.metric(
                "수익 종목 비율",
                f"{summary['profitable_count']}/{summary['stock_count']} ({summary['profitable_ratio']:.0f}%)",
            )
