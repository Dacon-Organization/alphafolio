"""🛠️ 관리자 모드 — 세션 데이터 직접 관리 대시보드 (A4).

dashboard.share.html(마스터-디테일 관리 UX)을 참고해, 앱이 보유한
'세션 데이터'를 표에서 직접 조회·추가·수정·삭제하고, 샘플셋 로드·무결성
점검·JSON 스냅샷 백업/복원을 한 곳에서 수행한다.

* 실제 DB 도입 없음 — 모든 상태는 st.session_state(휘발성)에 저장.
* 관리 대상: df(보유), trades(거래), prices_long(시계열), dividends(배당),
  journal_entries(매매일지).
"""
from __future__ import annotations

import io
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import streamlit as st

from src.components.sidebar import render_sidebar
from src.utils.theme import inject_global_css

st.set_page_config(
    page_title="AlphaFolio — 관리자",
    page_icon="🛠️",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_global_css()

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# 관리 대상 세션 키 (DataFrame 형)
_DF_KEYS = {
    "df": "📊 보유 종목",
    "trades": "💱 거래내역",
    "prices_long": "📈 시계열(종가)",
    "dividends": "💰 배당내역",
}


# ─────────────────────────────────────────────────────────────────
# 데이터셋 현황 (마스터)
# ─────────────────────────────────────────────────────────────────

def _dataset_overview() -> None:
    st.subheader("📦 세션 데이터 현황")
    st.caption("현재 메모리에 적재된 데이터셋입니다. 표를 직접 편집하면 모든 페이지에 즉시 반영됩니다.")

    cols = st.columns(len(_DF_KEYS) + 1)
    for i, (key, label) in enumerate(_DF_KEYS.items()):
        obj = st.session_state.get(key)
        n = len(obj) if isinstance(obj, pd.DataFrame) else 0
        cols[i].metric(label, f"{n:,}행" if n else "—")
    n_journal = len(st.session_state.get("journal_entries", []))
    cols[-1].metric("📔 매매일지", f"{n_journal}건" if n_journal else "—")


# ─────────────────────────────────────────────────────────────────
# DataFrame CRUD (디테일)
# ─────────────────────────────────────────────────────────────────

def _edit_dataframe(key: str, label: str) -> None:
    obj = st.session_state.get(key)
    if not isinstance(obj, pd.DataFrame) or obj.empty:
        st.info(f"{label} 데이터가 없습니다. 🏠 홈에서 데이터를 불러오면 여기서 편집할 수 있습니다.")
        return

    st.markdown(f"#### {label} 편집 ({len(obj)}행)")
    st.caption("행 추가/삭제 가능 · 셀 더블클릭으로 수정 · 변경 후 아래 '저장' 클릭")
    edited = st.data_editor(
        obj,
        use_container_width=True,
        num_rows="dynamic",
        key=f"editor_{key}",
        height=420,
    )
    c1, c2, c3 = st.columns([1, 1, 4])
    with c1:
        if st.button("💾 저장", key=f"save_{key}", type="primary", use_container_width=True):
            st.session_state[key] = edited.reset_index(drop=True)
            # 보유 종목 수정 시 재분석 트리거를 위해 파생 캐시 무효화
            if key == "df":
                st.session_state.pop("analysis_mode", None)
            st.success(f"✅ {label} 저장 완료 — {len(edited)}행")
            st.rerun()
    with c2:
        csv = obj.to_csv(index=False, encoding="utf-8-sig")
        st.download_button(
            "📥 CSV", data=csv.encode("utf-8-sig"),
            file_name=f"{key}_{datetime.now():%Y%m%d_%H%M}.csv",
            mime="text/csv", use_container_width=True, key=f"dl_{key}",
        )


# ─────────────────────────────────────────────────────────────────
# 매매일지 CRUD
# ─────────────────────────────────────────────────────────────────

def _edit_journal() -> None:
    entries = st.session_state.get("journal_entries", [])
    st.markdown(f"#### 📔 매매일지 편집 ({len(entries)}건)")
    if not entries:
        st.info("매매일지가 비어 있습니다. 🎬 데모 풀 시나리오를 불러오거나 매매일지 페이지에서 추가하세요.")
        return
    df = pd.DataFrame(entries)
    edited = st.data_editor(
        df, use_container_width=True, num_rows="dynamic",
        key="editor_journal", height=420,
    )
    if st.button("💾 매매일지 저장", type="primary"):
        st.session_state.journal_entries = edited.to_dict("records")
        st.success(f"✅ 매매일지 저장 완료 — {len(edited)}건")
        st.rerun()


# ─────────────────────────────────────────────────────────────────
# 샘플 데이터 관리
# ─────────────────────────────────────────────────────────────────

def _sample_manager() -> None:
    st.subheader("🗂️ 샘플 데이터셋")
    st.caption("data/ 폴더의 샘플 CSV를 미리보고 세션으로 직접 적재합니다.")
    samples = sorted(DATA_DIR.glob("sample_*.csv"))
    if not samples:
        st.warning("data/ 폴더에 sample_*.csv 가 없습니다.")
        return

    rows = []
    for p in samples:
        try:
            n = sum(1 for _ in p.open(encoding="utf-8-sig")) - 1
        except Exception:
            n = 0
        rows.append({"파일": p.name, "행수(추정)": max(n, 0),
                     "크기(KB)": round(p.stat().st_size / 1024, 1)})
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    sel = st.selectbox("미리볼 파일", [p.name for p in samples])
    target = DATA_DIR / sel
    preview = pd.read_csv(target, comment="#")
    st.dataframe(preview.head(20), use_container_width=True, hide_index=True)

    c1, c2 = st.columns(2)
    with c1:
        slot = st.selectbox("적재할 세션 키", list(_DF_KEYS.keys()),
                            help="예: 보유=df, 거래=trades, 시계열=prices_long, 배당=dividends")
    with c2:
        st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        if st.button(f"📥 '{sel}' → session.{slot} 적재", type="primary", use_container_width=True):
            st.session_state[slot] = preview
            if slot == "df":
                st.session_state.filename = sel
                st.session_state.pop("analysis_mode", None)
            st.success(f"✅ {sel} → session_state['{slot}'] 적재 ({len(preview)}행)")
            st.rerun()


# ─────────────────────────────────────────────────────────────────
# 데이터 무결성 점검
# ─────────────────────────────────────────────────────────────────

def _integrity_check() -> None:
    st.subheader("🔍 데이터 무결성 점검")
    df = st.session_state.get("df")
    if not isinstance(df, pd.DataFrame) or df.empty:
        st.info("보유 종목(df) 데이터가 없습니다.")
        return

    issues: list[tuple[str, str]] = []
    required = ["ticker", "quantity", "avg_price"]
    for col in required:
        if col not in df.columns:
            issues.append(("error", f"필수 컬럼 누락: `{col}`"))
    if "ticker" in df.columns:
        dup = df["ticker"].duplicated().sum()
        if dup:
            issues.append(("warning", f"중복 티커 {dup}건 — 보유가 분할 기록됐을 수 있습니다."))
        if df["ticker"].isna().any():
            issues.append(("error", "티커 결측 행 존재"))
    for col in ("quantity", "avg_price"):
        if col in df.columns:
            num = pd.to_numeric(df[col], errors="coerce")
            if (num < 0).any():
                issues.append(("error", f"`{col}` 음수 값 존재"))
            if num.isna().any():
                issues.append(("warning", f"`{col}` 숫자 변환 불가/결측 행 존재"))

    if not issues:
        st.success("✅ 점검 통과 — 발견된 무결성 문제가 없습니다.")
    else:
        for sev, msg in issues:
            (st.error if sev == "error" else st.warning)(msg)

    with st.expander("🧬 session_state 인스펙터", expanded=False):
        snap = {}
        for k, v in st.session_state.items():
            if isinstance(v, pd.DataFrame):
                snap[k] = f"DataFrame({len(v)}×{len(v.columns)})"
            elif isinstance(v, list):
                snap[k] = f"list({len(v)})"
            else:
                snap[k] = type(v).__name__
        st.json(snap)


# ─────────────────────────────────────────────────────────────────
# JSON 스냅샷 백업 / 복원
# ─────────────────────────────────────────────────────────────────

def _snapshot_io() -> None:
    st.subheader("💾 스냅샷 백업 / 복원")
    st.caption("세션 전체(보유·거래·시계열·배당·매매일지)를 JSON 한 파일로 내보내고 복원합니다.")

    # Export
    snap: dict = {"_meta": {"exported_at": datetime.now().isoformat(),
                            "filename": st.session_state.get("filename")}}
    for key in _DF_KEYS:
        obj = st.session_state.get(key)
        if isinstance(obj, pd.DataFrame):
            snap[key] = obj.to_dict("records")
    snap["journal_entries"] = st.session_state.get("journal_entries", [])
    payload = json.dumps(snap, ensure_ascii=False, default=str, indent=2)

    c1, c2 = st.columns(2)
    with c1:
        st.download_button(
            "📤 스냅샷 내보내기 (JSON)", data=payload.encode("utf-8"),
            file_name=f"alphafolio_snapshot_{datetime.now():%Y%m%d_%H%M}.json",
            mime="application/json", use_container_width=True, type="primary",
        )
    with c2:
        up = st.file_uploader("📥 스냅샷 복원", type=["json"], label_visibility="collapsed")
        if up is not None and st.button("♻️ 이 스냅샷으로 복원", use_container_width=True):
            data = json.load(io.TextIOWrapper(up, encoding="utf-8"))
            restored = []
            for key in _DF_KEYS:
                if key in data and data[key]:
                    st.session_state[key] = pd.DataFrame(data[key])
                    restored.append(key)
            if "journal_entries" in data:
                st.session_state.journal_entries = data["journal_entries"]
                restored.append("journal_entries")
            if data.get("_meta", {}).get("filename"):
                st.session_state.filename = data["_meta"]["filename"]
            st.session_state.pop("analysis_mode", None)
            st.success(f"✅ 복원 완료: {', '.join(restored)}")
            st.rerun()


# ─────────────────────────────────────────────────────────────────

def main() -> None:
    actions = render_sidebar(show_filters=False)
    if actions["reset"]:
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

    st.title("🛠️ 관리자 모드")
    st.caption(
        "세션 데이터를 직접 조회·편집·백업하는 관리 콘솔입니다. "
        "여기서의 변경은 모든 분석 페이지에 즉시 반영됩니다. (저장소: 세션 메모리)"
    )
    _dataset_overview()
    st.divider()

    tab_data, tab_journal, tab_sample, tab_check, tab_snap = st.tabs([
        "📊 데이터 편집", "📔 매매일지", "🗂️ 샘플 관리", "🔍 무결성", "💾 스냅샷",
    ])

    with tab_data:
        target = st.radio(
            "편집 대상", list(_DF_KEYS.keys()),
            format_func=lambda k: _DF_KEYS[k], horizontal=True,
        )
        _edit_dataframe(target, _DF_KEYS[target])

    with tab_journal:
        _edit_journal()

    with tab_sample:
        _sample_manager()

    with tab_check:
        _integrity_check()

    with tab_snap:
        _snapshot_io()


if __name__ == "__main__":
    main()
else:
    main()
