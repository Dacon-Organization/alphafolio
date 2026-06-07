# Asset Classes — Multi-Asset Extension Rules

> 'Skills.md(문서)만 추가하면 다른 자산군으로 확장된다'는 선언적 아키텍처를
> 코인·채권 등 비주식 자산군에 적용하는 규칙. 분석 엔진(비중·수익률·HHI 등)은
> 자산 불문으로 동작하므로, 이 문서가 자산군별 "예외와 표기"만 선언한다.
> Source: 신규 (멀티자산 PoC, 2026-06-07)

---

## Pipeline Position

```yaml
stage: 2_supplement
referenced_by:
  - "basic-metrics.md (자산 불문 수익률/비중 공식)"
  - "portfolio-metrics.md (혼합 자산군 집계)"
  - "currency-rules.md (KRW 환산)"
  - "parsing/normalization.md (소수 수량 허용)"
implemented_by:
  - "src/pipeline/price_enrichment.py (_PREPRICED_MARKETS)"
  - "src/pipeline/parser.py (_normalize_numbers: 소수 quantity 보존)"
data:
  - "data/sample_crypto.csv (PoC 샘플)"
```

---

## 1. 설계 원칙 — 엔진은 자산 불문

```yaml
principle:
  engine_is_asset_agnostic: true
  rationale: >
    수익률 = (현재가 − 매수가) / 매수가, 비중 = 평가금액 / 총평가금액,
    HHI = Σ(비중%)² 는 자산 종류와 무관하게 성립한다. 따라서 새 자산군 추가는
    엔진 재작성이 아니라 (1) 시세 소스 규칙 (2) 표기/예외 규칙의 '선언'으로 끝난다.
  extension_cost: "문서 1개 + (필요 시) 샘플 데이터. 엔진 코드 변경 0줄을 지향."
```

---

## 2. 시장(market) 식별자

```yaml
markets:
  KR:     { name: "국내 주식", price_source: "live (KRX/pykrx)", currency: KRW }
  US:     { name: "미국 주식·ETF", price_source: "live (yfinance)", currency: USD }
  CRYPTO: { name: "암호화폐", price_source: "live (Upbit 무료 API) → preset 폴백", currency: KRW }
  BOND:   { name: "채권·예금", price_source: "preset", currency: KRW }

preset_markets:
  set: ["CRYPTO", "BOND"]
  rule: >
    라이브 우선 — 코인은 Upbit 공개 API(KRW-마켓, 키 불필요)로 current_price 를
    실시간 주입(price_source="live"). 네트워크 실패/미상장 시 CSV·입력의
    current_price 를 신뢰(price_source="preset"), 그래도 없으면 avg_price 폴백.
    BOND 는 라이브 소스가 없어 preset → avg 순.
  upbit:
    endpoint: "https://api.upbit.com/v1/ticker?markets=KRW-{TICKER}"
    field: "trade_price"
    note: "무료·API 키 불필요. _fetch_crypto_price (price_provider.py)."
```

---

## 3. 자산군별 적용 지표

```yaml
applicability:
  CRYPTO:
    apply:    ["수익률", "평가금액", "비중", "총수익률", "HHI 집중도", "상관계수", "변동성"]
    skip:     ["PER/PBR/ROE (재무지표 없음)", "배당수익률 (스테이킹은 별도)", "외인수급"]
    notes:    "24시간 거래·고변동성. 섹터 대신 Layer1/결제/밈 등 카테고리 사용 가능."
  BOND:
    apply:    ["평가금액", "비중", "총수익률(가격기준)"]
    skip:     ["변동성/샤프(가격 시계열 부재 시)", "섹터·외인수급"]
    notes:    "듀레이션·만기수익률(YTM)은 향후 확장 지표(extension point)."
```

---

## 4. 표기·색상 규칙 (한국 관습 유지)

```yaml
display:
  color_convention:
    rising: "빨강 (상승/수익) — 코인·채권도 동일"
    falling: "파랑 (하락/손실)"
    rationale: "자산군이 바뀌어도 한국 투자자 관습은 유지한다."
  quantity:
    fractional_allowed: true
    rationale: "0.15 BTC 처럼 소수 수량이 정상. parser 는 소수가 섞이면 Float64 로 보존."
  currency:
    crypto_default: KRW
    note: "USDT 등 달러 표시 자산은 currency=USD 로 두면 환율 규칙(currency-rules.md) 적용."
```

---

## 5. 확장 체크리스트 (새 자산군 추가 시)

```yaml
checklist:
  - "market 식별자 정의 (예: REIT, COMMODITY)"
  - "라이브 시세 가능? 아니면 _PREPRICED_MARKETS 에 추가"
  - "적용/제외 지표를 본 문서 §3 에 선언"
  - "표기·색상·통화 예외를 §4 에 선언"
  - "(선택) data/sample_<class>.csv 샘플 + main.py SAMPLE_OPTIONS 등록"
  - "→ 엔진 코드는 건드리지 않는다. 위 선언만으로 분석이 켜진다."
```

---

## 6. Extension Points (향후)

```yaml
future:
  crypto:
    - "온체인 지표 (활성 주소, TVL) — 외부 API 연동 시"
    - "스테이킹 수익률을 income-analysis.md 의 배당 경로에 매핑"
  bond:
    - "듀레이션·볼록성·YTM"
    - "신용등급별 스프레드"
  commodity_reit:
    - "벤치마크 지수 매핑 (benchmark-selection.md 확장)"
```
