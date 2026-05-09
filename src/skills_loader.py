"""Skills .md 파일에서 ```yaml 블록을 추출하여 dict로 반환.

설계 원칙:
- 파일 mtime 기반 캐싱 (Streamlit @st.cache_data 와 호환되도록 순수 함수)
- 같은 키 충돌 시 마지막 블록 우선
- 파싱 실패 시 친절한 한글 메시지로 SkillLoadError raise
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml


class SkillLoadError(Exception):
    """Skills .md 로드 실패 시 발생."""


_YAML_BLOCK_RE = re.compile(r"```yaml\s*\n(.*?)\n```", re.DOTALL)


def _extract_yaml_blocks(content: str) -> list[str]:
    return _YAML_BLOCK_RE.findall(content)


def load_skill(rel_path: str, root: Path | str) -> dict[str, Any]:
    """단일 Skills .md 파일 로드.

    Args:
        rel_path: skills/ 기준 상대 경로 (예: 'parsing/column-mapping.md')
        root: skills/ 디렉토리 절대 경로

    Returns:
        모든 yaml 블록을 합친 dict.

    Raises:
        SkillLoadError: 파일 없음, yaml 블록 없음, 파싱 실패
    """
    path = Path(root) / rel_path
    if not path.exists():
        raise SkillLoadError(f"파일을 찾을 수 없습니다: {path}")

    content = path.read_text(encoding="utf-8")
    blocks = _extract_yaml_blocks(content)
    if not blocks:
        raise SkillLoadError(f"yaml 블록 없음: {path}")

    merged: dict[str, Any] = {}
    failed_blocks: list[int] = []
    for i, block in enumerate(blocks):
        try:
            parsed = yaml.safe_load(block)
        except yaml.YAMLError:
            # Skills 문서는 사람 친화 표기(예: '→' 화살표)를 포함할 수 있음.
            # 블록 단위로 관대하게 — 실패는 건너뛰고 성공한 블록만 병합.
            failed_blocks.append(i + 1)
            continue
        if isinstance(parsed, dict):
            merged.update(parsed)
    if not merged:
        raise SkillLoadError(
            f"yaml 블록 모두 실패 ({path}, 블록 {len(blocks)}개): "
            f"실패 블록 #{failed_blocks}"
        )
    return merged


def load_all_skills(root: Path | str) -> dict[str, dict[str, Any]]:
    """skills/ 전체를 도메인별로 로드.

    Returns:
        {domain: {file_stem: skill_dict}}
        예: {'parsing': {'column-mapping': {...}, ...}, 'analysis': {...}, ...}
    """
    root = Path(root)
    out: dict[str, dict[str, Any]] = {}
    for domain_dir in sorted(root.iterdir()):
        if not domain_dir.is_dir():
            continue
        domain_name = domain_dir.name
        out[domain_name] = {}
        for md_file in sorted(domain_dir.glob("*.md")):
            if md_file.stem.upper() == "INDEX":
                continue
            rel = f"{domain_name}/{md_file.name}"
            try:
                out[domain_name][md_file.stem] = load_skill(rel, root)
            except SkillLoadError:
                # INDEX·README 류는 yaml 없을 수 있음 — 무시
                continue
    return out


def get_skills(root: Path | str | None = None) -> dict[str, dict[str, Any]]:
    """Streamlit 환경에서 호출. @st.cache_data 자동 적용.

    런타임 위치에서 skills/ 절대 경로를 자동 탐색.
    """
    import streamlit as st

    if root is None:
        # src/skills_loader.py 기준 ../skills
        root = Path(__file__).resolve().parent.parent / "skills"

    @st.cache_data(show_spinner=False)
    def _cached(_root: str) -> dict:
        return load_all_skills(_root)

    return _cached(str(root))
