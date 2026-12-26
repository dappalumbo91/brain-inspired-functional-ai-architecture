import json
from pathlib import Path

import numpy as np
import pytest

from aia_research.capability_experiments import (
    ALPHABET,
    EVALUATION_BUDGET,
    FEATURE_DIM,
    WINDOW,
    _construct_candidates,
    _duration_features,
    _find_catalog,
    _lag2_label,
    _ordered_features,
    _range3,
    _shuffled_features,
    e234_suite,
    write_capability_results,
)
from aia_research.inspections import trace_scout_trial
from aia_research.reference_models import run_scout_trial
from aia_research.runtime import AuthorizationError, CognitiveRuntime

PROJECT = Path(__file__).resolve().parents[1]
E238_SHA = "30d4cb3fda293da43ce7d42023ed067a3e70bd954b7ec6a43082c90e9ad2de1a"
E239_SHA = "cf8310363b504c10c6c8166317f366b728dd804946bdb66be6ae178bfdf4580a"


def test_memory_arms_match_dimension_and_sparsity() -> None:
    window = np.array([0, 1, 2, 3])
    ordered = _ordered_features(window)
    shuffled = _shuffled_features(window, np.random.default_rng(1))
    duration = _duration_features(window)
    assert ordered.shape == shuffled.shape == duration.shape == (FEATURE_DIM,)
    assert np.count_nonzero(ordered) == np.count_nonzero(shuffled) == WINDOW
    assert set(np.flatnonzero(shuffled) // ALPHABET) == set(range(WINDOW))


def test_lag_label_reads_the_declared_position() -> None:
    window = np.array([3, 1, 2, 0])
    assert _lag2_label(window) == 2
    assert int(np.argmax(np.zeros(ALPHABET))) == 0


def test_range_candidates_separate_finding_construction_and_absence() -> None:
    rows = [(1, 4, 2), (0, 0, 5), (3, 1, 1)]
    catalog = _find_catalog()
    constructed = _construct_candidates()
    assert catalog[-1][0] == "range3"
    assert constructed[0][0] == "a"
    assert constructed[9][0] == "max(a,b,c)-min(a,b,c)"
    assert len(constructed) == EVALUATION_BUDGET
    assert all(catalog[-1][1](*row) == _range3(*row) for row in rows)
    assert all(constructed[9][1](*row) == _range3(*row) for row in rows)
    assert any(catalog[0][1](*row) != _range3(*row) for row in rows)
    assert any(item[1](2, 3, 4) != 24 for item in constructed)
    assert not any(item[1](2, 3, 4) == 24 for item in constructed)


def test_learning_candidate_cannot_approve_itself(tmp_path: Path) -> None:
    runtime = CognitiveRuntime(tmp_path / "learning.sqlite")
    candidate = runtime.propose_learning(proposed_by="e235-search", payload={"kind": "check"})
    with pytest.raises(AuthorizationError):
        runtime.approve_learning(candidate["candidate_id"], "e235-search")
    approved = runtime.approve_learning(candidate["candidate_id"], "e235-reviewer")
    assert approved["state"] == "APPROVED"
    runtime.close()


def test_scout_trace_matches_the_frozen_trial() -> None:
    published = run_scout_trial(np.random.default_rng([238, 0, 1, 1]), "recruitment_decay", (0.4, 0.9), (0, 8))
    traced = trace_scout_trial(np.random.default_rng([238, 0, 1, 1]), "recruitment_decay", (0.4, 0.9), (0, 8))
    for key in ("decision_time", "discoveries", "dance_totals", "committed_counts", "stop_same"):
        assert traced[key] == published[key]


def test_capability_writer_protects_prior_scores(tmp_path: Path) -> None:
    protected = tmp_path / "experiments" / "E238" / "result.json"
    protected.parent.mkdir(parents=True)
    protected.write_bytes(b"frozen-e238")
    for name in ("E226", "E227", "E228", "E232", "E233", "E239"):
        path = tmp_path / "experiments" / name / "result.json"
        path.parent.mkdir(parents=True)
        path.write_text("{}\n", encoding="utf-8")
    written = write_capability_results(tmp_path)
    assert protected.read_bytes() == b"frozen-e238"
    payload = json.loads((tmp_path / written["e234"]).read_text(encoding="utf-8"))
    assert payload["replaces_e226_scores"] is False
    assert payload["accepted_as_architecture"] is False
    assert payload["parameters_adjusted_after_results"] is False
    assert payload["evidence_labels"]["architectural_evidence"] == "not_established"
    assert payload["evidence_labels"]["biological_correspondence"] == "not_claimed"
    second = json.loads((tmp_path / written["e235"]).read_text(encoding="utf-8"))
    assert second["accepted_as_architecture"] is False
    assert second["evidence_labels"]["architectural_evidence"] == "not_established"
    assert {item["evidence_label"] for item in second["hypotheses"].values()} >= {
        "synthetic_mechanism_evidence",
        "implementation_verification",
    }


def test_small_successor_suite_runs() -> None:
    payload = e234_suite([0])
    ordered = payload["primary"]["successor"]["ordered"]["late_accuracy"]
    shuffled = payload["primary"]["successor"]["shuffled"]["late_accuracy"]
    assert 0.0 <= ordered <= 1.0
    assert 0.0 <= shuffled <= 1.0


def test_frozen_reference_hashes_remain() -> None:
    from aia_research.hashing import sha256_file

    assert sha256_file(PROJECT / "experiments" / "E238" / "result.json") == E238_SHA
    assert sha256_file(PROJECT / "experiments" / "E239" / "result.json") == E239_SHA
