"""Skills 패널 — SUMMARIES.yaml 로더 + 친화 카드 검증.

UI 렌더 부분(streamlit components)은 e2e 에서 다루므로 여기서는 데이터
로딩 단위만 검증.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.components.skills_panel import _load_summaries, _load_all_meta

SKILLS_ROOT = Path(__file__).resolve().parent.parent / "skills"


def test_summaries_yaml_exists_and_parses():
    """SUMMARIES.yaml 이 존재하고 유효한 yaml 인지 확인."""
    summaries = _load_summaries(str(SKILLS_ROOT / "SUMMARIES.yaml"))
    assert isinstance(summaries, dict)
    assert len(summaries) >= 20, (
        f"SUMMARIES.yaml 항목 부족 ({len(summaries)}개) — 27개 skill 중 다수가 누락"
    )


def test_summaries_keys_match_skill_files():
    """SUMMARIES.yaml 의 key 가 실제 skills/<domain>/<stem>.md 파일과 정합."""
    summaries = _load_summaries(str(SKILLS_ROOT / "SUMMARIES.yaml"))
    all_meta = _load_all_meta(str(SKILLS_ROOT))

    # SUMMARIES.yaml 의 모든 key 가 실제 md 파일 key 에 포함되어야 함
    # (오타·삭제된 skill 항목 검출)
    unknown = set(summaries.keys()) - set(all_meta.keys())
    assert not unknown, f"SUMMARIES.yaml 에 존재하지 않는 skill: {unknown}"


def test_each_summary_has_korean_fields():
    """각 항목이 ko.title / ko.summary / ko.when 3 필드를 모두 채워야 한다."""
    summaries = _load_summaries(str(SKILLS_ROOT / "SUMMARIES.yaml"))
    incomplete: list[str] = []
    for key, entry in summaries.items():
        ko = (entry or {}).get("ko") or {}
        if not (ko.get("title") and ko.get("summary") and ko.get("when")):
            incomplete.append(key)
    assert not incomplete, (
        f"한국어 필드(title/summary/when) 불완전한 skill: {incomplete}"
    )


def test_summary_lengths_are_reasonable():
    """summary 는 너무 짧거나(<20자) 너무 길지(>300자) 않아야 한다 — UX 가독성."""
    summaries = _load_summaries(str(SKILLS_ROOT / "SUMMARIES.yaml"))
    bad: list[tuple[str, int]] = []
    for key, entry in summaries.items():
        summary_text = (entry or {}).get("ko", {}).get("summary", "")
        if not (20 <= len(summary_text) <= 300):
            bad.append((key, len(summary_text)))
    assert not bad, f"summary 길이 부적절: {bad}"


def test_load_summaries_missing_file_returns_empty(tmp_path):
    """존재하지 않는 파일은 빈 dict 반환 (graceful)."""
    result = _load_summaries(str(tmp_path / "nope.yaml"))
    assert result == {}


def test_load_summaries_invalid_yaml_returns_empty(tmp_path):
    """잘못된 yaml 도 graceful 하게 빈 dict."""
    bad = tmp_path / "bad.yaml"
    bad.write_text("key: : invalid:: yaml", encoding="utf-8")
    result = _load_summaries(str(bad))
    assert result == {}
