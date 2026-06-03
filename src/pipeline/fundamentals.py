"""Spec-3 종목 펀더멘털·공시 런타임 파이프라인.

빌드타임 산출물(json.gz)을 읽어 4탭(재무·공시·가격·한 줄 진단)이 소비할
DataFrame / dict 를 제공한다.

- load_financials(ticker, market)      → {'bs': df, 'is': df, 'cf': df} or {}
- load_disclosures(ticker, market)     → 공시(KR)/뉴스(US) DataFrame
- compute_fundamental_metrics(...)     → {'per','pbr','roe','debt_ratio'}
- detect_disclosure_anomaly(df)        → 이상 패턴 리스트

설계 원칙:
- 빌드 산출물(json.gz) 누락/손상 시 빈 결과 반환 (런타임 크래시 금지)
- pandas 등 무거운 의존성은 함수 내부에서 import
- Skills 계측: @uses_skill 로 Spec-2 가시화 파이프라인 통합
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Optional

from src.pipeline.skills_trace import uses_skill

ROOT = Path(__file__).resolve().parent.parent.parent
DATA = ROOT / "data"
DIR_FIN_KR = DATA / "financials"
DIR_DISC_KR = DATA / "disclosures"
DIR_FIN_US = DATA / "financials_us"
DIR_NEWS_US = DATA / "news_us"


# ─── 내부 유틸 ─────────────────────────────────────────────────────


def _load_gzip_json(path: Path):
    """gzip+JSON 안전 로드. 파일 없음/손상은 None."""
    if not path.exists():
        return None
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _dict_to_df(payload):
    """dict (또는 list) → DataFrame. 빈/None 은 빈 DataFrame."""
    import pandas as pd

    if payload is None:
        return pd.DataFrame()
    if isinstance(payload, list):
        return pd.DataFrame(payload) if payload else pd.DataFrame()
    if isinstance(payload, dict):
        if not payload:
            return pd.DataFrame()
        try:
            return pd.DataFrame(payload)
        except Exception:
            return pd.DataFrame()
    return pd.DataFrame()


# ─── 재무 로드 ─────────────────────────────────────────────────────


def load_financials(ticker: str, market: str) -> dict:
    """{'bs','is','cf'} DataFrame dict 반환. 누락 종목은 빈 dict."""
    import pandas as pd  # noqa: F401 (DataFrame 보장)

    if not ticker:
        return {}
    if market == "KR":
        ticker = str(ticker).zfill(6)
        payload = _load_gzip_json(DIR_FIN_KR / f"{ticker}.json.gz")
        if not payload:
            return {}
        return {
            "bs": _dict_to_df(payload.get("bs", {})),
            "is": _dict_to_df(payload.get("is", {})),
            "cf": _dict_to_df(payload.get("cf", {})),
        }
    if market == "US":
        payload = _load_gzip_json(DIR_FIN_US / f"{ticker}.json.gz")
        if not payload:
            return {}
        return {
            "income": _dict_to_df(payload.get("income", {})),
            "balance": _dict_to_df(payload.get("balance", {})),
        }
    return {}


# ─── 공시/뉴스 로드 ────────────────────────────────────────────────


def load_disclosures(ticker: str, market: str):
    """KR=공시 / US=뉴스 통합 DataFrame. 누락은 빈 DataFrame."""
    import pandas as pd

    if not ticker:
        return pd.DataFrame()
    if market == "KR":
        ticker = str(ticker).zfill(6)
        payload = _load_gzip_json(DIR_DISC_KR / f"{ticker}.json.gz")
        return _dict_to_df(payload)
    if market == "US":
        payload = _load_gzip_json(DIR_NEWS_US / f"{ticker}.json.gz")
        # yfinance news 는 list[dict] — 첫 진입 평탄화
        if isinstance(payload, list):
            flat = []
            for item in payload:
                if not isinstance(item, dict):
                    continue
                # 2026 yfinance 구조: {'id','content':{'title','summary','pubDate',...}}
                content = item.get("content") if "content" in item else item
                title = (content or {}).get("title", "")
                summary = (content or {}).get("summary", "")
                date = (
                    (content or {}).get("pubDate")
                    or (content or {}).get("displayTime")
                    or item.get("providerPublishTime", "")
                )
                link = (
                    ((content or {}).get("canonicalUrl") or {}).get("url")
                    if isinstance((content or {}).get("canonicalUrl"), dict)
                    else item.get("link", "")
                )
                flat.append({"title": title, "date": date, "summary": summary, "link": link})
            return pd.DataFrame(flat)
        return _dict_to_df(payload)
    return pd.DataFrame()


# ─── 펀더멘털 지표 계산 ────────────────────────────────────────────


@uses_skill("analysis/fundamental-metrics")
def compute_fundamental_metrics(
    bs_df,
    is_df,
    current_price: Optional[float] = None,
    shares_outstanding: Optional[float] = None,
) -> dict:
    """{'per','pbr','roe','debt_ratio'} 반환. 계산 불가는 None.

    KR (OpenDartReader finstate) 의 표준 컬럼:
      - account_nm: 계정명 ("매출액","영업이익","당기순이익","자산총계","부채총계","자본총계" …)
      - thstrm_amount: 당기 금액 (str, 콤마 포함)

    EPS / BPS 가 0 이거나 결측이면 해당 지표는 None.
    """
    out = {"per": None, "pbr": None, "roe": None, "debt_ratio": None}

    def _pick_amount(df, name: str) -> Optional[float]:
        """KR finstate 의 account_nm 매칭 후 thstrm_amount float 추출."""
        try:
            if df is None or df.empty:
                return None
            if "account_nm" not in df.columns:
                return None
            row = df[df["account_nm"].astype(str).str.contains(name, na=False)]
            if row.empty:
                return None
            raw = str(row.iloc[0].get("thstrm_amount", ""))
            cleaned = raw.replace(",", "").replace("-", "0") if raw == "-" else raw.replace(",", "")
            if not cleaned or cleaned in {"nan", "None"}:
                return None
            return float(cleaned)
        except Exception:
            return None

    # ─── 손익계산서 (IS) ───
    net_income = _pick_amount(is_df, "당기순이익")
    # ─── 재무상태표 (BS) ───
    total_assets = _pick_amount(bs_df, "자산총계")
    total_liab = _pick_amount(bs_df, "부채총계")
    total_equity = _pick_amount(bs_df, "자본총계")

    # ROE
    if net_income is not None and total_equity and total_equity != 0:
        out["roe"] = round(net_income / total_equity * 100, 2)

    # 부채비율
    if total_liab is not None and total_equity and total_equity != 0:
        out["debt_ratio"] = round(total_liab / total_equity * 100, 2)

    # PER / PBR — shares_outstanding + current_price 필요
    if (
        current_price
        and shares_outstanding
        and shares_outstanding > 0
    ):
        if net_income is not None:
            eps = net_income / shares_outstanding
            if eps != 0:
                out["per"] = round(current_price / eps, 2)
        if total_equity is not None:
            bps = total_equity / shares_outstanding
            if bps != 0:
                out["pbr"] = round(current_price / bps, 2)

    return out


# ─── 공시 이상 패턴 감지 ───────────────────────────────────────────


@uses_skill("insight/disclosure-anomaly")
def detect_disclosure_anomaly(disclosures_df) -> list[dict]:
    """공시 이상 패턴 리스트. spec §6 SkillB 의 3종 패턴.

    반환: [{type, severity, message, date}, ...]
    빈/None 입력은 빈 리스트.
    """
    import pandas as pd

    if disclosures_df is None or len(disclosures_df) == 0:
        return []
    if not isinstance(disclosures_df, pd.DataFrame):
        return []

    findings: list[dict] = []
    titles = disclosures_df.get("report_nm", pd.Series(dtype=str)).astype(str)

    # 패턴 1: 유상증자 (severity=high)
    rights = disclosures_df[titles.str.contains("유상증자", na=False)]
    for _, row in rights.iterrows():
        findings.append({
            "type": "rights_offering",
            "severity": "high",
            "message": "유상증자 발표 — EPS 희석 검토 필요",
            "date": str(row.get("rcept_dt", "")),
            "rcept_no": str(row.get("rcept_no", "")),
        })

    # 패턴 2: 자기주식 취득/처분 (severity=medium)
    treasury = disclosures_df[titles.str.contains("자기주식", na=False)]
    for _, row in treasury.iterrows():
        findings.append({
            "type": "large_treasury",
            "severity": "medium",
            "message": "자기주식 취득·처분 — 주주환원 또는 우호지분 이슈 가능",
            "date": str(row.get("rcept_dt", "")),
            "rcept_no": str(row.get("rcept_no", "")),
        })

    # 패턴 3: 임원·주요주주 거래 (severity=medium)
    insider = disclosures_df[titles.str.contains("임원|주요주주", na=False, regex=True)]
    if len(insider) >= 3:
        findings.append({
            "type": "insider_trading",
            "severity": "medium",
            "message": f"최근 임원·주주 거래 {len(insider)}건 — 거래 활발",
            "date": str(insider.iloc[0].get("rcept_dt", "")) if not insider.empty else "",
            "rcept_no": str(insider.iloc[0].get("rcept_no", "")) if not insider.empty else "",
        })

    # 동일 (type, date) 중복 제거 — UI 부담 감소
    # 한 종목이 같은 날짜에 여러 건의 자기주식·유상증자 보고서를 올리는 케이스 대응
    deduped = []
    seen: set = set()
    for f in findings:
        key = (f["type"], f["date"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(f)
    return deduped
