"""generate_samples — kr_basic / trades 빌더 단위 테스트.

DATA_DIR 을 tmp_path 로 monkeypatch 해 실제 data/ 를 오염시키지 않는다.
"""
from __future__ import annotations

import pandas as pd
import pytest


def _patch_dir(monkeypatch, tmp_path):
    import scripts.generate_samples as gs

    monkeypatch.setattr(gs, "DATA_DIR", tmp_path)
    return gs


def test_kr_basic_schema(tmp_path, monkeypatch):
    """kr_basic — 필수 컬럼 + KR 5종목."""
    gs = _patch_dir(monkeypatch, tmp_path)
    out = gs.generate_kr_basic("20260508")
    assert out.exists() and out.suffix == ".csv"

    df = pd.read_csv(out, comment="#", dtype={"ticker": str})
    assert {"ticker", "name", "quantity", "avg_price"} <= set(df.columns)
    assert 4 <= len(df) <= 6
    # ticker 는 6자리 KOSPI/KOSDAQ 코드
    assert all(len(str(t)) == 6 and str(t).isdigit() for t in df["ticker"])
    assert (df["quantity"] > 0).all()
    assert (df["avg_price"] > 0).all()


def test_trades_schema(tmp_path, monkeypatch):
    """trades — 필수 컬럼 + buy/sell + 충분한 행 수."""
    gs = _patch_dir(monkeypatch, tmp_path)
    out = gs.generate_trades("20260508")
    df = pd.read_csv(out, comment="#", dtype={"ticker": str})

    required = {"trade_date", "ticker", "name", "side", "quantity", "price", "fee"}
    assert required <= set(df.columns), (
        f"누락된 컬럼: {required - set(df.columns)}"
    )
    assert df["side"].isin(["buy", "sell"]).all()
    assert len(df) >= 20
    # 날짜 ISO YYYY-MM-DD 포맷
    assert df["trade_date"].astype(str).str.match(r"^\d{4}-\d{2}-\d{2}$").all()
    # KR/US 가격대 차이 (KR 수만/십만, US 수십~수백)
    assert (df["price"] > 0).all()
    assert (df["fee"] >= 0).all()
    # 정렬: 시간순
    dates = pd.to_datetime(df["trade_date"])
    assert dates.is_monotonic_increasing


def test_trades_includes_both_markets(tmp_path, monkeypatch):
    """KR + US 종목 둘 다 등장 (다양성)."""
    gs = _patch_dir(monkeypatch, tmp_path)
    out = gs.generate_trades("20260508")
    df = pd.read_csv(out, comment="#", dtype={"ticker": str})
    tickers = set(df["ticker"].astype(str))
    # KR 6자리 숫자 + US 알파벳 둘 다
    has_kr = any(t.isdigit() and len(t) == 6 for t in tickers)
    has_us = any(t.isalpha() for t in tickers)
    assert has_kr and has_us


def test_main_dispatches_kr_basic_and_trades(tmp_path, monkeypatch, capsys):
    """main(--variant all) 호출 시 kr_basic + trades + 페르소나 3종 모두 생성."""
    gs = _patch_dir(monkeypatch, tmp_path)

    # full 빌더는 외부 호출이라 무력화
    monkeypatch.setattr(gs, "generate_full", lambda d: tmp_path / "skip_full.csv")
    monkeypatch.setattr("sys.argv", ["g", "--variant", "all", "--date", "20260508"])
    gs.main()

    assert (tmp_path / "sample_kr_basic.csv").exists()
    assert (tmp_path / "sample_trades.csv").exists()
    # Spec-3 보강
    assert (tmp_path / "sample_conservative.csv").exists()
    assert (tmp_path / "sample_balanced.csv").exists()
    assert (tmp_path / "sample_aggressive.csv").exists()


# ─── 페르소나 샘플 (Spec-3 보강) ─────────────────────────────────


@pytest.mark.parametrize(
    "persona,expected_min_rows,must_have_market",
    [
        ("conservative", 4, {"KR", "US"}),
        ("balanced", 6, {"KR", "US"}),
        ("aggressive", 4, {"KR", "US"}),
    ],
)
def test_persona_schema(tmp_path, monkeypatch, persona, expected_min_rows, must_have_market):
    """페르소나 샘플 — 필수 컬럼 + 합리적인 행 수 + KR/US 모두 포함."""
    gs = _patch_dir(monkeypatch, tmp_path)
    out = gs.generate_persona(persona, "20260512")
    assert out.exists() and out.name == f"sample_{persona}.csv"

    df = pd.read_csv(out, comment="#", dtype={"ticker": str})
    required = {"ticker", "name", "market", "sector", "currency", "quantity", "avg_price"}
    assert required <= set(df.columns), f"누락 컬럼: {required - set(df.columns)}"
    assert len(df) >= expected_min_rows
    assert set(df["market"].unique()) == must_have_market
    assert (df["quantity"] > 0).all()
    assert (df["avg_price"] > 0).all()
    # current_price 컬럼은 빌드타임에 포함하지 않음 (런타임 enrich 가 채움)
    assert "current_price" not in df.columns


def test_persona_deterministic_seed(tmp_path, monkeypatch):
    """동일 페르소나·동일 날짜로 두 번 빌드 시 같은 결과 (RANDOM_SEED 결정성)."""
    gs = _patch_dir(monkeypatch, tmp_path)
    out1 = gs.generate_persona("balanced", "20260512")
    df1 = pd.read_csv(out1, comment="#", dtype={"ticker": str})

    out2 = gs.generate_persona("balanced", "20260512")
    df2 = pd.read_csv(out2, comment="#", dtype={"ticker": str})

    pd.testing.assert_frame_equal(df1, df2)


def test_persona_differentiation(tmp_path, monkeypatch):
    """3종 페르소나는 종목 구성이 서로 달라야 한다 (단조성 방지)."""
    gs = _patch_dir(monkeypatch, tmp_path)
    conservative = pd.read_csv(
        gs.generate_persona("conservative", "20260512"),
        comment="#", dtype={"ticker": str},
    )
    aggressive = pd.read_csv(
        gs.generate_persona("aggressive", "20260512"),
        comment="#", dtype={"ticker": str},
    )

    # 보수형: 005930(삼성), 005380(현대차), SCHD, VTI
    # 공격형: 000660(SK하이닉스), 035720(카카오), 035420(NAVER), QQQ
    cons_tickers = set(conservative["ticker"])
    aggr_tickers = set(aggressive["ticker"])
    assert "005930" in cons_tickers and "005930" not in aggr_tickers
    assert "000660" in aggr_tickers and "000660" not in cons_tickers
    # 종목 풀이 달라야 함 (교집합이 전체보다 작음)
    assert cons_tickers != aggr_tickers


def test_unknown_persona_raises(tmp_path, monkeypatch):
    """알 수 없는 페르소나 이름은 ValueError."""
    gs = _patch_dir(monkeypatch, tmp_path)
    with pytest.raises(ValueError):
        gs.generate_persona("unknown", "20260512")
