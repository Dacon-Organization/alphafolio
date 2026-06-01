"""외인·기관 수급 위젯 — yfinance 기반.

- KR 종목: yfinance (.KS 접미사) → 기관/내부자 보유율 + 네이버 금융 링크
- US 종목: yfinance → 기관/내부자 보유율 + short ratio
"""
from __future__ import annotations

import streamlit as st

_NAVER_FRGN_URL = "https://finance.naver.com/item/frgn.nhn?code={code}"
_NAVER_STOCK_URL = "https://finance.naver.com/item/main.nhn?code={code}"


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


def render_foreign_flow(df) -> None:
    """외인·기관 수급 위젯 렌더."""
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
            yf_ticker = f"{ticker6}.KS"

            with st.spinner(f"{name} 보유 구조 조회 중…"):
                data = _fetch_ownership(yf_ticker)

            if data:
                st.markdown(f"**{name}** 보유 구조 (출처: Yahoo Finance)")
                _render_ownership_cards(data)

                st.divider()
                col_l, col_r = st.columns(2)
                with col_l:
                    naver_url = _NAVER_FRGN_URL.format(code=ticker6)
                    st.markdown(
                        f"📊 **[네이버 금융 — 외인 보유 추이]({naver_url})**\n\n"
                        "최근 외인 순매수/순매도 차트 및 보유율 변화를 실시간으로 확인할 수 있습니다."
                    )
                with col_r:
                    krx_url = f"https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201020201"
                    st.markdown(
                        f"🏛️ **[KRX 투자자별 매매동향]({krx_url})**\n\n"
                        "KRX 공식 데이터포털에서 외국인·기관별 일자별 매매동향을 확인하세요."
                    )
            else:
                st.info(f"{name}의 보유 구조 데이터를 불러올 수 없습니다.")
                naver_url = _NAVER_FRGN_URL.format(code=ticker6)
                st.markdown(f"→ [네이버 금융에서 외인 보유 현황 확인]({naver_url})")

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
