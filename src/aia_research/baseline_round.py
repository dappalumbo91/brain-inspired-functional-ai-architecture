"""Write E252–E256 once. Earlier result files are not rewritten."""

from __future__ import annotations

from pathlib import Path

from aia_research.baseline_experiments import e252_suite, e253_suite, e254_suite, e255_suite, e256_suite
from aia_research.generalization import _assert_unchanged, _snapshot, _write_json
from aia_research.hashing import sha256_file

NEW_RESULTS = ("E252", "E253", "E254", "E255", "E256")
PROTECTED_RESULTS = tuple(f"E{number}" for number in list(range(226, 230)) + list(range(232, 252)))


def _protected(root: Path) -> dict[Path, bytes | None]:
    found = _snapshot(root)
    for name in PROTECTED_RESULTS:
        path = root / "experiments" / name / "result.json"
        if path not in found:
            found[path] = path.read_bytes() if path.exists() else None
    return found


def write_baseline_results(root: Path, seeds: list[int] | None = None) -> dict[str, str]:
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
    payloads = [
        e252_suite(seeds),
        e253_suite(seeds),
        e254_suite(seeds),
        e255_suite(seeds),
        e256_suite(root),
    ]
    written: dict[str, Path] = {}
    for payload in payloads:
        payload["preserved_benchmarks"] = benchmarks
        path = root / "experiments" / payload["experiment_id"] / "result.json"
        _write_json(path, payload)
        written[payload["experiment_id"]] = path
    _assert_unchanged(before)
    return {key: str(path.relative_to(root)) for key, path in written.items()}
