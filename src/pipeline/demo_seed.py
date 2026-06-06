"""데모 풀 시나리오 시드 로더 (A1).

샘플 시계열·배당·거래·매매일지를 한 번에 session_state 로 적재해
'성과분석/리스크/매매일지/리포트' 페이지의 시간축 분석을 모두 활성화한다.

session_state 키 규약 (앱 전역 공유):
- df              : 보유 현황(분석 진입점, 기존 규약)
- prices_long     : date,ticker,name,close (벤치마크 포함)
- trades          : trade_date,ticker,name,side,quantity,price,fee
- dividends       : pay_date,ticker,name,market,currency,dps,quantity,amount
- journal_entries : 매매일지 dict 리스트 (6_매매일지 페이지 규약)
- demo_seed_loaded: 중복 적재 방지 플래그
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"

# (session_key, 파일명) — 보유 현황(df)은 별도 파싱 경로를 타므로 제외
_TS_FILES = {
    "prices_long": "sample_prices.csv",
    "trades": "sample_trades.csv",
    "dividends": "sample_dividends.csv",
}


def _read_csv(name: str) -> pd.DataFrame | None:
    path = DATA_DIR / name
    if not path.exists():
        return None
    return pd.read_csv(path, comment="#")


def load_timeseries_into_session() -> dict[str, bool]:
    """시계열·배당·거래 데이터를 session_state 에 적재. 적재 결과 맵 반환."""
    result: dict[str, bool] = {}
    for key, fname in _TS_FILES.items():
        df = _read_csv(fname)
        if df is not None and not df.empty:
            st.session_state[key] = df
            result[key] = True
        else:
            result[key] = False
    return result


def load_journal_seed() -> int:
    """매매일지 시드를 session_state.journal_entries 로 적재. 적재 건수 반환."""
    df = _read_csv("sample_journal.csv")
    if df is None or df.empty:
        return 0
    entries = []
    for _, r in df.iterrows():
        ret = r.get("return_pct")
        entries.append({
            "date": str(r["date"]),
            "ticker": str(r["ticker"]),
            "side": str(r["side"]),
            "price": float(r["price"]) if pd.notna(r.get("price")) else 0.0,
            "qty": int(r["qty"]) if pd.notna(r.get("qty")) else 0,
            "return_pct": float(ret) if pd.notna(ret) else None,
            "reason_tag": str(r.get("reason_tag", "")),
            "emotion_tag": str(r.get("emotion_tag", "")),
            "result_tag": str(r.get("result_tag", "")),
            "memo": str(r.get("memo", "")),
            "created_at": "시드",
        })
    st.session_state.journal_entries = entries
    return len(entries)


def load_full_demo() -> dict:
    """홈 샘플 선택 '데모 풀 시나리오' 진입점.

    보유 현황(df)은 호출측에서 sample_full.csv 를 파싱해 채우고,
    이 함수가 시계열·배당·거래·매매일지를 함께 적재한다.
    """
    ts = load_timeseries_into_session()
    n_journal = load_journal_seed()
    st.session_state.demo_seed_loaded = True
    return {"timeseries": ts, "journal_count": n_journal}


def has_timeseries() -> bool:
    return "prices_long" in st.session_state and st.session_state.prices_long is not None
