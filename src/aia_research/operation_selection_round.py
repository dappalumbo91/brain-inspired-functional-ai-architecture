"""Write E274 once. E264 through E273 and the closed archives are not rewritten."""

from __future__ import annotations

import sys
from pathlib import Path

from aia_research.followup_extensions import D19_ZIP
from aia_research.generalization import _assert_unchanged, _snapshot, _write_json
from aia_research.hashing import sha256_file

NEW_RESULTS = ("E274",)
PROTECTED_RESULTS = tuple(f"E{number}" for number in range(226, 274))
ARCHIVE_NAMES = (
    "Brain_Inspired_Research_Record_v1.5.zip",
    "Brain_Inspired_Research_Record_v1.4.zip",
    "Brain_Inspired_Research_Record_v1.3.zip",
    "Brain_Inspired_Research_Record_v1.2.zip",
    "Brain_Inspired_Research_Record_v1.1.zip",
    "Brain_Inspired_Research_Record_v1.0.zip",
    "Brain_Inspired_Research_Record_v0.9.zip",
    "Brain_Inspired_Research_Record_v0.8.zip",
    "Brain_Inspired_Research_Record_v0.7.zip",
    "Brain_Inspired_Research_Record_v0.6.zip",
    "Brain_Inspired_Research_Record_v0.5.zip",
    "Brain_Inspired_Research_Record_v0.4.zip",
    "Brain_Inspired_Research_Record_v0.3.zip",
    "Brain_Inspired_Research_Record_v0.2.zip",
    "Brain_Inspired_Implementation_Milestone_v0.1.zip",
)


def e274_suite(root: Path) -> dict:
    prototype = str(Path(root) / "prototypes")
    if prototype not in sys.path:
        sys.path.insert(0, prototype)
    from architecture_alpha.operation_selection import run_e274

    return run_e274()


def _archive_paths(root: Path) -> list[Path]:
    out = root / "packaging" / "out"
    paths = []
    for name in ARCHIVE_NAMES:
        paths.append(out / name)
        paths.append(root.parent / name)
    return paths


def _archive_key(root: Path, path: Path) -> str:
    if path.parent == root / "packaging" / "out":
        return path.name
    return path.name + "_sibling"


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


def write_operation_selection_result(root: Path) -> dict[str, str]:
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
    archives = {_archive_key(root, path): sha256_file(path) if path.exists() else None for path in _archive_paths(root)}
    payload = e274_suite(root)
    payload["preserved_benchmarks"] = benchmarks
    payload["preserved_archives"] = archives
    path = root / "experiments" / payload["experiment_id"] / "result.json"
    _write_json(path, payload)
    _assert_unchanged(before)
    return {payload["experiment_id"]: str(path.relative_to(root))}
