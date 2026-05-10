"""Skills 패널 — 사이드바용 (Spec-2).

사용된 Skills (N/30) 카운트 + 도메인별 progress bar + 파일별 hit 수 목록.
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from src.pipeline.skills_trace import snapshot

_SKILLS_ROOT = Path(__file__).resolve().parent.parent.parent / "skills"
_DOMAINS = ["parsing", "analysis", "viz", "insight", "report"]


@st.cache_data(show_spinner=False)
def _load_all_meta(root: str) -> dict[str, dict]:
    """skills/ 전체 → {domain/stem: {domain, display_name, description, content}} flat dict."""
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


def render_skills_panel() -> None:
    """사이드바 하단 Skills 패널."""
    all_meta = _load_all_meta(str(_SKILLS_ROOT))
    usages = snapshot()
    active = {k: v for k, v in usages.items() if v > 0}
    total = len(all_meta)
    used = len(active)

    if used == 0:
        with st.expander("🧩 Skills (분석 후 표시)", expanded=False):
            st.caption("분석을 실행하면 사용된 Skills가 여기 표시됩니다.")
        return

    with st.expander(f"🧩 사용된 Skills ({used}/{total})", expanded=True):
        # 도메인별 progress bar 표시
        for domain in _DOMAINS:
            d_keys = [k for k in all_meta if k.startswith(f"{domain}/")]
            d_total = len(d_keys)
            d_used = sum(1 for k in d_keys if usages.get(k, 0) > 0)
            if d_total == 0:
                continue
            st.markdown(f"`{domain}` **{d_used}/{d_total}**")
            st.progress(d_used / d_total)

        st.divider()

        # 사용 내림차순 정렬로 스킬 목록 표시
        sorted_keys = sorted(all_meta.keys(), key=lambda k: -usages.get(k, 0))
        for key in sorted_keys:
            meta = all_meta[key]
            hit = usages.get(key, 0)
            if hit > 0:
                with st.expander(f"✅ `{key}` — {hit}회", expanded=False):
                    st.caption(f"**{meta['display_name']}**")
                    st.caption(meta["description"])
                    preview = meta["content"][:600]
                    if len(meta["content"]) > 600:
                        preview += "\n…"
                    st.markdown(preview)
            else:
                st.markdown(
                    f"<span style='color:#666;font-size:0.82em'>⬜ {key}</span>",
                    unsafe_allow_html=True,
                )
