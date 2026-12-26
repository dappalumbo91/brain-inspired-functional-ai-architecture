"""Inspect a workbook. Descriptive counts only. No inferred experimental design."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from aia_research.hashing import sha256_file

SUMMARY_HINTS = ("summary", "mean", "average", "model", "simulation", "sim")


def _column_profile(series: pd.Series) -> dict[str, Any]:
    profile: dict[str, Any] = {
        "dtype": str(series.dtype),
        "non_null": int(series.notna().sum()),
        "null": int(series.isna().sum()),
    }
    if series.notna().sum() == 0:
        profile["unique"] = 0
        return profile
    unique = series.nunique(dropna=True)
    profile["unique"] = int(unique)
    if pd.api.types.is_numeric_dtype(series):
        numeric = pd.to_numeric(series, errors="coerce")
        profile["min"] = None if numeric.notna().sum() == 0 else float(numeric.min())
        profile["max"] = None if numeric.notna().sum() == 0 else float(numeric.max())
        profile["mean"] = None if numeric.notna().sum() == 0 else float(numeric.mean())
    elif unique <= 12:
        profile["values"] = [None if pd.isna(value) else str(value) for value in series.dropna().unique().tolist()]
    return profile


def audit_workbook(path: Path) -> dict[str, Any]:
    path = Path(path)
    book = pd.ExcelFile(path)
    sheets = []
    for name in book.sheet_names:
        frame = pd.read_excel(book, sheet_name=name)
        lowered = name.lower()
        kind = "possible_summary_or_derived" if any(hint in lowered for hint in SUMMARY_HINTS) else "unclassified_sheet"
        sheets.append(
            {
                "name": name,
                "kind_heuristic": kind,
                "kind_note": "Heuristic from the sheet name only. It is not an experimental-role assignment.",
                "rows": int(len(frame)),
                "columns": [str(column) for column in frame.columns],
                "column_profiles": {str(column): _column_profile(frame[column]) for column in frame.columns},
            }
        )
    return {
        "path": str(path),
        "sha256": sha256_file(path),
        "byte_length": path.stat().st_size,
        "sheet_count": len(sheets),
        "sheets": sheets,
        "experimental_unit": {
            "status": "unresolved",
            "reason": "The workbook audit does not assign colony, bee, dance, or trial identity unless a later reviewed data dictionary names that column.",
        },
        "confirmatory_statistics": "not_computed",
    }
