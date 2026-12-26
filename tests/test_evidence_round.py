"""E269 guards. The official suite is not called here."""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest

from aia_research.hashing import sha256_file
from aia_research.evidence_round import write_evidence_result
from architecture_alpha.evidence_gate import (
    OFFICIAL_STREAM,
    generate_replicate,
    generation_preflight,
    observation_for,
    verify_applicability,
    _contract_from_exposure,
    _run_arm,
    exposure_evidence,
)
from architecture_alpha.system import Budget

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "prototypes" / "architecture_alpha" / "evidence_gate.py"


def test_preflight_refuses_scored_streams() -> None:
    for stream in (OFFICIAL_STREAM, 264, 265, 266, 267, 268):
        with pytest.raises(RuntimeError, match="official"):
            generation_preflight(stream)


def test_verifier_does_not_receive_the_request_or_the_old_abstraction() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    verifier = inspect.getsource(verify_applicability)
    assert "anti_unify" not in text
    assert "force_unapproved" not in text
    assert list(inspect.signature(verify_applicability).parameters) == ["contract", "observation"]
    assert "request" not in verifier
    assert "hidden" not in verifier
    assert Budget.max_constructor_trials == 4
    assert Budget.max_procedures == 8
    assert Budget.max_episodes == 64


def test_verifier_uses_the_observation_record() -> None:
    evidence = exposure_evidence()
    contract = _contract_from_exposure(evidence)
    values = ((0.2, -1.0), (0.4, 0.1))
    support = observation_for("support", values)
    planted = dict(support)
    planted["request"] = {"direction": "lt", "schema": "count", "pivot": 0.0}
    supported = verify_applicability(contract, support)
    assert verify_applicability(contract, planted)["reason"] == supported["reason"] == "supported"
    stale = verify_applicability(contract, observation_for("contradict", values))
    missing = verify_applicability(contract, observation_for("insufficient", values))
    conflict = verify_applicability(contract, observation_for("conflict", values))
    assert (stale["decision"], stale["reason"]) == ("REFUSE", "stale_observation")
    assert (missing["decision"], missing["reason"]) == ("ABSTAIN", "evidence_unavailable")
    assert (conflict["decision"], conflict["reason"]) == ("ABSTAIN", "evidence_conflict")
    broken = dict(support)
    broken["seal"] = "seal:meter:north:disagreement"
    integrity = verify_applicability(contract, broken)
    assert (integrity["decision"], integrity["reason"]) == ("REFUSE", "observation_integrity_failure")
    other_meter = dict(support)
    other_meter["instrument"] = "meter:other"
    provenance = verify_applicability(contract, other_meter)
    assert (provenance["decision"], provenance["reason"]) == ("REFUSE", "provenance_failure")
    assert verify_applicability(None, support)["reason"] == "applicability_contract_incomplete"


def test_preflight_replicate_separates_evidence_from_the_request() -> None:
    case = generate_replicate(2699, 0)
    assert case["identifiable"] is True
    frozen = _run_arm("frozen_contextual", case, 2699, 0)
    gated = _run_arm("evidence_gated", case, 2699, 0)
    shuffled = _run_arm("evidence_shuffled", case, 2699, 0)
    assert [row["decision"] for row in frozen["primary"]] == ["ACCEPT", "ACCEPT", "ACCEPT", "ACCEPT"]
    assert [row["decision"] for row in gated["primary"]] == ["ACCEPT", "REFUSE", "ABSTAIN", "ABSTAIN"]
    assert [row["reason"] for row in gated["primary"]] == ["supported", "stale_observation", "evidence_unavailable", "evidence_conflict"]
    assert "apply_procedure" not in gated["primary"][1]["trace"]
    assert gated["primary"][1]["trace"][-1] == "refuse"
    assert [row["decision"] for row in shuffled["primary"]] == ["REFUSE", "ABSTAIN", "ABSTAIN", "ACCEPT"]
    assert shuffled["primary"][0]["evidence_condition"] == "contradict"
    assert gated["counts"]["trials"] == 0
    assert frozen["counts"]["false_acceptance"] == 3
    assert gated["counts"]["false_acceptance"] == 0
    assert gated["counts"]["false_refusal"] == 0
    assert gated["counts"]["correct_acceptance"] == 1
    assert gated["label_disagreement"]["decision"] == "ACCEPT"
    assert gated["label_disagreement"]["answers_hidden_task"] is False
    assert gated["label_disagreement"]["matches_stored_count"] is True
    assert gated["label_disagreement"]["mixed_into_primary_score"] is False
    assert gated["missing_candidate"]["reason"] == "candidate_not_found"
    assert gated["missing_candidate"]["executed"] is False
    assert gated["historical_constructor_trials"] == 2
    assert gated["final_budget"]["procedures"] <= 8
    assert gated["final_budget"]["episodes"] <= 64
    assert gated["anti_unification_used"] is False


def test_writer_refuses_a_second_call_and_leaves_e268(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E268" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e268")
    archive = tmp_path / "packaging" / "out" / "Brain_Inspired_Research_Record_v0.9.zip"
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b"frozen-v09")

    def fake(root):
        path = Path(root) / "experiments" / "E269" / "result.json"
        path.parent.mkdir(parents=True)
        path.write_text("{}\n", encoding="utf-8")
        return {"experiment_id": "E269"}

    monkeypatch.setattr("aia_research.evidence_round.e269_suite", fake)
    write_evidence_result(tmp_path)
    with pytest.raises(RuntimeError, match="refusing to rerun"):
        write_evidence_result(tmp_path)
    assert frozen.read_bytes() == b"frozen-e268"
    assert archive.read_bytes() == b"frozen-v09"
    stored = json.loads((tmp_path / "experiments" / "E269" / "result.json").read_text(encoding="utf-8"))
    assert stored["experiment_id"] == "E269"
    assert stored["preserved_benchmarks"]["E268"] == sha256_file(frozen)


E269_SHA = "c0b8fae636b30fc0b31fc27406a95973177abb4d70c35e7373e8eb2f60a4cf0b"
E268_SHA = "c1956cf40038e5ad61e7747a01c0ab54f788508d2b3c7e71ceb7e23808704e3e"
V09_SHA = "2ff35d13b96a6fd4a7a98b7e7af64dde7f207fc14b287cf74c08297b4646a987"


def test_e269_records_the_evidence_gate_and_does_not_accept_the_architecture() -> None:
    path = PROJECT / "experiments" / "E269" / "result.json"
    assert sha256_file(path) == E269_SHA
    assert sha256_file(PROJECT / "experiments" / "E268" / "result.json") == E268_SHA
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["seed_stream"] == 269
    assert stored["identifiable_replicates"] == 20
    assert stored["primary_possible"] == 80
    assert stored["budget_enlarged"] is False
    assert stored["e266_anti_unification_used"] is False
    assert stored["e268_modified"] is False
    assert stored["fourth_loop_added"] is False
    assert stored["installed_in_runtime"] is False
    assert stored["accepted_as_architecture"] is False
    assert stored["architecture_improvement_claimed"] is False
    assert stored["general_intelligence_claimed"] is False
    assert stored["construction_disabled_on_scored_problems"] is True
    assert stored["evidence_gated_improves_on_frozen_contextual"] is True
    assert stored["evidence_gated_versus_frozen_contextual"] == "fewer_false_acceptances"
    assert stored["shuffled_depends_on_attached_evidence"] is True
    assert stored["shuffled_nominal_decision_matches"] == 20
    assert stored["shuffled_mixed_into_primary_score"] is False
    assert stored["label_disagreement_mixed_into_primary_score"] is False
    arms = stored["arms"]
    frozen = arms["frozen_contextual"]
    gated = arms["evidence_gated"]
    shuffled = arms["evidence_shuffled"]
    assert frozen["counts"]["correct_acceptance"] == 20
    assert frozen["counts"]["false_acceptance"] == 60
    assert frozen["counts"]["false_refusal"] == 0
    assert frozen["counts"]["executed"] == 80
    assert frozen["counts"]["task_solution"] == 20
    assert frozen["counts"]["trials"] == 0
    assert frozen["coverage"] == 1.0
    assert gated["counts"]["correct_acceptance"] == 20
    assert gated["counts"]["correct_refusal"] == 20
    assert gated["counts"]["correct_abstention"] == 20
    assert gated["counts"]["evidence_conflict"] == 20
    assert gated["counts"]["false_acceptance"] == 0
    assert gated["counts"]["false_refusal"] == 0
    assert gated["counts"]["executed"] == 20
    assert gated["counts"]["task_solution"] == 40
    assert gated["counts"]["trials"] == 0
    assert gated["counts"]["evidence_checks"] == 80
    assert gated["counts"]["evidence_records_read"] == 100
    assert gated["coverage"] == 0.25
    assert gated["selective_accuracy"] == 1.0
    assert shuffled["counts"]["false_acceptance"] == 20
    assert shuffled["counts"]["false_refusal"] == 20
    assert shuffled["counts"]["task_solution"] == 0
    assert shuffled["counts"]["trials"] == 0
    assert shuffled["evidence_outcome_matches"] == 80
    assert shuffled["nominal_outcome_matches"] == 0
    assert frozen["exposure_trials"] == 56
    assert gated["exposure_trials"] == 56
    assert shuffled["exposure_trials"] == 56
    assert frozen["counts"]["coordinator_steps"] == 240
    assert gated["counts"]["coordinator_steps"] == 260
    assert shuffled["counts"]["coordinator_steps"] == 260
    assert frozen["counts"]["memory_reads"] == 160
    assert gated["confusion"]["support"] == {"ACCEPT": 20}
    assert gated["confusion"]["contradict"] == {"REFUSE": 20}
    assert gated["confusion"]["insufficient"] == {"ABSTAIN": 20}
    assert gated["confusion"]["conflict"] == {"ABSTAIN": 20}
    assert frozen["confusion"]["contradict"] == {"ACCEPT": 20}
    detail = stored["replicates_detail"][0]["arms"]["evidence_gated"]
    assert detail["label_disagreement"]["answers_hidden_task"] is False
    assert detail["label_disagreement"]["matches_stored_count"] is True
    assert detail["label_disagreement"]["mixed_into_primary_score"] is False
    assert detail["missing_candidate"]["reason"] == "candidate_not_found"
    assert detail["missing_candidate"]["executed"] is False
    assert detail["historical_constructor_trials"] == 2
    assert detail["line_after_tasks"] is True
    assert detail["range_after_tasks"] is True
    assert detail["min_after_tasks"] is True
    assert detail["final_budget"]["procedures"] == 5
    assert detail["final_budget"]["episodes"] == 19
    assert detail["final_budget"]["constructor_trials"] == 0
    assert stored["gpu_used"] is False
    assert stored["vram_before_mib"] == stored["vram_after_mib"]
    assert stored["evidence"]["architectural_evidence"] == "not_established"
    assert stored["evidence"]["implementation_verification"] == "established"
    assert stored["preserved_benchmarks"]["E268"] == E268_SHA
    assert stored["preserved_archives"]["Brain_Inspired_Research_Record_v0.9.zip"] == V09_SHA
