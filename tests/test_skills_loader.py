"""Skills .md 파일에서 yaml 블록 추출 검증."""
from pathlib import Path
import pytest

from src.skills_loader import load_skill, load_all_skills, SkillLoadError


SKILLS_ROOT = Path(__file__).resolve().parent.parent / "skills"


def test_load_skill_returns_dict_with_yaml_keys():
    result = load_skill("parsing/column-mapping.md", root=SKILLS_ROOT)
    assert isinstance(result, dict)
    # column-mapping.md 의 standard_schema 블록이 로드돼야 함
    assert "standard_schema" in result


def test_load_skill_missing_file_raises():
    with pytest.raises(SkillLoadError, match="파일을 찾을 수 없습니다"):
        load_skill("nonexistent/foo.md", root=SKILLS_ROOT)


def test_load_skill_no_yaml_block_raises(tmp_path):
    md = tmp_path / "empty.md"
    md.write_text("# 제목만 있고 yaml 없음", encoding="utf-8")
    with pytest.raises(SkillLoadError, match="yaml 블록 없음"):
        load_skill("empty.md", root=tmp_path)


def test_load_all_skills_returns_5_domains():
    result = load_all_skills(SKILLS_ROOT)
    assert set(result.keys()) >= {"parsing", "analysis", "viz", "insight", "report"}
    assert len(result["parsing"]) >= 5
    assert len(result["analysis"]) >= 10
