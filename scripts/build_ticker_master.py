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
import time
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

# US 화이트리스트 — Spec-1 직접 입력 폼이 자동완성으로 노출할 대표 종목
# 평가자 시연 시 KR/US 둘 다 선택 가능하도록 ETF 4종 + 빅테크/대표주 6종
US_WHITELIST: list[tuple[str, str, str]] = [
    ("SPY", "SPDR S&P 500 ETF", "ETF"),
    ("QQQ", "Invesco QQQ Trust", "ETF"),
    ("VTI", "Vanguard Total Stock", "ETF"),
    ("SCHD", "Schwab US Dividend ETF", "ETF"),
    ("AAPL", "Apple Inc.", "Tech"),
    ("MSFT", "Microsoft Corp.", "Tech"),
    ("NVDA", "NVIDIA Corp.", "Tech"),
    ("GOOGL", "Alphabet Inc.", "Tech"),
    ("AMZN", "Amazon.com Inc.", "Consumer"),
    ("TSLA", "Tesla Inc.", "Auto"),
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


def build_us_whitelist(db_path: Path) -> int:
    """US 대표 종목 화이트리스트 삽입. yfinance 호출 없이 즉시."""
    con = _open_db(db_path)
    now = datetime.now().isoformat()
    for ticker, name, sector in US_WHITELIST:
        con.execute(
            "INSERT OR REPLACE INTO tickers "
            "(ticker, name, market, sector, currency, updated_at) "
            "VALUES (?, ?, 'US', ?, 'USD', ?)",
            (ticker, name, sector, now),
        )
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM tickers WHERE market='US'").fetchone()[0]
    con.close()
    return n


def enrich_with_dart(db_path: Path, limit: int | None = None) -> int:
    """OpenDartReader 로 KR 종목의 결산월/업종 코드 보강.

    DART API 분당 ~1000 호출 제한 → 종목당 0.07초 sleep.
    DART_API_KEY 또는 OpenDartReader 미설치 시 0 반환 (스킵).
    """
    _load_env()
    try:
        import OpenDartReader  # noqa: N814
    except ImportError:
        print("⚠️  OpenDartReader 미설치 — DART 보강 스킵")
        return 0

    api_key = os.environ.get("DART_API_KEY")
    if not api_key or api_key.startswith("your_"):
        print("⚠️  DART_API_KEY 미설정 — DART 보강 스킵")
        return 0

    dart = OpenDartReader(api_key)
    con = _open_db(db_path)
    tickers = [
        r[0] for r in con.execute("SELECT ticker FROM tickers WHERE market='KR'")
    ]
    if limit:
        tickers = tickers[:limit]

    enriched = 0
    skipped = 0
    for t in tickers:
        try:
            corp = dart.company(t)
            if corp is None or (hasattr(corp, "empty") and corp.empty):
                skipped += 1
                continue
            row = corp.iloc[0] if hasattr(corp, "iloc") else corp
            fiscal_month = int(row.get("acc_mt", 12) or 12)
            industry_code = str(row.get("induty_code", "") or "")
            con.execute(
                "UPDATE tickers SET fiscal_month=?, industry_code=? WHERE ticker=?",
                (fiscal_month, industry_code, t),
            )
            enriched += 1
            time.sleep(0.07)
        except Exception as e:
            skipped += 1
            if skipped <= 5:  # 처음 5건만 로그
                print(f"  DART skip {t}: {type(e).__name__}")

    con.commit()
    con.close()
    print(f"  DART 보강: {enriched}종목 성공 / {skipped}종목 스킵")
    return enriched


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant", choices=["kr", "us", "dart", "all"], default="all")
    parser.add_argument("--limit", type=int, default=None, help="부분 빌드 (테스트용)")
    args = parser.parse_args()

    DATA_DIR.mkdir(exist_ok=True)
    db_path = DATA_DIR / "ticker_master.sqlite"

    variants_run: list[str] = []
    op_counts: dict[str, int] = {}
    if args.variant in ("kr", "all"):
        n = build_kr_master(db_path, limit=args.limit)
        print(f"✅ KR: {n}종목")
        variants_run.append("kr")
        op_counts["kr"] = n
    if args.variant in ("us", "all"):
        n = build_us_whitelist(db_path)
        print(f"✅ US: {n}종목")
        variants_run.append("us")
        op_counts["us"] = n
    if args.variant in ("dart", "all"):
        n = enrich_with_dart(db_path, limit=args.limit)
        print(f"✅ DART 보강: {n}종목")
        variants_run.append("dart")
        op_counts["dart_enriched"] = n

    # 메타 누적: 기존 메타가 있으면 variants 합집합 + 마지막 카운트는 sqlite 직접 조회
    meta_path = DATA_DIR / "ticker_master_meta.json"
    existing: dict = {}
    if meta_path.exists():
        try:
            existing = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            existing = {}
    prev_variants = existing.get("variants_run", []) if isinstance(existing, dict) else []
    merged_variants = sorted(set(prev_variants + variants_run))

    # 항상 sqlite 에서 직접 시장별 카운트 (분리 호출 후에도 정확)
    counts_by_market: dict[str, int] = {}
    if db_path.exists():
        con = sqlite3.connect(db_path)
        for market, c in con.execute(
            "SELECT market, COUNT(*) FROM tickers GROUP BY market"
        ):
            counts_by_market[market] = c
        con.close()

    meta = {
        "built_at": datetime.now().isoformat(),
        "variants_run": merged_variants,
        "last_op_counts": op_counts,
        "counts_by_market": counts_by_market,
        "limit": args.limit,
    }
    meta_path.write_text(
        json.dumps(meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
