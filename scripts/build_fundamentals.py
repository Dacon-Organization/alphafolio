"""Spec-3 빌드타임: 종목별 재무·공시·뉴스 캐시 (json.gz) 산출.

산출물 (런타임은 파일 읽기만 — API 키 노출 없이 시연):
  data/financials/<ticker>.json.gz       → KR BS/IS/CF 3장표
  data/disclosures/<ticker>.json.gz       → KR 최근 1년 공시 메타
  data/financials_us/<ticker>.json.gz     → US income/balance
  data/news_us/<ticker>.json.gz           → US 최근 뉴스

설계 원칙:
- ticker 기반 파일명 (corp_code 매핑은 OpenDartReader 내부에서 처리)
- 빈 응답·예외는 로그 + continue (해당 종목은 런타임 빈 상태로 처리)
- DART rate limit 보호: 호출 사이 0.15s sleep
- 모든 외부 의존성(OpenDartReader, yfinance, pykrx)은 지연 import
- DART_API_KEY 미설정 시 KR 빌드 자동 스킵

CLI:
  # 보유 샘플 10종만 (기본)
  python scripts/build_fundamentals.py --variant sample

  # KR 전 종목 (≈7~10시간, 1차 투표 진행 중 비동기 보강용)
  python scripts/build_fundamentals.py --variant kr

  # US 화이트리스트만
  python scripts/build_fundamentals.py --variant us

  # 전체
  python scripts/build_fundamentals.py --variant all
"""
from __future__ import annotations

import argparse
import gzip
import json
import logging
import os
import sqlite3
import sys
import time
from pathlib import Path
from typing import Iterable

# 프로젝트 루트(스크립트 폴더의 상위)
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "ticker_master.sqlite"
SAMPLE_CSV = DATA_DIR / "sample_full.csv"

# 산출 디렉토리
DIR_FIN_KR = DATA_DIR / "financials"
DIR_DISC_KR = DATA_DIR / "disclosures"
DIR_FIN_US = DATA_DIR / "financials_us"
DIR_NEWS_US = DATA_DIR / "news_us"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("build_fundamentals")


def _load_env() -> None:
    """프로젝트 루트의 .env 시도 로드 (없으면 무시)."""
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except Exception:
        pass


def _save_gzip(path: Path, payload) -> None:
    """JSON serializable payload 를 gzip 으로 저장. Timestamp 등은 str() 폴백."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, default=str)


def _to_dict_safely(df) -> dict | list:
    """pandas DataFrame → JSON serializable. None/빈 케이스 안전 처리."""
    if df is None:
        return {}
    try:
        if hasattr(df, "empty") and df.empty:
            return {}
        if hasattr(df, "to_dict"):
            return df.to_dict()
        return df
    except Exception as e:
        log.warning("to_dict 실패: %s", e)
        return {}


def _read_sample_tickers() -> tuple[list[str], list[str]]:
    """sample_full.csv 에서 ticker + market 분리 (KR, US)."""
    import pandas as pd
    df = pd.read_csv(SAMPLE_CSV, comment="#")
    kr = df.loc[df["market"] == "KR", "ticker"].astype(str).str.zfill(6).tolist()
    us = df.loc[df["market"] == "US", "ticker"].astype(str).tolist()
    return kr, us


def _read_all_tickers() -> tuple[list[str], list[str]]:
    """ticker_master.sqlite 에서 시장별 전체 ticker."""
    if not DB_PATH.exists():
        log.warning("ticker_master.sqlite 없음 — 샘플만 사용")
        return _read_sample_tickers()
    con = sqlite3.connect(DB_PATH)
    kr = [r[0] for r in con.execute("SELECT ticker FROM tickers WHERE market='KR'").fetchall()]
    us = [r[0] for r in con.execute("SELECT ticker FROM tickers WHERE market='US'").fetchall()]
    con.close()
    return kr, us


# ─── KR 빌드 ─────────────────────────────────────────────────────────


def build_kr(tickers: Iterable[str]) -> tuple[int, int]:
    """KR 종목 재무 + 공시 빌드. 반환: (성공, 실패)."""
    api_key = os.getenv("DART_API_KEY")
    if not api_key:
        log.warning("DART_API_KEY 미설정 — KR 빌드 스킵")
        return 0, 0

    try:
        import OpenDartReader
    except ImportError:
        log.error("OpenDartReader 미설치 — pip install OpenDartReader")
        return 0, 0

    dart = OpenDartReader(api_key)
    DIR_FIN_KR.mkdir(parents=True, exist_ok=True)
    DIR_DISC_KR.mkdir(parents=True, exist_ok=True)

    ok = fail = 0
    tickers = list(tickers)
    total = len(tickers)

    # 빌드 연도: 직전 회계연도
    from datetime import datetime
    base_year = str(datetime.now().year - 1)

    for i, ticker in enumerate(tickers, 1):
        try:
            # 재무 3장표 (사업보고서 = 11011)
            fin = dart.finstate(ticker, base_year, "11011")
            payload_fin = {"bs": {}, "is": {}, "cf": {}}
            if fin is not None and not fin.empty:
                # sj_div: BS=재무상태표, IS=손익계산서, CF=현금흐름표
                for key, sj_div in [("bs", "BS"), ("is", "IS"), ("cf", "CF")]:
                    sub = fin[fin.get("sj_div", "") == sj_div] if "sj_div" in fin.columns else None
                    payload_fin[key] = _to_dict_safely(sub if sub is not None else fin)
            _save_gzip(DIR_FIN_KR / f"{ticker}.json.gz", payload_fin)

            time.sleep(0.15)  # rate limit 보호

            # 최근 1년 공시
            from datetime import timedelta
            start = (datetime.now() - timedelta(days=365)).strftime("%Y%m%d")
            disc = dart.list(ticker, start=start, kind_detail="")
            _save_gzip(DIR_DISC_KR / f"{ticker}.json.gz", _to_dict_safely(disc))

            time.sleep(0.15)
            ok += 1
            if i % 20 == 0 or i == total:
                log.info("KR 진행 %d/%d (ok=%d, fail=%d)", i, total, ok, fail)
        except Exception as e:
            fail += 1
            log.warning("KR %s 실패: %s", ticker, e)
            continue

    log.info("KR 완료: ok=%d, fail=%d", ok, fail)
    return ok, fail


# ─── US 빌드 ─────────────────────────────────────────────────────────


def build_us(tickers: Iterable[str]) -> tuple[int, int]:
    """US 종목 재무 + 뉴스 빌드. 반환: (성공, 실패).

    ETF 는 financials/balance 빈 응답이 정상 — 빈 dict 로 저장하여 런타임에서
    "ETF: 펀더멘털 미적용" 안내를 표시한다.
    """
    try:
        import yfinance as yf
    except ImportError:
        log.error("yfinance 미설치 — pip install yfinance")
        return 0, 0

    DIR_FIN_US.mkdir(parents=True, exist_ok=True)
    DIR_NEWS_US.mkdir(parents=True, exist_ok=True)

    ok = fail = 0
    tickers = list(tickers)
    total = len(tickers)

    for i, ticker in enumerate(tickers, 1):
        try:
            t = yf.Ticker(ticker)

            # 재무: ETF 는 빈 DataFrame 정상
            fin_df = getattr(t, "financials", None)
            bs_df = getattr(t, "balance_sheet", None)
            payload_fin = {
                "income": _to_dict_safely(fin_df),
                "balance": _to_dict_safely(bs_df),
            }
            _save_gzip(DIR_FIN_US / f"{ticker}.json.gz", payload_fin)

            # 뉴스
            news = getattr(t, "news", []) or []
            _save_gzip(DIR_NEWS_US / f"{ticker}.json.gz", news)

            ok += 1
            if i % 5 == 0 or i == total:
                log.info("US 진행 %d/%d (ok=%d, fail=%d)", i, total, ok, fail)
        except Exception as e:
            fail += 1
            log.warning("US %s 실패: %s", ticker, e)
            continue

    log.info("US 완료: ok=%d, fail=%d", ok, fail)
    return ok, fail


# ─── CLI ─────────────────────────────────────────────────────────────


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Spec-3 종목별 재무·공시·뉴스 캐시 빌더")
    parser.add_argument(
        "--variant",
        choices=["sample", "kr", "us", "all"],
        default="sample",
        help="빌드 범위 (기본: sample = 보유 종목만)",
    )
    args = parser.parse_args(argv)

    _load_env()

    if args.variant == "sample":
        kr, us = _read_sample_tickers()
        log.info("샘플 모드 — KR %d종 + US %d종", len(kr), len(us))
        build_kr(kr)
        build_us(us)
    elif args.variant == "kr":
        kr, _ = _read_all_tickers()
        log.info("KR 전체 모드 — %d종 (~7~10시간 소요)", len(kr))
        build_kr(kr)
    elif args.variant == "us":
        _, us = _read_all_tickers()
        log.info("US 전체 모드 — %d종", len(us))
        build_us(us)
    else:  # all
        kr, us = _read_all_tickers()
        log.info("전체 모드 — KR %d종 + US %d종", len(kr), len(us))
        build_kr(kr)
        build_us(us)

    return 0


if __name__ == "__main__":
    sys.exit(main())
