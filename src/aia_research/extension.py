"""Write E236, E237, and E240–E243 without touching earlier result files.

The rules live in the experiment modules. This writer only stores what those
functions return and checks that protected bytes are unchanged.
"""

from __future__ import annotations

from pathlib import Path

from aia_research.data_experiments import e236_suite, e237_suite
from aia_research.followup_models import e242_suite, e243_suite
from aia_research.generalization import (
    _assert_unchanged,
    _snapshot,
    _write_json,
    e240_suite,
    e241_suite,
    preserved_benchmarks,
)


def write_extension_results(root: Path, seeds: list[int] | None = None) -> dict[str, str]:
    root = Path(root)
    before = _snapshot(root)
    benchmarks = preserved_benchmarks(root)
    payloads = [
        ("e240", e240_suite(seeds)),
        ("e241", e241_suite(seeds)),
        ("e236", e236_suite(root)),
        ("e237", e237_suite(root)),
        ("e242", e242_suite(seeds)),
        ("e243", e243_suite(seeds)),
    ]
    written: dict[str, Path] = {}
    for key, payload in payloads:
        payload["preserved_benchmarks"] = benchmarks
        path = root / "experiments" / payload["experiment_id"] / "result.json"
        _write_json(path, payload)
        written[key] = path
    _assert_unchanged(before)
    return {key: str(path.relative_to(root)) for key, path in written.items()}
