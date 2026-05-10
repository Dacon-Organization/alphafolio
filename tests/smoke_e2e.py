"""M7+M9 통합 스모크 — 분석 파이프라인 + Spec-1 데이터 입력 표면 검증."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.pipeline.analyzer import (
    analyze_basic,
    concentration_risk,
    cross_sectional_volatility,
    detect_analysis_mode,
    loss_exposure,
    portfolio_summary,
)
from src.pipeline.insight_engine import detect_patterns
from src.pipeline.parser import parse_uploaded
from src.pipeline.visualizer import select_chart

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def smoke_analysis_pipeline() -> int:
    """기존 M7 스모크 — 인-메모리 합성 DF로 차트 9종 검증."""
    df = pd.DataFrame({
        "ticker": ["005930", "035720", "AAPL", "TSLA", "000660", "035420", "MSFT", "NVDA"],
        "name": ["삼성전자", "카카오", "애플", "테슬라", "SK하이닉스", "네이버", "마이크로소프트", "엔비디아"],
        "quantity": [100, 50, 20, 10, 30, 40, 15, 5],
        "avg_price": [70000, 50000, 150, 200, 120000, 200000, 300, 800],
        "current_price": [80000, 42000, 180, 180, 140000, 180000, 420, 1200],
        "sector": ["반도체", "IT", "IT", "자동차", "반도체", "IT", "IT", "반도체"],
        "market": ["KR", "KR", "US", "US", "KR", "KR", "US", "US"],
    })

    mode = detect_analysis_mode(df)
    d = analyze_basic(df)
    s = portfolio_summary(d)
    ins = detect_patterns(d, s)
    c = concentration_risk(d)
    l = loss_exposure(d)
    vol = cross_sectional_volatility(d)

    print(f"[Pipeline] mode={mode} stocks={s['stock_count']} pl={s['total_pl']:,.0f}")
    print(f"[Pipeline] HHI={c['hhi']:.0f} ({c['hhi_level']}) loss={l['loss_count']} "
          f"insights={len(ins)} cs_vol={vol:.2f}")

    charts = [
        "portfolio_composition.donut",
        "return_analysis.horizontal_bar",
        "return_distribution.histogram",
        "sector_allocation.treemap",
        "sector_returns.grouped_bar",
        "profit_contribution.waterfall",
        "market_comparison.bar",
        "risk_return.scatter",
        "concentration.bar",
    ]
    fail = 0
    for cid in charts:
        f = select_chart(cid, d)
        status = "OK" if f else "None"
        print(f"  [Chart] {cid}: {status}")
        if f is None:
            fail += 1
    return 0 if fail == 0 else 1


def smoke_3_input_paths() -> int:
    """Spec-1 — 3가지 입력 경로 모두 동작 확인."""
    fail = 0
    print("[Spec-1] 샘플 3종 파싱 검증")
    for fname in ("sample_full.csv", "sample_kr_basic.csv", "sample_trades.csv"):
        path = DATA / fname
        if not path.exists():
            print(f"  ❌ {fname} 누락 — 빌드 필요: scripts/generate_samples.py --variant all")
            fail += 1
            continue
        try:
            result = parse_uploaded(path, filename=fname)
        except Exception as e:
            print(f"  ❌ {fname} 파싱 실패: {type(e).__name__}: {e}")
            fail += 1
            continue
        if result.df.empty:
            print(f"  ❌ {fname} 결과 빈 DF")
            fail += 1
        else:
            print(f"  ✅ {fname} ({len(result.df)}행, "
                  f"preset={result.matched_preset or '표준'})")
    return 0 if fail == 0 else 1


def smoke_ticker_master() -> int:
    """Spec-1 — ticker_master.sqlite 자동완성 동작."""
    db = DATA / "ticker_master.sqlite"
    if not db.exists():
        print(f"[Spec-1] ❌ {db.name} 미빌드 — "
              f"scripts/build_ticker_master.py --variant all 실행 필요")
        return 1

    from src.pipeline.ticker_master import count_by_market, get_by_ticker, search

    counts = count_by_market()
    print(f"[Spec-1] ticker_master 카운트: {counts}")

    fail = 0
    # 한글 검색
    hits = search("삼성", limit=10)
    found = any(h["ticker"] == "005930" for h in hits)
    print(f"  {'✅' if found else '❌'} search('삼성') → {len(hits)}건, "
          f"삼성전자(005930) 포함: {found}")
    if not found:
        fail += 1

    # US ETF 검색
    spy_hits = search("SPY")
    spy_ok = any(h["ticker"] == "SPY" for h in spy_hits)
    print(f"  {'✅' if spy_ok else '❌'} search('SPY') → SPY 포함: {spy_ok}")
    if not spy_ok:
        fail += 1

    # 단건 조회
    samsung = get_by_ticker("005930")
    s_ok = samsung and samsung["name"] == "삼성전자"
    print(f"  {'✅' if s_ok else '❌'} get_by_ticker('005930') → "
          f"{samsung['name'] if samsung else 'None'}")
    if not s_ok:
        fail += 1

    return 0 if fail == 0 else 1


def main() -> int:
    print("=" * 60)
    print("AlphaFolio 통합 Smoke Test (M7 분석 + M9 입력 UX)")
    print("=" * 60)
    rc1 = smoke_analysis_pipeline()
    print()
    rc2 = smoke_3_input_paths()
    print()
    rc3 = smoke_ticker_master()
    print()
    total = rc1 + rc2 + rc3
    if total == 0:
        print("✅ ALL SMOKE PASSED")
    else:
        print(f"❌ {total}개 영역 실패")
    return 0 if total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
