"""broker preset 자동 인식 테스트 — Spec-1 Task 7.

5사 (kiwoom/mirae_asset/samsung/toss/korea_investment) 의 실제 컬럼 헤더가
포함된 fixture CSV 를 파싱했을 때 ParseResult.matched_preset 이 정확히
broker key 로 채워져야 한다.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pipeline.parser import ParseResult, parse_uploaded

FIX = Path(__file__).resolve().parent / "fixtures"


@pytest.mark.parametrize(
    "filename,expected_preset",
    [
        ("kiwoom_sample.csv", "kiwoom"),
        ("mirae_asset_sample.csv", "mirae_asset"),
        ("samsung_sample.csv", "samsung"),
        ("toss_sample.csv", "toss"),
        ("korea_investment_sample.csv", "korea_investment"),
    ],
)
def test_broker_detected(filename, expected_preset):
    path = FIX / filename
    assert path.exists(), f"fixture 누락: {path}"
    result = parse_uploaded(path, filename=filename)
    assert isinstance(result, ParseResult)
    assert result.matched_preset == expected_preset, (
        f"{filename}: 기대 {expected_preset}, 실제 {result.matched_preset}"
    )
    # 표준 ticker 컬럼이 매핑돼야 함
    assert "ticker" in result.df.columns


def test_unknown_format_returns_none_preset():
    """알 수 없는 broker 양식은 matched_preset=None — 동의어 폴백만 동작."""
    result = parse_uploaded(FIX / "unknown_sample.csv", filename="unknown_sample.csv")
    assert result.matched_preset is None
    # ticker 동의어(stock_id) 매핑은 사전에 없을 수 있으나 warnings 에 기록 가능


def test_matched_columns_records_renames():
    """matched_columns 는 원본→표준 으로 변환된 컬럼만 기록."""
    result = parse_uploaded(FIX / "kiwoom_sample.csv", filename="kiwoom_sample.csv")
    # 키움: 종목번호→ticker, 종목명→name, 보유수량→quantity, 매입단가→avg_price, 현재가→current_price
    assert "종목번호" in result.matched_columns
    assert result.matched_columns["종목번호"] == "ticker"
    assert "보유수량" in result.matched_columns
    assert result.matched_columns["보유수량"] == "quantity"


def test_kiwoom_data_integrity():
    """키움 fixture 의 첫 행이 정확히 파싱."""
    result = parse_uploaded(FIX / "kiwoom_sample.csv", filename="kiwoom_sample.csv")
    df = result.df
    assert df.loc[0, "ticker"] == "005930"
    assert df.loc[0, "name"] == "삼성전자"
    assert df.loc[0, "quantity"] == 26
    assert df.loc[0, "avg_price"] == 104500.0
