"""Write E261 once. Earlier result files are not rewritten."""

from __future__ import annotations

from pathlib import Path

from aia_research.followup_extensions import D19_ZIP
from aia_research.generalization import _assert_unchanged, _snapshot, _write_json
from aia_research.hashing import sha256_file
from aia_research.lane_dependence import e261_suite

NEW_RESULTS = ("E261",)
PROTECTED_RESULTS = tuple(f"E{number}" for number in list(range(226, 230)) + list(range(232, 261)))


def _protected(root: Path) -> dict[Path, bytes | None]:
    found = _snapshot(root)
    for name in PROTECTED_RESULTS:
        path = root / "experiments" / name / "result.json"
        if path not in found:
            found[path] = path.read_bytes() if path.exists() else None
    zip_path = root / D19_ZIP
    found[zip_path] = zip_path.read_bytes() if zip_path.exists() else None
    return found


def write_dependence_result(root: Path) -> dict[str, str]:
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
    payload = e261_suite(root)
    payload["preserved_benchmarks"] = benchmarks
    path = root / "experiments" / payload["experiment_id"] / "result.json"
    _write_json(path, payload)
    _assert_unchanged(before)
    return {payload["experiment_id"]: str(path.relative_to(root))}
