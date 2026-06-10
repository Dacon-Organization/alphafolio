"""📔 매매일지 페이지 — 매매 근거 기록 & 분석.

핵심 차별화: 토스·삼성증권에 없는 '왜 샀는가/팔았는가' 기록
저장: session_state (무료·로컬)
분석: 근거·감정별 수익률 패턴 파악
"""
from __future__ import annotations

import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import streamlit as st

from src.components.sidebar import render_sidebar
from src.utils.colors import get_palette
from src.utils.theme import flat_html, inject_global_css

st.set_page_config(
    page_title="AlphaFolio — 매매일지",
    page_icon="📔",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_global_css()

# ─── 매매 근거 프리셋 ──────────────────────────────────────────────
REASON_TAGS = [
    "📊 재무분석 기반",
    "📈 기술적 분석",
    "📰 뉴스·공시",
    "💡 업황 전망",
    "🔄 리밸런싱",
    "💰 배당 목적",
    "🤔 직감",
    "😰 FOMO",
    "😨 공포 매도",
]

EMOTION_TAGS = [
    "🧠 냉정·분석적",
    "😊 자신감",
    "😰 불안",
    "🤑 욕심",
    "😱 공포",
    "😐 중립",
]

RESULT_TAGS = ["✅ 예상대로", "❌ 예상과 반대", "🔄 진행중", "📊 아직 판단 불가"]


# ─── session_state 초기화 (SQLite 자동 로드) ──────────────────────

def _init_journal() -> None:
    if "journal_entries" not in st.session_state:
        st.session_state.journal_entries = []
    # 앱(세션) 시작 시 로컬 DB 기록을 1회 자동 적재 — 사용자 입력 영속화
    if not st.session_state.get("journal_db_loaded"):
        from src.pipeline import journal_store
        db_entries = journal_store.fetch_all()
        if db_entries:
            st.session_state.journal_entries = db_entries + st.session_state.journal_entries
        st.session_state["journal_db_loaded"] = True


def _add_entry(entry: dict) -> None:
    st.session_state.journal_entries.append(entry)
    # 사용자 입력 기록은 로컬 SQLite 에도 저장 (다음 실행 시 자동 로드)
    from src.pipeline import journal_store
    journal_store.insert(entry)


def _get_df() -> pd.DataFrame:
    entries = st.session_state.get("journal_entries", [])
    if not entries:
        return pd.DataFrame()
    return pd.DataFrame(entries)


# ─── 분석 함수 ──────────────────────────────────────────────────────

def _render_stats(df: pd.DataFrame) -> None:
    """근거별·감정별 통계 (수익/손실 패턴)."""
    if df.empty or "return_pct" not in df.columns:
        st.info("매매 결과(수익률)가 기록된 항목이 없습니다.")
        return

    scored = df.dropna(subset=["return_pct"])
    if scored.empty:
        return

    st.markdown("#### 📊 근거별 수익률 패턴")
    st.caption("어떤 이유로 산 종목이 가장 수익이 높았는지 파악합니다.")

    if "reason_tag" in scored.columns:
        reason_stat = (
            scored.groupby("reason_tag")["return_pct"]
            .agg(["mean", "count"])
            .reset_index()
            .rename(columns={"reason_tag": "매매 근거", "mean": "평균 수익률(%)", "count": "건수"})
            .sort_values("평균 수익률(%)", ascending=False)
        )
        reason_stat["평균 수익률(%)"] = reason_stat["평균 수익률(%)"].round(1)

        import plotly.graph_objects as go
        pal = get_palette()
        _sem, _txt, _surf = pal["semantic"], pal["text"], pal["surface"]
        fig = go.Figure(go.Bar(
            x=reason_stat["매매 근거"],
            y=reason_stat["평균 수익률(%)"],
            marker_color=[_sem["up"] if v >= 0 else _sem["down"]
                          for v in reason_stat["평균 수익률(%)"]],
            text=[f"{v:+.1f}%" for v in reason_stat["평균 수익률(%)"]],
            textposition="outside",
        ))
        fig.update_layout(
            height=250,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color=_txt["primary"]),
            yaxis=dict(tickformat="+.1f", ticksuffix="%", gridcolor=_surf["overlay"]),
            xaxis=dict(gridcolor=_surf["overlay"]),
            margin=dict(l=0, r=0, t=10, b=0),
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    # 감정별 통계
    if "emotion_tag" in scored.columns:
        st.markdown("#### 🧠 감정 상태별 수익률")
        st.caption("어떤 심리 상태에서 매매했을 때 결과가 좋았는지 파악합니다.")
        emo_stat = (
            scored.groupby("emotion_tag")["return_pct"]
            .agg(["mean", "count"])
            .reset_index()
            .rename(columns={"emotion_tag": "감정 상태", "mean": "평균 수익률(%)", "count": "건수"})
            .sort_values("평균 수익률(%)", ascending=False)
        )
        emo_stat["평균 수익률(%)"] = emo_stat["평균 수익률(%)"].round(1)
        st.dataframe(
            emo_stat,
            use_container_width=True,
            hide_index=True,
            column_config={
                "평균 수익률(%)": st.column_config.NumberColumn(format="%+.1f%%"),
            },
        )

        # 핵심 인사이트
        best_emo = emo_stat.iloc[0]
        worst_emo = emo_stat.iloc[-1]
        if best_emo["평균 수익률(%)"] > 0:
            st.success(
                f"🎯 **{best_emo['감정 상태']}** 상태에서 매매 시 평균 "
                f"**{best_emo['평균 수익률(%)']:+.1f}%** — 가장 좋은 결과"
            )
        if worst_emo["평균 수익률(%)"] < 0 and worst_emo["감정 상태"] != best_emo["감정 상태"]:
            st.warning(
                f"⚠️ **{worst_emo['감정 상태']}** 상태에서 매매 시 평균 "
                f"**{worst_emo['평균 수익률(%)']:+.1f}%** — 주의 필요"
            )


# ─── 새 항목 폼 ───────────────────────────────────────────────────

def _render_new_entry_form() -> None:
    """새 매매 기록 입력 폼."""
    with st.expander("✏️ 새 매매 기록 추가", expanded=True):
        col1, col2, col3 = st.columns(3)
        with col1:
            trade_date = st.date_input("매매일", value=date.today(), key="jnl_date")
            side = st.radio("구분", ["매수", "매도"], horizontal=True, key="jnl_side")
        with col2:
            # 데이터에서 종목 자동완성
            ticker_options = []
            if st.session_state.get("df") is not None:
                df_loaded = st.session_state.df
                if "ticker" in df_loaded.columns and "name" in df_loaded.columns:
                    ticker_options = df_loaded[["ticker", "name"]].drop_duplicates().apply(
                        lambda r: f"{r['name']} ({r['ticker']})", axis=1
                    ).tolist()
            ticker_input = st.text_input(
                "종목명 (또는 티커)",
                placeholder="삼성전자, 005930, SPY…",
                key="jnl_ticker",
            )
            price = st.number_input("체결 단가 (원/달러)", min_value=0.0, step=100.0, key="jnl_price")
        with col3:
            qty = st.number_input("수량", min_value=0, step=1, key="jnl_qty")
            return_pct = st.number_input(
                "수익률 (%) — 매도 시 입력",
                value=0.0,
                step=0.1,
                key="jnl_ret",
                help="매도 시 실현 수익률 입력. 매수는 0으로 두세요.",
            )

        st.divider()

        col_tag1, col_tag2, col_tag3 = st.columns(3)
        with col_tag1:
            reason = st.selectbox("매매 근거", REASON_TAGS, key="jnl_reason")
        with col_tag2:
            emotion = st.selectbox("심리 상태", EMOTION_TAGS, key="jnl_emotion")
        with col_tag3:
            result = st.selectbox("결과", RESULT_TAGS, key="jnl_result")

        memo = st.text_area(
            "매매 근거 메모",
            placeholder="왜 이 시점에 매매했는가? 어떤 정보 / 분석을 근거로? 무엇을 놓쳤는가?",
            height=90,
            key="jnl_memo",
        )

        if st.button("💾 기록 저장", type="primary", use_container_width=True):
            if not ticker_input.strip():
                st.error("종목명을 입력해주세요.")
            else:
                _add_entry({
                    "date": str(trade_date),
                    "ticker": ticker_input.strip(),
                    "side": side,
                    "price": price,
                    "qty": qty,
                    "return_pct": return_pct if side == "매도" else None,
                    "reason_tag": reason,
                    "emotion_tag": emotion,
                    "result_tag": result,
                    "memo": memo.strip(),
                    "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                })
                st.success("✅ 기록이 저장됐습니다!")
                st.rerun()


# ─── 일지 목록 ───────────────────────────────────────────────────

def _render_entry_list(df: pd.DataFrame) -> None:
    """기록된 매매 일지 목록."""
    if df.empty:
        st.info(
            "아직 기록된 매매 일지가 없습니다.\n\n"
            "위의 폼으로 첫 번째 매매 기록을 추가해보세요! 📝"
        )
        return

    # 최신순 정렬
    df_sorted = df.sort_values("date", ascending=False).reset_index(drop=True)

    # 요약 KPI
    total = len(df_sorted)
    buy_count = (df_sorted["side"] == "매수").sum()
    sell_count = (df_sorted["side"] == "매도").sum()
    scored = df_sorted.dropna(subset=["return_pct"])
    avg_ret = scored["return_pct"].mean() if not scored.empty else None

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("총 기록 수", f"{total}건")
    c2.metric("매수", f"{buy_count}건")
    c3.metric("매도", f"{sell_count}건")
    if avg_ret is not None:
        c4.metric("평균 실현 수익률", f"{avg_ret:+.1f}%")
    else:
        c4.metric("평균 실현 수익률", "N/A", help="매도 기록에 수익률을 입력하면 자동 계산됩니다.")

    st.divider()

    # 카드 형태 렌더링 — 테마 팔레트 + flat_html(코드블록 노출 방지)
    pal = get_palette()
    _sem, _txt, _surf = pal["semantic"], pal["text"], pal["surface"]
    for _, row in df_sorted.iterrows():
        side_color = _sem["up"] if row["side"] == "매수" else _sem["down"]
        ret_val = row.get("return_pct")
        ret_html = ""
        if row["side"] == "매도" and pd.notna(ret_val):
            ret_color = _sem["up"] if ret_val >= 0 else _sem["down"]
            ret_html = f"· <span style='color:{ret_color}'>{ret_val:+.1f}%</span>"
        memo = str(row["memo"]).strip().replace("\n", "<br>") if row.get("memo") else ""
        memo_html = (
            f"<div style='margin-top:8px;font-size:0.88rem;color:{_txt['primary']}'>{memo}</div>"
            if memo else ""
        )
        st.markdown(
            flat_html(f"""
            <div style="border:1px solid {_surf['overlay']};border-radius:8px;
              padding:12px 16px;margin-bottom:8px;background:{_surf['elevated']}">
              <div style="display:flex;justify-content:space-between;align-items:center">
                <span style="font-weight:700;font-size:1rem;color:{_txt['primary']}">{row['ticker']}</span>
                <span style="background:{side_color};color:white;padding:2px 10px;
                  border-radius:12px;font-size:0.8rem;font-weight:600">{row['side']}</span>
              </div>
              <div style="color:{_txt['secondary']};font-size:0.82rem;margin-top:4px">
                {row['date']} · {row.get('reason_tag','')} · {row.get('emotion_tag','')} {ret_html}
              </div>
              {memo_html}
            </div>"""),
            unsafe_allow_html=True,
        )


# ─── 거래 성과 (실현손익) ──────────────────────────────────────────

def _render_trade_performance() -> None:
    """업로드/시드된 거래내역(session_state.trades) 기반 실현손익 분석.

    FIFO 매칭으로 청산 로트별 손익·승률·보유기간을 계산.
    """
    trades = st.session_state.get("trades")
    if trades is None or getattr(trades, "empty", True):
        st.info(
            "📈 거래 성과 분석을 위해 **거래내역(trade_date, side, ...)** 이 필요합니다.\n\n"
            "🏠 홈 → 샘플 → **🎬 데모 풀 시나리오**를 불러오면 36건 거래내역이 자동 적재됩니다."
        )
        return

    from src.pipeline import timeseries as ts
    from src.pipeline.visualizer import (
        holding_period_hist,
        realized_pl_timeline,
        win_loss_donut,
    )

    realized = ts.realized_trades(trades)
    if realized.empty:
        st.warning("청산(매수→매도)된 거래가 없어 실현손익을 계산할 수 없습니다.")
        return
    stats = ts.trade_stats(realized)

    st.markdown("### 📈 실현손익 분석")
    st.caption("매수·매도를 FIFO로 매칭해 청산된 로트별 손익을 계산합니다.")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("총 실현손익", f"{stats['total_pl']:,.0f}원")
    c2.metric("승률", f"{stats['win_rate']:.0f}%",
              delta=f"{stats['win_count']}승 {stats['loss_count']}패", delta_color="off")
    pf = stats["profit_factor"]
    c3.metric("손익비 (Profit Factor)", "∞" if pf == float("inf") else f"{pf:.2f}")
    c4.metric("평균 보유기간", f"{stats['avg_holding_days']:.0f}일")

    st.divider()
    colA, colB = st.columns([2, 1])
    with colA:
        st.caption("청산 시점별 실현손익 + 누적")
        fig = realized_pl_timeline(realized)
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    with colB:
        st.caption("승/패 비율")
        fig = win_loss_donut(stats)
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    cC, cD = st.columns(2)
    with cC:
        st.caption("보유기간 분포")
        fig = holding_period_hist(realized)
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    with cD:
        st.caption("종목별 실현손익 Top")
        by_tk = (
            realized.groupby("name", as_index=False)["pl"].sum()
            .sort_values("pl", ascending=False)
        )
        by_tk["pl"] = by_tk["pl"].round(0)
        st.dataframe(
            by_tk.rename(columns={"name": "종목", "pl": "실현손익(원)"}),
            use_container_width=True, hide_index=True,
            column_config={"실현손익(원)": st.column_config.NumberColumn(format="%,d")},
        )

    with st.expander("📋 청산 로트 상세", expanded=False):
        detail = realized.copy()
        detail["buy_date"] = pd.to_datetime(detail["buy_date"]).dt.strftime("%Y-%m-%d")
        detail["sell_date"] = pd.to_datetime(detail["sell_date"]).dt.strftime("%Y-%m-%d")
        detail = detail[["name", "buy_date", "sell_date", "quantity",
                         "buy_price", "sell_price", "pl", "pl_pct", "holding_days"]]
        detail.columns = ["종목", "매수일", "매도일", "수량", "매수가", "매도가",
                          "손익(원)", "손익률(%)", "보유일"]
        st.dataframe(detail, use_container_width=True, hide_index=True)


# ─── 메인 ─────────────────────────────────────────────────────────

def main() -> None:
    _init_journal()

    actions = render_sidebar(show_filters=False)
    if actions["reset"]:
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

    st.title("📔 매매일지")
    st.caption(
        "매매 근거와 심리 상태를 기록해 나만의 투자 패턴을 파악합니다. "
        "직접 입력한 기록은 로컬 DB(data/journal.db)에 저장되어 다음 실행 시 자동 복원됩니다."
    )

    tab_new, tab_list, tab_stats, tab_perf = st.tabs(
        ["✏️ 기록 추가", "📋 기록 목록", "📊 패턴 분석", "📈 거래 성과"]
    )

    journal_df = _get_df()

    with tab_new:
        _render_new_entry_form()
        if not journal_df.empty:
            st.divider()
            st.caption(f"💾 현재 {len(journal_df)}개 기록이 저장되어 있습니다.")

    with tab_list:
        _render_entry_list(journal_df)

    with tab_stats:
        st.markdown("### 📊 내 투자 패턴 분석")
        if len(journal_df) < 3:
            st.info(
                "📊 패턴 분석을 위해 **최소 3건** 이상의 매도 기록이 필요합니다.\n\n"
                "매도 기록 시 수익률을 함께 입력하면 근거별·감정별 수익률 패턴을 분석해드립니다."
            )
        else:
            _render_stats(journal_df)

    with tab_perf:
        _render_trade_performance()


if __name__ == "__main__":
    main()
else:
    main()
