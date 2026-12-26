"""Parse and cross-check the v0.2 acquisition manifest."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path

REQUIRED = (
    "id",
    "name",
    "source",
    "url",
    "license",
    "access",
    "volume",
    "data",
    "time_sampling",
    "architecture_use",
    "limitations",
    "priority",
    "status",
)


@dataclass
class Manifest:
    csv_path: Path
    json_path: Path
    csv_rows: list[dict[str, str]]
    json_records: list[dict[str, str]]
    manifest_version: str | None
    as_of: str | None


def load_manifest(csv_path: Path, json_path: Path) -> Manifest:
    csv_path = Path(csv_path)
    json_path = Path(json_path)
    with csv_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    records = payload.get("records")
    if not isinstance(records, list):
        raise ValueError("manifest JSON has no records list")
    return Manifest(
        csv_path=csv_path,
        json_path=json_path,
        csv_rows=rows,
        json_records=records,
        manifest_version=payload.get("manifest_version"),
        as_of=payload.get("as_of"),
    )


def validate_manifest(manifest: Manifest) -> list[str]:
    issues: list[str] = []
    if manifest.manifest_version != "0.2":
        issues.append(f"manifest_version is {manifest.manifest_version!r}, expected '0.2'")
    csv_ids = [row.get("id", "") for row in manifest.csv_rows]
    json_ids = [row.get("id", "") for row in manifest.json_records]
    if len(csv_ids) != 25:
        issues.append(f"CSV record count is {len(csv_ids)}, expected 25")
    if len(json_ids) != 25:
        issues.append(f"JSON record count is {len(json_ids)}, expected 25")
    if len(set(csv_ids)) != len(csv_ids):
        issues.append("CSV ids are not unique")
    if csv_ids != json_ids:
        issues.append("CSV and JSON id sequences differ")
    expected = [f"D{i:02d}" for i in range(1, 26)]
    if csv_ids != expected:
        issues.append(f"CSV ids are {csv_ids}, expected {expected}")
    for label, rows in (("csv", manifest.csv_rows), ("json", manifest.json_records)):
        for row in rows:
            missing = [key for key in REQUIRED if not str(row.get(key, "")).strip()]
            if missing:
                issues.append(f"{label} {row.get('id')} missing {missing}")
    for csv_row, json_row in zip(manifest.csv_rows, manifest.json_records):
        for key in REQUIRED:
            if str(csv_row.get(key, "")) != str(json_row.get(key, "")):
                issues.append(f"{csv_row.get('id')} field {key} differs between CSV and JSON")
                break
    return issues
