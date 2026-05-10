"""parser.py 최소 동작 — CSV 읽고 표준 스키마 5컬럼 보장.

Spec-1 Task 7: parse_uploaded 가 ParseResult 를 반환하도록 변경됨.
모든 테스트는 `.df` 로 DataFrame 접근.
"""
from __future__ import annotations

import io
from pathlib import Path

import pytest

from src.pipeline.parser import ParseResult, parse_uploaded


def test_parse_simple_csv_returns_standard_schema():
    csv = io.BytesIO(
        "ticker,name,quantity,avg_price,current_price\n"
        "005930,삼성전자,10,70000,80000\n".encode("utf-8")
    )
    df = parse_uploaded(csv, filename="test.csv").df
    assert {"ticker", "name", "quantity", "avg_price", "current_price"} <= set(df.columns)
    assert len(df) == 1
    assert df.loc[0, "ticker"] == "005930"


def test_parse_handles_synonym_columns():
    """'종목코드','종목명','수량','매수가','현재가' 같은 한글 동의어 매핑."""
    csv = io.BytesIO(
        "종목코드,종목명,수량,매수가,현재가\n"
        "005930,삼성전자,10,70000,80000\n".encode("utf-8")
    )
    df = parse_uploaded(csv, filename="test.csv").df
    assert "ticker" in df.columns
    assert "name" in df.columns


def test_parse_detects_broker_from_signature(tmp_path):
    """키움증권 CSV 헤더 매칭 — column 매핑 결과 확인."""
    csv = tmp_path / "kiwoom.csv"
    csv.write_text(
        "잔고일자,종목코드,종목명,수량,평균단가,현재가\n"
        "20260508,005930,삼성전자,10,70000,80000\n",
        encoding="cp949",
    )
    df = parse_uploaded(csv, filename="kiwoom.csv").df
    assert "ticker" in df.columns
    assert df.loc[0, "ticker"] == "005930"


def test_parse_normalizes_korean_number_format():
    """1,234,567 처럼 콤마 포함 숫자 정규화."""
    csv = io.BytesIO(
        "ticker,name,quantity,avg_price,current_price\n"
        '005930,삼성전자,"1,000","70,000","80,000"\n'.encode("utf-8")
    )
    df = parse_uploaded(csv, filename="t.csv").df
    assert df.loc[0, "quantity"] == 1000
    assert df.loc[0, "avg_price"] == 70000.0


def test_parse_derives_market_from_ticker():
    """6자리 숫자 ticker → KR, 영문 → US."""
    csv = io.BytesIO(
        "ticker,name,quantity,avg_price,current_price\n"
        "005930,삼성전자,10,70000,80000\n"
        "SPY,S&P 500,5,400,450\n".encode("utf-8")
    )
    df = parse_uploaded(csv, filename="t.csv").df
    assert df.loc[0, "market"] == "KR"
    assert df.loc[1, "market"] == "US"


def test_parse_uploaded_returns_parse_result():
    """반환 타입이 ParseResult — Spec-1 Task 7 메타 노출."""
    csv = io.BytesIO(
        "ticker,name,quantity,avg_price,current_price\n"
        "005930,삼성전자,10,70000,80000\n".encode("utf-8")
    )
    result = parse_uploaded(csv, filename="t.csv")
    assert isinstance(result, ParseResult)
    assert isinstance(result.matched_columns, dict)
    assert isinstance(result.warnings, list)
    assert len(result) == 1  # __len__ helper
