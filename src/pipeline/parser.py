"""투자 데이터 파서.

Spec:
- skills/parsing/file-detection.md  — 인코딩/파일타입 감지
- skills/parsing/column-mapping.md  — 표준 스키마 + 동의어
- skills/parsing/normalization.md   — 숫자/날짜 정규화
- skills/parsing/broker-presets.md  — 증권사 프리셋
- skills/parsing/data-integrity-check.md — 무결성 검사

M1 단계: 최소 동작 (CSV 읽기 + 한글 동의어 매핑 1차).
M2 단계: 위 5개 Skills 모두 로딩하여 풀 동작.
"""
from __future__ import annotations

import io
from pathlib import Path
from typing import IO, Union

import chardet
import pandas as pd

# M1 임시 동의어 사전 (M2에서 column-mapping.md 로 대체)
_SYNONYMS_M1 = {
    "ticker": ["ticker", "종목코드", "종목번호", "코드", "Symbol", "symbol"],
    "name": ["name", "종목명", "Name", "stock_name"],
    "quantity": ["quantity", "수량", "보유수량", "주식수", "Qty", "shares"],
    "avg_price": ["avg_price", "매수가", "평균단가", "평단가", "매입가", "Avg Price"],
    "current_price": ["current_price", "현재가", "종가", "Last Price", "close"],
}


def _detect_encoding(raw: bytes) -> str:
    guess = chardet.detect(raw[:8192])
    return guess.get("encoding") or "utf-8"


def _read_csv_any(file: Union[IO[bytes], str, Path]) -> pd.DataFrame:
    """업로드 파일 또는 경로에서 CSV 로드. 인코딩 자동 감지."""
    if hasattr(file, "read"):
        raw = file.read()
        if hasattr(file, "seek"):
            file.seek(0)
    else:
        raw = Path(file).read_bytes()
    enc = _detect_encoding(raw)
    # BOM 제거
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    text = raw.decode(enc, errors="replace")
    # CSV 헤더 위 메타 주석 (#) 행 스킵
    lines = [ln for ln in text.splitlines() if not ln.startswith("#")]
    # 모든 컬럼을 문자열로 읽기 — ticker 의 leading zero 보존
    # (숫자 컬럼은 _map_columns 후 명시적으로 변환)
    return pd.read_csv(io.StringIO("\n".join(lines)), dtype=str, keep_default_na=False)


def _map_columns(df: pd.DataFrame) -> pd.DataFrame:
    """동의어 → 표준 컬럼명. 매칭 안 되는 컬럼은 그대로 둠."""
    rename: dict[str, str] = {}
    for std, candidates in _SYNONYMS_M1.items():
        for col in df.columns:
            if col in candidates and col != std:
                rename[col] = std
                break
    return df.rename(columns=rename)


def parse_uploaded(file: Union[IO[bytes], str, Path], filename: str = "") -> pd.DataFrame:
    """업로드된 파일을 표준 스키마 DataFrame으로.

    M1: CSV 만 지원, 한글 동의어 1차 매핑.
    """
    df = _read_csv_any(file)
    df = _map_columns(df)
    # 숫자 컬럼 정규화 (M2에서 normalization.md 로 확장)
    for c in ("quantity", "avg_price", "current_price"):
        if c in df.columns:
            # 콤마·공백 제거 후 숫자 변환
            s = df[c].astype(str).str.replace(",", "", regex=False).str.strip()
            df[c] = pd.to_numeric(s, errors="coerce")
    # ticker 는 문자열 유지 (leading zero 보존)
    if "ticker" in df.columns:
        df["ticker"] = df["ticker"].astype(str).str.strip()
    return df
