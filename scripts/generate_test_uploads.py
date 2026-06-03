"""파일 업로드 QA용 테스트 CSV 묶음 생성.

각 파일은 파서(src/pipeline/parser.py)의 서로 다른 처리 경로를 자극한다:
  - 증권사 프리셋 헤더 인식 (키움/미래에셋)
  - skip_rows (상단 계좌정보 행)
  - 영문 컬럼 동의어 매핑
  - 최소 컬럼(종목명만)
  - KR/US 혼합 + 섹터
  - 데이터 무결성 엣지 케이스(결측/0/음수/중복/미상 티커)
  - 매매일지(trade_history_mode)
  - CP949(EUC-KR) 인코딩

실행:
    python scripts/generate_test_uploads.py

산출: data/test_uploads/*.csv  (+ README.md)
가격은 2026-06 실시세 기준 고정값 — QA 재현성을 위해 하드코딩.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "test_uploads"

# 2026-06 실시세 기준 (네이버 금융 조회값)
PRICE = {
    "005930": 349000, "000660": 2363000, "035720": 42700,
    "035420": 271500, "051910": 363500, "005380": 750000,
    "QQQ": 746.0, "SPY": 759.0, "VTI": 374.0, "SCHD": 32.4,
}


def _w(name: str, text: str, encoding: str = "utf-8-sig") -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(text, encoding=encoding)
    print(f"✅ {name} ({encoding})")


def gen_kiwoom() -> None:
    """키움증권 스타일 — 종목번호 'A' 접두사 + 보유수량/매입단가."""
    rows = [
        "종목번호,종목명,보유수량,매입단가,현재가",
        f"A005930,삼성전자,50,310000,{PRICE['005930']}",
        f"A000660,SK하이닉스,8,1950000,{PRICE['000660']}",
        f"A035720,카카오,120,45000,{PRICE['035720']}",
    ]
    _w("01_kiwoom_style.csv", "\n".join(rows) + "\n")


def gen_mirae_skiprows() -> None:
    """미래에셋 스타일 — 상단 2행 계좌정보 + 잔고수량/평균매입가."""
    rows = [
        "미래에셋증권 잔고내역,,,,",
        "계좌번호: 123-45-678901  기준일: 2026-06-02,,,,",
        "종목코드,종목명,잔고수량,평균매입가,현재가",
        f"005930,삼성전자,30,330000,{PRICE['005930']}",
        f"035420,NAVER,15,250000,{PRICE['035420']}",
        f"051910,LG화학,10,400000,{PRICE['051910']}",
    ]
    _w("02_mirae_skiprows.csv", "\n".join(rows) + "\n")


def gen_english() -> None:
    """영문 컬럼 — Symbol/Qty/Avg Price 동의어 매핑."""
    rows = [
        "Symbol,Name,Qty,Avg Price,Market,Currency",
        "QQQ,Invesco QQQ Trust,20,680.50,US,USD",
        "SPY,SPDR S&P 500 ETF,10,700.00,US,USD",
        "VTI,Vanguard Total Stock,15,350.00,US,USD",
    ]
    _w("03_english_headers.csv", "\n".join(rows) + "\n")


def gen_minimal() -> None:
    """최소 컬럼 — 종목명 + 수량 + 평단가 (코드 없음)."""
    rows = [
        "종목명,수량,평단가",
        "삼성전자,40,300000",
        "카카오,200,50000",
        "현대차,12,680000",
    ]
    _w("04_minimal_name_only.csv", "\n".join(rows) + "\n")


def gen_mixed() -> None:
    """KR/US 혼합 + 섹터/통화 — full 분석 모드."""
    rows = [
        "ticker,name,market,sector,currency,quantity,avg_price",
        f"005930,삼성전자,KR,반도체,KRW,60,295000",
        f"000660,SK하이닉스,KR,반도체,KRW,5,2100000",
        f"035420,NAVER,KR,인터넷,KRW,20,240000",
        f"QQQ,Invesco QQQ Trust,US,ETF,USD,25,690.00",
        f"SCHD,Schwab US Dividend ETF,US,ETF,USD,80,30.50",
    ]
    _w("05_mixed_kr_us.csv", "\n".join(rows) + "\n")


def gen_edge_cases() -> None:
    """데이터 무결성 엣지 — 결측/0/음수/중복종목/미상 티커."""
    rows = [
        "ticker,name,market,quantity,avg_price",
        "005930,삼성전자,KR,50,300000",       # 정상
        "005930,삼성전자,KR,30,320000",       # 중복 종목코드 (병합 대상)
        "035720,카카오,KR,,45000",            # 수량 결측
        "035420,NAVER,KR,0,250000",           # 수량 0
        "005380,현대차,KR,-5,700000",         # 음수 수량
        "999999,미상종목,KR,10,10000",        # 미상 티커
        "051910,,KR,8,400000",                # 종목명 결측 (코드로 보완)
    ]
    _w("06_edge_cases.csv", "\n".join(rows) + "\n")


def gen_trades() -> None:
    """매매일지 — trade_date/side 기반 trade_history_mode."""
    rows = [
        "trade_date,ticker,name,side,quantity,price,fee",
        "2026-01-05,005930,삼성전자,buy,30,300000,1350",
        "2026-02-10,005930,삼성전자,buy,20,320000,960",
        "2026-03-15,005930,삼성전자,sell,15,340000,765",
        "2026-01-20,035720,카카오,buy,150,40000,900",
        "2026-04-01,035720,카카오,sell,50,46000,345",
        "2026-02-02,QQQ,Invesco QQQ Trust,buy,20,650.00,1.95",
        "2026-05-06,QQQ,Invesco QQQ Trust,sell,8,720.00,0.86",
    ]
    _w("07_trades_journal.csv", "\n".join(rows) + "\n")


def gen_cp949() -> None:
    """CP949(EUC-KR) 인코딩 — 인코딩 자동 감지 경로."""
    rows = [
        "종목코드,종목명,보유수량,평균단가",
        f"005930,삼성전자,45,305000",
        f"000660,SK하이닉스,6,2000000",
        f"035420,NAVER,18,245000",
    ]
    _w("08_cp949_encoding.csv", "\n".join(rows) + "\n", encoding="euc-kr")


def gen_readme() -> None:
    readme = """# 파일 업로드 테스트 데이터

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
"""
    _w("README.md", readme, encoding="utf-8")


def main() -> None:
    gen_kiwoom()
    gen_mirae_skiprows()
    gen_english()
    gen_minimal()
    gen_mixed()
    gen_edge_cases()
    gen_trades()
    gen_cp949()
    gen_readme()
    print(f"\n총 8개 테스트 CSV + README 생성 → {OUT}")


if __name__ == "__main__":
    main()
