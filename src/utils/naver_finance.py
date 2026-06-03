"""네이버 금융 모바일 API 어댑터 — KR 실데이터 단일 진실원.

배경:
- pykrx(KRX 데이터포털)는 2026년 현재 로그인(KRX_ID/PW)을 요구하도록 바뀌어
  런타임 환경에서 빈 응답을 반환한다.
- 반면 네이버 금융 모바일 API(`m.stock.naver.com/api/...`)는 인증 없이
  클린 JSON 을 반환하며, 시세·PER/PBR·외국인 수급·뉴스·증권사 컨센서스를
  한 번에 제공한다. → KR 종목 실데이터의 단일 진실원으로 채택.

제공 함수 (모두 실패 시 graceful 빈 결과):
    get_snapshot(code)  -> dict   핵심 지표 (price, per, pbr, eps, bps,
                                  foreign_rate, market_cap, consensus …)
    get_trend(code)     -> DataFrame  외국인·기관·개인 순매수 + 보유율 추이
    get_news(code)      -> list[dict] 실제 기사 (title, date, url, office)
    get_researches(code)-> list[dict] 증권사 리서치 리포트

설계 원칙:
- 모든 외부 호출은 try 로 감싸 graceful 회복 (런타임 크래시 금지)
- st.cache_data(ttl) 로 rerun 폭주 방지 (Streamlit 미설치 시에도 import OK)
- 숫자 파싱은 "22.80배", "51.34%", "1,681억 9,776만" 등 한국어 접미사 제거
"""
from __future__ import annotations

import json
import re
import urllib.request
from typing import Optional

_BASE = "https://m.stock.naver.com/api"
_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; AlphaFolio/1.0)",
    "Referer": "https://m.stock.naver.com/",
}
_TIMEOUT = 8


# ─── Streamlit 캐시 데코레이터 (미설치 환경 fallback) ──────────────────
try:  # pragma: no cover - 환경 의존
    import streamlit as st

    def _cache(ttl: int):
        return st.cache_data(ttl=ttl, show_spinner=False)
except Exception:  # pragma: no cover
    def _cache(ttl: int):
        def deco(fn):
            return fn
        return deco


# ─── 내부 유틸 ─────────────────────────────────────────────────────


def _get_json(path: str):
    """네이버 모바일 API 호출 → JSON. 실패 시 None."""
    url = f"{_BASE}/{path}"
    try:
        req = urllib.request.Request(url, headers=_HEADERS)
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except Exception:
        return None


def _to_float(raw) -> Optional[float]:
    """'22.80배', '51.34%', '-416,517', '103,521원' → float. 실패 시 None."""
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    s = str(raw).strip()
    if not s or s in {"-", "N/A", "nan", "None"}:
        return None
    # 부호 보존 후 숫자/소수점만 남김
    neg = s.startswith("-") or s.startswith("▼") or s.startswith("△") and False
    cleaned = re.sub(r"[^0-9.\-]", "", s)
    cleaned = cleaned.replace("--", "-")
    if cleaned in {"", "-", "."}:
        return None
    try:
        val = float(cleaned)
        return val
    except ValueError:
        return None


def _won_to_float(raw) -> Optional[float]:
    """'1,681억 9,776만', '21,137,290백만' 형태 시가총액 → 원 단위 float."""
    if raw is None:
        return None
    s = str(raw)
    total = 0.0
    matched = False
    m_jo = re.search(r"([\d,]+)\s*조", s)
    m_eok = re.search(r"([\d,]+)\s*억", s)
    m_man = re.search(r"([\d,]+)\s*만", s)
    if m_jo:
        total += float(m_jo.group(1).replace(",", "")) * 1_0000_0000_0000
        matched = True
    if m_eok:
        total += float(m_eok.group(1).replace(",", "")) * 1_0000_0000
        matched = True
    if m_man:
        total += float(m_man.group(1).replace(",", "")) * 1_0000
        matched = True
    if matched:
        return total
    return _to_float(raw)


# ─── 공개 API ──────────────────────────────────────────────────────


@_cache(ttl=300)
def get_snapshot(code: str) -> dict:
    """종목 핵심 지표 dict. 누락 키는 None, 전체 실패 시 빈 dict.

    Returns keys:
        name, price, per, pbr, eps, bps, cns_per, cns_eps,
        foreign_rate, market_cap, dividend_yield,
        consensus_target (목표주가 평균), consensus_recomm (투자의견 1~5)
    """
    code = str(code).zfill(6)
    data = _get_json(f"stock/{code}/integration")
    if not isinstance(data, dict):
        return {}

    infos = {x.get("code"): x.get("value") for x in data.get("totalInfos", [])}
    cons = data.get("consensusInfo") or {}

    out = {
        "name": data.get("stockName"),
        "price": _to_float(infos.get("lastClosePrice")),
        "per": _to_float(infos.get("per")),
        "pbr": _to_float(infos.get("pbr")),
        "eps": _to_float(infos.get("eps")),
        "bps": _to_float(infos.get("bps")),
        "cns_per": _to_float(infos.get("cnsPer")),
        "cns_eps": _to_float(infos.get("cnsEps")),
        "foreign_rate": _to_float(infos.get("foreignRate")),
        "dividend_yield": _to_float(infos.get("dividendYieldRatio")),
        "market_cap": _won_to_float(infos.get("marketValue")),
        "high_52w": _to_float(infos.get("highPriceOf52Weeks")),
        "low_52w": _to_float(infos.get("lowPriceOf52Weeks")),
        "consensus_target": _to_float(cons.get("priceTargetMean")),
        "consensus_recomm": _to_float(cons.get("recommMean")),
    }
    return out


@_cache(ttl=300)
def get_trend(code: str):
    """외국인·기관·개인 순매수 + 외국인 보유율 추이 DataFrame.

    컬럼: date, close, foreign_net, organ_net, individual_net, foreign_ratio
    (순매수 단위: 주). 실패 시 빈 DataFrame.
    """
    import pandas as pd

    code = str(code).zfill(6)
    data = _get_json(f"stock/{code}/trend?pageSize=20&bizdate=&type=day")
    if not isinstance(data, list) or not data:
        # 일부 종목은 type 파라미터 없이 응답 — 재시도
        data = _get_json(f"stock/{code}/trend")
    if not isinstance(data, list) or not data:
        return pd.DataFrame()

    rows = []
    for d in data:
        if not isinstance(d, dict):
            continue
        bd = str(d.get("bizdate", ""))
        date = f"{bd[:4]}-{bd[4:6]}-{bd[6:8]}" if len(bd) == 8 else bd
        rows.append({
            "date": date,
            "close": _to_float(d.get("closePrice")),
            "foreign_net": _to_float(d.get("foreignerPureBuyQuant")),
            "organ_net": _to_float(d.get("organPureBuyQuant")),
            "individual_net": _to_float(d.get("individualPureBuyQuant")),
            "foreign_ratio": _to_float(d.get("foreignerHoldRatio")),
        })
    df = pd.DataFrame(rows)
    if not df.empty and "date" in df.columns:
        df = df.sort_values("date").reset_index(drop=True)
    return df


@_cache(ttl=300)
def get_news(code: str, limit: int = 12) -> list[dict]:
    """종목 관련 실제 뉴스 리스트. 각 항목: title, date, url, office.

    네이버 응답은 클러스터(list[{total, items}]) 구조 → items 평탄화.
    실패 시 빈 리스트.
    """
    code = str(code).zfill(6)
    data = _get_json(f"news/stock/{code}?pageSize=10&page=1")
    if not isinstance(data, list):
        return []

    results: list[dict] = []
    for cluster in data:
        items = (cluster or {}).get("items", []) if isinstance(cluster, dict) else []
        for it in items:
            if not isinstance(it, dict):
                continue
            office_id = it.get("officeId", "")
            article_id = it.get("articleId", "")
            url = it.get("mobileNewsUrl") or (
                f"https://n.news.naver.com/mnews/article/{office_id}/{article_id}"
                if office_id and article_id else ""
            )
            dt = str(it.get("datetime", ""))
            date = (
                f"{dt[:4]}-{dt[4:6]}-{dt[6:8]}" if len(dt) >= 8 else dt
            )
            title = it.get("titleFull") or it.get("title") or ""
            if title and url:
                results.append({
                    "title": title.strip(),
                    "date": date,
                    "url": url,
                    "office": it.get("officeName", ""),
                })
            if len(results) >= limit:
                return results
    return results


@_cache(ttl=600)
def get_researches(code: str, limit: int = 6) -> list[dict]:
    """증권사 리서치 리포트 리스트. 각 항목: title, broker, date.

    integration 응답의 researches 필드 활용. 실패 시 빈 리스트.
    """
    code = str(code).zfill(6)
    data = _get_json(f"stock/{code}/integration")
    if not isinstance(data, dict):
        return []
    out = []
    for r in (data.get("researches") or [])[:limit]:
        if not isinstance(r, dict):
            continue
        wdt = str(r.get("wdt", ""))
        date = f"{wdt[:4]}-{wdt[4:6]}-{wdt[6:8]}" if len(wdt) == 8 else wdt
        out.append({
            "title": r.get("tit", ""),
            "broker": r.get("bnm", ""),
            "date": date,
        })
    return out
