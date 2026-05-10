"""components — Streamlit 의존 컴포넌트의 import/구조 smoke 테스트.

streamlit context 가 없으므로 실제 렌더는 검증하지 않는다.
대신 (1) 모듈 임포트, (2) 공개 함수·상수 존재, (3) 데이터 구조 invariant 만 검증.
"""
from __future__ import annotations


def test_upload_guide_module_imports():
    from src.components import upload_guide

    assert callable(upload_guide.render_upload_guide)
    assert isinstance(upload_guide.REQUIRED, list)
    assert isinstance(upload_guide.OPTIONAL, list)
    # 필수 3개 (ticker/quantity/avg_price)
    assert {"ticker", "quantity", "avg_price"} == set(upload_guide.REQUIRED)
    # 선택 컬럼이 필수보다 많아야 (가이드 풍부도)
    assert len(upload_guide.OPTIONAL) > len(upload_guide.REQUIRED)
    # broker preset 5종
    assert len(upload_guide.BROKER_PRESETS) == 5


def test_preset_indicator_module_imports():
    from src.components import preset_indicator

    assert callable(preset_indicator.render_preset_card)
    assert isinstance(preset_indicator.PRESET_LABEL, dict)
    # 5사 전부 라벨링
    assert set(preset_indicator.PRESET_LABEL.keys()) == {
        "kiwoom", "mirae_asset", "samsung", "toss", "korea_investment",
    }


def test_preset_indicator_label_format():
    """라벨에 🟢 이모지가 들어가야 (UX 일관성)."""
    from src.components.preset_indicator import PRESET_LABEL

    for broker, label in PRESET_LABEL.items():
        assert "🟢" in label, f"{broker} 라벨 이모지 누락: {label}"
