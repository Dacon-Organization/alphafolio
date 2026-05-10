---
name: Spec-3 종목 상세 강화 + 재무·공시·가격 탭
description: 종목 상세 페이지에 재무/공시/가격 탭 추가, OpenDART·yfinance 빌드타임 캐시, 신규 skill 2개로 Skills.md 설계 점수 보강
status: approved
created: 2026-05-10
target_completion: 2026-05-17 (1차 투표 종료 전)
evaluation_impact: 범용성 25점 + Skills.md 설계 25점 + 실용성·창의성 10점 (총 60점 영향)
---

# Spec-3 — 종목 상세 강화 + 재무·공시·가격 탭

## 1. 배경 / 문제

현재(M8 시점) `pages/4_📋_종목상세.py`는 보유 종목을 **단순 표 형태**로만 표시한다. 종목별 재무제표, 공시 이력, 가격 추이 등 깊은 분석 정보가 전혀 제공되지 않아 아래 3가지 결정적 갭이 발생한다:

1. **재무 데이터 부재** — 보유 종목의 PER·PBR·ROE 등 기초 펀더멘털 지표를 대시보드 내에서 확인할 수 없다. "DART나 이런 곳에서 가져와서 DB처럼 보유"를 사용자가 명시 요청한 상태.

2. **공시 히스토리 부재** — 유상증자·자기주식 취득 등 주가에 영향을 줄 수 있는 공시 이벤트가 대시보드에 반영되지 않는다. 실용적 투자 판단 지원 기능으로 평가자에게 어필 불가.

3. **Skills.md 설계 점수 보완 필요** — 현재 skills/analysis·insight 폴더가 존재하나 펀더멘털 계산·공시 감지 관련 스킬이 누락된 상태. 신규 skill 2개 추가로 **Skills.md 설계 25점** 영역을 직접 보강할 수 있다.

대회 평가 기준상 이 보강은 **범용성 25점 + Skills.md 설계 25점 + 실용성·창의성 10점**, 총 **60점 노출 영역**에 영향을 미치며, 차별화 포인트로 작용한다.

## 2. 목표 / 비목표

### 목표

- 종목 상세 페이지에 **탭 4개** 추가: [재무 / 공시 / 가격 / 한 줄 진단]
- **KR 종목**: OpenDartReader로 BS/IS/CF 3장표(최근 4분기) + 최근 1년 공시 메타 수집
- **US 종목**: yfinance.financials / yfinance.news 로 KR과 대칭 구성
- **"이 종목 한 줄 진단" 카드**: 펀더멘털 + 공시 + 가격 추이를 단일 인사이트로 종합
- **신규 skill 2개** 작성으로 Skills.md 설계 25점 직접 보강
  - `skills/analysis/fundamental-metrics.md`
  - `skills/insight/disclosure-anomaly.md`
- 모든 데이터는 **빌드타임 캐시** → 평가자에게 API 키 노출 없이 즉시 시연 가능
- Spec-1의 `ticker_master.sqlite` 위에 재무·공시 풀데이터 레이어를 추가하는 **C 깊이** 아키텍처

### 비목표

- 실시간 호가창·체결 데이터 (대회 범위 밖)
- 차트 라이브러리 변경 (Plotly 유지)
- 사용자 watchlist 저장 (무인증 단발 데모)
- 모바일 전용 UX (PC 시연 가정)
- 다국어 지원 (한국어 우선)

## 3. 사용자 시나리오

### S1. KR 종목 상세 — 삼성전자 분석

1. 평가자가 [📋 종목상세] 페이지 접속
2. 보유 종목 표에서 "삼성전자(005930)" 행 클릭
3. 우측 상세 패널이 펼쳐지며 탭 4개 표시: [재무 / 공시 / 가격 / 한 줄 진단]
4. **재무 탭**: 분기 4개 BS/IS/CF 요약 + 매출·영업이익·당기순이익 미니 트렌드 차트
5. **공시 탭**: 최근 1년 공시 타임라인 (제목·일자), 종류 필터 [정기/주요사항/지분/기타]
6. **가격 탭**: 6개월 OHLCV 캔들 차트 + 거래량 + 60일 이동평균
7. **한 줄 진단**: `"PER 8.2 (업종 평균 12.5 대비 저평가) / 최근 30일 공시 3건 (특이 없음) / 6개월 +12.4%"`

### S2. US 종목 상세 — AAPL 분석

1. 보유 종목 표에서 "AAPL" 행 클릭
2. 재무 탭: yfinance.financials 기반 4분기 IS 요약
3. 공시 탭: yfinance.news 기반 최근 뉴스 타임라인 (DART 공시 대체)
4. 가격 탭: 6개월 OHLCV + 이동평균 (동일 컴포넌트, market 파라미터만 변경)
5. 한 줄 진단: `"P/E 28.4 (업종 평균 24.1 소폭 고평가) / 최근 뉴스 5건 (실적 발표 포함) / 6개월 +18.7%"`

### S3. 이상 공시 종목 — 유상증자 발표 종목

1. 공시 탭 타임라인 상단에 `🔴 유상증자 발표` 강조 마커 표시
2. 한 줄 진단 카드에 경고 레이블: `"최근 15일 유상증자 발표 — EPS 희석 검토 필요"`
3. 재무 탭에서 EPS 추이가 하락세이면 자동으로 `⚠️` 아이콘 병기

## 4. 시스템 아키텍처

### 4.1 빌드타임 산출물 (Spec-1 ticker_master 위에 보강)

```
scripts/build_fundamentals.py  (신규)
  ├─ OpenDartReader → KR 전 종목 최근 4분기 BS/IS/CF
  │    산출: data/financials/<corp_code>.json.gz  (종목별 분할, gzip)
  ├─ OpenDartReader → KR 전 종목 최근 1년 공시 메타
  │    산출: data/disclosures/<corp_code>.json.gz
  └─ yfinance.Ticker.financials → US 화이트리스트
       산출: data/financials_us/<ticker>.json.gz
            data/news_us/<ticker>.json.gz
```

**빌드 산출물 규격**:

| 파일 | 크기 추정 | 키 |
|------|----------|---|
| `data/financials/<corp_code>.json.gz` | ~2~5KB/종목 | `{bs: [...], is: [...], cf: [...]}` |
| `data/disclosures/<corp_code>.json.gz` | ~1~3KB/종목 | `[{title, date, type, rcept_no}]` |
| `data/financials_us/<ticker>.json.gz` | ~1~2KB/티커 | `{income: {...}, balance: {...}}` |
| `data/news_us/<ticker>.json.gz` | ~2~4KB/티커 | `[{title, date, link}]` |

**빌드 실행 환경**: 로컬 1회 → 산출물 `git commit` → 런타임은 파일 읽기만. `DART_API_KEY`는 빌드 환경 `.env`에만 존재.

### 4.2 런타임 컴포넌트 추가

```
src/pipeline/
  └─ fundamentals.py  (신규)
      - load_financials(ticker, market) → BS/IS/CF DataFrame 딕셔너리
      - load_disclosures(ticker, market) → 공시 DataFrame
      - compute_fundamental_metrics(bs_df, is_df, current_price) → 지표 dict
      - detect_disclosure_anomaly(disclosures_df) → 이상 패턴 리스트

src/components/
  └─ stock_detail_panel.py  (신규)
      - render_financials_tab(ticker, market)
      - render_disclosures_tab(ticker, market)
      - render_price_tab(ticker, market)
      - render_summary_card(ticker, market)  ← 한 줄 진단

pages/4_📋_종목상세.py  (보강)
  - 행 클릭 → st.session_state["selected_ticker"] 갱신
  - 우측 col에 stock_detail_panel 조건부 렌더
```

### 4.3 데이터 흐름 다이어그램

```
[빌드타임]                        [런타임]
                                          ┌─────────────────────┐
OpenDartReader ──→ json.gz ──┐            │ pages/4_종목상세.py  │
yfinance       ──→ json.gz ──┼─ git ──→   │  행 클릭             │
                              │            │  ↓ session_state     │
                              │            │  stock_detail_panel  │
                              │            │   ├─ load_financials ─┤──→ render_financials_tab
                              │            │   ├─ load_disclosures ┤──→ render_disclosures_tab
                              └────────────┤   ├─ price_provider  ─┤──→ render_price_tab
                                           │   └─ compute_metrics ─┤──→ render_summary_card
                                           └─────────────────────┘
```

## 5. 컴포넌트 상세 명세

### 5.1 빌드 스크립트 (`scripts/build_fundamentals.py`)

```python
# 의사코드
def build_kr_fundamentals(dart, ticker_list):
    """KR 종목 재무제표 + 공시 빌드"""
    for corp_code in ticker_list:
        try:
            # 3장표: BS=재무상태표, IS=손익계산서, CF=현금흐름표
            bs = dart.finstate(corp_code, "2024", "CFS")  # 연결재무제표
            is_ = dart.finstate(corp_code, "2024", "CFS")
            cf = dart.finstate(corp_code, "2024", "CFS")

            payload = {"bs": bs.to_dict(), "is": is_.to_dict(), "cf": cf.to_dict()}
            save_gzip(f"data/financials/{corp_code}.json.gz", payload)

            # 공시 메타 (최근 1년)
            disclosures = dart.list(corp_code, start="20250510", kind_detail="all")
            save_gzip(f"data/disclosures/{corp_code}.json.gz", disclosures.to_dict())

            time.sleep(0.15)  # DART rate limit 보호 (분당 400건)
        except Exception as e:
            log_warning(corp_code, e)
            continue


def build_us_fundamentals(whitelist):
    """US 화이트리스트 재무 + 뉴스 빌드"""
    for ticker in whitelist:
        try:
            t = yfinance.Ticker(ticker)
            save_gzip(f"data/financials_us/{ticker}.json.gz", {
                "income": t.financials.to_dict(),
                "balance": t.balance_sheet.to_dict(),
            })
            save_gzip(f"data/news_us/{ticker}.json.gz", t.news)
        except Exception as e:
            log_warning(ticker, e)
```

**실행 예상 시간**: KR 전 종목(~2700개) ≈ 7~10시간 (rate limit 0.15s/건). 증분 실행 `--since 날짜` 지원.

### 5.2 재무 탭 (`render_financials_tab`)

**레이아웃**:

```
┌────────────────────────────────────────────────────────┐
│  [재무] [공시] [가격] [한 줄 진단]                      │
│──────────────────────────────────────────────────────  │
│  ● 핵심 지표                                           │
│  PER: 8.2   PBR: 1.3   ROE: 17.4%   부채비율: 34.8%  │
│  업종 평균: PER 12.5 / PBR 1.9                        │
│                                                        │
│  ● 분기 손익 (최근 4분기)                              │
│  [막대 차트: 매출 / 영업이익 / 당기순이익]             │
│  Q1 2025 | Q2 2025 | Q3 2025 | Q4 2025               │
│                                                        │
│  ● 재무상태표 요약                                     │
│  자산총계  |  부채총계  |  자본총계                    │
│  260.9T   |  91.0T    |  169.9T                       │
└────────────────────────────────────────────────────────┘
```

**구현 요점**:
- `compute_fundamental_metrics()` 반환값으로 지표 카드 렌더
- 업종 평균 비교: `ticker_master.sqlite`의 `industry_code` 기준 동종 중앙값
- 차트: `plotly.graph_objects.Bar` (기존 Plotly 유지)

### 5.3 공시 탭 (`render_disclosures_tab`)

**레이아웃**:

```
┌────────────────────────────────────────────────────────┐
│  [공시 종류 필터] ☑정기 ☑주요사항 ☑지분 ☑기타       │
│──────────────────────────────────────────────────────  │
│  🔴 2025-04-15  주요사항보고서(유상증자결정)           │
│  ○  2025-03-28  사업보고서 (2024년도)                 │
│  ○  2025-02-12  임원·주요주주 특정증권 변동 신고       │
│  ○  2025-01-30  분기보고서 (2024.09)                  │
│  ...                                                   │
│  최근 1년 공시 12건 / 이상 패턴 1건 감지              │
└────────────────────────────────────────────────────────┘
```

**이상 패턴 마커**:
- `detect_disclosure_anomaly()` 결과에 따라 타임라인 항목 앞 `🔴`/`🟡` 마커 표시
- 필터 체크박스: `st.multiselect` → `disclosures_df` 실시간 필터링

### 5.4 가격 탭 (`render_price_tab`)

**레이아웃**:

```
┌────────────────────────────────────────────────────────┐
│  기간: [1M] [3M] [6M] [1Y]      현재가: 78,200원      │
│──────────────────────────────────────────────────────  │
│  [OHLCV 캔들 차트 (Plotly candlestick)]               │
│  [60일 이동평균선 오버레이]                            │
│  [거래량 바 차트 (하단)]                               │
│  6개월 수익률: +12.4%  최대 낙폭: -8.3%               │
└────────────────────────────────────────────────────────┘
```

**데이터 소스**: 기존 `src/utils/price_provider.py`(Spec-1 구현) 재사용. 6개월 OHLCV는 `pykrx.stock.get_market_ohlcv` / `yfinance.Ticker.history`.

### 5.5 한 줄 진단 카드 (`render_summary_card`)

**템플릿**:
```python
f"{per_label} ({benchmark_label}) / {disclosure_label} / {price_label}"
# 예: "PER 8.2 (업종 평균 12.5 대비 저평가) / 최근 30일 공시 3건 (특이 없음) / 6개월 +12.4%"
```

**구성 요소**:

| 섹션 | 데이터 소스 | 레이블 예시 |
|------|-----------|-----------|
| 펀더멘털 | `compute_fundamental_metrics()` | `PER 8.2 (저평가)` / `PER 28.4 (소폭 고평가)` |
| 공시 요약 | `detect_disclosure_anomaly()` | `공시 3건 (특이 없음)` / `유상증자 발표 ⚠️` |
| 가격 추이 | `price_provider.get_history()` | `6개월 +12.4%` / `6개월 -5.2%` |

**배경색 규칙**:
- 이상 패턴 없음 → `st.success` (초록)
- `medium` severity 패턴 → `st.warning` (노랑)
- `high` severity 패턴 → `st.error` (빨강)

## 6. 신규 Skill 2개 (Skills.md 설계 25점 직결)

### Skill A: `skills/analysis/fundamental-metrics.md`

```yaml
name: fundamental-metrics
description: 펀더멘털 지표 계산 규칙 (PER, PBR, ROE, 부채비율, EPS 성장률)
domain: analysis
inputs:
  - ticker
  - financials (BS, IS) — 최근 4분기
metrics:
  per:
    formula: "주가 / EPS"
    eps_basis: "trailing 4분기 합산"
    fallback: "단일분기 × 4 (사업 1년 미만 종목)"
  pbr:
    formula: "주가 / BPS"
    bps_basis: "최근 분기 자본총계 / 발행주식수"
  roe:
    formula: "당기순이익(연환산) / 자본총계 × 100"
  debt_ratio:
    formula: "부채총계 / 자본총계 × 100"
benchmark:
  industry_average:
    source: "ticker_master.industry_code 기준 동종업종 중앙값"
    display: "내 종목 vs 업종 평균 비교 카드"
extension_points:
  - "EBITDA 기반 EV/EBITDA 추가 (자본구조 차이 보정)"
  - "Forward PER (애널리스트 컨센서스 입력 시)"
  - "분기 vs 연간 선택 토글"
```

### Skill B: `skills/insight/disclosure-anomaly.md`

```yaml
name: disclosure-anomaly
description: 공시 패턴 감지 규칙 (이상 신호 탐지)
domain: insight
inputs:
  - ticker
  - disclosures (최근 1년)
patterns:
  large_treasury:
    name: "대규모 자기주식 취득/처분"
    threshold: "발행주식의 1% 이상 또는 시가총액의 5% 이상"
    severity: medium
    message: "최근 N일 자기주식 취득 X% (시총의 Y%) — 주주환원 또는 우호지분 이슈 가능"
  rights_offering:
    name: "유상증자"
    threshold: "공시 종류 = '주요사항보고서(유상증자결정)'"
    severity: high
    message: "최근 N일 유상증자 발표 — EPS 희석 검토 필요"
  insider_trading:
    name: "임원·주요주주 거래"
    threshold: "단일 거래 1억원 이상 또는 누적 3건 이상"
    severity: medium
    message: "최근 N일 임원 매매 X건 (총 Y억원)"
display:
  on_card: "한 줄 진단 카드의 공시 섹션"
  on_disclosure_tab: "타임라인 위 강조 마커"
extension_points:
  - "분기 실적 가이던스 변경 감지"
  - "이슈 종목 워치리스트 자동 등록"
  - "ESG 관련 공시 (환경·지배구조) 별도 분류"
```

**Skills.md 등록 후 총 skill 수**: 기존 skills/ 폴더 대비 +2 파일 → 각 INDEX.md에 신규 항목 추가.

## 7. 외부 의존성 / 라이선스

| 패키지 | 사용 시점 | 키 필요? | 비고 |
|--------|----------|---------|------|
| OpenDartReader | **빌드타임만** | ✅ (빌드 환경) | Spec-1에서 이미 추가됨 |
| yfinance | 빌드타임 + 런타임 | ❌ | 이미 requirements.txt |
| pykrx | 빌드타임 + 런타임 | ❌ | 이미 requirements.txt |
| gzip | 런타임 | - | 표준 라이브러리 |
| pyarrow | 선택 | - | parquet 사용 시만, json.gz 우선 |

`requirements.txt` 추가 없음 (모든 의존성 Spec-1에서 이미 처리).

**데이터 신선도 표시**: 페이지 푸터에 `"DART 기준일: 2026-05-12 / 마지막 빌드: 2026-05-13 02:00 KST"` 캡션 렌더.

**런타임 직접 API 호출 옵션 (선택)**: Streamlit secrets에 `DART_API_KEY` 등록 시 빌드 캐시 만료 종목을 런타임에서 즉시 보완 가능. 기본은 빌드타임 스냅샷으로 동작.

## 8. 에러 처리·폴백 전략

| 시나리오 | 처리 방식 |
|----------|----------|
| DART 재무 누락 (신생 상장사·관리종목) | "재무 데이터 미공시" 안내 카드 + 공시·가격 탭은 정상 동작 |
| yfinance financials 빈 응답 (US 소형주) | "재무 데이터 가져올 수 없음" + 뉴스·가격 탭은 정상 |
| 공시 0건 (휴면 종목·스팩) | "최근 1년 공시 없음" 빈 상태 카드 표시 |
| ticker_master에 없는 종목 | 공통 빈 상태 패널 + "티커 마스터 재빌드 필요" 안내 (Spec-1 참조) |
| gzip 파일 손상·누락 | `try-except` 포착 → 해당 탭만 "데이터 로드 실패" 카드, 다른 탭 정상 |
| 가격 조회 실패 (네트워크) | Spec-1 `price_provider.py`의 빌드타임 폴백 사용 |
| 이상 패턴 감지 임계값 계산 오류 | 패턴 없음으로 처리 (무조건 에러 미노출) |

## 9. 테스트 전략

| 레벨 | 대상 | 도구 |
|------|------|------|
| 유닛 | `compute_fundamental_metrics()` 4분기 EPS trailing 합산 정확성 | pytest |
| 유닛 | `detect_disclosure_anomaly()` 임계값 처리 (rights_offering 고정 패턴) | pytest |
| 유닛 | `load_financials()` / `load_disclosures()` gzip 인코딩·디코드 무결성 | pytest |
| 유닛 | PER 계산 EPS=0 예외 처리 (ZeroDivisionError 방지) | pytest |
| 통합 | KR 종목 클릭 → 4탭 모두 렌더 (삼성전자 005930 fixture) | pytest + Streamlit testing API |
| 통합 | US 종목 클릭 → 4탭 모두 렌더 (AAPL fixture) | pytest + Streamlit testing API |
| E2E | playwright 종목 상세 진입 → 탭 전환 모두 데이터 표시 | playwright smoke |
| E2E | 이상 공시 종목 → 한 줄 진단 카드에 `st.error` 레이블 표시 | playwright smoke |

CI: 기존 `tests/` 디렉토리 + `tests/test_fundamentals.py` 신규 추가.

## 10. Out of scope / Future work

- 실시간 호가창·체결 (한국거래소 공식 API 연동 필요)
- 전체 종목 재무 비교 화면 (스크리너 기능)
- 사용자 지정 펀더멘털 임계값 설정 UI
- ESG 점수 통합 (데이터 소스 별도 계약 필요)
- Forward PER 기반 애널리스트 컨센서스 (유료 데이터)
- 다국가(일본·유럽) 시장 공시 연동

## 11. 일정 체크리스트

**Sprint 0 — 빌드 사전 준비 (5/12 저녁~5/13 새벽)**

- [ ] `scripts/build_fundamentals.py` 작성
- [ ] KR 샘플 종목 5개로 빌드 테스트 실행 → json.gz 산출 확인
- [ ] US 화이트리스트 5종 yfinance 빌드 테스트
- [ ] 전체 KR 빌드 실행 (≈7~10시간) → 산출물 `git commit`

**5/13 (재무 탭 구현)**

- [ ] `src/pipeline/fundamentals.py` 신규 (load·compute 함수)
- [ ] `src/components/stock_detail_panel.py` 신규 (탭 컨테이너)
- [ ] `render_financials_tab()` 구현
- [ ] `pages/4_📋_종목상세.py` 행 클릭 → `session_state` 연동

**5/14 (공시 탭 + skill 작성)**

- [ ] `render_disclosures_tab()` 구현
- [ ] `detect_disclosure_anomaly()` 구현 (3개 패턴)
- [ ] `skills/insight/disclosure-anomaly.md` 작성 + INDEX.md 업데이트

**5/15 (가격 탭 + skill 작성)**

- [ ] `render_price_tab()` 구현 (캔들 + 이동평균)
- [ ] `skills/analysis/fundamental-metrics.md` 작성 + INDEX.md 업데이트

**5/16 (한 줄 진단 + 통합)**

- [ ] `render_summary_card()` 구현
- [ ] 3종 시나리오(KR/US/이상 공시) 수동 시연 통과
- [ ] 4탭 전체 빈 상태 처리 확인

**5/17 오전 (QA + 배포 검증, 1차 투표 종료 전)**

- [ ] pytest 유닛·통합 통과
- [ ] playwright smoke E2E 통과
- [ ] Streamlit Cloud 배포 URL 검증
- [ ] 변경 PR 생성 → Auto Merge

## 12. 평가 기준 매핑

| 기능 | 직결 항목 | 예상 효과 |
|------|----------|----------|
| 재무 탭 (3장표 + 지표 카드) | 범용성 25 + 실용성 10 | "DB처럼 보유" 시연, +4~7점 |
| 공시 탭 (타임라인 + 이상 감지) | 범용성 25 + 실용성 10 | 투자 판단 지원 기능 시연, +3~5점 |
| `fundamental-metrics.md` skill | Skills.md 설계 25 + 바이브코딩 15 | 분석 스킬 체계화, +3~4점 |
| `disclosure-anomaly.md` skill | Skills.md 설계 25 + 바이브코딩 15 | 인사이트 스킬 체계화, +2~4점 |
| 한 줄 진단 카드 | 실용성·창의성 10 | 종합 인사이트 차별화, +2~3점 |
| US/KR 대칭 처리 | 범용성 25 | 다국가 지원 시연, +1~2점 |
| **합계** | | **약 15~25점 보강 추정** |

**점수 추정 근거**:
- Spec-1 완료 시 약 35점 노출 영역 보강 → 기반 확보
- Spec-3 완료 시 추가 15~25점 → 누적 50~60점 영향권
- Skills.md 설계 25점은 skill 파일 수·구체성·extension_points 수로 채점 추정 → 2개 신규 파일이 직접 기여
- 한 줄 진단의 "DART 데이터 + yfinance + 가격 종합" 구성이 창의성 10점 차별화 포인트
