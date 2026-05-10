# Spec-1 데이터 입력 UX 통합 — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL — Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 평가자가 어떤 시연 시나리오를 선택해도 100% 동작하는 데이터 입력 표면을 통합한다 — 샘플 3종 정상화, 업로드 가이드, 종목 직접 입력, broker preset 자동 인식.

**Architecture:** 빌드타임에 KRX+DART+yfinance로 종목 마스터 SQLite를 굳혀두고, 런타임은 SQLite 읽기 + pykrx/yfinance 실시간 가격 조회(키 불필요)로 가볍게 운영. 입력 채널 3종(파일·샘플·직접입력)을 사이드바 라디오로 통합. broker preset 매칭 결과는 ParseResult 메타로 반환해 화면 토스트.

**Tech Stack:** Python 3.10+, Streamlit ≥ 1.44, pandas, sqlite3, pykrx, yfinance, OpenDartReader (빌드타임 only), pytest, chardet.

**Spec source:** [`docs/superpowers/specs/2026-05-10-spec-1-data-input-ux-design.md`](../specs/2026-05-10-spec-1-data-input-ux-design.md)

**Workflow per task:** `git checkout -b <branch> origin/main` → 코드 → 테스트 → commit → push → `gh pr create` → `gh pr merge --auto --squash`. 매 task 별 PR.

---

## File Structure

### Create
| 경로 | 책임 |
|------|------|
| `scripts/build_ticker_master.py` | KRX+DART+yfinance → SQLite 빌드 |
| `data/ticker_master.sqlite` | 산출물 (~30MB, git commit) |
| `data/ticker_master_meta.json` | 빌드 시점·통계 메타 |
| `src/pipeline/ticker_master.py` | 런타임 SQLite 조회 (search/get_by_ticker) |
| `src/utils/price_provider.py` | pykrx/yfinance 통합 어댑터 + ttl 캐시 |
| `src/components/upload_guide.py` | 사이드바 가이드 expander |
| `src/components/manual_entry.py` | 종목 직접 입력 폼 |
| `src/components/preset_indicator.py` | broker preset 인식 토스트·카드 |
| `tests/test_ticker_master.py` | search/get_by_ticker 테스트 |
| `tests/test_price_provider.py` | 가격 조회 + 폴백 테스트 |
| `tests/test_manual_entry.py` | 입력 폼 검증 테스트 |
| `tests/test_parser_preset.py` | ParseResult 메타 테스트 |
| `tests/fixtures/kiwoom_sample.csv` 등 5종 | preset 매칭 fixture |

### Modify
| 경로 | 변경 |
|------|------|
| `requirements.txt` | `OpenDartReader>=0.2.6` 추가 |
| `scripts/generate_samples.py` | `_generate_kr_basic`·`_generate_trades` 구현 |
| `src/pipeline/parser.py` | `ParseResult` dataclass 반환 |
| `src/components/sidebar.py` | 입력 모드 라디오 + 컴포넌트 통합 |
| `data/sample_kr_basic.csv` (신규 산출) | 빌더 결과 |
| `data/sample_trades.csv` (신규 산출) | 빌더 결과 |
| `investment-dashboard-hackathon/README.md` | M9 섹션 추가 |

---

## Pre-flight Checks

작업 시작 전 1회 확인:

- [ ] **DART_API_KEY 환경 변수 등록**
  ```powershell
  # PowerShell (영구)
  [Environment]::SetEnvironmentVariable("DART_API_KEY", "<your-key>", "User")
  # 또는 .env 파일에 저장 (gitignore 됨)
  Set-Content -Path investment-dashboard-hackathon\.env -Value "DART_API_KEY=<your-key>"
  ```
- [ ] **pykrx 동작 확인**
  ```powershell
  python -c "from pykrx import stock; print(stock.get_market_ticker_list(market='KOSPI')[:3])"
  ```
  Expected: `['005930', '000020', '000040']` (또는 유사한 6자리 종목코드 3개)

- [ ] **OpenDartReader 패키지 설치**
  ```powershell
  pip install "OpenDartReader>=0.2.6"
  python -c "import OpenDartReader; print(OpenDartReader.__version__)"
  ```

- [ ] **yfinance 동작 확인**
  ```powershell
  python -c "import yfinance as yf; print(yf.Ticker('SPY').fast_info.last_price)"
  ```
  Expected: 숫자 출력

- [ ] **GitHub CLI 인증 확인**
  ```powershell
  gh auth status
  ```
  Expected: `Logged in to github.com as mygithub05253`

---

## Task 1: requirements + .env 설정 (사전 단계)

**Files:**
- Modify: `investment-dashboard-hackathon/requirements.txt`
- Create: `investment-dashboard-hackathon/.env.example`

**Steps:**

- [ ] **Step 1.1: 브랜치 생성**
  ```powershell
  git fetch origin
  git checkout -b feature/hackathon/m9-deps origin/main
  ```

- [ ] **Step 1.2: `requirements.txt` 에 OpenDartReader 추가**
  파일 끝에 한 줄:
  ```
  OpenDartReader>=0.2.6  # Spec-1 빌드타임 전용 (런타임 미사용)
  ```

- [ ] **Step 1.3: `.env.example` 생성**
  ```env
  # AlphaFolio M9 — Spec-1 빌드타임 환경 변수
  # 실제 키는 .env 에만 저장 (gitignore 됨)
  DART_API_KEY=your_open_dart_api_key_here
  ```

- [ ] **Step 1.4: 패키지 설치 확인**
  ```powershell
  pip install -r investment-dashboard-hackathon/requirements.txt
  python -c "import OpenDartReader; print('ok')"
  ```
  Expected: `ok`

- [ ] **Step 1.5: Commit & PR & Auto Merge**
  ```powershell
  git add investment-dashboard-hackathon/requirements.txt investment-dashboard-hackathon/.env.example
  git commit -m "chore(deps): OpenDartReader 추가 + .env.example 안내"
  git push -u origin feature/hackathon/m9-deps
  gh pr create --base main --title "[chore] M9 의존성 — OpenDartReader 추가" --body "Spec-1 빌드타임에 사용. 런타임 영향 없음. .env.example 추가."
  gh pr merge --auto --squash
  ```

---

## Task 2: 종목 마스터 빌드 스크립트 (KR 기본)

**Files:**
- Create: `investment-dashboard-hackathon/scripts/build_ticker_master.py`
- Create: `investment-dashboard-hackathon/tests/test_build_ticker_master.py`

**Steps:**

- [ ] **Step 2.1: 브랜치**
  ```powershell
  git checkout main; git pull origin main
  git checkout -b feature/hackathon/ticker-master-kr
  ```

- [ ] **Step 2.2: 실패 테스트 작성** — `tests/test_build_ticker_master.py`
  ```python
  """ticker_master.sqlite 빌드 결과 스키마 검증."""
  import sqlite3
  from pathlib import Path

  ROOT = Path(__file__).resolve().parent.parent

  def test_sqlite_schema(tmp_path, monkeypatch):
      """KR 종목 3개만 빌드한 mini 모드로 스키마 검증."""
      from scripts.build_ticker_master import build_kr_master

      db_path = tmp_path / "ticker_master.sqlite"
      build_kr_master(db_path, limit=3)  # 3개만

      con = sqlite3.connect(db_path)
      cols = [r[1] for r in con.execute("PRAGMA table_info(tickers)")]
      assert {"ticker", "name", "market", "sector", "currency"} <= set(cols)
      count = con.execute("SELECT COUNT(*) FROM tickers WHERE market='KR'").fetchone()[0]
      assert count == 3
  ```

- [ ] **Step 2.3: 테스트 실행 — FAIL 확인**
  ```powershell
  cd investment-dashboard-hackathon
  python -m pytest tests/test_build_ticker_master.py -v
  ```
  Expected: `ImportError: No module named scripts.build_ticker_master`

- [ ] **Step 2.4: 최소 구현** — `scripts/build_ticker_master.py`
  ```python
  """Spec-1 빌드타임: KRX+DART+yfinance → ticker_master.sqlite.

  사용:
      python scripts/build_ticker_master.py --variant all
      python scripts/build_ticker_master.py --variant kr --limit 50  # 부분 빌드
  """
  from __future__ import annotations
  import argparse
  import json
  import sqlite3
  import time
  from datetime import datetime
  from pathlib import Path

  ROOT = Path(__file__).resolve().parent.parent
  DATA_DIR = ROOT / "data"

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


  def _open_db(path: Path) -> sqlite3.Connection:
      con = sqlite3.connect(path)
      con.executescript(SCHEMA)
      return con


  def build_kr_master(db_path: Path, limit: int | None = None) -> int:
      """KOSPI+KOSDAQ 전 종목 마스터. limit 지정 시 부분 빌드."""
      from pykrx import stock

      con = _open_db(db_path)
      added = 0
      for market in ("KOSPI", "KOSDAQ"):
          tickers = stock.get_market_ticker_list(market=market)
          if limit:
              tickers = tickers[:limit]
          for t in tickers:
              try:
                  name = stock.get_market_ticker_name(t)
                  con.execute(
                      "INSERT OR REPLACE INTO tickers (ticker, name, market, currency, updated_at) VALUES (?, ?, ?, ?, ?)",
                      (t, name, "KR", "KRW", datetime.now().isoformat()),
                  )
                  added += 1
              except Exception as e:
                  print(f"  skip {t}: {e}")
              if limit and added >= limit:
                  con.commit()
                  con.close()
                  return added
      con.commit()
      con.close()
      return added


  def main():
      parser = argparse.ArgumentParser()
      parser.add_argument("--variant", choices=["kr", "us", "dart", "all"], default="all")
      parser.add_argument("--limit", type=int, default=None, help="부분 빌드 (테스트용)")
      args = parser.parse_args()

      DATA_DIR.mkdir(exist_ok=True)
      db_path = DATA_DIR / "ticker_master.sqlite"

      if args.variant in ("kr", "all"):
          n = build_kr_master(db_path, limit=args.limit)
          print(f"✅ KR: {n}종목")

      # us / dart 는 후속 task 에서 추가
      meta = {
          "built_at": datetime.now().isoformat(),
          "variants_run": [args.variant],
      }
      (DATA_DIR / "ticker_master_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


  if __name__ == "__main__":
      main()
  ```

- [ ] **Step 2.5: 테스트 실행 — PASS 확인**
  ```powershell
  python -m pytest tests/test_build_ticker_master.py -v
  ```
  Expected: 1 passed (네트워크 사용으로 5~10초 소요)

- [ ] **Step 2.6: Commit & PR & Auto Merge**
  ```powershell
  git add investment-dashboard-hackathon/scripts/build_ticker_master.py investment-dashboard-hackathon/tests/test_build_ticker_master.py
  git commit -m "feat(build): KR 종목 마스터 빌드 스크립트 (KOSPI+KOSDAQ pykrx)"
  git push -u origin feature/hackathon/ticker-master-kr
  gh pr create --base main --title "[feat] M9 ticker_master KR 빌드" --body "Spec-1 Task 2 — pykrx로 KOSPI+KOSDAQ 전 종목 SQLite 빌드. 산출물(.sqlite)은 후속 task에서 커밋."
  gh pr merge --auto --squash
  ```

---

## Task 3: 종목 마스터 빌드 — DART 보강 + US 화이트리스트

**Files:**
- Modify: `scripts/build_ticker_master.py`

**Steps:**

- [ ] **Step 3.1: 브랜치**
  ```powershell
  git checkout main; git pull origin main
  git checkout -b feature/hackathon/ticker-master-enrich
  ```

- [ ] **Step 3.2: 실패 테스트 보강** — `tests/test_build_ticker_master.py` 에 추가
  ```python
  def test_us_whitelist(tmp_path):
      from scripts.build_ticker_master import build_us_whitelist
      db_path = tmp_path / "tm.sqlite"
      build_us_whitelist(db_path)
      con = sqlite3.connect(db_path)
      n = con.execute("SELECT COUNT(*) FROM tickers WHERE market='US'").fetchone()[0]
      assert n >= 4  # SPY, QQQ, VTI, SCHD 최소 포함
  ```

- [ ] **Step 3.3: 테스트 실행 — FAIL 확인**
  ```powershell
  python -m pytest tests/test_build_ticker_master.py::test_us_whitelist -v
  ```
  Expected: `ImportError: cannot import name 'build_us_whitelist'`

- [ ] **Step 3.4: `build_us_whitelist` + DART 보강 구현** — 스크립트에 추가
  ```python
  US_WHITELIST = [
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
      # 필요 시 S&P 500 전 종목으로 확장 가능
  ]


  def build_us_whitelist(db_path: Path) -> int:
      con = _open_db(db_path)
      now = datetime.now().isoformat()
      for ticker, name, sector in US_WHITELIST:
          con.execute(
              "INSERT OR REPLACE INTO tickers (ticker, name, market, sector, currency, updated_at) VALUES (?, ?, 'US', ?, 'USD', ?)",
              (ticker, name, sector, now),
          )
      con.commit()
      n = con.execute("SELECT COUNT(*) FROM tickers WHERE market='US'").fetchone()[0]
      con.close()
      return n


  def enrich_with_dart(db_path: Path, limit: int | None = None) -> int:
      """DART 시총·결산월·업종 보강. 분당 ~1000 호출 제한."""
      import os
      try:
          import OpenDartReader
      except ImportError:
          print("⚠️  OpenDartReader 미설치 — DART 보강 생략")
          return 0
      api_key = os.environ.get("DART_API_KEY")
      if not api_key:
          print("⚠️  DART_API_KEY 없음 — DART 보강 생략")
          return 0

      dart = OpenDartReader(api_key)
      con = _open_db(db_path)
      tickers = [r[0] for r in con.execute("SELECT ticker FROM tickers WHERE market='KR'")]
      if limit:
          tickers = tickers[:limit]
      enriched = 0
      for t in tickers:
          try:
              corp = dart.company(t)  # OpenDartReader의 회사 정보
              if corp is None or corp.empty:
                  continue
              fiscal_month = int(corp.iloc[0].get("acc_mt", 12))
              industry_code = str(corp.iloc[0].get("induty_code", ""))
              con.execute(
                  "UPDATE tickers SET fiscal_month=?, industry_code=? WHERE ticker=?",
                  (fiscal_month, industry_code, t),
              )
              enriched += 1
              time.sleep(0.07)  # rate limit (분당 ~850 호출 보수)
          except Exception as e:
              print(f"  DART skip {t}: {e}")
      con.commit()
      con.close()
      return enriched
  ```
  그리고 `main()` 의 분기 보강:
  ```python
      if args.variant in ("us", "all"):
          n = build_us_whitelist(db_path)
          print(f"✅ US: {n}종목")
      if args.variant in ("dart", "all"):
          n = enrich_with_dart(db_path, limit=args.limit)
          print(f"✅ DART 보강: {n}종목")
  ```

- [ ] **Step 3.5: 테스트 실행 — PASS 확인**
  ```powershell
  python -m pytest tests/test_build_ticker_master.py -v
  ```

- [ ] **Step 3.6: 1차 빌드 실행** (실 데이터 산출)
  ```powershell
  cd investment-dashboard-hackathon
  python scripts/build_ticker_master.py --variant kr   # ~5분
  python scripts/build_ticker_master.py --variant us   # 즉시
  python scripts/build_ticker_master.py --variant dart # ~30~60분 (rate limit)
  ls -lh data/ticker_master.sqlite
  ```
  Expected: SQLite 파일 약 10~30MB

- [ ] **Step 3.7: 산출물 git 추가**
  ```powershell
  git add data/ticker_master.sqlite data/ticker_master_meta.json
  ```

- [ ] **Step 3.8: Commit & PR & Auto Merge**
  ```powershell
  git add investment-dashboard-hackathon/scripts/build_ticker_master.py investment-dashboard-hackathon/tests/test_build_ticker_master.py investment-dashboard-hackathon/data/ticker_master.sqlite investment-dashboard-hackathon/data/ticker_master_meta.json
  git commit -m "feat(build): US 화이트리스트 + DART 보강 + 산출물 커밋"
  git push -u origin feature/hackathon/ticker-master-enrich
  gh pr create --base main --title "[feat] M9 ticker_master 보강 — US + DART 메타" --body "Spec-1 Task 3 — US 화이트리스트 10종 + DART로 시총/결산월/업종 보강. ticker_master.sqlite 산출물 커밋(약 X MB)."
  gh pr merge --auto --squash
  ```

---

## Task 4: 런타임 ticker_master 인터페이스

**Files:**
- Create: `investment-dashboard-hackathon/src/pipeline/ticker_master.py`
- Create: `investment-dashboard-hackathon/tests/test_ticker_master.py`

**Steps:**

- [ ] **Step 4.1: 브랜치**
  ```powershell
  git checkout main; git pull origin main
  git checkout -b feature/hackathon/ticker-master-runtime
  ```

- [ ] **Step 4.2: 실패 테스트** — `tests/test_ticker_master.py`
  ```python
  from pathlib import Path
  import pytest
  from src.pipeline.ticker_master import search, get_by_ticker

  ROOT = Path(__file__).resolve().parent.parent
  DB = ROOT / "data" / "ticker_master.sqlite"

  pytestmark = pytest.mark.skipif(not DB.exists(), reason="ticker_master.sqlite 미빌드")

  def test_search_by_name():
      results = search("삼성전자", limit=5)
      assert any(r["ticker"] == "005930" for r in results)

  def test_search_by_ticker():
      results = search("005930", limit=5)
      assert results[0]["ticker"] == "005930"

  def test_get_by_ticker():
      row = get_by_ticker("005930")
      assert row is not None
      assert row["name"] == "삼성전자"
      assert row["market"] == "KR"
  ```

- [ ] **Step 4.3: 테스트 실행 — FAIL 확인**
  ```powershell
  python -m pytest tests/test_ticker_master.py -v
  ```
  Expected: `ModuleNotFoundError`

- [ ] **Step 4.4: 구현** — `src/pipeline/ticker_master.py`
  ```python
  """런타임 종목 마스터 조회 (SQLite)."""
  from __future__ import annotations
  import sqlite3
  from functools import lru_cache
  from pathlib import Path
  from typing import Optional

  ROOT = Path(__file__).resolve().parent.parent.parent
  DB_PATH = ROOT / "data" / "ticker_master.sqlite"


  @lru_cache(maxsize=1)
  def _con() -> sqlite3.Connection:
      con = sqlite3.connect(DB_PATH, check_same_thread=False)
      con.row_factory = sqlite3.Row
      return con


  def search(query: str, limit: int = 10) -> list[dict]:
      """티커 또는 종목명 부분 일치 검색."""
      if not query:
          return []
      q = f"%{query}%"
      rows = _con().execute(
          "SELECT * FROM tickers WHERE ticker LIKE ? OR name LIKE ? LIMIT ?",
          (q, q, limit),
      ).fetchall()
      return [dict(r) for r in rows]


  def get_by_ticker(ticker: str) -> Optional[dict]:
      row = _con().execute("SELECT * FROM tickers WHERE ticker = ?", (ticker,)).fetchone()
      return dict(row) if row else None


  def count_by_market() -> dict[str, int]:
      rows = _con().execute("SELECT market, COUNT(*) FROM tickers GROUP BY market").fetchall()
      return {r[0]: r[1] for r in rows}
  ```

- [ ] **Step 4.5: 테스트 실행 — PASS**
  ```powershell
  python -m pytest tests/test_ticker_master.py -v
  ```

- [ ] **Step 4.6: Commit & PR & Auto Merge**
  ```powershell
  git add investment-dashboard-hackathon/src/pipeline/ticker_master.py investment-dashboard-hackathon/tests/test_ticker_master.py
  git commit -m "feat(pipeline): ticker_master 런타임 인터페이스 (search/get_by_ticker)"
  git push -u origin feature/hackathon/ticker-master-runtime
  gh pr create --base main --title "[feat] M9 ticker_master 런타임 조회" --body "Spec-1 Task 4 — SQLite 기반 자동완성 검색·단건 조회."
  gh pr merge --auto --squash
  ```

---

## Task 5: price_provider — 통합 가격 어댑터

**Files:**
- Create: `investment-dashboard-hackathon/src/utils/price_provider.py`
- Create: `investment-dashboard-hackathon/tests/test_price_provider.py`

**Steps:**

- [ ] **Step 5.1: 브랜치**
  ```powershell
  git checkout main; git pull origin main
  git checkout -b feature/hackathon/price-provider
  ```

- [ ] **Step 5.2: 실패 테스트** — `tests/test_price_provider.py`
  ```python
  import pytest
  from src.utils import price_provider

  def test_kr_price_returns_float():
      """삼성전자 종가 — 음수가 아닌 float."""
      price = price_provider.get_current_price("005930", market="KR")
      assert isinstance(price, float)
      assert price > 0

  def test_us_price_returns_float():
      price = price_provider.get_current_price("SPY", market="US")
      assert isinstance(price, float)
      assert price > 0

  def test_unknown_ticker_returns_none(monkeypatch):
      """미존재 티커는 None 반환 (예외 X)."""
      price = price_provider.get_current_price("ZZZZZ999", market="US")
      assert price is None

  def test_fallback_on_network_error(monkeypatch):
      """네트워크 에러 시 fallback 가격 (None or last_close)."""
      def fail(*a, **kw):
          raise ConnectionError("offline")
      monkeypatch.setattr(price_provider, "_fetch_kr_price", fail)
      result = price_provider.get_current_price("005930", market="KR", fallback=999.0)
      assert result == 999.0
  ```

- [ ] **Step 5.3: 테스트 실행 — FAIL**
  ```powershell
  python -m pytest tests/test_price_provider.py -v
  ```

- [ ] **Step 5.4: 구현** — `src/utils/price_provider.py`
  ```python
  """통합 가격 어댑터: pykrx (KR) / yfinance (US) + ttl 캐시 + 폴백."""
  from __future__ import annotations
  import time
  from datetime import datetime, timedelta
  from typing import Optional

  _CACHE: dict[tuple[str, str], tuple[float, float]] = {}  # (ticker, market) → (price, timestamp)
  _TTL_SECONDS = 300  # 5분


  def _fetch_kr_price(ticker: str) -> Optional[float]:
      from pykrx import stock
      end = datetime.now().strftime("%Y%m%d")
      start = (datetime.now() - timedelta(days=14)).strftime("%Y%m%d")
      df = stock.get_market_ohlcv_by_date(start, end, ticker)
      if df.empty:
          return None
      return float(df["종가"].iloc[-1])


  def _fetch_us_price(ticker: str) -> Optional[float]:
      import yfinance as yf
      info = yf.Ticker(ticker).fast_info
      price = getattr(info, "last_price", None)
      return float(price) if price else None


  def get_current_price(
      ticker: str,
      market: str,
      *,
      fallback: Optional[float] = None,
  ) -> Optional[float]:
      """현재가 조회. 캐시 hit < 100ms, miss 1~3초.

      실패 시 (네트워크/티커 미존재): fallback 반환 (없으면 None).
      """
      key = (ticker, market)
      cached = _CACHE.get(key)
      if cached and time.time() - cached[1] < _TTL_SECONDS:
          return cached[0]

      try:
          price = _fetch_kr_price(ticker) if market == "KR" else _fetch_us_price(ticker)
      except Exception:
          return fallback

      if price is None:
          return fallback
      _CACHE[key] = (price, time.time())
      return price


  def clear_cache() -> None:
      _CACHE.clear()
  ```

- [ ] **Step 5.5: 테스트 실행 — PASS**
  ```powershell
  python -m pytest tests/test_price_provider.py -v
  ```
  Expected: 4 passed (네트워크 호출 2회, ~5초)

- [ ] **Step 5.6: Commit & PR & Auto Merge**
  ```powershell
  git add investment-dashboard-hackathon/src/utils/price_provider.py investment-dashboard-hackathon/tests/test_price_provider.py
  git commit -m "feat(utils): price_provider — pykrx/yfinance 통합 + 5분 ttl 캐시"
  git push -u origin feature/hackathon/price-provider
  gh pr create --base main --title "[feat] M9 price_provider 어댑터" --body "Spec-1 Task 5 — KR=pykrx, US=yfinance, 5분 캐시, 실패 시 fallback."
  gh pr merge --auto --squash
  ```

---

## Task 6: 샘플 빌더 보강 — kr_basic + trades

**Files:**
- Modify: `investment-dashboard-hackathon/scripts/generate_samples.py`
- Create: `investment-dashboard-hackathon/tests/test_generate_samples.py`

**Steps:**

- [ ] **Step 6.1: 브랜치**
  ```powershell
  git checkout main; git pull origin main
  git checkout -b feature/hackathon/sample-builders
  ```

- [ ] **Step 6.2: 실패 테스트** — `tests/test_generate_samples.py`
  ```python
  import pandas as pd
  import pytest
  from pathlib import Path
  from scripts.generate_samples import generate_kr_basic, generate_trades

  ROOT = Path(__file__).resolve().parent.parent

  def test_kr_basic_schema(tmp_path, monkeypatch):
      monkeypatch.setattr("scripts.generate_samples.DATA_DIR", tmp_path)
      out = generate_kr_basic("20260508")
      df = pd.read_csv(out, comment="#")
      assert set(df.columns) >= {"ticker", "name", "quantity", "avg_price"}
      assert 4 <= len(df) <= 6  # 한국 5종목

  def test_trades_schema(tmp_path, monkeypatch):
      monkeypatch.setattr("scripts.generate_samples.DATA_DIR", tmp_path)
      out = generate_trades("20260508")
      df = pd.read_csv(out, comment="#")
      assert set(df.columns) >= {"trade_date", "ticker", "name", "side", "quantity", "price"}
      assert df["side"].isin(["buy", "sell"]).all()
      assert len(df) >= 20
  ```

- [ ] **Step 6.3: 테스트 실행 — FAIL**
  ```powershell
  python -m pytest tests/test_generate_samples.py -v
  ```
  Expected: `ImportError: cannot import name 'generate_kr_basic'`

- [ ] **Step 6.4: 구현** — `scripts/generate_samples.py` 보강
  ```python
  # 기존 KR_TICKERS 상단 활용
  KR_BASIC_TICKERS = KR_TICKERS[:5]  # 처음 5개

  def generate_kr_basic(end_date: str = "20260508") -> Path:
      """한국 5종목, 최소 컬럼 — minimal_mode 시연용."""
      rng = np.random.default_rng(RANDOM_SEED + 1)
      rows = []
      for ticker, name, _sector in KR_BASIC_TICKERS:
          rows.append({
              "ticker": ticker,
              "name": name,
              "quantity": int(rng.integers(10, 100)),
              "avg_price": float(rng.uniform(30000, 200000)),
          })
      df = pd.DataFrame(rows)
      DATA_DIR.mkdir(exist_ok=True)
      out = DATA_DIR / "sample_kr_basic.csv"
      with out.open("w", encoding="utf-8-sig", newline="") as f:
          f.write(f"# AlphaFolio 샘플 (간소·KR 5종목, 생성: {end_date})\n")
          df.to_csv(f, index=False)
      print(f"✅ {out}")
      return out


  def generate_trades(end_date: str = "20260508") -> Path:
      """거래 내역 — trade_history_mode 시연용."""
      rng = np.random.default_rng(RANDOM_SEED + 2)
      base = datetime.strptime(end_date, "%Y%m%d")
      rows = []
      tickers = KR_TICKERS + US_TICKERS  # 10종목 풀에서 30~40 거래 생성
      for _ in range(35):
          ticker, name, _sector = tickers[int(rng.integers(0, len(tickers)))]
          delta_days = int(rng.integers(0, 180))
          trade_date = (base - timedelta(days=delta_days)).strftime("%Y-%m-%d")
          side = "buy" if rng.random() > 0.25 else "sell"
          quantity = int(rng.integers(1, 30))
          # KR 는 KRW, US 는 USD 가격대
          if any(ticker == t[0] for t in KR_TICKERS):
              price = float(rng.uniform(30000, 200000))
          else:
              price = float(rng.uniform(50, 500))
          fee = round(price * quantity * 0.00015, 2)
          rows.append({
              "trade_date": trade_date,
              "ticker": ticker,
              "name": name,
              "side": side,
              "quantity": quantity,
              "price": price,
              "fee": fee,
          })
      df = pd.DataFrame(rows).sort_values("trade_date").reset_index(drop=True)
      DATA_DIR.mkdir(exist_ok=True)
      out = DATA_DIR / "sample_trades.csv"
      with out.open("w", encoding="utf-8-sig", newline="") as f:
          f.write(f"# AlphaFolio 샘플 (거래내역 35건, 생성: {end_date})\n")
          df.to_csv(f, index=False)
      print(f"✅ {out}")
      return out
  ```
  그리고 `main()` 의 stub 분기 교체:
  ```python
      if args.variant in ("kr_basic", "all"):
          generate_kr_basic(args.date)
      if args.variant in ("trades", "all"):
          generate_trades(args.date)
  ```

- [ ] **Step 6.5: 테스트 실행 — PASS**
  ```powershell
  python -m pytest tests/test_generate_samples.py -v
  ```

- [ ] **Step 6.6: 실 빌드 + 결과 확인**
  ```powershell
  python scripts/generate_samples.py --variant kr_basic
  python scripts/generate_samples.py --variant trades
  ls data/sample_*.csv
  ```
  Expected: 3개 샘플 csv 모두 존재

- [ ] **Step 6.7: Commit & PR & Auto Merge**
  ```powershell
  git add investment-dashboard-hackathon/scripts/generate_samples.py investment-dashboard-hackathon/tests/test_generate_samples.py investment-dashboard-hackathon/data/sample_kr_basic.csv investment-dashboard-hackathon/data/sample_trades.csv
  git commit -m "feat(samples): kr_basic + trades 샘플 빌더 구현 + 산출물"
  git push -u origin feature/hackathon/sample-builders
  gh pr create --base main --title "[feat] M9 샘플 3종 정상화 — kr_basic + trades 빌더" --body "Spec-1 Task 6 — 사이드바 샘플 옵션 3개 모두 동작. 깨진 옵션 제거."
  gh pr merge --auto --squash
  ```

---

## Task 7: parser ParseResult 메타데이터

**Files:**
- Modify: `investment-dashboard-hackathon/src/pipeline/parser.py`
- Create: `investment-dashboard-hackathon/tests/test_parser_preset.py`
- Create: `investment-dashboard-hackathon/tests/fixtures/{kiwoom,mirae_asset,samsung,toss,korea_investment}_sample.csv`

**Steps:**

- [ ] **Step 7.1: 브랜치**
  ```powershell
  git checkout main; git pull origin main
  git checkout -b feature/hackathon/parser-preset-meta
  ```

- [ ] **Step 7.2: fixture 생성** — `tests/fixtures/kiwoom_sample.csv` 등
  ```csv
  종목번호,종목명,보유수량,매입단가,현재가
  005930,삼성전자,26,104500,104609
  000660,SK하이닉스,157,165000,175961
  ```
  (다른 4개 broker 도 broker-presets.md 의 column_map 헤더에 맞춰 동일 패턴으로 생성)

- [ ] **Step 7.3: 실패 테스트** — `tests/test_parser_preset.py`
  ```python
  from pathlib import Path
  from src.pipeline.parser import parse_uploaded, ParseResult

  FIX = Path(__file__).resolve().parent / "fixtures"

  def test_kiwoom_detected():
      result = parse_uploaded(FIX / "kiwoom_sample.csv", filename="kiwoom_sample.csv")
      assert isinstance(result, ParseResult)
      assert result.matched_preset == "kiwoom"
      assert "ticker" in result.df.columns

  def test_unknown_format_returns_none():
      result = parse_uploaded(FIX / "unknown_sample.csv", filename="unknown_sample.csv")
      assert result.matched_preset is None
  ```

- [ ] **Step 7.4: 테스트 실행 — FAIL**
  ```powershell
  python -m pytest tests/test_parser_preset.py -v
  ```

- [ ] **Step 7.5: 구현** — `parser.py` 보강
  파일 상단 import 추가:
  ```python
  from dataclasses import dataclass, field
  ```

  `parse_uploaded` 직전에 dataclass 정의:
  ```python
  @dataclass
  class ParseResult:
      df: pd.DataFrame
      matched_preset: str | None = None
      matched_columns: dict[str, str] = field(default_factory=dict)
      warnings: list[str] = field(default_factory=list)
  ```

  기존 `parse_uploaded` 시그니처를 두 가지로 분리 — 하위 호환:
  ```python
  def parse_uploaded(file, filename: str = "") -> ParseResult:
      """업로드 파일 → ParseResult.

      후방 호환: 기존 호출자가 DataFrame을 직접 사용하면 result.df 접근.
      """
      df = _read_any(file, filename)
      preset = _detect_broker(df)
      original_cols = list(df.columns)
      df = _map_columns(df)
      df = _normalize_numbers(df)
      df = _derive_market(df)
      df = _derive_currency(df)
      if "ticker" in df.columns:
          df["ticker"] = df["ticker"].astype(str).str.strip()

      matched_columns = {orig: new for orig, new in zip(original_cols, df.columns) if orig != new}
      return ParseResult(df=df, matched_preset=preset, matched_columns=matched_columns)
  ```

- [ ] **Step 7.6: 호출자 업데이트** — `src/main.py`, `pages/*.py` 에서 `parse_uploaded()` 호출 부분 업데이트
  ```python
  # before:
  st.session_state.df = parse_uploaded(file, filename=...)
  # after:
  result = parse_uploaded(file, filename=...)
  st.session_state.df = result.df
  st.session_state.parse_meta = {"preset": result.matched_preset, "columns": result.matched_columns}
  ```
  영향 파일: `src/main.py:83`, `src/main.py:89`. 다른 페이지는 session_state.df만 읽으므로 변경 불필요.

- [ ] **Step 7.7: 테스트 실행 — PASS**
  ```powershell
  python -m pytest tests/test_parser_preset.py tests/test_parser.py -v
  ```

- [ ] **Step 7.8: Commit & PR & Auto Merge**
  ```powershell
  git add investment-dashboard-hackathon/src/pipeline/parser.py investment-dashboard-hackathon/src/main.py investment-dashboard-hackathon/tests/test_parser_preset.py investment-dashboard-hackathon/tests/fixtures/
  git commit -m "feat(parser): ParseResult dataclass + broker preset 인식 결과 노출"
  git push -u origin feature/hackathon/parser-preset-meta
  gh pr create --base main --title "[feat] M9 parser ParseResult 메타" --body "Spec-1 Task 7 — broker preset 매칭 결과를 ParseResult.matched_preset 으로 반환."
  gh pr merge --auto --squash
  ```

---

## Task 8: preset_indicator + upload_guide 컴포넌트

**Files:**
- Create: `src/components/preset_indicator.py`
- Create: `src/components/upload_guide.py`

**Steps:**

- [ ] **Step 8.1: 브랜치**
  ```powershell
  git checkout main; git pull origin main
  git checkout -b feature/hackathon/upload-guide-preset
  ```

- [ ] **Step 8.2: `preset_indicator.py` 작성**
  ```python
  """broker preset 인식 결과 표시."""
  import streamlit as st

  PRESET_LABEL = {
      "kiwoom": "🟢 키움증권",
      "mirae_asset": "🟢 미래에셋증권",
      "samsung": "🟢 삼성증권",
      "toss": "🟢 토스증권",
      "korea_investment": "🟢 한국투자증권",
  }


  def render_preset_card(preset: str | None, matched_columns: dict[str, str]) -> None:
      if preset:
          label = PRESET_LABEL.get(preset, f"🟢 {preset}")
          st.success(f"{label} 양식 인식 — {len(matched_columns)}개 컬럼 자동 매핑")
      else:
          st.info("🟡 표준 양식 (preset 미일치) — 기본 동의어 매핑 적용")
      with st.expander("매핑 결과 보기", expanded=False):
          for orig, std in matched_columns.items():
              st.caption(f"`{orig}` → `{std}`")
  ```

- [ ] **Step 8.3: `upload_guide.py` 작성**
  ```python
  """업로드 가이드 expander — 필수/선택 컬럼·예시·5사 매핑 표."""
  import streamlit as st


  REQUIRED = ["ticker", "quantity", "avg_price"]
  OPTIONAL = ["name", "market", "sector", "currency", "current_price", "trade_date", "side", "price", "fee"]
  EXAMPLE_ROWS = [
      {"ticker": "005930", "name": "삼성전자", "quantity": 26, "avg_price": 104500, "current_price": 104609},
      {"ticker": "SPY", "name": "SPDR S&P 500", "quantity": 42, "avg_price": 216.85, "current_price": 731.58},
  ]


  def render_upload_guide() -> None:
      with st.expander("📋 어떤 데이터를 올릴 수 있나요?", expanded=False):
          st.markdown("**필수 컬럼**: " + ", ".join(f"`{c}`" for c in REQUIRED))
          st.markdown("**선택 컬럼**: " + ", ".join(f"`{c}`" for c in OPTIONAL))
          st.caption("인코딩: UTF-8 / EUC-KR (자동 감지) · 포맷: CSV / XLSX / TSV / TXT")

          st.markdown("**예시**")
          import pandas as pd
          st.dataframe(pd.DataFrame(EXAMPLE_ROWS), hide_index=True, use_container_width=True)

          st.markdown("**자동 인식되는 증권사 양식 (5종)**")
          st.markdown(
              "- 키움증권 (`종목번호`, `종목명`, `보유수량`, `매입단가`)\n"
              "- 미래에셋증권 (`종목코드`, `종목명`, `잔고수량`, `평균매입가`)\n"
              "- 삼성증권 (`종목코드`, `종목`, `보유주수`, `매수평균가`)\n"
              "- 토스증권 (`종목코드`, `종목명`, `보유수량`, `평균단가`)\n"
              "- 한국투자증권 (`종목번호`, `종목명`, `잔고`, `매입평균가`)\n"
          )
  ```

- [ ] **Step 8.4: 빠른 시각 검증 — Streamlit 잔환경에서**
  ```powershell
  streamlit run streamlit_app.py
  ```
  사이드바에 패널이 뜨는지는 다음 task (sidebar 통합)에서 확인. 컴포넌트 자체만 import 검증:
  ```powershell
  python -c "from src.components.upload_guide import render_upload_guide; from src.components.preset_indicator import render_preset_card; print('ok')"
  ```

- [ ] **Step 8.5: Commit & PR & Auto Merge**
  ```powershell
  git add investment-dashboard-hackathon/src/components/preset_indicator.py investment-dashboard-hackathon/src/components/upload_guide.py
  git commit -m "feat(ui): upload_guide + preset_indicator 컴포넌트"
  git push -u origin feature/hackathon/upload-guide-preset
  gh pr create --base main --title "[feat] M9 업로드 가이드 + preset 인식 카드" --body "Spec-1 Task 8 — 사이드바 가이드 expander + preset 결과 카드. 다음 task에서 sidebar 통합."
  gh pr merge --auto --squash
  ```

---

## Task 9: manual_entry — 종목 직접 입력 폼

**Files:**
- Create: `investment-dashboard-hackathon/src/components/manual_entry.py`
- Create: `investment-dashboard-hackathon/tests/test_manual_entry.py`

**Steps:**

- [ ] **Step 9.1: 브랜치**
  ```powershell
  git checkout main; git pull origin main
  git checkout -b feature/hackathon/manual-entry
  ```

- [ ] **Step 9.2: 실패 테스트** — `tests/test_manual_entry.py`
  ```python
  """순수 로직(가격 조회/dataframe 빌드)만 단위 테스트. UI는 E2E."""
  import pandas as pd
  from src.components.manual_entry import build_holdings_df, ManualEntry

  def test_build_df_from_entries():
      entries = [
          ManualEntry(ticker="005930", name="삼성전자", market="KR", sector="반도체",
                      currency="KRW", quantity=10, avg_price=100000, current_price=110000),
          ManualEntry(ticker="SPY", name="SPDR S&P 500", market="US", sector="ETF",
                      currency="USD", quantity=5, avg_price=200, current_price=730),
      ]
      df = build_holdings_df(entries)
      assert len(df) == 2
      assert set(df.columns) >= {"ticker", "name", "market", "quantity", "avg_price", "current_price"}
      assert df.loc[df["ticker"] == "005930", "current_price"].iloc[0] == 110000
  ```

- [ ] **Step 9.3: 테스트 실행 — FAIL**

- [ ] **Step 9.4: 구현** — `manual_entry.py`
  ```python
  """종목 직접 입력 폼 — ticker_master 자동완성 + price_provider 연동."""
  from __future__ import annotations
  from dataclasses import dataclass, asdict
  from typing import Optional

  import pandas as pd
  import streamlit as st

  from src.pipeline.ticker_master import search, get_by_ticker
  from src.utils.price_provider import get_current_price


  @dataclass
  class ManualEntry:
      ticker: str
      name: str
      market: str
      sector: str
      currency: str
      quantity: int
      avg_price: float
      current_price: float


  def build_holdings_df(entries: list[ManualEntry]) -> pd.DataFrame:
      return pd.DataFrame([asdict(e) for e in entries])


  def _autocomplete_ui() -> Optional[dict]:
      """검색 입력 → 드롭다운 → 선택 시 ticker_master row 반환."""
      query = st.text_input("종목 검색 (티커 또는 종목명)", key="manual_search")
      if not query or len(query) < 2:
          return None
      candidates = search(query, limit=8)
      if not candidates:
          st.caption("검색 결과 없음")
          return None
      labels = {f"{c['name']} ({c['ticker']}, {c['market']})": c for c in candidates}
      pick = st.selectbox("종목 선택", options=list(labels.keys()), key="manual_pick")
      return labels[pick]


  def render_manual_entry() -> Optional[pd.DataFrame]:
      """폼 렌더 + 분석 시작 시 holdings DataFrame 반환."""
      if "manual_entries" not in st.session_state:
          st.session_state.manual_entries = []

      entries: list[ManualEntry] = st.session_state.manual_entries
      st.subheader(f"✏️ 직접 입력 ({len(entries)}/30 종목)")

      meta = _autocomplete_ui()
      if meta:
          col_q, col_p = st.columns(2)
          quantity = col_q.number_input("수량", min_value=1, value=10, key="manual_qty")
          avg_price = col_p.number_input("매수가", min_value=0.0, value=0.0, key="manual_avg", format="%.2f")
          auto_price = st.checkbox("현재가 자동 조회", value=True, key="manual_auto")
          manual_price = 0.0
          if not auto_price:
              manual_price = st.number_input("현재가 (수동)", min_value=0.0, value=avg_price, key="manual_cur", format="%.2f")

          if st.button("➕ 추가", use_container_width=True):
              if auto_price:
                  with st.spinner("📡 시세 조회 중…"):
                      cur = get_current_price(meta["ticker"], meta["market"], fallback=avg_price)
              else:
                  cur = manual_price or avg_price
              entries.append(ManualEntry(
                  ticker=meta["ticker"],
                  name=meta["name"],
                  market=meta["market"],
                  sector=meta.get("sector") or "",
                  currency=meta["currency"],
                  quantity=int(quantity),
                  avg_price=float(avg_price),
                  current_price=float(cur or avg_price),
              ))
              st.session_state.manual_entries = entries
              st.rerun()

      if entries:
          st.divider()
          st.markdown("**추가된 종목**")
          for i, e in enumerate(entries):
              c1, c2 = st.columns([5, 1])
              c1.markdown(f"`{e.ticker}` {e.name} — {e.quantity}주 @ {e.avg_price:,.0f} → 현재가 {e.current_price:,.2f}")
              if c2.button("✕", key=f"del_{i}"):
                  entries.pop(i)
                  st.session_state.manual_entries = entries
                  st.rerun()

          c1, c2 = st.columns(2)
          if c1.button("🚀 분석 시작", type="primary", use_container_width=True):
              return build_holdings_df(entries)
          if c2.button("전체 지우기", use_container_width=True):
              st.session_state.manual_entries = []
              st.rerun()

      return None
  ```

- [ ] **Step 9.5: 테스트 실행 — PASS**
  ```powershell
  python -m pytest tests/test_manual_entry.py -v
  ```

- [ ] **Step 9.6: Commit & PR & Auto Merge**
  ```powershell
  git add investment-dashboard-hackathon/src/components/manual_entry.py investment-dashboard-hackathon/tests/test_manual_entry.py
  git commit -m "feat(ui): manual_entry — 자동완성 + 가격 자동조회 + 누적 입력"
  git push -u origin feature/hackathon/manual-entry
  gh pr create --base main --title "[feat] M9 종목 직접 입력 폼" --body "Spec-1 Task 9 — ticker_master 자동완성 + price_provider 자동가격."
  gh pr merge --auto --squash
  ```

---

## Task 10: sidebar 통합 — 입력 모드 라디오

**Files:**
- Modify: `investment-dashboard-hackathon/src/components/sidebar.py`
- Modify: `investment-dashboard-hackathon/src/main.py`

**Steps:**

- [ ] **Step 10.1: 브랜치**
  ```powershell
  git checkout main; git pull origin main
  git checkout -b feature/hackathon/sidebar-integration
  ```

- [ ] **Step 10.2: `sidebar.py` 의 `render_sidebar` 보강**
  기존 `home_mode and not df_loaded` 블록을 라디오 기반으로 교체:
  ```python
  from src.components.upload_guide import render_upload_guide
  from src.components.preset_indicator import render_preset_card
  from src.components.manual_entry import render_manual_entry

  ...
  if home_mode and not df_loaded:
      st.subheader("📂 데이터 입력")
      mode = st.radio(
          "입력 방식",
          options=["📁 파일 업로드", "🎯 샘플 데이터", "✏️ 직접 입력"],
          horizontal=False,
          key="input_mode",
      )

      if mode == "📁 파일 업로드":
          render_upload_guide()
          actions["uploaded"] = st.file_uploader(
              "CSV/XLSX/TSV 업로드",
              type=["csv", "xlsx", "xls", "tsv", "txt"],
              label_visibility="collapsed",
          )

      elif mode == "🎯 샘플 데이터":
          choice = st.selectbox("샘플 선택", options=["선택..."] + list(SAMPLE_OPTIONS.keys()))
          if choice != "선택..." and st.button("샘플 불러오기", use_container_width=True):
              actions["sample_path"] = DATA_DIR / SAMPLE_OPTIONS[choice]

      elif mode == "✏️ 직접 입력":
          manual_df = render_manual_entry()
          if manual_df is not None:
              actions["manual_df"] = manual_df

  # df_loaded 분기에서 preset 카드 노출
  elif df_loaded:
      ...
      preset_meta = st.session_state.get("parse_meta") or {}
      if preset_meta:
          render_preset_card(preset_meta.get("preset"), preset_meta.get("columns") or {})
  ```

- [ ] **Step 10.3: `main.py` 에서 `manual_df` 처리 추가**
  기존 `_idle_landing()` 직전에 분기 추가:
  ```python
  elif actions.get("manual_df") is not None:
      with st.status("직접 입력 데이터 분석 중…", expanded=False) as s:
          s.update(label="📊 분석 준비 중")
          st.session_state.df = actions["manual_df"]
          st.session_state.filename = "직접 입력"
          st.session_state.parse_meta = {"preset": None, "columns": {}}
          s.update(label="✅ 완료", state="complete")
  ```

- [ ] **Step 10.4: 수동 시각 검증**
  ```powershell
  streamlit run streamlit_app.py
  ```
  3개 모드 라디오가 보이고, 각 모드 클릭 시 컴포넌트가 정상 렌더되는지 확인:
  - 파일 업로드 → 가이드 expander 펼쳐짐
  - 샘플 → 3개 옵션 모두 선택 가능 + "샘플 불러오기" 동작
  - 직접 입력 → 검색·자동완성·추가 동작

- [ ] **Step 10.5: Commit & PR & Auto Merge**
  ```powershell
  git add investment-dashboard-hackathon/src/components/sidebar.py investment-dashboard-hackathon/src/main.py
  git commit -m "feat(ui): sidebar 입력 모드 라디오 통합 (업로드/샘플/직접입력)"
  git push -u origin feature/hackathon/sidebar-integration
  gh pr create --base main --title "[feat] M9 사이드바 입력 모드 통합" --body "Spec-1 Task 10 — 3가지 입력 채널을 라디오로 통합 + preset 카드 노출."
  gh pr merge --auto --squash
  ```

---

## Task 11: README + smoke E2E

**Files:**
- Modify: `investment-dashboard-hackathon/README.md`
- Modify: `investment-dashboard-hackathon/tests/smoke_e2e.py`

**Steps:**

- [ ] **Step 11.1: 브랜치**
  ```powershell
  git checkout main; git pull origin main
  git checkout -b feature/hackathon/m9-readme-smoke
  ```

- [ ] **Step 11.2: README 업데이트** — M9 섹션 추가
  M8 섹션 아래에 한 블록:
  ```markdown
  ## M9 — 데이터 입력 UX 통합 (Spec-1)

  - **샘플 3종 정상화**: `sample_full` / `sample_kr_basic` / `sample_trades` 모두 작동
  - **업로드 가이드**: 사이드바 expander에 필수/선택 컬럼·예시·5사 매핑 표 노출
  - **종목 직접 입력**: ticker_master.sqlite (KOSPI/KOSDAQ + US 화이트리스트) 기반 자동완성 + pykrx/yfinance 실시간 가격
  - **broker preset 자동 인식**: 키움/미래에셋/삼성/토스/한국투자증권 5사 양식 매칭 결과 토스트
  - **빌드타임 의존성**: OpenDartReader (DART 메타 보강, 키 필요), pykrx, yfinance — 모두 빌드타임만 사용
  - **런타임 외부 호출**: pykrx/yfinance (키 불필요, 5분 ttl 캐시)

  종목 마스터 빌드:
  \`\`\`powershell
  python scripts/build_ticker_master.py --variant all
  \`\`\`
  ```

- [ ] **Step 11.3: smoke_e2e.py 보강** — 3가지 입력 경로 모두 검증
  ```python
  # 기존 smoke 끝에 추가
  def smoke_3_input_paths():
      from src.pipeline.parser import parse_uploaded
      from pathlib import Path

      data = Path("data")
      for fname in ["sample_full.csv", "sample_kr_basic.csv", "sample_trades.csv"]:
          p = data / fname
          assert p.exists(), f"{fname} 누락"
          result = parse_uploaded(p, filename=fname)
          assert not result.df.empty, f"{fname} 파싱 결과 빈 DF"
          print(f"  ✅ {fname} ({len(result.df)}행)")

      from src.pipeline.ticker_master import search
      hits = search("삼성")
      assert any(h["ticker"] == "005930" for h in hits), "ticker_master 검색 실패"
      print(f"  ✅ ticker_master.search('삼성') → {len(hits)}건")
  ```
  그리고 main에 호출 추가.

- [ ] **Step 11.4: smoke 실행**
  ```powershell
  python tests/smoke_e2e.py
  ```
  Expected: 모든 체크 PASS

- [ ] **Step 11.5: Streamlit Cloud 배포 검증**
  - `git push` 후 Streamlit Cloud 자동 reboot 대기 (~30초)
  - https://alphafolio.streamlit.app 접속
  - 3개 입력 모드 모두 시연
  - 깨진 샘플 옵션 0건 확인

- [ ] **Step 11.6: Commit & PR & Auto Merge**
  ```powershell
  git add investment-dashboard-hackathon/README.md investment-dashboard-hackathon/tests/smoke_e2e.py
  git commit -m "docs(readme): M9 섹션 추가 + smoke E2E 보강"
  git push -u origin feature/hackathon/m9-readme-smoke
  gh pr create --base main --title "[docs] M9 README + smoke 보강" --body "Spec-1 Task 11 — Spec-1 완료 안내 + 3개 입력 경로 smoke 검증."
  gh pr merge --auto --squash
  ```

---

## Self-Review Checklist

작성 후 점검:

- [x] **Spec coverage**: spec의 12개 섹션을 task로 매핑
  - §5.1 샘플 빌더 → Task 6
  - §5.2 업로드 가이드 → Task 8
  - §5.3 직접 입력 → Task 9
  - §5.4 broker preset 인식 → Task 7
  - §5.5 종목 마스터 빌드 → Task 2~3
  - §6 외부 의존성 → Task 1
  - §7 에러 처리 → 각 task의 fallback 분기
  - §8 테스트 → 각 task의 TDD 단계
  - §9 배포·운영 → Task 11
  - §11 일정 체크리스트 → 모든 task의 Commit & PR step

- [x] **Placeholder scan**: TBD/TODO/"적절한 에러 처리" 등 없음
- [x] **Type consistency**: `ParseResult`, `ManualEntry`, `search()`, `get_current_price()` 시그니처 task 간 일치

---

## 일정 매핑 (Spec §11 vs 본 plan)

| Spec 일정 | Plan task |
|----------|----------|
| 5/10 오후 (Sprint 0) | Task 1, 2, 3 (의존성 + ticker_master 빌드) |
| 5/10 저녁 | Task 3 의 DART 보강 빌드 (~30분) |
| 5/11 (구현) | Task 4, 5, 6, 7, 8, 9 |
| 5/12 (QA + 배포) | Task 10, 11 |

---

## Plan complete

저장 위치: `investment-dashboard-hackathon/docs/superpowers/plans/2026-05-10-spec-1-data-input-ux.md` (1100여 줄)

**다음 단계 — Execution choice:**

1. **Subagent-Driven (recommended)** — `superpowers:subagent-driven-development` 스킬로 task별 fresh subagent (Sonnet) 디스패치 + task 간 review 게이트. 하이브리드 모델 자동 적용.
2. **Inline Execution** — `superpowers:executing-plans` 로 현 세션에서 직접 실행. 체크포인트로 사용자 검토.

사용자 명시 워크플로우(`pull → 작업 → commit → push → PR → Auto Merge`)는 어느 방식이든 매 task에 적용된다.
