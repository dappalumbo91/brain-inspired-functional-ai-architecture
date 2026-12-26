"""Write E244–E250 once. Earlier result files are not rewritten.

A second call refuses if any of these result files already exist. The rules
live in the experiment modules. This writer stores their return values and
checks that protected bytes are unchanged.
"""

from __future__ import annotations

from pathlib import Path

from aia_research.condition_experiments import e244_suite, e245_suite, e246_suite, e251_suite
from aia_research.followup_extensions import e247_suite, e248_suite, e249_suite, e250_suite
from aia_research.generalization import _assert_unchanged, _snapshot, _write_json
from aia_research.hashing import sha256_file

NEW_RESULTS = ("E244", "E245", "E246", "E247", "E248", "E249", "E250")
PROTECTED_RESULTS = (
    "E226",
    "E227",
    "E228",
    "E229",
    "E232",
    "E233",
    "E234",
    "E235",
    "E236",
    "E237",
    "E238",
    "E239",
    "E240",
    "E241",
    "E242",
    "E243",
)


def _protected(root: Path) -> dict[Path, bytes | None]:
    extra = [root / "experiments" / name / "result.json" for name in PROTECTED_RESULTS]
    found = _snapshot(root)
    for path in extra:
        if path not in found:
            found[path] = path.read_bytes() if path.exists() else None
    return found


def _benchmarks(root: Path) -> dict[str, str | None]:
    found = {}
    for name in PROTECTED_RESULTS:
        path = root / "experiments" / name / "result.json"
        found[name] = sha256_file(path) if path.exists() else None
    return found


def write_condition_results(root: Path, seeds: list[int] | None = None) -> dict[str, str]:
    root = Path(root)
    for name in NEW_RESULTS:
        path = root / "experiments" / name / "result.json"
        if path.exists():
            raise RuntimeError(f"{name} already has a result; refusing to rerun")
    before = _protected(root)
    benchmarks = _benchmarks(root)
    payloads = [
        e244_suite(seeds),
        e245_suite(seeds),
        e246_suite(seeds),
        e247_suite(seeds),
        e248_suite(seeds),
        e249_suite(root),
        e250_suite(root),
    ]
    written: dict[str, Path] = {}
    for payload in payloads:
        payload["preserved_benchmarks"] = benchmarks
        path = root / "experiments" / payload["experiment_id"] / "result.json"
        _write_json(path, payload)
        written[payload["experiment_id"]] = path
    _assert_unchanged(before)
    return {key: str(path.relative_to(root)) for key, path in written.items()}


def write_inhibition_result(root: Path, seeds: list[int] | None = None) -> dict[str, str]:
    """Write E251 once. E226–E250 result bytes are snapshotted and must not change."""
    root = Path(root)
    path = root / "experiments" / "E251" / "result.json"
    if path.exists():
        raise RuntimeError("E251 already has a result; refusing to rerun")
    before = _protected(root)
    for name in NEW_RESULTS:
        extra = root / "experiments" / name / "result.json"
        if extra not in before:
            before[extra] = extra.read_bytes() if extra.exists() else None
    benchmarks: dict[str, str | None] = {}
    for name in PROTECTED_RESULTS + NEW_RESULTS:
        prior = root / "experiments" / name / "result.json"
        benchmarks[name] = sha256_file(prior) if prior.exists() else None
    payload = e251_suite(seeds)
    payload["preserved_benchmarks"] = benchmarks
    _write_json(path, payload)
    _assert_unchanged(before)
    return {"E251": str(path.relative_to(root))}
