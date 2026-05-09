"""parser.py 최소 동작 — CSV 읽고 표준 스키마 5컬럼 보장."""
import io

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
