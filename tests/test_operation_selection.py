"""E274 guards. The official suite is not called here."""

from __future__ import annotations

import json
from pathlib import Path

from aia_research.hashing import sha256_file
from architecture_alpha.e266 import ThresholdTree, _procedure
from architecture_alpha.grammar import PREDICATE_NAMES
from architecture_alpha.operation_selection import (
    COUNT_APPROVAL,
    COUNT_NAME,
    FORBIDDEN_KEYS,
    MATERIAL,
    SUM_NAME,
    _downstream,
    _object,
    _run_arm,
    _selector_outcome,
    audit_view,
    capability_inspection,
    generate_case,
    mechanism_preflight,
    prescribe,
)
from architecture_alpha.system import Budget, Candidate, Evaluator

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "prototypes" / "architecture_alpha" / "operation_selection.py"
E273_SHA = "ace3f23195cb12b31506250229478db9d304fc145f001432f5262e44c90eb4e5"


def test_preflight_refuses_scored_streams() -> None:
    for stream in (274, 264, 265, 266, 267, 268, 269, 270, 271, 272, 273):
        try:
            mechanism_preflight(stream, replicates=1)
        except RuntimeError as error:
            assert "official" in str(error)
        else:
            raise AssertionError("scored stream was accepted")
    try:
        generate_case(274, 0)
    except RuntimeError as error:
        assert "official" in str(error)
    else:
        raise AssertionError("official generator was accepted")


def test_existing_count_and_sum_keep_strict_semantics() -> None:
    report = capability_inspection()
    text = SOURCE.read_text(encoding="utf-8")
    assert report["count_name"] == COUNT_NAME
    assert report["sum_name"] == SUM_NAME
    assert report["probe_count"] == report["probe_count_literal"] == 3.0
    assert report["probe_sum"] == report["probe_sum_literal"] == 2.5
    assert report["zero_excluded_from_sum"] is True
    assert report["count_approved"] is True
    assert report["sum_approved"] is True
    assert report["count_rejected_on_sum_rows"] is True
    assert report["sum_rejected_on_count_rows"] is True
    assert report["predicates"] == PREDICATE_NAMES == ("gt0", "lt0", "eq0", "ne0", "gt1", "lt1")
    assert report["grammar_expanded"] is False
    assert "propose_fresh" not in text
    assert "anti_unify" not in text
    assert "force_unapproved" not in text
    assert Budget.max_constructor_trials == 4
    assert Budget.max_procedures == 8
    assert Budget.max_episodes == 64
    assert Budget.max_parameter_slots == 4
    assert Budget.max_design_rows == 32
    assert sha256_file(PROJECT / "experiments" / "E273" / "result.json") == E273_SHA


def test_selector_uses_the_accommodation_record_and_does_not_substitute() -> None:
    case = generate_case(2749, 0)
    assert case["identifiable"] is True
    selector = _run_arm("evidence_selector", case)
    fixed_count = _run_arm("fixed_count", case)
    fixed_sum = _run_arm("fixed_sum", case)
    shuffled = _run_arm("evidence_shuffled", case)
    request_only = _run_arm("request_only", case)
    by_condition = {row["condition"]: row for row in selector["rows"]}
    assert by_condition["inventory_support"]["completed_task"] is True
    assert by_condition["inventory_support"]["selected"] == COUNT_NAME
    assert by_condition["material_support"]["completed_task"] is True
    assert by_condition["material_support"]["selected"] == SUM_NAME
    assert by_condition["inventory_collision"]["completed_task"] is True
    assert by_condition["material_collision"]["numerical_coincidence"] is False
    assert by_condition["contradictory"]["decision"] == "abstain"
    assert by_condition["missing_downstream"]["decision"] == "abstain"
    assert by_condition["incomplete_measurement"]["decision"] == "abstain"
    assert by_condition["conflicting_units"]["decision"] == "abstain"
    assert by_condition["stale_record"]["decision"] == "refuse"
    assert by_condition["identity_conflict"]["decision"] == "abstain"
    assert by_condition["misleading_inventory"]["text_was_read"] is False
    assert by_condition["request_conflict_material"]["request_in_selector_input"] is False
    assert by_condition["request_conflict_material"]["completed_task"] is True
    assert selector["trials"] == 0
    assert selector["incorrect_executions"] == 0
    assert selector["forbidden_input_keys"] == 0
    assert fixed_count["completed_tasks"] < selector["completed_tasks"]
    assert fixed_sum["completed_tasks"] < selector["completed_tasks"]
    assert shuffled["completed_tasks"] == 0
    assert shuffled["follows_attached_rule"] == len(shuffled["rows"])
    assert any(row["numerical_coincidence"] for row in shuffled["rows"])
    assert request_only["executed"] == 0
    assert all(row["decision"] == "abstain" for row in request_only["rows"])
    material = next(row for row in fixed_count["rows"] if row["condition"] == "material_collision")
    assert material["numerical_coincidence"] is True
    assert material["completed_task"] is False
    assert material["dimensional_mismatch"] is True
    for row in selector["rows"] + shuffled["rows"] + request_only["rows"]:
        assert row["input_forbidden"] == []
    view = {"objects": [_object("a", 1.5, True)], "downstream": _downstream((MATERIAL,)), "request": "ignored"}
    assert prescribe(view)["operation"] == SUM_NAME
    assert "request" not in prescribe(view)["keys"]
    leaked = audit_view({"objects": [], "required_operation": "count"})
    assert leaked["forbidden"] == ["required_operation"]
    assert FORBIDDEN_KEYS
    system = Candidate()
    evaluator = Evaluator()
    program = _procedure(ThresholdTree("count", "gt", 0.0), "existing")
    approval = evaluator.approve(program, COUNT_APPROVAL)
    assert approval is not None
    system.registry.retain(COUNT_NAME, program, approval, evaluator)
    missing = _selector_outcome(system, {"objects": [_object("a", 1.5, True)], "downstream": _downstream((MATERIAL,))}, "evidence_selector")
    assert missing["decision"] == "unavailable"
    assert missing["invoked"] is False
    assert missing["selected"] is None


def test_e274_records_objective_grounded_selection() -> None:
    path = PROJECT / "experiments" / "E274" / "result.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    selector = payload["arms"]["evidence_selector"]
    fixed_count = payload["arms"]["fixed_count"]
    fixed_sum = payload["arms"]["fixed_sum"]
    shuffled = payload["arms"]["evidence_shuffled"]
    request_only = payload["arms"]["request_only"]
    assert sha256_file(path) == "d61fdda64a14367d66b864ee293bd9488656f4f5768012d6f688d785dba545af"
    assert path.stat().st_size == 2488388
    assert payload["identifiable"] == 20
    assert payload["worst_attempt"] == 1
    assert payload["grammar_expanded"] is False
    assert payload["installed_in_runtime"] is False
    assert payload["e273_modified"] is False
    assert payload["e266_abstraction_used"] is False
    assert payload["gpu_used"] is False
    assert payload["preserved_benchmarks"]["E273"] == E273_SHA
    assert selector["completed_tasks"] == 160
    assert selector["incorrect_executions"] == 0
    assert selector["correct_count_selections"] == 80
    assert selector["correct_sum_selections"] == 80
    assert selector["correct_abstention"] == 100
    assert selector["correct_refusal"] == 20
    assert selector["follows_attached_rule"] == 280
    assert selector["trials"] == 0
    assert selector["scored_memory_writes"] == 0
    assert selector.get("numerical_coincidence", 0) == 0
    assert fixed_count["completed_tasks"] == 80
    assert fixed_count["incorrect_executions"] == 180
    assert fixed_count["numerical_coincidence"] == 20
    assert fixed_sum["completed_tasks"] == 80
    assert fixed_sum["incorrect_executions"] == 180
    assert fixed_sum["numerical_coincidence"] == 20
    assert shuffled["completed_tasks"] == 0
    assert shuffled["incorrect_executions"] == 160
    assert shuffled["follows_attached_rule"] == 280
    assert shuffled["numerical_coincidence"] == 40
    assert request_only["executed"] == 0
    assert request_only["completed_tasks"] == 0
    assert request_only["contract_abstentions"] == 280
    assert payload["comparison"]["selector_improves_on_fixed_and_shuffled"] is True
    assert payload["comparison"]["request_only_mixed_into_improvement"] is False
    assert payload["comparison"]["general_semantic_understanding_claimed"] is False
    assert payload["comparison"]["new_reduction_invented"] is False
    assert payload["comparison"]["architecture_improvement_claimed"] is False
    assert payload["data_flow"]["forbidden_key_hits"] == 0
    assert payload["data_flow"]["nonauthoritative_text_reads"] == 0
    assert payload["intact"]["all_prefixes_intact"] is True
