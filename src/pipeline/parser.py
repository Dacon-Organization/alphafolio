"""투자 데이터 파서 (M2 풀 구현).

Spec:
- skills/parsing/file-detection.md
- skills/parsing/column-mapping.md
- skills/parsing/normalization.md
- skills/parsing/broker-presets.md
- skills/parsing/data-integrity-check.md

Spec-1 Task 7: parse_uploaded 가 ParseResult 를 반환하도록 변경.
matched_preset / matched_columns / warnings 메타를 호출자에 노출.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO, Optional, Union

import chardet
import pandas as pd

from src.pipeline.skills_trace import uses_skill
from src.skills_loader import load_all_skills

ROOT = Path(__file__).resolve().parent.parent.parent
_SKILLS: dict | None = None


def _skills() -> dict:
    global _SKILLS
    if _SKILLS is None:
        _SKILLS = load_all_skills(ROOT / "skills")
    return _SKILLS


def _detect_encoding(raw: bytes) -> str:
    guess = chardet.detect(raw[:8192])
    return guess.get("encoding") or "utf-8"


def _read_any(file: Union[IO[bytes], str, Path], filename: str) -> pd.DataFrame:
    if hasattr(file, "read"):
        raw = file.read()
        if hasattr(file, "seek"):
            file.seek(0)
    else:
        raw = Path(file).read_bytes()

    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(raw))

    enc = _detect_encoding(raw)
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    text = raw.decode(enc, errors="replace")
    lines = [ln for ln in text.splitlines() if not ln.startswith("#")]
    sep = "\t" if name.endswith(".tsv") else ","
    # 증권사 export 상단 계좌정보 등 프리앰블 행 자동 스킵 — 헤더 행 탐지
    lines = _skip_to_header(lines, sep)
    return pd.read_csv(io.StringIO("\n".join(lines)), sep=sep, dtype=str, keep_default_na=False)


# 헤더 탐지에 쓰는 표준 컬럼 신호 키워드 (동의어 일부)
_HEADER_SIGNALS = {
    "ticker", "종목코드", "종목번호", "코드", "symbol",
    "name", "종목명", "종목",
    "quantity", "수량", "보유수량", "잔고수량", "보유주수", "잔고", "qty", "shares",
    "avg_price", "매수가", "평균단가", "평단가", "매입가", "평균매입가", "매수평균가",
    "trade_date", "거래일", "side", "매매구분",
}


def _skip_to_header(lines: list[str], sep: str) -> list[str]:
    """상단 프리앰블(계좌정보 등)을 건너뛰고 실제 헤더 행부터 반환.

    첫 5행 중 셀 값이 표준 컬럼 신호(_HEADER_SIGNALS)와 2개 이상 일치하는
    첫 행을 헤더로 본다. 못 찾으면 원본 그대로 반환(0행이 헤더).
    """
    for idx, line in enumerate(lines[:5]):
        cells = [c.strip().strip('"').lower() for c in line.split(sep)]
        hits = sum(1 for c in cells if c in _HEADER_SIGNALS)
        if hits >= 2:
            return lines[idx:]
    return lines


@uses_skill("parsing/broker-presets")
def _detect_broker(df: pd.DataFrame) -> Optional[str]:
    """broker-presets.md 의 column_map value 매칭으로 broker 식별.

    각 broker preset 의 column_map(예: {ticker: '종목번호', ...}) value 를
    시그니처로 보고, 가장 많이 일치하는 broker 를 선택한다.
    동률 시 처음 일치한 broker. 일치 0 이면 None.
    """
    parsing_skill = _skills().get("parsing", {}).get("broker-presets", {})
    # broker-presets.md 의 yaml top-level 키 호환: 'broker_presets' 또는 'presets'
    presets = parsing_skill.get("broker_presets") or parsing_skill.get("presets") or {}

    cols = set(df.columns)
    best_broker: Optional[str] = None
    best_score = 0
    # 알려진 broker 프리셋 5종만 (auto_detection 등 메타 키 제외)
    known = {"kiwoom", "mirae_asset", "samsung", "toss", "korea_investment"}
    for broker, cfg in presets.items():
        if broker not in known or not isinstance(cfg, dict):
            continue
        cmap = cfg.get("column_map", {}) or {}
        sig = {v for v in cmap.values() if isinstance(v, str)}
        if not sig:
            continue
        score = len(sig & cols)
        # 최소 3개 컬럼 일치 + 최고 점수일 때만 채택
        if score >= 3 and score > best_score:
            best_broker = broker
            best_score = score
    return best_broker


@dataclass
class ParseResult:
    """parse_uploaded 의 메타 동봉 결과.

    - df: 표준 스키마 DataFrame
    - matched_preset: 자동 인식된 broker key (kiwoom 등) 또는 None
    - matched_columns: 동의어 매핑된 (원본 → 표준) 변경 사항만
    - warnings: 파싱 중 누적된 경고 메시지 (UX 표시용)
    """

    df: pd.DataFrame
    matched_preset: Optional[str] = None
    matched_columns: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def __len__(self) -> int:  # 후방 호환 헬퍼
        return len(self.df)


def _build_synonym_map() -> dict[str, list[str]]:
    """skills/parsing/column-mapping.md 의 synonyms 키 추출."""
    cm = _skills().get("parsing", {}).get("column-mapping", {})
    syn = cm.get("synonyms", {}) or {}
    out: dict[str, list[str]] = {}
    for std, value in syn.items():
        if isinstance(value, list):
            out[std] = list(value)
        elif isinstance(value, dict):
            out[std] = list(value.get("aliases", []))
    # M1 디폴트 보강
    defaults = {
        "ticker": ["ticker", "종목코드", "종목번호", "코드", "Symbol", "symbol"],
        "name": ["name", "종목명", "Name", "stock_name"],
        "quantity": ["quantity", "수량", "보유수량", "주식수", "Qty", "shares"],
        "avg_price": ["avg_price", "매수가", "평균단가", "평단가", "매입가", "Avg Price"],
        "current_price": ["current_price", "현재가", "종가", "Last Price", "close"],
        "currency": ["currency", "통화"],
        "market": ["market", "시장"],
        "sector": ["sector", "섹터", "업종"],
    }
    for k, v in defaults.items():
        out.setdefault(k, [])
        for cand in v:
            if cand not in out[k]:
                out[k].append(cand)
    return out


def _broker_column_map(broker: str) -> dict[str, str]:
    """broker key → {표준: 원본헤더} 매핑 dict. 미존재 시 빈 dict."""
    parsing_skill = _skills().get("parsing", {}).get("broker-presets", {})
    presets = parsing_skill.get("broker_presets") or parsing_skill.get("presets") or {}
    cfg = presets.get(broker) or {}
    cmap = cfg.get("column_map") or {}
    return {std: orig for std, orig in cmap.items() if isinstance(orig, str)}


def _map_columns(
    df: pd.DataFrame,
    preset_cmap: Optional[dict[str, str]] = None,
) -> pd.DataFrame:
    """컬럼을 표준명으로 rename.

    1) preset_cmap (broker 인식 결과) 우선 — 정확한 매칭
    2) 동의어 사전(_build_synonym_map) 폴백 — 일반 케이스
    """
    rename: dict[str, str] = {}

    # 1) broker preset 우선
    if preset_cmap:
        for std, original in preset_cmap.items():
            if (
                original in df.columns
                and std not in df.columns
                and original not in rename
            ):
                rename[original] = std

    # 2) 동의어 폴백
    syn = _build_synonym_map()
    already_mapped_std = set(rename.values())
    for std, candidates in syn.items():
        if std in already_mapped_std:
            continue
        for col in df.columns:
            if (
                col in candidates
                and col != std
                and col not in rename
                and col not in rename.values()
            ):
                rename[col] = std
                break
    return df.rename(columns=rename)


def _normalize_numbers(df: pd.DataFrame) -> pd.DataFrame:
    """콤마 분리·괄호 음수·통화기호 제거."""
    out = df.copy()
    for col in ("quantity", "avg_price", "current_price", "weight_pct"):
        if col not in out.columns:
            continue
        s = out[col]
        if s.dtype == object or pd.api.types.is_string_dtype(s):
            s = s.astype(str).str.replace(",", "", regex=False)
            s = s.str.replace(r"^\((.*)\)$", r"-\1", regex=True)
            s = s.str.replace(r"[₩$€¥]", "", regex=True).str.strip()
        out[col] = pd.to_numeric(s, errors="coerce")
    if "quantity" in out.columns:
        # 멀티자산: 코인 등은 소수 수량(0.15 BTC)이 정상. 모두 정수일 때만 Int64,
        # 소수가 섞이면 Float64 로 보존한다(정수 캐스팅 강제 시 TypeError 방지).
        q = out["quantity"]
        nonnull = q.dropna()
        is_whole = bool((nonnull == nonnull.round()).all()) if len(nonnull) else True
        out["quantity"] = q.astype("Int64") if is_whole else q.astype("Float64")
    return out


def _derive_market(df: pd.DataFrame) -> pd.DataFrame:
    if "market" in df.columns and df["market"].notna().any() and (df["market"] != "").any():
        return df
    out = df.copy()

    def infer(t: str) -> str:
        if pd.isna(t):
            return "OTHER"
        t = str(t).strip()
        if re.fullmatch(r"\d{6}", t):
            return "KR"
        if re.fullmatch(r"[A-Z]{1,5}", t):
            return "US"
        return "OTHER"

    out["market"] = out["ticker"].apply(infer) if "ticker" in out.columns else "OTHER"
    return out


def _derive_currency(df: pd.DataFrame) -> pd.DataFrame:
    if "currency" in df.columns and df["currency"].notna().any() and (df["currency"] != "").any():
        return df
    out = df.copy()
    out["currency"] = out["market"].map({"KR": "KRW", "US": "USD"}).fillna("OTHER")
    return out


@uses_skill(
    "parsing/file-detection",
    "parsing/column-mapping",
    "parsing/normalization",
    "parsing/data-integrity-check",
    context_fn=lambda file, filename="": f"parse_uploaded({filename or 'uploaded'})",
)
def parse_uploaded(
    file: Union[IO[bytes], str, Path],
    filename: str = "",
) -> ParseResult:
    """업로드 파일 → ParseResult (DataFrame + 메타).

    Pipeline:
        read → detect_broker → map_columns → normalize → derive_market/currency

    호출자는 `result.df` 로 DataFrame 에 접근. matched_preset/matched_columns 는
    UI(preset_indicator) 표시용.
    """
    df = _read_any(file, filename)
    original_cols = list(df.columns)

    preset = _detect_broker(df)
    preset_cmap = _broker_column_map(preset) if preset else None

    df = _map_columns(df, preset_cmap=preset_cmap)
    df = _normalize_numbers(df)
    df = _derive_market(df)
    df = _derive_currency(df)
    # ticker 문자열 유지 (leading zero 보존) + 키움식 'A' 접두사 제거
    if "ticker" in df.columns:
        df["ticker"] = df["ticker"].astype(str).str.strip()
        # 'A005930' → '005930' (A + 6자리 숫자 패턴만)
        df["ticker"] = df["ticker"].str.replace(
            r"^[Aa](\d{6})$", r"\1", regex=True
        )

    # matched_columns: 원본→표준 으로 실제 변환된 항목만
    matched_columns: dict[str, str] = {}
    new_cols = list(df.columns)
    for orig, new in zip(original_cols, new_cols):
        if orig != new:
            matched_columns[orig] = new

    warnings: list[str] = []
    if "ticker" not in df.columns:
        warnings.append("ticker 컬럼을 식별하지 못했습니다 — 동의어 사전 확인 필요")

    return ParseResult(
        df=df,
        matched_preset=preset,
        matched_columns=matched_columns,
        warnings=warnings,
    )
