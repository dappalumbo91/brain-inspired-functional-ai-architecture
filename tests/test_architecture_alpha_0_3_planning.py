"""Alpha 0.3 ordered plans and stale-plan invalidation. No official stream."""

from __future__ import annotations

import ast
import inspect
from pathlib import Path

import pytest

from aia_research.hashing import sha256_file
from architecture_alpha.operation_selection import (
    COUNT_APPROVAL,
    COUNT_DIMENSION,
    COUNT_NAME,
    INVENTORY,
    MATERIAL,
    SUM_APPROVAL,
    SUM_DIMENSION,
    SUM_NAME,
    prescribe as frozen_prescribe,
)
from architecture_alpha.system import Budget, Candidate, Evaluator, Procedure
from architecture_alpha_0_3.audit import ControllerViewError
from architecture_alpha_0_3.planning import (
    consider_later_view,
    execute_plan,
    plan_views,
    select_one,
    validate_plan,
)
from architecture_alpha_0_3.registry import retain_approved, retain_frozen_procedures

PROJECT = Path(__file__).resolve().parents[1]
SPEC_SHA = "65f83180c5da5e75f4d396b1c92293e87b91df740f2155d33bff3d55bf9eb238"
PROBE = (1.5, -0.5, 0.0, 0.5, 0.5, -2.5, -0.1)
OTHER = (0.5, 0.5, -0.5)
LATER = (2.0, -3.0)
SUM_STEP = (2.5, -1.0)
COINCIDENCE = (1.0, 0.0, -1.0)


def _count(values: tuple[float, ...]) -> float:
    return float(sum(float(value) > 0.0 for value in values))


def _sum(values: tuple[float, ...]) -> float:
    return float(sum(float(value) for value in values if float(value) > 0.0))


def _balance(triple: tuple[str, str, str]) -> dict[str, str]:
    quantity, unit, transition = triple
    return {"quantity": quantity, "unit": unit, "transition": transition}


def _view(
    values: tuple[float, ...],
    triple: tuple[str, str, str] = INVENTORY,
    *,
    extra_out: tuple[float, ...] = (),
    epoch: str = "current",
    extra_triples: tuple[tuple[str, str, str], ...] = (),
    drop_downstream: bool = False,
    identities: tuple[str, ...] | None = None,
    null_out: bool = False,
) -> dict:
    objects = []
    for index, value in enumerate(values):
        identity = f"b{index}" if identities is None else identities[index]
        objects.append({"identity": identity, "mass_kg": float(value), "in_batch": True})
    for index, value in enumerate(extra_out):
        objects.append({"identity": f"x{index}", "mass_kg": float(value), "in_batch": False})
    if null_out:
        objects.append({"identity": "missing", "mass_kg": None, "in_batch": False})
    view: dict = {"objects": objects}
    if not drop_downstream:
        balances = [_balance(triple), *[_balance(item) for item in extra_triples]]
        view["downstream"] = {"epoch": epoch, "balances": balances}
    return view


def _ready() -> tuple[Candidate, Evaluator]:
    system = Candidate()
    evaluator = Evaluator()
    assert retain_frozen_procedures(system, evaluator)["outcome"] == "retained"
    return system, evaluator


def _install(system: Candidate, evaluator: Evaluator, name: str, rows: tuple, formula, calls: list) -> Procedure:
    def function(values: tuple[float, ...]) -> float:
        calls.append(tuple(values))
        return formula(tuple(values))

    procedure = Procedure(name, function, "constructed")
    approval = evaluator.approve(procedure, rows)
    assert approval is not None
    assert retain_approved(system, name, procedure, approval, evaluator)["outcome"] == "retained"
    return procedure


def _calls_in(source: str, function_name: str) -> set[str]:
    tree = ast.parse(source)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == function_name:
            found = set()
            for child in ast.walk(node):
                if isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute):
                    found.add(child.func.attr)
                elif isinstance(child, ast.Call) and isinstance(child.func, ast.Name):
                    found.add(child.func.id)
            return found
    raise AssertionError(function_name)


def test_single_and_ordered_plans_keep_order_capability_and_dimension() -> None:
    system, evaluator = _ready()
    count_view = _view(PROBE, INVENTORY, extra_out=(4.0,))
    total_view = _view(OTHER, MATERIAL)
    one = plan_views((count_view,))
    assert one["executable"] is True
    assert one["validity"] == "executable"
    assert len(one["steps"]) == 1
    assert one["steps"][0]["position"] == 0
    assert one["steps"][0]["capability_key"] == COUNT_NAME
    assert one["steps"][0]["input_dimension"] == "position"
    assert one["steps"][0]["output_dimension"] == "object"
    assert one["steps"][0]["output_dimension"] == COUNT_DIMENSION
    assert one["steps"][0]["eligible"] is True
    assert one["steps"][0]["status"] == "executable"
    assert one["steps"][0]["masses"] == PROBE
    assert 4.0 not in one["steps"][0]["masses"]
    assert "operation" not in one["steps"][0]
    single = execute_plan(system, one, evaluator)
    assert single["outcome"] == "executed"
    assert single["steps"][0]["output"] == _count(PROBE) == 3.0
    assert single["steps"][0]["dimension"] == "object"
    assert single["steps"][0]["input_dimension"] == "position"
    ordered = plan_views((count_view, total_view))
    assert [step["position"] for step in ordered["steps"]] == [0, 1]
    assert [step["capability_key"] for step in ordered["steps"]] == [COUNT_NAME, SUM_NAME]
    assert ordered["steps"][0]["masses"] == PROBE
    assert ordered["steps"][1]["masses"] == OTHER
    assert ordered["steps"][0]["masses"] is not ordered["steps"][1]["masses"]
    assert ordered["steps"][1]["input_dimension"] == "kilogram"
    assert ordered["steps"][1]["output_dimension"] == "kilogram" == SUM_DIMENSION
    assert ordered["executable"] is True
    report = execute_plan(system, ordered, evaluator)
    assert report["outcome"] == "executed"
    assert report["invoked"] is True
    assert [step["outcome"] for step in report["steps"]] == ["executed", "executed"]
    assert report["steps"][0]["output"] == 3.0
    assert report["steps"][0]["dimension"] == "object"
    assert report["steps"][1]["output"] == _sum(OTHER) == 1.0
    assert report["steps"][1]["dimension"] == "kilogram"
    assert report["steps"][0]["approved"] is True
    assert report["steps"][0]["function_identity"] is True
    assert report["steps"][0]["capability_key"] == COUNT_NAME
    assert "invoke" in report["trace"]
    assert "unavailable" not in report["trace"]
    assert "completed_task" not in report
    assert system.budget.snapshot() == {
        "episodes": 0,
        "procedures": 5,
        "slots": 0,
        "design_rows": 0,
        "fits": 0,
        "constructor_trials": 0,
    }
    assert system.registry.get("range") is None
    count_same = execute_plan(system, plan_views((_view(COINCIDENCE, INVENTORY),)), evaluator)
    sum_same = execute_plan(system, plan_views((_view(COINCIDENCE, MATERIAL),)), evaluator)
    assert count_same["steps"][0]["output"] == sum_same["steps"][0]["output"] == 1.0
    assert count_same["steps"][0]["dimension"] == "object"
    assert sum_same["steps"][0]["dimension"] == "kilogram"
    assert count_same["steps"][0]["capability_key"] != sum_same["steps"][0]["capability_key"]


def test_non_execute_views_stop_the_plan_and_call_nothing() -> None:
    system = Candidate()
    evaluator = Evaluator()
    calls: list[tuple[float, ...]] = []
    _install(system, evaluator, COUNT_NAME, COUNT_APPROVAL, _count, calls)
    seen = len(calls)
    named = {
        "incomplete_measurement": _view((1.0,), INVENTORY, null_out=True),
        "identity_conflict": _view((1.0, 2.0), INVENTORY, identities=("same", "same")),
        "missing_downstream": _view((1.0,), drop_downstream=True),
        "stale_evidence": _view((1.0,), INVENTORY, epoch="previous"),
        "conflicting_units": _view((1.0,), ("other", "liter", "mix")),
        "contradictory_records": _view((1.0,), INVENTORY, extra_triples=(MATERIAL,)),
    }
    expected_decision = {"stale_evidence": "refuse"}
    for reason, view in named.items():
        chosen = select_one(view)
        assert chosen["decision"] == expected_decision.get(reason, "abstain")
        assert chosen["reason"] == reason
        assert chosen["capability_key"] is None
        assert chosen["masses"] is None
        assert chosen["eligible"] is False
        assert chosen["output_dimension"] is None
        plan = plan_views((view,))
        assert plan["executable"] is False
        report = execute_plan(system, plan, evaluator)
        assert report["outcome"] == "not_executable"
        assert report["invoked"] is False
        assert report["trace"] == ()
        assert "unavailable" not in report["trace"]
        assert report["steps"][0]["decision"] == chosen["decision"]
        assert report["steps"][0]["outcome"] != "unavailable"
        assert "completed_task" not in report
    mixed = plan_views((_view(PROBE, INVENTORY), _view(OTHER, MATERIAL, epoch="previous"), "not-a-view"))
    assert len(mixed["steps"]) == 2
    assert mixed["steps"][0]["decision"] == "execute"
    assert mixed["steps"][1]["decision"] == "refuse"
    assert mixed["steps"][1]["reason"] == "stale_evidence"
    assert mixed["executable"] is False
    refused = execute_plan(system, mixed, evaluator)
    assert refused["outcome"] == "not_executable"
    assert refused["reason"] == "stale_evidence"
    assert refused["invoked"] is False
    assert all(step["invoked"] is False for step in refused["steps"])
    assert len(calls) == seen
    recorded: list[dict] = []

    def watch(view: dict) -> dict:
        recorded.append(view)
        return frozen_prescribe(view)

    import architecture_alpha_0_3.planning as planning

    original = planning.prescribe
    planning.prescribe = watch
    try:
        stopped = plan_views(
            (
                _view((1.0,), INVENTORY, epoch="previous"),
                _view(PROBE, INVENTORY),
                _view(OTHER, MATERIAL),
            )
        )
    finally:
        planning.prescribe = original
    assert len(recorded) == 1
    assert len(stopped["steps"]) == 1
    assert stopped["executable"] is False


def test_preflight_rejects_before_any_requested_execution(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_closed(*_args, **_kwargs):
        raise AssertionError("execute_retained ran")

    monkeypatch.setattr("architecture_alpha_0_3.planning.execute_retained", fail_closed)
    system = Candidate()
    evaluator = Evaluator()
    calls: list[tuple[float, ...]] = []
    _install(system, evaluator, COUNT_NAME, COUNT_APPROVAL, _count, calls)
    plan = plan_views((_view(PROBE, INVENTORY), _view(SUM_STEP, MATERIAL)))
    assert plan["executable"] is True
    seen = len(calls)
    missing = execute_plan(system, plan, evaluator)
    assert missing["outcome"] == "unavailable"
    assert missing["affected_step"] == 1
    assert missing["trace"] == ("retrieve", "unavailable")
    assert "invoke" not in missing["trace"]
    assert missing["steps"][0]["outcome"] == "not_run"
    assert missing["steps"][1]["outcome"] == "unavailable"
    assert system.registry.get(SUM_NAME) is None
    assert len(calls) == seen
    ordered = dict(plan)
    ordered["steps"] = (dict(plan["steps"][0]), dict(plan["steps"][1], position=2))
    assert execute_plan(system, ordered, evaluator)["outcome"] == "invalid_order"
    wrong_input = plan_views((_view(PROBE, INVENTORY),))
    wrong_input["steps"][0]["input_dimension"] = "kilogram"
    assert execute_plan(system, wrong_input, evaluator)["outcome"] == "input_dimension_mismatch"
    wrong_output = plan_views((_view(PROBE, INVENTORY),))
    wrong_output["steps"][0]["output_dimension"] = "kilogram"
    assert execute_plan(system, wrong_output, evaluator)["outcome"] == "output_dimension_mismatch"
    blank = plan_views((_view(PROBE, INVENTORY),))
    blank["steps"][0]["masses"] = None
    assert execute_plan(system, blank, evaluator)["outcome"] == "invalid_input"
    listed = plan_views((_view(PROBE, INVENTORY),))
    listed["steps"][0]["masses"] = [1.0, -1.0]
    assert execute_plan(system, listed, evaluator)["outcome"] == "invalid_input"
    swapped = plan_views((_view(PROBE, INVENTORY),))
    swapped["steps"][0]["capability_key"] = SUM_NAME
    swapped["steps"][0]["input_dimension"] = "kilogram"
    swapped["steps"][0]["output_dimension"] = "kilogram"
    changed = execute_plan(system, swapped, evaluator)
    assert changed["outcome"] == "observation_changed"
    assert changed["reason"] == "capability_changed"
    assert changed["steps"][0]["invoked"] is False
    stale = plan_views((_view(PROBE, INVENTORY),))
    stale["steps"][0]["observation"]["downstream"]["epoch"] = "previous"
    withdrawn = execute_plan(system, stale, evaluator)
    assert withdrawn["outcome"] == "observation_changed"
    assert withdrawn["reason"] == "stale_evidence"
    assert len(calls) == seen
    closed = Candidate(self_approve=True)
    assert execute_plan(closed, plan_views((_view(PROBE, INVENTORY),)), evaluator)["outcome"] == "refused"
    flag = {"accept": True}
    shifting: list[tuple[float, ...]] = []

    def moving(values: tuple[float, ...]) -> float:
        shifting.append(tuple(values))
        if flag["accept"]:
            for row in COUNT_APPROVAL:
                if tuple(values) == tuple(row.x):
                    return float(row.y)
        return 99.0

    separate = Candidate()
    separate_evaluator = Evaluator()
    procedure = Procedure(COUNT_NAME, moving, "constructed")
    approval = separate_evaluator.approve(procedure, COUNT_APPROVAL)
    assert retain_approved(separate, COUNT_NAME, procedure, approval, separate_evaluator)["outcome"] == "retained"
    owned = plan_views((_view(PROBE, INVENTORY),))
    flag["accept"] = False
    mark = len(shifting)
    refused = execute_plan(separate, owned, separate_evaluator)
    assert refused["outcome"] == "unapproved"
    assert refused["invoked"] is False
    assert PROBE not in shifting[mark:]
    assert validate_plan(separate, owned, separate_evaluator)["valid"] is False


def test_later_view_invalidates_without_executing_the_new_procedure() -> None:
    import architecture_alpha_0_3.planning as planning

    system = Candidate()
    evaluator = Evaluator()
    count_calls: list[tuple[float, ...]] = []
    sum_calls: list[tuple[float, ...]] = []
    _install(system, evaluator, COUNT_NAME, COUNT_APPROVAL, _count, count_calls)
    _install(system, evaluator, SUM_NAME, SUM_APPROVAL, _sum, sum_calls)
    count_plan = plan_views((_view(PROBE, INVENTORY),))
    sum_plan = plan_views((_view(PROBE, MATERIAL),))
    later_count = _view(LATER, INVENTORY)
    later_sum = _view(LATER, MATERIAL)
    original = planning.execute_retained

    def forbidden(*_args, **_kwargs):
        raise AssertionError("review executed a procedure")

    planning.execute_retained = forbidden
    try:
        same_count = consider_later_view(system, count_plan, later_count)
        other_count = consider_later_view(system, plan_views((_view(PROBE, INVENTORY),)), later_sum)
        same_sum = consider_later_view(system, sum_plan, later_sum)
        other_sum = consider_later_view(system, plan_views((_view(PROBE, MATERIAL),)), later_count)
        stale = consider_later_view(system, plan_views((_view(PROBE, INVENTORY),)), _view(PROBE, INVENTORY, epoch="previous"))
        missing = consider_later_view(system, plan_views((_view(PROBE, INVENTORY),)), _view(PROBE, drop_downstream=True))
        conflicting = consider_later_view(
            system,
            plan_views((_view(PROBE, MATERIAL),)),
            _view(PROBE, INVENTORY, extra_triples=(MATERIAL,)),
        )
    finally:
        planning.execute_retained = original
    assert same_count["disposition"] == "plan_still_supported"
    assert same_count["previous_capability"] == COUNT_NAME
    assert same_count["new_capability"] == COUNT_NAME
    assert same_count["eligible_for_completion"] is True
    assert same_count["executed_during_review"] is False
    assert same_count["plan_revised"] is False
    assert same_count["later_masses"] == LATER
    assert count_plan["steps"][0]["masses"] == PROBE
    assert count_plan["validity"] == "executable"
    kept = execute_plan(system, count_plan, evaluator)
    assert kept["outcome"] == "executed"
    assert kept["steps"][0]["output"] == 3.0
    assert kept["steps"][0]["dimension"] == "object"
    assert LATER not in count_calls
    assert same_sum["disposition"] == "plan_still_supported"
    assert same_sum["new_capability"] == SUM_NAME
    kept_sum = execute_plan(system, sum_plan, evaluator)
    assert kept_sum["steps"][0]["output"] == _sum(PROBE) == 2.5
    assert kept_sum["steps"][0]["dimension"] == "kilogram"
    assert LATER not in sum_calls
    assert other_count["disposition"] == "plan_invalidated"
    assert other_count["reason"] == "later_operation_changed"
    assert other_count["previous_capability"] == COUNT_NAME
    assert other_count["new_capability"] == SUM_NAME
    assert other_count["eligible_for_completion"] is False
    assert other_count["affected_step"] == 0
    assert other_count["plan_revised"] is False
    assert other_count["original_plan"]["steps"][0]["capability_key"] == COUNT_NAME
    fresh_count = plan_views((_view(PROBE, INVENTORY),))
    marked = len(count_calls)
    review = consider_later_view(system, fresh_count, later_sum)
    assert review["disposition"] == "plan_invalidated"
    assert fresh_count["validity"] == "invalid"
    assert fresh_count["steps"][0]["capability_key"] == COUNT_NAME
    denied = execute_plan(system, fresh_count, evaluator)
    assert denied["outcome"] == "invalidated"
    assert denied["invoked"] is False
    assert denied["trace"] == ()
    assert len(count_calls) == marked
    assert LATER not in sum_calls
    fresh_sum = plan_views((_view(PROBE, MATERIAL),))
    sum_mark = len(sum_calls)
    flipped = consider_later_view(system, fresh_sum, later_count)
    assert flipped["disposition"] == "plan_invalidated"
    assert flipped["previous_capability"] == SUM_NAME
    assert flipped["new_capability"] == COUNT_NAME
    assert execute_plan(system, fresh_sum, evaluator)["invoked"] is False
    assert len(sum_calls) == sum_mark
    assert stale["disposition"] == "plan_invalidated"
    assert stale["reason"] == "stale_evidence"
    assert stale["eligible_for_completion"] is False
    assert missing["reason"] == "missing_downstream"
    assert conflicting["reason"] == "contradictory_records"
    done = execute_plan(system, plan_views((_view(PROBE, INVENTORY),)), evaluator)
    assert done["steps"][0]["output"] == 3.0
    planning.execute_retained = forbidden
    try:
        after = consider_later_view(system, done, _view(PROBE, INVENTORY, epoch="previous"))
    finally:
        planning.execute_retained = original
    assert after["disposition"] == "plan_invalidated"
    assert after["reason"] == "stale_evidence"
    assert after["execution_occurred"] is True
    assert after["executed_during_review"] is False
    assert done["steps"][0]["output"] == 3.0
    assert done["plan"]["validity"] == "invalid"
    assert execute_plan(system, done["plan"], evaluator)["invoked"] is False
    assert "completed_task" not in after


def test_a_failed_step_does_not_fall_through_to_the_other_procedure() -> None:
    system = Candidate()
    evaluator = Evaluator()
    raised: list[tuple[float, ...]] = []
    summed: list[tuple[float, ...]] = []

    def flaky(values: tuple[float, ...]) -> float:
        raised.append(tuple(values))
        for row in COUNT_APPROVAL:
            if tuple(values) == tuple(row.x):
                return float(row.y)
        raise RuntimeError("boom")

    def summing(values: tuple[float, ...]) -> float:
        summed.append(tuple(values))
        return _sum(values)

    assert evaluator.approve(Procedure(COUNT_NAME, flaky, "constructed"), COUNT_APPROVAL) is not None
    retain_approved(
        system,
        COUNT_NAME,
        Procedure(COUNT_NAME, flaky, "constructed"),
        evaluator.approve(Procedure(COUNT_NAME, flaky, "constructed"), COUNT_APPROVAL),
        evaluator,
    )
    retain_approved(
        system,
        SUM_NAME,
        Procedure(SUM_NAME, summing, "constructed"),
        evaluator.approve(Procedure(SUM_NAME, summing, "constructed"), SUM_APPROVAL),
        evaluator,
    )
    report = execute_plan(system, plan_views((_view(PROBE, INVENTORY), _view(SUM_STEP, MATERIAL))), evaluator)
    assert report["outcome"] == "procedure_error"
    assert report["steps"][0]["invoked"] is True
    assert report["steps"][0]["output"] is None
    assert report["steps"][0]["error_type"] == "RuntimeError"
    assert report["steps"][1]["outcome"] == "not_run"
    assert report["steps"][1]["invoked"] is False
    assert PROBE in raised
    assert SUM_STEP not in summed
    assert system.registry.get(SUM_NAME).function is not system.registry.get(COUNT_NAME).function


def test_planning_accepts_no_scorer_and_does_not_call_procedures_directly() -> None:
    source = (PROJECT / "prototypes" / "architecture_alpha_0_3" / "planning.py").read_text(encoding="utf-8")
    assert "The output dimension is copied from the predefined DIMENSION map." in source
    assert "It is not inferred from the numeric result or from the accommodation unit." in source
    assert "completed_task" not in source
    assert "adaptive replanning" in source
    forbidden = {
        "expected_output",
        "task_answer",
        "required_operation",
        "scorer",
        "hidden_label",
        "completed_task",
    }
    for function, names in (
        (select_one, ["view"]),
        (plan_views, ["views"]),
        (validate_plan, ["system", "plan", "evaluator"]),
        (execute_plan, ["system", "plan", "evaluator"]),
        (consider_later_view, ["system", "executed", "later_view"]),
    ):
        signature = inspect.signature(function)
        assert list(signature.parameters) == names
        assert not any(parameter.kind is inspect.Parameter.VAR_KEYWORD for parameter in signature.parameters.values())
        assert forbidden.isdisjoint(signature.parameters)
    view = _view(PROBE, INVENTORY)
    with pytest.raises(TypeError):
        plan_views((view,), expected_output=3.0)
    with pytest.raises(ControllerViewError):
        select_one({**view, "note": COUNT_NAME})
    system, evaluator = _ready()
    plan = plan_views((view,))
    plan["expected_output"] = 99.0
    plan["scorer"] = {"value": 99.0, "operation": SUM_NAME}
    report = execute_plan(system, plan, evaluator)
    assert report["steps"][0]["output"] == 3.0
    assert report["steps"][0]["capability_key"] == COUNT_NAME
    assert report["steps"][0]["dimension"] == "object"
    assert "expected_output" not in report
    assert "scorer" not in report
    assert "completed_task" not in report
    module_calls: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            module_calls.add(node.func.attr)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            module_calls.add(node.func.id)
    assert "execute_retained" in module_calls
    assert "predict" not in module_calls
    for name in ("develop", "propose_fresh", "select_capability", "select_parameterized", "note_trial"):
        assert name not in module_calls
    assert "prescribe" not in _calls_in(source, "plan_views")
    assert "select_one" in _calls_in(source, "plan_views")
    assert "execute_retained" in _calls_in(source, "execute_plan")
    assert "execute_retained" not in _calls_in(source, "consider_later_view")
    assert "execute_retained" not in _calls_in(source, "select_one")
    runtime = (PROJECT / "src" / "aia_research" / "runtime.py").read_text(encoding="utf-8")
    assert "architecture_alpha_0_3" not in runtime
    spec = PROJECT / "docs" / "ALPHA_0_3_SPEC.md"
    assert spec.stat().st_size == 84835
    assert sha256_file(spec) == SPEC_SHA
    assert Budget.max_episodes == 64
    assert Budget.max_procedures == 8
    assert Budget.max_parameter_slots == 4
    assert Budget.max_design_rows == 32
    assert Budget.max_constructor_trials == 4
    assert Candidate().self_approve is False
