"""뉴스 위젯 — 보유 종목 관련 뉴스 표시.

데이터 소스:
- US 종목: yfinance Ticker.news (빌드타임 캐시 data/news_us/)
- KR 종목: pykrx 미지원 → 네이버 금융 URL 링크 제공
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import streamlit as st

_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
_NEWS_US_DIR = _DATA_DIR / "news_us"


def _load_us_news(ticker: str) -> list[dict]:
    """캐시된 yfinance 뉴스 로드. 실패 시 빈 리스트."""
    path = _NEWS_US_DIR / f"{ticker}.json.gz"
    if not path.exists():
        return []
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            raw = json.load(f)
        if not isinstance(raw, list):
            return []
        result = []
        for item in raw:
            content = item.get("content") if "content" in item else item
            title = (content or {}).get("title", "")
            date = (content or {}).get("pubDate") or (content or {}).get("displayTime", "")
            link = (
                ((content or {}).get("canonicalUrl") or {}).get("url")
                if isinstance((content or {}).get("canonicalUrl"), dict)
                else item.get("link", "")
            )
            if title:
                result.append({"title": title, "date": str(date)[:10], "link": link})
        return result[:8]
    except Exception:
        return []


def _naver_finance_url(ticker: str) -> str:
    """네이버 금융 종목 뉴스 URL (KR 6자리 → 코드 기반)."""
    return f"https://finance.naver.com/item/news_news.nhn?code={ticker}"


def render_news_widget(df) -> None:
    """보유 종목 뉴스 위젯 렌더.

    Args:
        df: 분석 완료된 DataFrame (ticker, name, market 컬럼 필요)
    """
    if df is None or df.empty:
        return
    if "ticker" not in df.columns or "market" not in df.columns:
        return

    st.markdown("### 📰 보유 종목 뉴스")

    tickers = df[["ticker", "name", "market"]].drop_duplicates()

    # US 종목 선택 탭
    us_tickers = tickers[tickers["market"] == "US"]
    kr_tickers = tickers[tickers["market"] == "KR"]

    tab_us, tab_kr = st.tabs(
        [f"🇺🇸 미국 ETF ({len(us_tickers)})", f"🇰🇷 국내 종목 ({len(kr_tickers)})"]
    )

    with tab_us:
        if us_tickers.empty:
            st.caption("미국 종목이 없습니다.")
        else:
            selected_us = st.selectbox(
                "종목 선택",
                options=us_tickers["ticker"].tolist(),
                format_func=lambda t: f"{t} — {us_tickers[us_tickers['ticker']==t]['name'].iloc[0]}",
                key="news_us_select",
                label_visibility="collapsed",
            )
            news = _load_us_news(selected_us)
            if news:
                for item in news:
                    title = item.get("title", "")
                    date = item.get("date", "")
                    link = item.get("link", "")
                    if link:
                        st.markdown(
                            f"- [{title}]({link}) <span style='color:#888;font-size:0.82em'>{date}</span>",
                            unsafe_allow_html=True,
                        )
                    else:
                        st.markdown(
                            f"- {title} <span style='color:#888;font-size:0.82em'>{date}</span>",
                            unsafe_allow_html=True,
                        )
                st.caption("📌 뉴스는 빌드타임 캐시 기준입니다. 최신 뉴스는 Yahoo Finance에서 확인하세요.")
            else:
                ticker_name = us_tickers[us_tickers["ticker"]==selected_us]["name"].iloc[0]
                st.info(f"{ticker_name}의 뉴스 캐시가 없습니다.")
                st.markdown(
                    f"[Yahoo Finance에서 확인 →](https://finance.yahoo.com/quote/{selected_us}/news/)",
                )

    with tab_kr:
        if kr_tickers.empty:
            st.caption("국내 종목이 없습니다.")
        else:
            st.caption(
                "국내 뉴스는 네이버 금융 실시간 기사로 연결됩니다. "
                "아래 종목을 클릭하면 해당 종목 뉴스 페이지가 열립니다."
            )
            for _, row in kr_tickers.iterrows():
                ticker = str(row["ticker"]).zfill(6)
                name = row["name"]
                url = _naver_finance_url(ticker)
                st.markdown(
                    f"- **[{name}]({url})** `{ticker}` — [네이버 금융 뉴스 →]({url})",
                )
            st.caption("📌 클릭 시 네이버 금융의 해당 종목 뉴스 페이지로 이동합니다.")
