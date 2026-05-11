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
from src.pipeline.skills_trace import reset as skills_reset
from src.pipeline.skills_trace import snapshot as skills_snapshot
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


_DOMAIN_TARGETS = {
    "parsing": 5,
    # analysis 12개(원 10 + Spec-3 fundamental-metrics) 중 시계열 의존 4종은
    # 본 스모크의 보유 현황 sample 만으로 미호출. 거래/시계열/배당 샘플 추가 시 활성화.
    # fundamental-metrics 는 종목상세 페이지 진입 시 활성 → 스모크 미반영.
    "analysis": 6,
    "viz": 3,
    # insight 4개(원 3 + Spec-3 disclosure-anomaly). disclosure-anomaly 는
    # 종목상세 페이지 진입 시 활성 → 본 스모크 미반영.
    "insight": 3,
    "report": 0,     # 리포트 페이지 진입은 별도 (이 스모크는 페이지 미실행)
}


# ─── Spec-3 신규 skill 로딩 검증 ───────────────────────────────────


def smoke_spec3_new_skills() -> int:
    """skills/ 폴더에 Spec-3 신규 2종 .md 가 존재하는지 검증."""
    root = ROOT / "skills"
    expected = [
        root / "analysis" / "fundamental-metrics.md",
        root / "insight" / "disclosure-anomaly.md",
    ]
    fail = 0
    print("[Spec-3] 신규 skill .md 존재 확인")
    for p in expected:
        ok = p.exists()
        mark = "✅" if ok else "❌"
        print(f"  {mark} {p.relative_to(ROOT)}")
        if not ok:
            fail += 1
    return 0 if fail == 0 else 1


def smoke_skills_coverage() -> int:
    """M9.2 — skills_trace snapshot 이 도메인 목표치를 만족하는지 검증.

    smoke_analysis_pipeline + smoke_3_input_paths 가 먼저 실행되어
    parser/analyzer/visualizer/insight 호출이 끝났다고 가정.
    """
    snap = skills_snapshot()
    active = {k: v for k, v in snap.items() if v > 0}
    print(f"[M9.2] 활성 skills: {len(active)} (snapshot 전체 {len(snap)})")

    fail = 0
    for domain, target in _DOMAIN_TARGETS.items():
        domain_active = [k for k in active if k.startswith(f"{domain}/")]
        ok = len(domain_active) >= target
        mark = "✅" if ok else "❌"
        print(f"  {mark} {domain}: {len(domain_active)}/{target}+ — "
              f"{', '.join(sorted(k.split('/')[1] for k in domain_active)) or '(none)'}")
        if not ok:
            fail += 1
    return 0 if fail == 0 else 1


def main() -> int:
    print("=" * 60)
    print("AlphaFolio 통합 Smoke Test (M7 분석 + M9 입력 UX + M9.2 Skills)")
    print("=" * 60)

    # M9.2: 트레이스 누적이 깨끗한 상태에서 시작
    skills_reset()

    rc1 = smoke_analysis_pipeline()
    print()
    rc2 = smoke_3_input_paths()
    print()
    rc3 = smoke_ticker_master()
    print()
    rc4 = smoke_skills_coverage()
    print()
    rc5 = smoke_spec3_new_skills()
    print()
    total = rc1 + rc2 + rc3 + rc4 + rc5
    if total == 0:
        print("✅ ALL SMOKE PASSED")
    else:
        print(f"❌ {total}개 영역 실패")
    return 0 if total == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
