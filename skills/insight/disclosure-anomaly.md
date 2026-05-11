# Disclosure Anomaly — 공시 이상 패턴 감지 규칙

> 개별 종목의 공시 이력에서 투자 판단에 영향을 줄 수 있는 이상 신호를 감지한다.
> Spec-3 §6 Skill B 기반. `src/pipeline/fundamentals.py` 의 `detect_disclosure_anomaly()` 가 이 규칙을 구현한다.

---

## 1. 개요

```yaml
name: disclosure-anomaly
description: 공시 패턴 감지 규칙 (유상증자·자기주식·임원거래 3종 이상 신호 탐지)
domain: insight
pipeline_stage: Stage 3-B  # pattern-rules.md 와 병렬 실행
inputs:
  - ticker          # 종목 코드
  - disclosures:    # DataFrame — 최근 1년 공시 목록
      columns:
        - title: str      # 공시 제목
        - date: date      # 공시 일자
        - type: str       # 공시 분류 (정기/주요사항/지분/기타)
        - rcept_no: str   # 접수번호 (KR DART 고유 ID)
output:
  - list[AnomalyResult]:
      type: str       # 패턴 ID (rights_offering / large_treasury / insider_trading)
      severity: str   # high | medium
      message: str    # 한국어 인사이트 메시지 (템플릿 치환)
      date: date      # 해당 공시 최초 일자
      count: int      # 감지된 공시 건수
```

---

## 2. 입력

```yaml
data_sources:
  KR:
    source: "data/disclosures/<corp_code>.json.gz"
    builder: "scripts/build_fundamentals.py (OpenDartReader)"
    lookback_days: 365      # 최근 1년
  US:
    source: "data/news_us/<ticker>.json.gz"
    builder: "scripts/build_fundamentals.py (yfinance.news)"
    note: "US는 DART 공시가 없으므로 뉴스 타이틀 키워드 매칭으로 대체"
    keyword_mapping:
      rights_offering: ["secondary offering", "share offering", "dilution"]
      insider_trading:  ["insider buy", "insider sell", "10-K", "Form 4"]

input_validation:
  empty_disclosures:
    condition: "DataFrame 이 비어 있음"
    action: "빈 리스트 반환 — 패턴 없음으로 처리"
  future_dates:
    condition: "date > today (데이터 오류)"
    action: "해당 row 제외"
  duplicate_rcept_no:
    condition: "동일 접수번호 중복 row"
    action: "dedup — 최초 row 유지"
```

---

## 3. 규칙 (YAML)

```yaml
patterns:
  rights_offering:
    name: "유상증자"
    description: "신주 발행으로 기존 주주의 EPS 희석 가능"
    detection:
      KR:
        method: "title 포함 키워드 매칭"
        keywords: ["유상증자결정", "주요사항보고서(유상증자결정)"]
        exact_type: "주요사항보고서"
      US:
        method: "뉴스 타이틀 키워드 매칭"
        keywords: ["secondary offering", "share offering", "equity offering", "dilutive"]
    threshold: "1건 이상 발견"
    lookback_days: 90       # 최근 90일 이내 공시에 한정 (고강도)
    severity: high
    message_template: "최근 {days}일 유상증자 발표 — EPS 희석 검토 필요 ({date})"
    display:
      marker: "🔴"
      label: "유상증자 발표"

  large_treasury:
    name: "대규모 자기주식 취득/처분"
    description: "주주환원 또는 우호지분 확보 의도 감지"
    detection:
      KR:
        method: "title 포함 키워드 매칭"
        keywords: ["자기주식취득", "자기주식처분", "자기주식신탁"]
        type_filter: ["주요사항보고서", "지분공시"]
      US:
        method: "뉴스 타이틀 키워드 매칭"
        keywords: ["buyback", "share repurchase", "treasury stock"]
    threshold:
      count: "1건 이상"
      description: "발행주식의 1% 이상 또는 시가총액의 5% 이상 (금액 데이터 없을 시 건수만 감지)"
    lookback_days: 180
    severity: medium
    message_template: "최근 {days}일 자기주식 취득/처분 {count}건 감지 — 주주환원 또는 우호지분 이슈 가능 (최초: {date})"
    display:
      marker: "🟡"
      label: "자기주식 취득/처분"

  insider_trading:
    name: "임원·주요주주 거래"
    description: "내부자 매매는 경영진의 회사 전망 시그널로 해석 가능"
    detection:
      KR:
        method: "title 포함 키워드 매칭"
        keywords: ["임원·주요주주 특정증권 변동 신고", "주요주주 주식소유상황 보고"]
        type_filter: ["지분공시"]
      US:
        method: "뉴스 타이틀 키워드 매칭"
        keywords: ["insider buy", "insider sell", "Form 4", "director purchase", "director sale"]
    threshold:
      count_single: "단일 거래 1건"
      count_cumulative: "30일 이내 3건 이상 누적"
      note: "금액 임계값(1억원 이상)은 공시 원문 파싱 필요 — 미구현 시 건수 기준으로 폴백"
    lookback_days: 90
    severity: medium
    message_template: "최근 {days}일 임원·주요주주 매매 {count}건 감지 (최초: {date})"
    display:
      marker: "🟡"
      label: "임원·주요주주 거래"
```

---

## 4. 출력

```yaml
output_schema:
  - type: str             # rights_offering | large_treasury | insider_trading
    severity: str         # high | medium
    message: str          # 한국어 메시지 (템플릿 치환 완료)
    date: str             # ISO date 문자열 (YYYY-MM-DD)
    count: int            # 감지된 공시 건수
    marker: str           # 🔴 | 🟡

aggregation:
  max_severity: "감지된 패턴 중 가장 높은 severity"
  summary_for_card: "{max_severity 패턴 메시지} / 전체 N건 이상 감지"

display:
  on_disclosure_tab:
    position: "타임라인 각 row 앞 마커 표시"
    filter_support: "st.multiselect 로 이상 패턴만 필터링 가능"
  on_summary_card:
    position: "한 줄 진단 카드의 공시 섹션"
    severity_mapping:
      high: "st.error (빨강)"
      medium: "st.warning (노랑)"
      none: "st.success (초록) — '최근 공시 N건 (특이 없음)'"
```

---

## 5. 예외

```yaml
exceptions:
  no_disclosures:
    condition: "공시 DataFrame 이 비어 있음 또는 None"
    action: "빈 리스트 반환 — 이상 패턴 0건으로 처리"
    display: "최근 1년 공시 없음"

  threshold_calculation_error:
    condition: "임계값 계산 중 예외 발생"
    action: "해당 패턴 스킵, 나머지 패턴 정상 처리"
    no_crash: true
    note: "무조건 에러 미노출 원칙 — spec §8 참조"

  us_news_no_keywords:
    condition: "US 종목이지만 뉴스 타이틀에 감지 키워드 없음"
    action: "빈 리스트 반환"

  dormant_stock:
    condition: "최근 365일 공시 0건 (휴면 종목·스팩)"
    action: "빈 리스트 반환, display: '최근 1년 공시 없음'"

  duplicate_pattern:
    condition: "동일 type 의 패턴이 여러 날짜에 감지"
    action: "type 별로 deduplicate — 가장 최근 날짜, 최대 count 유지"
```

---

## 6. Extension Points

```yaml
extension_points:
  - id: "guidance_change"
    description: "분기 실적 가이던스 변경 감지 — '실적발표', '가이던스 하향' 키워드 추가"
    status: "미구현 (future)"

  - id: "watchlist_auto_register"
    description: "이상 패턴 high severity 종목 → 사이드바 워치리스트 자동 등록"
    inputs_needed: ["session_state watchlist"]
    status: "미구현 (future)"

  - id: "esg_disclosure"
    description: "ESG 관련 공시 (환경·지배구조) 별도 분류 — 'ESG', '지속가능경영' 키워드"
    status: "미구현 (future)"

  - id: "amount_threshold"
    description: "공시 원문 파싱 → 자기주식 금액·수량 임계값 정확 계산 (현재 건수 기준 폴백)"
    note: "OpenDartReader.document() API 활용 — rate limit 추가 고려 필요"
    status: "미구현 (future)"

  - id: "cross_stock_correlation"
    description: "동종업종 내 동시 유상증자 패턴 감지 → 섹터 리스크 인사이트 생성"
    status: "미구현 (future)"
```
