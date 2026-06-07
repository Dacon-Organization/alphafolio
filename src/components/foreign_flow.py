"""외인·기관 수급 위젯.

- KR 종목: 네이버 금융 모바일 API → 외국인·기관·개인 순매수 추이 차트 +
  외국인 보유율 (pykrx 가 KRX 로그인 요구로 막혀 네이버를 단일 진실원으로 채택)
- US 종목: yfinance → 기관/내부자 보유율 + short ratio
"""
from __future__ import annotations

import streamlit as st

_NAVER_FRGN_URL = "https://finance.naver.com/item/frgn.naver?code={code}"
_NAVER_STOCK_URL = "https://finance.naver.com/item/main.naver?code={code}"


@st.cache_data(ttl=600, show_spinner=False)
def _fetch_ownership(yf_ticker: str) -> dict:
    """yfinance에서 보유 구조 조회. 실패 시 빈 dict."""
    try:
        import yfinance as yf
        info = yf.Ticker(yf_ticker).info or {}
        return {
            "institutional": info.get("heldPercentInstitutions"),
            "insider": info.get("heldPercentInsiders"),
            "short_ratio": info.get("shortRatio"),
            "float_shares": info.get("floatShares"),
            "name": info.get("longName") or info.get("shortName", ""),
        }
    except Exception:
        return {}


def _render_ownership_cards(data: dict) -> None:
    """보유 구조 KPI 카드 3개."""
    institutional = data.get("institutional")
    insider = data.get("insider")
    short_ratio = data.get("short_ratio")

    cols = st.columns(3)
    cols[0].metric(
        "기관·외인 보유율",
        f"{institutional * 100:.1f}%" if institutional is not None else "N/A",
        help="기관투자자(외국인 포함) 보유 비율. 높을수록 기관 선호 종목.",
    )
    cols[1].metric(
        "내부자(임원) 보유율",
        f"{insider * 100:.1f}%" if insider is not None else "N/A",
        help="경영진·임원의 자사주 보유 비율. 높을수록 내부자 신뢰도 높음.",
    )
    cols[2].metric(
        "공매도 비율(일수)",
        f"{short_ratio:.1f}일" if short_ratio is not None else "N/A",
        help="현재 공매도 잔고를 하루 거래량으로 나눈 값. 높을수록 매도 압력.",
    )


def _render_kr_flow(ticker6: str, name: str) -> None:
    """KR 외인·기관·개인 순매수 추이 + 외국인 보유율 (네이버 실데이터)."""
    from src.utils import naver_finance as nf

    with st.spinner(f"{name} 투자자별 매매동향 조회 중…"):
        trend = nf.get_trend(ticker6)
        snap = nf.get_snapshot(ticker6)

    naver_url = _NAVER_FRGN_URL.format(code=ticker6)

    if trend is None or trend.empty:
        st.info(f"{name}의 매매동향 데이터를 불러올 수 없습니다.")
        st.markdown(f"→ [네이버 금융에서 외인 보유 현황 확인]({naver_url})")
        return

    # ── 상단 요약 카드 ───────────────────────────────────────────
    latest = trend.iloc[-1]
    fr = snap.get("foreign_rate") if snap else latest.get("foreign_ratio")
    cols = st.columns(3)
    cols[0].metric(
        "외국인 보유율",
        f"{fr:.2f}%" if isinstance(fr, (int, float)) else "N/A",
        help="전체 발행주식 중 외국인 보유 비율. 높을수록 외국인 선호 종목.",
    )
    cols[1].metric(
        "외국인 순매수 (최근일)",
        f"{latest['foreign_net']:+,.0f}주" if latest.get("foreign_net") is not None else "N/A",
        help="최근 거래일 외국인 순매수 수량(+매수/-매도).",
    )
    cols[2].metric(
        "기관 순매수 (최근일)",
        f"{latest['organ_net']:+,.0f}주" if latest.get("organ_net") is not None else "N/A",
        help="최근 거래일 기관 순매수 수량(+매수/-매도).",
    )

    # ── 순매수 추이 막대 차트 (외국인/기관/개인) ─────────────────
    import plotly.graph_objects as go

    fig = go.Figure()
    x = trend["date"]
    fig.add_trace(go.Bar(x=x, y=trend["foreign_net"], name="외국인", marker_color="#3865ff"))
    fig.add_trace(go.Bar(x=x, y=trend["organ_net"], name="기관", marker_color="#22C55E"))
    fig.add_trace(go.Bar(x=x, y=trend["individual_net"], name="개인", marker_color="#F59E0B"))
    fig.update_layout(
        barmode="group", height=320,
        margin=dict(l=10, r=10, t=30, b=10),
        title="투자자별 순매수 추이 (주)",
        legend=dict(orientation="h", y=1.12),
        yaxis_title="순매수 수량",
    )
    st.plotly_chart(fig, use_container_width=True)

    # ── 외국인 보유율 추이 라인 ──────────────────────────────────
    if trend["foreign_ratio"].notna().any():
        fig2 = go.Figure()
        fig2.add_trace(go.Scatter(
            x=x, y=trend["foreign_ratio"], mode="lines+markers",
            name="외국인 보유율", line=dict(color="#3865ff", width=2),
        ))
        fig2.update_layout(
            height=220, margin=dict(l=10, r=10, t=30, b=10),
            title="외국인 보유율 추이 (%)", yaxis_title="%",
        )
        st.plotly_chart(fig2, use_container_width=True)

    st.caption(
        f"출처: 네이버 금융 (최근 {len(trend)}거래일) · "
        f"[외인 보유 추이 상세 →]({naver_url})"
    )


@st.fragment
def render_foreign_flow(df) -> None:
    """외인·기관 수급 위젯 렌더.

    @st.fragment: 내부 종목 선택 변경 시 이 위젯만 부분 리런(네이버 수급 재조회) →
    홈 대시보드 전체 재계산을 피해 반응성을 높인다.
    """
    if df is None or df.empty:
        return
    if "ticker" not in df.columns or "market" not in df.columns:
        return

    tickers = df[["ticker", "name", "market"]].drop_duplicates()

    tab_kr, tab_us = st.tabs([
        f"🇰🇷 국내 종목 ({len(tickers[tickers['market']=='KR'])})",
        f"🇺🇸 미국 종목 ({len(tickers[tickers['market']=='US'])})",
    ])

    with tab_kr:
        kr = tickers[tickers["market"] == "KR"]
        if kr.empty:
            st.caption("국내 종목이 없습니다.")
        else:
            selected = st.selectbox(
                "종목 선택",
                options=kr["ticker"].tolist(),
                format_func=lambda t: f"{kr[kr['ticker']==t]['name'].iloc[0]} ({t})",
                key="fflow_kr_select",
                label_visibility="collapsed",
            )
            ticker6 = str(selected).zfill(6)
            name = kr[kr["ticker"] == selected]["name"].iloc[0]
            _render_kr_flow(ticker6, name)

    with tab_us:
        us = tickers[tickers["market"] == "US"]
        if us.empty:
            st.caption("미국 종목이 없습니다.")
        else:
            selected_us = st.selectbox(
                "종목 선택",
                options=us["ticker"].tolist(),
                format_func=lambda t: f"{us[us['ticker']==t]['name'].iloc[0]} ({t})",
                key="fflow_us_select",
                label_visibility="collapsed",
            )
            name_us = us[us["ticker"] == selected_us]["name"].iloc[0]

            with st.spinner(f"{name_us} 보유 구조 조회 중…"):
                data_us = _fetch_ownership(selected_us)

            if data_us:
                st.markdown(f"**{name_us}** 보유 구조 (출처: Yahoo Finance)")
                _render_ownership_cards(data_us)

                st.divider()
                yahoo_url = f"https://finance.yahoo.com/quote/{selected_us}/holders/"
                st.markdown(f"📊 [Yahoo Finance — 주주 구성 상세]({yahoo_url})")
            else:
                st.info(f"{name_us}의 보유 구조 데이터를 불러올 수 없습니다.")
                yahoo_url = f"https://finance.yahoo.com/quote/{selected_us}/holders/"
                st.markdown(f"→ [Yahoo Finance에서 확인]({yahoo_url})")
