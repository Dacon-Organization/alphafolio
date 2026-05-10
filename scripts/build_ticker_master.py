"""Spec-1 빌드타임: KRX+DART+yfinance → ticker_master.sqlite.

사용:
    python scripts/build_ticker_master.py --variant all
    python scripts/build_ticker_master.py --variant kr --limit 50  # 부분 빌드

KRX_ID/KRX_PW 미설정 시 KOSPI 메이저 시드(SEED_KR)로 폴백.
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

# pykrx KRX 인증 실패 시 사용할 시가총액 상위 KOSPI 시드
# (Streamlit Cloud 등 KRX 계정이 없는 환경에서도 최소 동작 보장)
SEED_KR: list[tuple[str, str]] = [
    ("005930", "삼성전자"),
    ("000660", "SK하이닉스"),
    ("373220", "LG에너지솔루션"),
    ("207940", "삼성바이오로직스"),
    ("005380", "현대차"),
    ("005935", "삼성전자우"),
    ("000270", "기아"),
    ("068270", "셀트리온"),
    ("105560", "KB금융"),
    ("035420", "NAVER"),
    ("005490", "POSCO홀딩스"),
    ("055550", "신한지주"),
    ("012330", "현대모비스"),
    ("035720", "카카오"),
    ("028260", "삼성물산"),
    ("051910", "LG화학"),
    ("006400", "삼성SDI"),
    ("003670", "포스코퓨처엠"),
    ("066570", "LG전자"),
    ("015760", "한국전력"),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS tickers (
    ticker TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    market TEXT NOT NULL,
    sector TEXT,
    currency TEXT NOT NULL,
    market_cap REAL,
    per REAL,
    pbr REAL,
    fiscal_month INTEGER,
    industry_code TEXT,
    updated_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_name ON tickers(name);
CREATE INDEX IF NOT EXISTS idx_market ON tickers(market);
"""


def _load_env() -> None:
    """프로젝트 루트의 .env 를 로드. 이미 로드돼 있으면 no-op."""
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env", override=False)
    except ImportError:
        pass


def _open_db(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    return con


def _insert_kr(con: sqlite3.Connection, ticker: str, name: str) -> None:
    con.execute(
        "INSERT OR REPLACE INTO tickers (ticker, name, market, currency, updated_at) "
        "VALUES (?, ?, 'KR', 'KRW', ?)",
        (ticker, name, datetime.now().isoformat()),
    )


def _fetch_krx_tickers(limit: int | None) -> list[tuple[str, str]]:
    """pykrx 로 KOSPI+KOSDAQ 종목 (ticker, name) 조회. 실패 시 빈 리스트."""
    try:
        from pykrx import stock
    except ImportError:
        print("⚠️  pykrx 미설치 — 시드로 폴백")
        return []

    collected: list[tuple[str, str]] = []
    for market in ("KOSPI", "KOSDAQ"):
        try:
            tickers = stock.get_market_ticker_list(market=market)
        except Exception as e:
            print(f"  ⚠️  {market} ticker_list 실패: {type(e).__name__}")
            continue
        if not tickers:
            print(f"  ⚠️  {market} ticker_list 빈 결과 (KRX 인증 실패 가능)")
            continue
        for t in tickers:
            try:
                name = stock.get_market_ticker_name(t)
                if not name:
                    continue
                collected.append((t, name))
            except Exception:
                continue
            if limit and len(collected) >= limit:
                return collected
    return collected


def build_kr_master(db_path: Path, limit: int | None = None) -> int:
    """KOSPI+KOSDAQ 전 종목 마스터. KRX 실패 시 SEED_KR 로 폴백."""
    _load_env()
    con = _open_db(db_path)

    pairs = _fetch_krx_tickers(limit)
    used_seed = False
    if not pairs:
        used_seed = True
        pairs = SEED_KR[: limit] if limit else SEED_KR
        print(f"⚠️  KRX 데이터 없음 — SEED_KR 폴백 ({len(pairs)}종목)")
        print("   해결: .env 에 KRX_ID/KRX_PW 등록 후 재실행")

    added = 0
    for ticker, name in pairs:
        try:
            _insert_kr(con, ticker, name)
            added += 1
        except Exception as e:
            print(f"  skip {ticker}: {e}")
        if limit and added >= limit:
            break

    con.commit()
    con.close()
    if used_seed:
        print(f"✅ KR 시드 빌드 완료: {added}종목")
    return added


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant", choices=["kr", "us", "dart", "all"], default="all")
    parser.add_argument("--limit", type=int, default=None, help="부분 빌드 (테스트용)")
    args = parser.parse_args()

    DATA_DIR.mkdir(exist_ok=True)
    db_path = DATA_DIR / "ticker_master.sqlite"

    variants_run = []
    if args.variant in ("kr", "all"):
        n = build_kr_master(db_path, limit=args.limit)
        print(f"✅ KR: {n}종목")
        variants_run.append("kr")

    # us / dart 는 후속 task 에서 추가
    meta = {
        "built_at": datetime.now().isoformat(),
        "variants_run": variants_run,
        "limit": args.limit,
    }
    (DATA_DIR / "ticker_master_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
