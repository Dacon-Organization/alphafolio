"""Skills 패널 — 사이드바용 (Spec-2 + Spec-3 친화 카드).

Spec-3 보강:
- 카드 안에 친화적 한국어 요약(title / summary / when) 표시 — SUMMARIES.yaml
- 다국어 탭 (🇰🇷 한국어 / 🇺🇸 영어 / 📄 원문) — 구조만 우선, 영/일은 placeholder
- "더 보기" expander 안에 원문 markdown 전체 (잘림 방지)

사용된 Skills (N/27) 카운트 + 도메인별 progress bar + 파일별 hit 수 목록.
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st
import yaml

from src.pipeline.skills_trace import snapshot

_SKILLS_ROOT = Path(__file__).resolve().parent.parent.parent / "skills"
_SUMMARIES_FILE = _SKILLS_ROOT / "SUMMARIES.yaml"
_DOMAINS = ["parsing", "analysis", "viz", "insight", "report"]


@st.cache_data(show_spinner=False)
def _load_summaries(path: str) -> dict[str, dict]:
    """skills/SUMMARIES.yaml 로드. 미존재/파싱 실패 시 빈 dict."""
    p = Path(path)
    if not p.exists():
        return {}
    try:
        return yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}


@st.cache_data(show_spinner=False)
def _load_all_meta(root: str) -> dict[str, dict]:
    """skills/ 전체 → flat dict.

    Returns: {domain/stem: {domain, display_name, description, content}}
    """
    result: dict[str, dict] = {}
    for domain_dir in sorted(Path(root).iterdir()):
        if not domain_dir.is_dir():
            continue
        domain = domain_dir.name
        for md_file in sorted(domain_dir.glob("*.md")):
            if md_file.stem.upper() == "INDEX":
                continue
            path_key = f"{domain}/{md_file.stem}"
            content = ""
            try:
                content = md_file.read_text(encoding="utf-8")
            except Exception:
                pass
            # 첫 번째 # 제목을 display_name으로
            display_name = md_file.stem
            description = "(설명 없음)"
            for line in content.splitlines():
                line = line.strip()
                if line.startswith("# ") and display_name == md_file.stem:
                    display_name = line[2:].strip()
                elif (
                    description == "(설명 없음)"
                    and line
                    and not line.startswith("#")
                    and not line.startswith("```")
                    and not line.startswith(">")
                    and len(line) > 10
                ):
                    description = line[:100]
                    break
            result[path_key] = {
                "domain": domain,
                "display_name": display_name,
                "description": description,
                "content": content,
            }
    return result


def _render_skill_card(
    key: str,
    meta: dict,
    summary: dict | None,
    hit: int,
) -> None:
    """단일 skill expander 내부 렌더.

    Args:
        key: 'domain/stem' 식별자
        meta: _load_all_meta 의 원본 md 메타
        summary: SUMMARIES.yaml 의 해당 항목 (없으면 None)
        hit: 트레이스 히트 수
    """
    # 한국어 친화 헤더 (요약이 있으면 우선 사용, 없으면 md 의 # 제목)
    ko = (summary or {}).get("ko") if summary else None
    title = (ko or {}).get("title") or meta["display_name"]
    st.markdown(f"**{title}**")

    # 다국어 탭 — 한국어 우선, 영어/일본어는 작성 시점에 채워짐
    tab_ko, tab_en, tab_raw = st.tabs(["🇰🇷 한국어", "🇺🇸 EN", "📄 원문"])

    with tab_ko:
        if ko:
            st.markdown(f"**무엇을 하나요?** {ko.get('summary', '(요약 없음)')}")
            when = ko.get("when")
            if when:
                st.caption(f"**언제 실행?** {when}")
        else:
            # SUMMARIES.yaml 에 항목이 없을 때 fallback
            st.caption(meta["description"])
            st.caption("ℹ️ 친화적 한국어 요약 준비 중 — skills/SUMMARIES.yaml 참고.")

    with tab_en:
        en = (summary or {}).get("en") if summary else None
        if en:
            st.markdown(f"**What:** {en.get('summary', '(no summary)')}")
            when = en.get("when")
            if when:
                st.caption(f"**When:** {when}")
        else:
            st.caption("ℹ️ English summary coming soon — see skills/SUMMARIES.yaml.")

    with tab_raw:
        # 원문 markdown 전체 — 잘림 없이 스크롤 가능한 height 컨테이너
        # streamlit text_area 로 감싸면 readonly 스크롤, markdown 으로는 자연 흐름
        full = meta.get("content", "")
        if not full.strip():
            st.caption("(원문 파일 비어있음)")
            return
        # 컨테이너 height 로 잘림 방지 — 너무 크면 사이드바 UX 해침
        with st.container(height=320):
            st.markdown(full)


def render_skills_panel() -> None:
    """사이드바 하단 Skills 패널."""
    all_meta = _load_all_meta(str(_SKILLS_ROOT))
    summaries = _load_summaries(str(_SUMMARIES_FILE))
    usages = snapshot()
    active = {k: v for k, v in usages.items() if v > 0}
    total = len(all_meta)
    used = len(active)

    if used == 0:
        with st.expander("🧩 Skills (분석 후 표시)", expanded=False):
            st.caption("분석을 실행하면 사용된 Skills가 여기 표시됩니다.")
        return

    with st.expander(f"🧩 사용된 Skills ({used}/{total})", expanded=True):
        # 도메인별 progress bar
        for domain in _DOMAINS:
            d_keys = [k for k in all_meta if k.startswith(f"{domain}/")]
            d_total = len(d_keys)
            d_used = sum(1 for k in d_keys if usages.get(k, 0) > 0)
            if d_total == 0:
                continue
            st.markdown(f"`{domain}` **{d_used}/{d_total}**")
            st.progress(d_used / d_total)

        st.divider()

        # 사용된 skill — 친화 카드. 사용 횟수 내림차순.
        sorted_keys = sorted(all_meta.keys(), key=lambda k: -usages.get(k, 0))
        for key in sorted_keys:
            meta = all_meta[key]
            hit = usages.get(key, 0)
            if hit > 0:
                with st.expander(f"✅ `{key}` — {hit}회", expanded=False):
                    _render_skill_card(key, meta, summaries.get(key), hit)
            else:
                st.markdown(
                    f"<span style='color:#666;font-size:0.82em'>⬜ {key}</span>",
                    unsafe_allow_html=True,
                )
