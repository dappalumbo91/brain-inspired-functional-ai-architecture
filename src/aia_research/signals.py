"""Inspect the Chara raw archive without inventing sample rate or units."""

from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from aia_research.hashing import sha256_file

MAX_UNCOMPRESSED = 100 * 1024 * 1024
TEXT_SUFFIXES = {".csv", ".txt", ".tsv", ".dat"}


def _magic(path: Path) -> str:
    header = path.read_bytes()[:16]
    if header.startswith(b"ABF"):
        return "abf"
    if header.startswith(b"MATLAB"):
        return "matlab"
    if header.startswith(b"PK"):
        return "zip"
    if header.startswith(b"%PDF"):
        return "pdf"
    sample = header.decode("ascii", errors="ignore")
    if any(ch.isalpha() for ch in sample) or b"," in header or b"\t" in header:
        return "text_like"
    return "binary_unknown"


def _parse_numeric_text(path: Path) -> dict[str, Any]:
    """Parse tab-separated traces. Decimal commas are accepted. Units come only from a header."""
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    time_unit = None
    value_unit = None
    start = 0
    for index, line in enumerate(lines[:12]):
        lowered = line.lower()
        if "time" in lowered and "( s" in lowered:
            time_unit = "s"
            start = index + 1
        if "voltage" in lowered and "( v" in lowered:
            value_unit = "V"
            start = max(start, index + 1)
    rows: list[list[float]] = []
    for line in lines[start:]:
        parts = line.split("\t") if "\t" in line else line.split(",")
        converted: list[float] = []
        ok = True
        for part in parts:
            token = part.strip().replace(" ", "")
            if "," in token and "." not in token:
                token = token.replace(",", ".")
            try:
                converted.append(float(token))
            except ValueError:
                ok = False
                break
        if ok and converted:
            rows.append(converted)
    if not rows:
        return {"parsed": False, "error": "no numeric rows"}
    width = max(len(row) for row in rows)
    columns = []
    for index in range(width):
        series = np.array([row[index] for row in rows if len(row) > index], dtype=float)
        columns.append(
            {
                "index": index,
                "count": int(series.size),
                "min": float(series.min()),
                "max": float(series.max()),
                "mean": float(series.mean()),
            }
        )
    summary: dict[str, Any] = {
        "parsed": True,
        "row_count": len(rows),
        "numeric_columns": columns,
        "sample_rate_hz": None,
        "sample_rate_status": "absent",
        "time_unit": time_unit,
        "value_unit": value_unit,
        "units_status": "present" if value_unit else "absent",
    }
    time_values = np.array([row[0] for row in rows if row], dtype=float)
    if time_values.size > 2:
        diffs = np.diff(time_values)
        positive = diffs[diffs > 0]
        if positive.size:
            median_dt = float(np.median(positive))
            spread = float(np.std(positive) / median_dt) if median_dt else None
            summary["median_dt"] = median_dt
            summary["dt_relative_spread"] = spread
            if time_unit == "s" and spread is not None and spread < 0.05:
                summary["sample_rate_hz"] = float(1.0 / median_dt)
                summary["sample_rate_status"] = "from_time_header"
                summary["sample_rate_note"] = "Header states Time ( s ). Rate is 1/median positive step."
            elif time_unit is None:
                summary["sample_rate_note"] = "A regular first-column step is present, but the file does not name its unit, so no rate in Hz is reported."
    return summary


def _numeric_summary(path: Path) -> dict[str, Any]:
    parsed = _parse_numeric_text(path)
    if parsed.get("parsed"):
        return parsed
    try:
        frame = pd.read_csv(path, sep=None, engine="python")
    except Exception as exc:
        parsed["error"] = f"{type(exc).__name__}: {exc}"
        return parsed
    summary: dict[str, Any] = {
        "parsed": True,
        "columns": [str(column) for column in frame.columns],
        "row_count": int(len(frame)),
        "sample_rate_hz": None,
        "sample_rate_status": "absent",
        "units": None,
        "units_status": "absent",
    }
    lower = {str(column).strip().lower(): column for column in frame.columns}
    time_key = next((key for key in lower if key in {"time", "t", "times", "timestamp"}), None)
    if time_key:
        values = pd.to_numeric(frame[lower[time_key]], errors="coerce").dropna().to_numpy()
        if values.size > 2:
            diffs = np.diff(values.astype(float))
            positive = diffs[diffs > 0]
            if positive.size:
                summary["time_column"] = str(lower[time_key])
                summary["median_dt"] = float(np.median(positive))
                summary["dt_relative_spread"] = float(np.std(positive) / np.median(positive))
                if summary["dt_relative_spread"] < 0.05:
                    summary["sample_rate_hz"] = float(1.0 / np.median(positive))
                    summary["sample_rate_status"] = "inferred_from_time_column"
                    summary["sample_rate_note"] = (
                        "Inferred only because a time column is present and the positive steps are nearly constant. "
                        "The unit of that column is whatever the file header says; it was not assumed to be seconds "
                        "unless the column name or a sibling unit field says so."
                    )
    numeric_cols = [column for column in frame.columns if pd.api.types.is_numeric_dtype(frame[column])]
    summary["numeric_columns"] = []
    for column in numeric_cols[:12]:
        series = pd.to_numeric(frame[column], errors="coerce")
        summary["numeric_columns"].append(
            {
                "name": str(column),
                "count": int(series.notna().sum()),
                "missing": int(series.isna().sum()),
                "min": None if series.notna().sum() == 0 else float(series.min()),
                "max": None if series.notna().sum() == 0 else float(series.max()),
                "mean": None if series.notna().sum() == 0 else float(series.mean()),
            }
        )
    return summary


def inspect_chara_zip(zip_path: Path, staging: Path) -> dict[str, Any]:
    zip_path = Path(zip_path)
    staging = Path(staging)
    staging.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {
        "source_zip": str(zip_path),
        "sha256": sha256_file(zip_path),
        "byte_length": zip_path.stat().st_size,
        "files": [],
        "sample_rate_hz": None,
        "sample_rate_status": "absent",
        "units_status": "absent",
        "warnings": [],
    }
    with zipfile.ZipFile(zip_path) as archive:
        infos = archive.infolist()
        total = sum(item.file_size for item in infos)
        report["member_count"] = len(infos)
        report["uncompressed_bytes"] = total
        if total > MAX_UNCOMPRESSED:
            report["status"] = "refused"
            report["warnings"].append("uncompressed size exceeds the local extraction cap")
            return report
        archive.extractall(staging)
    stated_rates = []
    stated_units = set()
    for path in sorted(p for p in staging.rglob("*") if p.is_file()):
        if "__MACOSX" in path.parts or path.name.startswith("._"):
            continue
        kind = _magic(path)
        entry: dict[str, Any] = {
            "name": str(path.relative_to(staging)),
            "bytes": path.stat().st_size,
            "magic": kind,
        }
        if path.suffix.lower() in TEXT_SUFFIXES or kind == "text_like":
            entry["table"] = _numeric_summary(path)
            if entry["table"].get("sample_rate_status") == "from_time_header":
                stated_rates.append(entry["table"]["sample_rate_hz"])
            if entry["table"].get("value_unit"):
                stated_units.add(entry["table"]["value_unit"])
        elif kind == "abf":
            entry["parser"] = "not_loaded"
            report["warnings"].append(f"{entry['name']} is ABF; sample rate is not inferred from the extension")
        report["files"].append(entry)
    if stated_rates:
        report["sample_rate_status"] = "from_time_header"
        report["sample_rate_hz"] = float(np.median(stated_rates))
        report["files_with_stated_seconds"] = len(stated_rates)
        report["sample_rate_note"] = (
            "Median of per-file rates from traces whose header says Time ( s ). "
            "Files without that header do not contribute a rate."
        )
    elif report["sample_rate_status"] == "absent":
        report["warnings"].append("no time column supported a sample-rate inference")
    if stated_units:
        report["units_status"] = "present_in_some_headers"
        report["value_units"] = sorted(stated_units)
    report["status"] = "inspected"
    report["event_detection"] = {
        "status": "not_run",
        "reason": "The overview PDF states that the recorded sign is inverted relative to the classical convention and that a KCl-anesthesia offset is present. No event rule from the recording method was applied.",
    }
    return report


def pdf_text_sample(path: Path, max_pages: int = 2) -> dict[str, Any]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    pages = []
    for index, page in enumerate(reader.pages[:max_pages]):
        pages.append({"page": index + 1, "text": page.extract_text() or ""})
    return {"page_count": len(reader.pages), "pages_extracted": pages}
