"""E272 guards. The official suite is not called here."""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest

from aia_research.hashing import sha256_file
from aia_research.setpoint_round import write_setpoint_result
from architecture_alpha.objective_relevance import POLICY
from architecture_alpha.setpoint_transfer import (
    OFFICIAL_STREAM,
    _ephemeral,
    _offset_probes,
    _run_part_a,
    _run_part_b,
    generate_case,
    generation_preflight,
    measure_probe_alias,
    propose_parameterized,
    select_parameterized,
)
from architecture_alpha.system import Budget

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "prototypes" / "architecture_alpha" / "setpoint_transfer.py"
BANNED = ("required_operation", "correct_operator", "expected_procedure", "hidden_task_label", "anti_unify", "force_unapproved")
E271_SHA = "a483a1cada22eb625147b63029f62c50c7d1af0c1594f00cc47e441239b54fab"
E272_SHA = "85a567cb78ea0253a10a3535bb3ca0b2e6885f698e94436a2c096baf3d8c2123"
V13_SHA = "f814e80f62f8747044078507d309b043a0d83519d47da01fca402637e2b82d68"


def test_preflight_refuses_scored_streams() -> None:
    for stream in (OFFICIAL_STREAM, 264, 265, 266, 267, 268, 269, 270, 271):
        try:
            generation_preflight(stream, replicates=1)
        except RuntimeError as error:
            assert "official" in str(error)
        else:
            raise AssertionError("scored stream was accepted")
    with pytest.raises(RuntimeError, match="official"):
        generate_case(OFFICIAL_STREAM, 0)


def test_selector_does_not_read_a_direction_key() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    checker = inspect.getsource(select_parameterized)
    proposer = inspect.getsource(propose_parameterized)
    assert list(inspect.signature(select_parameterized).parameters) == ["policy", "facts", "candidates", "probes"]
    assert list(inspect.signature(propose_parameterized).parameters) == ["rows", "setpoint"]
    for banned in BANNED:
        assert banned not in text
        assert banned not in checker
    for token in ("request", "hidden", "direction", "gt", "lt"):
        assert token not in checker
    assert "propose_fresh(" not in proposer
    assert "gt" not in POLICY["text"]
    assert "lt" not in POLICY["text"]
    assert Budget.max_constructor_trials == 4
    assert Budget.max_procedures == 8
    assert Budget.max_episodes == 64
    assert Budget.max_parameter_slots == 4
    assert Budget.max_design_rows == 32


def test_binding_uses_the_numbers_and_ignores_a_planted_name() -> None:
    high = _ephemeral(5.0)
    for item in high:
        item["planted_label"] = "decoy"
    above = select_parameterized(POLICY, {"setpoint": 5.0, "reading": 8.4, "planted_label": "decoy"}, high, _offset_probes(5.0))
    below = select_parameterized(POLICY, {"setpoint": 1.5, "reading": -2.1, "planted_label": "decoy"}, _ephemeral(1.5), _offset_probes(1.5))
    missing = select_parameterized(POLICY, {"setpoint": 5.0, "planted_label": "decoy"}, high, _offset_probes(5.0))
    equal = select_parameterized(POLICY, {"setpoint": 5.0, "reading": 5.0, "planted_label": "decoy"}, high, _offset_probes(5.0))
    conflict = select_parameterized(
        POLICY,
        {"setpoint": 5.0, "reading": 8.4, "other_reading": 1.0, "planted_label": "decoy"},
        high,
        _offset_probes(5.0),
    )
    assert above["key"] == "ephemeral:high"
    assert below["key"] == "ephemeral:low"
    assert missing["reason"] == "objective_evidence_unavailable"
    assert equal["reason"] == "objective_evidence_unavailable"
    assert conflict["reason"] == "objective_evidence_conflict"


def test_near_zero_aliases_only_the_frozen_probes() -> None:
    report = measure_probe_alias()
    assert report["offset_catalog_alias"] == []
    assert report["binding_not_unique"] == []
    assert len(report["frozen_alias"]) == 1
    alias = report["frozen_alias"][0]
    assert alias["condition"] == "above"
    assert alias["above_zero"] is True
    assert alias["below_zero"] is False
    assert abs(alias["setpoint"] - 0.05) < 1e-9


def test_parts_stay_separate_on_a_preflight_replicate() -> None:
    case = generate_case(2729, 0)
    assert case["identifiable"] is True
    assert case["attempt"] == 0
    assert "direction" not in case["request"]
    near = next(spec for spec in case["setpoints"] if spec["band"] == "near_zero")
    assert any(0.0 < value < near["value"] for value in near["query"])
    frozen = _run_part_a("frozen_e271", case, 2729, 0)
    exact = _run_part_a("exact_parameter", case, 2729, 0)
    binding = _run_part_a("parameter_binding", case, 2729, 0)
    shuffled = _run_part_a("binding_shuffled", case, 2729, 0)
    assert frozen["historical_constructor_trials"] == 2
    assert frozen["counts"]["completed_task"] == 0
    assert frozen["counts"]["incorrect_threshold"] == 1
    assert frozen["counts"]["incorrect_execution"] == 1
    assert frozen["counts"]["trials"] == 0
    assert frozen["final_budget"]["procedures"] == 6
    assert frozen["stale"]["reason"] == "stale_observation"
    assert frozen["stale"]["executed"] is False
    assert frozen["stale"]["objective_consulted"] is False
    assert exact["counts"]["completed_task"] == 4
    assert exact["counts"]["correct_unavailable"] == 8
    assert exact["counts"]["incorrect_execution"] == 0
    assert exact["final_budget"]["procedures"] == 8
    assert "2" not in {item.split(":")[-1] for item in exact["stored_names"]}
    assert binding["counts"]["completed_above"] == 6
    assert binding["counts"]["completed_below"] == 6
    assert binding["counts"]["completed_task"] == 12
    assert binding["counts"]["incorrect_execution"] == 0
    assert binding["counts"]["trials"] == 0
    assert binding["final_budget"]["procedures"] == 4
    assert binding["misleading"]["matched"] is True
    assert binding["misleading"]["request_was_an_argument"] is False
    assert binding["invalid_evidence"]["executed"] is False
    assert sum(item["outcome_matches_facts"] for item in shuffled["primary"]) == 30
    assert shuffled["counts"]["completed_task"] == 0
    assert shuffled["counts"]["correctly_handled_decision"] == 6
    retrieval = _run_part_b("retrieval_only", case, 2729, 0)
    constructed = _run_part_b("parameterized_construction", case, 2729, 0)
    fresh = _run_part_b("fresh_construction", case, 2729, 0)
    assert retrieval["counts"]["trials"] == 0
    assert retrieval["counts"]["completed_missing_task"] == 0
    assert retrieval["counts"]["completed_available_task"] == 6
    assert retrieval["counts"]["empty_training_executions"] == 0
    assert retrieval["counts"]["incorrect_execution"] == 0
    assert constructed["counts"]["completed_missing_task"] == 12
    assert constructed["counts"]["empty_training_executions"] == 0
    assert constructed["counts"]["wrong_pivot_executions"] == 0
    assert constructed["counts"]["insufficient_executions"] == 0
    assert constructed["counts"]["reuse_after_break"] == 12
    assert constructed["counts"]["later_sequence_correct"] == 12
    assert constructed["counts"]["approved"] == 12
    assert constructed["counts"]["rejected"] == 6
    assert fresh["counts"]["completed_missing_task"] == 18
    assert fresh["counts"]["empty_training_executions"] == 0
    assert fresh["counts"]["incorrect_execution"] == 0
    held_missing = [
        item
        for item in constructed["primary"]
        if item["band"] != "known" and item["completed_missing_task"]
    ]
    assert len(held_missing) == 8
    assert all(item["reference_supplied_to_proposer"] is False for item in constructed["primary"])
    assert sha256_file(PROJECT / "experiments" / "E271" / "result.json") == E271_SHA


def test_writer_refuses_a_second_call_and_leaves_e271(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E271" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e271")
    archive = tmp_path / "packaging" / "out" / "Brain_Inspired_Research_Record_v1.3.zip"
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b"frozen-v13")

    def fake(root):
        path = Path(root) / "experiments" / "E272" / "result.json"
        path.parent.mkdir(parents=True)
        path.write_text("{}\n", encoding="utf-8")
        return {"experiment_id": "E272"}

    monkeypatch.setattr("aia_research.setpoint_round.e272_suite", fake)
    write_setpoint_result(tmp_path)
    with pytest.raises(RuntimeError, match="refusing to rerun"):
        write_setpoint_result(tmp_path)
    assert frozen.read_bytes() == b"frozen-e271"
    assert archive.read_bytes() == b"frozen-v13"


def test_controller_is_not_imported_by_the_runtime() -> None:
    root = PROJECT / "src" / "aia_research"
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if path.name == "setpoint_round.py":
            assert "setpoint_transfer" in text
            continue
        assert "setpoint_transfer" not in text


def test_e272_records_variable_setpoint_selection_and_construction() -> None:
    path = PROJECT / "experiments" / "E272" / "result.json"
    assert sha256_file(path) == E272_SHA
    assert sha256_file(PROJECT / "experiments" / "E271" / "result.json") == E271_SHA
    assert sha256_file(PROJECT / "packaging" / "out" / "Brain_Inspired_Research_Record_v1.3.zip") == V13_SHA
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["seed_stream"] == 272
    assert stored["identifiable_replicates"] == 20
    assert stored["worst_attempt"] == 0
    assert stored["part_a_binding_versus_frozen_e271"] == "more_heldout_tasks_without_more_incorrect_executions"
    assert stored["part_a_binding_improves_on_frozen_e271"] is True
    assert stored["part_b_construction_versus_retrieval"] == "more_heldout_missing_tasks"
    assert stored["part_b_construction_improves_on_retrieval"] is True
    assert stored["parts_combined_into_one_score"] is False
    assert stored["exact_parameter_mixed_into_improvement"] is False
    assert stored["shuffled_mixed_into_improvement"] is False
    assert stored["fresh_mixed_into_part_b_improvement"] is False
    assert stored["architecture_improvement_claimed"] is False
    assert stored["accepted_as_architecture"] is False
    assert stored["general_semantic_understanding_claimed"] is False
    assert stored["selection_uses_a_direction_key"] is False
    assert stored["e271_modified"] is False
    assert stored["e270_modified"] is False
    assert stored["installed_in_runtime"] is False
    assert stored["grammar_expanded"] is False
    assert stored["shuffled_depends_on_attached_facts"] is True
    assert stored["inspection"]["generic_parameter_binding_supported"] is False
    binding = stored["part_a"]["parameter_binding"]["counts"]
    frozen = stored["part_a"]["frozen_e271"]["counts"]
    exact = stored["part_a"]["exact_parameter"]["counts"]
    shuffled = stored["part_a"]["binding_shuffled"]["counts"]
    assert binding["completed_task"] == 240
    assert binding["completed_above"] == 120
    assert binding["completed_below"] == 120
    assert binding["incorrect_execution"] == 0
    assert binding["trials"] == 0
    assert stored["part_a"]["parameter_binding"]["held_out_completed_tasks"] == 160
    assert frozen["completed_task"] == 0
    assert frozen["incorrect_threshold"] == 20
    assert frozen["trials"] == 0
    assert exact["completed_task"] == 80
    assert exact["correct_unavailable"] == 160
    assert shuffled["completed_task"] == 0
    assert shuffled["incorrect_execution"] == 240
    assert stored["part_a"]["binding_shuffled"]["fact_outcome_matches"] == 600
    retrieval = stored["part_b"]["retrieval_only"]["counts"]
    constructed = stored["part_b"]["parameterized_construction"]["counts"]
    fresh = stored["part_b"]["fresh_construction"]["counts"]
    assert retrieval["completed_missing_task"] == 0
    assert retrieval["trials"] == 0
    assert retrieval["empty_training_executions"] == 0
    assert constructed["completed_missing_task"] == 240
    assert constructed["empty_training_executions"] == 0
    assert constructed["wrong_pivot_executions"] == 0
    assert constructed["reuse_after_break"] == 240
    assert constructed["approved"] == 240
    assert stored["part_b"]["parameterized_construction"]["held_out_completed_tasks"] == 160
    assert fresh["completed_missing_task"] == 360
    assert fresh["incorrect_execution"] == 0
