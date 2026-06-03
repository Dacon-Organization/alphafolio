"""피드백 9종 개선 회귀 테스트 (네트워크 미사용 — 순수 로직만).

- naver_finance 숫자 파서 (한국어 접미사 제거)
- parser 헤더 자동 탐지 + 키움 'A' 접두사 제거
- 매매일지 샘플 시간순 정합성
"""
from __future__ import annotations

import io

import pytest

from src.utils import naver_finance as nf
from src.pipeline.parser import _skip_to_header, parse_uploaded


# ─── naver_finance 숫자 파서 ───────────────────────────────────────


@pytest.mark.parametrize("raw,expected", [
    ("22.80배", 22.80),
    ("51.34%", 51.34),
    ("-416,517", -416517.0),
    ("103,521원", 103521.0),
    ("-", None),
    ("", None),
    (None, None),
    (1234, 1234.0),
])
def test_to_float(raw, expected):
    assert nf._to_float(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("1,681조 9,776억", 1_681_0000_0000_0000 + 9_776_0000_0000),
    ("170조", 170_0000_0000_0000),
    ("5,000억", 5_000_0000_0000),
    ("3,200만", 3_200_0000),
])
def test_won_to_float(raw, expected):
    assert nf._won_to_float(raw) == expected


# ─── parser: 헤더 자동 탐지 ────────────────────────────────────────


def test_skip_to_header_skips_preamble():
    lines = [
        "미래에셋증권 잔고내역,,,,",
        "계좌번호: 123,,,,",
        "종목코드,종목명,잔고수량,평균매입가,현재가",
        "005930,삼성전자,30,330000,349000",
    ]
    result = _skip_to_header(lines, ",")
    assert result[0].startswith("종목코드")


def test_skip_to_header_no_preamble_unchanged():
    lines = ["ticker,name,quantity", "005930,삼성전자,10"]
    assert _skip_to_header(lines, ",") == lines


# ─── parser: 키움 'A' 접두사 제거 + 프리앰블 스킵 통합 ──────────────


def test_kiwoom_a_prefix_stripped():
    csv = "종목번호,종목명,보유수량,매입단가\nA005930,삼성전자,50,310000\n"
    res = parse_uploaded(io.BytesIO(csv.encode("utf-8")), "kiwoom.csv")
    assert res.df["ticker"].iloc[0] == "005930"


def test_mirae_preamble_auto_skip():
    csv = (
        "미래에셋증권 잔고,,,\n"
        "계좌: 123,,,\n"
        "종목코드,종목명,잔고수량,평균매입가\n"
        "000660,SK하이닉스,5,2000000\n"
    )
    res = parse_uploaded(io.BytesIO(csv.encode("utf-8")), "mirae.csv")
    assert "ticker" in res.df.columns
    assert res.df["ticker"].iloc[0] == "000660"
