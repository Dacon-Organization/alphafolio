"""Skills 근거 뱃지 — KPI 카드·인사이트 카드 하단 (Spec-2).

skill_badge(["analysis/basic-metrics"]) 호출 → expander 뱃지 렌더.
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st

_SKILLS_ROOT = Path(__file__).resolve().parent.parent.parent / "skills"


def _read_skill_content(skill_path: str) -> tuple[str, str, str]:
    """(display_name, description, content) 반환. 실패시 fallback."""
    try:
        md_file = _SKILLS_ROOT / f"{skill_path}.md"
        content = md_file.read_text(encoding="utf-8")
        display_name = skill_path.split("/")[-1]
        description = ""
        for line in content.splitlines():
            line = line.strip()
            if line.startswith("# ") and display_name == skill_path.split("/")[-1]:
                display_name = line[2:].strip()
            elif (
                not description
                and line
                and not line.startswith("#")
                and not line.startswith("```")
                and not line.startswith(">")
                and len(line) > 10
            ):
                description = line[:100]
                break
        return display_name, description or "(설명 없음)", content
    except Exception:
        stem = skill_path.split("/")[-1] if "/" in skill_path else skill_path
        return stem, "(설명 없음)", ""


def skill_badge(skill_paths: list[str], prefix: str = "📐") -> None:
    """skill_paths 각각에 대한 expander 뱃지 렌더.

    KPI 카드·인사이트 카드·차트 캡션 아래 호출.
    """
    for path in skill_paths:
        stem = path.split("/")[-1] if "/" in path else path
        display_name, description, content = _read_skill_content(path)
        with st.expander(f"{prefix} {stem}", expanded=False):
            st.caption(f"**{display_name}**")
            if description:
                st.caption(description)
            if content:
                preview = content[:800]
                if len(content) > 800:
                    preview += "\n…"
                st.markdown(preview)
            st.caption(f"파일: `skills/{path}.md`")
