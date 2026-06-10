"""통화 환산 — 단일 진실 공급원.

다중통화(KRW+USD) 합산 시 모든 모듈이 이 상수·헬퍼를 사용한다.
고정 환율(데모): 런타임 환율 API 의존을 제거해 결정론을 보장한다.

Spec: skills/analysis/currency-rules.md
"""
from __future__ import annotations

import pandas as pd

# 다중통화 합산용 고정 환율 (1 USD = KRW)
USD_KRW = 1350.0


def fx_series(df: pd.DataFrame) -> pd.Series:
    """행별 KRW 환산 계수 Series.

    currency == "USD" 또는 market == "US" 인 행은 USD_KRW, 그 외 1.0.
    """
    n = len(df)
    if n == 0:
        return pd.Series(dtype=float)
    ccy = (
        df["currency"].astype(str).str.upper()
        if "currency" in df.columns
        else pd.Series("", index=df.index)
    )
    mkt = (
        df["market"].astype(str).str.upper()
        if "market" in df.columns
        else pd.Series("", index=df.index)
    )
    is_usd = (ccy == "USD") | (mkt == "US")
    return is_usd.map({True: USD_KRW, False: 1.0}).astype(float)
