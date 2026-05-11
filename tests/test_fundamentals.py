"""Spec-3 fundamentals.py 유닛 테스트.

검증 대상:
- compute_fundamental_metrics: 정상 / EPS=0 / 빈 BS / 결측 처리
- detect_disclosure_anomaly: 유상증자 / 자기주식 / 임원거래 / 빈 입력
- load_financials: 존재/누락/손상 gzip
- load_disclosures: KR 정상 / US 뉴스 평탄화 / 누락
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import pandas as pd
import pytest

from src.pipeline.fundamentals import (
    compute_fundamental_metrics,
    detect_disclosure_anomaly,
    load_disclosures,
    load_financials,
)


def _kr_bs_fixture() -> pd.DataFrame:
    """KR DART finstate 형식 BS — 자산/부채/자본 포함."""
    return pd.DataFrame([
        {"account_nm": "자산총계", "thstrm_amount": "260,000,000,000,000"},
        {"account_nm": "부채총계", "thstrm_amount": "91,000,000,000,000"},
        {"account_nm": "자본총계", "thstrm_amount": "169,000,000,000,000"},
    ])


def _kr_is_fixture(net_income: str = "30,000,000,000,000") -> pd.DataFrame:
    """KR DART finstate 형식 IS — 매출/영업이익/당기순이익."""
    return pd.DataFrame([
        {"account_nm": "매출액", "thstrm_amount": "250,000,000,000,000"},
        {"account_nm": "영업이익", "thstrm_amount": "40,000,000,000,000"},
        {"account_nm": "당기순이익", "thstrm_amount": net_income},
    ])


# ─── compute_fundamental_metrics ─────────────────────────────────────


class TestComputeFundamentalMetrics:
    def test_정상_케이스(self):
        bs = _kr_bs_fixture()
        is_ = _kr_is_fixture()
        m = compute_fundamental_metrics(bs, is_, current_price=100_000, shares_outstanding=5_000_000_000)
        # ROE = 30,000,000,000,000 / 169,000,000,000,000 * 100 ≈ 17.75
        assert m["roe"] == pytest.approx(17.75, abs=0.5)
        # 부채비율 = 91,000,000,000,000 / 169,000,000,000,000 * 100 ≈ 53.85
        assert m["debt_ratio"] == pytest.approx(53.85, abs=0.5)
        # EPS = 30,000,000,000,000 / 5,000,000,000 = 6,000 → PER = 100,000 / 6,000 ≈ 16.67
        assert m["per"] == pytest.approx(16.67, abs=0.5)
        # BPS = 169,000,000,000,000 / 5,000,000,000 = 33,800 → PBR = 100,000 / 33,800 ≈ 2.96
        assert m["pbr"] == pytest.approx(2.96, abs=0.5)

    def test_EPS_0_은_PER_None(self):
        bs = _kr_bs_fixture()
        is_ = _kr_is_fixture(net_income="0")
        m = compute_fundamental_metrics(bs, is_, current_price=100_000, shares_outstanding=5_000_000_000)
        assert m["per"] is None
        # ROE = 0 / 169T = 0 (정상 계산)
        assert m["roe"] == 0.0
        # 부채비율은 정상 계산되어야 함
        assert m["debt_ratio"] is not None

    def test_빈_BS는_모든_지표_None(self):
        m = compute_fundamental_metrics(pd.DataFrame(), pd.DataFrame(), current_price=100_000, shares_outstanding=5_000_000_000)
        assert m == {"per": None, "pbr": None, "roe": None, "debt_ratio": None}

    def test_가격_또는_주식수_None이면_PER_PBR_None(self):
        bs = _kr_bs_fixture()
        is_ = _kr_is_fixture()
        m = compute_fundamental_metrics(bs, is_, current_price=None, shares_outstanding=None)
        assert m["per"] is None
        assert m["pbr"] is None
        # ROE / debt_ratio 는 가격/주식수 무관하게 계산 가능
        assert m["roe"] is not None
        assert m["debt_ratio"] is not None

    def test_자본총계_0이면_ROE_None(self):
        bs = pd.DataFrame([
            {"account_nm": "자산총계", "thstrm_amount": "100"},
            {"account_nm": "부채총계", "thstrm_amount": "100"},
            {"account_nm": "자본총계", "thstrm_amount": "0"},
        ])
        is_ = _kr_is_fixture()
        m = compute_fundamental_metrics(bs, is_, current_price=100_000, shares_outstanding=5_000_000_000)
        assert m["roe"] is None
        assert m["debt_ratio"] is None


# ─── detect_disclosure_anomaly ───────────────────────────────────────


class TestDetectDisclosureAnomaly:
    def test_유상증자_high(self):
        df = pd.DataFrame([
            {"rcept_dt": "20250115", "report_nm": "주요사항보고서(유상증자결정)"},
        ])
        out = detect_disclosure_anomaly(df)
        assert len(out) == 1
        assert out[0]["type"] == "rights_offering"
        assert out[0]["severity"] == "high"

    def test_자기주식_medium(self):
        df = pd.DataFrame([
            {"rcept_dt": "20250220", "report_nm": "자기주식취득결정"},
        ])
        out = detect_disclosure_anomaly(df)
        assert len(out) == 1
        assert out[0]["type"] == "large_treasury"
        assert out[0]["severity"] == "medium"

    def test_임원거래_3건_이상이면_감지(self):
        df = pd.DataFrame([
            {"rcept_dt": f"2025{m:02d}01", "report_nm": "임원·주요주주특정증권등소유상황보고서"}
            for m in range(1, 4)
        ])
        out = detect_disclosure_anomaly(df)
        insider = [o for o in out if o["type"] == "insider_trading"]
        assert len(insider) == 1
        assert insider[0]["severity"] == "medium"

    def test_임원거래_2건은_미감지(self):
        df = pd.DataFrame([
            {"rcept_dt": "20250101", "report_nm": "임원·주요주주특정증권등소유상황보고서"},
            {"rcept_dt": "20250201", "report_nm": "임원·주요주주특정증권등소유상황보고서"},
        ])
        out = detect_disclosure_anomaly(df)
        insider = [o for o in out if o["type"] == "insider_trading"]
        assert len(insider) == 0

    def test_빈_입력은_빈_리스트(self):
        assert detect_disclosure_anomaly(pd.DataFrame()) == []
        assert detect_disclosure_anomaly(None) == []

    def test_동일_type_date_dedup(self):
        """같은 날짜에 같은 type 공시가 여러 건이어도 1건으로 통합."""
        df = pd.DataFrame([
            {"rcept_dt": "20260323", "report_nm": "자기주식취득결정"},
            {"rcept_dt": "20260323", "report_nm": "자기주식취득신탁계약체결결정"},
            {"rcept_dt": "20260323", "report_nm": "자기주식처분결정"},
            {"rcept_dt": "20260323", "report_nm": "자기주식취득결과보고서"},
        ])
        out = detect_disclosure_anomaly(df)
        treasury = [o for o in out if o["type"] == "large_treasury"]
        assert len(treasury) == 1, f"같은 (type, date) 4건이 1건으로 dedup 되어야 함: {len(treasury)}"

    def test_다른_date는_보존(self):
        """같은 type 이라도 날짜가 다르면 각각 보존."""
        df = pd.DataFrame([
            {"rcept_dt": "20260323", "report_nm": "자기주식취득결정"},
            {"rcept_dt": "20250515", "report_nm": "자기주식취득결정"},
        ])
        out = detect_disclosure_anomaly(df)
        treasury = [o for o in out if o["type"] == "large_treasury"]
        assert len(treasury) == 2

    def test_복합_케이스(self):
        df = pd.DataFrame([
            {"rcept_dt": "20250115", "report_nm": "주요사항보고서(유상증자결정)"},
            {"rcept_dt": "20250220", "report_nm": "자기주식취득결정"},
            {"rcept_dt": "20250301", "report_nm": "임원·주요주주특정증권등소유상황보고서"},
            {"rcept_dt": "20250302", "report_nm": "임원·주요주주특정증권등소유상황보고서"},
            {"rcept_dt": "20250303", "report_nm": "임원·주요주주특정증권등소유상황보고서"},
        ])
        out = detect_disclosure_anomaly(df)
        types = [o["type"] for o in out]
        assert "rights_offering" in types
        assert "large_treasury" in types
        assert "insider_trading" in types


# ─── load_financials / load_disclosures ──────────────────────────────


class TestLoadFinancials:
    def test_누락_파일은_빈_dict(self):
        assert load_financials("999999", "KR") == {}
        assert load_financials("FAKE_TICKER_XYZ", "US") == {}

    def test_빈_ticker는_빈_dict(self):
        assert load_financials("", "KR") == {}
        assert load_financials(None, "KR") == {}

    def test_미지원_market은_빈_dict(self):
        assert load_financials("005930", "JP") == {}


class TestLoadDisclosures:
    def test_누락_파일은_빈_DataFrame(self):
        df = load_disclosures("999999", "KR")
        assert df.empty

    def test_빈_ticker는_빈_DataFrame(self):
        assert load_disclosures("", "KR").empty

    def test_US_뉴스_평탄화(self, tmp_path):
        """yfinance 2026 구조 {'id','content':{'title','summary',...}} 평탄화."""
        from src.pipeline import fundamentals as F

        # 임시로 DIR_NEWS_US 를 tmp 로 모킹
        orig = F.DIR_NEWS_US
        F.DIR_NEWS_US = tmp_path
        try:
            fake = [
                {
                    "id": "abc",
                    "content": {
                        "title": "Test Title",
                        "summary": "Test summary",
                        "pubDate": "2026-05-12T00:00:00Z",
                        "canonicalUrl": {"url": "https://example.com/news"},
                    },
                }
            ]
            path = tmp_path / "FAKE.json.gz"
            with gzip.open(path, "wt", encoding="utf-8") as f:
                json.dump(fake, f)
            df = F.load_disclosures("FAKE", "US")
            assert len(df) == 1
            assert df.iloc[0]["title"] == "Test Title"
            assert df.iloc[0]["summary"] == "Test summary"
            assert df.iloc[0]["link"] == "https://example.com/news"
        finally:
            F.DIR_NEWS_US = orig

    def test_손상_gzip은_빈_DataFrame(self, tmp_path):
        from src.pipeline import fundamentals as F

        orig = F.DIR_DISC_KR
        F.DIR_DISC_KR = tmp_path
        try:
            (tmp_path / "005930.json.gz").write_bytes(b"not a gzip")
            df = F.load_disclosures("005930", "KR")
            assert df.empty
        finally:
            F.DIR_DISC_KR = orig


# ─── 실제 KR 빌드 산출물 통합 (있을 경우만) ───────────────────────────


def test_KR_005930_실데이터_지표_합리성():
    """KR 빌드 산출물이 존재하면 삼성전자 PER/PBR/ROE/부채비율 합리적 범위 검증."""
    fin = load_financials("005930", "KR")
    if not fin:
        pytest.skip("KR 005930 빌드 산출물 없음 — DART 빌드 후 재실행")
    bs = fin.get("bs")
    is_ = fin.get("is")
    if bs is None or bs.empty:
        pytest.skip("BS 비어있음")
    m = compute_fundamental_metrics(bs, is_, current_price=100_000, shares_outstanding=5_969_782_550)
    # ROE 합리적 범위 (-30% ~ +50%)
    if m["roe"] is not None:
        assert -30 <= m["roe"] <= 50, f"비현실적 ROE: {m['roe']}"
    # 부채비율 합리적 범위 (0% ~ 500%)
    if m["debt_ratio"] is not None:
        assert 0 <= m["debt_ratio"] <= 500, f"비현실적 부채비율: {m['debt_ratio']}"
