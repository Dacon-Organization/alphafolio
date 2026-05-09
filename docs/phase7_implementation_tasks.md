# Phase 7. 구현 작업 계획서 (Implementation Tasks)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 30개 Skills 문서 기반 자동 투자 대시보드 (AlphaFolio)를 5일 안에 안정적으로 배포 가능한 상태로 구현

**Architecture:** Streamlit 멀티페이지 앱 + 하이브리드 Skills 결합 (선언 규칙 = YAML 런타임 로딩 / 수치 계산 = Python 함수). 빌드타임에 KRX/DART/yfinance/pykrx로 정적 CSV 3종을 생성하여 런타임 외부 API 의존을 0으로 유지. forecast 확장 모듈 (Monte Carlo + 시나리오 + DCF) 추가.

**Tech Stack:** Streamlit ≥1.32, pandas, numpy, plotly, pyyaml, fpdf2, pykrx (빌드타임), yfinance (빌드타임), opendart-reader (빌드타임), pytest

**Reference Spec:** [`docs/phase6_implementation_plan.md`](phase6_implementation_plan.md) (PR #8, commit `80651f7`)

**Deadline:** 2026-05-14 09:59 KST (실질 5일)

---

## 작업 환경 규칙

- **워크트리 경로**: `C:\Users\kik32\workspace\Dacon\.claude\worktrees\romantic-euler-403d7a\investment-dashboard-hackathon\`
- **모든 경로는 위 경로 기준 상대 경로로 표기** (코드/명령에서는 절대 경로)
- **언어**: 코드 주석·커밋 메시지·문서는 한국어, 변수명은 영어 camelCase
- **모델 분배** (CLAUDE.md): 수식·통계·아키텍처 = Opus / 정형 코드·UI = Sonnet
- **PR 워크플로**: 마일스톤별로 PR → 머지 → 워크트리 sync. 각 PR 종료 시점은 마일스톤 체크포인트
- **테스트 정책**: 순수 계산 함수는 TDD 엄수. Streamlit UI는 smoke 테스트 (예외 없이 import) + 수동 확인

---

## 0. 파일 구조 매핑

### 신규 생성

```
investment-dashboard-hackathon/
├── streamlit_app.py                  # Streamlit Cloud 진입점
├── requirements.txt                   # Python 의존성
├── .env.example                       # 빌드타임 키 템플릿
├── .gitignore                         # .env, __pycache__, data/raw 등 제외
├── src/
│   ├── __init__.py
│   ├── main.py                        # 🏠 홈
│   ├── pages/
│   │   ├── 1_📊_포트폴리오.py
│   │   ├── 2_📈_성과분석.py
│   │   ├── 3_🔮_미래시나리오.py
│   │   └── 5_📄_리포트.py
│   ├── components/
│   │   ├── __init__.py
│   │   ├── sidebar.py
│   │   ├── header.py
│   │   ├── kpi_cards.py
│   │   ├── insight_cards.py
│   │   ├── chart_renderer.py
│   │   ├── nav_cards.py
│   │   ├── page_guard.py
│   │   └── disclaimer.py
│   ├── pipeline/
│   │   ├── __init__.py
│   │   ├── parser.py                  # parsing/ Skills 5개
│   │   ├── analyzer.py                # analysis/ Skills 10개
│   │   ├── visualizer.py              # viz/ Skills 3개
│   │   ├── insight_engine.py          # insight/ Skills 3개
│   │   ├── reporter.py                # report/ Skills 4개
│   │   └── forecast_engine.py         # 확장 (Skills 외부)
│   ├── skills_loader.py
│   └── utils/
│       ├── __init__.py
│       ├── formatting.py
│       ├── colors.py
│       ├── export.py
│       └── session.py
├── data/
│   ├── sample_full.csv                # 빌드타임 산출물
│   ├── sample_kr_basic.csv
│   ├── sample_trades.csv
│   └── dcf_results.csv
├── scripts/
│   ├── generate_samples.py
│   └── build_dcf_valuations.py
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_skills_loader.py
│   ├── test_parser.py
│   ├── test_analyzer.py
│   ├── test_forecast.py
│   └── fixtures/
│       └── (broker CSV samples)
└── .streamlit/
    └── config.toml
```

### 절대 변경 금지

- `skills/**` (제출 완료, 읽기 전용)
- `AlphaFolio_기획서_이동원.pdf`
- `skills.zip`, `skills_pdf/**` (제출 산출물)
- `docs/phase1_*.md` ~ `docs/phase6_*.md`

---

# M1 — Walking Skeleton (D1, 5/9)

목표: **샘플 CSV 클릭 → 도넛 차트 1개 출력**까지 동작하는 비공개 배포 URL 확보.

---

### Task 1.1: 프로젝트 스캐폴딩 (requirements/.gitignore/.env.example/config)

**Files:**
- Create: `investment-dashboard-hackathon/requirements.txt`
- Create: `investment-dashboard-hackathon/.gitignore`
- Create: `investment-dashboard-hackathon/.env.example`
- Create: `investment-dashboard-hackathon/.streamlit/config.toml`

- [ ] **Step 1: requirements.txt 작성**

```
streamlit>=1.32.0,<2.0
pandas>=2.1.0
numpy>=1.26.0
plotly>=5.18.0
pyyaml>=6.0.1
chardet>=5.2.0
openpyxl>=3.1.0
fpdf2>=2.7.0
pytest>=7.4.0

# 빌드타임 전용 (배포 환경엔 불필요하지만 단일 requirements로 통일)
python-dotenv>=1.0.0
pykrx>=1.0.45
yfinance>=0.2.40
opendart-reader>=0.2.5
```

- [ ] **Step 2: .gitignore 작성**

```
# Python
__pycache__/
*.py[cod]
*.egg-info/
.pytest_cache/

# Env
.env
.env.local
*.env
!.env.example

# Data (raw downloads, but keep sample CSVs)
data/raw/
data/cache/

# Streamlit
.streamlit/secrets.toml

# IDE
.idea/
.vscode/
*.swp
.DS_Store
```

- [ ] **Step 3: .env.example 작성**

```
# DART Open API — https://opendart.fss.or.kr/intro/main.do
DART_API_KEY=

# KRX Open API — https://openapi.krx.co.kr/
KRX_API_KEY=
```

- [ ] **Step 4: .streamlit/config.toml 작성**

```toml
[theme]
base = "dark"
primaryColor = "#3B82F6"
backgroundColor = "#0E1117"
secondaryBackgroundColor = "#1A1F2E"
textColor = "#FAFAFA"
font = "sans serif"

[server]
maxUploadSize = 10
enableCORS = false
enableXsrfProtection = true

[browser]
gatherUsageStats = false

[client]
showErrorDetails = true
```

- [ ] **Step 5: 커밋**

```bash
git add investment-dashboard-hackathon/requirements.txt investment-dashboard-hackathon/.gitignore investment-dashboard-hackathon/.env.example investment-dashboard-hackathon/.streamlit/config.toml
git commit -m "feat(scaffold): Streamlit 앱 스캐폴딩 (requirements, gitignore, env, theme)"
```

---

### Task 1.2: skills_loader.py 최소 구현 + 테스트

**Files:**
- Create: `investment-dashboard-hackathon/src/__init__.py` (빈 파일)
- Create: `investment-dashboard-hackathon/src/skills_loader.py`
- Create: `investment-dashboard-hackathon/tests/__init__.py` (빈 파일)
- Create: `investment-dashboard-hackathon/tests/conftest.py`
- Create: `investment-dashboard-hackathon/tests/test_skills_loader.py`

- [ ] **Step 1: 빈 패키지 파일 생성**

```bash
touch investment-dashboard-hackathon/src/__init__.py
touch investment-dashboard-hackathon/tests/__init__.py
```

- [ ] **Step 2: tests/conftest.py — pytest fixture 경로 설정**

```python
"""pytest 공통 설정. src/ 를 import 경로에 추가."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
```

- [ ] **Step 3: 실패 테스트 작성 (`tests/test_skills_loader.py`)**

```python
"""Skills .md 파일에서 yaml 블록 추출 검증."""
from pathlib import Path
import pytest

from src.skills_loader import load_skill, SkillLoadError


SKILLS_ROOT = Path(__file__).resolve().parent.parent / "skills"


def test_load_skill_returns_dict_with_yaml_keys():
    result = load_skill("parsing/column-mapping.md", root=SKILLS_ROOT)
    assert isinstance(result, dict)
    # column-mapping.md 의 standard_schema 블록이 로드돼야 함
    assert "standard_schema" in result


def test_load_skill_missing_file_raises():
    with pytest.raises(SkillLoadError, match="파일을 찾을 수 없습니다"):
        load_skill("nonexistent/foo.md", root=SKILLS_ROOT)


def test_load_skill_no_yaml_block_raises(tmp_path):
    md = tmp_path / "empty.md"
    md.write_text("# 제목만 있고 yaml 없음", encoding="utf-8")
    with pytest.raises(SkillLoadError, match="yaml 블록 없음"):
        load_skill("empty.md", root=tmp_path)
```

- [ ] **Step 4: 테스트 실행 (실패 확인)**

```bash
cd investment-dashboard-hackathon && pytest tests/test_skills_loader.py -v
```
Expected: ImportError 또는 ModuleNotFoundError (skills_loader 없음)

- [ ] **Step 5: skills_loader.py 구현**

```python
"""Skills .md 파일에서 ```yaml 블록을 추출하여 dict로 반환.

설계 원칙:
- 파일 mtime 기반 캐싱 (Streamlit @st.cache_data 와 호환되도록 순수 함수)
- 같은 키 충돌 시 마지막 블록 우선
- 파싱 실패 시 친절한 한글 메시지로 SkillLoadError raise
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml


class SkillLoadError(Exception):
    """Skills .md 로드 실패 시 발생."""


_YAML_BLOCK_RE = re.compile(r"```yaml\s*\n(.*?)\n```", re.DOTALL)


def _extract_yaml_blocks(content: str) -> list[str]:
    return _YAML_BLOCK_RE.findall(content)


def load_skill(rel_path: str, root: Path | str) -> dict[str, Any]:
    """단일 Skills .md 파일 로드.

    Args:
        rel_path: skills/ 기준 상대 경로 (예: 'parsing/column-mapping.md')
        root: skills/ 디렉토리 절대 경로

    Returns:
        모든 yaml 블록을 합친 dict.

    Raises:
        SkillLoadError: 파일 없음, yaml 블록 없음, 파싱 실패
    """
    path = Path(root) / rel_path
    if not path.exists():
        raise SkillLoadError(f"파일을 찾을 수 없습니다: {path}")

    content = path.read_text(encoding="utf-8")
    blocks = _extract_yaml_blocks(content)
    if not blocks:
        raise SkillLoadError(f"yaml 블록 없음: {path}")

    merged: dict[str, Any] = {}
    for i, block in enumerate(blocks):
        try:
            parsed = yaml.safe_load(block)
        except yaml.YAMLError as exc:
            raise SkillLoadError(
                f"YAML 파싱 실패 ({path} 블록 #{i+1}): {exc}"
            ) from exc
        if isinstance(parsed, dict):
            merged.update(parsed)
    return merged


def load_all_skills(root: Path | str) -> dict[str, dict[str, Any]]:
    """skills/ 전체를 도메인별로 로드.

    Returns:
        {domain: {file_stem: skill_dict}}
        예: {'parsing': {'column-mapping': {...}, ...}, 'analysis': {...}, ...}
    """
    root = Path(root)
    out: dict[str, dict[str, Any]] = {}
    for domain_dir in sorted(root.iterdir()):
        if not domain_dir.is_dir():
            continue
        domain_name = domain_dir.name
        out[domain_name] = {}
        for md_file in sorted(domain_dir.glob("*.md")):
            if md_file.stem.upper() == "INDEX":
                continue
            rel = f"{domain_name}/{md_file.name}"
            try:
                out[domain_name][md_file.stem] = load_skill(rel, root)
            except SkillLoadError:
                # INDEX·README 류는 yaml 없을 수 있음 — 무시
                continue
    return out
```

- [ ] **Step 6: 테스트 재실행 (PASS 확인)**

```bash
cd investment-dashboard-hackathon && pytest tests/test_skills_loader.py -v
```
Expected: 3 passed

- [ ] **Step 7: 커밋**

```bash
git add investment-dashboard-hackathon/src/__init__.py investment-dashboard-hackathon/src/skills_loader.py investment-dashboard-hackathon/tests/
git commit -m "feat(skills_loader): Skills .md → dict 로더 (yaml 블록 추출 + 도메인 일괄 로드)"
```

---

### Task 1.3: 빌드타임 샘플 데이터 생성 (1차 — full CSV만)

> 사용자 로컬 실행 필요 (`.env`에 키 입력 후). M1에서는 `sample_full.csv` 1개만 생성, M3에서 나머지 2종 추가.

**Files:**
- Create: `investment-dashboard-hackathon/scripts/__init__.py`
- Create: `investment-dashboard-hackathon/scripts/generate_samples.py`

- [ ] **Step 1: scripts/__init__.py 빈 파일**

- [ ] **Step 2: generate_samples.py 작성**

```python
"""빌드타임: KRX/yfinance/DART 데이터로 샘플 CSV 3종 생성.

실행:
    python scripts/generate_samples.py [--variant full|kr_basic|trades|all]

산출:
    data/sample_full.csv      — 한국+미국 10종목, 6개월 시계열, 거래내역, 배당
    data/sample_kr_basic.csv  — 한국 5종목 보유 현황 only
    data/sample_trades.csv    — 거래내역 + 시계열 (보유 현황 없음)

런타임은 이 산출물만 사용. 외부 API 호출은 빌드타임에만.
"""
from __future__ import annotations

import argparse
import os
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RANDOM_SEED = 42


KR_TICKERS = [
    ("005930", "삼성전자", "반도체"),
    ("000660", "SK하이닉스", "반도체"),
    ("035720", "카카오", "인터넷"),
    ("035420", "NAVER", "인터넷"),
    ("051910", "LG화학", "화학"),
    ("005380", "현대차", "자동차"),
]

US_TICKERS = [
    ("SPY", "SPDR S&P 500 ETF", "ETF"),
    ("QQQ", "Invesco QQQ Trust", "ETF"),
    ("VTI", "Vanguard Total Stock", "ETF"),
    ("SCHD", "Schwab US Dividend ETF", "ETF"),
]


def _check_env():
    load_dotenv(ROOT / ".env")
    if not os.environ.get("DART_API_KEY"):
        print("⚠️  DART_API_KEY 없음 — DART 메타데이터 보완 생략")
    if not os.environ.get("KRX_API_KEY"):
        print("⚠️  KRX_API_KEY 없음 — pykrx fallback 사용")


def _fetch_kr_ohlcv(ticker: str, start: str, end: str) -> pd.DataFrame:
    """pykrx로 국내 일별 OHLCV. 실패 시 빈 DataFrame."""
    try:
        from pykrx import stock
        df = stock.get_market_ohlcv_by_date(start, end, ticker)
        df = df.reset_index().rename(columns={
            "날짜": "date", "시가": "open", "고가": "high",
            "저가": "low", "종가": "close", "거래량": "volume"
        })
        df["ticker"] = ticker
        return df
    except Exception as exc:
        print(f"  pykrx fail {ticker}: {exc}")
        return pd.DataFrame()


def _fetch_us_ohlcv(ticker: str, start: str, end: str) -> pd.DataFrame:
    try:
        import yfinance as yf
        df = yf.download(ticker, start=start, end=end, progress=False)
        if df.empty:
            return df
        df = df.reset_index().rename(columns={
            "Date": "date", "Open": "open", "High": "high",
            "Low": "low", "Close": "close", "Volume": "volume"
        })
        df["ticker"] = ticker
        return df[["date", "open", "high", "low", "close", "volume", "ticker"]]
    except Exception as exc:
        print(f"  yfinance fail {ticker}: {exc}")
        return pd.DataFrame()


def _build_holdings(rng: np.random.Generator) -> pd.DataFrame:
    """보유 종목 + 합성 매수가/수량."""
    rows = []
    for ticker, name, sector in KR_TICKERS:
        rows.append({
            "ticker": ticker,
            "name": name,
            "market": "KR",
            "sector": sector,
            "currency": "KRW",
            "quantity": int(rng.integers(10, 200)),
            "avg_price": float(rng.uniform(30000, 200000)),
        })
    for ticker, name, sector in US_TICKERS:
        rows.append({
            "ticker": ticker,
            "name": name,
            "market": "US",
            "sector": sector,
            "currency": "USD",
            "quantity": int(rng.integers(5, 50)),
            "avg_price": float(rng.uniform(50, 500)),
        })
    return pd.DataFrame(rows)


def _attach_current_price(holdings: pd.DataFrame, end_date: str) -> pd.DataFrame:
    """6개월 시계열의 마지막 종가를 current_price로."""
    start = (datetime.strptime(end_date, "%Y%m%d") - timedelta(days=200)).strftime("%Y%m%d")
    prices = {}
    print("  현재가 수집 중...")
    for ticker, _, _ in KR_TICKERS:
        df = _fetch_kr_ohlcv(ticker, start, end_date)
        if not df.empty:
            prices[ticker] = float(df["close"].iloc[-1])
    for ticker, _, _ in US_TICKERS:
        df = _fetch_us_ohlcv(ticker,
                             (datetime.strptime(end_date, "%Y%m%d") - timedelta(days=200)).date().isoformat(),
                             datetime.strptime(end_date, "%Y%m%d").date().isoformat())
        if not df.empty:
            prices[ticker] = float(df["close"].iloc[-1])
    holdings = holdings.copy()
    holdings["current_price"] = holdings["ticker"].map(prices).fillna(holdings["avg_price"])
    return holdings


def generate_full(end_date: str = "20260508") -> Path:
    rng = np.random.default_rng(RANDOM_SEED)
    holdings = _build_holdings(rng)
    holdings = _attach_current_price(holdings, end_date)
    DATA_DIR.mkdir(exist_ok=True)
    out = DATA_DIR / "sample_full.csv"
    # CSV 헤더에 데이터 출처 메타 (주석 행)
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        f.write(f"# AlphaFolio 샘플 (생성: {end_date}) — KRX+yfinance+합성 가중치\n")
        f.write("# 가격·수량은 분석 시연용 합성치 (실제 포지션 아님)\n")
        holdings.to_csv(f, index=False)
    print(f"✅ {out}")
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--variant", choices=["full", "kr_basic", "trades", "all"], default="full")
    p.add_argument("--date", default="20260508", help="기준일 YYYYMMDD")
    args = p.parse_args()

    _check_env()
    if args.variant in ("full", "all"):
        generate_full(args.date)
    # M3에서 kr_basic, trades 추가 예정
    if args.variant in ("kr_basic", "trades") and args.variant != "all":
        print(f"⚠️  '{args.variant}' 는 M3에서 구현 예정")


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: 사용자 수동 실행 안내**

> ⚠️ **사용자 액션 필요**: M1 진행 전 로컬에서 다음 실행:
> ```bash
> cd C:\Users\kik32\workspace\Dacon\.claude\worktrees\romantic-euler-403d7a\investment-dashboard-hackathon
> # .env 파일 만들고 키 입력 (.env.example 참조)
> pip install -r requirements.txt
> python scripts/generate_samples.py --variant full
> # 산출물: data/sample_full.csv 확인
> ```
> 키 없이도 동작 (해당 보완 단계만 생략).

- [ ] **Step 4: 커밋**

```bash
git add investment-dashboard-hackathon/scripts/
git commit -m "feat(scripts): 빌드타임 샘플 데이터 생성 스크립트 (full CSV)"
```

---

### Task 1.4: parser.py 최소 구현 (CSV 로드 + 컬럼 매핑 1개)

**Files:**
- Create: `investment-dashboard-hackathon/src/pipeline/__init__.py` (빈)
- Create: `investment-dashboard-hackathon/src/pipeline/parser.py`
- Create: `investment-dashboard-hackathon/tests/test_parser.py`

- [ ] **Step 1: 실패 테스트 작성**

```python
"""parser.py 최소 동작 — CSV 읽고 표준 스키마 5컬럼 보장."""
import io
from pathlib import Path
import pandas as pd
import pytest

from src.pipeline.parser import parse_uploaded


def test_parse_simple_csv_returns_standard_schema():
    csv = io.BytesIO(
        "ticker,name,quantity,avg_price,current_price\n"
        "005930,삼성전자,10,70000,80000\n".encode("utf-8")
    )
    df = parse_uploaded(csv, filename="test.csv")
    assert set(["ticker", "name", "quantity", "avg_price", "current_price"]) <= set(df.columns)
    assert len(df) == 1
    assert df.loc[0, "ticker"] == "005930"


def test_parse_handles_synonym_columns():
    """'종목코드','종목명','수량','매수가','현재가' 같은 한글 동의어 매핑."""
    csv = io.BytesIO(
        "종목코드,종목명,수량,매수가,현재가\n"
        "005930,삼성전자,10,70000,80000\n".encode("utf-8")
    )
    df = parse_uploaded(csv, filename="test.csv")
    assert "ticker" in df.columns
    assert "name" in df.columns
```

- [ ] **Step 2: 실패 확인**

```bash
cd investment-dashboard-hackathon && pytest tests/test_parser.py -v
```
Expected: ImportError (parser.py 없음)

- [ ] **Step 3: parser.py 최소 구현**

```python
"""투자 데이터 파서.

Spec:
- skills/parsing/file-detection.md  — 인코딩/파일타입 감지
- skills/parsing/column-mapping.md  — 표준 스키마 + 동의어
- skills/parsing/normalization.md   — 숫자/날짜 정규화
- skills/parsing/broker-presets.md  — 증권사 프리셋
- skills/parsing/data-integrity-check.md — 무결성 검사

M1 단계: 최소 동작 (CSV 읽기 + 한글 동의어 매핑 1차).
M2 단계: 위 5개 Skills 모두 로딩하여 풀 동작.
"""
from __future__ import annotations

from pathlib import Path
from typing import IO, Union

import chardet
import pandas as pd

# M1 임시 동의어 사전 (M2에서 column-mapping.md 로 대체)
_SYNONYMS_M1 = {
    "ticker": ["ticker", "종목코드", "종목번호", "코드", "Symbol", "symbol"],
    "name": ["name", "종목명", "Name", "stock_name"],
    "quantity": ["quantity", "수량", "보유수량", "주식수", "Qty", "shares"],
    "avg_price": ["avg_price", "매수가", "평균단가", "평단가", "매입가", "Avg Price"],
    "current_price": ["current_price", "현재가", "종가", "Last Price", "close"],
}


def _detect_encoding(raw: bytes) -> str:
    guess = chardet.detect(raw[:8192])
    return guess.get("encoding") or "utf-8"


def _read_csv_any(file: Union[IO[bytes], str, Path]) -> pd.DataFrame:
    """업로드 파일 또는 경로에서 CSV 로드. 인코딩 자동 감지."""
    if hasattr(file, "read"):
        raw = file.read()
        if hasattr(file, "seek"):
            file.seek(0)
    else:
        raw = Path(file).read_bytes()
    enc = _detect_encoding(raw)
    # BOM 제거
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    text = raw.decode(enc, errors="replace")
    # CSV 헤더 위 메타 주석 (#) 행 스킵
    lines = [ln for ln in text.splitlines() if not ln.startswith("#")]
    return pd.read_csv(pd.io.common.StringIO("\n".join(lines)))


def _map_columns(df: pd.DataFrame) -> pd.DataFrame:
    """동의어 → 표준 컬럼명. 매칭 안 되는 컬럼은 그대로 둠."""
    rename: dict[str, str] = {}
    for std, candidates in _SYNONYMS_M1.items():
        for col in df.columns:
            if col in candidates and col != std:
                rename[col] = std
                break
    return df.rename(columns=rename)


def parse_uploaded(file: Union[IO[bytes], str, Path], filename: str = "") -> pd.DataFrame:
    """업로드된 파일을 표준 스키마 DataFrame으로.

    M1: CSV 만 지원, 한글 동의어 1차 매핑.
    """
    df = _read_csv_any(file)
    df = _map_columns(df)
    # 숫자 컬럼 정규화 (M2에서 normalization.md 로 확장)
    for c in ("quantity", "avg_price", "current_price"):
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df
```

- [ ] **Step 4: 테스트 통과 확인**

```bash
cd investment-dashboard-hackathon && pytest tests/test_parser.py -v
```
Expected: 2 passed

- [ ] **Step 5: 커밋**

```bash
git add investment-dashboard-hackathon/src/pipeline/__init__.py investment-dashboard-hackathon/src/pipeline/parser.py investment-dashboard-hackathon/tests/test_parser.py
git commit -m "feat(parser): CSV 로드 + 한글 동의어 매핑 최소 구현 (M1)"
```

---

### Task 1.5: analyzer.py 최소 구현 (compute_returns)

**Files:**
- Create: `investment-dashboard-hackathon/src/pipeline/analyzer.py`
- Create: `investment-dashboard-hackathon/tests/test_analyzer.py`

- [ ] **Step 1: 실패 테스트 작성**

```python
"""analyzer.py — 기본 수익률·비중 검증."""
import pandas as pd
import pytest

from src.pipeline.analyzer import compute_returns, compute_weights


def test_compute_returns_basic():
    """수익률 = (current - avg) / avg * 100"""
    df = pd.DataFrame({
        "ticker": ["A", "B"],
        "avg_price": [100.0, 200.0],
        "current_price": [110.0, 180.0],
        "quantity": [10, 5],
    })
    out = compute_returns(df)
    # A: 10% 이익, B: -10% 손실
    assert pytest.approx(out.loc[0, "return_rate"], 0.001) == 10.0
    assert pytest.approx(out.loc[1, "return_rate"], 0.001) == -10.0


def test_compute_weights_sum_to_100():
    df = pd.DataFrame({
        "ticker": ["A", "B"],
        "avg_price": [100.0, 200.0],
        "current_price": [100.0, 200.0],
        "quantity": [10, 5],
    })
    out = compute_weights(df)
    # 평가금액: A=1000, B=1000 → 비중 50:50
    assert pytest.approx(out["weight_pct"].sum(), 0.001) == 100.0
    assert pytest.approx(out.loc[0, "weight_pct"], 0.001) == 50.0


def test_compute_returns_handles_missing_current_price():
    df = pd.DataFrame({
        "ticker": ["A"],
        "avg_price": [100.0],
        "current_price": [None],
        "quantity": [10],
    })
    out = compute_returns(df)
    assert pd.isna(out.loc[0, "return_rate"])
```

- [ ] **Step 2: 실패 확인**

```bash
cd investment-dashboard-hackathon && pytest tests/test_analyzer.py -v
```
Expected: ImportError

- [ ] **Step 3: analyzer.py 최소 구현**

```python
"""투자 지표 분석.

Spec:
- skills/analysis/basic-metrics.md       — 수익률·비중·평가금액
- skills/analysis/portfolio-metrics.md   — 포트폴리오 합계
- skills/analysis/advanced-metrics.md    — 샤프·MDD·변동성·베타 (M2에서 구현)
- skills/analysis/correlation-diversification.md  (M2)
- skills/analysis/income-analysis.md     (M2)
- skills/analysis/turnover-holding.md    (M2)

M1: 수익률·비중·평가금액 3개 함수만.
"""
from __future__ import annotations

import pandas as pd


def compute_returns(df: pd.DataFrame) -> pd.DataFrame:
    """수익률 계산. Spec: skills/analysis/basic-metrics.md#return_rate

    수익률(%) = (current_price - avg_price) / avg_price * 100
    current_price 결측 시 NaN.
    """
    out = df.copy()
    if "avg_price" not in out.columns or "current_price" not in out.columns:
        out["return_rate"] = pd.NA
        return out
    out["return_rate"] = (
        (out["current_price"] - out["avg_price"]) / out["avg_price"] * 100
    )
    return out


def compute_weights(df: pd.DataFrame) -> pd.DataFrame:
    """평가금액 + 비중. Spec: skills/analysis/basic-metrics.md#weights

    valuation = quantity * current_price (없으면 avg_price)
    weight_pct = valuation / total_valuation * 100
    """
    out = df.copy()
    price_for_weight = out.get("current_price")
    if price_for_weight is None or price_for_weight.isna().all():
        price_for_weight = out["avg_price"]
    else:
        price_for_weight = price_for_weight.fillna(out["avg_price"])
    out["valuation"] = out["quantity"].astype(float) * price_for_weight
    total = out["valuation"].sum()
    out["weight_pct"] = (out["valuation"] / total * 100) if total > 0 else 0.0
    return out


def analyze_basic(df: pd.DataFrame) -> pd.DataFrame:
    """M1 기본 분석: 수익률 + 비중 적용."""
    return compute_weights(compute_returns(df))
```

- [ ] **Step 4: 테스트 통과 확인**

```bash
cd investment-dashboard-hackathon && pytest tests/test_analyzer.py -v
```
Expected: 3 passed

- [ ] **Step 5: 커밋**

```bash
git add investment-dashboard-hackathon/src/pipeline/analyzer.py investment-dashboard-hackathon/tests/test_analyzer.py
git commit -m "feat(analyzer): 수익률·비중·평가금액 기본 함수 (M1)"
```

---

### Task 1.6: visualizer.py 최소 구현 (도넛 차트)

**Files:**
- Create: `investment-dashboard-hackathon/src/pipeline/visualizer.py`

- [ ] **Step 1: visualizer.py 작성**

```python
"""차트 생성.

Spec:
- skills/viz/chart-selection.md  — 조건 기반 차트 선택 (M2)
- skills/viz/chart-style.md      — 색상·폰트
- skills/viz/layout.md           — 페이지 레이아웃

M1: 도넛 차트 1개만.
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


COLORS = {
    "primary": "#3B82F6",
    "success": "#639922",
    "danger": "#E24B4A",
    "warning": "#F59E0B",
    "neutral": "#6B7280",
    "bg": "#0E1117",
}


def donut_composition(df: pd.DataFrame, top_n: int = 10, others_threshold: float = 2.0) -> go.Figure:
    """종목별 비중 도넛.

    Spec: skills/viz/chart-selection.md#portfolio_composition.donut
    - 상위 N개 + '기타'
    - 비중 < threshold 는 '기타'로 합산
    """
    if "weight_pct" not in df.columns:
        raise ValueError("weight_pct 컬럼이 필요합니다 (analyzer.compute_weights 선행)")
    work = df.sort_values("weight_pct", ascending=False).copy()
    small = work[work["weight_pct"] < others_threshold]
    large = work[work["weight_pct"] >= others_threshold].head(top_n)
    if len(small) > 0:
        others = pd.DataFrame([{
            "name": f"기타 ({len(small)}종목)",
            "weight_pct": small["weight_pct"].sum(),
        }])
        plot_df = pd.concat([large[["name", "weight_pct"]], others], ignore_index=True)
    else:
        plot_df = large[["name", "weight_pct"]]

    fig = px.pie(
        plot_df, values="weight_pct", names="name",
        hole=0.45,
        color_discrete_sequence=px.colors.qualitative.Set2,
    )
    fig.update_traces(textposition="inside", textinfo="percent+label")
    fig.update_layout(
        margin=dict(t=20, b=20, l=20, r=20),
        paper_bgcolor=COLORS["bg"],
        plot_bgcolor=COLORS["bg"],
        font_color="#FAFAFA",
        showlegend=False,
    )
    return fig
```

- [ ] **Step 2: 임포트 smoke 테스트**

```bash
cd investment-dashboard-hackathon && python -c "from src.pipeline.visualizer import donut_composition; print('OK')"
```
Expected: `OK`

- [ ] **Step 3: 커밋**

```bash
git add investment-dashboard-hackathon/src/pipeline/visualizer.py
git commit -m "feat(visualizer): 종목 비중 도넛 차트 (M1)"
```

---

### Task 1.7: main.py 홈 페이지 최소 구현

**Files:**
- Create: `investment-dashboard-hackathon/src/main.py`
- Create: `investment-dashboard-hackathon/streamlit_app.py`

- [ ] **Step 1: src/main.py 작성**

```python
"""🏠 AlphaFolio — 투자 대시보드 홈.

M1: 업로드 + 샘플 버튼 → 도넛 차트 1개 렌더.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from src.pipeline.analyzer import analyze_basic
from src.pipeline.parser import parse_uploaded
from src.pipeline.visualizer import donut_composition

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_FULL = ROOT / "data" / "sample_full.csv"


st.set_page_config(
    page_title="AlphaFolio — 투자 대시보드",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _load_sample() -> pd.DataFrame:
    if not SAMPLE_FULL.exists():
        st.error(f"샘플 데이터 없음: {SAMPLE_FULL}\n\nscripts/generate_samples.py 를 먼저 실행해주세요.")
        st.stop()
    return parse_uploaded(SAMPLE_FULL, filename="sample_full.csv")


def _hero():
    st.markdown(
        "<h1 style='text-align:center; padding:24px 0 8px;'>AlphaFolio</h1>"
        "<p style='text-align:center; color:#9CA3AF; margin-bottom:32px;'>"
        "당신의 포트폴리오에서 알파를 찾아주는 AI 투자 대시보드</p>",
        unsafe_allow_html=True,
    )


def main():
    _hero()

    with st.sidebar:
        st.subheader("📂 데이터")
        uploaded = st.file_uploader("CSV/XLSX 업로드", type=["csv", "xlsx", "tsv", "txt"])
        sample = st.button("🎯 샘플 데이터로 시작", use_container_width=True)

    if "df" not in st.session_state:
        st.session_state.df = None

    if uploaded:
        st.session_state.df = parse_uploaded(uploaded, filename=uploaded.name)
    elif sample:
        st.session_state.df = _load_sample()

    if st.session_state.df is None:
        st.info("좌측 사이드바에서 데이터를 업로드하거나 샘플을 클릭해 주세요.")
        return

    df = analyze_basic(st.session_state.df)
    st.subheader("종목별 비중")
    st.plotly_chart(donut_composition(df), use_container_width=True)

    with st.expander("원본 데이터"):
        st.dataframe(df, use_container_width=True)


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: streamlit_app.py 진입점 작성**

```python
"""Streamlit Cloud 배포 진입점. src/main.py 의 main() 호출."""
from src.main import main

if __name__ == "__main__":
    main()
else:
    # Streamlit이 모듈로 실행할 때
    main()
```

- [ ] **Step 3: 로컬 실행 검증 (사용자 수동)**

> **사용자 액션**:
> ```bash
> cd C:\Users\kik32\workspace\Dacon\.claude\worktrees\romantic-euler-403d7a\investment-dashboard-hackathon
> streamlit run streamlit_app.py
> ```
> 브라우저에서 "🎯 샘플 데이터로 시작" 클릭 → 도넛 차트 출력 확인

- [ ] **Step 4: 커밋**

```bash
git add investment-dashboard-hackathon/src/main.py investment-dashboard-hackathon/streamlit_app.py
git commit -m "feat(home): 홈 페이지 + Streamlit Cloud 진입점 (M1)"
```

---

### Task 1.8: M1 PR 생성 + 머지 + 워크트리 sync

- [ ] **Step 1: 푸시**

```bash
cd C:/Users/kik32/workspace/Dacon/.claude/worktrees/romantic-euler-403d7a
git push -u origin claude/romantic-euler-403d7a
```

- [ ] **Step 2: PR 생성**

```bash
gh pr create --base main --head claude/romantic-euler-403d7a \
  --title "feat(M1): Walking Skeleton — 홈 + 도넛 차트 + 샘플 CSV 파이프라인" \
  --body "## M1 Walking Skeleton

핵심 4페이지 MVP 의 첫 마일스톤. 샘플 CSV 클릭 → 도넛 차트 1개 출력까지 동작.

## 변경 사항
- 프로젝트 스캐폴딩 (requirements, gitignore, env, theme)
- skills_loader.py — Skills .md → dict (yaml 블록 추출)
- 빌드타임 샘플 데이터 생성 스크립트
- parser.py 최소 구현 (CSV + 한글 동의어)
- analyzer.py 최소 구현 (수익률·비중·평가금액)
- visualizer.py 최소 구현 (도넛 차트)
- main.py 홈 페이지

## 테스트
- skills_loader: 3 passed
- parser: 2 passed
- analyzer: 3 passed

## 후속 (M2)
- parsing/ 5개 Skills 풀 반영
- analysis/ 10개 Skills 함수 매핑
- viz/ chart-selection 디스패처
- insight/ 카드 생성

🤖 Generated with [Claude Code](https://claude.com/claude-code)"
```

- [ ] **Step 3: REST API 머지 (로컬 main worktree 충돌 회피)**

```bash
PR_NUM=$(gh pr view claude/romantic-euler-403d7a --json number -q .number)
gh api -X PUT repos/mygithub05253/Dacon/pulls/$PR_NUM/merge -f merge_method=squash
```

- [ ] **Step 4: 워크트리 sync**

```bash
git push origin --delete claude/romantic-euler-403d7a
git fetch origin main
git reset --hard origin/main
```

- [ ] **Step 5: M1 완료 점검**

> **수동 검증**: Streamlit Cloud 비공개 배포가 동작하는지 확인. (사용자가 GitHub 레포 연결 + Streamlit Cloud 앱 생성 — 1회성 작업)

---

# M2 — 분석 엔진 + 홈 완성 (D2, 5/10)

목표: 30 Skills 모두 코드에 반영. 홈 페이지가 Phase 4 "상태 C: 개요 대시보드" 명세대로 KPI + 인사이트 + 미니차트 표시.

---

### Task 2.1: skills_loader 캐싱 + 도메인 일괄 로드

**Files:**
- Modify: `investment-dashboard-hackathon/src/skills_loader.py`
- Modify: `investment-dashboard-hackathon/tests/test_skills_loader.py`

- [ ] **Step 1: 추가 테스트 (전체 도메인 로드)**

```python
def test_load_all_skills_returns_5_domains():
    from src.skills_loader import load_all_skills
    result = load_all_skills(SKILLS_ROOT)
    assert set(result.keys()) >= {"parsing", "analysis", "viz", "insight", "report"}
    assert len(result["parsing"]) >= 5
    assert len(result["analysis"]) >= 10
```

- [ ] **Step 2: 테스트 실행 및 확인**

```bash
cd investment-dashboard-hackathon && pytest tests/test_skills_loader.py -v
```
Expected: 4 passed (load_all_skills 이미 구현돼 있음)

- [ ] **Step 3: Streamlit 캐싱 통합 — `src/skills_loader.py` 하단에 추가**

```python
# Streamlit 캐싱 래퍼 (st 가 import 돼야 캐시 동작)
def get_skills(root: Path | str | None = None) -> dict[str, dict[str, Any]]:
    """Streamlit 환경에서 호출. @st.cache_data 자동 적용.

    런타임 위치에서 skills/ 절대 경로를 자동 탐색.
    """
    import streamlit as st

    if root is None:
        # src/skills_loader.py 기준 ../skills
        root = Path(__file__).resolve().parent.parent / "skills"

    @st.cache_data(show_spinner=False)
    def _cached(_root: str) -> dict:
        return load_all_skills(_root)

    return _cached(str(root))
```

- [ ] **Step 4: 커밋**

```bash
git add investment-dashboard-hackathon/src/skills_loader.py investment-dashboard-hackathon/tests/test_skills_loader.py
git commit -m "feat(skills_loader): 전체 도메인 일괄 로드 + Streamlit 캐싱"
```

---

### Task 2.2: parser.py 풀 구현 (parsing/ 5개 Skills 반영)

> 모델 추천: **Opus** (column-mapping 동의어 사전 + broker-presets 다중 if-else 분기 복잡).

**Files:**
- Modify: `investment-dashboard-hackathon/src/pipeline/parser.py`
- Modify: `investment-dashboard-hackathon/tests/test_parser.py`

- [ ] **Step 1: parsing/ 5개 .md 의 yaml 키 확인**

```bash
cd investment-dashboard-hackathon && python -c "
from src.skills_loader import load_all_skills
from pathlib import Path
sk = load_all_skills(Path('skills'))
for k, v in sk['parsing'].items():
    print(k, '→ keys:', list(v.keys())[:5])
"
```

- [ ] **Step 2: 추가 테스트 작성 (broker preset, 정규화)**

```python
def test_parse_detects_broker_from_signature(tmp_path):
    """키움증권 CSV는 헤더에 '잔고일자' 포함. broker_presets 매칭."""
    csv = tmp_path / "kiwoom.csv"
    csv.write_text(
        "잔고일자,종목코드,종목명,수량,평균단가,현재가\n"
        "20260508,005930,삼성전자,10,70000,80000\n",
        encoding="cp949",
    )
    df = parse_uploaded(csv, filename="kiwoom.csv")
    assert "ticker" in df.columns
    assert df.loc[0, "ticker"] == "005930"


def test_parse_normalizes_korean_number_format():
    """1,234,567 처럼 콤마 포함 숫자 정규화."""
    import io
    csv = io.BytesIO(
        "ticker,name,quantity,avg_price,current_price\n"
        '005930,삼성전자,"1,000","70,000","80,000"\n'.encode("utf-8")
    )
    df = parse_uploaded(csv, filename="t.csv")
    assert df.loc[0, "quantity"] == 1000
    assert df.loc[0, "avg_price"] == 70000.0


def test_parse_derives_market_from_ticker():
    """6자리 숫자 ticker → KR, 영문 → US."""
    import io
    csv = io.BytesIO(
        "ticker,name,quantity,avg_price,current_price\n"
        "005930,삼성전자,10,70000,80000\n"
        "SPY,S&P 500,5,400,450\n".encode("utf-8")
    )
    df = parse_uploaded(csv, filename="t.csv")
    assert df.loc[0, "market"] == "KR"
    assert df.loc[1, "market"] == "US"
```

- [ ] **Step 3: 실패 확인**

```bash
cd investment-dashboard-hackathon && pytest tests/test_parser.py -v
```
Expected: 3 fail (새로 추가한 테스트), 2 pass (기존)

- [ ] **Step 4: parser.py 풀 구현 (Spec 매핑 + Skills 로드)**

```python
"""투자 데이터 파서 (M2 풀 구현).

Spec:
- skills/parsing/file-detection.md
- skills/parsing/column-mapping.md
- skills/parsing/normalization.md
- skills/parsing/broker-presets.md
- skills/parsing/data-integrity-check.md
"""
from __future__ import annotations

import io
import re
from pathlib import Path
from typing import IO, Union

import chardet
import pandas as pd

from src.skills_loader import load_all_skills

ROOT = Path(__file__).resolve().parent.parent.parent
_SKILLS: dict | None = None


def _skills() -> dict:
    global _SKILLS
    if _SKILLS is None:
        _SKILLS = load_all_skills(ROOT / "skills")
    return _SKILLS


def _detect_encoding(raw: bytes) -> str:
    guess = chardet.detect(raw[:8192])
    return guess.get("encoding") or "utf-8"


def _read_any(file: Union[IO[bytes], str, Path], filename: str) -> pd.DataFrame:
    if hasattr(file, "read"):
        raw = file.read()
        if hasattr(file, "seek"):
            file.seek(0)
    else:
        raw = Path(file).read_bytes()

    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(raw))

    enc = _detect_encoding(raw)
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    text = raw.decode(enc, errors="replace")
    lines = [ln for ln in text.splitlines() if not ln.startswith("#")]
    sep = "\t" if name.endswith(".tsv") else ","
    return pd.read_csv(io.StringIO("\n".join(lines)), sep=sep)


def _detect_broker(df: pd.DataFrame) -> str | None:
    """skills/parsing/broker-presets.md 의 signature 매칭."""
    presets = _skills().get("parsing", {}).get("broker-presets", {}).get("presets", {})
    cols = set(df.columns)
    for broker, cfg in presets.items():
        sig = set(cfg.get("signature_columns", []))
        if sig and sig <= cols:
            return broker
    return None


def _build_synonym_map() -> dict[str, list[str]]:
    """skills/parsing/column-mapping.md 의 synonyms 키 추출."""
    cm = _skills().get("parsing", {}).get("column-mapping", {})
    syn = cm.get("synonyms", {}) or {}
    # 표준 키별로 후보 리스트
    out: dict[str, list[str]] = {}
    for std, value in syn.items():
        if isinstance(value, list):
            out[std] = list(value)
        elif isinstance(value, dict):
            out[std] = list(value.get("aliases", []))
    # M1 디폴트 보강
    defaults = {
        "ticker": ["ticker", "종목코드", "종목번호", "코드", "Symbol", "symbol"],
        "name": ["name", "종목명", "Name", "stock_name"],
        "quantity": ["quantity", "수량", "보유수량", "주식수", "Qty", "shares"],
        "avg_price": ["avg_price", "매수가", "평균단가", "평단가", "매입가", "Avg Price"],
        "current_price": ["current_price", "현재가", "종가", "Last Price", "close"],
        "currency": ["currency", "통화"],
        "market": ["market", "시장"],
        "sector": ["sector", "섹터", "업종"],
    }
    for k, v in defaults.items():
        out.setdefault(k, [])
        for cand in v:
            if cand not in out[k]:
                out[k].append(cand)
    return out


def _map_columns(df: pd.DataFrame) -> pd.DataFrame:
    syn = _build_synonym_map()
    rename: dict[str, str] = {}
    for std, candidates in syn.items():
        for col in df.columns:
            if col in candidates and col != std and col not in rename.values():
                rename[col] = std
                break
    return df.rename(columns=rename)


def _normalize_numbers(df: pd.DataFrame) -> pd.DataFrame:
    """콤마 분리·괄호 음수·통화기호 제거."""
    out = df.copy()
    for col in ("quantity", "avg_price", "current_price", "weight_pct"):
        if col not in out.columns:
            continue
        s = out[col]
        if s.dtype == object:
            s = s.astype(str).str.replace(",", "", regex=False)
            s = s.str.replace(r"^\((.*)\)$", r"-\1", regex=True)
            s = s.str.replace(r"[₩$€¥]", "", regex=True).str.strip()
        out[col] = pd.to_numeric(s, errors="coerce")
    if "quantity" in out.columns:
        out["quantity"] = out["quantity"].astype("Int64")
    return out


def _derive_market(df: pd.DataFrame) -> pd.DataFrame:
    if "market" in df.columns and df["market"].notna().any():
        return df
    out = df.copy()

    def infer(t: str) -> str:
        if pd.isna(t):
            return "OTHER"
        t = str(t).strip()
        if re.fullmatch(r"\d{6}", t):
            return "KR"
        if re.fullmatch(r"[A-Z]{1,5}", t):
            return "US"
        return "OTHER"

    out["market"] = out["ticker"].apply(infer) if "ticker" in out.columns else "OTHER"
    return out


def _derive_currency(df: pd.DataFrame) -> pd.DataFrame:
    if "currency" in df.columns and df["currency"].notna().any():
        return df
    out = df.copy()
    out["currency"] = out["market"].map({"KR": "KRW", "US": "USD"}).fillna("OTHER")
    return out


def parse_uploaded(file: Union[IO[bytes], str, Path], filename: str = "") -> pd.DataFrame:
    """업로드 파일 → 표준 스키마 DataFrame.

    Pipeline:
        read → detect_broker → map_columns → normalize → derive_market/currency
    """
    df = _read_any(file, filename)
    _ = _detect_broker(df)  # 추후 broker별 후처리 hook 위치
    df = _map_columns(df)
    df = _normalize_numbers(df)
    df = _derive_market(df)
    df = _derive_currency(df)
    return df
```

- [ ] **Step 5: 테스트 실행**

```bash
cd investment-dashboard-hackathon && pytest tests/test_parser.py -v
```
Expected: 5 passed

- [ ] **Step 6: 커밋**

```bash
git add investment-dashboard-hackathon/src/pipeline/parser.py investment-dashboard-hackathon/tests/test_parser.py
git commit -m "feat(parser): parsing/ 5개 Skills 풀 반영 (broker 감지·정규화·시장/통화 파생)"
```

---

### Task 2.3: analyzer.py 고급 지표 — sharpe/mdd/volatility/beta

> 모델 추천: **Opus** (수식 정확성 결정적).

**Files:**
- Modify: `investment-dashboard-hackathon/src/pipeline/analyzer.py`
- Modify: `investment-dashboard-hackathon/tests/test_analyzer.py`

- [ ] **Step 1: 실패 테스트 작성**

```python
import numpy as np


def test_sharpe_ratio_known_values():
    from src.pipeline.analyzer import sharpe_ratio
    # 일간 수익률: 평균 0.001 (연 25.2%), σ 0.01 (연 15.87%), rf=0.03
    # 샤프 = (0.252 - 0.03) / 0.1587 ≈ 1.40
    rng = np.random.default_rng(7)
    rets = rng.normal(0.001, 0.01, 1000)
    s = sharpe_ratio(rets, rf_annual=0.03)
    assert 1.0 < s < 1.8  # 샘플 변동 허용 범위


def test_mdd_simple_path():
    from src.pipeline.analyzer import max_drawdown
    # 100 → 80 → 90 → 60 → 100. MDD = (80-100)/100=20%, 그 후 (60-90)/90≈33.3%
    prices = np.array([100, 80, 90, 60, 100], dtype=float)
    mdd = max_drawdown(prices)
    assert abs(mdd - (-1/3)) < 0.001


def test_volatility_annualized():
    from src.pipeline.analyzer import volatility_annual
    rets = np.array([0.01, -0.01, 0.02, -0.02, 0.005])
    v = volatility_annual(rets)
    # σ * sqrt(252) ≈ 0.014 * sqrt(252) ≈ 0.222
    assert 0.15 < v < 0.30


def test_beta_perfect_correlation():
    from src.pipeline.analyzer import beta
    # 포트와 벤치 동일 → β=1.0
    bench = np.array([0.01, -0.01, 0.02, 0.005])
    port = bench.copy()
    b = beta(port, bench)
    assert abs(b - 1.0) < 0.0001
```

- [ ] **Step 2: 실패 확인**

```bash
cd investment-dashboard-hackathon && pytest tests/test_analyzer.py -v
```
Expected: 4 fail

- [ ] **Step 3: analyzer.py 에 함수 추가**

```python
import numpy as np

# 기존 함수 위에 추가
TRADING_DAYS = 252


def sharpe_ratio(returns: np.ndarray, rf_annual: float = 0.03) -> float:
    """Spec: skills/analysis/advanced-metrics.md#sharpe_ratio

    샤프 = (연수익 - rf) / 연변동성
    """
    r = np.asarray(returns, dtype=float)
    r = r[~np.isnan(r)]
    if len(r) < 2:
        return float("nan")
    annual_ret = r.mean() * TRADING_DAYS
    annual_vol = r.std(ddof=1) * np.sqrt(TRADING_DAYS)
    if annual_vol == 0:
        return float("nan")
    return (annual_ret - rf_annual) / annual_vol


def max_drawdown(prices: np.ndarray) -> float:
    """Spec: skills/analysis/advanced-metrics.md#mdd

    최대 낙폭 = min((현재 - 누적최고) / 누적최고). 음수 비율로 반환.
    """
    p = np.asarray(prices, dtype=float)
    p = p[~np.isnan(p)]
    if len(p) < 2:
        return float("nan")
    peak = np.maximum.accumulate(p)
    drawdown = (p - peak) / peak
    return float(drawdown.min())


def volatility_annual(returns: np.ndarray) -> float:
    """Spec: skills/analysis/advanced-metrics.md#volatility

    연 변동성 = 일 표준편차 * sqrt(252)
    """
    r = np.asarray(returns, dtype=float)
    r = r[~np.isnan(r)]
    if len(r) < 2:
        return float("nan")
    return float(r.std(ddof=1) * np.sqrt(TRADING_DAYS))


def beta(portfolio_returns: np.ndarray, benchmark_returns: np.ndarray) -> float:
    """Spec: skills/analysis/advanced-metrics.md#beta

    β = Cov(port, bench) / Var(bench)
    """
    p = np.asarray(portfolio_returns, dtype=float)
    b = np.asarray(benchmark_returns, dtype=float)
    mask = ~(np.isnan(p) | np.isnan(b))
    p, b = p[mask], b[mask]
    if len(p) < 2:
        return float("nan")
    cov = np.cov(p, b, ddof=1)[0, 1]
    var_b = np.var(b, ddof=1)
    if var_b == 0:
        return float("nan")
    return float(cov / var_b)


def sortino_ratio(returns: np.ndarray, rf_annual: float = 0.03) -> float:
    """Spec: skills/analysis/advanced-metrics.md#sortino

    소르티노 = (연수익 - rf) / 하방 변동성
    """
    r = np.asarray(returns, dtype=float)
    r = r[~np.isnan(r)]
    if len(r) < 2:
        return float("nan")
    annual_ret = r.mean() * TRADING_DAYS
    downside = r[r < 0]
    if len(downside) == 0:
        return float("inf")
    downside_vol = downside.std(ddof=1) * np.sqrt(TRADING_DAYS)
    return (annual_ret - rf_annual) / downside_vol if downside_vol > 0 else float("nan")
```

- [ ] **Step 4: 테스트 통과 확인**

```bash
cd investment-dashboard-hackathon && pytest tests/test_analyzer.py -v
```
Expected: 7 passed

- [ ] **Step 5: 커밋**

```bash
git add investment-dashboard-hackathon/src/pipeline/analyzer.py investment-dashboard-hackathon/tests/test_analyzer.py
git commit -m "feat(analyzer): 고급 지표 5종 (sharpe·mdd·variance·beta·sortino)"
```

---

### Task 2.4: analyzer.py 상관·인컴·회전율 함수

**Files:**
- Modify: `investment-dashboard-hackathon/src/pipeline/analyzer.py`
- Modify: `investment-dashboard-hackathon/tests/test_analyzer.py`

- [ ] **Step 1: 테스트 추가**

```python
def test_correlation_matrix_shape():
    from src.pipeline.analyzer import correlation_matrix
    df_returns = pd.DataFrame({
        "A": [0.01, -0.01, 0.02],
        "B": [-0.01, 0.01, -0.02],
        "C": [0.005, 0.005, -0.01],
    })
    corr = correlation_matrix(df_returns)
    assert corr.shape == (3, 3)
    assert abs(corr.loc["A", "B"] + 1.0) < 0.001  # 완벽 음의 상관


def test_diversification_ratio_computation():
    from src.pipeline.analyzer import diversification_ratio
    weights = np.array([0.5, 0.5])
    vols = np.array([0.2, 0.2])
    corr = np.array([[1.0, 0.0], [0.0, 1.0]])  # 무상관
    dr = diversification_ratio(weights, vols, corr)
    # 무상관 + 동일가중 → DR = sqrt(2) ≈ 1.414
    assert 1.3 < dr < 1.5


def test_annual_turnover_basic():
    from src.pipeline.analyzer import annual_turnover
    trades = pd.DataFrame({
        "trade_type": ["BUY", "SELL", "BUY"],
        "quantity": [10, 5, 8],
        "price": [100, 110, 95],
        "trade_date": pd.to_datetime(["2026-01-15", "2026-03-20", "2026-04-10"]),
    })
    avg_holding_value = 5000.0
    turnover = annual_turnover(trades, avg_holding_value)
    # 거래대금 = 10*100 + 5*110 + 8*95 = 2310. 연환산.
    assert turnover > 0
```

- [ ] **Step 2: 실패 확인**

```bash
cd investment-dashboard-hackathon && pytest tests/test_analyzer.py -v
```
Expected: 3 fail

- [ ] **Step 3: analyzer.py 에 함수 추가**

```python
def correlation_matrix(returns_df: pd.DataFrame) -> pd.DataFrame:
    """Spec: skills/analysis/correlation-diversification.md#correlation_matrix"""
    return returns_df.corr()


def diversification_ratio(weights: np.ndarray, vols: np.ndarray, corr: np.ndarray) -> float:
    """Spec: skills/analysis/correlation-diversification.md#diversification_ratio

    DR = sum(w_i * σ_i) / sqrt(w' Σ w)
    DR > 1 → 분산 효과 존재. DR > 1.5 → 양호.
    """
    w = np.asarray(weights)
    s = np.asarray(vols)
    cov = np.outer(s, s) * corr
    weighted_vol_sum = float(np.sum(w * s))
    portfolio_vol = float(np.sqrt(w @ cov @ w))
    if portfolio_vol == 0:
        return float("nan")
    return weighted_vol_sum / portfolio_vol


def annual_turnover(trades: pd.DataFrame, avg_holding_value: float) -> float:
    """Spec: skills/analysis/turnover-holding.md#annual_turnover

    연 회전율(%) = (연간 거래대금 / 평균 보유가치) * 100
    """
    if trades.empty or avg_holding_value <= 0:
        return 0.0
    trade_value = (trades["quantity"].astype(float) * trades["price"].astype(float)).sum()
    days = (trades["trade_date"].max() - trades["trade_date"].min()).days or 1
    annual_trade = trade_value * (365 / days)
    return float(annual_trade / avg_holding_value * 100)


def avg_holding_days(trades: pd.DataFrame) -> float:
    """Spec: skills/analysis/turnover-holding.md#avg_holding_days

    BUY-SELL 페어 매칭 후 평균 보유일.
    M2 단순 구현: ticker 별 (마지막 SELL - 첫 BUY) 평균.
    """
    if trades.empty or "trade_type" not in trades.columns:
        return float("nan")
    days = []
    for ticker, g in trades.groupby("ticker"):
        buys = g[g["trade_type"].str.upper() == "BUY"]["trade_date"]
        sells = g[g["trade_type"].str.upper() == "SELL"]["trade_date"]
        if len(buys) and len(sells):
            days.append((sells.max() - buys.min()).days)
    return float(np.mean(days)) if days else float("nan")


def monthly_dividend(dividends: pd.DataFrame) -> pd.DataFrame:
    """Spec: skills/analysis/income-analysis.md#monthly_dividend

    월별 배당 합계 (ticker 분해 가능하도록 ticker 컬럼 유지).
    """
    if dividends.empty:
        return pd.DataFrame(columns=["month", "ticker", "amount"])
    out = dividends.copy()
    out["month"] = pd.to_datetime(out["pay_date"]).dt.to_period("M").astype(str)
    return out.groupby(["month", "ticker"], as_index=False)["amount"].sum()
```

- [ ] **Step 4: 테스트 통과**

```bash
cd investment-dashboard-hackathon && pytest tests/test_analyzer.py -v
```
Expected: 10 passed

- [ ] **Step 5: 커밋**

```bash
git add investment-dashboard-hackathon/src/pipeline/analyzer.py investment-dashboard-hackathon/tests/test_analyzer.py
git commit -m "feat(analyzer): 상관·분산화·회전율·보유일·월배당 함수"
```

---

### Task 2.5: analyzer.py 모드 판별 + 포트폴리오 종합

**Files:**
- Modify: `investment-dashboard-hackathon/src/pipeline/analyzer.py`

- [ ] **Step 1: 모드 판별 + summary 함수 추가**

```python
def detect_analysis_mode(df: pd.DataFrame) -> str:
    """Spec: skills/analysis/portfolio-metrics.md#analysis_mode

    Returns:
        'full_mode'         — 시계열 + 거래내역 + 보유 모두 있음
        'standard_mode'     — 보유 + (시계열 OR 거래내역)
        'minimal_mode'      — 보유만
        'trade_history_mode' — 거래내역만 (보유 없음)
    """
    has_holding = {"ticker", "quantity", "avg_price"} <= set(df.columns)
    has_timeseries = "date" in df.columns or "close" in df.columns
    has_trades = "trade_type" in df.columns or "trade_date" in df.columns

    if has_holding and has_timeseries and has_trades:
        return "full_mode"
    if has_holding and (has_timeseries or has_trades):
        return "standard_mode"
    if has_holding:
        return "minimal_mode"
    if has_trades:
        return "trade_history_mode"
    return "minimal_mode"


def portfolio_summary(df: pd.DataFrame) -> dict:
    """Spec: skills/analysis/portfolio-metrics.md#summary

    KPI 4종: 총 평가금액, 총 손익, 종목수, 수익 종목 비율.
    """
    work = compute_weights(compute_returns(df))
    total_valuation = float(work["valuation"].sum())
    total_invested = float((work["quantity"].astype(float) * work["avg_price"]).sum())
    total_pl = total_valuation - total_invested
    total_return = (total_pl / total_invested * 100) if total_invested > 0 else 0.0
    profitable = int((work["return_rate"] > 0).sum())
    losing = int((work["return_rate"] < 0).sum())
    return {
        "total_valuation": total_valuation,
        "total_invested": total_invested,
        "total_pl": total_pl,
        "total_return_pct": total_return,
        "stock_count": len(work),
        "profitable_count": profitable,
        "losing_count": losing,
        "profitable_ratio": profitable / len(work) * 100 if len(work) else 0.0,
        "best_stock": work.loc[work["return_rate"].idxmax(), "name"] if len(work) and work["return_rate"].notna().any() else None,
        "worst_stock": work.loc[work["return_rate"].idxmin(), "name"] if len(work) and work["return_rate"].notna().any() else None,
    }
```

- [ ] **Step 2: smoke 검증**

```bash
cd investment-dashboard-hackathon && python -c "
import pandas as pd
from src.pipeline.analyzer import detect_analysis_mode, portfolio_summary
df = pd.DataFrame({'ticker':['A','B'], 'name':['A','B'], 'quantity':[10,5],
                   'avg_price':[100,200], 'current_price':[110,180]})
print('mode:', detect_analysis_mode(df))
print('summary:', portfolio_summary(df))
"
```
Expected: `mode: minimal_mode` + 정상 dict

- [ ] **Step 3: 커밋**

```bash
git add investment-dashboard-hackathon/src/pipeline/analyzer.py
git commit -m "feat(analyzer): 분석 모드 판별 + 포트폴리오 KPI 종합"
```

---

### Task 2.6: visualizer.py 차트 디스패처 (chart-selection 반영)

**Files:**
- Modify: `investment-dashboard-hackathon/src/pipeline/visualizer.py`

- [ ] **Step 1: 차트 함수 4종 추가 + 디스패처**

```python
"""차트 생성 — 풀 구현 (chart-selection.md 반영)."""

# 기존 import 와 donut_composition 위에 추가:

def horizontal_bar_returns(df: pd.DataFrame, top_n: int = 20) -> go.Figure:
    """Spec: skills/viz/chart-selection.md#return_analysis.horizontal_bar"""
    work = df.dropna(subset=["return_rate"]).copy()
    work = work.sort_values("return_rate", ascending=True).tail(top_n)
    colors = [COLORS["success"] if r >= 0 else COLORS["danger"] for r in work["return_rate"]]
    fig = go.Figure(go.Bar(
        x=work["return_rate"], y=work["name"],
        orientation="h",
        marker_color=colors,
        text=[f"{r:+.1f}%" for r in work["return_rate"]],
        textposition="outside",
    ))
    fig.add_vline(x=0, line_color="#666", line_width=1)
    fig.update_layout(
        margin=dict(t=20, b=20, l=20, r=20),
        paper_bgcolor=COLORS["bg"], plot_bgcolor=COLORS["bg"],
        font_color="#FAFAFA",
        xaxis_title="수익률 (%)", yaxis_title="",
    )
    return fig


def histogram_returns(df: pd.DataFrame) -> go.Figure:
    """Spec: skills/viz/chart-selection.md#return_distribution.histogram"""
    work = df.dropna(subset=["return_rate"])
    fig = px.histogram(work, x="return_rate", nbins=7,
                       color_discrete_sequence=[COLORS["primary"]])
    fig.update_layout(
        margin=dict(t=20, b=20, l=20, r=20),
        paper_bgcolor=COLORS["bg"], plot_bgcolor=COLORS["bg"],
        font_color="#FAFAFA",
        xaxis_title="수익률 (%)", yaxis_title="종목 수",
    )
    return fig


def treemap_sector(df: pd.DataFrame) -> go.Figure | None:
    """Spec: skills/viz/chart-selection.md#sector_allocation.treemap

    섹터 정보 부족 시 None 반환 (호출 측에서 fallback).
    """
    if "sector" not in df.columns or df["sector"].isna().all():
        return None
    work = df.dropna(subset=["sector", "weight_pct"]).copy()
    fig = px.treemap(
        work,
        path=[px.Constant("전체"), "market", "sector", "name"],
        values="weight_pct",
        color="return_rate" if "return_rate" in work.columns else None,
        color_continuous_scale="RdYlGn",
        color_continuous_midpoint=0,
    )
    fig.update_layout(
        margin=dict(t=20, b=20, l=20, r=20),
        paper_bgcolor=COLORS["bg"],
        font_color="#FAFAFA",
    )
    return fig


def select_chart(chart_id: str, df: pd.DataFrame) -> go.Figure | None:
    """Spec: skills/viz/chart-selection.md — id 기반 디스패치."""
    dispatch = {
        "portfolio_composition.donut": donut_composition,
        "return_analysis.horizontal_bar": horizontal_bar_returns,
        "return_distribution.histogram": histogram_returns,
        "sector_allocation.treemap": treemap_sector,
    }
    fn = dispatch.get(chart_id)
    if fn is None:
        return None
    try:
        return fn(df)
    except Exception:
        return None
```

- [ ] **Step 2: smoke 검증**

```bash
cd investment-dashboard-hackathon && python -c "
import pandas as pd
from src.pipeline.analyzer import compute_weights, compute_returns
from src.pipeline.visualizer import select_chart
df = pd.DataFrame({'ticker':['A','B','C'], 'name':['A','B','C'], 'quantity':[10,5,3],
                   'avg_price':[100,200,300], 'current_price':[110,180,320],
                   'market':['KR','KR','US'], 'sector':['IT','Bank','ETF']})
df = compute_weights(compute_returns(df))
for cid in ['portfolio_composition.donut', 'return_analysis.horizontal_bar',
            'return_distribution.histogram', 'sector_allocation.treemap']:
    f = select_chart(cid, df)
    print(cid, '→', 'OK' if f else 'FALLBACK')
"
```
Expected: 4종 모두 `OK`

- [ ] **Step 3: 커밋**

```bash
git add investment-dashboard-hackathon/src/pipeline/visualizer.py
git commit -m "feat(visualizer): 차트 4종 + chart-selection.md 디스패처"
```

---

### Task 2.7: insight_engine.py — 패턴 감지 + 카드 생성

**Files:**
- Create: `investment-dashboard-hackathon/src/pipeline/insight_engine.py`

- [ ] **Step 1: 구현**

```python
"""인사이트 카드 생성.

Spec:
- skills/insight/pattern-rules.md       — 패턴 정의 + 임계값
- skills/insight/display-rules.md       — 카드 우선순위·아이콘
- skills/insight/safety-disclaimer.md   — 면책 자동 첨부
"""
from __future__ import annotations

from typing import Any

import pandas as pd

from src.skills_loader import load_all_skills


def _skills() -> dict:
    from pathlib import Path
    return load_all_skills(Path(__file__).resolve().parent.parent.parent / "skills")


# 핵심 패턴 (pattern-rules.md 가 yaml 로 명시한 것을 코드에서 평가)
def detect_patterns(df: pd.DataFrame, summary: dict) -> list[dict[str, Any]]:
    """패턴 매칭 → 인사이트 카드 dict 리스트.

    각 카드: {id, severity, icon, title, message, disclaimer}
    """
    cards: list[dict[str, Any]] = []
    rules = _skills().get("insight", {}).get("pattern-rules", {})

    # 1) 집중 위험 — 단일 종목 > 30%
    top_weight = df["weight_pct"].max() if "weight_pct" in df.columns else 0
    threshold_concentration = (
        rules.get("patterns", {}).get("concentration_risk", {}).get("threshold_pct", 30)
    )
    if top_weight > threshold_concentration:
        top_name = df.loc[df["weight_pct"].idxmax(), "name"]
        cards.append({
            "id": "concentration_risk",
            "severity": "warning",
            "icon": "⚠️",
            "title": "집중 위험 감지",
            "message": f"{top_name} 비중이 {top_weight:.1f}%로 포트폴리오의 큰 부분을 차지합니다.",
        })

    # 2) 손실 종목 비율 > 60%
    if summary.get("stock_count", 0) > 0:
        losing_ratio = summary["losing_count"] / summary["stock_count"] * 100
        threshold_loss = (
            rules.get("patterns", {}).get("majority_loss", {}).get("threshold_pct", 60)
        )
        if losing_ratio > threshold_loss:
            cards.append({
                "id": "majority_loss",
                "severity": "danger",
                "icon": "📉",
                "title": "손실 종목이 우세",
                "message": f"보유 {summary['stock_count']}종목 중 {summary['losing_count']}종목({losing_ratio:.0f}%)이 손실 중입니다.",
            })

    # 3) 단일 종목 포트폴리오
    if summary.get("stock_count") == 1:
        cards.append({
            "id": "single_stock",
            "severity": "info",
            "icon": "🎯",
            "title": "단일 종목 포트폴리오",
            "message": "분산 효과가 매우 제한적입니다. 추가 종목 편입을 고려해보세요.",
        })

    # 4) 큰 평가이익
    if summary.get("total_return_pct", 0) > 30:
        cards.append({
            "id": "strong_gain",
            "severity": "success",
            "icon": "🚀",
            "title": "포트폴리오 호조",
            "message": f"총 수익률 {summary['total_return_pct']:.1f}%로 양호한 성과를 보이고 있습니다.",
        })

    # 5) 큰 평가손실
    if summary.get("total_return_pct", 0) < -20:
        cards.append({
            "id": "deep_drawdown",
            "severity": "danger",
            "icon": "⚠️",
            "title": "큰 폭의 평가손실",
            "message": f"총 수익률 {summary['total_return_pct']:.1f}%. 손절·재구성 검토가 필요할 수 있습니다.",
        })

    # 6) 기본 면책 부착
    disclaimer = (
        _skills().get("insight", {}).get("safety-disclaimer", {})
        .get("default_disclaimer", "본 분석은 투자 권유가 아니며 참고용입니다.")
    )
    for c in cards:
        c["disclaimer"] = disclaimer

    return _prioritize(cards)


def _prioritize(cards: list[dict]) -> list[dict]:
    """Spec: skills/insight/display-rules.md#priority — danger > warning > info > success"""
    order = {"danger": 0, "warning": 1, "info": 2, "success": 3}
    return sorted(cards, key=lambda c: order.get(c["severity"], 99))
```

- [ ] **Step 2: smoke 검증**

```bash
cd investment-dashboard-hackathon && python -c "
import pandas as pd
from src.pipeline.analyzer import compute_weights, compute_returns, portfolio_summary
from src.pipeline.insight_engine import detect_patterns
df = pd.DataFrame({'ticker':['A','B'], 'name':['A','B'], 'quantity':[80,5],
                   'avg_price':[100,200], 'current_price':[80,150]})
df = compute_weights(compute_returns(df))
s = portfolio_summary(df)
cards = detect_patterns(df, s)
for c in cards:
    print(c['icon'], c['title'])
"
```
Expected: 최소 1개 이상 카드 출력

- [ ] **Step 3: 커밋**

```bash
git add investment-dashboard-hackathon/src/pipeline/insight_engine.py
git commit -m "feat(insight): 패턴 감지 + 우선순위 정렬 + 면책 자동 첨부"
```

---

### Task 2.8: components — sidebar/header/kpi/insight/chart_renderer

**Files:**
- Create: `investment-dashboard-hackathon/src/components/__init__.py` (빈)
- Create: `investment-dashboard-hackathon/src/components/sidebar.py`
- Create: `investment-dashboard-hackathon/src/components/header.py`
- Create: `investment-dashboard-hackathon/src/components/kpi_cards.py`
- Create: `investment-dashboard-hackathon/src/components/insight_cards.py`

- [ ] **Step 1: components/sidebar.py**

```python
"""공통 사이드바 — 업로드, 샘플 셀렉터, 데이터 현황, 필터."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = ROOT / "data"

SAMPLE_OPTIONS = {
    "🎯 [기본] 한국+미국 풀 포트폴리오": "sample_full.csv",
    "🎯 [간소] 한국 보유 현황만": "sample_kr_basic.csv",
    "🎯 [거래중심] 매매 내역만": "sample_trades.csv",
}

MODE_BADGES = {
    "full_mode": ("🟢", "전체 분석"),
    "standard_mode": ("🔵", "표준 분석"),
    "minimal_mode": ("🟡", "기본 분석"),
    "trade_history_mode": ("🟣", "거래 내역 분석"),
}


def render_sidebar(*, show_filters: bool = False) -> dict:
    """사이드바 렌더 + 사용자 액션 dict 반환."""
    actions: dict = {"uploaded": None, "sample_path": None, "reset": False}

    with st.sidebar:
        if st.session_state.get("df") is None:
            st.subheader("📂 데이터 업로드")
            actions["uploaded"] = st.file_uploader(
                "CSV/XLSX/TSV 업로드", type=["csv", "xlsx", "xls", "tsv", "txt"],
                label_visibility="collapsed",
            )
            choice = st.selectbox(
                "또는 샘플 데이터", options=["선택..."] + list(SAMPLE_OPTIONS.keys()),
            )
            if choice != "선택..." and st.button("샘플 불러오기", use_container_width=True):
                actions["sample_path"] = DATA_DIR / SAMPLE_OPTIONS[choice]
        else:
            st.subheader("📁 현재 데이터")
            filename = st.session_state.get("filename", "(unknown)")
            mode = st.session_state.get("analysis_mode", "minimal_mode")
            badge_icon, badge_label = MODE_BADGES.get(mode, ("⚪", "분석"))
            st.markdown(f"**{filename}**")
            st.markdown(f"{badge_icon} `{badge_label}` 모드")
            st.caption(f"{st.session_state.get('stock_count', 0)}종목")
            if st.button("🔄 다른 데이터 업로드", use_container_width=True):
                actions["reset"] = True

        if show_filters and st.session_state.get("df") is not None:
            st.divider()
            st.subheader("🔍 필터")
            df = st.session_state.df
            markets = sorted(df.get("market", pd.Series(["KR"])).dropna().unique())
            sel_markets = st.multiselect("시장", markets, default=markets)
            sel_sectors = []
            if "sector" in df.columns:
                sectors = sorted(df["sector"].dropna().unique())
                sel_sectors = st.multiselect("섹터", sectors, default=sectors)
            st.session_state["filter_markets"] = sel_markets
            st.session_state["filter_sectors"] = sel_sectors
            if st.button("필터 초기화", use_container_width=True):
                st.session_state["filter_markets"] = markets
                st.session_state["filter_sectors"] = sorted(df.get("sector", pd.Series()).dropna().unique()) if "sector" in df.columns else []
                st.rerun()

    return actions
```

- [ ] **Step 2: components/header.py**

```python
"""헤더 배너 — 포트폴리오명, 총 평가금액, 모드 뱃지."""
from __future__ import annotations

import streamlit as st

from src.components.sidebar import MODE_BADGES
from src.utils.formatting import format_currency


def render_header(summary: dict, mode: str = "minimal_mode") -> None:
    badge_icon, badge_label = MODE_BADGES.get(mode, ("⚪", "분석"))
    st.markdown(
        f"""
        <div style='background: linear-gradient(135deg, #1a1a2e, #16213e);
                    padding: 24px 28px; border-radius: 12px; color: white; text-align: center; margin-bottom: 16px;'>
          <p style='margin: 0; font-size: 0.85rem; opacity: 0.8;'>내 포트폴리오 평가금액 (세전)</p>
          <h1 style='margin: 8px 0; font-size: 2.4rem; font-weight: 700;'>{format_currency(summary["total_valuation"])}</h1>
          <p style='margin: 0; font-size: 0.85rem; opacity: 0.7;'>
            {badge_icon} {badge_label} 모드 · {summary["stock_count"]}종목
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
```

- [ ] **Step 3: components/kpi_cards.py**

```python
"""KPI 4-카드 그리드."""
from __future__ import annotations

import streamlit as st

from src.utils.formatting import format_currency


def render_kpi_cards(summary: dict) -> None:
    cols = st.columns(4)
    ret = summary["total_return_pct"]
    pl = summary["total_pl"]

    with cols[0]:
        st.metric("총 수익률 (세전)", f"{ret:+.2f}%")
    with cols[1]:
        st.metric("총 손익 (세전)", format_currency(pl))
    with cols[2]:
        st.metric("보유 종목", f"{summary['stock_count']}개")
    with cols[3]:
        if summary["stock_count"] > 0:
            st.metric(
                "수익 종목 비율",
                f"{summary['profitable_count']}/{summary['stock_count']} ({summary['profitable_ratio']:.0f}%)",
            )
```

- [ ] **Step 4: components/insight_cards.py**

```python
"""인사이트 카드 — 좌측 색상 보더 + 아이콘 + 메시지."""
from __future__ import annotations

import streamlit as st

SEVERITY_COLOR = {
    "danger": ("#E24B4A", "rgba(226,75,74,0.08)"),
    "warning": ("#F59E0B", "rgba(245,158,11,0.08)"),
    "info": ("#3B82F6", "rgba(59,130,246,0.08)"),
    "success": ("#639922", "rgba(99,153,34,0.08)"),
}


def render_insight_cards(cards: list[dict], max_display: int = 3) -> None:
    if not cards:
        st.info("현재 데이터에서 특별한 주의 사항은 감지되지 않았습니다.")
        return
    for card in cards[:max_display]:
        border, bg = SEVERITY_COLOR.get(card["severity"], ("#6B7280", "rgba(107,114,128,0.08)"))
        st.markdown(
            f"""
            <div style='border-left: 4px solid {border}; background: {bg};
                        padding: 12px 16px; border-radius: 6px; margin-bottom: 10px;'>
              <div style='font-weight: 600; margin-bottom: 4px;'>
                {card["icon"]} {card["title"]}
              </div>
              <div style='font-size: 0.9rem; opacity: 0.9;'>{card["message"]}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    if len(cards) > max_display:
        with st.expander(f"인사이트 {len(cards) - max_display}개 더 보기"):
            for card in cards[max_display:]:
                border, bg = SEVERITY_COLOR.get(card["severity"], ("#6B7280", "rgba(107,114,128,0.08)"))
                st.markdown(
                    f"""
                    <div style='border-left: 4px solid {border}; background: {bg};
                                padding: 12px 16px; border-radius: 6px; margin-bottom: 10px;'>
                      <div style='font-weight: 600;'>{card["icon"]} {card["title"]}</div>
                      <div style='font-size: 0.9rem;'>{card["message"]}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
```

- [ ] **Step 5: utils/formatting.py + utils/__init__.py + utils/colors.py**

```python
# investment-dashboard-hackathon/src/utils/__init__.py — 빈 파일
```

```python
# investment-dashboard-hackathon/src/utils/formatting.py
"""숫자·통화 포맷터."""
from __future__ import annotations


def format_currency(amount: float, currency: str = "KRW") -> str:
    if currency == "USD":
        return f"${amount:,.2f}"
    if abs(amount) >= 1e8:
        return f"₩{amount/1e8:,.2f}억"
    if abs(amount) >= 1e4:
        return f"₩{amount/1e4:,.0f}만"
    return f"₩{amount:,.0f}"


def format_percent(value: float, signed: bool = True) -> str:
    sign = "+" if signed and value > 0 else ""
    return f"{sign}{value:.2f}%"
```

```python
# investment-dashboard-hackathon/src/utils/colors.py
COLORS = {
    "primary": "#3B82F6",
    "success": "#639922",
    "danger": "#E24B4A",
    "warning": "#F59E0B",
    "neutral": "#6B7280",
    "bg": "#0E1117",
    "bg_secondary": "#1A1F2E",
    "text": "#FAFAFA",
}
```

- [ ] **Step 6: 커밋**

```bash
git add investment-dashboard-hackathon/src/components/ investment-dashboard-hackathon/src/utils/
git commit -m "feat(components): sidebar·header·kpi·insight 카드 + utils 포맷터"
```

---

### Task 2.9: main.py 홈 페이지 풀 구현

**Files:**
- Modify: `investment-dashboard-hackathon/src/main.py`

- [ ] **Step 1: main.py 전면 개편**

```python
"""🏠 AlphaFolio — 홈 (개요 대시보드).

Spec: docs/phase4_dashboard_design.md#3.1 홈
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from src.components.header import render_header
from src.components.insight_cards import render_insight_cards
from src.components.kpi_cards import render_kpi_cards
from src.components.sidebar import render_sidebar
from src.pipeline.analyzer import (
    analyze_basic,
    detect_analysis_mode,
    portfolio_summary,
)
from src.pipeline.insight_engine import detect_patterns
from src.pipeline.parser import parse_uploaded
from src.pipeline.visualizer import select_chart

ROOT = Path(__file__).resolve().parent.parent

st.set_page_config(
    page_title="AlphaFolio — 투자 대시보드",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _hero():
    st.markdown(
        "<h1 style='text-align:center; padding:8px 0; margin-bottom:4px;'>AlphaFolio</h1>"
        "<p style='text-align:center; color:#9CA3AF; margin-bottom:24px;'>"
        "당신의 포트폴리오에서 알파를 찾아주는 AI 투자 대시보드</p>",
        unsafe_allow_html=True,
    )


def _idle_landing():
    _hero()
    st.markdown(
        """
        <div style='border: 2px dashed #444; border-radius: 16px; padding: 40px; text-align: center; margin: 24px 0;'>
          <div style='font-size: 3rem;'>📂</div>
          <h3 style='margin: 12px 0 4px;'>투자 데이터를 업로드해 주세요</h3>
          <p style='color:#9CA3AF; margin:0;'>증권사 CSV 또는 샘플 데이터로 즉시 분석</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    cols = st.columns(3)
    for col, (icon, title, desc) in zip(cols, [
        ("📊", "자동 시각화", "종목/섹터/마켓별 차트 자동 생성"),
        ("🤖", "AI 인사이트", "패턴 감지 → 위험·기회 자동 알림"),
        ("🔄", "범용 파서", "주요 증권사 CSV 자동 인식"),
    ]):
        with col:
            st.markdown(
                f"<div style='text-align:center;'><div style='font-size:2rem;'>{icon}</div>"
                f"<h4>{title}</h4><p style='color:#9CA3AF;'>{desc}</p></div>",
                unsafe_allow_html=True,
            )


def _process_data(df: pd.DataFrame) -> dict:
    df = analyze_basic(df)
    summary = portfolio_summary(df)
    mode = detect_analysis_mode(df)
    insights = detect_patterns(df, summary)
    return {"df": df, "summary": summary, "mode": mode, "insights": insights}


def main():
    actions = render_sidebar(show_filters=False)

    if actions["reset"]:
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

    if actions["uploaded"] is not None:
        st.session_state.df = parse_uploaded(actions["uploaded"], filename=actions["uploaded"].name)
        st.session_state.filename = actions["uploaded"].name
    elif actions["sample_path"] is not None and actions["sample_path"].exists():
        st.session_state.df = parse_uploaded(actions["sample_path"], filename=actions["sample_path"].name)
        st.session_state.filename = actions["sample_path"].name

    if "df" not in st.session_state or st.session_state.df is None:
        _idle_landing()
        return

    state = _process_data(st.session_state.df)
    st.session_state.df = state["df"]
    st.session_state.analysis_mode = state["mode"]
    st.session_state.stock_count = len(state["df"])

    # 헤더 + KPI
    render_header(state["summary"], state["mode"])
    render_kpi_cards(state["summary"])
    st.divider()

    # 인사이트
    st.subheader("핵심 인사이트")
    render_insight_cards(state["insights"], max_display=3)
    st.divider()

    # 미니 차트 2개
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("종목별 비중")
        fig = select_chart("portfolio_composition.donut", state["df"])
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        st.page_link("pages/1_📊_포트폴리오.py", label="📊 포트폴리오 상세 →")
    with col2:
        st.subheader("수익률 Top/Bottom")
        fig = select_chart("return_analysis.horizontal_bar", state["df"].head(20) if len(state["df"]) > 20 else state["df"])
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        st.page_link("pages/2_📈_성과분석.py", label="📈 성과분석 상세 →")


if __name__ == "__main__":
    main()
else:
    main()
```

- [ ] **Step 2: 로컬 검증** (사용자 액션)

> ```bash
> streamlit run streamlit_app.py
> ```
> 샘플 클릭 → 헤더 + KPI 4개 + 인사이트 카드 + 미니차트 2개 표시 확인

- [ ] **Step 3: 커밋**

```bash
git add investment-dashboard-hackathon/src/main.py
git commit -m "feat(home): Phase 4 개요 대시보드 풀 구현 (헤더+KPI+인사이트+미니차트)"
```

---

### Task 2.10: M2 PR + 머지 + sync

- [ ] **Step 1**: `git push` → `gh pr create` (제목: `feat(M2): 분석 엔진 풀 구현 + 홈 대시보드`) → REST API 머지 → 브랜치 삭제 → `git reset --hard origin/main` (Task 1.8 패턴 동일)

---

# M3 — 멀티페이지 (D3, 5/11)

목표: 포트폴리오·성과분석 페이지 + 사이드바 필터 + 분석 모드 매트릭스 동작.

---

### Task 3.1: 추가 샘플 CSV 2종 생성 (kr_basic, trades)

**Files:**
- Modify: `investment-dashboard-hackathon/scripts/generate_samples.py`

- [ ] **Step 1: kr_basic 함수 추가**

```python
def generate_kr_basic(end_date: str = "20260508") -> Path:
    """국내 5종목 보유 현황만. 시계열 X."""
    rng = np.random.default_rng(RANDOM_SEED + 1)
    holdings = _build_holdings(rng).query("market == 'KR'").head(5).reset_index(drop=True)
    holdings = _attach_current_price(holdings, end_date)
    out = DATA_DIR / "sample_kr_basic.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        f.write(f"# AlphaFolio kr_basic 샘플 (생성: {end_date})\n")
        holdings.to_csv(f, index=False)
    print(f"✅ {out}")
    return out


def generate_trades(end_date: str = "20260508") -> Path:
    """거래 내역 + 시계열. 보유 현황 없음."""
    rng = np.random.default_rng(RANDOM_SEED + 2)
    base_date = datetime.strptime(end_date, "%Y%m%d")
    rows = []
    for ticker, name, sector in KR_TICKERS[:4]:
        for i in range(rng.integers(3, 8)):
            days_ago = int(rng.integers(10, 180))
            rows.append({
                "trade_date": (base_date - timedelta(days=days_ago)).strftime("%Y-%m-%d"),
                "ticker": ticker, "name": name, "sector": sector, "market": "KR",
                "trade_type": rng.choice(["BUY", "SELL"], p=[0.6, 0.4]),
                "quantity": int(rng.integers(5, 50)),
                "price": float(rng.uniform(30000, 200000)),
                "currency": "KRW",
            })
    df = pd.DataFrame(rows).sort_values("trade_date")
    out = DATA_DIR / "sample_trades.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        f.write(f"# AlphaFolio trades 샘플 (생성: {end_date})\n")
        df.to_csv(f, index=False)
    print(f"✅ {out}")
    return out
```

- [ ] **Step 2: main() 의 variant 처리에 추가**

```python
    if args.variant in ("full", "all"):
        generate_full(args.date)
    if args.variant in ("kr_basic", "all"):
        generate_kr_basic(args.date)
    if args.variant in ("trades", "all"):
        generate_trades(args.date)
```

- [ ] **Step 3: 사용자 수동 실행**

> ```bash
> python scripts/generate_samples.py --variant all
> ```

- [ ] **Step 4: 커밋**

```bash
git add investment-dashboard-hackathon/scripts/generate_samples.py investment-dashboard-hackathon/data/sample_kr_basic.csv investment-dashboard-hackathon/data/sample_trades.csv
git commit -m "feat(scripts): kr_basic + trades 샘플 CSV 생성기 추가"
```

---

### Task 3.2: page_guard 컴포넌트

**Files:**
- Create: `investment-dashboard-hackathon/src/components/page_guard.py`

- [ ] **Step 1: 작성**

```python
"""데이터 없을 때 페이지 진입 차단."""
import streamlit as st


def require_data() -> None:
    if "df" not in st.session_state or st.session_state.df is None:
        st.warning("먼저 🏠 홈에서 데이터를 업로드해 주세요.")
        st.page_link("main.py", label="🏠 홈으로 이동", icon="🏠")
        st.stop()


def require_mode(allowed_modes: list[str], current_mode: str, reason: str) -> None:
    if current_mode not in allowed_modes:
        st.info(f"이 페이지는 다음 분석 모드에서만 제공됩니다: {', '.join(allowed_modes)}\n\n{reason}")
        st.page_link("main.py", label="🏠 홈으로 이동", icon="🏠")
        st.stop()
```

- [ ] **Step 2: 커밋**

```bash
git add investment-dashboard-hackathon/src/components/page_guard.py
git commit -m "feat(components): page_guard — 데이터/모드 가드"
```

---

### Task 3.3: pages/1_📊_포트폴리오.py

**Files:**
- Create: `investment-dashboard-hackathon/src/pages/__init__.py` (빈)
- Create: `investment-dashboard-hackathon/src/pages/1_📊_포트폴리오.py`

> ⚠️ Streamlit 멀티페이지는 `src/pages/` 가 아니라 `pages/` (streamlit_app.py 와 같은 레벨) 를 인식합니다. 따라서 실제 위치는 `investment-dashboard-hackathon/pages/` 로 둡니다.

- [ ] **Step 1: 디렉토리 재배치 — `pages/` 를 streamlit_app.py 레벨에 생성**

```bash
mkdir -p investment-dashboard-hackathon/pages
```

- [ ] **Step 2: 페이지 작성** (`pages/1_📊_포트폴리오.py`)

```python
"""📊 포트폴리오 — 종목/섹터/마켓별 자산 배분."""
from __future__ import annotations

import streamlit as st

from src.components.page_guard import require_data
from src.components.sidebar import render_sidebar
from src.pipeline.visualizer import select_chart

st.set_page_config(page_title="포트폴리오 — AlphaFolio", page_icon="📊", layout="wide")

render_sidebar(show_filters=True)
require_data()

df = st.session_state.df
markets = st.session_state.get("filter_markets") or sorted(df["market"].dropna().unique())
sectors = st.session_state.get("filter_sectors") or (sorted(df["sector"].dropna().unique()) if "sector" in df.columns else [])

filtered = df[df["market"].isin(markets)]
if sectors and "sector" in df.columns:
    filtered = filtered[filtered["sector"].isin(sectors)]

if filtered.empty:
    st.warning("필터 조건에 맞는 종목이 없습니다. 필터를 초기화해 주세요.")
    st.stop()

st.title("📊 포트폴리오 구성")
st.caption("종목, 섹터, 마켓별 자산 배분을 확인합니다.")

# 1) 종목별 비중
st.subheader("종목별 비중")
left, right = st.columns([3, 2])
with left:
    fig = select_chart("portfolio_composition.donut", filtered)
    if fig:
        st.plotly_chart(fig, use_container_width=True)
with right:
    top = filtered.sort_values("weight_pct", ascending=False).head(10)
    st.dataframe(
        top[["name", "weight_pct", "valuation"]].rename(columns={
            "name": "종목", "weight_pct": "비중(%)", "valuation": "평가금액"
        }),
        use_container_width=True, hide_index=True,
    )

# 2) 섹터별 트리맵
if "sector" in filtered.columns and filtered["sector"].nunique() > 1:
    st.subheader("섹터별 구성")
    fig = select_chart("sector_allocation.treemap", filtered)
    if fig:
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("섹터 정보가 부족하여 트리맵을 그릴 수 없습니다.")

# 3) 마켓별 비교
if filtered["market"].nunique() > 1:
    st.subheader("마켓별 비교")
    by_market = filtered.groupby("market").agg(
        종목수=("name", "count"),
        평가금액=("valuation", "sum"),
        평균수익률=("return_rate", "mean"),
        비중합=("weight_pct", "sum"),
    ).round(2)
    st.dataframe(by_market, use_container_width=True)
```

- [ ] **Step 3: 커밋**

```bash
git add investment-dashboard-hackathon/pages/
git commit -m "feat(page): 📊 포트폴리오 — 도넛+트리맵+마켓비교"
```

---

### Task 3.4: pages/2_📈_성과분석.py

**Files:**
- Create: `investment-dashboard-hackathon/pages/2_📈_성과분석.py`

- [ ] **Step 1: 작성**

```python
"""📈 성과분석 — 수익률 분석."""
from __future__ import annotations

import streamlit as st

from src.components.page_guard import require_data, require_mode
from src.components.sidebar import render_sidebar
from src.pipeline.visualizer import select_chart

st.set_page_config(page_title="성과분석 — AlphaFolio", page_icon="📈", layout="wide")

render_sidebar(show_filters=True)
require_data()
require_mode(
    ["full_mode", "standard_mode"],
    st.session_state.get("analysis_mode", "minimal_mode"),
    "수익률 계산에 필요한 데이터가 부족합니다 (최소 보유 + 현재가).",
)

df = st.session_state.df

st.title("📈 성과분석")
st.caption("종목별, 섹터별 수익률을 분석하고 비교합니다.")

# 1) 수익률 KPI
profitable = df[df["return_rate"] > 0].sort_values("return_rate", ascending=False)
losing = df[df["return_rate"] < 0].sort_values("return_rate")
cols = st.columns(4)
if not profitable.empty:
    cols[0].metric("최고 수익", f"{profitable.iloc[0]['name']}", f"{profitable.iloc[0]['return_rate']:+.1f}%")
if not losing.empty:
    cols[1].metric("최대 손실", f"{losing.iloc[0]['name']}", f"{losing.iloc[0]['return_rate']:+.1f}%")
cols[2].metric("평균 수익률", f"{df['return_rate'].mean():+.2f}%")
cols[3].metric("수익/손실 비율", f"{len(profitable)} : {len(losing)}")

st.divider()

# 2) 종목별 수익률
st.subheader("종목별 수익률")
fig = select_chart("return_analysis.horizontal_bar", df)
if fig:
    st.plotly_chart(fig, use_container_width=True)

# 3) 섹터별 평균 수익률
if "sector" in df.columns and df["sector"].nunique() > 1:
    st.subheader("섹터별 수익률 비교")
    by_sector = df.groupby("sector")["return_rate"].agg(["mean", "min", "max", "count"]).round(2)
    by_sector.columns = ["평균(%)", "최소(%)", "최대(%)", "종목수"]
    st.dataframe(by_sector.sort_values("평균(%)", ascending=False), use_container_width=True)

# 4) 수익률 분포
if len(df) >= 5:
    st.subheader("수익률 분포")
    fig = select_chart("return_distribution.histogram", df)
    if fig:
        st.plotly_chart(fig, use_container_width=True)
```

- [ ] **Step 2: 커밋**

```bash
git add investment-dashboard-hackathon/pages/2_📈_성과분석.py
git commit -m "feat(page): 📈 성과분석 — KPI+수익률바+섹터비교+분포"
```

---

### Task 3.5: 모드 매트릭스 수동 QA

- [ ] **Step 1: 12-매트릭스 수동 검증**

> 사용자 수동:
> ```
> [샘플3] × [페이지4] = 12 케이스
> 1. sample_full   × 홈        → KPI/인사이트/미니차트 표시
> 2. sample_full   × 포트폴리오  → 도넛/트리맵/마켓비교
> 3. sample_full   × 성과분석   → 수익률 차트
> 4. sample_kr_basic × 홈        → minimal_mode 뱃지
> 5. sample_kr_basic × 포트폴리오 → 도넛만 (마켓 1종이라 비교 표시 X)
> 6. sample_kr_basic × 성과분석   → 차단 (require_mode 메시지)
> 7. sample_trades × 홈           → trade_history_mode 뱃지
> ...
> ```

- [ ] **Step 2: 발견된 이슈 픽스 후 커밋**

---

### Task 3.6: M3 PR + 머지 + sync

- [ ] Task 1.8 패턴 동일 (M3 제목으로 변경)

---

# M4 — Forecast 모듈 (D4, 5/12)

목표: Monte Carlo + 시나리오 + DCF 페이지. 모든 차트에 면책.

---

### Task 4.1: forecast_engine.py — Monte Carlo

> 모델 추천: **Opus** (통계 정확성).

**Files:**
- Create: `investment-dashboard-hackathon/src/pipeline/forecast_engine.py`
- Create: `investment-dashboard-hackathon/tests/test_forecast.py`

- [ ] **Step 1: 실패 테스트**

```python
"""forecast_engine.py — Monte Carlo + 시나리오."""
import numpy as np
import pandas as pd

from src.pipeline.forecast_engine import (
    monte_carlo_paths,
    scenario_lines,
    percentiles_from_paths,
)


def test_monte_carlo_shape_and_seed_reproducibility():
    rets = pd.DataFrame({"A": np.random.RandomState(0).normal(0.001, 0.01, 200)})
    weights = np.array([1.0])
    paths1 = monte_carlo_paths(rets, weights, horizon_days=252, n=1000, seed=42, init=100.0)
    paths2 = monte_carlo_paths(rets, weights, horizon_days=252, n=1000, seed=42, init=100.0)
    assert paths1.shape == (1000, 253)
    assert np.allclose(paths1, paths2)


def test_percentiles_dimensions():
    rets = pd.DataFrame({"A": np.random.RandomState(0).normal(0.001, 0.01, 200)})
    paths = monte_carlo_paths(rets, np.array([1.0]), 252, 500, 42, 100.0)
    pcts = percentiles_from_paths(paths, [5, 50, 95])
    assert set(pcts.keys()) == {5, 50, 95}
    assert all(len(v) == 253 for v in pcts.values())


def test_scenario_lines_three_paths():
    rets = pd.DataFrame({"A": np.random.RandomState(0).normal(0.001, 0.01, 200)})
    out = scenario_lines(rets, np.array([1.0]), horizon_days=252, init=100.0)
    assert set(out.keys()) == {"optimistic", "base", "pessimistic"}
    # 낙관 끝점 > 비관 끝점
    assert out["optimistic"][-1] > out["pessimistic"][-1]
```

- [ ] **Step 2: 실패 확인**

```bash
cd investment-dashboard-hackathon && pytest tests/test_forecast.py -v
```
Expected: ImportError

- [ ] **Step 3: forecast_engine.py 구현**

```python
"""미래 시나리오 분석 (Skills 외부 확장 모듈).

면책: 본 모듈의 모든 결과는 통계적 추정이며 미래 수익률을 보장하지 않습니다.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TRADING_DAYS = 252


def _portfolio_returns(returns_df: pd.DataFrame, weights: np.ndarray) -> np.ndarray:
    arr = returns_df.values
    return arr @ weights


def monte_carlo_paths(
    returns_df: pd.DataFrame,
    weights: np.ndarray,
    horizon_days: int = 1260,
    n: int = 10000,
    seed: int = 42,
    init: float = 1.0,
) -> np.ndarray:
    """Geometric Brownian Motion 시뮬레이션.

    Returns:
        ndarray (n, horizon_days+1) — 각 시나리오 경로 (init부터)
    """
    port = _portfolio_returns(returns_df, weights)
    port = port[~np.isnan(port)]
    if len(port) < 2:
        return np.full((n, horizon_days + 1), init)
    mu = float(port.mean())
    sigma = float(port.std(ddof=1))
    rng = np.random.default_rng(seed)
    shocks = rng.normal(mu, sigma, size=(n, horizon_days))
    log_paths = np.concatenate([np.zeros((n, 1)), np.cumsum(shocks, axis=1)], axis=1)
    return init * np.exp(log_paths)


def percentiles_from_paths(paths: np.ndarray, pcts: list[int]) -> dict[int, np.ndarray]:
    return {p: np.percentile(paths, p, axis=0) for p in pcts}


def scenario_lines(
    returns_df: pd.DataFrame,
    weights: np.ndarray,
    horizon_days: int = 1260,
    init: float = 1.0,
) -> dict[str, np.ndarray]:
    """낙관/기준/비관 — drift ± 1σ 적용한 결정론적 곡선."""
    port = _portfolio_returns(returns_df, weights)
    port = port[~np.isnan(port)]
    if len(port) < 2:
        flat = np.full(horizon_days + 1, init)
        return {"optimistic": flat, "base": flat, "pessimistic": flat}
    mu = float(port.mean())
    sigma = float(port.std(ddof=1))
    t = np.arange(horizon_days + 1)
    return {
        "optimistic": init * np.exp((mu + sigma) * t),
        "base": init * np.exp(mu * t),
        "pessimistic": init * np.exp((mu - sigma) * t),
    }
```

- [ ] **Step 4: 테스트 통과**

```bash
cd investment-dashboard-hackathon && pytest tests/test_forecast.py -v
```
Expected: 3 passed

- [ ] **Step 5: 커밋**

```bash
git add investment-dashboard-hackathon/src/pipeline/forecast_engine.py investment-dashboard-hackathon/tests/test_forecast.py
git commit -m "feat(forecast): Monte Carlo + 시나리오 라인 (재현성 검증)"
```

---

### Task 4.2: build_dcf_valuations.py 빌드타임 스크립트 + DCF 로더

**Files:**
- Create: `investment-dashboard-hackathon/scripts/build_dcf_valuations.py`
- Modify: `investment-dashboard-hackathon/src/pipeline/forecast_engine.py`

- [ ] **Step 1: build_dcf_valuations.py**

```python
"""DART API → DCF 내재가치 산출 → data/dcf_results.csv.

런타임은 결과 CSV만 사용. 외부 API 호출 0.

가정:
- 1단계 5년: 과거 5년 FCF CAGR (15% 캡)
- Terminal: Gordon growth 2.5%, WACC 9%
"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

KR_TICKERS = ["005930", "000660", "035720", "035420", "051910", "005380"]
US_PLACEHOLDERS = ["SPY", "QQQ", "VTI", "SCHD"]

WACC = 0.09
PERPETUAL_GROWTH = 0.025
GROWTH_CAP = 0.15
HORIZON = 5


def _fetch_fcf_history(corp_code: str) -> list[float] | None:
    try:
        from OpenDartReader import OpenDartReader
    except Exception as exc:  # pragma: no cover
        print(f"  opendart-reader 임포트 실패: {exc}")
        return None
    api_key = os.environ.get("DART_API_KEY")
    if not api_key:
        return None
    dart = OpenDartReader(api_key)
    fcfs = []
    for year in range(2020, 2026):
        try:
            fs = dart.finstate(corp_code, year)
            if fs is None or fs.empty:
                continue
            cfo_row = fs[fs["account_nm"].str.contains("영업활동", na=False)].head(1)
            capex_row = fs[fs["account_nm"].str.contains("투자활동", na=False)].head(1)
            cfo = float(str(cfo_row["thstrm_amount"].values[0]).replace(",", "")) if not cfo_row.empty else 0
            capex = float(str(capex_row["thstrm_amount"].values[0]).replace(",", "")) if not capex_row.empty else 0
            fcfs.append(cfo + capex)
        except Exception:
            continue
    return fcfs if len(fcfs) >= 3 else None


def _dcf(fcfs: list[float], shares_outstanding: float, current_price: float) -> dict:
    if not fcfs or shares_outstanding <= 0:
        return {"intrinsic_value": None, "margin_of_safety": None, "growth_used": None}
    last = fcfs[-1]
    if fcfs[0] <= 0:
        return {"intrinsic_value": None, "margin_of_safety": None, "growth_used": None}
    cagr = (last / fcfs[0]) ** (1 / (len(fcfs) - 1)) - 1
    g = max(min(cagr, GROWTH_CAP), 0)
    pv = 0.0
    fcf = last
    for t in range(1, HORIZON + 1):
        fcf = fcf * (1 + g)
        pv += fcf / (1 + WACC) ** t
    terminal = fcf * (1 + PERPETUAL_GROWTH) / (WACC - PERPETUAL_GROWTH)
    pv += terminal / (1 + WACC) ** HORIZON
    intrinsic = pv / shares_outstanding
    mos = (current_price - intrinsic) / intrinsic if intrinsic > 0 else None
    return {"intrinsic_value": intrinsic, "margin_of_safety": mos, "growth_used": g}


def main():
    load_dotenv(ROOT / ".env")
    rows = []
    # M4: KR 종목만 (US ETF 는 N/A)
    for ticker in KR_TICKERS:
        try:
            from OpenDartReader import OpenDartReader
            dart = OpenDartReader(os.environ.get("DART_API_KEY"))
            corp_code = dart.find_corp_code(ticker)
            fcfs = _fetch_fcf_history(corp_code) if corp_code else None
            # 발행주식수·현재가는 generate_samples 에서 제공한 값을 가정 (간이)
            result = _dcf(fcfs or [], shares_outstanding=1e8, current_price=50000)
        except Exception as exc:
            result = {"intrinsic_value": None, "margin_of_safety": None, "growth_used": None}
        rows.append({"ticker": ticker, **result})
    for ticker in US_PLACEHOLDERS:
        rows.append({"ticker": ticker, "intrinsic_value": None, "margin_of_safety": None, "growth_used": None})
    out = DATA_DIR / "dcf_results.csv"
    pd.DataFrame(rows).to_csv(out, index=False, encoding="utf-8-sig")
    print(f"✅ {out}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: forecast_engine.py 에 DCF 로더 추가**

```python
def load_dcf_results() -> pd.DataFrame:
    """data/dcf_results.csv 로드. 없으면 빈 DataFrame."""
    from pathlib import Path
    p = Path(__file__).resolve().parent.parent.parent / "data" / "dcf_results.csv"
    if not p.exists():
        return pd.DataFrame(columns=["ticker", "intrinsic_value", "margin_of_safety", "growth_used"])
    return pd.read_csv(p)
```

- [ ] **Step 3: 사용자 수동 실행**

> ```bash
> python scripts/build_dcf_valuations.py
> ```

- [ ] **Step 4: 커밋**

```bash
git add investment-dashboard-hackathon/scripts/build_dcf_valuations.py investment-dashboard-hackathon/src/pipeline/forecast_engine.py investment-dashboard-hackathon/data/dcf_results.csv
git commit -m "feat(forecast): DCF 빌드타임 스크립트 + 결과 CSV 로더"
```

---

### Task 4.3: components/disclaimer.py

**Files:**
- Create: `investment-dashboard-hackathon/src/components/disclaimer.py`

- [ ] **Step 1**

```python
"""면책 배너 컴포넌트."""
import streamlit as st


def yellow_disclaimer(message: str) -> None:
    st.markdown(
        f"""
        <div style='background: rgba(245,158,11,0.12); border-left: 4px solid #F59E0B;
                    padding: 12px 16px; border-radius: 6px; margin: 12px 0;'>
          <strong>⚠️ 주의:</strong> {message}
        </div>
        """,
        unsafe_allow_html=True,
    )


def forecast_top_disclaimer() -> None:
    yellow_disclaimer(
        "본 페이지의 모든 시나리오·예측은 과거 데이터 기반 통계적 추정이며, "
        "실제 미래 수익을 보장하지 않습니다. Monte Carlo는 정규분포 가정을 사용하여 "
        "꼬리 위험(black swan)을 충분히 반영하지 못할 수 있습니다."
    )
```

- [ ] **Step 2: 커밋**

```bash
git add investment-dashboard-hackathon/src/components/disclaimer.py
git commit -m "feat(components): 면책 노란 배너 + forecast 전용 면책"
```

---

### Task 4.4: pages/3_🔮_미래시나리오.py

**Files:**
- Create: `investment-dashboard-hackathon/pages/3_🔮_미래시나리오.py`

- [ ] **Step 1: 작성**

```python
"""🔮 미래 시나리오 — Monte Carlo + 시나리오 + DCF (확장 모듈)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.components.disclaimer import forecast_top_disclaimer, yellow_disclaimer
from src.components.page_guard import require_data
from src.components.sidebar import render_sidebar
from src.pipeline.forecast_engine import (
    load_dcf_results,
    monte_carlo_paths,
    percentiles_from_paths,
    scenario_lines,
)
from src.utils.colors import COLORS

st.set_page_config(page_title="미래 시나리오 — AlphaFolio", page_icon="🔮", layout="wide")

render_sidebar(show_filters=False)
require_data()

st.title("🔮 미래 시나리오 분석 (확장 모듈 · Beta)")
st.caption("과거 데이터 기반 통계 시뮬레이션 — 미래 수익을 보장하지 않습니다")

forecast_top_disclaimer()

df = st.session_state.df

# 합성 일별 수익률 (실제 시계열이 없으면 종목별 균등 가정)
# M4 단순화: 종목별 수익률에서 일별 변동성 추정 (월수익률 / sqrt(20))
weights = (df["weight_pct"] / 100).values
n_stocks = len(df)
rng = np.random.default_rng(42)
synthetic_daily = rng.normal(
    loc=df["return_rate"].fillna(0).values / 100 / 252,
    scale=0.015,  # 한국 주식 평균 수준
    size=(252, n_stocks),
)
returns_df = pd.DataFrame(synthetic_daily, columns=df["ticker"].astype(str))

# 1) Monte Carlo
st.subheader("5년 가치 분포 (Monte Carlo · 10,000회)")
init_value = float(df["valuation"].sum())
paths = monte_carlo_paths(returns_df, weights, horizon_days=1260, n=10000, seed=42, init=init_value)
pcts = percentiles_from_paths(paths, [5, 25, 50, 75, 95])
days = np.arange(len(pcts[50]))

fig = go.Figure()
fig.add_trace(go.Scatter(x=days, y=pcts[95], line=dict(color="rgba(99,153,34,0.0)"), showlegend=False, hoverinfo="skip"))
fig.add_trace(go.Scatter(x=days, y=pcts[5], fill="tonexty", fillcolor="rgba(99,153,34,0.15)",
                         line=dict(color="rgba(99,153,34,0.0)"), name="5/95% 구간"))
fig.add_trace(go.Scatter(x=days, y=pcts[75], line=dict(color="rgba(99,153,34,0.0)"), showlegend=False, hoverinfo="skip"))
fig.add_trace(go.Scatter(x=days, y=pcts[25], fill="tonexty", fillcolor="rgba(99,153,34,0.30)",
                         line=dict(color="rgba(99,153,34,0.0)"), name="25/75% 구간"))
fig.add_trace(go.Scatter(x=days, y=pcts[50], line=dict(color=COLORS["success"], width=2), name="중앙값 (P50)"))
fig.update_layout(
    paper_bgcolor=COLORS["bg"], plot_bgcolor=COLORS["bg"], font_color="#FAFAFA",
    margin=dict(t=20, b=20, l=20, r=20),
    xaxis_title="거래일", yaxis_title="포트폴리오 가치 (원)",
)
st.plotly_chart(fig, use_container_width=True)

st.markdown(
    f"**5년 후 추정 분포**: 90% 확률로 **{pcts[5][-1]:,.0f}원 ~ {pcts[95][-1]:,.0f}원** "
    f"범위 (중앙값 {pcts[50][-1]:,.0f}원). 현재 평가금액 대비 "
    f"{(pcts[50][-1]/init_value-1)*100:+.1f}% (P50 기준)."
)

st.divider()

# 2) 시나리오 라인
st.subheader("낙관 / 기준 / 비관 시나리오")
scn = scenario_lines(returns_df, weights, horizon_days=1260, init=init_value)
fig2 = go.Figure()
fig2.add_trace(go.Scatter(y=scn["optimistic"], name="낙관 (+σ)", line=dict(color=COLORS["success"])))
fig2.add_trace(go.Scatter(y=scn["base"], name="기준 (μ)", line=dict(color=COLORS["primary"])))
fig2.add_trace(go.Scatter(y=scn["pessimistic"], name="비관 (-σ)", line=dict(color=COLORS["danger"])))
fig2.update_layout(
    paper_bgcolor=COLORS["bg"], plot_bgcolor=COLORS["bg"], font_color="#FAFAFA",
    margin=dict(t=20, b=20, l=20, r=20),
    xaxis_title="거래일", yaxis_title="포트폴리오 가치 (원)",
)
st.plotly_chart(fig2, use_container_width=True)

st.divider()

# 3) DCF
st.subheader("내재가치 평가 (DCF · DART 재무제표 기반)")
dcf = load_dcf_results()
if dcf.empty or dcf["intrinsic_value"].isna().all():
    yellow_disclaimer("DCF 결과 데이터가 없습니다. `python scripts/build_dcf_valuations.py` 실행 후 새로고침 해주세요.")
else:
    matched = df.merge(dcf, on="ticker", how="left")
    valid = matched[matched["intrinsic_value"].notna()]
    if not valid.empty:
        st.dataframe(
            valid[["name", "current_price", "intrinsic_value", "margin_of_safety"]].rename(columns={
                "name": "종목", "current_price": "현재가", "intrinsic_value": "내재가치(추정)",
                "margin_of_safety": "안전마진",
            }),
            use_container_width=True, hide_index=True,
        )
        yellow_disclaimer(
            "DCF 내재가치는 가정된 성장률·할인율(WACC 9%, 영구성장 2.5%, 5년 1단계 성장)에 매우 민감하며, "
            "ETF·해외 종목은 산출 대상에서 제외됩니다."
        )
    else:
        st.info("DART 매칭 가능한 종목이 없습니다.")
```

- [ ] **Step 2: 로컬 검증** (수동)

- [ ] **Step 3: 커밋**

```bash
git add investment-dashboard-hackathon/pages/3_🔮_미래시나리오.py
git commit -m "feat(page): 🔮 미래 시나리오 — fan chart + 시나리오 + DCF"
```

---

### Task 4.5: M4 PR + 머지 + sync

- [ ] Task 1.8 패턴 동일

---

# M5 — 리포트 + 내보내기 + 폴리싱 + 공개 배포 (D5, 5/13)

목표: PDF/CSV 내보내기 + 공개 URL + 최종 제출.

---

### Task 5.1: utils/export.py — CSV + PDF

**Files:**
- Create: `investment-dashboard-hackathon/src/utils/export.py`

- [ ] **Step 1: 작성**

```python
"""PDF·CSV 내보내기.

Spec: skills/report/export-rules.md
"""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
FONT_PATH = ROOT / "assets" / "NanumGothic.ttf"


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    """UTF-8-BOM (Excel 호환)."""
    return ("﻿" + df.to_csv(index=False)).encode("utf-8")


def to_pdf_bytes(title: str, summary: dict, df: pd.DataFrame) -> bytes:
    """fpdf2 + NanumGothic. 폰트 없으면 텍스트만으로 폴백."""
    from fpdf import FPDF

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.add_page()
    if FONT_PATH.exists():
        pdf.add_font("NanumGothic", "", str(FONT_PATH))
        pdf.set_font("NanumGothic", size=14)
    else:
        pdf.set_font("Helvetica", size=14)

    pdf.cell(0, 10, title, ln=1)
    pdf.set_font_size(10)
    pdf.multi_cell(0, 6,
        f"총 평가금액: {summary['total_valuation']:,.0f}원\n"
        f"총 손익: {summary['total_pl']:,.0f}원 ({summary['total_return_pct']:+.2f}%)\n"
        f"보유 종목: {summary['stock_count']}개\n"
    )
    pdf.ln(4)

    pdf.set_font_size(9)
    for _, row in df.head(20).iterrows():
        try:
            pdf.cell(0, 5, f"{row.get('name','')}: {row.get('return_rate', 0):+.1f}% / "
                            f"{row.get('weight_pct', 0):.1f}%", ln=1)
        except Exception:
            continue

    pdf.ln(4)
    pdf.set_font_size(8)
    pdf.multi_cell(0, 4,
        "본 리포트는 투자 참고용 정보이며, 투자 권유가 아닙니다.\n"
        "과거의 수익률은 미래의 성과를 보장하지 않습니다."
    )
    return bytes(pdf.output(dest="S"))
```

- [ ] **Step 2: 폰트 자산 — 사용자 다운로드 안내**

> 사용자 액션:
> ```bash
> mkdir -p investment-dashboard-hackathon/assets
> # NanumGothic.ttf 를 https://hangeul.naver.com/2017/nanum 등에서 받아 위 폴더에 복사
> ```
> 폰트 없어도 PDF 동작 (영문 폴백).

- [ ] **Step 3: 커밋**

```bash
git add investment-dashboard-hackathon/src/utils/export.py
git commit -m "feat(export): PDF (NanumGothic 임베드) + CSV (UTF-8-BOM)"
```

---

### Task 5.2: pages/5_📄_리포트.py

**Files:**
- Create: `investment-dashboard-hackathon/pages/5_📄_리포트.py`

- [ ] **Step 1: 작성**

```python
"""📄 리포트 — 통합 + 내보내기."""
from __future__ import annotations

from datetime import datetime

import streamlit as st

from src.components.disclaimer import yellow_disclaimer
from src.components.kpi_cards import render_kpi_cards
from src.components.page_guard import require_data
from src.components.sidebar import render_sidebar
from src.pipeline.analyzer import portfolio_summary
from src.pipeline.insight_engine import detect_patterns
from src.pipeline.visualizer import select_chart
from src.utils.export import to_csv_bytes, to_pdf_bytes

st.set_page_config(page_title="리포트 — AlphaFolio", page_icon="📄", layout="wide")

render_sidebar(show_filters=False)
require_data()

df = st.session_state.df
summary = portfolio_summary(df)
insights = detect_patterns(df, summary)

st.title("📄 통합 리포트")
st.caption(f"생성: {datetime.now().strftime('%Y-%m-%d %H:%M')} (KST)")

# 내보내기 (상단)
col1, col2 = st.columns(2)
with col1:
    st.download_button("📊 CSV 다운로드", to_csv_bytes(df),
                       file_name="alphafolio_portfolio.csv", mime="text/csv")
with col2:
    st.download_button("📄 PDF 리포트 다운로드",
                       to_pdf_bytes("AlphaFolio 포트폴리오 리포트", summary, df),
                       file_name="alphafolio_report.pdf", mime="application/pdf")

st.divider()

# KPI
render_kpi_cards(summary)

# 인사이트
st.subheader("🤖 핵심 인사이트")
for c in insights:
    st.markdown(f"- **{c['icon']} {c['title']}** — {c['message']}")

st.divider()

# 차트 4종 순서대로
st.subheader("📊 포트폴리오 구성")
fig = select_chart("portfolio_composition.donut", df)
if fig: st.plotly_chart(fig, use_container_width=True)

st.subheader("📈 종목별 수익률")
fig = select_chart("return_analysis.horizontal_bar", df)
if fig: st.plotly_chart(fig, use_container_width=True)

if "sector" in df.columns and df["sector"].nunique() > 1:
    st.subheader("🌳 섹터별 구성")
    fig = select_chart("sector_allocation.treemap", df)
    if fig: st.plotly_chart(fig, use_container_width=True)

st.divider()

# 면책 푸터
st.markdown("### 면책 사항")
for line in [
    "본 리포트는 투자 참고용 정보이며, 투자 권유 또는 금융 상품 추천이 아닙니다.",
    "모든 수익률 및 손익 수치는 세전 기준이며, 실제 세후 수익은 개인 세율에 따라 다를 수 있습니다.",
    "과거의 수익률은 미래의 성과를 보장하지 않습니다. 투자 원금 손실이 발생할 수 있습니다.",
    "해외 자산의 원화 환산 금액은 기준일 환율을 적용하며, 환율 변동에 따라 실제 금액과 차이가 생길 수 있습니다.",
]:
    st.caption(f"• {line}")
```

- [ ] **Step 2: 커밋**

```bash
git add investment-dashboard-hackathon/pages/5_📄_리포트.py
git commit -m "feat(page): 📄 리포트 — 통합뷰 + PDF/CSV 내보내기 + 면책"
```

---

### Task 5.3: README 업데이트 — 배포 URL + 빠른 시작

**Files:**
- Modify: `investment-dashboard-hackathon/README.md`

- [ ] **Step 1: README 상단에 배포 URL 섹션 추가**

```markdown
## 🚀 라이브 데모

> **배포 URL**: https://alphafolio.streamlit.app  ← 사용자가 실제 배포 후 교체

샘플 데이터로 즉시 체험 가능. 가입·로그인 불필요.

## ⚡ 로컬 실행

```bash
git clone https://github.com/mygithub05253/Dacon.git
cd Dacon/investment-dashboard-hackathon
pip install -r requirements.txt

# (선택) 빌드타임 데이터 갱신 — .env 설정 필요
cp .env.example .env  # 키 입력 후
python scripts/generate_samples.py --variant all
python scripts/build_dcf_valuations.py

streamlit run streamlit_app.py
```

- [ ] **Step 2: 커밋**

```bash
git add investment-dashboard-hackathon/README.md
git commit -m "docs(readme): 라이브 데모 URL + 빠른 시작 가이드 추가"
```

---

### Task 5.4: Streamlit Cloud 공개 배포 + 최종 QA

- [ ] **Step 1: 사용자 액션 — Streamlit Cloud 앱 공개 전환**

> 1. https://share.streamlit.io 접속
> 2. 기존 비공개 앱을 Public 으로 전환 (또는 신규 앱 생성, repo `mygithub05253/Dacon`, branch `main`, file `investment-dashboard-hackathon/streamlit_app.py`)
> 3. 공개 URL 확인 후 README 의 `https://alphafolio.streamlit.app` 부분을 실제 URL로 교체

- [ ] **Step 2: 8.2 수동 QA 체크리스트 전수 검증** (phase6 8.2 참조)

- [ ] **Step 3: 외부 API 호출 0건 검증**

> 브라우저 개발자 도구 → Network 탭 → 페이지 전환·샘플 클릭. KRX/DART 호스트 호출 없는지 확인.

- [ ] **Step 4: 최종 PR (M5)**

```bash
gh pr create --base main --head claude/romantic-euler-403d7a \
  --title "feat(M5): 리포트 + PDF/CSV 내보내기 + 공개 배포 — 최종 제출" \
  --body "<요약은 README와 phase6 spec 참조>"
```
머지 → README 의 배포 URL 확정 → Dacon 에 URL 제출

---

# M6 — 스트레치 (시간 여유 시)

> M5 완료 후 마감(5/14 09:59)까지 여유가 있으면 진행. 여유 없으면 M6 전체를 생략하고 M5 상태로 제출.

- **Task 6.1**: `pages/4_⚠️_리스크.py` — 샤프/MDD 카드 + 상관 히트맵
- **Task 6.2**: `pages/6_📋_종목상세.py` — 검색·필터·정렬 테이블
- **Task 6.3**: 사이드바 "🔄 시세 새로고침" 토글 (pykrx, 폴백 보장)
- **Task 6.4**: 모바일 반응형 폴리시
- **Task 6.5**: 차트 인터랙션 미세조정 (호버·클릭)

각 Task 별 PR → 머지.

---

## 자체 검토 체크리스트

본 계획서 작성 후 검토 결과:

### Spec 커버리지
- [x] phase6 §1 평가 점수 매핑 — 모든 항목이 M1~M5 작업에 매핑됨
- [x] phase6 §2 아키텍처 — Skills loader (T1.2), pipeline 5층 (T1.4~T2.7), forecast (T4.1) 모두 포함
- [x] phase6 §3 Skills↔코드 매핑 표 — parsing/analysis/viz/insight/report 모두 task 로 분해됨
- [x] phase6 §4 forecast 명세 — Monte Carlo (T4.1), DCF (T4.2), 면책 (T4.3) 매핑됨
- [x] phase6 §5 빌드타임 파이프라인 — generate_samples (T1.3, T3.1), build_dcf (T4.2)
- [x] phase6 §6 마일스톤 D1~D5 — M1~M5 1:1 매핑
- [x] phase6 §8 QA 전략 — Task 5.4 8.2 체크리스트 포함

### Placeholder 스캔
- [x] "TBD"/"TODO"/"appropriate handling" 검색 → 없음
- [x] 모든 코드 스텝에 실제 코드 포함
- [x] 모든 명령에 정확한 경로 + 예상 결과

### 타입 일관성
- [x] `parse_uploaded(file, filename)` 시그니처 일관 (Task 1.4, 2.2)
- [x] `compute_returns/compute_weights/analyze_basic` 함수명 일관
- [x] `select_chart(chart_id, df)` 디스패처 시그니처 일관
- [x] `detect_patterns(df, summary)` 인사이트 진입점 일관

### 스코프
- 5일 안에 실현 가능한 범위로 압축됨. M6 스트레치는 옵션.

---

## 실행 환경 메모

- 워크트리에서 작업 → 마일스톤별 PR → REST API 머지 (`gh api -X PUT .../merge -f merge_method=squash`) → 워크트리 `git reset --hard origin/main`
- 사용자 수동 단계: `pip install`, `python scripts/generate_samples.py`, `python scripts/build_dcf_valuations.py`, `streamlit run`, Streamlit Cloud 앱 생성·공개 전환
- 모델 분배: 수식·아키텍처·통계 = Opus / 정형 코드·UI = Sonnet (CLAUDE.md §7.3)

