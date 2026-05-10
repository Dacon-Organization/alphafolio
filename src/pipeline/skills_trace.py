"""Skills 활용 계측 엔진 — Spec-2.

@uses_skill 데코레이터, record(), reset(), snapshot() 제공.
session_state 에 누적 (Streamlit 없이도 로컬 list 로 폴백).
"""
from __future__ import annotations

import functools
import inspect
import time
from dataclasses import dataclass, field
from typing import Callable, Optional


@dataclass
class SkillUsage:
    skill_path: str
    domain: str
    called_at: str
    context_summary: str
    timestamp: float
    hit_count: int = 1


# Streamlit 없는 환경(테스트)에서 사용할 로컬 스토리지
_local_usages: list[SkillUsage] = []


def _get_usages() -> list[SkillUsage]:
    """session_state 또는 로컬 list 반환."""
    try:
        import streamlit as st
        if "skill_usages" not in st.session_state:
            st.session_state["skill_usages"] = []
        return st.session_state["skill_usages"]
    except Exception:
        return _local_usages


def _record(skill_path: str, called_at: str, context_summary: str) -> None:
    """내부 누적. 동일 skill_path 는 hit_count 증가."""
    try:
        usages = _get_usages()
        existing = next((u for u in usages if u.skill_path == skill_path), None)
        if existing:
            existing.hit_count += 1
            existing.context_summary = context_summary
        else:
            domain = skill_path.split("/")[0] if "/" in skill_path else skill_path
            usages.append(
                SkillUsage(
                    skill_path=skill_path,
                    domain=domain,
                    called_at=called_at,
                    context_summary=context_summary,
                    timestamp=time.time(),
                )
            )
    except Exception:
        pass  # trace 실패는 원본 로직에 영향 없음


def _get_caller_location() -> str:
    frame = inspect.currentframe()
    try:
        if frame and frame.f_back and frame.f_back.f_back:
            f = frame.f_back.f_back
            return f"{f.f_code.co_filename}:{f.f_lineno}"
    finally:
        del frame
    return "<unknown>"


def uses_skill(*skill_paths: str, context_fn: Optional[Callable] = None):
    """@uses_skill("analysis/basic-metrics") 데코레이터.

    함수 호출 완료 후 skill_paths 를 session_state 에 누적.
    함수가 예외를 던지면 trace 는 기록되지 않음 (원본 예외 그대로 재전파).
    """
    def decorator(func: Callable) -> Callable:
        try:
            src_file = inspect.getfile(func)
            src_line = inspect.getsourcelines(func)[1]
            called_at = f"{src_file}:{src_line}"
        except (TypeError, OSError):
            called_at = f"{func.__module__}.{func.__qualname__}"

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            result = func(*args, **kwargs)
            try:
                if context_fn is not None:
                    try:
                        ctx = str(context_fn(*args, **kwargs))
                    except Exception:
                        ctx = f"{func.__name__}() 호출"
                else:
                    ctx = f"{func.__name__}() 호출"
                for path in skill_paths:
                    _record(path, called_at, ctx)
            except Exception:
                pass
            return result
        return wrapper
    return decorator


def record(skill_path: str, context_summary: str = "") -> None:
    """명시적 skill 사용 기록."""
    caller = _get_caller_location()
    _record(skill_path, caller, context_summary)


def reset() -> None:
    """새 분석 시작 전 초기화."""
    try:
        import streamlit as st
        st.session_state["skill_usages"] = []
    except Exception:
        global _local_usages
        _local_usages = []


def snapshot() -> dict[str, int]:
    """현재 {skill_path: hit_count} dict 반환."""
    try:
        usages = _get_usages()
        return {u.skill_path: u.hit_count for u in usages}
    except Exception:
        return {}
