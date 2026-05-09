"""투자 데이터 파서 (M2 풀 구현).

Spec:
- skills/parsing/file-detection.md
- skills/parsing/column-mapping.md
- skills/parsing/normalization.md
- skills/parsing/broker-presets.md
- skills/parsing/data-integrity-check.md
"""
from __future__ import annotations

import io
import re
from pathlib import Path
from typing import IO, Union

import chardet
import pandas as pd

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
    return pd.read_csv(io.StringIO("\n".join(lines)), sep=sep, dtype=str, keep_default_na=False)


def _detect_broker(df: pd.DataFrame) -> str | None:
    """skills/parsing/broker-presets.md 의 signature 매칭."""
    presets = _skills().get("parsing", {}).get("broker-presets", {}).get("presets", {})
    cols = set(df.columns)
    for broker, cfg in presets.items():
        sig = set(cfg.get("signature_columns", []))
        if sig and sig <= cols:
            return broker
    return None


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


def _map_columns(df: pd.DataFrame) -> pd.DataFrame:
    syn = _build_synonym_map()
    rename: dict[str, str] = {}
    for std, candidates in syn.items():
        for col in df.columns:
            if col in candidates and col != std and col not in rename.values():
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
        if s.dtype == object:
            s = s.astype(str).str.replace(",", "", regex=False)
            s = s.str.replace(r"^\((.*)\)$", r"-\1", regex=True)
            s = s.str.replace(r"[₩$€¥]", "", regex=True).str.strip()
        out[col] = pd.to_numeric(s, errors="coerce")
    if "quantity" in out.columns:
        out["quantity"] = out["quantity"].astype("Int64")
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


def parse_uploaded(file: Union[IO[bytes], str, Path], filename: str = "") -> pd.DataFrame:
    """업로드 파일 → 표준 스키마 DataFrame.

    Pipeline:
        read → detect_broker → map_columns → normalize → derive_market/currency
    """
    df = _read_any(file, filename)
    _ = _detect_broker(df)
    df = _map_columns(df)
    df = _normalize_numbers(df)
    df = _derive_market(df)
    df = _derive_currency(df)
    # ticker 문자열 유지 (leading zero 보존)
    if "ticker" in df.columns:
        df["ticker"] = df["ticker"].astype(str).str.strip()
    return df
