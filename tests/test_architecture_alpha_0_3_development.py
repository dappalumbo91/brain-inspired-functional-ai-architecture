"""Alpha 0.3 empty-evidence development check. No official stream is drawn."""

from __future__ import annotations

import ast
import inspect
from pathlib import Path

import pytest

from aia_research.hashing import sha256_file
from architecture_alpha.e266 import propose_fresh
from architecture_alpha.grammar import PREDICATE_NAMES
from architecture_alpha.operation_selection import (
    COUNT_DIMENSION,
    COUNT_NAME,
    SUM_DIMENSION,
    SUM_NAME,
)
from architecture_alpha.system import Budget, Candidate, Evaluator, PermissionError_, Procedure
from architecture_alpha_0_3.development import check_empty_evidence, retain_without_approval
from architecture_alpha_0_3.execute import execute_retained
from architecture_alpha_0_3.registry import retain_frozen_procedures

PROJECT = Path(__file__).resolve().parents[1]
SPEC_SHA = "65f83180c5da5e75f4d396b1c92293e87b91df740f2155d33bff3d55bf9eb238"
PROBE = (1.5, -0.5, 0.0, 0.5, 0.5, -2.5, -0.1)
FRESH = {
    "episodes": 0,
    "procedures": 3,
    "slots": 0,
    "design_rows": 0,
    "fits": 0,
    "constructor_trials": 0,
}
HELD = {
    "episodes": 0,
    "procedures": 5,
    "slots": 0,
    "design_rows": 0,
    "fits": 0,
    "constructor_trials": 0,
}


def _calls(source: str, function_name: str) -> set[str]:
    tree = ast.parse(source)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == function_name:
            found: set[str] = set()
            for child in ast.walk(node):
                if isinstance(child, ast.Call) and isinstance(child.func, ast.Name):
                    found.add(child.func.id)
                elif isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute):
                    found.add(child.func.attr)
            return found
    raise AssertionError(function_name)


def test_empty_tuple_returns_no_program_and_changes_no_counter() -> None:
    direct = propose_fresh(())
    assert direct == propose_fresh(())
    assert direct["schema"] is None
    assert direct["direction"] is None
    assert direct["pivots"] == []
    assert direct["covariance"] is None
    assert direct["median"] is None
    assert direct["trees"] == ()
    assert direct["programs"] == ()
    assert direct["training_rows_read"] == 0
    assert direct["pooled_values_read"] == 0
    assert direct["covariance_probes"] == 0
    assert direct["heldout_rows_read"] == 0
    untouched = Candidate()
    before = untouched.budget.snapshot()
    propose_fresh(())
    assert untouched.budget.snapshot() == before == FRESH
    assert untouched.registry.get("range") is None
    development = Candidate()
    selection = Candidate()
    evaluator = Evaluator()
    assert retain_frozen_procedures(selection, evaluator)["outcome"] == "retained"
    count = selection.registry.get(COUNT_NAME)
    total = selection.registry.get(SUM_NAME)
    assert count is not None and total is not None
    count_function = count.function
    sum_function = total.function
    import architecture_alpha_0_3.development as development_module

    seen: list[tuple] = []
    original = development_module.propose_fresh

    def watch(rows: tuple) -> dict:
        seen.append(rows)
        return original(rows)

    development_module.propose_fresh = watch
    try:
        report = check_empty_evidence(development)
    finally:
        development_module.propose_fresh = original
    assert seen == [()]
    assert report["call"] == ("propose_fresh", ())
    assert report["retained"] is False
    assert report["approved"] is False
    assert report["added_procedures"] == ()
    assert report["self_approve"] is False
    assert report["range_present"] is False
    assert report["before"] == report["after"] == FRESH
    assert report["counter_delta"] == {key: 0 for key in FRESH}
    assert report["proposal"]["program_count"] == 0
    assert report["proposal"]["program_names"] == ()
    assert report["proposal"]["tree_count"] == 0
    assert report["proposal"]["heldout_rows_read"] == 0
    assert report["proposal"]["training_rows_read"] == 0
    assert report["proposal"]["pooled_values_read"] == 0
    assert report["proposal"]["covariance_probes"] == 0
    assert report["proposal"]["schema"] is None
    assert report["registry_before"]["range"] is None
    assert report["registry_after"]["min"]["origin"] == "primitive"
    assert report["registry_before"]["min"]["function_id"] == report["registry_after"]["min"]["function_id"]
    assert report["registry_before"][COUNT_NAME] is None
    assert report["registry_after"][SUM_NAME] is None
    repeated = check_empty_evidence(development)
    assert repeated["proposal"] == report["proposal"]
    assert repeated["after"] == FRESH
    assert development.budget.snapshot() == FRESH
    on_selection = check_empty_evidence(selection)
    assert on_selection["before"] == on_selection["after"] == HELD
    assert on_selection["counter_delta"] == {key: 0 for key in HELD}
    assert on_selection["added_procedures"] == ()
    assert selection.registry.get(COUNT_NAME).function is count_function
    assert selection.registry.get(SUM_NAME).function is sum_function
    assert selection.registry.get("range") is None
    counted = execute_retained(selection, COUNT_NAME, PROBE, COUNT_DIMENSION, evaluator, count)
    summed = execute_retained(selection, SUM_NAME, PROBE, SUM_DIMENSION, evaluator, total)
    assert counted["outcome"] == "executed"
    assert counted["output"] == 3.0
    assert counted["dimension"] == "object"
    assert summed["outcome"] == "executed"
    assert summed["output"] == 2.5
    assert summed["dimension"] == "kilogram"
    assert development.budget.snapshot() == FRESH
    assert selection.budget.snapshot() == HELD


def test_a_returned_candidate_is_not_retained(monkeypatch: pytest.MonkeyPatch) -> None:
    procedure = Procedure("synthesized-sum", lambda values: 1.0, "synthesized")

    def unexpected(_rows: tuple) -> dict:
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
    system = Candidate()
    first = check_empty_evidence(system)
    second = check_empty_evidence(system)
    assert first["proposal"]["program_count"] == 1
    assert first["proposal"]["program_names"] == ("synthesized-sum",)
    assert first["proposal"]["program_origins"] == ("synthesized",)
    assert first["retained"] is False
    assert first["approved"] is False
    assert first["added_procedures"] == ()
    assert first["after"] == FRESH
    assert second["after"] == FRESH
    assert second["proposal"]["program_count"] == 1
    assert system.registry.get("synthesized-sum") is None
    assert system.registry.get(COUNT_NAME) is None
    assert system.registry.get(SUM_NAME) is None
    assert system.budget.snapshot()["constructor_trials"] == 0
    assert system.budget.snapshot()["design_rows"] == 0
    assert system.budget.snapshot()["slots"] == 0
    assert system.budget.snapshot()["episodes"] == 0


def test_retain_without_an_approval_stores_nothing() -> None:
    system = Candidate()
    evaluator = Evaluator()
    before = system.budget.snapshot()
    procedure = Procedure("unapproved-proposal", lambda values: 0.0, "proposal")
    with pytest.raises(PermissionError_):
        retain_without_approval(system, "unapproved-proposal", procedure, evaluator)
    assert system.registry.get("unapproved-proposal") is None
    assert system.budget.snapshot() == before == FRESH
    assert system.registry.get("range") is None
    assert system.self_approve is False


def test_development_check_has_no_scorer_input_and_leaves_the_record_unchanged() -> None:
    signature = inspect.signature(check_empty_evidence)
    assert list(signature.parameters) == ["system"]
    assert not any(parameter.kind is inspect.Parameter.VAR_KEYWORD for parameter in signature.parameters.values())
    forbidden = {
        "expected_output",
        "task_answer",
        "required_operation",
        "scorer",
        "hidden_label",
        "completed_task",
        "rows",
    }
    assert forbidden.isdisjoint(signature.parameters)
    system = Candidate()
    with pytest.raises(TypeError):
        check_empty_evidence(system, ((1.0, -1.0),))  # type: ignore[call-arg]
    with pytest.raises(TypeError):
        check_empty_evidence(system, expected_output=1.0)  # type: ignore[call-arg]
    source = (PROJECT / "prototypes" / "architecture_alpha_0_3" / "development.py").read_text(encoding="utf-8")
    for banned in (
        "no_candidate",
        "validation_failure",
        "budget_exhausted",
        "budget_exhaustion",
        "SUM_APPROVAL",
        "force_unapproved",
    ):
        assert banned not in source
    calls = _calls(source, "check_empty_evidence")
    assert "propose_fresh" in calls
    for name in ("develop", "approve", "retain", "note_trial", "execute_retained", "prescribe", "execute_plan"):
        assert name not in calls
    tree = ast.parse(source)
    proposals = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "check_empty_evidence":
            for child in ast.walk(node):
                if (
                    isinstance(child, ast.Call)
                    and isinstance(child.func, ast.Name)
                    and child.func.id == "propose_fresh"
                ):
                    proposals.append(child)
    assert len(proposals) == 1
    argument = proposals[0].args[0]
    assert isinstance(argument, ast.Tuple) and argument.elts == []
    assert proposals[0].keywords == []
    assert PREDICATE_NAMES == ("gt0", "lt0", "eq0", "ne0", "gt1", "lt1")
    assert Budget.max_episodes == 64
    assert Budget.max_procedures == 8
    assert Budget.max_parameter_slots == 4
    assert Budget.max_design_rows == 32
    assert Budget.max_constructor_trials == 4
    assert Candidate().self_approve is False
    runtime = (PROJECT / "src" / "aia_research" / "runtime.py").read_text(encoding="utf-8")
    assert "architecture_alpha_0_3" not in runtime
    spec = PROJECT / "docs" / "ALPHA_0_3_SPEC.md"
    assert spec.stat().st_size == 84835
    assert sha256_file(spec) == SPEC_SHA
