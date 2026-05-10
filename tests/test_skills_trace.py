"""skills_trace 엔진 유닛 테스트 — Spec-2.

Streamlit session_state 없이 로컬 스토리지로 동작하는지 검증.
"""
from __future__ import annotations

import pytest

from src.pipeline import skills_trace as trace
from src.pipeline.skills_trace import SkillUsage, record, reset, snapshot, uses_skill


@pytest.fixture(autouse=True)
def clean_state():
    """각 테스트 전후 로컬 스토리지 초기화."""
    reset()
    yield
    reset()


# ─── 데코레이터 기본 동작 ───────────────────────────────────────

def test_uses_skill_decorator_records_single():
    """@uses_skill 데코레이터: 함수 1회 호출 → snapshot 에 정확히 1개 누적."""

    @uses_skill("analysis/basic-metrics")
    def dummy_fn(x: int) -> int:
        return x * 2

    dummy_fn(3)
    snap = snapshot()
    assert "analysis/basic-metrics" in snap
    assert snap["analysis/basic-metrics"] == 1


def test_uses_skill_decorator_multiple_skills():
    """@uses_skill 에 여러 path 전달 → 모두 누적."""

    @uses_skill("analysis/portfolio-metrics", "analysis/benchmarks")
    def multi_fn():
        return 42

    multi_fn()
    snap = snapshot()
    assert snap.get("analysis/portfolio-metrics") == 1
    assert snap.get("analysis/benchmarks") == 1


def test_uses_skill_hit_count_accumulates():
    """동일 함수 3회 호출 → hit_count = 3."""

    @uses_skill("viz/chart-selection")
    def chart_fn():
        return "chart"

    chart_fn()
    chart_fn()
    chart_fn()
    snap = snapshot()
    assert snap["viz/chart-selection"] == 3


def test_uses_skill_preserves_return_value():
    """데코레이터가 원본 반환값을 변경하지 않아야 한다."""

    @uses_skill("insight/pattern-rules")
    def add(a, b):
        return a + b

    result = add(2, 3)
    assert result == 5


# ─── record() 명시 호출 ────────────────────────────────────────

def test_record_explicit():
    """record() 3회 호출 → hit_count = 3."""
    record("insight/display-rules", "카드 정렬 테스트")
    record("insight/display-rules", "카드 정렬 테스트2")
    record("insight/display-rules", "카드 정렬 테스트3")
    snap = snapshot()
    assert snap["insight/display-rules"] == 3


def test_record_updates_context_summary():
    """동일 path 재호출 시 context_summary 최신으로 갱신."""
    from src.pipeline.skills_trace import _local_usages, _get_usages

    record("parsing/file-detection", "첫 번째")
    record("parsing/file-detection", "두 번째")

    usages = _get_usages()
    usage = next(u for u in usages if u.skill_path == "parsing/file-detection")
    assert usage.context_summary == "두 번째"
    assert usage.hit_count == 2


# ─── reset() / snapshot() ─────────────────────────────────────

def test_reset_clears_all():
    """reset() 후 snapshot() 은 빈 dict 반환."""
    record("analysis/advanced-metrics", "테스트")
    record("viz/layout", "레이아웃")
    reset()
    assert snapshot() == {}


def test_snapshot_empty_before_any_record():
    """아무 기록 없이 snapshot() → 빈 dict."""
    assert snapshot() == {}


# ─── 미사용 skill 검출 ────────────────────────────────────────

def test_unused_skills_detection():
    """사용 skill 집합과 전체 skill 경로 차집합으로 미사용 감지."""
    all_paths = {
        "analysis/basic-metrics",
        "analysis/portfolio-metrics",
        "analysis/advanced-metrics",
        "viz/chart-selection",
        "insight/pattern-rules",
    }
    record("analysis/basic-metrics", "수익률 계산")
    record("viz/chart-selection", "도넛 차트")

    used = set(snapshot().keys())
    unused = all_paths - used
    assert unused == {"analysis/portfolio-metrics", "analysis/advanced-metrics", "insight/pattern-rules"}


# ─── 에러 내성 ────────────────────────────────────────────────

def test_decorator_exception_does_not_suppress():
    """함수가 예외 던지면 trace 는 미기록, 예외는 재전파."""

    @uses_skill("report/error-handling")
    def broken_fn():
        raise ValueError("의도적 에러")

    with pytest.raises(ValueError, match="의도적 에러"):
        broken_fn()
    # 예외 발생 시 trace 기록 안 됨
    assert "report/error-handling" not in snapshot()


def test_invalid_path_does_not_crash():
    """존재하지 않는 skill_path 기록 시도 → 예외 없이 무시."""
    record("nonexistent/fake-skill", "없는 스킬")
    snap = snapshot()
    assert snap.get("nonexistent/fake-skill") == 1  # 기록은 됨 (path 존재 여부 체크 안 함)
