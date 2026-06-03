"""Spec-3 종목 상세 패널 — 4탭 (재무 · 공시 · 가격 · 한 줄 진단).

`pages/4_📋_종목상세.py` 의 종목 선택 후 호출. 데이터 누락 시 모든 탭이
빈 상태 카드로 graceful 동작 (크래시 금지).

Skills 계측은 fundamentals.py 내부에서 처리 (analysis/fundamental-metrics,
insight/disclosure-anomaly). 본 모듈은 추가로 viz / report 도메인 skill 활용.
"""
from __future__ import annotations

from typing import Optional

import pandas as pd
import streamlit as st

from src.pipeline.fundamentals import (
    compute_fundamental_metrics,
    detect_disclosure_anomaly,
    load_disclosures,
    load_financials,
)
from src.pipeline.skills_trace import record
from src.utils.price_provider import get_current_price

# 공시 종류별 분류 키워드
DISCLOSURE_KINDS = {
    "정기": ["사업보고서", "분기보고서", "반기보고서"],
    "주요사항": ["주요사항보고서"],
    "지분": ["임원", "주요주주", "주식보유"],
    "기타": [],
}

SEVERITY_TO_FN = {"high": st.error, "medium": st.warning, "low": st.success}

# 공시 이상 패턴 type → 한국어 라벨 (영문 type 직접 노출 방지)
ANOMALY_LABELS = {
    "rights_offering": "⚠️ 유상증자",
    "large_treasury": "🔵 자기주식 취득·처분",
    "insider_trading": "🔵 임원·주요주주 거래",
}


# ─── 재무 탭 ────────────────────────────────────────────────────────


def render_financials_tab(ticker: str, market: str, current_price: Optional[float]) -> None:
    """재무 탭 — PER/PBR/ROE/부채비율 + 분기 손익 차트."""
    fin = load_financials(ticker, market)
    if not fin:
        if market == "US":
            st.info("📭 ETF 또는 펀더멘털 미공시 종목입니다. (공시·가격 탭은 정상 동작)")
        else:
            st.info("📭 재무 데이터가 빌드되지 않았습니다. `python scripts/build_fundamentals.py --variant sample` 실행 후 다시 시도해 주세요.")
        return

    # Spec-3 보강: yfinance 펀더멘털을 단일 진실원으로 사용 — 발행주식수 누락 버그 해결
    from src.utils.price_provider import get_fundamentals

    yf_fund = get_fundamentals(str(ticker), market)

    if market == "KR":
        bs_df = fin.get("bs", pd.DataFrame())
        is_df = fin.get("is", pd.DataFrame())
        _render_kr_financials(ticker, bs_df, is_df, current_price, yf_fund)
    elif market == "US":
        income = fin.get("income", pd.DataFrame())
        balance = fin.get("balance", pd.DataFrame())
        _render_us_financials(income, balance, yf_fund)


def _render_kr_financials(
    ticker: str,
    bs_df: pd.DataFrame,
    is_df: pd.DataFrame,
    current_price: Optional[float],
    yf_fund: Optional[dict] = None,
) -> None:
    """KR 재무 렌더 — 네이버 실시간 지표(PER/PBR) + DART 3개년 추세.

    핵심 지표 우선순위:
      1. 네이버 금융 모바일 API (per/pbr/eps/bps — 실시간 시세 반영)
      2. DART finstate + 발행주식수 로 계산 (fallback)
    """
    from src.utils import naver_finance as nf

    snap = nf.get_snapshot(ticker) or {}

    # 발행주식수 fallback (네이버 PER/PBR 가 우선이라 보통 미사용)
    shares = (yf_fund or {}).get("shares_outstanding") if yf_fund else None
    if not shares:
        shares = _extract_shares_outstanding(bs_df)
    metrics = compute_fundamental_metrics(
        bs_df, is_df, current_price=current_price, shares_outstanding=shares,
    )

    # 네이버 지표 우선, 없으면 DART 계산값
    per = snap.get("per") if snap.get("per") is not None else metrics["per"]
    pbr = snap.get("pbr") if snap.get("pbr") is not None else metrics["pbr"]

    st.subheader("📊 핵심 지표")
    cols = st.columns(4)
    cols[0].metric("PER", _fmt_metric(per, "배"), help="주가수익비율 — 네이버 금융 실시간 기준")
    cols[1].metric("PBR", _fmt_metric(pbr, "배"), help="주가순자산비율")
    cols[2].metric("ROE", _fmt_metric(metrics["roe"], "%"), help="자기자본이익률 (DART 재무제표)")
    cols[3].metric("부채비율", _fmt_metric(metrics["debt_ratio"], "%"))

    # 보조 지표 (네이버) — EPS/BPS/배당수익률/목표주가
    sub = st.columns(4)
    sub[0].metric("EPS", _fmt_won(snap.get("eps")) if snap.get("eps") else "N/A")
    sub[1].metric("BPS", _fmt_won(snap.get("bps")) if snap.get("bps") else "N/A")
    dy = snap.get("dividend_yield")
    sub[2].metric("배당수익률", f"{dy:.2f}%" if isinstance(dy, (int, float)) else "N/A")
    tgt = snap.get("consensus_target")
    sub[3].metric(
        "목표주가(컨센서스)",
        _fmt_won(tgt) if tgt else "N/A",
        help="증권사 목표주가 평균",
    )

    if per is None and pbr is None:
        st.caption("ℹ️ PER/PBR 데이터를 불러올 수 없습니다 — ROE/부채비율은 정상.")
    else:
        st.caption("📌 PER·PBR·EPS·BPS·목표주가는 네이버 금융 실시간 데이터 기준입니다.")

    st.divider()

    # 재무상태표 요약 (자산/부채/자본)
    if not bs_df.empty and "account_nm" in bs_df.columns:
        total_assets = _account_amount(bs_df, "자산총계")
        total_liab = _account_amount(bs_df, "부채총계")
        total_equity = _account_amount(bs_df, "자본총계")
        st.subheader("💼 재무상태표 요약")
        cols = st.columns(3)
        cols[0].metric("자산총계", _fmt_won(total_assets))
        cols[1].metric("부채총계", _fmt_won(total_liab))
        cols[2].metric("자본총계", _fmt_won(total_equity))
        # 자산 = 부채 + 자본 구성 비율 막대 (가로 스택)
        if total_assets and total_liab is not None and total_equity is not None:
            _render_capital_structure(total_liab, total_equity)

    # 손익 3개년 추세 (매출/영업이익/당기순이익 라인)
    if not is_df.empty and "account_nm" in is_df.columns:
        st.subheader("📈 손익 추세 (최근 3개년)")
        _render_income_trend(is_df)
        record("viz/chart-selection", "stock_detail: 손익 3개년 추세")


def _render_capital_structure(total_liab: float, total_equity: float) -> None:
    """부채/자본 구성 가로 스택 막대 — 재무 건전성 한눈에."""
    import plotly.graph_objects as go

    total = total_liab + total_equity
    if total <= 0:
        return
    fig = go.Figure()
    fig.add_trace(go.Bar(
        y=["자본 구성"], x=[total_equity], orientation="h", name="자본",
        marker_color="#22C55E",
        text=f"자본 {total_equity / total * 100:.0f}%", textposition="inside",
    ))
    fig.add_trace(go.Bar(
        y=["자본 구성"], x=[total_liab], orientation="h", name="부채",
        marker_color="#F59E0B",
        text=f"부채 {total_liab / total * 100:.0f}%", textposition="inside",
    ))
    fig.update_layout(
        barmode="stack", height=130, margin=dict(l=10, r=10, t=10, b=10),
        showlegend=True, legend=dict(orientation="h", y=1.3),
        xaxis=dict(showticklabels=False),
    )
    st.plotly_chart(fig, use_container_width=True)


def _render_income_trend(is_df: pd.DataFrame) -> None:
    """매출액·영업이익·당기순이익 3개년 추세 라인 차트."""
    import plotly.graph_objects as go

    items = [("매출액", "#3865ff"), ("영업이익", "#22C55E"), ("당기순이익", "#F59E0B")]
    periods = _period_labels(is_df)
    if not periods:
        # 라벨 추출 실패 시 단년 막대로 폴백
        chart_df = pd.DataFrame({
            "항목": [n for n, _ in items],
            "금액": [_account_amount(is_df, n) or 0 for n, _ in items],
        })
        st.bar_chart(chart_df, x="항목", y="금액", height=240)
        return

    fig = go.Figure()
    has_data = False
    for name, color in items:
        series = _account_series_3y(is_df, name)
        if series and any(v is not None for v in series):
            ydata = [v / 1_0000_0000 if v is not None else None for v in series]  # 억원
            fig.add_trace(go.Scatter(
                x=periods, y=ydata, mode="lines+markers", name=name,
                line=dict(color=color, width=2.5),
            ))
            has_data = True
    if not has_data:
        st.caption("손익 추세 데이터가 없습니다.")
        return
    fig.update_layout(
        height=300, margin=dict(l=10, r=10, t=20, b=10),
        yaxis_title="억원", legend=dict(orientation="h", y=1.12),
    )
    st.plotly_chart(fig, use_container_width=True)
    st.caption("출처: DART 재무제표 (연결 기준)")


def _render_us_financials(
    income: pd.DataFrame,
    balance: pd.DataFrame,
    yf_fund: Optional[dict] = None,
) -> None:
    """US yfinance 기반 재무 렌더 (ETF는 빈 응답)."""
    # Spec-3 보강: yfinance info 의 핵심 지표 4종을 상단에 metric 카드로 표시
    if yf_fund:
        st.subheader("📊 핵심 지표")
        cols = st.columns(4)
        trailing_pe = yf_fund.get("trailing_pe") or yf_fund.get("forward_pe")
        roe = yf_fund.get("return_on_equity")
        div_yield = yf_fund.get("dividend_yield")
        debt_eq = yf_fund.get("debt_to_equity")
        cols[0].metric("PER", _fmt_metric(trailing_pe, "배") if trailing_pe else "N/A")
        # yfinance ROE 는 비율(0.18 = 18%)
        cols[1].metric(
            "ROE",
            f"{roe * 100:.2f}%" if isinstance(roe, (int, float)) else "N/A",
        )
        cols[2].metric(
            "배당수익률",
            f"{div_yield:.2f}%" if isinstance(div_yield, (int, float)) else "N/A",
        )
        cols[3].metric(
            "부채/자본",
            f"{debt_eq:.2f}" if isinstance(debt_eq, (int, float)) else "N/A",
        )
        st.divider()

    if income.empty and balance.empty:
        if not yf_fund:
            st.info("📭 ETF 또는 펀더멘털 미공시 종목입니다.")
        return
    st.subheader("📈 손익 (income)")
    st.dataframe(income.head(15), use_container_width=True)
    st.subheader("💼 재무상태표 (balance)")
    st.dataframe(balance.head(15), use_container_width=True)


# ─── 공시 탭 ────────────────────────────────────────────────────────


def render_disclosures_tab(ticker: str, market: str) -> None:
    """공시(KR) / 뉴스(US) 탭."""
    df = load_disclosures(ticker, market)
    if df.empty:
        if market == "US":
            st.info("📭 뉴스 데이터가 비어있습니다.")
        else:
            st.info("📭 공시 데이터가 빌드되지 않았습니다.")
        return

    if market == "KR":
        _render_kr_disclosures(df)
    else:
        _render_us_news(df)


def _render_kr_disclosures(df: pd.DataFrame) -> None:
    """KR 공시 타임라인 + 종류 필터 + 이상 패턴 마커."""
    if "rcept_dt" in df.columns:
        df = df.sort_values("rcept_dt", ascending=False).reset_index(drop=True)

    # 이상 패턴 감지는 전체 1년치 데이터 대상 (한 줄 진단과 일관성)
    anomalies = detect_disclosure_anomaly(df)
    # 타임라인 표시만 최근 50건으로 제한 (UI 부담 감소)
    df = df.head(50)
    if anomalies:
        for a in anomalies:
            fn = SEVERITY_TO_FN.get(a["severity"], st.info)
            label = ANOMALY_LABELS.get(a["type"], a["type"])
            date = a.get("date", "")
            date_fmt = (
                f"{date[:4]}.{date[4:6]}.{date[6:8]}" if len(date) == 8 else date
            )
            rcept = a.get("rcept_no", "")
            link = (
                f" · [DART 원문 →](https://dart.fss.or.kr/dsaf001/main.do?rcpNo={rcept})"
                if rcept and rcept not in {"nan", "None", ""} else ""
            )
            fn(f"**{label}** ({date_fmt}) — {a['message']}{link}")

    # 종류 필터
    kinds = list(DISCLOSURE_KINDS.keys())
    selected = st.multiselect("공시 종류 필터", kinds, default=kinds)
    work = _filter_by_kind(df, selected)

    if work.empty:
        st.caption("선택한 종류의 공시가 없습니다.")
        return

    # 타임라인 표시 — rcept_no 로 DART 정식 원문 링크 생성 (신뢰도 확보)
    work = work.copy()
    if "rcept_no" in work.columns:
        work["원문"] = work["rcept_no"].apply(
            lambda r: f"https://dart.fss.or.kr/dsaf001/main.do?rcpNo={str(r).strip()}"
            if r is not None and str(r).strip() not in {"", "nan", "None"} else None
        )
    show_cols = [c for c in ["rcept_dt", "report_nm", "flr_nm", "원문"] if c in work.columns]
    rename = {"rcept_dt": "공시일", "report_nm": "보고서명", "flr_nm": "제출인"}
    table = work[show_cols].rename(columns=rename)
    col_config = None
    if "원문" in table.columns:
        col_config = {"원문": st.column_config.LinkColumn("원문", display_text="📄 DART")}
    st.dataframe(
        table, use_container_width=True, hide_index=True, height=420,
        column_config=col_config,
    )
    st.caption(
        f"최근 {len(work)}건 표시 — 이상 패턴 {len(anomalies)}건 감지 · "
        "원문 링크는 금융감독원 전자공시(DART) 정식 페이지로 연결됩니다."
    )


def _render_us_news(df: pd.DataFrame) -> None:
    """US 뉴스 타임라인."""
    show_cols = [c for c in ["date", "title", "summary", "link"] if c in df.columns]
    rename = {"date": "발행일", "title": "제목", "summary": "요약", "link": "원문"}
    table = df[show_cols].rename(columns=rename)
    st.dataframe(
        table,
        use_container_width=True,
        hide_index=True,
        height=420,
        column_config={
            "원문": st.column_config.LinkColumn("원문"),
        } if "원문" in table.columns else None,
    )
    st.caption(f"최근 뉴스 {len(df)}건")


def _filter_by_kind(df: pd.DataFrame, selected: list[str]) -> pd.DataFrame:
    """report_nm 키워드 기반 종류 필터."""
    if "report_nm" not in df.columns or not selected:
        return df
    titles = df["report_nm"].astype(str)
    if "기타" in selected and len(selected) == len(DISCLOSURE_KINDS):
        return df
    mask = pd.Series(False, index=df.index)
    matched = pd.Series(False, index=df.index)
    for kind, keywords in DISCLOSURE_KINDS.items():
        if kind == "기타":
            continue
        if kind in selected:
            for kw in keywords:
                m = titles.str.contains(kw, na=False)
                mask |= m
                matched |= m
        else:
            for kw in keywords:
                matched |= titles.str.contains(kw, na=False)
    if "기타" in selected:
        mask |= ~matched
    return df[mask]


# ─── 가격 탭 ────────────────────────────────────────────────────────


def render_price_tab(ticker: str, market: str) -> None:
    """가격 탭 — 6개월 OHLCV + 거래량 + 60일 이동평균."""
    period_label = st.radio(
        "기간",
        ["1M", "3M", "6M", "1Y"],
        index=2,
        horizontal=True,
        label_visibility="collapsed",
        key=f"price_period_{ticker}",
    )
    days = {"1M": 30, "3M": 90, "6M": 180, "1Y": 365}[period_label]
    ohlcv = _fetch_ohlcv(ticker, market, days)
    if ohlcv is None or ohlcv.empty:
        st.info("📭 가격 데이터를 불러올 수 없습니다.")
        return

    _render_candlestick(ohlcv, ticker)
    record("viz/chart-selection", f"stock_detail: 가격 캔들 {period_label}")
    record("viz/chart-style", "stock_detail: 양봉/음봉 한국식")

    # 수익률 / MDD 요약
    closes = ohlcv["close"].astype(float)
    period_ret = (closes.iloc[-1] / closes.iloc[0] - 1) * 100 if closes.iloc[0] else 0.0
    running_max = closes.cummax()
    drawdown = ((closes - running_max) / running_max * 100).min()
    cols = st.columns(2)
    cols[0].metric(f"{period_label} 수익률", f"{period_ret:+.2f}%")
    cols[1].metric(f"{period_label} 최대 낙폭", f"{drawdown:.2f}%")


def _fetch_ohlcv(ticker: str, market: str, days: int) -> Optional[pd.DataFrame]:
    """OHLCV wrapper — Spec-3 보강 후 price_provider 캐시 공유.

    종목상세 가격 탭과 메인 테이블 현재가가 동일 1년+여유분 캐시(_OHLCV_CACHE,
    5분 TTL) 를 공유한다. 사이드바 "🔄 시세 새로고침" 한 번에 둘 다 무효화.
    """
    from src.utils.price_provider import get_ohlcv

    return get_ohlcv(str(ticker), market, days=days)


def _render_candlestick(ohlcv: pd.DataFrame, ticker: str) -> None:
    """Plotly candlestick + 60일 MA + 거래량."""
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    ma60 = ohlcv["close"].rolling(60, min_periods=1).mean()
    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.03,
        row_heights=[0.7, 0.3],
    )
    fig.add_trace(
        go.Candlestick(
            x=ohlcv["date"], open=ohlcv["open"], high=ohlcv["high"],
            low=ohlcv["low"], close=ohlcv["close"], name="가격",
            increasing_line_color="#d24f45",  # 한국식: 양봉=빨강
            decreasing_line_color="#3865ff",  # 음봉=파랑
        ),
        row=1, col=1,
    )
    fig.add_trace(
        go.Scatter(x=ohlcv["date"], y=ma60, name="60일 이동평균", line=dict(color="#888", width=1)),
        row=1, col=1,
    )
    fig.add_trace(
        go.Bar(x=ohlcv["date"], y=ohlcv["volume"], name="거래량", marker_color="#bbb"),
        row=2, col=1,
    )
    fig.update_layout(
        height=460, margin=dict(l=10, r=10, t=10, b=10),
        xaxis_rangeslider_visible=False, showlegend=True,
        legend=dict(orientation="h", y=1.05),
    )
    st.plotly_chart(fig, use_container_width=True)


# ─── 한 줄 진단 ───────────────────────────────────────────────────


def render_summary_card(ticker: str, market: str, current_price: Optional[float]) -> None:
    """한 줄 진단 — 펀더멘털 + 공시 + 가격 종합."""
    record("report/section-specs", "stock_detail: 한 줄 진단")

    # 펀더멘털 — KR 은 네이버 실시간 PER 우선
    fin = load_financials(ticker, market)
    per_label = "PER 정보 없음"
    if market == "KR":
        from src.utils import naver_finance as nf

        snap = nf.get_snapshot(ticker) or {}
        if snap.get("per") is not None:
            per_label = f"PER {snap['per']:.1f}"
        elif fin:
            shares = _extract_shares_outstanding(fin.get("bs", pd.DataFrame()))
            m = compute_fundamental_metrics(
                fin.get("bs", pd.DataFrame()),
                fin.get("is", pd.DataFrame()),
                current_price=current_price,
                shares_outstanding=shares,
            )
            if m["per"] is not None:
                per_label = f"PER {m['per']:.1f}"
            elif m["roe"] is not None:
                per_label = f"ROE {m['roe']:.1f}%"

    # 공시 이상
    disc = load_disclosures(ticker, market)
    anomalies = detect_disclosure_anomaly(disc) if market == "KR" else []
    if anomalies:
        worst = max(anomalies, key=lambda a: {"high": 2, "medium": 1, "low": 0}.get(a["severity"], 0))
        disc_label = f"⚠️ {worst['message']}"
        severity = worst["severity"]
    elif market == "KR" and not disc.empty:
        disc_label = f"최근 공시 {len(disc)}건 (특이 없음)"
        severity = "low"
    elif market == "US" and not disc.empty:
        disc_label = f"최근 뉴스 {len(disc)}건"
        severity = "low"
    else:
        disc_label = "공시·뉴스 정보 없음"
        severity = "low"

    # 가격
    ohlcv = _fetch_ohlcv(ticker, market, 180)
    price_label = "가격 추이 없음"
    if ohlcv is not None and not ohlcv.empty:
        first, last = float(ohlcv["close"].iloc[0]), float(ohlcv["close"].iloc[-1])
        if first:
            ret = (last / first - 1) * 100
            price_label = f"6개월 {ret:+.1f}%"

    message = f"**{per_label}** / {disc_label} / {price_label}"
    SEVERITY_TO_FN.get(severity, st.info)(message)


# ─── 메인 엔트리 ──────────────────────────────────────────────────


def render(ticker: str, market: str, name: str, current_price: Optional[float] = None) -> None:
    """4탭 메인 렌더."""
    record("report/report-flow", "stock_detail: 4탭 진입")

    st.subheader(f"📋 {name} ({ticker}) — {market}")
    if current_price:
        st.caption(f"현재가: {current_price:,.0f} {'원' if market == 'KR' else 'USD'}")

    tabs = st.tabs(["📊 재무", "📰 공시·뉴스", "📈 가격", "✨ 한 줄 진단"])
    with tabs[0]:
        render_financials_tab(ticker, market, current_price)
    with tabs[1]:
        render_disclosures_tab(ticker, market)
    with tabs[2]:
        render_price_tab(ticker, market)
    with tabs[3]:
        render_summary_card(ticker, market, current_price)


# ─── 유틸 ─────────────────────────────────────────────────────────


def _account_amount(df: pd.DataFrame, name: str) -> Optional[float]:
    """KR finstate account_nm 매칭 → thstrm_amount float."""
    try:
        if df is None or df.empty or "account_nm" not in df.columns:
            return None
        row = df[df["account_nm"].astype(str).str.strip() == name]
        if row.empty:
            row = df[df["account_nm"].astype(str).str.contains(name, na=False)]
        if row.empty:
            return None
        raw = str(row.iloc[0].get("thstrm_amount", "")).replace(",", "")
        if not raw or raw in {"nan", "None", "-"}:
            return None
        return float(raw)
    except Exception:
        return None


def _period_labels(df: pd.DataFrame) -> list[str]:
    """3개년 기간 라벨 추출 (전전기 → 전기 → 당기 순)."""
    try:
        if df is None or df.empty:
            return []
        row = df.iloc[0]
        labels = []
        for col in ("bfefrmtrm_nm", "frmtrm_nm", "thstrm_nm"):
            val = str(row.get(col, "")).strip()
            labels.append(val if val and val not in {"nan", "None"} else "")
        # 라벨이 비어있으면 연도(dt)로 대체 시도
        if not all(labels):
            dts = []
            for col in ("bfefrmtrm_dt", "frmtrm_dt", "thstrm_dt"):
                d = str(row.get(col, ""))
                dts.append(d[:4] if len(d) >= 4 else "")
            if all(dts):
                return dts
        return labels if all(labels) else []
    except Exception:
        return []


def _account_series_3y(df: pd.DataFrame, name: str) -> list[Optional[float]]:
    """account_nm 매칭 → [전전기, 전기, 당기] 금액 리스트."""
    try:
        if df is None or df.empty or "account_nm" not in df.columns:
            return []
        rows = df[df["account_nm"].astype(str).str.contains(name, na=False)]
        if rows.empty:
            return []
        row = rows.iloc[0]
        out = []
        for col in ("bfefrmtrm_amount", "frmtrm_amount", "thstrm_amount"):
            raw = str(row.get(col, "")).replace(",", "")
            if not raw or raw in {"nan", "None", "-"}:
                out.append(None)
            else:
                try:
                    out.append(float(raw))
                except ValueError:
                    out.append(None)
        return out
    except Exception:
        return []


def _extract_shares_outstanding(bs_df: pd.DataFrame) -> Optional[float]:
    """BS 또는 metadata 에서 발행주식수 추출 시도. 없으면 None."""
    if bs_df is None or bs_df.empty:
        return None
    for col in ("stock_total_qy", "발행주식수"):
        if col in bs_df.columns:
            try:
                val = pd.to_numeric(bs_df[col], errors="coerce").dropna().iloc[0]
                if val > 0:
                    return float(val)
            except Exception:
                continue
    return None


def _fmt_metric(value: Optional[float], suffix: str) -> str:
    if value is None:
        return "N/A"
    return f"{value:,.2f}{suffix}"


def _fmt_won(value: Optional[float]) -> str:
    if value is None:
        return "N/A"
    if abs(value) >= 1_000_000_000_000:
        return f"{value / 1_000_000_000_000:,.2f}조원"
    if abs(value) >= 100_000_000:
        return f"{value / 100_000_000:,.0f}억원"
    return f"{value:,.0f}원"
