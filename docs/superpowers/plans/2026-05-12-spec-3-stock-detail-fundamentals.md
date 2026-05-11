# Spec-3 종목 상세 강화 + 재무·공시·가격 탭 — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL — `superpowers:subagent-driven-development` 또는 `superpowers:executing-plans` 를 사용해 task-by-task 진행. Steps 는 checkbox(`- [ ]`)로 추적.

**Goal:** `pages/4_📋_종목상세.py` 를 4탭(재무·공시·가격·한 줄 진단)으로 확장하고, KR=OpenDartReader / US=yfinance 기반 펀더멘털·공시·뉴스 데이터를 빌드타임 캐시(json.gz)로 시연. 신규 skill 2종(`fundamental-metrics`, `disclosure-anomaly`)으로 Skills.md 설계 25점 보강.

**Architecture:**
```
scripts/build_fundamentals.py  (빌드타임 1회)
  ├─ OpenDartReader  → data/financials/<corp>.json.gz, data/disclosures/<corp>.json.gz
  └─ yfinance        → data/financials_us/<tk>.json.gz, data/news_us/<tk>.json.gz

src/pipeline/fundamentals.py  (런타임)
  ├─ load_financials(ticker, market)        → dict[str, DataFrame]
  ├─ load_disclosures(ticker, market)       → DataFrame
  ├─ compute_fundamental_metrics(...)       → dict (PER/PBR/ROE/부채비율)
  └─ detect_disclosure_anomaly(...)         → list[dict]

src/components/stock_detail_panel.py  (UI)
  ├─ render_financials_tab(ticker, market)
  ├─ render_disclosures_tab(ticker, market)
  ├─ render_price_tab(ticker, market)         ← src/utils/price_provider 재사용
  └─ render_summary_card(ticker, market)      ← 한 줄 진단

pages/4_📋_종목상세.py  (확장)
  └─ 종목 선택 selectbox → session_state["selected_ticker"] → stock_detail_panel 렌더
```

**Tech Stack:** Python 3.10+, Streamlit ≥ 1.44, pandas, plotly(graph_objects), pykrx, yfinance, OpenDartReader(빌드만), gzip(stdlib), pytest, Playwright(smoke).

**Spec source:** [`docs/superpowers/specs/2026-05-10-spec-3-stock-detail-fundamentals-design.md`](../specs/2026-05-10-spec-3-stock-detail-fundamentals-design.md)

**Workflow per task:** `git fetch origin && git checkout -b <branch> origin/main` → 코드 → 테스트 → commit → push → `gh pr create` → `gh pr merge --auto --squash`. 매 task별 PR. (CLAUDE.md / skills/git-workflow 규칙 준수)

**Hybrid model 전략:**
- 빌드 스크립트 설계, 펀더멘털 계산 로직 = Opus
- skill 2종(.md) 작성 = Opus
- 데코레이터·st.metric 호출 추가, 탭 컨테이너 = Sonnet
- 통합 테스트 = Opus

---

## 0. 범위 축소 결정 (마감 5/13 21:00 KST 제약)

원래 spec 의 §11 일정은 5/12~5/17 5일치지만, **웹 URL 1차 제출이 5/13 21:00**이고 그 이후는 1차 투표 진행 중 개선만 가능. 따라서 본 plan 은:

| 항목 | 원안 (spec §4.1) | 본 plan 축소 |
|------|-----------------|------|
| KR 빌드 범위 | 전 종목 ~2,700개 (7~10시간) | **샘플 10종 + 추후 확장** (보유 종목 우선) |
| US 빌드 범위 | 화이트리스트 10종 | 보유 종목 SPY/QQQ/VTI/SCHD 4종 우선 |
| Sprint 0 빌드 시간 | 10시간 | 5분 |
| 탭 4개 구현 | 5/13~5/16 단계별 | **5/12~5/13 일괄** |
| 신규 skill 2종 | 5/14~5/15 | 5/13 오전 |
| 1차 투표 종료 전 풀빌드 | 5/13 빌드 | **5/14 이후 비동기 보강** (URL 동작에는 영향 X) |

런타임 코드는 풀빌드 산출물이 들어와도 그대로 동작하도록 설계(파일 누락 시 빈 상태 카드).

---

## 1. 진행 상황 스냅샷 (2026-05-12 기준)

| 항목 | 상태 |
|------|------|
| Spec-1 (M9 데이터 입력 UX) | ✅ #34까지 완료 |
| Spec-2 (M9.2 Skills 가시화) | ✅ #42까지 완료 |
| Spec-3 design 문서 | ✅ approved |
| Spec-3 plan 문서 | 🟡 본 PR |
| `scripts/build_fundamentals.py` | ❌ |
| `data/financials/` `data/disclosures/` `data/financials_us/` `data/news_us/` | ❌ |
| `src/pipeline/fundamentals.py` | ❌ |
| `src/components/stock_detail_panel.py` | ❌ |
| `pages/4_📋_종목상세.py` 4탭 확장 | ❌ |
| `skills/analysis/fundamental-metrics.md` | ❌ |
| `skills/insight/disclosure-anomaly.md` | ❌ |
| README Spec-3 섹션 | ❌ |

---

## File Structure

### Create
| 경로 | 책임 |
|------|------|
| `investment-dashboard-hackathon/docs/superpowers/plans/2026-05-12-spec-3-stock-detail-fundamentals.md` | 본 plan (Task 0) |
| `scripts/build_fundamentals.py` | KR(OpenDartReader)·US(yfinance) → json.gz (Task 1) |
| `data/financials/<corp_code>.json.gz` | KR BS/IS/CF 캐시 (Task 1 산출) |
| `data/disclosures/<corp_code>.json.gz` | KR 공시 메타 캐시 (Task 1 산출) |
| `data/financials_us/<ticker>.json.gz` | US income/balance 캐시 (Task 1 산출) |
| `data/news_us/<ticker>.json.gz` | US 뉴스 캐시 (Task 1 산출) |
| `src/pipeline/fundamentals.py` | load·compute·detect (Task 2) |
| `src/components/stock_detail_panel.py` | 4탭 + 한 줄 진단 (Task 3) |
| `skills/analysis/fundamental-metrics.md` | 신규 skill (Task 4) |
| `skills/insight/disclosure-anomaly.md` | 신규 skill (Task 4) |
| `tests/test_fundamentals.py` | 유닛 (Task 5) |

### Modify
| 경로 | 변경 |
|------|------|
| `pages/4_📋_종목상세.py` | 종목 선택 셀렉트 → 패널 렌더 (Task 3) |
| `skills/analysis/INDEX.md` `skills/insight/INDEX.md` | 신규 skill 등록 (Task 4) |
| `src/pipeline/skills_trace.py` (검토) | 신규 skill ID `analysis/fundamental-metrics`, `insight/disclosure-anomaly` 카운트에 포함되는지 확인 |
| `tests/smoke_e2e.py` | `smoke_skills_coverage()` 목표치 +2 갱신 (Task 5) |
| `investment-dashboard-hackathon/README.md` | Spec-3 섹션 (Task 5) |
| `requirements.txt` | 이미 `OpenDartReader`, `yfinance` 포함되어 있는지 확인 (변경 없음 예상) |

---

## Pre-flight Checks

작업 시작 전 1회 확인:

- [ ] **현 main 동기화**
  ```powershell
  git fetch origin
  git log origin/main --oneline -5
  ```
- [ ] **테스트 베이스라인**
  ```powershell
  $env:PYTHONUTF8=1
  python -m pytest investment-dashboard-hackathon/tests -q
  ```
- [ ] **OpenDartReader / yfinance import**
  ```powershell
  python -c "import OpenDartReader, yfinance; print('ok')"
  ```
- [ ] **DART_API_KEY** (.env)
  ```powershell
  python -c "from dotenv import load_dotenv; load_dotenv(); import os; print(bool(os.getenv('DART_API_KEY')))"
  ```
  미설정 시 → KR 빌드는 스킵하고 US 빌드만 진행 (런타임 graceful empty state).

---

## Task 0: 본 plan 문서 (현 PR)

- [x] Step 0.1: 브랜치 `feature/hackathon/spec3-plan` 생성
- [x] Step 0.2: plan 문서 작성
- [ ] Step 0.3: commit `docs(spec3): 종목 상세 강화 plan 문서` + push + PR `docs(spec3): Spec-3 implementation plan` + Auto Merge

---

## Task 1: 빌드 스크립트 + 샘플 10종 캐시 산출

**Files:** Create `scripts/build_fundamentals.py`, `data/financials/`, `data/disclosures/`, `data/financials_us/`, `data/news_us/`

**핵심 설계 결정:**
- CLI 인자: `--variant {sample, all, kr, us}` 로 범위 선택
  - `sample` (default): `data/sample_full.csv` 의 ticker 목록만 빌드 (10종)
  - `kr` / `us` / `all` 은 ticker_master 전체 순회
- KR `OpenDartReader` 가 `corp_code` 단위라서 `ticker` ↔ `corp_code` 매핑은 `ticker_master.sqlite` (Spec-1 산출) 의 `corp_code` 컬럼 활용
- 모든 파일은 `gzip` 으로 압축, JSON serializable 보장 (`Timestamp` → ISO string)
- 빈 응답·예외는 로그만 남기고 continue (해당 종목은 런타임 빈 상태로 처리)

**Steps:**

- [ ] Step 1.1: 브랜치 `feature/hackathon/spec3-build-script`
- [ ] Step 1.2: `scripts/build_fundamentals.py` 작성
  - `build_kr_sample(tickers)`, `build_us_sample(tickers)`, `build_full_kr()`, `build_full_us()`, `main()` CLI
  - `--variant sample` 기본값
  - DART rate limit 보호: `time.sleep(0.15)` per call
  - gzip 인코딩: `gzip.open(path, "wt", encoding="utf-8")` + `json.dump(..., default=str)`
- [ ] Step 1.3: 보유 종목 10종 빌드 실행 (`python scripts/build_fundamentals.py --variant sample`)
- [ ] Step 1.4: 산출물 크기 확인 (`ls data/financials data/disclosures data/financials_us data/news_us`)
- [ ] Step 1.5: 산출물 `git add data/financials/ data/disclosures/ data/financials_us/ data/news_us/`
- [ ] Step 1.6: commit `feat(spec3): build_fundamentals.py + 샘플 10종 캐시` + push + PR + Auto Merge

**Verify:** `data/financials/00126380.json.gz` (삼성전자) 등 10개 파일 존재. gzip 압축 풀어 JSON 파싱 OK.

---

## Task 2: `src/pipeline/fundamentals.py` — load/compute/detect

**Files:** Create `src/pipeline/fundamentals.py`

**함수 시그니처:**

```python
def load_financials(ticker: str, market: str) -> dict[str, "pd.DataFrame"]:
    """{'bs': DataFrame, 'is': DataFrame, 'cf': DataFrame} or {}."""

def load_disclosures(ticker: str, market: str) -> "pd.DataFrame":
    """공시(KR) 또는 뉴스(US) 통합 DataFrame. 빈 응답 시 빈 DataFrame."""

def compute_fundamental_metrics(
    bs_df: "pd.DataFrame",
    is_df: "pd.DataFrame",
    current_price: float,
    shares_outstanding: int | None,
) -> dict:
    """{'per': float|None, 'pbr': ..., 'roe': ..., 'debt_ratio': ...}.
    EPS=0, BPS=0 등 0 나눗셈은 None 으로 폴백."""

def detect_disclosure_anomaly(disclosures_df: "pd.DataFrame") -> list[dict]:
    """[{type, severity, message, date}, ...]. spec §6 SkillB 의 3종 패턴."""
```

**Skills 계측 (Spec-2 연계):**
- `compute_fundamental_metrics()` 진입부에서 `trace.record("analysis/fundamental-metrics", ctx)` 또는 `@uses_skill("analysis/fundamental-metrics")` 부착
- `detect_disclosure_anomaly()` 에 `@uses_skill("insight/disclosure-anomaly")`

**Steps:**

- [ ] Step 2.1: 브랜치 `feature/hackathon/spec3-fundamentals-pipeline`
- [ ] Step 2.2: `fundamentals.py` 작성 (4개 함수 + private `_load_gzip()`)
- [ ] Step 2.3: gzip 파일 누락·손상 케이스 silent fallback (`try/except → 빈 결과`)
- [ ] Step 2.4: `@uses_skill` / `trace.record` 부착
- [ ] Step 2.5: pytest 베이스라인 통과
- [ ] Step 2.6: commit `feat(spec3): fundamentals.py — load/compute/detect` + push + PR + Auto Merge

**Verify:** `load_financials("005930", "KR")` 호출 시 dict 반환, 누락 종목은 `{}` 반환.

---

## Task 3: `stock_detail_panel.py` + `pages/4_종목상세.py` 통합

**Files:**
- Create `src/components/stock_detail_panel.py`
- Modify `pages/4_📋_종목상세.py`

**UI 요건 (spec §5.2~§5.5):**

| 탭 | 컴포넌트 |
|----|---------|
| 재무 | 4개 핵심 지표 카드(PER/PBR/ROE/부채비율) + 분기 IS 막대 차트 + 자산/부채/자본 요약 |
| 공시 | 최근 1년 공시 타임라인 + 종류 필터(`st.multiselect`) + 이상 패턴 마커 |
| 가격 | Plotly candlestick + 60일 이동평균 + 거래량 바 + 6개월 수익률 / 최대 낙폭 |
| 한 줄 진단 | `f"{per_label} ({benchmark}) / {disclosure} / {price}"` — severity → `st.success/warning/error` |

**`pages/4_종목상세.py` 통합 방식:**

기존 페이지를 보존하면서 행 선택을 위해 `st.selectbox("종목 선택", options=df["name"])` 을 테이블 위에 추가. 선택값을 `st.session_state["selected_ticker"]` 에 저장 → `stock_detail_panel.render(ticker, market)` 호출.

> `st.dataframe` 자체 행 클릭은 Streamlit 1.44 에서 안정적으로 사용하기 까다로움. selectbox 가 단순·안정.

**Steps:**

- [ ] Step 3.1: 브랜치 `feature/hackathon/spec3-detail-panel`
- [ ] Step 3.2: `stock_detail_panel.py` — 4개 render 함수 + `render(ticker, market)` 엔트리
- [ ] Step 3.3: 가격 탭 = `src/utils/price_provider.py` 의 `_fetch_kr_price` / `_fetch_us_price` 패턴 재사용 + pykrx `get_market_ohlcv_by_date` / yfinance `Ticker.history(period="6mo")`
- [ ] Step 3.4: 한 줄 진단 — severity 결정 로직 (`high` → `st.error`, `medium` → `st.warning`, 그 외 `st.success`)
- [ ] Step 3.5: `pages/4_📋_종목상세.py` 상단에 selectbox + 패널 렌더
- [ ] Step 3.6: 데이터 누락 시 graceful empty state (각 탭에 "데이터 없음" 카드)
- [ ] Step 3.7: pytest 통과 + Streamlit 로컬 시동 (수동 1회 — 4탭 모두 렌더)
- [ ] Step 3.8: commit `feat(spec3): stock_detail_panel 4탭 + 종목상세 페이지 연동` + push + PR + Auto Merge

**Verify:** 삼성전자(005930), SPY 각각 선택 시 4탭 모두 렌더. 누락 종목 선택 시 빈 상태 카드 표시.

---

## Task 4: 신규 Skill 2종 + INDEX 등록

**Files:**
- Create `skills/analysis/fundamental-metrics.md`
- Create `skills/insight/disclosure-anomaly.md`
- Modify `skills/analysis/INDEX.md`, `skills/insight/INDEX.md`

**Spec source:** spec §6 (전문 YAML 포함).

**Steps:**

- [ ] Step 4.1: 브랜치 `feature/hackathon/spec3-new-skills`
- [ ] Step 4.2: 두 .md 파일 작성 — spec §6 의 YAML 본문 + 한국어 설명 + extension_points
- [ ] Step 4.3: 각 INDEX.md 에 신규 항목 추가 (파이프라인 위치·의존 관계 명시)
- [ ] Step 4.4: skills_trace 의 25 → 27 총 카운트 검토 (`src/pipeline/skills_loader.py` 가 폴더 스캔 방식이면 자동 갱신)
- [ ] Step 4.5: commit `feat(spec3): fundamental-metrics + disclosure-anomaly skill 2종` + push + PR + Auto Merge

**Verify:** 사이드바 "사용된 Skills (N/27)" 또는 (N/25 + 2) 카운트 갱신, 분석 1회 후 두 신규 skill 모두 활성 표시.

---

## Task 5: 테스트 + README + smoke 확장

**Files:**
- Create `tests/test_fundamentals.py`
- Modify `tests/smoke_e2e.py`
- Modify `investment-dashboard-hackathon/README.md`

**테스트 케이스:**

| 함수 | 케이스 |
|------|--------|
| `compute_fundamental_metrics` | 정상 / EPS=0 → PER=None / 빈 BS → 모든 지표 None |
| `detect_disclosure_anomaly` | 유상증자 1건 → `[{severity: 'high'}]` / 빈 입력 → `[]` |
| `load_financials` | 존재하는 파일 / 누락 파일 → `{}` / 손상 gzip → `{}` |
| `load_disclosures` | KR 정상 / US 정상 / 누락 → 빈 DataFrame |

**smoke E2E 확장:**
- 샘플 데이터 분석 후 `len(active_skills) >= 17` 인 기존 검증 유지
- 추가: 두 신규 skill ID 가 `skills_loader.list_all()` 에 포함되는지 단언

**README Spec-3 섹션 (`M9.3 — 종목 상세 강화 (Spec-3)`):**
- 4탭 구조 다이어그램
- 빌드 명령: `python scripts/build_fundamentals.py --variant sample`
- 신규 skill 2종 → 평가 매핑
- 데이터 신선도 캡션 위치

**Steps:**

- [ ] Step 5.1: 브랜치 `feature/hackathon/spec3-tests-readme`
- [ ] Step 5.2: `tests/test_fundamentals.py` 작성
- [ ] Step 5.3: `tests/smoke_e2e.py` 의 `smoke_skills_coverage()` 갱신 (analysis ≥ 7, insight ≥ 4)
- [ ] Step 5.4: README 에 Spec-3 섹션 추가
- [ ] Step 5.5: pytest 전체 통과 (`python -m pytest investment-dashboard-hackathon/tests -q`)
- [ ] Step 5.6: smoke 통과 (`$env:PYTHONUTF8=1; python investment-dashboard-hackathon/tests/smoke_e2e.py`)
- [ ] Step 5.7: commit `docs+test(spec3): README Spec-3 섹션 + fundamentals 유닛 + smoke 확장` + push + PR + Auto Merge

---

## 완료 기준

- [ ] `data/financials/` `data/disclosures/` 에 보유 10종 캐시 존재
- [ ] `pages/4_📋_종목상세.py` 에서 종목 선택 → 4탭 렌더링 정상
- [ ] 누락 데이터 종목 선택 시 4탭 모두 빈 상태 카드 (크래시 없음)
- [ ] 신규 skill 2종이 사이드바 패널에서 활성 표시
- [ ] `한 줄 진단` 카드의 severity → success/warning/error 색상 분기 동작
- [ ] pytest 전체 통과, smoke 통과
- [ ] README Spec-3 섹션 머지

---

## Risk / Rollback

- **위험 1:** OpenDartReader 가 종목별로 데이터 구조가 미세하게 다름(연결재무 / 별도재무 차이, 분기별 키 결측) → 빈 응답 시 silent fallback 으로 graceful 처리.
- **위험 2:** yfinance `financials` / `news` 가 일부 ETF (SPY 등) 에서 빈 응답 → 빈 상태 카드 + "ETF 는 펀더멘털 미적용" 안내.
- **위험 3:** `st.dataframe` 행 선택의 불안정성 → selectbox 로 대체 (UX 약간 낮지만 안정성 우선).
- **위험 4:** DART API 키 미설정 환경 → KR 빌드 스킵, US 빌드만 실행. 런타임은 양쪽 모두 graceful empty.
- **롤백:** 모든 task PR 단위. 문제 시 해당 PR revert. 산출물 파일은 `data/.gitignore` 추가가 아닌 명시적 commit 이라 revert 한 번으로 깔끔히 제거.

---

## 일정 매핑

| 시점 | task | 비고 |
|------|------|------|
| 5/12 (오늘) 저녁 | Task 0 + 1 | 빌드 스크립트 + 샘플 10종 캐시 |
| 5/13 오전 | Task 2 + 4 | fundamentals.py + skill 2종 |
| 5/13 오후 | Task 3 | 4탭 + 페이지 통합 |
| 5/13 저녁 | Task 5 | 테스트 + README + smoke + **5/13 21:00 마감 직전 머지** |
| 5/14~5/17 (선택) | KR 풀빌드 비동기 실행, 추가 PR | 1차 투표 진행 중 |
