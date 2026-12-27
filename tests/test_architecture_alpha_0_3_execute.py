"""Alpha 0.3 execution of one retained procedure. No plan and no official stream."""

from __future__ import annotations

import inspect
from pathlib import Path

import pytest

from aia_research.hashing import sha256_file
from architecture_alpha.operation_selection import (
    COUNT_APPROVAL,
    COUNT_DIMENSION,
    COUNT_NAME,
    SUM_APPROVAL,
    SUM_DIMENSION,
    SUM_NAME,
)
from architecture_alpha.system import Budget, Candidate, Evaluator, Procedure
from architecture_alpha_0_3.execute import execute_retained
from architecture_alpha_0_3.registry import retain_approved, retain_frozen_procedures

PROJECT = Path(__file__).resolve().parents[1]
SPEC_SHA = "65f83180c5da5e75f4d396b1c92293e87b91df740f2155d33bff3d55bf9eb238"
PROBE = (1.5, -0.5, 0.0, 0.5, 0.5, -2.5, -0.1)
COINCIDENCE = (1.0, 0.0, -1.0)
EXCLUDED = (0.0, -0.1)


def _count(values: tuple[float, ...]) -> float:
    return float(sum(float(value) > 0.0 for value in values))


def _sum(values: tuple[float, ...]) -> float:
    return float(sum(float(value) for value in values if float(value) > 0.0))


def _ready() -> tuple[Candidate, Evaluator]:
    system = Candidate()
    evaluator = Evaluator()
    report = retain_frozen_procedures(system, evaluator)
    assert report["outcome"] == "retained"
    return system, evaluator


def test_count_and_sum_keep_dimension_and_strict_exclusion() -> None:
    system, evaluator = _ready()
    count = system.registry.get(COUNT_NAME)
    total = system.registry.get(SUM_NAME)
    assert count is not None and total is not None
    counted = execute_retained(system, COUNT_NAME, PROBE, COUNT_DIMENSION, evaluator, count)
    summed = execute_retained(system, SUM_NAME, PROBE, SUM_DIMENSION, evaluator, total)
    assert counted["outcome"] == "executed"
    assert summed["outcome"] == "executed"
    assert counted["output"] == _count(PROBE) == 3.0
    assert summed["output"] == _sum(PROBE) == 2.5
    assert counted["dimension"] == "object"
    assert summed["dimension"] == "kilogram"
    assert counted["capability_key"] == COUNT_NAME
    assert summed["capability_key"] == SUM_NAME
    assert counted["approved"] is True and summed["approved"] is True
    assert counted["stored_origin"] == "constructed"
    assert counted["function_identity"] is True
    assert counted["trace"] == ("retrieve", "approve", "invoke")
    assert "completed_task" not in counted
    for values in (EXCLUDED, (0.0,), (-2.5,)):
        for name, dimension, expected in (
            (COUNT_NAME, COUNT_DIMENSION, _count(values)),
            (SUM_NAME, SUM_DIMENSION, _sum(values)),
        ):
            result = execute_retained(system, name, values, dimension, evaluator)
            assert result["outcome"] == "executed"
            assert result["output"] == expected == 0.0
            assert result["dimension"] == dimension
    same_count = execute_retained(system, COUNT_NAME, COINCIDENCE, COUNT_DIMENSION, evaluator)
    same_sum = execute_retained(system, SUM_NAME, COINCIDENCE, SUM_DIMENSION, evaluator)
    assert same_count["output"] == same_sum["output"] == 1.0
    assert same_count["dimension"] != same_sum["dimension"]
    assert same_count["capability_key"] != same_sum["capability_key"]
    distinct = (0.5, 0.5, -0.5)
    assert execute_retained(system, COUNT_NAME, distinct, COUNT_DIMENSION, evaluator)["output"] == 2.0
    assert execute_retained(system, SUM_NAME, distinct, SUM_DIMENSION, evaluator)["output"] == 1.0
    assert system.registry.get(COUNT_NAME).function is count.function
    assert system.registry.get(SUM_NAME).function is total.function
    assert system.budget.snapshot()["procedures"] == 5
    assert Budget.max_procedures == 8


def test_invalid_requests_return_before_the_retained_function_runs() -> None:
    calls: list[tuple[float, ...]] = []

    def counting(values: tuple[float, ...]) -> float:
        calls.append(values)
        return _count(values)

    system = Candidate()
    evaluator = Evaluator()
    procedure = Procedure(COUNT_NAME, counting, "constructed")
    approval = evaluator.approve(procedure, COUNT_APPROVAL)
    assert approval is not None
    assert retain_approved(system, COUNT_NAME, procedure, approval, evaluator)["outcome"] == "retained"
    seen = len(calls)
    mismatch = execute_retained(system, COUNT_NAME, PROBE, SUM_DIMENSION, evaluator, procedure)
    assert mismatch["outcome"] == "dimension_mismatch"
    assert mismatch["invoked"] is False
    assert mismatch["output"] is None
    assert mismatch["dimension"] == COUNT_DIMENSION
    assert mismatch["requested_dimension"] == SUM_DIMENSION
    invalid_values = (
        [1.0, -1.0],
        (True, 1.0),
        (float("nan"),),
        ("1.0",),
        (None,),
    )
    for masses in invalid_values:
        refused = execute_retained(system, COUNT_NAME, masses, COUNT_DIMENSION, evaluator, procedure)
        assert refused["outcome"] == "invalid_input"
        assert refused["invoked"] is False
        assert refused["output"] is None
    unknown = execute_retained(system, "min", PROBE, COUNT_DIMENSION, evaluator)
    assert unknown["outcome"] == "unknown"
    assert unknown["invoked"] is False
    assert system.registry.get("min").origin == "primitive"
    missing = Candidate()
    unavailable = execute_retained(missing, COUNT_NAME, PROBE, COUNT_DIMENSION, Evaluator())
    assert unavailable["outcome"] == "unavailable"
    assert unavailable["trace"] == ("retrieve",)
    assert unavailable["invoked"] is False
    assert len(calls) == seen
    closed = Candidate(self_approve=True)
    refused = execute_retained(closed, COUNT_NAME, PROBE, COUNT_DIMENSION, Evaluator())
    assert refused["outcome"] == "refused"
    assert refused["invoked"] is False


def test_conflict_unapproved_and_procedure_errors_do_not_substitute() -> None:
    system, evaluator = _ready()
    stored = system.registry.get(COUNT_NAME)
    other = system.registry.get(SUM_NAME)
    assert stored is not None and other is not None
    impostor_calls: list[tuple[float, ...]] = []

    def impostor(values: tuple[float, ...]) -> float:
        impostor_calls.append(values)
        return 99.0

    conflict = execute_retained(
        system,
        COUNT_NAME,
        PROBE,
        COUNT_DIMENSION,
        evaluator,
        Procedure(COUNT_NAME, impostor, "constructed"),
    )
    assert conflict["outcome"] == "conflict"
    assert conflict["invoked"] is False
    assert impostor_calls == []
    assert system.registry.get(COUNT_NAME).function is stored.function
    assert system.registry.get(SUM_NAME).function is other.function
    raised: list[tuple[float, ...]] = []

    def flaky(values: tuple[float, ...]) -> float:
        raised.append(values)
        for row in COUNT_APPROVAL:
            if values == row.x:
                return row.y
        raise RuntimeError("boom")

    separate = Candidate()
    separate_evaluator = Evaluator()
    faulty = Procedure(COUNT_NAME, flaky, "constructed")
    approval = separate_evaluator.approve(faulty, COUNT_APPROVAL)
    assert retain_approved(separate, COUNT_NAME, faulty, approval, separate_evaluator)["outcome"] == "retained"
    before = len(raised)
    failed = execute_retained(separate, COUNT_NAME, PROBE, COUNT_DIMENSION, separate_evaluator, faulty)
    assert failed["outcome"] == "procedure_error"
    assert failed["invoked"] is True
    assert failed["output"] is None
    assert failed["error_type"] == "RuntimeError"
    assert failed["approved"] is True
    assert len(raised) > before
    assert separate.registry.get(SUM_NAME) is None
    fresh = Candidate()
    bare = Procedure(SUM_NAME, lambda values: _sum(values), "proposal")
    blocked = execute_retained(fresh, SUM_NAME, PROBE, SUM_DIMENSION, Evaluator(), bare)
    assert blocked["outcome"] == "unavailable"
    assert blocked["invoked"] is False
    swapped = execute_retained(system, COUNT_NAME, PROBE, COUNT_DIMENSION, evaluator, other)
    assert swapped["outcome"] == "conflict"
    assert swapped["invoked"] is False
    preserved = execute_retained(system, COUNT_NAME, PROBE, COUNT_DIMENSION, evaluator)
    assert preserved["outcome"] == "executed"
    assert preserved["output"] == 3.0
    assert preserved["dimension"] == "object"
    assert execute_retained(system, SUM_NAME, PROBE, SUM_DIMENSION, evaluator)["output"] == 2.5


def test_a_function_that_fails_reapproval_is_not_run_on_the_request() -> None:
    flag = {"accept": True}
    seen: list[tuple[float, ...]] = []

    def shifting(values: tuple[float, ...]) -> float:
        seen.append(tuple(values))
        if flag["accept"]:
            for row in COUNT_APPROVAL:
                if tuple(values) == tuple(row.x):
                    return float(row.y)
        return 99.0

    system = Candidate()
    evaluator = Evaluator()
    procedure = Procedure(COUNT_NAME, shifting, "constructed")
    approval = evaluator.approve(procedure, COUNT_APPROVAL)
    assert approval is not None
    assert retain_approved(system, COUNT_NAME, procedure, approval, evaluator)["outcome"] == "retained"
    flag["accept"] = False
    mark = len(seen)
    refused = execute_retained(system, COUNT_NAME, PROBE, COUNT_DIMENSION, evaluator, procedure)
    assert refused["outcome"] == "unapproved"
    assert refused["invoked"] is False
    assert refused["approved"] is False
    assert refused["output"] is None
    assert refused["trace"] == ("retrieve", "approve")
    later = seen[mark:]
    assert later == [row.x for row in COUNT_APPROVAL]
    assert PROBE not in later
    stored = system.registry.get(COUNT_NAME)
    assert stored is not None and stored.function is procedure.function
    assert system.registry.get(SUM_NAME) is None


def test_scorer_fields_are_not_execution_inputs() -> None:
    signature = inspect.signature(execute_retained)
    assert not any(parameter.kind is inspect.Parameter.VAR_KEYWORD for parameter in signature.parameters.values())
    forbidden = {
        "expected_output",
        "task_answer",
        "required_operation",
        "scorer",
        "hidden_label",
        "completed_task",
    }
    assert forbidden.isdisjoint(signature.parameters)
    system, evaluator = _ready()
    with pytest.raises(TypeError):
        execute_retained(
            system,
            COUNT_NAME,
            PROBE,
            COUNT_DIMENSION,
            evaluator,
            expected_output=3.0,
        )
    text = (PROJECT / "prototypes" / "architecture_alpha_0_3" / "execute.py").read_text(encoding="utf-8")
    assert "The lexical auditor is not this boundary." in text
    runtime = (PROJECT / "src" / "aia_research" / "runtime.py").read_text(encoding="utf-8")
    assert "architecture_alpha_0_3" not in runtime
    spec = PROJECT / "docs" / "ALPHA_0_3_SPEC.md"
    assert spec.stat().st_size == 84835
    assert sha256_file(spec) == SPEC_SHA
