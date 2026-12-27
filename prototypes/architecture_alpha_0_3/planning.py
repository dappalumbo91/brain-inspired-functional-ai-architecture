"""Order prescribed views and invalidate a plan when a later view disagrees.

`select_one` audits a controller view and then calls the frozen `prescribe`.
It does not reimplement that rule. `plan_views` keeps the authored order and
stops at the first view that does not execute. `execute_plan` runs a plan
only after every step passes validation, and only through `execute_retained`.

The output dimension is copied from the predefined DIMENSION map. It is not inferred from the numeric result or from the accommodation unit. The input dimension is the unit of the predefined triple that RULE maps to the prescribed capability.

A later view can invalidate a plan. This module does not revise the plan
and it does not call the newly prescribed procedure. Invalidation is not
adaptive replanning.

The lexical auditor checks the controller view it is given. It is not an
information-flow boundary. These functions accept no scorer record.
"""

from __future__ import annotations

import copy
import math
from typing import Any

from architecture_alpha.operation_selection import (
    COUNT_APPROVAL,
    COUNT_NAME,
    DIMENSION,
    INVENTORY,
    MATERIAL,
    RULE,
    SUM_APPROVAL,
    SUM_NAME,
    prescribe,
)
from architecture_alpha.system import Candidate, Evaluator, Procedure
from architecture_alpha_0_3.audit import audit_controller_view
from architecture_alpha_0_3.execute import execute_retained

_CONTRACTS = {
    COUNT_NAME: COUNT_APPROVAL,
    SUM_NAME: SUM_APPROVAL,
}
_INPUT_UNIT = {
    RULE[INVENTORY]: INVENTORY[1],
    RULE[MATERIAL]: MATERIAL[1],
}
assert _INPUT_UNIT[COUNT_NAME] == "position"
assert _INPUT_UNIT[SUM_NAME] == "kilogram"
assert DIMENSION[COUNT_NAME] == "object"
assert DIMENSION[SUM_NAME] == "kilogram"


def _finite_number(item: object) -> bool:
    if isinstance(item, bool) or not isinstance(item, (int, float)):
        return False
    return math.isfinite(item)


def _masses_ok(masses: object) -> bool:
    if not isinstance(masses, tuple):
        return False
    return all(_finite_number(item) for item in masses)


def _masses_from_view(view: dict[str, Any]) -> tuple[float, ...]:
    return tuple(float(item["mass_kg"]) for item in view["objects"] if item["in_batch"])


def _validation(
    outcome: str,
    trace: tuple[str, ...],
    *,
    reason: str | None = None,
    affected_step: int | None = None,
    checks: tuple[str, ...] = (),
) -> dict[str, Any]:
    return {
        "outcome": outcome,
        "valid": outcome == "valid",
        "approved": outcome == "valid",
        "reason": reason,
        "affected_step": affected_step,
        "trace": trace,
        "checks": checks,
        "invoked": False,
    }


def select_one(view: dict[str, Any]) -> dict[str, Any]:
    """Audit one controller view, then map `prescribe` onto one record.

    The returned record is not the raw `prescribe` dict. `capability_key`
    is copied from `operation` only when the decision is `execute`.
    """

    if not isinstance(view, dict):
        raise TypeError("controller view must be a dict")
    audit_controller_view(view)
    prescribed = prescribe(view)
    decision = prescribed["decision"]
    capability = prescribed["operation"] if decision == "execute" else None
    if decision == "execute":
        input_dimension = _INPUT_UNIT[capability]
        output_dimension = DIMENSION[capability]
        masses: tuple[float, ...] | None = _masses_from_view(view)
        status = "executable"
        eligible = True
    else:
        input_dimension = None
        output_dimension = None
        masses = None
        status = decision
        eligible = False
    return {
        "decision": decision,
        "capability_key": capability,
        "reason": prescribed["reason"],
        "keys_read": tuple(prescribed["keys"]),
        "masses": masses,
        "input_dimension": input_dimension,
        "output_dimension": output_dimension,
        "eligible": eligible,
        "status": status,
    }


def plan_views(views: tuple[dict[str, Any], ...]) -> dict[str, Any]:
    """Select each view in order and stop at the first non-executing view.

    The fixture authors the order. This is not a search. Each step keeps
    the mass tuple of its own view.
    """

    if not isinstance(views, tuple):
        raise TypeError("views must be a tuple")
    steps: list[dict[str, Any]] = []
    for index, view in enumerate(views):
        chosen = select_one(view)
        chosen["position"] = index
        chosen["observation"] = copy.deepcopy(view)
        steps.append(chosen)
        if chosen["decision"] != "execute":
            break
    executable = bool(steps) and all(step["decision"] == "execute" for step in steps)
    return {
        "steps": tuple(steps),
        "executable": executable,
        "validity": "executable" if executable else "not_executable",
        "invalidation": None,
    }


def _positions_ok(steps: tuple[Any, ...]) -> int | None:
    for index, step in enumerate(steps):
        if not isinstance(step, dict) or step.get("position") != index:
            return index
    return None


def _structural_problem(step: dict[str, Any]) -> str | None:
    if step.get("decision") != "execute":
        return "not_executable"
    capability = step.get("capability_key")
    if not isinstance(capability, str) or capability not in _CONTRACTS:
        return "unknown"
    if step.get("input_dimension") != _INPUT_UNIT[capability]:
        return "input_dimension_mismatch"
    if step.get("output_dimension") != DIMENSION[capability]:
        return "output_dimension_mismatch"
    if not _masses_ok(step.get("masses")):
        return "invalid_input"
    if not isinstance(step.get("observation"), dict):
        return "missing_observation"
    return None


def _observation_problem(step: dict[str, Any]) -> str | None:
    confirmed = select_one(step["observation"])
    if confirmed["decision"] != "execute":
        return str(confirmed["reason"])
    if confirmed["capability_key"] != step["capability_key"]:
        return "capability_changed"
    if confirmed["masses"] != step["masses"]:
        return "masses_changed"
    return None


def validate_plan(system: Candidate, plan: dict[str, Any], evaluator: Evaluator) -> dict[str, Any]:
    """Check the whole plan before any requested execution.

    Approval rows may be read by `Evaluator.approve` only after every
    structural check has passed. A failing check returns before
    `execute_retained`.
    """

    checks: list[str] = []
    if not isinstance(plan, dict):
        return _validation("invalid_plan", ())
    steps = plan.get("steps")
    executable = plan.get("executable")
    if not isinstance(steps, tuple) or not isinstance(executable, bool):
        return _validation("invalid_plan", ())
    checks.append("shape")
    if plan.get("validity") == "invalid" or plan.get("invalidation") is not None:
        return _validation("invalidated", (), checks=tuple(checks))
    checks.append("not_invalidated")
    bad_position = _positions_ok(steps)
    if bad_position is not None:
        return _validation("invalid_order", (), affected_step=bad_position, checks=tuple(checks))
    checks.append("order")
    if executable is not True:
        reason = None
        affected = None
        for step in steps:
            if isinstance(step, dict) and step.get("decision") != "execute":
                reason = step.get("reason")
                position = step.get("position")
                affected = position if isinstance(position, int) else None
                break
        return _validation(
            "not_executable",
            (),
            reason=reason if isinstance(reason, str) else None,
            affected_step=affected,
            checks=tuple(checks),
        )
    checks.append("executable")
    if not steps:
        return _validation("invalid_plan", (), checks=tuple(checks))
    if system.self_approve:
        return _validation("refused", (), checks=tuple(checks))
    checks.append("self_approve")
    for step in steps:
        if not isinstance(step, dict):
            return _validation("invalid_plan", (), checks=tuple(checks))
        problem = _structural_problem(step)
        if problem is not None:
            position = step.get("position")
            affected = position if isinstance(position, int) else None
            return _validation(problem, (), affected_step=affected, reason=problem, checks=tuple(checks))
    checks.append("structure")
    for step in steps:
        problem = _observation_problem(step)
        if problem is not None:
            position = step.get("position")
            affected = position if isinstance(position, int) else None
            return _validation(
                "observation_changed",
                (),
                reason=problem,
                affected_step=affected,
                checks=tuple(checks),
            )
    checks.append("observation")
    stored_rows: list[Procedure] = []
    for step in steps:
        capability = step["capability_key"]
        stored = system.registry.get(capability)
        position = step.get("position")
        affected = position if isinstance(position, int) else None
        if stored is None:
            return _validation(
                "unavailable",
                ("retrieve", "unavailable"),
                affected_step=affected,
                reason="unavailable",
                checks=tuple(checks),
            )
        if stored.origin != "constructed" or stored.name != capability:
            return _validation(
                "unapproved",
                ("retrieve",),
                affected_step=affected,
                reason="unapproved",
                checks=tuple(checks),
            )
        stored_rows.append(stored)
    checks.append("retained")
    for step, stored in zip(steps, stored_rows, strict=True):
        capability = step["capability_key"]
        if evaluator.approve(stored, _CONTRACTS[capability]) is None:
            position = step.get("position")
            affected = position if isinstance(position, int) else None
            return _validation(
                "unapproved",
                ("retrieve", "approve"),
                affected_step=affected,
                reason="unapproved",
                checks=tuple(checks),
            )
    checks.append("approved")
    return _validation("valid", ("retrieve", "approve"), checks=tuple(checks))


def _idle_steps(plan: dict[str, Any] | object, outcome: str, affected_step: int | None) -> tuple[dict[str, Any], ...]:
    if not isinstance(plan, dict) or not isinstance(plan.get("steps"), tuple):
        return ()
    rows = []
    for step in plan["steps"]:
        if not isinstance(step, dict):
            continue
        position = step.get("position")
        if outcome == "not_executable":
            step_outcome = "not_run"
        elif position == affected_step:
            step_outcome = outcome
        else:
            step_outcome = "not_run"
        rows.append(
            {
                "position": position,
                "capability_key": step.get("capability_key"),
                "decision": step.get("decision"),
                "reason": step.get("reason"),
                "input_dimension": step.get("input_dimension"),
                "output_dimension": step.get("output_dimension"),
                "eligible": step.get("eligible"),
                "status": step.get("status"),
                "masses": step.get("masses"),
                "output": None,
                "dimension": None,
                "invoked": False,
                "approved": False,
                "outcome": step_outcome,
                "trace": (),
                "error_type": None,
                "function_identity": False,
            }
        )
    return tuple(rows)


def _executed_step(step: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    return {
        "position": step.get("position"),
        "capability_key": result["capability_key"],
        "decision": step.get("decision"),
        "reason": step.get("reason"),
        "input_dimension": step.get("input_dimension"),
        "output_dimension": result["dimension"],
        "eligible": step.get("eligible"),
        "status": step.get("status"),
        "masses": result["masses"] if result["outcome"] == "executed" else step.get("masses"),
        "output": result["output"],
        "dimension": result["dimension"],
        "invoked": result["invoked"],
        "approved": result["approved"],
        "outcome": result["outcome"],
        "trace": result["trace"],
        "error_type": result["error_type"],
        "function_identity": result["function_identity"],
    }


def _not_run(step: dict[str, Any]) -> dict[str, Any]:
    return {
        "position": step.get("position"),
        "capability_key": step.get("capability_key"),
        "decision": step.get("decision"),
        "reason": step.get("reason"),
        "input_dimension": step.get("input_dimension"),
        "output_dimension": step.get("output_dimension"),
        "eligible": step.get("eligible"),
        "status": step.get("status"),
        "masses": step.get("masses"),
        "output": None,
        "dimension": None,
        "invoked": False,
        "approved": False,
        "outcome": "not_run",
        "trace": (),
        "error_type": None,
        "function_identity": False,
    }


def execute_plan(system: Candidate, plan: dict[str, Any], evaluator: Evaluator) -> dict[str, Any]:
    """Execute every step through `execute_retained` when the whole plan is valid.

    The evaluator is the Stage 4 approval authority. It is not a scorer.
    There is no separate mass argument. An invalid plan calls nothing.
    """

    validation = validate_plan(system, plan, evaluator)
    if validation["outcome"] != "valid":
        return {
            "outcome": validation["outcome"],
            "reason": validation["reason"],
            "invoked": False,
            "executed_any": False,
            "executable": plan.get("executable") if isinstance(plan, dict) else None,
            "validity": plan.get("validity") if isinstance(plan, dict) else None,
            "trace": validation["trace"],
            "steps": _idle_steps(plan, validation["outcome"], validation["affected_step"]),
            "validation": validation,
            "plan": plan if isinstance(plan, dict) else None,
            "affected_step": validation["affected_step"],
        }
    results: list[dict[str, Any]] = []
    stopped = False
    failure = None
    for step in plan["steps"]:
        if stopped:
            results.append(_not_run(step))
            continue
        stored = system.registry.get(step["capability_key"])
        result = execute_retained(
            system,
            step["capability_key"],
            step["masses"],
            step["output_dimension"],
            evaluator,
            stored,
        )
        results.append(_executed_step(step, result))
        if result["outcome"] != "executed":
            stopped = True
            failure = result["outcome"]
    trace = tuple(part for item in results for part in item["trace"])
    invoked = any(item["invoked"] for item in results)
    return {
        "outcome": "executed" if failure is None else failure,
        "reason": None if failure is None else failure,
        "invoked": invoked,
        "executed_any": invoked,
        "executable": True,
        "validity": plan.get("validity"),
        "trace": trace,
        "steps": tuple(results),
        "validation": validation,
        "plan": plan,
        "affected_step": None if failure is None else next(item["position"] for item in results if item["outcome"] == failure),
    }


def _original_plan(executed: dict[str, Any]) -> dict[str, Any]:
    steps = executed.get("steps")
    summary = []
    if isinstance(steps, tuple):
        for step in steps:
            if not isinstance(step, dict):
                continue
            summary.append(
                {
                    "position": step.get("position"),
                    "decision": step.get("decision"),
                    "capability_key": step.get("capability_key"),
                    "input_dimension": step.get("input_dimension"),
                    "output_dimension": step.get("output_dimension"),
                    "eligible": step.get("eligible"),
                    "output": step.get("output"),
                }
            )
    return {
        "executable": executed.get("executable"),
        "validity": executed.get("validity"),
        "steps": tuple(summary),
    }


def _anchor(executed: dict[str, Any]) -> tuple[str | None, int | None]:
    steps = executed.get("steps")
    if not isinstance(steps, tuple):
        return None, None
    invoked = [
        step
        for step in steps
        if isinstance(step, dict) and step.get("invoked") is True and isinstance(step.get("capability_key"), str)
    ]
    chosen = invoked[-1] if invoked else None
    if chosen is None:
        prescribed = [
            step
            for step in steps
            if isinstance(step, dict) and step.get("decision") == "execute" and isinstance(step.get("capability_key"), str)
        ]
        chosen = prescribed[-1] if prescribed else None
    if chosen is None:
        return None, None
    position = chosen.get("position")
    return chosen["capability_key"], position if isinstance(position, int) else None


def _execution_occurred(executed: dict[str, Any]) -> bool:
    if executed.get("invoked") is True or executed.get("executed_any") is True:
        return True
    steps = executed.get("steps")
    if not isinstance(steps, tuple):
        return False
    return any(isinstance(step, dict) and step.get("invoked") is True for step in steps)


def consider_later_view(system: Candidate, executed: dict[str, Any], later_view: dict[str, Any]) -> dict[str, Any]:
    """Compare a later view with the plan and do not execute it.

    The same prescribed capability leaves the plan supported and does not
    invoke again. Any other later decision invalidates the plan. The new
    capability is not called, and the original steps are not replaced.
    """

    if not isinstance(system, Candidate):
        raise TypeError("system must be a Candidate")
    if not isinstance(executed, dict):
        raise TypeError("executed plan must be a dict")
    later = select_one(later_view)
    previous, affected = _anchor(executed)
    later_key = later["capability_key"]
    if later["decision"] != "execute":
        disposition = "plan_invalidated"
        reason = later["reason"]
        eligible = False
    elif previous is None or later_key != previous:
        disposition = "plan_invalidated"
        reason = "later_operation_changed" if previous is not None else "no_prescribed_capability"
        eligible = False
    else:
        disposition = "plan_still_supported"
        reason = later["reason"]
        eligible = True
    record = {
        "disposition": disposition,
        "reason": reason,
        "eligible_for_completion": eligible,
        "previous_capability": previous,
        "new_capability": later_key,
        "affected_step": affected,
        "execution_occurred": _execution_occurred(executed),
        "executed_during_review": False,
        "plan_revised": False,
        "later_decision": later["decision"],
        "later_reason": later["reason"],
        "later_input_dimension": later["input_dimension"],
        "later_output_dimension": later["output_dimension"],
        "later_masses": later["masses"],
        "later_observation": copy.deepcopy(later_view),
        "original_plan": _original_plan(executed),
    }
    if disposition == "plan_invalidated":
        executed["validity"] = "invalid"
        executed["invalidation"] = record
        plan = executed.get("plan")
        if isinstance(plan, dict) and plan is not executed:
            plan["validity"] = "invalid"
            plan["invalidation"] = record
    return record
