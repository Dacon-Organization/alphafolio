"""📋 종목 상세 페이지.

Spec: docs/phase4_dashboard_design.md#3.5 종목상세
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import streamlit as st

from src.components.sidebar import apply_filters, render_sidebar
from src.components import stock_detail_panel
from src.pipeline.analyzer import analyze_basic
from src.utils.theme import inject_global_css

st.set_page_config(
    page_title="AlphaFolio — 종목 상세",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_global_css()


SORT_OPTIONS = {
    "평가금액 ↓": ("valuation", False),
    "수익률 ↓": ("return_rate", False),
    "수익률 ↑": ("return_rate", True),
    "비중 ↓": ("weight_pct", False),
    "종목명 (가나다)": ("name", True),
}


def _page_guard() -> pd.DataFrame:
    if st.session_state.get("df") is None:
        st.warning("먼저 🏠 홈에서 데이터를 업로드해 주세요.")
        st.page_link("home.py", label="홈으로 이동", icon="🏠")
        st.stop()
    return st.session_state.df


def _table_summary(df: pd.DataFrame) -> None:
    """전체/수익/손실 요약 + 최고/최저 종목."""
    total = len(df)
    if "return_rate" in df.columns:
        rr = df["return_rate"]
        prof = int((rr > 0).sum())
        loss = int((rr < 0).sum())
        neutral = int((rr == 0).sum())
    else:
        prof = loss = neutral = 0

    # Q9 fix: KPI value 자리에는 숫자만. label = 의미, value = 비율(%), delta = 보조
    c1, c2, c3 = st.columns(3)
    win_ratio = (prof / total * 100) if total else 0
    c1.metric(
        "수익 종목 비율",
        f"{win_ratio:.0f}%",
        delta=f"{prof}/{total} 종목 (손실 {loss} · 보합 {neutral})",
        delta_color="off",
    )

    if "return_rate" in df.columns and df["return_rate"].notna().any():
        best_idx = df["return_rate"].idxmax()
        worst_idx = df["return_rate"].idxmin()
        best_name = str(df.loc[best_idx].get("name", "-"))
        worst_name = str(df.loc[worst_idx].get("name", "-"))
        c2.metric(
            "최고 수익률",
            f"+{df.loc[best_idx, 'return_rate']:.2f}%",
            delta=best_name,
            delta_color="off",
        )
        c3.metric(
            "최대 손실률",
            f"{df.loc[worst_idx, 'return_rate']:.2f}%",
            delta=worst_name,
            delta_color="off",
        )
    else:
        c2.metric("최고 수익률", "N/A")
        c3.metric("최대 손실률", "N/A")


def _build_display_table(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """표시용 테이블 + column_config 생성."""
    cols_map = [
        ("name", "종목명"),
        ("ticker", "티커"),
        ("market", "시장"),
        ("sector", "섹터"),
        ("quantity", "수량"),
        ("avg_price", "매수가"),
        ("current_price", "현재가"),
        ("return_rate", "수익률(%)"),
        ("valuation", "평가금액"),
        ("weight_pct", "비중(%)"),
    ]
    keep = [(src, label) for src, label in cols_map if src in df.columns]
    out = df[[src for src, _ in keep]].copy()
    out.columns = [label for _, label in keep]

    col_cfg: dict = {}
    if "수익률(%)" in out.columns:
        col_cfg["수익률(%)"] = st.column_config.NumberColumn(
            "수익률(%)", format="%+.2f%%",
            help="한국 관습: 양수=빨강, 음수=파랑 (테이블 자체 색상은 Streamlit 제약)",
        )
    if "평가금액" in out.columns:
        col_cfg["평가금액"] = st.column_config.NumberColumn(
            "평가금액", format="₩%.0f",
            help="원화 환산 금액 (USD 자산은 1,350원/달러 고정 환율 적용)",
        )
    if "비중(%)" in out.columns:
        col_cfg["비중(%)"] = st.column_config.ProgressColumn(
            "비중(%)", min_value=0.0, max_value=100.0, format="%.1f%%"
        )
    if "수량" in out.columns:
        col_cfg["수량"] = st.column_config.NumberColumn("수량", format="%.0f")
    if "매수가" in out.columns:
        col_cfg["매수가"] = st.column_config.NumberColumn(
            "매수가", format="%.0f", help="종목 통화 기준 (KR=원, US=달러)",
        )
    if "현재가" in out.columns:
        col_cfg["현재가"] = st.column_config.NumberColumn(
            "현재가", format="%.0f", help="종목 통화 기준 (KR=원, US=달러)",
        )

    return out, col_cfg


def main() -> None:
    actions = render_sidebar(show_filters=True)

    if actions["reset"]:
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

    df_raw = _page_guard()
    df = analyze_basic(df_raw)
    df_filtered = apply_filters(df)

    if df_filtered.empty:
        st.warning("선택한 필터 조건에 맞는 종목이 없습니다.")
        if st.button("🔄 필터 초기화", use_container_width=True):
            for k in ("filter_markets", "filter_sectors", "filter_return_range"):
                st.session_state.pop(k, None)
            st.rerun()
        return

    st.title("📋 종목 상세")
    st.caption("보유 종목의 상세 정보를 검색·정렬하여 확인합니다.")

    # ─── 검색/정렬 바 ────────────────────────────────────────────
    col_l, col_r = st.columns([3, 1])
    with col_l:
        search = (
            st.text_input(
                "🔍 종목 검색",
                placeholder="🔍  종목명 또는 티커",
                label_visibility="collapsed",
            )
            if len(df_filtered) >= 10
            else ""
        )
    with col_r:
        sort_label = st.selectbox(
            "정렬", list(SORT_OPTIONS.keys()), label_visibility="visible",
        )

    work = df_filtered.copy()
    if search:
        s = search.strip().lower()
        mask = pd.Series(False, index=work.index)
        if "name" in work.columns:
            mask |= work["name"].astype(str).str.lower().str.contains(s, na=False)
        if "ticker" in work.columns:
            mask |= work["ticker"].astype(str).str.lower().str.contains(s, na=False)
        work = work[mask]
        if work.empty:
            st.info(f"'{search}' 검색 결과가 없습니다.")
            return

    sort_col, ascending = SORT_OPTIONS[sort_label]
    if sort_col in work.columns:
        work = work.sort_values(sort_col, ascending=ascending, na_position="last")

    # ─── 요약 통계 ───────────────────────────────────────────────
    _table_summary(work)
    st.divider()

    # ─── 50개 초과 안내 ──────────────────────────────────────────
    if len(work) > 50 and not search:
        st.caption(
            f"💡 종목이 {len(work)}개로 많습니다. 위 검색창 또는 사이드바 필터를 활용해 주세요."
        )

    # ─── 평가금액 0원 종목 분리 ──────────────────────────────────
    zero_mask = work["valuation"].fillna(0) == 0 if "valuation" in work.columns else None
    zero_df = work[zero_mask] if zero_mask is not None and zero_mask.any() else pd.DataFrame()
    main_df = work[~zero_mask] if zero_mask is not None and zero_mask.any() else work

    # ─── 종목 테이블 ─────────────────────────────────────────────
    if main_df.empty:
        st.info("표시할 종목이 없습니다.")
    else:
        table, col_cfg = _build_display_table(main_df)
        st.dataframe(
            table,
            use_container_width=True,
            hide_index=True,
            height=500,
            column_config=col_cfg,
        )
        st.caption(f"총 {len(main_df)}종목 표시 중")

    # ─── 평가금액 0원 종목 expander ──────────────────────────────
    if not zero_df.empty:
        with st.expander(f"📭 평가금액 0원 종목 ({len(zero_df)}개)", expanded=False):
            zt, zcfg = _build_display_table(zero_df)
            st.dataframe(zt, use_container_width=True, hide_index=True, column_config=zcfg)

    # ─── 종목 상세 패널 (Spec-3) ──────────────────────────────────
    st.divider()
    st.subheader("🔍 종목 상세 패널")
    if "ticker" not in work.columns or work.empty:
        st.caption("종목 정보가 없습니다.")
        return

    _render_detail_section(work)


@st.fragment
def _render_detail_section(work: pd.DataFrame) -> None:
    """종목 선택 + 상세 패널 — 부분 리런 격리.

    @st.fragment: 종목 selectbox 변경 시 이 섹션만 다시 그린다. 상세 패널은
    재무·공시·캔들을 네트워크로 조회하므로, 페이지 전체(테이블·요약 재계산)를
    리런하지 않아 종목 전환 체감 속도가 크게 개선된다.
    """
    # 표시명: "종목명 (티커)" 형식
    options = work.apply(
        lambda r: f"{r.get('name', '')} ({r.get('ticker', '')})", axis=1
    ).tolist()
    name_to_row = {opt: idx for opt, idx in zip(options, work.index)}
    default_idx = 0
    selected_label = st.selectbox(
        "분석할 종목을 선택하세요",
        options=options,
        index=default_idx,
        key="spec3_selected_label",
    )
    sel_row = work.loc[name_to_row[selected_label]]
    sel_ticker = str(sel_row.get("ticker", ""))
    sel_market = str(sel_row.get("market", "KR"))
    sel_name = str(sel_row.get("name", sel_ticker))
    sel_price = sel_row.get("current_price")
    try:
        sel_price = float(sel_price) if pd.notna(sel_price) else None
    except Exception:
        sel_price = None

    stock_detail_panel.render(
        ticker=sel_ticker, market=sel_market, name=sel_name, current_price=sel_price,
    )


if __name__ == "__main__":
    main()
else:
    main()
