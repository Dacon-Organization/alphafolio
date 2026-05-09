# Phase 6. 구현 & 배포 실행 계획 (Design Spec)

> 작성일: 2026-05-09
> 마감: 2026-05-14 09:59 (KST) — 실질 작업 5일
> 목적: 이미 제출된 30개 Skills 문서 기반 자동 대시보드를 **빠르고 안정적으로** 배포 가능 상태로 만들기 위한 구현 명세
> 참고: phase1~phase5 설계 문서가 선행 작성됨. 본 문서는 그 위에서 코드 구현·배포·확장 모듈을 정의

---

## 0. 전제 조건 — 절대 변경 불가 항목

| 항목 | 상태 | 함의 |
|------|------|------|
| 기획서 PDF | 5/7 제출 마감 — **수정 불가** | AlphaFolio 컨셉 그대로 유지 |
| Skills.md (30개) | 5/7 제출 마감 — **수정 불가** | 기존 5개 도메인 (parsing/analysis/viz/insight/report) 그대로 코드에 반영 |
| 평가 기준 | 배포 URL 기반 정성 평가 | 코드·UI 추가는 자유, Skills 문서 변경만 불가 |
| 외부 API 정책 | 심사자가 별도 키 없이 동작 가능해야 함 | 런타임에 키 필요 API 호출 금지 |

**결론**: 코드 차원의 확장 모듈(forecast)은 추가 가능하지만, "Skills 문서를 기반으로 자동 생성"이라는 평가 핵심 메시지를 흐리지 않도록 **Skills 30개 → 자동 대시보드**가 메인이고 forecast는 보조 차별화로 위치시킨다.

---

## 1. 평가 점수 매핑 (전략적 우선순위)

| 평가 항목 (배점) | 핵심 어필 포인트 | 본 구현에서의 대응 |
|-----------------|-----------------|-------------------|
| **범용성 (25)** | 다양한 데이터 구조 대응, 재사용성 | 4개 분석 모드(full/standard/minimal/trade_history) 자동 분기 + 3종 샘플 셀렉터 + Skills 도메인 교체 가능성 |
| **Skills.md 설계 (25)** | 분석 규칙·시각화·인사이트 명확성 | **이미 제출된 30개 문서가 점수 대상.** 코드는 이 문서를 충실히 참조 (각 함수 docstring에 spec 경로 명시) |
| **대시보드 자동 생성 (25)** | 자동 분석 동작, 시각화 적절성, UI 완성도 | 업로드 즉시 파이프라인 자동 실행 + 4페이지 자동 구성 + 차트 자동 선택 (chart-selection.md) |
| **바이브코딩 활용 (15)** | 문서 → 코드 자동 생성 구조 | 하이브리드: 선언 규칙은 Skills YAML 런타임 로딩, 수식은 docstring spec 참조 |
| **실용성·창의성 (10)** | 실 활용성, 확장 기능 | forecast 확장 모듈 (Monte Carlo + 시나리오 + DCF) + 시세 새로고침 토글 |

---

## 2. 시스템 아키텍처

### 2.1 레이어 구조

```
┌─────────────────────────────────────────────────────────────────┐
│  UI Layer (Streamlit)                                            │
│  main.py + pages/1_📊·2_📈·3_🔮·5_📄                              │
│  components/ (sidebar, header, kpi, insight_card, chart_renderer)│
└────────────────────┬─────────────────────────────────────────────┘
                     │ session_state
┌────────────────────▼─────────────────────────────────────────────┐
│  Pipeline Layer (pipeline/)                                      │
│  parser → analyzer → visualizer → insight_engine → reporter      │
│  + forecast_engine (확장 모듈)                                    │
└────────────────────┬─────────────────────────────────────────────┘
                     │ rules dict
┌────────────────────▼─────────────────────────────────────────────┐
│  Skills Loader (skills_loader.py)                                │
│  - Skills .md 파일에서 ```yaml 블록 추출                          │
│  - PyYAML로 dict 변환 + 캐싱                                      │
└────────────────────┬─────────────────────────────────────────────┘
                     │
┌────────────────────▼─────────────────────────────────────────────┐
│  Skills Documents (제출 완료, 30 files, 읽기 전용)                │
│  parsing/ analysis/ viz/ insight/ report/                        │
└──────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────┐
│  Build-time Data Pipeline (scripts/, .env 사용)                  │
│  pykrx + yfinance + DART API + KRX Open API                      │
│       ↓ (한 번 실행, 결과만 커밋)                                  │
│  data/sample_full.csv                                            │
│  data/sample_kr_basic.csv                                        │
│  data/sample_trades.csv                                          │
└──────────────────────────────────────────────────────────────────┘
```

### 2.2 디렉토리 구조

```
investment-dashboard-hackathon/
├── README.md                       # URL 추가 예정
├── AlphaFolio_기획서_이동원.pdf      # 제출 완료
├── docs/
│   ├── phase1_service_concept.md   # 기존
│   ├── phase2_analysis_flow.md     # 기존
│   ├── phase3_skills_design.md     # 기존
│   ├── phase4_dashboard_design.md  # 기존
│   ├── phase5_vibecoding_extension.md  # 기존
│   └── phase6_implementation_plan.md   # 본 문서 (신규)
├── skills/                         # 제출 완료, 읽기 전용
│   └── (30 files unchanged)
├── src/                            # 신규 — Streamlit 앱
│   ├── main.py                     # 🏠 홈
│   ├── pages/
│   │   ├── 1_📊_포트폴리오.py
│   │   ├── 2_📈_성과분석.py
│   │   ├── 3_🔮_미래시나리오.py     # forecast 확장
│   │   └── 5_📄_리포트.py
│   ├── components/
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
│   │   ├── parser.py               # parsing/ Skills 5개 참조
│   │   ├── analyzer.py             # analysis/ Skills 10개 참조
│   │   ├── visualizer.py           # viz/ Skills 3개 참조
│   │   ├── insight_engine.py       # insight/ Skills 3개 참조
│   │   ├── reporter.py             # report/ Skills 4개 참조
│   │   └── forecast_engine.py      # 확장 모듈 (Skills 외부)
│   ├── skills_loader.py            # YAML 추출·캐싱
│   ├── utils/
│   │   ├── formatting.py
│   │   ├── colors.py
│   │   ├── export.py
│   │   └── session.py
│   └── .streamlit/
│       └── config.toml
├── data/                           # 신규 — 정적 CSV
│   ├── sample_full.csv
│   ├── sample_kr_basic.csv
│   └── sample_trades.csv
├── scripts/                        # 신규 — 빌드타임 도구
│   ├── generate_samples.py         # KRX/DART/yfinance 호출
│   ├── extract_yaml_specs.py       # Skills .md → spec dict 검증
│   └── build_dcf_valuations.py     # DART 재무제표 → DCF 결과 CSV
├── tests/                          # 신규 — 최소 회귀 테스트
│   └── fixtures/
│       └── (broker CSV samples)
├── .env.example                    # 신규 — 키 이름만
├── .gitignore                      # 갱신 (.env, __pycache__ 등)
├── requirements.txt                # 신규
└── streamlit_app.py                # 신규 — Cloud 배포 진입점 (src/main.py 호출)
```

### 2.3 의존성 (requirements.txt 예시)

```
streamlit>=1.32.0
pandas>=2.1.0
numpy>=1.26.0
plotly>=5.18.0
pyyaml>=6.0.1
python-dotenv>=1.0.0  # 빌드타임 전용
fpdf2>=2.7.0          # PDF 내보내기
openpyxl>=3.1.0       # XLSX 입력
chardet>=5.2.0        # 인코딩 감지
pykrx>=1.0.45         # 빌드타임 + 시세 새로고침 옵션
yfinance>=0.2.40      # 빌드타임 전용
opendart-reader>=0.2.5  # 빌드타임 전용 (DART)
```

---

## 3. Skills ↔ 코드 매핑 명세 (하이브리드 전략)

### 3.1 매핑 원칙

| 분류 | 처리 방식 |
|------|----------|
| **선언적 규칙** (매핑·프리셋·임계값·문구·조건·차트선택) | Skills `.md`의 ` ```yaml ` 블록 → 런타임 로딩 → dict 사용 |
| **수치 계산 로직** (수익률·샤프·MDD·상관계수·DCF) | Python 함수로 구현 + docstring 첫 줄에 `Spec: skills/<path>#<anchor>` |
| **차트 렌더링** (Plotly figure 생성) | Python 함수, 파라미터는 chart-style.md YAML에서 로딩 |

### 3.2 Skills Loader 구현 명세

```python
# src/skills_loader.py
"""
Skills .md 파일에서 ```yaml 블록을 추출하여 dict로 반환.
@st.cache_data로 캐싱 (file mtime 기반 invalidation).
"""

def load_skill(path: str) -> dict:
    """
    Args:
        path: skills/ 기준 상대 경로. 예: 'parsing/column-mapping.md'
    Returns:
        모든 yaml 블록을 합친 dict. 같은 키 충돌 시 마지막 블록 우선.
    Raises:
        SkillLoadError: 파일 없음, YAML 파싱 실패, 빈 yaml 블록만 있음
    """

def load_all_skills() -> dict:
    """
    skills/ 전체를 도메인별로 로드.
    Returns:
        {
            'parsing': {'column_mapping': {...}, 'broker_presets': {...}, ...},
            'analysis': {'basic_metrics': {...}, ...},
            ...
        }
    """
```

### 3.3 도메인별 매핑 표

#### parsing/ (5개)

| Skills 파일 | 로딩되는 YAML 키 | 사용 코드 |
|------------|-----------------|----------|
| `file-detection.md` | `encoding_priority`, `file_type_signatures` | `parser.detect_file_type()` |
| `column-mapping.md` | `synonyms`, `required_columns`, `optional_columns` | `parser.map_columns()` |
| `normalization.md` | `number_patterns`, `date_patterns`, `currency_symbols` | `parser.normalize()` |
| `broker-presets.md` | `presets` (key: broker name) | `parser.detect_broker()` |
| `data-integrity-check.md` | `checks`, `severity_levels` | `parser.validate()` |

#### analysis/ (10개)

| Skills 파일 | 처리 방식 |
|------------|----------|
| `basic-metrics.md` | YAML: 컬럼명 정의 / Python: `compute_returns()`, `compute_weights()` |
| `portfolio-metrics.md` | YAML: 모드 결정 규칙 / Python: `compute_portfolio_summary()` |
| `advanced-metrics.md` | Python: `sharpe_ratio()`, `mdd()`, `volatility()`, `beta()`, `sortino()` (각 docstring에 spec 참조) |
| `benchmarks.md` | YAML: 벤치마크 정의 / Python: `compare_to_benchmark()` |
| `benchmark-selection.md` | YAML: 자동 선택 if-else 트리 / Python: `select_benchmark()` |
| `currency-rules.md` | YAML: 환율 처리 규칙 / Python: `convert_to_krw()` |
| `tax-fee-impact.md` | YAML: 세율 테이블 / Python: `apply_tax_fee()` |
| `correlation-diversification.md` | Python: `correlation_matrix()`, `diversification_ratio()` |
| `income-analysis.md` | Python: `monthly_dividend()`, `dividend_yield()`, `income_split()` |
| `turnover-holding.md` | Python: `annual_turnover()`, `avg_holding_days()`, `short_trade_ratio()` |

#### viz/ (3개)

| Skills 파일 | 처리 방식 |
|------------|----------|
| `chart-selection.md` | **YAML 핵심**: 조건 → 차트 타입 디스패치 트리 / Python: `select_chart()` |
| `chart-style.md` | **YAML 핵심**: 색상·폰트·레이아웃 / Python: 모든 차트 함수가 이 dict 참조 |
| `layout.md` | YAML: 페이지 그리드 / Python: 페이지별 `st.columns()` 비율 |

#### insight/ (3개)

| Skills 파일 | 처리 방식 |
|------------|----------|
| `pattern-rules.md` | **YAML 핵심**: 패턴 정의 (조건 + 임계값 + 메시지 템플릿) / Python: `detect_patterns()` |
| `display-rules.md` | YAML: 카드 우선순위·색상·아이콘 매핑 / Python: `render_insight_cards()` |
| `safety-disclaimer.md` | YAML: 면책 문구 모음 / Python: 푸터·예측 페이지에서 직접 렌더 |

#### report/ (4개)

| Skills 파일 | 처리 방식 |
|------------|----------|
| `report-flow.md` | YAML: 섹션 순서 + 모드별 분기 / Python: `build_report()` 루프 |
| `section-specs.md` | YAML: 섹션별 컴포넌트 명세 / Python: 섹션별 렌더 함수 디스패치 |
| `export-rules.md` | YAML: PDF/CSV 포맷 / Python: `export_pdf()`, `export_csv()` |
| `error-handling.md` | YAML: 에러 메시지 + 복구 액션 / Python: 모든 try-except에서 참조 |

---

## 4. Forecast 확장 모듈 명세 (Skills 외부)

> 이 모듈은 제출된 Skills 문서에 없는 코드 차원 확장이다. UI 상에서 명확히 "확장 분석" 라벨로 구분하여 평가 메시지의 일관성(=Skills 기반 자동 생성)을 보호한다.

### 4.1 페이지 구조: `pages/3_🔮_미래시나리오.py`

```yaml
page_forecast:
  title: "🔮 미래 시나리오 분석"
  subtitle: "과거 데이터 기반 통계 시뮬레이션 — 미래 수익을 보장하지 않습니다"
  badge: "확장 모듈 (Beta)"  # 명시적 구분
  prerequisite: "analysis_mode == 'full_mode' (시계열 60일 이상)"

  sections:
    - id: "top_disclaimer"
      component: "yellow banner"
      content: "본 분석은 통계적 추정이며, 실제 결과와 다를 수 있습니다."

    - id: "monte_carlo_fan"
      title: "5년 가치 분포 (Monte Carlo)"
      chart: "fan chart (5/25/50/75/95 percentile 음영)"
      params:
        iterations: 10000
        horizon_days: 1260  # 5년 = 252 거래일 * 5
        model: "GBM"
        seed: 42
      output_card:
        - "5년 후 가치: P50 = {median} 원 (90% 구간: {p5} ~ {p95})"
        - "현재 대비 변화: {change_pct}% ~ {change_pct}%"

    - id: "scenario_lines"
      title: "낙관/기준/비관 시나리오"
      chart: "3 line chart (시나리오별)"
      assumptions_table: "각 시나리오의 drift / volatility 명시"

    - id: "dcf_section"
      title: "내재가치 평가 (DCF, DART 기반)"
      condition: "DART 매칭 종목 1개 이상"
      chart: "현재가 vs 내재가치 막대 차트 + 안전마진 색상 구분"
      data_source: "build-time generated, data/dcf_results.csv"
      fallback: "ETF·매칭 실패 종목은 회색 처리 + '재무제표 없음'"

    - id: "bottom_disclaimer"
      component: "expander"
      content: "면책 4개 항목 + 가정 명시"
```

### 4.2 핵심 알고리즘

#### Monte Carlo (`forecast_engine.monte_carlo()`)
```python
def monte_carlo(returns_df, weights, horizon_days=1260, n=10000, seed=42):
    """
    Geometric Brownian Motion 기반 포트폴리오 가치 분포.

    Spec: 본 모듈은 Skills 문서 외부의 확장 분석.
    가정: 일별 수익률이 정규분포, 종목 간 상관 유지 (Cholesky).

    Returns:
        (paths: ndarray (n, horizon_days+1), percentiles: dict)
    """
```

#### DCF (`build_dcf_valuations.py`, 빌드타임)
```python
"""
DART API에서 재무제표 받아 종목별 내재가치 산출, CSV로 저장.
런타임에는 산출된 CSV만 사용 (외부 API 호출 0).

가정:
  - 1단계 성장 5년: 과거 5년 FCF CAGR (15% 캡)
  - Terminal: Gordon growth, perpetual = 2.5%, WACC = 9%
  - ETF·매칭 실패 시 N/A
"""
```

### 4.3 면책 통합

forecast 페이지의 모든 차트 하단에 빨간 강조 캡션:

> ⚠️ 본 시나리오는 과거 데이터에 기반한 통계적 추정이며, 실제 미래 결과를 보장하지 않습니다. Monte Carlo는 정규분포 가정을 사용하여 꼬리 위험을 충분히 반영하지 못할 수 있습니다. DCF 내재가치는 가정된 성장률·할인율에 매우 민감합니다.

리포트 페이지(M5)의 forecast 섹션에도 동일 면책 자동 삽입.

---

## 5. 빌드타임 데이터 파이프라인 명세

### 5.1 `.env.example`

```bash
# DART Open API — https://opendart.fss.or.kr/intro/main.do
DART_API_KEY=

# KRX Open API — https://openapi.krx.co.kr/
KRX_API_KEY=
```

### 5.2 `scripts/generate_samples.py` 흐름

```
1. .env 로딩, 키 검증 (없으면 친절한 에러)
2. 종목 리스트 정의 (하드코딩):
   - 국내: 005930(삼성전자), 000660(SK하이닉스), 035720(카카오), 035420(NAVER),
           051910(LG화학), 005380(현대차)
   - 미국: SPY, QQQ, VTI, SCHD
3. pykrx로 국내 6개월 일별 OHLCV 수집
4. yfinance로 미국 6개월 일별 OHLCV 수집
5. DART API로 국내 종목 섹터·시총·결산월·배당 일정 수집
6. 합성 매수가·수량 부여 (현실적 시드 — e.g. 매수가는 6개월 전 시가 ± 5% 노이즈)
7. 거래내역 시뮬레이션 (단타 1건, 분기 배당 4건, 상관 페어 1건 등 의도적 시나리오)
8. 3개 CSV 출력:
   - sample_full.csv: 10종목 + 시계열 + 거래내역 + 배당
   - sample_kr_basic.csv: 국내 5종목 + 보유 현황만 (시계열 X)
   - sample_trades.csv: 거래내역 + 시계열 (보유 현황 X)
9. 푸터에 데이터 출처·생성 시각 메타데이터 행 삽입
```

### 5.3 `scripts/build_dcf_valuations.py` 흐름

```
1. .env 로딩
2. 국내 종목별 corp_code 조회 (DART)
3. 5년 재무제표 (자유현금흐름, 발행주식수, 순부채) 수집
4. DCF 모델 적용 → 종목별 내재가치 산출
5. data/dcf_results.csv 저장 (ticker, intrinsic_value, current_price, margin_of_safety)
6. ETF·해외 종목은 별도 행으로 'N/A' 마킹
```

### 5.4 재현성 보장

- 모든 빌드타임 스크립트는 `--date YYYY-MM-DD` 인자로 기준일 고정 가능
- Random seed 명시 (Monte Carlo, 합성 데이터 생성)
- 출력 CSV 헤더에 생성 메타데이터 주석 행 포함

---

## 6. 마일스톤 상세

### M1 — Walking Skeleton (D1, 5/9)

**Deliverables**
- `requirements.txt`, `.streamlit/config.toml` (다크 테마, wide layout)
- `src/skills_loader.py` (1개 Skills 파일 로딩만 동작)
- `src/pipeline/parser.py` 골격 (column-mapping.md만 참조)
- `src/pipeline/analyzer.py` 골격 (basic-metrics 1개 함수)
- `src/pipeline/visualizer.py` 골격 (도넛 차트 1개)
- `src/main.py` (업로드 + 1차트 렌더 only)
- `streamlit_app.py` (배포 진입점)
- `scripts/generate_samples.py` 1차 실행 → `data/sample_full.csv` 1개
- `.env.example`, `.gitignore` 업데이트
- **Streamlit Cloud 비공개 배포 완료**

**Acceptance**: 비공개 URL 접속 → 샘플 CSV 클릭 → 도넛 차트 1개 출력

### M2 — 분석 엔진 + 홈 완성 (D2, 5/10)

**Deliverables**
- `parser.py`: parsing/ 5개 Skills 모두 반영, 4개 분석 모드 자동 판별
- `analyzer.py`: analysis/ 10개 Skills 함수 매핑 (각 함수 docstring에 spec 참조)
- `visualizer.py`: viz/ 3개 Skills 반영, 차트 디스패처 동작
- `insight_engine.py`: insight/ 3개 Skills 반영, 카드 생성
- `main.py`: Phase 4 "상태 C: 개요 대시보드" 명세대로 KPI 4개 + 인사이트 3개 + 미니차트 2개
- `components/`: sidebar, kpi_cards, insight_cards, chart_renderer

**Acceptance**: 샘플 CSV 3종 모두 홈에서 정상 분석 + 모드 뱃지 표시

### M3 — 멀티페이지 (D3, 5/11)

**Deliverables**
- `pages/1_📊_포트폴리오.py`: 도넛, 트리맵, 마켓 비교
- `pages/2_📈_성과분석.py`: 종목 바, 섹터 비교, 분포, 배당, 회전율
- 사이드바 필터 + session_state 공유
- 모드 매트릭스 (4 모드 자동 분기)
- 페이지 가드 (데이터 없을 때 홈으로 유도)

**Acceptance**: 샘플 3종 × 4페이지 = 12 매트릭스 클릭 한바퀴 깨짐 없음

### M4 — Forecast 모듈 (D4, 5/12)

**Deliverables**
- `scripts/build_dcf_valuations.py` 실행 → `data/dcf_results.csv`
- `pipeline/forecast_engine.py`: Monte Carlo, 시나리오 분석
- `pages/3_🔮_미래시나리오.py`: 3개 섹션 + 면책
- `components/disclaimer.py`: 노란 배너 컴포넌트

**Acceptance**: 풀세트 CSV로 미래시나리오 페이지 진입 → fan chart + 시나리오 라인 + DCF 막대 모두 렌더, 면책 명시

### M5 — 리포트·내보내기·폴리싱·배포 (D5, 5/13)

**Deliverables**
- `pages/5_📄_리포트.py`: 통합 스크롤 뷰 (forecast 섹션 포함)
- `utils/export.py`: PDF (fpdf2 + NanumGothic), CSV 3종
- 푸터 면책 4개 + 환율 출처 + 생성 시각
- 에러 핸들링 + Empty state
- README에 배포 URL 기재
- **Streamlit Cloud 공개 전환 + 최종 제출**

**Acceptance**: 공개 URL에서 모든 시나리오 무사 클릭, PDF 다운로드 정상

### M6 — 스트레치 (시간 여유 시)

- `pages/3_⚠️_리스크.py` (별도 페이지로 분리, forecast와 다른 슬롯 4번)
- `pages/4_📋_종목상세.py`
- 시세 새로고침 토글

> 페이지 번호: forecast가 3번을 차지했으므로 stretch 페이지는 4·5번. 리포트는 6번으로 이동.
> 마감 우선순위가 더 높으므로 M5가 끝날 때까지 M6는 시작하지 않는다.

---

## 7. 모델 분배 (하이브리드 전략)

| 작업 종류 | 모델 | 근거 |
|----------|------|------|
| 본 spec 검토·아키텍처 결정 | Opus | 다단 분석 |
| Streamlit 페이지 코드 생성 (반복적) | Sonnet | 정형 코드 |
| Skills → Python 함수 매핑 (수식 정확성) | Opus | 금융 수식, 단위 검증 |
| YAML 로더, 차트 디스패처 | Sonnet | 정형 코드 |
| Monte Carlo / DCF 알고리즘 구현 | Opus | 통계·금융 정확성 |
| PDF 한글 폰트 임베딩 | Opus | 트러블슈팅 |
| README·문구·UI 카피 | Sonnet | 단순 작업 |
| 통합 테스트·QA·에지케이스 | Opus | 크로스 검증 |
| 페이지별 병렬 작업 | Sonnet (페이지) + Opus (메인) | M3 병렬화 |

---

## 8. 검증·QA 전략

### 8.1 자동 회귀 테스트 (최소)

```
tests/test_pipeline.py
  - test_parse_sample_full(): 풀세트 CSV → expected schema
  - test_analyze_full_mode(): 모든 KPI가 None 아님
  - test_chart_selection(): 조건별 올바른 차트 타입
  - test_insight_disclaimer_attached(): 모든 인사이트에 면책 첨부 여부
```

### 8.2 수동 QA 체크리스트 (M5 종료 전 필수)

- [ ] 샘플 3종 × 4페이지 = 12 케이스 깨짐 없음
- [ ] 모드 매트릭스 (full/standard/minimal/trade_history) 모두 진입 가능
- [ ] 한글 PDF 다운로드 정상, 깨짐 없음
- [ ] CSV 다운로드 Excel에서 한글 정상
- [ ] forecast 페이지 면책 3곳 모두 표시
- [ ] 비어있는 필터 결과 시 안내 메시지 표시
- [ ] 모바일 뷰포트 (375px) 깨짐 없음
- [ ] 외부 API 호출 0건 (개발자 도구 Network 탭 검증)

### 8.3 배포 환경 검증

- Streamlit Cloud 빌드 로그에 에러 없음
- 첫 로딩 5초 이내
- 한글 폰트 로딩 정상
- 새 시크릿 창에서도 정상 동작 (캐시 의존 없음)

---

## 9. 위험 관리

| 위험 | 발생 확률 | 영향 | 대응 |
|------|----------|------|------|
| DART API 호출 한도 초과 (빌드타임) | 낮음 | 중 | 일 1만 호출 한도 → 종목 10개 × 5년 = 50회. 충분 |
| pykrx·yfinance 시점에 API 변경 | 중 | 고 | 빌드타임에만 사용, 결과 CSV 커밋 → 마감 후엔 의존 없음 |
| Streamlit Cloud 배포 실패 (한글 폰트 등) | 중 | 고 | M1 시점부터 매일 배포 검증. NanumGothic은 폰트 파일 직접 임베드 |
| forecast 모듈 시간 부족 | 중 | 중 | M4 못 끝내면 page를 비활성으로 처리하고 핵심 4페이지만으로 제출 |
| PDF 생성 실패 (한글) | 중 | 중 | fpdf2 → reportlab 폴백. 최후엔 "브라우저 인쇄 (Ctrl+P)" 안내 |
| 평가위원이 forecast를 "Skills 외부"로 감점 | 낮음 | 중 | UI에 명확히 "확장 모듈 (Beta)" 라벨, 메인 4페이지가 평가 핵심임을 보장 |

---

## 10. 평가 시연 시나리오 (대중 투표 + 심사위원 대비)

### 10.1 대중 투표 (1차) — 5초 안에 인상 결정

**기본 진입 흐름**
1. 랜딩 페이지에서 "🎯 [기본] 한국+미국 풀 포트폴리오" 클릭
2. 1.5초 안에 홈 대시보드 렌더 (KPI + 인사이트 카드 + 미니차트)
3. 사이드바 "🔮 미래시나리오" 클릭 → fan chart 임팩트
4. 다른 샘플 (간소·거래중심) 토글 시 페이지가 모드별로 자동 변형 → "와, 자동이네"

### 10.2 심사위원 (2차) — 정성 평가 어필

**시연 스크립트**
1. **범용성**: 샘플 3종 토글로 4가지 모드 매트릭스 실시간 시연
2. **Skills 설계**: 코드의 docstring `Spec: skills/...` 참조 시각화 → "코드가 문서를 인용한다"
3. **자동 생성**: 평가위원에게 임의의 broker CSV 업로드 요청 → 자동 인식 시연
4. **바이브코딩**: `skills/viz/chart-style.md` 색상 1줄 수정 → 즉시 모든 차트 색상 변경 시연
5. **창의성**: forecast 페이지의 fan chart + DCF 시연

---

## 11. 변경 통제

이 문서가 작성된 시점 이후 발생하는 스펙 변경은:
1. 본 문서에 **변경 노트 누적** (CLAUDE.md 7.1 규칙)
2. 마감 (5/14) 후 일괄 정리
3. 작업 중 잦은 spec 버전업 금지

스펙과 실제 코드가 충돌할 경우 우선순위:
1. 평가 안정성 (배포 URL 동작 우선)
2. 본 문서 명세
3. phase1~phase5 설계 문서
4. 30개 Skills 문서 (단, 코드는 충실히 참조)
