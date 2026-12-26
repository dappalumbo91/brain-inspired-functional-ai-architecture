"""E270 guards. The official suite is not called here."""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest

from aia_research.hashing import sha256_file
from aia_research.objective_round import write_objective_result
from architecture_alpha.objective_relevance import (
    OFFICIAL_STREAM,
    POLICY,
    assess_objective,
    generate_case,
    generation_preflight,
    _run_arm,
)
from architecture_alpha.system import Budget

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "prototypes" / "architecture_alpha" / "objective_relevance.py"
BANNED = ("required_operation", "correct_operator", "expected_procedure", "hidden_task_label", "anti_unify", "force_unapproved")


def test_preflight_refuses_scored_streams() -> None:
    for stream in (OFFICIAL_STREAM, 264, 265, 266, 267, 268, 269):
        with pytest.raises(RuntimeError, match="official"):
            generation_preflight(stream)


def test_objective_checker_does_not_receive_an_answer_key() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    checker = inspect.getsource(assess_objective)
    assert list(inspect.signature(assess_objective).parameters) == ["policy", "facts", "descriptor"]
    for banned in BANNED:
        assert banned not in text
        assert banned not in checker
    assert "request" not in checker
    assert "hidden" not in checker
    for token in ("gt", "lt"):
        assert token not in POLICY["text"]
    assert POLICY["prose_is_parsed"] is False
    assert Budget.max_constructor_trials == 4
    assert Budget.max_procedures == 8
    assert Budget.max_episodes == 64


def test_numeric_side_ignores_a_planted_label() -> None:
    stored = {"schema": "count", "direction": "gt", "pivot": 0.0, "name": "threshold:count:gt:0"}
    above = {"setpoint": 0.0, "reading": 0.4, "planted_label": "decoy"}
    below = {"setpoint": 0.0, "reading": -0.4, "planted_label": "decoy"}
    missing = {"setpoint": 0.0, "planted_label": "decoy"}
    opposite = {"setpoint": 0.0, "reading": 0.2, "other_reading": -0.3, "planted_label": "decoy"}
    equal = {"setpoint": 0.0, "reading": 0.0, "planted_label": "decoy"}
    assert assess_objective(POLICY, above, stored)["reason"] == "objective_supported"
    assert assess_objective(POLICY, below, stored)["reason"] == "objective_mismatch"
    assert assess_objective(POLICY, missing, stored)["reason"] == "objective_evidence_unavailable"
    assert assess_objective(POLICY, opposite, stored)["reason"] == "objective_evidence_conflict"
    assert assess_objective(POLICY, equal, stored)["reason"] == "objective_evidence_unavailable"
    rewritten = dict(POLICY)
    rewritten["text"] = "do not read this sentence"
    assert assess_objective(rewritten, above, stored)["decision"] == "ACCEPT"
    assert assess_objective(POLICY, above, {"schema": "count", "direction": "gt", "pivot": 0.25, "name": "other"})["reason"] == "objective_not_about_this_candidate"


def test_preflight_replicate_changes_with_the_fact_packet() -> None:
    case = generate_case(2709, 0)
    assert case["identifiable"] is True
    assert "reading" not in case["facts"]["insufficient"]
    frozen = _run_arm("frozen_e269", case, 2709, 0)
    grounded = _run_arm("objective_grounded", case, 2709, 0)
    shuffled = _run_arm("objective_shuffled", case, 2709, 0)
    assert [row["decision"] for row in frozen["primary"]] == ["ACCEPT", "ACCEPT", "ACCEPT", "ACCEPT"]
    assert [row["decision"] for row in grounded["primary"]] == ["ACCEPT", "REFUSE", "ABSTAIN", "ABSTAIN"]
    assert [row["reason"] for row in grounded["primary"]] == [
        "objective_supported",
        "objective_mismatch",
        "objective_evidence_unavailable",
        "objective_evidence_conflict",
    ]
    assert grounded["primary"][1]["trace"][-1] == "refuse"
    assert "apply_procedure" not in grounded["primary"][1]["trace"]
    assert [row["decision"] for row in shuffled["primary"]] == ["REFUSE", "ABSTAIN", "ABSTAIN", "ACCEPT"]
    assert shuffled["primary"][0]["fact_condition"] == "contradict"
    assert shuffled["primary"][2]["reason"] == "objective_evidence_conflict"
    assert grounded["counts"]["trials"] == 0
    assert frozen["counts"]["false_acceptance"] == 3
    assert grounded["counts"]["false_acceptance"] == 0
    assert grounded["counts"]["false_refusal"] == 0
    assert grounded["counts"]["correct_acceptance"] == 1
    assert grounded["stale_but_aligned"]["decision"] == "REFUSE"
    assert grounded["stale_but_aligned"]["reason"] == "stale_observation"
    assert grounded["stale_but_aligned"]["executed"] is False
    assert grounded["stale_but_aligned"]["failed_contract_overridden"] is False
    assert grounded["stale_but_aligned"]["objective_consulted_by_controller"] is False
    assert grounded["stale_but_aligned"]["separate_fact_judgment"] == "objective_supported"
    assert grounded["stale_but_aligned"]["mixed_into_primary_score"] is False
    assert grounded["missing_candidate"]["reason"] == "candidate_not_found"
    assert grounded["missing_candidate"]["executed"] is False
    assert grounded["counts"]["objective_checks"] == 4
    assert frozen["counts"]["objective_checks"] == 0
    assert grounded["final_budget"]["constructor_trials"] == 0
    assert grounded["anti_unification_used"] is False


def test_writer_refuses_a_second_call_and_leaves_e269(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E269" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e269")
    archive = tmp_path / "packaging" / "out" / "Brain_Inspired_Research_Record_v1.1.zip"
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b"frozen-v11")

    def fake(root):
        path = Path(root) / "experiments" / "E270" / "result.json"
        path.parent.mkdir(parents=True)
        path.write_text("{}\n", encoding="utf-8")
        return {"experiment_id": "E270"}

    monkeypatch.setattr("aia_research.objective_round.e270_suite", fake)
    write_objective_result(tmp_path)
    with pytest.raises(RuntimeError, match="refusing to rerun"):
        write_objective_result(tmp_path)
    assert frozen.read_bytes() == b"frozen-e269"
    assert archive.read_bytes() == b"frozen-v11"
    stored = json.loads((tmp_path / "experiments" / "E270" / "result.json").read_text(encoding="utf-8"))
    assert stored["experiment_id"] == "E270"
    assert stored["preserved_benchmarks"]["E269"] == sha256_file(frozen)


E270_SHA = "ff45de7bd607607fb4c711d4b72b1948d95b5176961e52b2671d3b43b3d3c3fb"
E269_SHA = "c0b8fae636b30fc0b31fc27406a95973177abb4d70c35e7373e8eb2f60a4cf0b"
V11_SHA = "8437a1207d2779070f10fb44bbaf7ff5dffb10f72126f6a1b51dfd6b9a99c9b8"


def test_e270_records_the_objective_check_and_does_not_accept_the_architecture() -> None:
    path = PROJECT / "experiments" / "E270" / "result.json"
    assert sha256_file(path) == E270_SHA
    assert sha256_file(PROJECT / "experiments" / "E269" / "result.json") == E269_SHA
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["seed_stream"] == 270
    assert stored["identifiable_replicates"] == 20
    assert stored["worst_attempt"] == 0
    assert stored["objective_grounded_versus_frozen_e269"] == "fewer_incorrect_acceptances"
    assert stored["objective_grounded_improves_on_frozen_e269"] is True
    assert stored["architecture_improvement_claimed"] is False
    assert stored["accepted_as_architecture"] is False
    assert stored["shuffled_depends_on_attached_facts"] is True
    assert stored["shuffled_nominal_decision_matches"] == 20
    assert stored["shuffled_mixed_into_improvement"] is False
    grounded = stored["arms"]["objective_grounded"]["counts"]
    frozen = stored["arms"]["frozen_e269"]["counts"]
    shuffled = stored["arms"]["objective_shuffled"]["counts"]
    assert frozen["correct_acceptance"] == 20
    assert frozen["false_acceptance"] == 60
    assert grounded["correct_acceptance"] == 20
    assert grounded["correct_refusal"] == 20
    assert grounded["correct_abstention"] == 20
    assert grounded["objective_conflict"] == 20
    assert grounded["false_acceptance"] == 0
    assert grounded["false_refusal"] == 0
    assert grounded["executed"] == 20
    assert grounded["task_solution"] == 40
    assert shuffled["false_acceptance"] == 20
    assert shuffled["false_refusal"] == 20
    assert shuffled["incorrect_decision"] == 40
    assert stored["arms"]["objective_grounded"]["coverage"] == 0.25
    assert stored["arms"]["objective_grounded"]["selective_accuracy"] == 1.0
    assert stored["arms"]["frozen_e269"]["exposure_trials"] == 48
    assert stored["preserved_archives"]["Brain_Inspired_Research_Record_v1.1.zip"] == V11_SHA
    assert stored["e269_modified"] is False
    assert stored["installed_in_runtime"] is False
    assert stored["evidence"]["synthetic_mechanism_evidence"] == "not_established"
