"""E271 guards. The official suite is not called here."""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest

from aia_research.capability_round import write_capability_result
from aia_research.hashing import sha256_file
from architecture_alpha.capability_selection import (
    OFFICIAL_STREAM,
    POLICY,
    generate_case,
    generation_preflight,
    select_capability,
    _run_part_a,
    _run_part_b,
)
from architecture_alpha.system import Budget

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "prototypes" / "architecture_alpha" / "capability_selection.py"
BANNED = ("required_operation", "correct_operator", "expected_procedure", "hidden_task_label", "anti_unify", "force_unapproved")


def test_preflight_refuses_scored_streams() -> None:
    for stream in (OFFICIAL_STREAM, 264, 265, 266, 267, 268, 269, 270):
        try:
            generation_preflight(stream, replicates=1)
        except RuntimeError as error:
            assert "official" in str(error)
        else:
            raise AssertionError("scored stream was accepted")


def test_selector_does_not_read_a_direction_key() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    checker = inspect.getsource(select_capability)
    assert list(inspect.signature(select_capability).parameters) == ["policy", "facts", "candidates"]
    for banned in BANNED:
        assert banned not in text
        assert banned not in checker
    for token in ("request", "hidden", "direction", "gt", "lt"):
        assert token not in checker
    assert "gt" not in POLICY["text"]
    assert "lt" not in POLICY["text"]
    assert Budget.max_constructor_trials == 4
    assert Budget.max_procedures == 8
    assert Budget.max_episodes == 64


def test_probe_fit_ignores_a_planted_direction() -> None:
    def above(values: tuple[float, ...]) -> float:
        return float(sum(value > 0.0 for value in values))

    def below(values: tuple[float, ...]) -> float:
        return float(sum(value < 0.0 for value in values))

    candidates = [
        {"key": "stored-above", "predict": above, "direction": "decoy", "planted_label": "decoy"},
        {"key": "stored-below", "predict": below, "direction": "decoy"},
    ]
    high = select_capability(POLICY, {"setpoint": 0.0, "reading": 0.4, "planted_label": "decoy"}, candidates)
    low = select_capability(POLICY, {"setpoint": 0.0, "reading": -0.4, "planted_label": "decoy"}, candidates)
    missing = select_capability(POLICY, {"setpoint": 0.0, "planted_label": "decoy"}, candidates)
    equal = select_capability(POLICY, {"setpoint": 0.0, "reading": 0.0, "planted_label": "decoy"}, candidates)
    conflict = select_capability(POLICY, {"setpoint": 0.0, "reading": 0.2, "other_reading": -0.3, "planted_label": "decoy"}, candidates)
    assert high["key"] == "stored-above"
    assert low["key"] == "stored-below"
    assert missing["reason"] == "objective_evidence_unavailable"
    assert equal["reason"] == "objective_evidence_unavailable"
    assert conflict["reason"] == "objective_evidence_conflict"


def test_parts_stay_separate_on_a_preflight_replicate() -> None:
    case = generate_case(2719, 0)
    assert case["identifiable"] is True
    assert "direction" not in case["request"]
    frozen = _run_part_a("frozen_e270", case, 2719, 0)
    baseline = _run_part_a("descriptor_baseline", case, 2719, 0)
    selector = _run_part_a("fact_selector", case, 2719, 0)
    shuffled = _run_part_a("fact_shuffled", case, 2719, 0)
    assert frozen["counts"]["completed_above"] == 1
    assert frozen["counts"]["completed_below"] == 0
    assert frozen["counts"]["e270_contract_refusal"] == 1
    assert frozen["counts"]["completed_task"] == 1
    assert baseline["counts"]["executed"] == 0
    assert baseline["counts"]["no_fact_selection"] == 5
    assert selector["counts"]["completed_above"] == 1
    assert selector["counts"]["completed_below"] == 1
    assert selector["counts"]["completed_task"] == 2
    assert selector["counts"]["incorrect_execution"] == 0
    assert selector["stale"]["reason"] == "stale_observation"
    assert selector["stale"]["objective_consulted"] is False
    assert selector["stale"]["executed"] is False
    assert [item["matched"] for item in selector["misleading"]] == [True, True]
    assert selector["invalid_evidence"]["executed"] is False
    assert shuffled["counts"]["completed_task"] != selector["counts"]["completed_task"] or shuffled["primary"][0]["fact_condition"] != "above"
    retrieval = _run_part_b("retrieval_only", case, 2719, 0)
    grounded = _run_part_b("grounded_construction", case, 2719, 0)
    fresh = _run_part_b("fresh_construction", case, 2719, 0)
    assert retrieval["counts"]["executed"] == 0
    assert retrieval["counts"]["trials"] == 0
    assert grounded["counts"]["completed_missing_task"] == 2
    assert grounded["counts"]["empty_training_executions"] == 0
    assert fresh["counts"]["completed_missing_task"] == 2
    assert fresh["counts"]["empty_training_executions"] == 0
    assert grounded["counts"]["completed_missing_task"] != retrieval["counts"]["completed_missing_task"]


def test_writer_refuses_a_second_call_and_leaves_e270(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E270" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e270")
    archive = tmp_path / "packaging" / "out" / "Brain_Inspired_Research_Record_v1.2.zip"
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b"frozen-v12")

    def fake(root):
        path = Path(root) / "experiments" / "E271" / "result.json"
        path.parent.mkdir(parents=True)
        path.write_text("{}\n", encoding="utf-8")
        return {"experiment_id": "E271"}

    monkeypatch.setattr("aia_research.capability_round.e271_suite", fake)
    write_capability_result(tmp_path)
    with pytest.raises(RuntimeError, match="refusing to rerun"):
        write_capability_result(tmp_path)
    assert frozen.read_bytes() == b"frozen-e270"
    assert archive.read_bytes() == b"frozen-v12"


E271_SHA = "a483a1cada22eb625147b63029f62c50c7d1af0c1594f00cc47e441239b54fab"
E270_SHA = "ff45de7bd607607fb4c711d4b72b1948d95b5176961e52b2671d3b43b3d3c3fb"
V12_SHA = "27b31a9fbf8de86158218a81209059fb3a3ffbea8eff32863afbb3047459c982"


def test_e271_records_separate_selection_and_construction() -> None:
    path = PROJECT / "experiments" / "E271" / "result.json"
    assert sha256_file(path) == E271_SHA
    assert sha256_file(PROJECT / "experiments" / "E270" / "result.json") == E270_SHA
    assert sha256_file(PROJECT / "packaging" / "out" / "Brain_Inspired_Research_Record_v1.2.zip") == V12_SHA
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["seed_stream"] == 271
    assert stored["identifiable_replicates"] == 20
    assert stored["worst_attempt"] == 0
    assert stored["part_a_selector_versus_frozen_e270"] == "more_completed_tasks_without_more_incorrect_executions"
    assert stored["part_a_selector_improves_on_frozen_e270"] is True
    assert stored["part_b_construction_versus_retrieval"] == "more_completed_missing_tasks"
    assert stored["part_b_construction_improves_on_retrieval"] is True
    assert stored["parts_combined_into_one_score"] is False
    assert stored["architecture_improvement_claimed"] is False
    assert stored["accepted_as_architecture"] is False
    assert stored["general_semantic_understanding_claimed"] is False
    assert stored["selection_uses_a_direction_key"] is False
    assert stored["e270_modified"] is False
    assert stored["installed_in_runtime"] is False
    assert stored["shuffled_depends_on_attached_facts"] is True
    selector = stored["part_a"]["fact_selector"]["counts"]
    frozen = stored["part_a"]["frozen_e270"]["counts"]
    shuffled = stored["part_a"]["fact_shuffled"]["counts"]
    assert frozen["completed_task"] == 20
    assert frozen["e270_contract_refusal"] == 20
    assert selector["completed_above"] == 20
    assert selector["completed_below"] == 20
    assert selector["completed_task"] == 40
    assert selector["correctly_handled_decision"] == 100
    assert selector["incorrect_execution"] == 0
    assert shuffled["completed_task"] == 0
    assert shuffled["incorrect_execution"] == 40
    assert stored["part_a"]["fact_shuffled"]["fact_outcome_matches"] == 100
    assert stored["part_a"]["fact_shuffled"]["nominal_handled"] == 20
    retrieval = stored["part_b"]["retrieval_only"]["counts"]
    grounded = stored["part_b"]["grounded_construction"]["counts"]
    fresh = stored["part_b"]["fresh_construction"]["counts"]
    assert retrieval["executed"] == 0
    assert retrieval["completed_missing_task"] == 0
    assert grounded["completed_missing_task"] == 40
    assert grounded["empty_training_executions"] == 0
    assert fresh["completed_missing_task"] == 40
    assert stored["part_b"]["fresh_construction"]["exposure_trials"] == 0
    assert stored["evidence"]["synthetic_mechanism_evidence"] == "not_established"
