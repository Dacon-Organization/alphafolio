# Fundamental Metrics — 펀더멘털 지표 계산 규칙

> 개별 종목의 펀더멘털 지표(PER, PBR, ROE, 부채비율, EPS 성장률) 계산 규칙을 정의한다.
> Spec-3 §6 Skill A 기반. `src/pipeline/fundamentals.py` 의 `compute_fundamental_metrics()` 가 이 규칙을 구현한다.

---

## 1. 개요

```yaml
name: fundamental-metrics
description: 펀더멘털 지표 계산 규칙 (PER, PBR, ROE, 부채비율, EPS 성장률)
domain: analysis
pipeline_stage: Stage 2-B  # basic-metrics 이후, insight/* 이전
inputs:
  - ticker          # 종목 코드 (KR: corp_code, US: ticker symbol)
  - financials:
      bs: DataFrame  # 재무상태표 — 최근 4분기 (total_assets, total_liabilities, total_equity, shares_outstanding)
      is: DataFrame  # 손익계산서 — 최근 4분기 (net_income, operating_income, revenue)
  - current_price: float    # 현재가 (KRW 또는 USD)
  - shares_outstanding: int | None  # 발행주식수 (누락 시 BS total_equity 기반 추정)
output:
  - per: float | None
  - pbr: float | None
  - roe: float | None       # %
  - debt_ratio: float | None  # %
  - eps_ttm: float | None
  - bps: float | None
  - eps_growth_yoy: float | None  # % (최근 4분기 EPS vs 전년 동기 4분기)
```

---

## 2. 입력

```yaml
data_sources:
  KR:
    source: "data/financials/<corp_code>.json.gz"
    builder: "scripts/build_fundamentals.py"
    statement_type: "연결재무제표 (CFS) 우선, 없으면 별도재무제표 (OFS)"
    period_unit: "분기 (3개월)"
    required_periods: 4     # trailing 4분기
    fallback_periods: 1     # 데이터 1분기만 있을 경우 × 4 연환산
  US:
    source: "data/financials_us/<ticker>.json.gz"
    builder: "scripts/build_fundamentals.py"
    statement_type: "yfinance.Ticker.financials (연간) + quarterly_financials (분기)"
    required_periods: 4

input_validation:
  missing_data:
    condition: "bs 또는 is DataFrame 이 비어 있음"
    action: "모든 지표 None 반환 — 빈 응답 카드 표시"
  stale_data:
    condition: "최신 분기 기준일이 현재로부터 180일 초과"
    action: "경고 플래그 추가 (stale=True), 계산은 진행"
  currency_mismatch:
    condition: "KR 종목인데 달러 단위 금액 포함"
    action: "row 단위 통화 코드 확인 — 원화만 사용, 달러 row 제외"
```

---

## 3. 규칙 (YAML)

```yaml
metrics:
  per:
    name: "주가수익비율"
    formula: "current_price / eps_ttm"
    eps_basis: "trailing 4분기 합산 (EPS TTM)"
    eps_formula: "sum(net_income, 최근 4분기) / shares_outstanding"
    fallback: "분기 데이터 1개만 있을 경우 × 4 연환산"
    unit: "배"
    display_format: "8.2배"
    precision: 1

  pbr:
    name: "주가순자산비율"
    formula: "current_price / bps"
    bps_formula: "total_equity(최근 분기) / shares_outstanding"
    unit: "배"
    display_format: "1.3배"
    precision: 2

  roe:
    name: "자기자본수익률"
    formula: "net_income(연환산) / total_equity(최근 분기) × 100"
    net_income_basis: "trailing 4분기 합산"
    unit: "%"
    display_format: "17.4%"
    precision: 1

  debt_ratio:
    name: "부채비율"
    formula: "total_liabilities(최근 분기) / total_equity(최근 분기) × 100"
    unit: "%"
    display_format: "34.8%"
    precision: 1

  eps_growth_yoy:
    name: "EPS 전년 대비 성장률"
    formula: "(eps_ttm_current - eps_ttm_prev_year) / abs(eps_ttm_prev_year) × 100"
    eps_ttm_prev_year: "4~8분기 전 4분기 합산 EPS"
    unit: "%"
    display_format: "+12.5%"
    precision: 1
    exception:
      eps_prev_zero:
        condition: "eps_ttm_prev_year == 0 또는 부호 반전"
        action: "growth = None (계산 불가)"

benchmark:
  industry_average:
    source: "ticker_master.sqlite 의 industry_code 기준 동종업종 종목 중앙값(median)"
    metrics: ["per", "pbr", "roe"]
    display:
      label_under: "{metric} {value}배 (업종 평균 {avg}배 대비 저평가)"
      label_over: "{metric} {value}배 (업종 평균 {avg}배 대비 고평가)"
      label_neutral: "{metric} {value}배 (업종 평균 {avg}배 수준)"
    thresholds:
      under_valuation: "value / avg < 0.85"
      over_valuation: "value / avg > 1.15"
```

---

## 4. 출력

```yaml
output_schema:
  per: float | None           # None if EPS <= 0 or missing data
  pbr: float | None           # None if BPS <= 0 or missing data
  roe: float | None           # %
  debt_ratio: float | None    # %
  eps_ttm: float | None
  bps: float | None
  eps_growth_yoy: float | None  # %
  stale: bool                 # True if data older than 180 days
  data_period: str            # 예: "2024Q4" — 가장 최신 분기 기준

display:
  card_layout:
    - row1: ["per", "pbr"]
    - row2: ["roe", "debt_ratio"]
  industry_comparison:
    show_if: "동종업종 종목 3개 이상"
    hide_if: "업종 코드 없거나 비교 대상 부족"
  color_rules:
    roe:
      positive: "green"    # roe > 0
      negative: "red"      # roe < 0
    debt_ratio:
      safe: "green"        # debt_ratio < 100
      caution: "orange"    # 100 <= debt_ratio < 200
      danger: "red"        # debt_ratio >= 200
```

---

## 5. 예외

```yaml
exceptions:
  eps_zero_or_negative:
    condition: "eps_ttm <= 0"
    action: "per = None"
    message: "적자 또는 EPS 0 — PER 계산 불가"

  bps_zero:
    condition: "total_equity <= 0 또는 shares_outstanding = 0"
    action: "pbr = None, roe = None, debt_ratio = None"
    message: "자본잠식 또는 주식수 데이터 없음"

  current_price_missing:
    condition: "current_price is NaN or None"
    action: "per = None, pbr = None"
    message: "현재가 없음 — PER/PBR 계산 불가. ROE/부채비율은 정상 계산."

  insufficient_quarters:
    condition: "분기 데이터가 1개"
    action: "eps_ttm = net_income_q1 × 4 (연환산, fallback 표시)"
    flag: "annualized_estimate"

  etf_no_fundamental:
    condition: "종목이 ETF (ticker_master.etf_flag = True)"
    action: "모든 지표 None, 메시지: 'ETF는 펀더멘털 지표 미적용'"

  data_load_failure:
    condition: "json.gz 파일 없음 또는 손상"
    action: "모든 지표 None, 탭에 '재무 데이터 없음' 빈 상태 카드"
    no_crash: true
```

---

## 6. Extension Points

```yaml
extension_points:
  - id: "ev_ebitda"
    description: "EBITDA 기반 EV/EBITDA 추가 — 자본구조 차이 보정"
    inputs_needed: ["total_debt", "cash", "ebitda"]
    formula: "(market_cap + total_debt - cash) / ebitda"
    status: "미구현 (future)"

  - id: "forward_per"
    description: "Forward PER — 애널리스트 컨센서스 EPS 입력 시"
    inputs_needed: ["consensus_eps_forward"]
    note: "유료 데이터 필요 (또는 사용자 수동 입력)"
    status: "미구현 (future)"

  - id: "period_toggle"
    description: "분기 vs 연간 선택 토글 — st.radio로 전환"
    status: "미구현 (future)"

  - id: "peer_comparison_table"
    description: "동종업종 전체 종목 대비 분위수(percentile) 표시"
    status: "미구현 (future)"
```
