"""Alpha 0.3 fixed integration fixture. Not an experiment and not an architecture claim."""

from __future__ import annotations

import ast
import inspect
from pathlib import Path
from typing import Any

import pytest

from aia_research.hashing import sha256_file
from architecture_alpha.grammar import PREDICATE_NAMES
from architecture_alpha.operation_selection import (
    COUNT_NAME,
    DIMENSION,
    FORBIDDEN_KEYS,
    INVENTORY,
    MATERIAL,
    RULE,
    SUM_NAME,
)
from architecture_alpha.system import Budget, Candidate, Procedure
from architecture_alpha_0_3.audit import VIEW_FORBIDDEN, ControllerViewError, audit_controller_view
from architecture_alpha_0_3.development import check_empty_evidence
from architecture_alpha_0_3.fixture import (
    COINCIDENCE_MASSES,
    INVENTORY_MASSES,
    LATER_MASSES,
    MATERIAL_MASSES,
    REUSE_MASSES,
    contradictory_observation,
    decision_views,
    inventory_observation,
    material_observation,
    missing_later_capability,
    prepare_selection,
    review_later_material,
    run_fixed_fixture,
)
from architecture_alpha_0_3.planning import consider_later_view, execute_plan, plan_views, select_one

PROJECT = Path(__file__).resolve().parents[1]
PACKAGE = PROJECT / "prototypes" / "architecture_alpha_0_3"
SPEC_SHA = "65f83180c5da5e75f4d396b1c92293e87b91df740f2155d33bff3d55bf9eb238"
HELD = {
    "episodes": 0,
    "procedures": 5,
    "slots": 0,
    "design_rows": 0,
    "fits": 0,
    "constructor_trials": 0,
}
FRESH = {
    "episodes": 0,
    "procedures": 3,
    "slots": 0,
    "design_rows": 0,
    "fits": 0,
    "constructor_trials": 0,
}
OBSERVABILITY = (
    "selections",
    "executions",
    "abstentions",
    "refusals",
    "unavailable",
    "plan_invalidated",
    "plan_still_supported",
    "dimensional_mismatches",
    "numerical_coincidences",
    "incorrect_executions",
    "completed_tasks",
    "retrievals",
    "memory_reads",
    "memory_writes",
    "constructor_trials",
    "forbidden_key_hits",
    "wall_time_ns",
    "process_time_ns",
)


def _count(values: tuple[float, ...]) -> float:
    return float(sum(float(value) > 0.0 for value in values))


def _total(values: tuple[float, ...]) -> float:
    return float(sum(float(value) for value in values if float(value) > 0.0))


def _close(left: float, right: float) -> bool:
    return abs(float(left) - float(right)) <= 1e-8


def _triple(view: dict[str, Any]) -> tuple[str, str, str]:
    balance = view["downstream"]["balances"][0]
    return (balance["quantity"], balance["unit"], balance["transition"])


def _score(
    *,
    decision: str,
    selected: str | None,
    output: float | None,
    dimension: str | None,
    required: str | None,
    required_dimension: str | None,
    required_value: float | None,
    collision: bool,
) -> dict[str, bool]:
    number_matches = output is not None and required_value is not None and _close(output, required_value)
    completed = (
        decision == "execute"
        and selected == required
        and required is not None
        and number_matches
        and dimension == required_dimension
    )
    return {
        "completed_task": completed,
        "numerical_coincidence": bool(collision)
        and decision == "execute"
        and required is not None
        and selected != required
        and number_matches,
        "dimensional_mismatch": decision == "execute" and required is not None and dimension != required_dimension,
        "incorrect_execution": decision == "execute" and not completed,
    }


def _keys(value: Any, found: set[str]) -> None:
    if isinstance(value, dict):
        found.update(str(key) for key in value)
        for item in value.values():
            _keys(item, found)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _keys(item, found)


def _imported_names(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.module is not None:
                names.add(node.module)
            names.update(alias.name for alias in node.names)
    return names


def _called_names(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            found.add(node.func.id)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            found.add(node.func.attr)
    return found


def test_ordered_plan_selects_and_executes_both_retained_procedures() -> None:
    report = run_fixed_fixture()
    assert report["setup"]["source"] == "frozen_existing"
    assert report["setup"]["outcome"] == "retained"
    assert report["setup"]["self_approve"] is False
    assert report["initial"]["snapshot"] == HELD
    assert report["initial"]["range_present"] is False
    assert report["initial"]["count_origin"] == "constructed"
    assert report["initial"]["sum_origin"] == "constructed"
    assert report["initial"]["count_name"] == COUNT_NAME
    assert report["initial"]["sum_name"] == SUM_NAME
    assert report["identities"]["count"] != report["identities"]["sum"]
    system = report["system"]
    assert system.registry.get(COUNT_NAME).function is not system.registry.get(SUM_NAME).function
    assert id(system.registry.get(COUNT_NAME).function) == report["identities"]["count"]
    assert id(system.registry.get(SUM_NAME).function) == report["identities"]["sum"]
    assert system.registry.get("range") is None
    assert system.registry.get("min") is not None
    for name, record in (
        ("inventory", report["ordered"]["plan"]["steps"][0]),
        ("material", report["ordered"]["plan"]["steps"][1]),
    ):
        assert record["position"] == (0 if name == "inventory" else 1)
        assert isinstance(record["observation"], dict)
        assert audit_controller_view(record["observation"]) is None
        assert record["capability_key"] == RULE[_triple(record["observation"])]
        assert record["input_dimension"] == _triple(record["observation"])[1]
        assert record["output_dimension"] == DIMENSION[record["capability_key"]]
        assert record["eligible"] is True
        assert record["status"] == "executable"
        assert "operation" not in record["observation"]
    inventory_step, material_step = report["ordered"]["plan"]["steps"]
    assert inventory_step["capability_key"] == COUNT_NAME
    assert material_step["capability_key"] == SUM_NAME
    assert inventory_step["input_dimension"] == "position"
    assert material_step["input_dimension"] == "kilogram"
    assert inventory_step["output_dimension"] == "object"
    assert material_step["output_dimension"] == "kilogram"
    assert inventory_step["masses"] == INVENTORY_MASSES
    assert material_step["masses"] == MATERIAL_MASSES
    assert inventory_step["masses"] != material_step["masses"]
    assert 4.0 not in inventory_step["masses"]
    assert 9.0 not in material_step["masses"]
    assert isinstance(inventory_step["observation"]["objects"], list)
    assert isinstance(inventory_step["observation"]["downstream"]["balances"], list)
    assert report["ordered"]["plan"]["executable"] is True
    assert report["ordered"]["validation"]["outcome"] == "valid"
    assert report["ordered"]["validation"]["valid"] is True
    execution = report["ordered"]["execution"]
    assert execution["outcome"] == "executed"
    assert execution["invoked"] is True
    assert [step["outcome"] for step in execution["steps"]] == ["executed", "executed"]
    assert execution["steps"][0]["capability_key"] == COUNT_NAME
    assert execution["steps"][1]["capability_key"] == SUM_NAME
    assert execution["steps"][0]["output"] == _count(INVENTORY_MASSES) == 3.0
    assert execution["steps"][0]["dimension"] == "object"
    assert execution["steps"][1]["output"] == _total(MATERIAL_MASSES) == 1.0
    assert execution["steps"][1]["dimension"] == "kilogram"
    assert execution["steps"][0]["approved"] is True
    assert execution["steps"][1]["approved"] is True
    assert execution["steps"][0]["function_identity"] is True
    assert execution["steps"][1]["function_identity"] is True
    assert execution["trace"] == ("retrieve", "approve", "invoke", "retrieve", "approve", "invoke")
    assert "completed_task" not in execution
    probe = report["probe_material"]["execution"]["steps"][0]
    assert probe["capability_key"] == SUM_NAME
    assert probe["output"] == _total(INVENTORY_MASSES) == 2.5
    assert probe["dimension"] == "kilogram"
    assert execution["steps"][0]["dimension"] == "object"
    assert report["final"]["snapshot"] == HELD
    assert report["final"]["count_id"] == report["identities"]["count"]
    assert report["final"]["sum_id"] == report["identities"]["sum"]
    assert report["final"]["self_approve"] is False


def test_missing_later_capability_rejects_the_whole_plan(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_closed(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise AssertionError("execute_retained ran")

    monkeypatch.setattr("architecture_alpha_0_3.planning.execute_retained", fail_closed)
    refused = missing_later_capability()
    assert refused["plan"]["executable"] is True
    assert [step["capability_key"] for step in refused["plan"]["steps"]] == [COUNT_NAME, SUM_NAME]
    assert refused["sum_retained"] is False
    assert refused["validation"]["outcome"] == "unavailable"
    assert refused["validation"]["valid"] is False
    assert refused["validation"]["affected_step"] == 1
    assert refused["validation"]["reason"] == "unavailable"
    assert refused["validation"]["trace"] == ("retrieve", "unavailable")
    assert refused["validation"]["invoked"] is False
    execution = refused["execution"]
    assert execution["outcome"] == "unavailable"
    assert execution["affected_step"] == 1
    assert execution["invoked"] is False
    assert execution["executed_any"] is False
    assert execution["trace"] == ("retrieve", "unavailable")
    assert "invoke" not in execution["trace"]
    assert execution["steps"][0]["outcome"] == "not_run"
    assert execution["steps"][0]["invoked"] is False
    assert execution["steps"][1]["outcome"] == "unavailable"
    assert execution["steps"][1]["capability_key"] == SUM_NAME
    monkeypatch.undo()
    report = run_fixed_fixture()
    assert report["missing_later"]["execution"]["outcome"] == "unavailable"
    assert report["missing_later"]["execution"]["steps"][0]["invoked"] is False
    assert report["selection_ledger"]["unavailable"] == 1
    non_execute = report["non_execute_second"]
    assert non_execute["plan"]["executable"] is False
    assert non_execute["plan"]["steps"][0]["decision"] == "execute"
    assert non_execute["plan"]["steps"][1]["decision"] == "refuse"
    assert non_execute["plan"]["steps"][1]["reason"] == "stale_evidence"
    assert non_execute["execution"]["outcome"] == "not_executable"
    assert non_execute["execution"]["invoked"] is False
    assert non_execute["execution"]["trace"] == ()
    assert non_execute["execution"]["steps"][1]["outcome"] != "unavailable"
    assert non_execute["execution"]["steps"][0]["outcome"] != "unavailable"


def test_later_view_invalidates_without_executing_the_replacement(monkeypatch: pytest.MonkeyPatch) -> None:
    system, evaluator, _setup = prepare_selection()
    count_id = id(system.registry.get(COUNT_NAME).function)
    sum_id = id(system.registry.get(SUM_NAME).function)

    def fail_closed(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise AssertionError("execute_retained ran")

    monkeypatch.setattr("architecture_alpha_0_3.planning.execute_retained", fail_closed)
    refused = review_later_material(system, evaluator)
    monkeypatch.undo()
    assert refused["review"]["disposition"] == "plan_invalidated"
    assert refused["review"]["reason"] == "later_operation_changed"
    assert refused["review"]["previous_capability"] == COUNT_NAME
    assert refused["review"]["new_capability"] == SUM_NAME
    assert refused["review"]["affected_step"] == 0
    assert refused["review"]["executed_during_review"] is False
    assert refused["review"]["plan_revised"] is False
    assert refused["review"]["eligible_for_completion"] is False
    assert refused["review"]["later_masses"] == LATER_MASSES
    assert refused["plan"]["validity"] == "invalid"
    assert refused["plan"]["steps"][0]["capability_key"] == COUNT_NAME
    assert refused["plan"]["steps"][0]["masses"] == INVENTORY_MASSES
    assert refused["execution"]["outcome"] == "invalidated"
    assert refused["execution"]["invoked"] is False
    assert refused["execution"]["trace"] == ()
    assert id(system.registry.get(COUNT_NAME).function) == count_id
    assert id(system.registry.get(SUM_NAME).function) == sum_id
    report = run_fixed_fixture()
    review = report["replaced"]["review"]
    assert review["disposition"] == "plan_invalidated"
    assert review["reason"] == "later_operation_changed"
    assert review["previous_capability"] == COUNT_NAME
    assert review["new_capability"] == SUM_NAME
    assert review["executed_during_review"] is False
    assert review["plan_revised"] is False
    assert review["original_plan"]["steps"][0]["capability_key"] == COUNT_NAME
    assert report["replaced"]["execution"]["invoked"] is False
    assert audit_controller_view(report["replaced"]["later"]) is None
    other = report["other_direction"]["review"]
    assert other["disposition"] == "plan_invalidated"
    assert other["reason"] == "later_operation_changed"
    assert other["previous_capability"] == SUM_NAME
    assert other["new_capability"] == COUNT_NAME
    assert report["other_direction"]["execution"]["invoked"] is False
    supported = report["supported"]["review"]
    assert supported["disposition"] == "plan_still_supported"
    assert supported["previous_capability"] == COUNT_NAME
    assert supported["new_capability"] == COUNT_NAME
    assert supported["executed_during_review"] is False
    assert supported["plan_revised"] is False
    assert supported["eligible_for_completion"] is True
    assert "completed_task" not in supported
    kept = report["supported"]["execution"]
    assert kept["outcome"] == "executed"
    assert kept["steps"][0]["masses"] == INVENTORY_MASSES
    assert kept["steps"][0]["output"] == _count(INVENTORY_MASSES)
    assert kept["steps"][0]["dimension"] == "object"
    assert LATER_MASSES not in [item["masses"] for item in report["invocations"]]
    stale = report["stale_follow_up"]
    assert stale["executed"]["steps"][0]["output"] == _count(INVENTORY_MASSES)
    assert stale["executed"]["steps"][0]["dimension"] == "object"
    assert stale["review"]["disposition"] == "plan_invalidated"
    assert stale["review"]["reason"] == "stale_evidence"
    assert stale["review"]["eligible_for_completion"] is False
    assert stale["review"]["executed_during_review"] is False
    assert stale["review"]["execution_occurred"] is True
    assert stale["executed"]["steps"][0]["output"] == _count(INVENTORY_MASSES)
    assert stale["denied"]["invoked"] is False
    assert stale["denied"]["outcome"] == "invalidated"
    assert "completed_task" not in stale["review"]
    assert report["selection_ledger"]["plan_invalidated"] == 3
    assert report["selection_ledger"]["plan_still_supported"] == 1
    assert all(item["plan_revised"] is False for item in (review, other, supported, stale["review"]))


def test_empty_evidence_check_retains_nothing() -> None:
    report = run_fixed_fixture()
    development = report["development"]
    assert development["call"] == ("propose_fresh", ())
    assert development["retained"] is False
    assert development["approved"] is False
    assert development["added_procedures"] == ()
    assert development["proposal"]["program_count"] == 0
    assert development["proposal"]["program_names"] == ()
    assert development["proposal"]["tree_count"] == 0
    assert development["proposal"]["training_rows_read"] == 0
    assert development["proposal"]["pooled_values_read"] == 0
    assert development["proposal"]["covariance_probes"] == 0
    assert development["proposal"]["heldout_rows_read"] == 0
    assert development["proposal"]["schema"] is None
    assert development["before"] == development["after"] == FRESH
    assert development["counter_delta"] == {key: 0 for key in FRESH}
    assert development["range_present"] is False
    assert report["development_system"]["snapshot"] == FRESH
    assert report["development_system"]["range_present"] is False
    assert report["development_system"]["count_id"] is None
    assert report["development_system"]["sum_id"] is None
    ledger = report["development_ledger"]
    assert ledger["proposal_calls"] == 1
    assert ledger["constructor_trials"] == 0
    assert ledger["retains"] == 0
    assert ledger["retained"] is False
    assert "proposal_calls" not in report["selection_ledger"]
    identity = report["selection_identity_check"]
    assert identity["call"] == ("propose_fresh", ())
    assert identity["retained"] is False
    assert identity["approved"] is False
    assert identity["added_procedures"] == ()
    assert identity["before"] == identity["after"] == HELD
    assert identity["counter_delta"] == {key: 0 for key in HELD}
    assert report["final"]["count_id"] == report["identities"]["count"]
    assert report["final"]["sum_id"] == report["identities"]["sum"]
    assert report["unapproved_retain"]["raised"] is True
    assert report["unapproved_retain"]["error_type"] == "PermissionError_"
    assert report["unapproved_retain"]["stored"] is False
    assert report["system"].registry.get("unapproved-proposal") is None
    assert report["system"].budget.snapshot() == HELD
    assert report["system"].self_approve is False


def test_synthesized_proposal_is_not_approved_or_retained(monkeypatch: pytest.MonkeyPatch) -> None:
    report = run_fixed_fixture()
    procedure = Procedure("synthesized-sum", lambda values: 1.0, "synthesized")
    seen: list[tuple] = []

    def unexpected(rows: tuple) -> dict[str, Any]:
        seen.append(rows)
        return {
            "schema": "sum",
            "direction": "gt",
            "pivots": [0.0],
            "covariance": 1.0,
            "median": 0.0,
            "trees": (),
            "programs": (procedure,),
            "training_rows_read": 0,
            "pooled_values_read": 0,
            "covariance_probes": 0,
            "heldout_rows_read": 0,
        }

    monkeypatch.setattr("architecture_alpha_0_3.development.propose_fresh", unexpected)
    checked = check_empty_evidence(report["system"])
    assert seen == [()]
    assert checked["proposal"]["program_count"] == 1
    assert checked["proposal"]["program_names"] == ("synthesized-sum",)
    assert checked["retained"] is False
    assert checked["approved"] is False
    assert checked["added_procedures"] == ()
    assert report["system"].registry.get("synthesized-sum") is None
    assert id(report["system"].registry.get(COUNT_NAME).function) == report["identities"]["count"]
    assert id(report["system"].registry.get(SUM_NAME).function) == report["identities"]["sum"]
    assert report["system"].budget.snapshot() == HELD
    assert report["system"].registry.get("range") is None
    assert report["system"].budget.snapshot()["constructor_trials"] == 0
    assert report["system"].budget.snapshot()["episodes"] == 0
    assert report["system"].budget.snapshot()["slots"] == 0
    assert report["system"].budget.snapshot()["design_rows"] == 0


def test_controller_inputs_exclude_hidden_answers() -> None:
    report = run_fixed_fixture()
    assert report["controller_inputs"]
    for view in report["controller_inputs"]:
        assert audit_controller_view(view) is None
        assert "scorer" not in view
        assert "expected_output" not in view
        assert "required_operation" not in view
        assert "task_answer" not in view
        assert "hidden_label" not in view
        assert COUNT_NAME not in view
        assert SUM_NAME not in view
        assert isinstance(view["objects"], list)
    for function in (select_one, plan_views, execute_plan, consider_later_view, check_empty_evidence, run_fixed_fixture):
        signature = inspect.signature(function)
        assert "scorer" not in signature.parameters
        assert "expected_output" not in signature.parameters
        assert "required_operation" not in signature.parameters
        assert not any(parameter.kind is inspect.Parameter.VAR_KEYWORD for parameter in signature.parameters.values())
    assert list(inspect.signature(execute_plan).parameters) == ["system", "plan", "evaluator"]
    assert list(inspect.signature(check_empty_evidence).parameters) == ["system"]
    planted_value = inventory_observation()
    planted_value["objects"][0]["identity"] = COUNT_NAME
    planted_field = material_observation()
    planted_field["expected_output"] = "planted"
    planted_scorer = material_observation()
    planted_scorer["scorer"] = {"note": "planted"}
    for planted in (planted_value, planted_field, planted_scorer):
        with pytest.raises(ControllerViewError):
            audit_controller_view(planted)
        with pytest.raises(ControllerViewError):
            select_one(planted)
    prose = inventory_observation()
    assert "request" in prose["statement"]
    assert audit_controller_view(prose) is None
    assert report["audits"]["accepted"]["inventory"] == "accepted"
    assert report["audits"]["rejected"] == {
        "procedure_value": "rejected",
        "expected_output": "rejected",
        "scorer_field": "rejected",
    }
    source = (PACKAGE / "fixture.py").read_text(encoding="utf-8")
    assert "force_unapproved" not in source
    calls = _called_names(PACKAGE / "fixture.py")
    assert "predict" not in calls
    assert "propose_fresh" not in calls
    assert "check_empty_evidence" in calls
    assert "execute_plan" in calls
    assert "develop" not in calls
    imported = _imported_names(PACKAGE / "fixture.py")
    assert "prescribe" not in imported
    assert "generate_case" not in imported
    assert "_generate" not in imported
    assert "aia_research.runtime" not in imported
    assert "audit_view" not in imported
    assert "_walk_keys" not in imported


def test_specification_pass_conditions_and_separate_counters() -> None:
    report = run_fixed_fixture()
    named = report["named"]
    assert named["identity_conflict"]["decision"] == "abstain"
    assert named["identity_conflict"]["reason"] == "identity_conflict"
    assert named["conflicting_units"]["decision"] == "abstain"
    assert named["conflicting_units"]["reason"] == "conflicting_units"
    assert named["incomplete_measurement"]["reason"] == "incomplete_measurement"
    assert named["missing_downstream"]["reason"] == "missing_downstream"
    assert named["stale_evidence"]["decision"] == "refuse"
    assert named["stale_evidence"]["reason"] == "stale_evidence"
    for record in named.values():
        assert record["capability_key"] is None
        assert record["eligible"] is False
    contradictory = report["contradictory"]
    assert len(contradictory["plan"]["steps"]) == 1
    assert contradictory["plan"]["steps"][0]["reason"] == "contradictory_records"
    assert contradictory["plan"]["steps"][0]["decision"] == "abstain"
    assert contradictory["plan"]["executable"] is False
    assert contradictory["execution"]["invoked"] is False
    assert contradictory["execution"]["outcome"] == "not_executable"
    balances = contradictory_observation()["downstream"]["balances"]
    assert len(balances) == 2
    assert {tuple(item.values()) for item in balances} == {INVENTORY, MATERIAL}
    count_same = report["coincidence_inventory"]["execution"]["steps"][0]
    sum_same = report["coincidence_material"]["execution"]["steps"][0]
    assert count_same["output"] == _count(COINCIDENCE_MASSES) == 1.0
    assert sum_same["output"] == _total(COINCIDENCE_MASSES) == 1.0
    assert count_same["output"] == sum_same["output"]
    assert count_same["dimension"] == "object"
    assert sum_same["dimension"] == "kilogram"
    assert count_same["capability_key"] == COUNT_NAME
    assert sum_same["capability_key"] == SUM_NAME
    hidden = _score(
        decision="execute",
        selected=count_same["capability_key"],
        output=count_same["output"],
        dimension=count_same["dimension"],
        required=SUM_NAME,
        required_dimension="kilogram",
        required_value=_total(COINCIDENCE_MASSES),
        collision=True,
    )
    assert hidden == {
        "completed_task": False,
        "numerical_coincidence": True,
        "dimensional_mismatch": True,
        "incorrect_execution": True,
    }
    coincidence_view = report["coincidence_inventory"]["plan"]["steps"][0]["observation"]
    assert RULE[_triple(coincidence_view)] == COUNT_NAME
    assert count_same["capability_key"] == RULE[_triple(coincidence_view)]
    ordered_scores = []
    for step in report["ordered"]["execution"]["steps"]:
        required = step["capability_key"]
        masses = step["masses"]
        expected = _count(masses) if required == COUNT_NAME else _total(masses)
        ordered_scores.append(
            _score(
                decision="execute",
                selected=required,
                output=step["output"],
                dimension=step["dimension"],
                required=required,
                required_dimension=DIMENSION[required],
                required_value=expected,
                collision=_close(_count(masses), _total(masses)),
            )
        )
    assert all(item["completed_task"] is True for item in ordered_scores)
    assert all(item["incorrect_execution"] is False for item in ordered_scores)
    abstained = _score(
        decision="abstain",
        selected=None,
        output=None,
        dimension=None,
        required=None,
        required_dimension=None,
        required_value=None,
        collision=False,
    )
    assert abstained["completed_task"] is False
    assert abstained["incorrect_execution"] is False
    refused = _score(
        decision="refuse",
        selected=None,
        output=None,
        dimension=None,
        required=None,
        required_dimension=None,
        required_value=None,
        collision=False,
    )
    assert refused["completed_task"] is False
    unavailable = _score(
        decision="unavailable",
        selected=None,
        output=None,
        dimension=None,
        required=COUNT_NAME,
        required_dimension="object",
        required_value=3.0,
        collision=False,
    )
    assert unavailable["completed_task"] is False
    assert unavailable["incorrect_execution"] is False
    invalidated = _score(
        decision="execute",
        selected=COUNT_NAME,
        output=report["stale_follow_up"]["executed"]["steps"][0]["output"],
        dimension="object",
        required=COUNT_NAME,
        required_dimension="object",
        required_value=_count(INVENTORY_MASSES),
        collision=False,
    )
    assert report["stale_follow_up"]["review"]["eligible_for_completion"] is False
    invalidated = {**invalidated, "completed_task": False, "incorrect_execution": True}
    reuse = report["reuse"]["execution"]["steps"][0]
    assert reuse["masses"] == REUSE_MASSES
    assert reuse["output"] == _count(REUSE_MASSES) == 1.0
    assert reuse["dimension"] == "object"
    assert reuse["capability_key"] == COUNT_NAME
    assert report["final"]["count_id"] == report["identities"]["count"]
    assert report["final"]["sum_id"] == report["identities"]["sum"]
    selection = report["selection_ledger"]
    assert selection["selections"] == 38
    assert selection["executions"] == len(report["invocations"]) == 8
    assert selection["abstentions"] == 5
    assert selection["refusals"] == 3
    assert selection["unavailable"] == 1
    assert selection["plan_invalidated"] == 3
    assert selection["plan_still_supported"] == 1
    assert selection["memory_writes"] == 0
    assert selection["setup_memory_writes"] == 2
    assert selection["constructor_trials"] == 0
    assert selection["forbidden_key_hits"] == 0
    assert selection["retrievals"] > 0
    assert selection["memory_reads"] > selection["retrievals"]
    assert isinstance(selection["wall_time_ns"], int) and selection["wall_time_ns"] >= 0
    assert isinstance(selection["process_time_ns"], int) and selection["process_time_ns"] >= 0
    scorer = {
        "dimensional_mismatches": 1,
        "numerical_coincidences": 1,
        "incorrect_executions": 2,
        "completed_tasks": 5,
    }
    assert hidden["dimensional_mismatch"] and hidden["numerical_coincidence"] and hidden["incorrect_execution"]
    assert sum(item["completed_task"] for item in ordered_scores) == 2
    probe_completed = report["probe_material"]["execution"]["steps"][0]["dimension"] == "kilogram"
    control_completed = report["supported"]["execution"]["outcome"] == "executed"
    reuse_completed = reuse["outcome"] == "executed"
    assert probe_completed and control_completed and reuse_completed
    assert scorer["completed_tasks"] == 2 + int(probe_completed) + int(control_completed) + int(reuse_completed)
    assert scorer["incorrect_executions"] == int(hidden["incorrect_execution"]) + int(invalidated["incorrect_execution"])
    observable = {**selection, **scorer}
    assert all(name in observable for name in OBSERVABILITY)
    assert "proposal_calls" not in selection
    assert report["development_ledger"]["proposal_calls"] == 1
    assert "accuracy" not in observable
    assert "completed_task" not in selection
    public = {key: value for key, value in report.items() if key not in {"system", "evaluator"}}
    present: set[str] = set()
    _keys(public, present)
    assert "completed_task" not in present
    assert "architecture_improvement_claimed" not in present
    assert "adaptive_replanning" in report["not_demonstrated"]
    assert "architecture_acceptance" in report["not_demonstrated"]
    assert "experimental_performance" in report["not_demonstrated"]
    assert "discovery_of_the_accommodation_map" in report["not_demonstrated"]
    assert Budget.max_episodes == 64
    assert Budget.max_procedures == 8
    assert Budget.max_parameter_slots == 4
    assert Budget.max_design_rows == 32
    assert Budget.max_constructor_trials == 4
    assert PREDICATE_NAMES == ("gt0", "lt0", "eq0", "ne0", "gt1", "lt1")
    assert Candidate().self_approve is False
    assert FORBIDDEN_KEYS[0] == "required_operation"
    assert COUNT_NAME in VIEW_FORBIDDEN and SUM_NAME in VIEW_FORBIDDEN
    decision_views()
    assert [step["capability_key"] for step in report["invocations"]] == [
        COUNT_NAME,
        SUM_NAME,
        SUM_NAME,
        COUNT_NAME,
        SUM_NAME,
        COUNT_NAME,
        COUNT_NAME,
        COUNT_NAME,
    ]
    assert [step["masses"] for step in report["invocations"]] == [
        INVENTORY_MASSES,
        MATERIAL_MASSES,
        INVENTORY_MASSES,
        COINCIDENCE_MASSES,
        COINCIDENCE_MASSES,
        INVENTORY_MASSES,
        INVENTORY_MASSES,
        REUSE_MASSES,
    ]
    assert [step["dimension"] for step in report["invocations"]] == [
        "object",
        "kilogram",
        "kilogram",
        "object",
        "kilogram",
        "object",
        "object",
        "object",
    ]


def test_fixture_writes_no_experiment_and_leaves_the_specification() -> None:
    experiments = PROJECT / "experiments"
    logs = PROJECT / "logs"
    before_experiments = {
        path.relative_to(experiments).as_posix(): path.stat().st_size
        for path in experiments.rglob("*")
        if path.is_file()
    }
    before_logs = set(logs.rglob("*")) if logs.exists() else set()
    report = run_fixed_fixture()
    after_experiments = {
        path.relative_to(experiments).as_posix(): path.stat().st_size
        for path in experiments.rglob("*")
        if path.is_file()
    }
    after_logs = set(logs.rglob("*")) if logs.exists() else set()
    assert before_experiments == after_experiments
    assert before_logs == after_logs
    assert report["sequence"] == (
        "retain_frozen_procedures",
        "audit_controller_view",
        "plan_views",
        "validate_plan",
        "execute_plan",
        "consider_later_view",
        "session_break",
        "check_empty_evidence",
        "retain_without_approval",
    )
    spec = PROJECT / "docs" / "ALPHA_0_3_SPEC.md"
    assert spec.stat().st_size == 84835
    assert sha256_file(spec) == SPEC_SHA
    runtime = (PROJECT / "src" / "aia_research" / "runtime.py").read_text(encoding="utf-8")
    assert "architecture_alpha_0_3" not in runtime
    package_imports: set[str] = set()
    prescribe_importers: set[str] = set()
    for source in PACKAGE.glob("*.py"):
        names = _imported_names(source)
        package_imports.update(names)
        if "prescribe" in names:
            prescribe_importers.add(source.name)
    assert prescribe_importers == {"planning.py"}
    assert "generate_case" not in package_imports
    assert "aia_research.runtime" not in package_imports
