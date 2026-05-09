"""parser.py 최소 동작 — CSV 읽고 표준 스키마 5컬럼 보장."""
import io
from pathlib import Path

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
    csv = io.BytesIO(
        "ticker,name,quantity,avg_price,current_price\n"
        '005930,삼성전자,"1,000","70,000","80,000"\n'.encode("utf-8")
    )
    df = parse_uploaded(csv, filename="t.csv")
    assert df.loc[0, "quantity"] == 1000
    assert df.loc[0, "avg_price"] == 70000.0


def test_parse_derives_market_from_ticker():
    """6자리 숫자 ticker → KR, 영문 → US."""
    csv = io.BytesIO(
        "ticker,name,quantity,avg_price,current_price\n"
        "005930,삼성전자,10,70000,80000\n"
        "SPY,S&P 500,5,400,450\n".encode("utf-8")
    )
    df = parse_uploaded(csv, filename="t.csv")
    assert df.loc[0, "market"] == "KR"
    assert df.loc[1, "market"] == "US"
