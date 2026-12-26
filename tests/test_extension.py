import json
from pathlib import Path

import numpy as np

from aia_research.data_experiments import classical_membrane_mV, e236_suite, e237_suite
from aia_research.extension import write_extension_results
from aia_research.followup_models import FIRST_DANCE_CYCLE, run_time_resolved_trial
from aia_research.generalization import (
    FEATURE_DIM,
    FIXED_TRAIN,
    WINDOW,
    _duration,
    _ordered,
    _procedures,
    _product,
    _search_permuted,
    _shuffled,
    candidate_lists,
    e240_suite,
    e241_suite,
    matching_names,
)
from aia_research.hashing import sha256_file
from aia_research.runtime import AuthorizationError, CognitiveRuntime

PROJECT = Path(__file__).resolve().parents[1]
E234_SHA = "5ae50847c2f32e8d0bfce7420bed96a21843db3af1e4bcc874a6cbcc4b98d880"
E235_SHA = "8f64e51da3d3ea114bed1a5fbfe10b718c75c506dd129061c25e3eaa5eb71d9c"
E238_SHA = "30d4cb3fda293da43ce7d42023ed067a3e70bd954b7ec6a43082c90e9ad2de1a"
E239_SHA = "cf8310363b504c10c6c8166317f366b728dd804946bdb66be6ae178bfdf4580a"
E236_SHA = "ddb77348370af2b772a1bdbe3fc2b1ad3b71629ae9b63f7f7ba13979cdf6b6f6"
E237_SHA = "c9a2f26b47fecfddf8f0d376e73be24f702a34f29e7db6d7b37d00130fdce63e"
E240_SHA = "df75c0e4bb6aaf9d500d5c9a9473b4bfd28ff3435f20585371725faa79eb1e7d"
E241_SHA = "c54b339d804a7e235b387a34f964ac34561cd4b49fbfdbf56f0d5a0dacf0b555"
E242_SHA = "60de814ef565cec73a523bde29da1c85ffe0f8cf2fb973bc8bc003d49d4206fd"
E243_SHA = "4bb269b642ba59984d4be896d9e84995533d904bf8c89816d38066d556b1de8f"


def test_e240_arms_share_dimension() -> None:
    window = np.array([0, 1, 2, 3, 0, 1])
    ordered = _ordered(window)
    shuffled = _shuffled(window, np.random.default_rng(1))
    duration = _duration(window)
    assert ordered.shape == shuffled.shape == duration.shape == (FEATURE_DIM,)
    assert np.count_nonzero(ordered) == np.count_nonzero(shuffled) == WINDOW
    assert float(duration.sum()) == WINDOW


def test_candidate_lists_have_one_match_except_the_product() -> None:
    rows = list(FIXED_TRAIN)
    assert matching_names("find_range3", rows) == ["range3"]
    assert matching_names("construct_range", rows) == ["max(a,b,c)-min(a,b,c)"]
    assert matching_names("find_max3", rows) == ["max(a,b,c)"]
    assert matching_names("construct_pairwise", rows) == ["max(a,b)-min(a,b)"]
    assert matching_names("product", rows) == []
    assert all(len(names) == 8 for names in candidate_lists().values())
    procedures = _procedures()
    assert all(procedures[name](2, 3, 4) != 24 for name in candidate_lists()["product"])
    assert _product(2, 3, 4) == 24


def test_search_count_is_the_permuted_index() -> None:
    from aia_research.generalization import _range3

    found = _search_permuted(
        candidate_lists()["find_range3"],
        np.random.default_rng([241, 0, 1, 4]),
        list(FIXED_TRAIN),
        _range3,
    )
    assert found["chosen"] == "range3"
    assert found["evaluations"] == found["correct_index"] + 1
    other = _search_permuted(
        candidate_lists()["find_range3"],
        np.random.default_rng([241, 3, 1, 4]),
        list(FIXED_TRAIN),
        _range3,
    )
    assert found["examined_names"] != other["examined_names"]


def test_e241_search_cannot_approve_itself(tmp_path: Path) -> None:
    runtime = CognitiveRuntime(tmp_path / "learning.sqlite")
    candidate = runtime.propose_learning(proposed_by="e241-search", payload={"kind": "check"})
    with pytest_raises():
        runtime.approve_learning(candidate["candidate_id"], "e241-search")
    approved = runtime.approve_learning(candidate["candidate_id"], "e241-reviewer")
    assert approved["state"] == "APPROVED"
    runtime.close()


def pytest_raises():
    import pytest

    return pytest.raises(AuthorizationError)


def test_commit_arm_does_not_revisit_or_change_sites() -> None:
    for seed in (0, 1, 2):
        locked = run_time_resolved_trial(
            np.random.default_rng([242, seed, 1, 2]),
            "dance_stop_is_commit",
            (0.8, 0.8),
            (0, 0),
        )
        free = run_time_resolved_trial(
            np.random.default_rng([242, seed, 2, 1]),
            "time_resolved",
            (0.4, 0.9),
            (0, 3),
        )
        assert locked["revisit_events"] == 0
        assert locked["dual_visitors"] == 0
        assert locked["min_first_dance"] is None or locked["min_first_dance"] >= FIRST_DANCE_CYCLE
        assert free["min_first_dance"] is None or free["min_first_dance"] >= FIRST_DANCE_CYCLE
        if locked["quorum_time"] is not None and locked["implementation_time"] is not None:
            assert locked["implementation_time"] > locked["quorum_time"]
        if free["quorum_time"] is not None and free["implementation_time"] is not None:
            assert free["implementation_time"] > free["quorum_time"]


def test_calibration_example_is_the_published_identity() -> None:
    assert classical_membrane_mV(270) == -180


def test_lane_table_does_not_identify_a_graph() -> None:
    payload = e236_suite(PROJECT)
    assert payload["graph_identified"] is False
    assert payload["route_computed"] is False
    assert payload["replaces_e229_scores"] is False
    assert payload["source"]["solution_lanes_are_columns"] is True
    assert payload["source"]["graph_library_present"] is False
    assert payload["hypotheses"]["H3_no_route_is_computed"]["supported"] is True
    assert payload["e229_result_unchanged"] is True


def test_chara_event_count_stays_null() -> None:
    payload = e237_suite(PROJECT)
    assert payload["event_count"] is None
    assert payload["zip_unchanged"] is True
    assert payload["files_with_stated_seconds"] == 160
    assert payload["files_without_time_header"] == 14
    assert payload["calibration_example"]["applied_to_stored_files"] is False
    assert payload["calibration_example"]["classical_mV"] == -180


def test_small_generalization_suites_run() -> None:
    temporal = e240_suite([0])
    assert temporal["accepted_as_architecture"] is False
    assert temporal["replaces_e234_scores"] is False
    ordered = temporal["primary"]["successor"]["ordered"]["late_accuracy"]
    assert 0.0 <= ordered <= 1.0
    assert "zeroshot_accuracy" in temporal["primary"]["transfer"]["ordered"]
    capability = e241_suite([0])
    assert capability["accepted_as_architecture"] is False
    assert capability["replaces_e235_scores"] is False
    assert capability["primary"]["product"]["outcome"] == "search_space_insufficient"
    assert capability["primary"]["product"]["concept_refuted"] is False


def test_extension_writer_leaves_protected_bytes(tmp_path: Path, monkeypatch) -> None:
    protected = tmp_path / "experiments" / "E234" / "result.json"
    protected.parent.mkdir(parents=True)
    protected.write_bytes(b"frozen-e234")
    for name, fn in (
        ("e240_suite", lambda seeds=None: {"experiment_id": "E240", "accepted_as_architecture": False}),
        ("e241_suite", lambda seeds=None: {"experiment_id": "E241", "accepted_as_architecture": False}),
        ("e236_suite", lambda root: {"experiment_id": "E236", "accepted_as_architecture": False}),
        ("e237_suite", lambda root: {"experiment_id": "E237", "accepted_as_architecture": False, "event_count": None}),
        ("e242_suite", lambda seeds=None: {"experiment_id": "E242", "accepted_as_architecture": False}),
        ("e243_suite", lambda seeds=None: {"experiment_id": "E243", "accepted_as_architecture": False}),
    ):
        monkeypatch.setattr("aia_research.extension." + name, fn)
    written = write_extension_results(tmp_path, seeds=[0])
    assert protected.read_bytes() == b"frozen-e234"
    payload = json.loads((tmp_path / written["e240"]).read_text(encoding="utf-8"))
    assert payload["accepted_as_architecture"] is False
    assert payload["experiment_id"] == "E240"


def test_prior_result_hashes_remain() -> None:
    assert sha256_file(PROJECT / "experiments" / "E234" / "result.json") == E234_SHA
    assert sha256_file(PROJECT / "experiments" / "E235" / "result.json") == E235_SHA
    assert sha256_file(PROJECT / "experiments" / "E238" / "result.json") == E238_SHA
    assert sha256_file(PROJECT / "experiments" / "E239" / "result.json") == E239_SHA
    assert sha256_file(PROJECT / "experiments" / "E236" / "result.json") == E236_SHA
    assert sha256_file(PROJECT / "experiments" / "E237" / "result.json") == E237_SHA
    assert sha256_file(PROJECT / "experiments" / "E240" / "result.json") == E240_SHA
    assert sha256_file(PROJECT / "experiments" / "E241" / "result.json") == E241_SHA
    assert sha256_file(PROJECT / "experiments" / "E242" / "result.json") == E242_SHA
    assert sha256_file(PROJECT / "experiments" / "E243" / "result.json") == E243_SHA
