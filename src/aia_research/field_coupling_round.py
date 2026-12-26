"""Write E262 once. Earlier result files and the closed archives are not rewritten."""

from __future__ import annotations

from pathlib import Path

from aia_research.field_coupling import e262_suite
from aia_research.followup_extensions import D19_ZIP
from aia_research.generalization import _assert_unchanged, _snapshot, _write_json
from aia_research.hashing import sha256_file

NEW_RESULTS = ("E262",)
PROTECTED_RESULTS = tuple(f"E{number}" for number in range(226, 262))
V0_2_NAME = "Brain_Inspired_Research_Record_v0.2.zip"
V0_1_NAME = "Brain_Inspired_Implementation_Milestone_v0.1.zip"


def _archive_paths(root: Path) -> list[Path]:
    out = root / "packaging" / "out"
    return [
        out / V0_2_NAME,
        out / V0_1_NAME,
        root.parent / V0_2_NAME,
        root.parent / V0_1_NAME,
    ]


def _protected(root: Path) -> dict[Path, bytes | None]:
    found = _snapshot(root)
    for name in PROTECTED_RESULTS:
        path = root / "experiments" / name / "result.json"
        if path not in found:
            found[path] = path.read_bytes() if path.exists() else None
    zip_path = root / D19_ZIP
    found[zip_path] = zip_path.read_bytes() if zip_path.exists() else None
    for path in _archive_paths(root):
        found[path] = path.read_bytes() if path.exists() else None
    return found


def write_field_result(root: Path) -> dict[str, str]:
    root = Path(root)
    for name in NEW_RESULTS:
        path = root / "experiments" / name / "result.json"
        if path.exists():
            raise RuntimeError(f"{name} already has a result; refusing to rerun")
    before = _protected(root)
    benchmarks = {}
    for name in PROTECTED_RESULTS:
        path = root / "experiments" / name / "result.json"
        benchmarks[name] = sha256_file(path) if path.exists() else None
    archives = {}
    for path in _archive_paths(root):
        archives[path.name + ("" if path.parent == root / "packaging" / "out" else "_sibling")] = (
            sha256_file(path) if path.exists() else None
        )
    payload = e262_suite(root)
    payload["preserved_benchmarks"] = benchmarks
    payload["preserved_archives"] = archives
    path = root / "experiments" / payload["experiment_id"] / "result.json"
    _write_json(path, payload)
    _assert_unchanged(before)
    return {payload["experiment_id"]: str(path.relative_to(root))}
