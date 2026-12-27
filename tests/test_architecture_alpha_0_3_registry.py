"""Alpha 0.3 retention of the existing count and sum. No official stream is drawn."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from aia_research.hashing import sha256_file
from architecture_alpha.grammar import PREDICATE_NAMES
from architecture_alpha.operation_selection import (
    COUNT_APPROVAL,
    COUNT_DIMENSION,
    COUNT_NAME,
    SUM_APPROVAL,
    SUM_DIMENSION,
    SUM_NAME,
)
from architecture_alpha.system import Approval, Budget, Candidate, Evaluator, PermissionError_, Procedure
from architecture_alpha_0_3.audit import ControllerViewError, audit_controller_view
from architecture_alpha_0_3.registry import retain_approved, retain_frozen_procedures

PROJECT = Path(__file__).resolve().parents[1]
SPEC_SHA = "65f83180c5da5e75f4d396b1c92293e87b91df740f2155d33bff3d55bf9eb238"
PACKAGE = PROJECT / "prototypes" / "architecture_alpha_0_3"
PROBE = (1.5, -0.5, 0.0, 0.5, 0.5, -2.5, -0.1)
COINCIDENCE = (1.0, 0.0, -1.0)
DISTINCT = (0.5, 0.5, -0.5)


def _count(values: tuple[float, ...]) -> float:
    return float(sum(float(value) > 0.0 for value in values))


def _sum(values: tuple[float, ...]) -> float:
    return float(sum(float(value) for value in values if float(value) > 0.0))


def _calls(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            found.add(node.func.attr)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            found.add(node.func.id)
    return found


def test_frozen_count_and_sum_are_approved_and_retained() -> None:
    system = Candidate()
    evaluator = Evaluator()
    before = system.registry.get("min")
    report = retain_frozen_procedures(system, evaluator)
    assert report["outcome"] == "retained"
    assert report["source"] == "frozen_existing"
    assert report["self_approve"] is False
    assert report["range_present"] is False
    assert report["retained_through_break"] is True
    assert report["snapshot"] == {
        "episodes": 0,
        "procedures": 5,
        "slots": 0,
        "design_rows": 0,
        "fits": 0,
        "constructor_trials": 0,
    }
    assert system.registry.get("min") is before
    assert system.registry.get("range") is None
    rows = {record["capability"]: record for record in report["procedures"]}
    assert set(rows) == {COUNT_NAME, SUM_NAME}
    for name, dimension in ((COUNT_NAME, COUNT_DIMENSION), (SUM_NAME, SUM_DIMENSION)):
        record = rows[name]
        stored = system.registry.get(name)
        assert stored is not None
        assert record["outcome"] == "retained"
        assert record["approved"] is True
        assert record["retained"] is True
        assert record["source"] == "frozen_existing"
        assert record["dimension"] == dimension
        assert record["stored_origin"] == "constructed"
        assert record["stored_name"] == name
        assert record["procedure_name"] == name
        assert record["function_identity"] is True
        assert stored.function is not None
        assert stored.origin == "constructed"
        assert stored.name == name
    count = system.registry.get(COUNT_NAME)
    total = system.registry.get(SUM_NAME)
    assert count is not None and total is not None
    assert count.function is not total.function
    assert count.predict(PROBE) == _count(PROBE) == 3.0
    assert total.predict(PROBE) == _sum(PROBE) == 2.5
    assert count.predict((0.0, -0.1)) == total.predict((0.0, -0.1)) == 0.0
    assert count.predict(COINCIDENCE) == total.predict(COINCIDENCE) == 1.0
    assert count.predict(DISTINCT) == _count(DISTINCT) == 2.0
    assert total.predict(DISTINCT) == _sum(DISTINCT) == 1.0
    for procedure_name, rows_ok, rows_other in (
        (COUNT_NAME, COUNT_APPROVAL, SUM_APPROVAL),
        (SUM_NAME, SUM_APPROVAL, COUNT_APPROVAL),
    ):
        stored = system.registry.get(procedure_name)
        assert stored is not None
        for row in rows_ok:
            assert stored.predict(row.x) == row.y
        assert evaluator.approve(stored, rows_ok) is not None
        assert evaluator.approve(stored, rows_other) is None
    again = retain_frozen_procedures(system, evaluator)
    assert again["snapshot"]["procedures"] == 5
    assert all(record["outcome"] == "conflict" for record in again["procedures"])
    assert system.registry.get(COUNT_NAME).function is count.function
    assert system.registry.get(SUM_NAME).function is total.function
    assert Budget.max_episodes == 64
    assert Budget.max_procedures == 8
    assert Budget.max_parameter_slots == 4
    assert Budget.max_design_rows == 32
    assert Budget.max_constructor_trials == 4
    assert PREDICATE_NAMES == ("gt0", "lt0", "eq0", "ne0", "gt1", "lt1")
    assert system.self_approve is False


def test_rejection_conflict_and_a_foreign_token_do_not_replace_memory() -> None:
    system = Candidate()
    evaluator = Evaluator()
    wrong = Procedure(COUNT_NAME, lambda values: 0.0, "proposal")
    assert evaluator.approve(wrong, COUNT_APPROVAL) is None
    rejected = retain_approved(system, COUNT_NAME, wrong, None, evaluator)
    assert rejected["outcome"] == "rejected"
    assert rejected["retained"] is False
    assert system.registry.get(COUNT_NAME) is None
    assert system.budget.snapshot()["procedures"] == 3
    retain_frozen_procedures(system, evaluator)
    count = system.registry.get(COUNT_NAME)
    assert count is not None
    procedures = system.budget.snapshot()["procedures"]
    stored_before = count.function
    second = retain_approved(system, COUNT_NAME, count, evaluator.approve(count, COUNT_APPROVAL), evaluator)
    third = retain_approved(system, COUNT_NAME, count, evaluator.approve(count, COUNT_APPROVAL), evaluator)
    assert second == third
    assert second["outcome"] == "already_retained"
    assert second["function_identity"] is True
    assert system.budget.snapshot()["procedures"] == procedures
    assert system.registry.get(COUNT_NAME).function is stored_before
    primitive = system.registry.get("min")
    assert primitive is not None
    conflict = retain_approved(
        system,
        "min",
        count,
        evaluator.approve(count, COUNT_APPROVAL),
        evaluator,
    )
    assert conflict["outcome"] == "conflict"
    assert conflict["retained"] is False
    assert conflict["function_identity"] is False
    assert system.registry.get("min") is primitive
    assert system.registry.get("min").function is primitive.function
    fresh = Candidate()
    fresh_evaluator = Evaluator()
    intruder = Procedure("threshold:count:gt:0", lambda values: 1.0, "proposal")
    with pytest.raises(PermissionError_):
        fresh.registry.retain(COUNT_NAME, intruder, Approval(object()), fresh_evaluator)
    assert fresh.registry.get(COUNT_NAME) is None
    assert fresh.budget.snapshot()["procedures"] == 3
    closed = Candidate(self_approve=True)
    refused = retain_frozen_procedures(closed, Evaluator())
    assert refused["outcome"] == "refused"
    assert refused["procedures"] == ()
    assert closed.registry.get(COUNT_NAME) is None
    assert closed.budget.snapshot()["procedures"] == 3
    assert closed.self_approve is True


def test_stage_boundaries_and_the_auditor_denylist_stay_in_place() -> None:
    runtime = (PROJECT / "src" / "aia_research" / "runtime.py").read_text(encoding="utf-8")
    cli = (PROJECT / "src" / "aia_research" / "cli.py").read_text(encoding="utf-8")
    assert "architecture_alpha_0_3" not in runtime
    assert "architecture_alpha_0_3" not in cli
    source = (PACKAGE / "registry.py").read_text(encoding="utf-8")
    calls = _calls(PACKAGE / "registry.py")
    assert "develop" not in calls
    assert "note_trial" not in calls
    assert "self_approve = True" not in source
    assert "allowed schema" in (PACKAGE / "audit.py").read_text(encoding="utf-8")
    assert audit_controller_view({"ExpectedOperation": "capacity", "mass_kg": 1.5}) is None
    with pytest.raises(ControllerViewError):
        audit_controller_view({"request": "Evaluate this batch against the receiving system's capacity."})
    spec = PROJECT / "docs" / "ALPHA_0_3_SPEC.md"
    assert spec.stat().st_size == 84835
    assert sha256_file(spec) == SPEC_SHA
