# 파일 업로드 테스트 데이터

`직접 입력`이 아닌 **파일 업로드** 경로를 검증하기 위한 QA 픽스처 모음입니다.
홈 화면 → "파일 업로드" 탭에서 각 파일을 올려 기대 결과를 확인하세요.

| 파일 | 검증 목적 | 기대 결과 |
|------|-----------|-----------|
| `01_kiwoom_style.csv` | 키움 프리셋 + 종목번호 `A` 접두사 제거 | 3종목 정상, 티커 005930 등으로 정규화 |
| `02_mirae_skiprows.csv` | 상단 2행(계좌정보) skip + 잔고수량/평균매입가 매핑 | 3종목 정상 인식 |
| `03_english_headers.csv` | 영문 컬럼(Symbol/Qty/Avg Price) 동의어 매핑 | US ETF 3종, USD 인식 |
| `04_minimal_name_only.csv` | 코드 없이 종목명만으로 인식 (minimal_mode) | 종목명→티커 보완, 기본 분석 |
| `05_mixed_kr_us.csv` | KR/US 혼합 + 섹터/통화 (full_mode) | 5종목, 환산·섹터 분석 활성화 |
| `06_edge_cases.csv` | 결측·0·음수 수량, 중복 종목, 미상 티커 | 무결성 경고 표시, 유효행만 분석 |
| `07_trades_journal.csv` | 매매일지(trade_date/side) | trade_history_mode 진입, 실현손익 계산 |
| `08_cp949_encoding.csv` | CP949(EUC-KR) 인코딩 자동 감지 | 한글 깨짐 없이 3종목 인식 |

## 재현

```bash
python scripts/generate_test_uploads.py
```

가격은 2026-06 실시세 기준 고정값입니다 (QA 재현성 확보).
현재가는 업로드 후 런타임에 네이버/yfinance 실시간 시세로 재주입됩니다.
