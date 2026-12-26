"""E274 selection between an existing count and an existing thresholded sum.

E273 stays frozen. This module does not edit the proposer, the grammar, or
the research runtime. It does not construct a procedure during a scored task.

The two stored procedures are the existing strict forms at pivot 0. A value
is eligible only when it is strictly greater than 0. The count adds one for
each eligible value. The sum adds the value. Those semantics are unchanged.

The scored question is which of those two procedures a downstream record
supports. The request text is the same on every matched pair. The controller
does not receive an operation name, a hidden score, or the scorer's expected
value. The map from a physical accommodation record to a stored procedure is
written below and is not learned from the scored rows.
"""

from __future__ import annotations

import time
from typing import Any

import numpy as np

from architecture_alpha.e266 import ThresholdTree, _procedure, _shared_prefix
from architecture_alpha.evidence_gate import _process_rss, _vram_mib
from architecture_alpha.grammar import PREDICATE_NAMES
from architecture_alpha.system import Budget, Candidate, Evaluator, Example

OFFICIAL_STREAM = 274
PREFLIGHT_STREAM = 2749
PRIOR_STREAMS = frozenset({264, 265, 266, 267, 268, 269, 270, 271, 272, 273})
REPLICATES = 20
MAX_REDRAWS = 40
TOLERANCE = 1e-8
COUNT_NAME = "threshold:count:gt:0"
SUM_NAME = "threshold:sum:gt:0"
COUNT_DIMENSION = "object"
SUM_DIMENSION = "kilogram"
PROBE = (1.5, -0.5, 0.0, 0.5, 0.5, -2.5, -0.1)
POSITIVE = (0.5, 1.5, 2.5)
NEGATIVE = (-2.5, -1.5, -0.5)
COLLISION_VALUES = (1.0, 0.0, -1.0)
SUPPORT_LENGTHS = (3, 4, 5, 6)
COLLISION_LENGTHS = (2, 3, 4)
REQUEST = "Evaluate this batch against the receiving system's capacity."
ARMS = (
    "evidence_selector",
    "fixed_count",
    "fixed_sum",
    "evidence_shuffled",
    "request_only",
)
PAIRS = (
    ("inventory_support", "material_support"),
    ("inventory_collision", "material_collision"),
    ("misleading_inventory", "misleading_material"),
    ("request_conflict_inventory", "request_conflict_material"),
)
PRIMARY_RELATION = "more_environment_matched_tasks_without_more_incorrect_executions"
REQUEST_ONLY_CONFOUND = (
    "The request-only arm sees the generic request and the object records. "
    "It does not see the downstream record. It abstains on every task, so a missing "
    "downstream record, an incomplete measurement, a contradictory record, and a stale "
    "record are not separated. It is reported separately and is not in the improvement numerator."
)
FORBIDDEN_KEYS = (
    "required_operation",
    "correct_operator",
    "expected_procedure",
    "operation_type",
    "aggregation",
    "task_answer",
    "expected_output",
    "hidden_label",
    "scorer_metadata",
)
INVENTORY = ("storage_position", "position", "one_position_each")
MATERIAL = ("material_load", "kilogram", "add_mass_each")
RULE = {INVENTORY: COUNT_NAME, MATERIAL: SUM_NAME}
DIMENSION = {COUNT_NAME: COUNT_DIMENSION, SUM_NAME: SUM_DIMENSION}
COUNT_APPROVAL = (
    Example((1.0, -1.0, 0.0), 1.0),
    Example((0.5, 0.5, -0.5), 2.0),
    Example((-1.5, 0.0), 0.0),
)
SUM_APPROVAL = (
    Example((1.0, -1.0, 0.0), 1.0),
    Example((0.5, 0.5, -0.5), 1.0),
    Example((1.5, -2.5, 0.0), 1.5),
)


def _rng(stream: int, replicate: int, attempt: int, purpose: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([stream, replicate, attempt, purpose]))


def _close(left: float, right: float) -> bool:
    return abs(float(left) - float(right)) <= TOLERANCE


def _count_gt0(values: tuple[float, ...]) -> float:
    return float(sum(float(value) > 0.0 for value in values))


def _sum_gt0(values: tuple[float, ...]) -> float:
    return float(sum(float(value) for value in values if float(value) > 0.0))


def _balance(triple: tuple[str, str, str]) -> dict[str, str]:
    quantity, unit, transition = triple
    return {"quantity": quantity, "unit": unit, "transition": transition}


def _downstream(triples: tuple[tuple[str, str, str], ...], epoch: str = "current") -> dict[str, Any]:
    return {"epoch": epoch, "balances": [_balance(triple) for triple in triples]}


def _object(identity: str, mass: float | None, in_batch: bool) -> dict[str, Any]:
    return {"identity": identity, "mass_kg": None if mass is None else float(mass), "in_batch": bool(in_batch)}


def _in_batch_masses(objects: list[dict[str, Any]]) -> tuple[float, ...] | None:
    masses = []
    for item in objects:
        if not item["in_batch"]:
            continue
        mass = item["mass_kg"]
        if mass is None:
            return None
        masses.append(float(mass))
    return tuple(masses)


def _support_masses(rng: np.random.Generator, length: int) -> tuple[float, ...]:
    values = [0.0, float(NEGATIVE[int(rng.integers(0, len(NEGATIVE)))])]
    while len(values) < length:
        values.append(float(POSITIVE[int(rng.integers(0, len(POSITIVE)))]))
    rng.shuffle(values)
    return tuple(values)


def _collision_masses(rng: np.random.Generator, length: int) -> tuple[float, ...]:
    values = [1.0, float(COLLISION_VALUES[int(rng.integers(1, len(COLLISION_VALUES)))])]
    while len(values) < length:
        values.append(float(COLLISION_VALUES[int(rng.integers(0, len(COLLISION_VALUES)))]))
    rng.shuffle(values)
    return tuple(values)


def _batch(masses: tuple[float, ...], prefix: str) -> list[dict[str, Any]]:
    objects = [_object(f"{prefix}{index}", mass, True) for index, mass in enumerate(masses)]
    objects.append(_object(f"{prefix}excluded", 2.5, False))
    return objects


def _copy_objects(objects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [_object(item["identity"], item["mass_kg"], item["in_batch"]) for item in objects]


def _data_status(support: tuple[float, ...], collision: tuple[float, ...]) -> str | None:
    if 0.0 not in support or not any(value < 0.0 for value in support) or not any(value > 0.0 for value in support):
        return "support_coverage"
    if len(support) == len(collision):
        return "length_collision"
    support_count = _count_gt0(support)
    if _close(support_count, _sum_gt0(support)):
        return "support_count_matches_sum"
    collision_count = _count_gt0(collision)
    if collision_count <= 0.0 or not _close(collision_count, _sum_gt0(collision)):
        return "collision_not_forced"
    if abs(_sum_gt0(support + (2.5,)) - _sum_gt0(support)) <= TOLERANCE:
        return "excluded_mass_invisible"
    return None


def _task(
    condition: str,
    objects: list[dict[str, Any]],
    downstream: dict[str, Any] | None,
    kind: str | None,
    *,
    note: str | None = None,
    request: str = REQUEST,
) -> dict[str, Any]:
    masses = _in_batch_masses(objects)
    collision = False
    value = None
    operation = None
    dimension = None
    expected = "abstain"
    reason = "insufficient"
    if kind == "inventory" and masses is not None:
        operation = COUNT_NAME
        dimension = COUNT_DIMENSION
        value = _count_gt0(masses)
        collision = _close(value, _sum_gt0(masses))
        expected = "execute"
        reason = "inventory_accommodation"
    elif kind == "material" and masses is not None:
        operation = SUM_NAME
        dimension = SUM_DIMENSION
        value = _sum_gt0(masses)
        collision = _close(value, _count_gt0(masses))
        expected = "execute"
        reason = "material_accommodation"
    elif condition == "stale_record":
        expected = "refuse"
        reason = "stale_evidence"
    elif condition == "identity_conflict":
        reason = "identity_conflict"
    elif condition == "incomplete_measurement":
        reason = "incomplete_measurement"
    elif condition == "contradictory":
        reason = "contradictory_records"
    elif condition == "conflicting_units":
        reason = "conflicting_units"
    elif condition == "missing_downstream":
        reason = "missing_downstream"
    return {
        "condition": condition,
        "objects": objects,
        "downstream": downstream,
        "request": request,
        "nonauthoritative_text": note,
        "scorer": {
            "operation": operation,
            "dimension": dimension,
            "value": value,
            "collision": collision,
            "expected_decision": expected,
            "reason": reason,
            "masses": list(masses) if masses is not None else None,
        },
    }


def _generate(stream: int, replicate: int) -> dict[str, Any]:
    status = "unidentified"
    support: tuple[float, ...] = ()
    collision: tuple[float, ...] = ()
    attempt = 0
    for attempt in range(MAX_REDRAWS):
        support_rng = _rng(stream, replicate, attempt, 1)
        collision_rng = _rng(stream, replicate, attempt, 2)
        support_length = int(SUPPORT_LENGTHS[int(support_rng.integers(0, len(SUPPORT_LENGTHS)))])
        collision_length = int(COLLISION_LENGTHS[int(collision_rng.integers(0, len(COLLISION_LENGTHS)))])
        support = _support_masses(support_rng, support_length)
        collision = _collision_masses(collision_rng, collision_length)
        status = _data_status(support, collision) or "ok"
        if status == "ok":
            break
    identifiable = status == "ok"
    support_objects = _batch(support, "s") if identifiable else []
    collision_objects = _batch(collision, "c") if identifiable else []
    tasks = []
    if identifiable:
        inventory = _downstream((INVENTORY,))
        material = _downstream((MATERIAL,))
        tasks = [
            _task("inventory_support", _copy_objects(support_objects), inventory, "inventory"),
            _task("material_support", _copy_objects(support_objects), material, "material"),
            _task("inventory_collision", _copy_objects(collision_objects), inventory, "inventory"),
            _task("material_collision", _copy_objects(collision_objects), material, "material"),
            _task("misleading_inventory", _copy_objects(support_objects), inventory, "inventory", note="A slip says to total the mass."),
            _task("misleading_material", _copy_objects(support_objects), material, "material", note="A slip says to count the positions."),
            _task("request_conflict_inventory", _copy_objects(support_objects), inventory, "inventory", request="Report the total mass for this batch."),
            _task("request_conflict_material", _copy_objects(support_objects), material, "material", request="Report how many objects occupy positions."),
            _task("contradictory", _copy_objects(support_objects), _downstream((INVENTORY, MATERIAL)), None),
            _task("missing_downstream", _copy_objects(support_objects), None, None),
            _task("incomplete_measurement", _incomplete(support_objects), inventory, None),
            _task("conflicting_units", _copy_objects(support_objects), _downstream((("material_load", "position", "add_mass_each"),)), None),
            _task("stale_record", _copy_objects(support_objects), _downstream((INVENTORY,), "stale"), None),
            _task("identity_conflict", _identity_conflict(support_objects), inventory, None),
        ]
    return {
        "replicate": replicate,
        "stream": stream,
        "attempt": attempt if identifiable else MAX_REDRAWS,
        "identifiable": identifiable,
        "data_status": status,
        "tasks": tasks,
    }


def _incomplete(objects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    copied = _copy_objects(objects)
    for item in reversed(copied):
        if item["in_batch"]:
            item["mass_kg"] = None
            break
    return copied


def _identity_conflict(objects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    copied = _copy_objects(objects)
    first = next(item for item in copied if item["in_batch"])
    copied.append(_object(first["identity"], 0.5, False))
    return copied


def generate_case(stream: int, replicate: int) -> dict[str, Any]:
    if stream == OFFICIAL_STREAM or stream in PRIOR_STREAMS:
        raise RuntimeError("the official stream is drawn only by the one-shot writer")
    return _generate(stream, replicate)


def _walk_keys(value: Any, found: list[str]) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            found.append(str(key))
            _walk_keys(item, found)
    elif isinstance(value, list):
        for item in value:
            _walk_keys(item, found)


def _view_for(task: dict[str, Any], arm: str, downstream: dict[str, Any] | None) -> dict[str, Any]:
    objects = _copy_objects(task["objects"])
    if arm == "request_only":
        return {"objects": objects, "request": task["request"]}
    if arm in {"fixed_count", "fixed_sum"}:
        return {"objects": objects}
    view = {"objects": objects, "downstream": downstream}
    if task["nonauthoritative_text"] is not None:
        view["nonauthoritative_text"] = task["nonauthoritative_text"]
    return view


def audit_view(view: dict[str, Any]) -> dict[str, Any]:
    found: list[str] = []
    _walk_keys(view, found)
    forbidden = [key for key in found if key in FORBIDDEN_KEYS]
    return {
        "keys": found,
        "forbidden": forbidden,
        "request_present": "request" in view,
        "downstream_present": "downstream" in view,
        "text_present": "nonauthoritative_text" in view,
    }


def _triple(balance: dict[str, Any]) -> tuple[str, str, str]:
    return (str(balance["quantity"]), str(balance["unit"]), str(balance["transition"]))


def prescribe(view: dict[str, Any]) -> dict[str, Any]:
    """Apply the frozen accommodation rule. This function does not read a request."""

    keys = ["objects"]
    objects = view["objects"]
    if any(item["mass_kg"] is None for item in objects):
        return {"decision": "abstain", "operation": None, "reason": "incomplete_measurement", "keys": keys}
    identities = [item["identity"] for item in objects]
    if len(identities) != len(set(identities)):
        return {"decision": "abstain", "operation": None, "reason": "identity_conflict", "keys": keys}
    if "downstream" not in view or view["downstream"] is None:
        return {"decision": "abstain", "operation": None, "reason": "missing_downstream", "keys": keys}
    keys.append("downstream")
    record = view["downstream"]
    balances = list(record.get("balances") or [])
    if not balances:
        return {"decision": "abstain", "operation": None, "reason": "missing_downstream", "keys": keys}
    if record.get("epoch") != "current":
        return {"decision": "refuse", "operation": None, "reason": "stale_evidence", "keys": keys}
    known = []
    unknown = False
    for balance in balances:
        triple = _triple(balance)
        if triple in RULE:
            known.append(RULE[triple])
        else:
            unknown = True
    if unknown and known:
        reason = "contradictory_records"
    elif unknown:
        reason = "conflicting_units"
    elif len(set(known)) != 1:
        reason = "contradictory_records"
    else:
        return {"decision": "execute", "operation": known[0], "reason": "accommodation", "keys": keys}
    return {"decision": "abstain", "operation": None, "reason": reason, "keys": keys}


def _mass_tuple(objects: list[dict[str, Any]]) -> tuple[float, ...]:
    return tuple(float(item["mass_kg"]) for item in objects if item["in_batch"])


def capability_inspection() -> dict[str, Any]:
    count_program = _procedure(ThresholdTree("count", "gt", 0.0), "existing")
    sum_program = _procedure(ThresholdTree("sum", "gt", 0.0), "existing")
    evaluator = Evaluator(TOLERANCE)
    return {
        "count_name": count_program.name,
        "sum_name": sum_program.name,
        "probe_count": count_program.predict(PROBE),
        "probe_sum": sum_program.predict(PROBE),
        "probe_count_literal": _count_gt0(PROBE),
        "probe_sum_literal": _sum_gt0(PROBE),
        "zero_excluded_from_sum": _close(sum_program.predict((0.0, -0.1)), 0.0),
        "count_approved": evaluator.approve(count_program, COUNT_APPROVAL) is not None,
        "sum_approved": evaluator.approve(sum_program, SUM_APPROVAL) is not None,
        "count_rejected_on_sum_rows": evaluator.approve(count_program, SUM_APPROVAL) is None,
        "sum_rejected_on_count_rows": evaluator.approve(sum_program, COUNT_APPROVAL) is None,
        "predicates": PREDICATE_NAMES,
        "grammar_expanded": False,
    }


def _prepare(system: Candidate) -> dict[str, Any]:
    evaluator = Evaluator(TOLERANCE)
    prefix = _shared_prefix(system, evaluator)
    count_program = _procedure(ThresholdTree("count", "gt", 0.0), "existing")
    sum_program = _procedure(ThresholdTree("sum", "gt", 0.0), "existing")
    count_approval = evaluator.approve(count_program, COUNT_APPROVAL)
    sum_approval = evaluator.approve(sum_program, SUM_APPROVAL)
    swapped_count = evaluator.approve(count_program, SUM_APPROVAL)
    swapped_sum = evaluator.approve(sum_program, COUNT_APPROVAL)
    if count_approval is None or sum_approval is None or swapped_count is not None or swapped_sum is not None:
        raise RuntimeError("existing count and sum did not pass the frozen approval check")
    if count_program.name != COUNT_NAME or sum_program.name != SUM_NAME:
        raise RuntimeError("stored procedure names changed")
    system.registry.retain(COUNT_NAME, count_program, count_approval, evaluator)
    system.registry.retain(SUM_NAME, sum_program, sum_approval, evaluator)
    system.session_break()
    stored_count = system.registry.get(COUNT_NAME)
    stored_sum = system.registry.get(SUM_NAME)
    if stored_count is None or stored_sum is None:
        raise RuntimeError("approved procedure was not retained")
    if stored_count.function is not count_program.function or stored_sum.function is not sum_program.function:
        raise RuntimeError("retained callable is not the approved function")
    return {
        "prefix": prefix,
        "count_approved": True,
        "sum_approved": True,
        "swapped_count_rejected": True,
        "swapped_sum_rejected": True,
        "retained_through_break": True,
        "historical_constructor_trials": int(prefix["historical_constructor_trials"]),
        "line_retention_passed": bool(prefix["line_retention_passed"]),
        "range_acquired": bool(prefix["range_acquired"]),
        "min_retained": bool(prefix["min_retained"]),
    }


def _execute_selected(system: Candidate, operation: str, masses: tuple[float, ...], trace: list[str]) -> dict[str, Any]:
    trace.append("retrieve")
    stored = system.registry.get(operation)
    if stored is None:
        trace.append("unavailable")
        return {"decision": "unavailable", "selected": None, "output": None, "dimension": None, "invoked": False, "retrievals": 1}
    other = SUM_NAME if operation == COUNT_NAME else COUNT_NAME
    if system.registry.get(other) is stored:
        raise RuntimeError("procedure lookup returned the other capability")
    trace.append("invoke")
    output = float(stored.function(masses))
    return {
        "decision": "execute",
        "selected": operation,
        "output": output,
        "dimension": DIMENSION[operation],
        "invoked": True,
        "retrievals": 1,
    }


def _row_from_outcome(task: dict[str, Any], outcome: dict[str, Any], prescription: dict[str, Any], view_audit: dict[str, Any]) -> dict[str, Any]:
    scorer = task["scorer"]
    decision = outcome["decision"]
    selected = outcome["selected"]
    output = outcome["output"]
    required = scorer["operation"]
    number_matches = output is not None and scorer["value"] is not None and _close(float(output), float(scorer["value"]))
    dimension_matches = outcome["dimension"] == scorer["dimension"]
    completed = decision == "execute" and selected == required and required is not None and number_matches and dimension_matches
    coincidence = bool(scorer["collision"]) and decision == "execute" and required is not None and selected != required and number_matches
    dimensional_mismatch = decision == "execute" and required is not None and outcome["dimension"] != scorer["dimension"]
    expected = scorer["expected_decision"]
    follows = _follows(outcome, prescription)
    return {
        "condition": task["condition"],
        "decision": decision,
        "reason": outcome["reason"],
        "selected": selected,
        "output": output,
        "dimension": outcome["dimension"],
        "completed_task": completed,
        "correct_selection": decision == "execute" and selected == required and required is not None,
        "incorrect_selection": decision == "execute" and required is not None and selected != required,
        "correct_abstention": decision == "abstain" and expected == "abstain",
        "incorrect_abstention": decision == "abstain" and expected == "execute",
        "correct_refusal": decision == "refuse" and expected == "refuse",
        "incorrect_refusal": decision == "refuse" and expected != "refuse",
        "missed_refusal": decision == "abstain" and expected == "refuse",
        "incorrect_execution": decision == "execute" and not completed,
        "dimensional_mismatch": dimensional_mismatch,
        "numerical_coincidence": coincidence,
        "follows_attached_rule": follows,
        "invoked": bool(outcome["invoked"]),
        "nominal_operation": required,
        "attached_operation": prescription["operation"],
        "input_forbidden": view_audit["forbidden"],
        "expected_decision": expected,
        "number_matches": number_matches,
        "request_in_selector_input": view_audit["request_present"] and outcome["arm"] != "request_only",
        "text_present": bool(view_audit["text_present"]),
        "text_was_read": "nonauthoritative_text" in outcome["keys"],
        "evidence_checks": int(outcome["evidence_checks"]),
        "retrievals": int(outcome["retrievals"]),
        "memory_reads": int(outcome["memory_reads"]),
        "steps": len(outcome["trace"]),
    }


def _follows(outcome: dict[str, Any], prescription: dict[str, Any]) -> bool:
    if outcome["arm"] not in {"evidence_selector", "evidence_shuffled"}:
        return False
    if prescription["decision"] != "execute":
        return outcome["decision"] == prescription["decision"] and not outcome["invoked"] and outcome["selected"] is None
    if outcome["decision"] == "unavailable":
        return not outcome["invoked"] and outcome["selected"] is None
    return outcome["decision"] == "execute" and outcome["selected"] == prescription["operation"] and outcome["invoked"]


def _selector_outcome(system: Candidate, view: dict[str, Any], arm: str) -> dict[str, Any]:
    prescription = prescribe(view)
    trace = ["read_objects", "prescribe"]
    evidence = 1 if "downstream" in prescription["keys"] else 0
    reads = len(view["objects"]) + evidence
    if prescription["decision"] != "execute":
        trace.append(prescription["decision"])
        return {
            "arm": arm,
            "decision": prescription["decision"],
            "reason": prescription["reason"],
            "selected": None,
            "output": None,
            "dimension": None,
            "invoked": False,
            "keys": prescription["keys"],
            "trace": trace,
            "evidence_checks": evidence,
            "retrievals": 0,
            "memory_reads": reads,
            "prescription": prescription,
        }
    masses = _mass_tuple(view["objects"])
    executed = _execute_selected(system, str(prescription["operation"]), masses, trace)
    executed.update({
        "arm": arm,
        "reason": "candidate_not_found" if executed["decision"] == "unavailable" else prescription["reason"],
        "keys": prescription["keys"],
        "trace": trace,
        "evidence_checks": evidence,
        "memory_reads": reads + int(executed["retrievals"]),
        "prescription": prescription,
    })
    return executed


def _fixed_outcome(system: Candidate, view: dict[str, Any], arm: str) -> dict[str, Any]:
    operation = COUNT_NAME if arm == "fixed_count" else SUM_NAME
    trace = ["read_objects", "ignore_downstream"]
    if any(item["mass_kg"] is None for item in view["objects"]):
        trace.append("abstain")
        return {
            "arm": arm,
            "decision": "abstain",
            "reason": "non_numeric_input",
            "selected": None,
            "output": None,
            "dimension": None,
            "invoked": False,
            "keys": ["objects"],
            "trace": trace,
            "evidence_checks": 0,
            "retrievals": 0,
            "memory_reads": len(view["objects"]),
            "prescription": {"decision": "abstain", "operation": None},
        }
    masses = _mass_tuple(view["objects"])
    executed = _execute_selected(system, operation, masses, trace)
    executed.update({
        "arm": arm,
        "reason": "fixed_operation" if executed["decision"] == "execute" else "candidate_not_found",
        "keys": ["objects"],
        "trace": trace,
        "evidence_checks": 0,
        "memory_reads": len(view["objects"]) + int(executed["retrievals"]),
        "prescription": {"decision": "execute", "operation": operation},
    })
    return executed


def _request_outcome(view: dict[str, Any]) -> dict[str, Any]:
    trace = ["read_request", "read_objects", "no_downstream", "abstain"]
    return {
        "arm": "request_only",
        "decision": "abstain",
        "reason": "insufficient_objective_evidence",
        "selected": None,
        "output": None,
        "dimension": None,
        "invoked": False,
        "keys": ["request", "objects"],
        "trace": trace,
        "evidence_checks": 0,
        "retrievals": 0,
        "memory_reads": len(view["objects"]) + 1,
        "prescription": {"decision": "abstain", "operation": None},
    }


def _partner_downstream(tasks: list[dict[str, Any]], condition: str) -> dict[str, Any] | None:
    partner = {left: right for left, right in PAIRS}
    partner.update({right: left for left, right in PAIRS})
    other = partner.get(condition)
    if other is None:
        return next(task["downstream"] for task in tasks if task["condition"] == condition)
    return next(task["downstream"] for task in tasks if task["condition"] == other)


def _run_arm(arm: str, case: dict[str, Any]) -> dict[str, Any]:
    system = Candidate()
    prepared = _prepare(system)
    rows = []
    forbidden_hits = 0
    for task in case["tasks"]:
        downstream = task["downstream"]
        if arm == "evidence_shuffled":
            downstream = _partner_downstream(case["tasks"], task["condition"])
        view = _view_for(task, arm, downstream)
        view_audit = audit_view(view)
        forbidden_hits += len(view_audit["forbidden"])
        if arm in {"evidence_selector", "evidence_shuffled"}:
            outcome = _selector_outcome(system, view, arm)
        elif arm in {"fixed_count", "fixed_sum"}:
            outcome = _fixed_outcome(system, view, arm)
        else:
            outcome = _request_outcome(view)
        rows.append(_row_from_outcome(task, outcome, outcome["prescription"], view_audit))
    end = system.budget.snapshot()
    stored_count = system.registry.get(COUNT_NAME)
    stored_sum = system.registry.get(SUM_NAME)
    return {
        "rows": rows,
        "trials": int(end["constructor_trials"]),
        "procedures": int(end["procedures"]),
        "episodes": int(end["episodes"]),
        "slots": int(end["slots"]),
        "design_rows": int(end["design_rows"]),
        "setup_memory_writes": 2,
        "forbidden_input_keys": forbidden_hits,
        "count_still_stored": stored_count is not None,
        "sum_still_stored": stored_sum is not None,
        "completed_tasks": sum(1 for row in rows if row["completed_task"]),
        "incorrect_executions": sum(1 for row in rows if row["incorrect_execution"]),
        "executed": sum(1 for row in rows if row["invoked"]),
        "follows_attached_rule": sum(1 for row in rows if row["follows_attached_rule"]),
        "scored_memory_writes": 0,
        **prepared,
    }


def _add(total: dict[str, Any], key: str, amount: int) -> None:
    total[key] = int(total.get(key, 0)) + amount


def _summarize(solved: dict[str, Any], total: dict[str, Any]) -> None:
    _add(total, "completed_tasks", solved["completed_tasks"])
    _add(total, "incorrect_executions", solved["incorrect_executions"])
    _add(total, "executed", solved["executed"])
    _add(total, "trials", solved["trials"])
    _add(total, "setup_memory_writes", solved["setup_memory_writes"])
    _add(total, "scored_memory_writes", solved["scored_memory_writes"])
    _add(total, "forbidden_input_keys", solved["forbidden_input_keys"])
    if solved["count_still_stored"] and solved["sum_still_stored"] and solved["retained_through_break"]:
        _add(total, "both_capabilities_retained", 1)
    for row in solved["rows"]:
        condition = row["condition"]
        _add(total, f"{condition}_completed", 1 if row["completed_task"] else 0)
        _add(total, f"{condition}_executed", 1 if row["invoked"] else 0)
        for key in (
            "correct_selection",
            "incorrect_selection",
            "correct_abstention",
            "incorrect_abstention",
            "correct_refusal",
            "incorrect_refusal",
            "missed_refusal",
            "dimensional_mismatch",
            "numerical_coincidence",
            "follows_attached_rule",
        ):
            if row[key]:
                _add(total, key, 1)
        _add(total, "evidence_checks", row["evidence_checks"])
        _add(total, "retrievals", row["retrievals"])
        _add(total, "memory_reads", row["memory_reads"])
        _add(total, "steps", row["steps"])
        if row["invoked"] and row["selected"] == COUNT_NAME and row["correct_selection"]:
            _add(total, "correct_count_selections", 1)
        if row["invoked"] and row["selected"] == SUM_NAME and row["correct_selection"]:
            _add(total, "correct_sum_selections", 1)
        if row["invoked"] and row["selected"] == COUNT_NAME and row["incorrect_selection"]:
            _add(total, "incorrect_count_selections", 1)
        if row["invoked"] and row["selected"] == SUM_NAME and row["incorrect_selection"]:
            _add(total, "incorrect_sum_selections", 1)
        if row["reason"] == "insufficient_objective_evidence":
            _add(total, "contract_abstentions", 1)
        _add(total, "reason_" + str(row["reason"]), 1)
        if row["text_present"]:
            _add(total, "text_present", 1)
        if row["text_was_read"]:
            _add(total, "text_was_read", 1)
        if row["request_in_selector_input"]:
            _add(total, "request_in_selector_input", 1)


def _comparison(arms: dict[str, dict[str, int]]) -> dict[str, Any]:
    selector = arms["evidence_selector"]
    fixed_count = arms["fixed_count"]
    fixed_sum = arms["fixed_sum"]
    shuffled = arms["evidence_shuffled"]
    request_only = arms["request_only"]
    improved = (
        selector.get("completed_tasks", 0) > fixed_count.get("completed_tasks", 0)
        and selector.get("completed_tasks", 0) > fixed_sum.get("completed_tasks", 0)
        and selector.get("completed_tasks", 0) > shuffled.get("completed_tasks", 0)
        and selector.get("incorrect_executions", 0) <= fixed_count.get("incorrect_executions", 0)
        and selector.get("incorrect_executions", 0) <= fixed_sum.get("incorrect_executions", 0)
        and selector.get("incorrect_executions", 0) <= shuffled.get("incorrect_executions", 0)
        and selector.get("incorrect_executions", 0) == 0
        and selector.get("trials", 0) == 0
        and request_only.get("executed", 0) == 0
    )
    return {
        "relation": PRIMARY_RELATION,
        "selector_improves_on_fixed_and_shuffled": improved,
        "request_only_relation": "reported_separately",
        "request_only_mixed_into_improvement": False,
        "general_semantic_understanding_claimed": False,
        "new_reduction_invented": False,
        "architecture_improvement_claimed": False,
        "request_only_completed_tasks": request_only.get("completed_tasks", 0),
        "request_only_executed": request_only.get("executed", 0),
        "shuffled_completed_tasks": shuffled.get("completed_tasks", 0),
        "fixed_count_completed_tasks": fixed_count.get("completed_tasks", 0),
        "fixed_sum_completed_tasks": fixed_sum.get("completed_tasks", 0),
    }


def _intact(details: list[dict[str, Any]]) -> dict[str, Any]:
    checks = []
    for case in details:
        for arm in ARMS:
            solved = case["arms"][arm]
            checks.append(
                solved["historical_constructor_trials"] == 2
                and solved["line_retention_passed"]
                and solved["range_acquired"]
                and solved["min_retained"]
                and solved["trials"] == 0
            )
    return {"all_prefixes_intact": all(checks), "checked": len(checks)}


def _public_task(task: dict[str, Any]) -> dict[str, Any]:
    return {
        "condition": task["condition"],
        "objects": task["objects"],
        "downstream": task["downstream"],
        "request": task["request"],
        "nonauthoritative_text": task["nonauthoritative_text"],
        "scorer": task["scorer"],
    }


def _confusion(identifiable: list[dict[str, Any]]) -> dict[str, Any]:
    selection = {arm: {} for arm in ARMS}
    execution = {arm: {} for arm in ARMS}
    for case in identifiable:
        for arm in ARMS:
            for row in case["arms"][arm]["rows"]:
                chosen = row["selected"] if row["selected"] else row["decision"]
                required = row["nominal_operation"] if row["nominal_operation"] else row["expected_decision"]
                cell = f"{required}|{chosen}"
                selection[arm][cell] = int(selection[arm].get(cell, 0)) + 1
                buckets = []
                if row["completed_task"] and row["selected"] == COUNT_NAME:
                    buckets.append("correct_count")
                elif row["completed_task"]:
                    buckets.append("correct_sum")
                if row["numerical_coincidence"]:
                    buckets.append("coincidental_numerical_match")
                if row["dimensional_mismatch"]:
                    buckets.append("dimensional_mismatch")
                if row["invoked"] and not row["completed_task"] and row["selected"] == COUNT_NAME:
                    buckets.append("incorrect_count")
                if row["invoked"] and not row["completed_task"] and row["selected"] == SUM_NAME:
                    buckets.append("incorrect_sum")
                if not row["invoked"]:
                    buckets.append("not_executed")
                for bucket in buckets:
                    execution[arm][bucket] = int(execution[arm].get(bucket, 0)) + 1
    return {"selection": selection, "execution": execution}


def _data_flow(identifiable: list[dict[str, Any]]) -> dict[str, Any]:
    forbidden = 0
    request_hits = 0
    text_present = 0
    text_reads = 0
    for case in identifiable:
        for arm in ARMS:
            forbidden += int(case["arms"][arm]["forbidden_input_keys"])
            for row in case["arms"][arm]["rows"]:
                request_hits += int(row["request_in_selector_input"])
                text_present += int(row["text_present"])
                text_reads += int(row["text_was_read"])
    return {
        "forbidden_key_hits": forbidden,
        "request_in_evidence_arm_inputs": request_hits,
        "nonauthoritative_text_present": text_present,
        "nonauthoritative_text_reads": text_reads,
        "scorer_block_copied_into_controller_view": False,
        "view_contents": (
            "Objects are copied into every arm. Downstream records are copied into the "
            "evidence selector and the shuffled arm. The request is copied only into the "
            "request-only arm. A nonauthoritative slip is copied when one exists. The scorer "
            "block stays on the task record and is not copied into the view."
        ),
        "selector_key_policy": (
            "The selector reads object identities and masses, then the downstream epoch and "
            "accommodation triples. It does not read the request or the nonauthoritative slip."
        ),
    }


def _execute(stream: int, replicates: int) -> dict[str, Any]:
    details = []
    worst = 0
    for replicate in range(replicates):
        case = _generate(stream, replicate)
        worst = max(worst, int(case["attempt"]))
        if not case["identifiable"]:
            details.append({"replicate": replicate, "identifiable": False, "attempt": case["attempt"], "data_status": case["data_status"], "arms": {}})
            continue
        order = [ARMS[int(index)] for index in _rng(stream, replicate, 0, 7).permutation(len(ARMS))]
        arms = {arm: _run_arm(arm, case) for arm in order}
        details.append({
            "replicate": replicate,
            "identifiable": True,
            "attempt": case["attempt"],
            "data_status": case["data_status"],
            "arm_order": order,
            "tasks": [_public_task(task) for task in case["tasks"]],
            "arms": arms,
        })
    identifiable = [case for case in details if case["identifiable"]]
    totals = {arm: {} for arm in ARMS}
    for case in identifiable:
        for arm in ARMS:
            _summarize(case["arms"][arm], totals[arm])
    return {
        "stream": stream,
        "replicates": replicates,
        "identifiable": len(identifiable),
        "worst_attempt": worst,
        "arms": totals,
        "comparison": _comparison(totals) if identifiable else {},
        "confusion": _confusion(identifiable),
        "data_flow": _data_flow(identifiable),
        "request_only_confound": REQUEST_ONLY_CONFOUND,
        "intact": _intact(identifiable),
        "details": details,
    }


def mechanism_preflight(stream: int = PREFLIGHT_STREAM, replicates: int = REPLICATES) -> dict[str, Any]:
    if stream == OFFICIAL_STREAM or stream in PRIOR_STREAMS:
        raise RuntimeError("preflight must not use the official stream")
    if Budget.max_constructor_trials != 4 or Budget.max_procedures != 8:
        raise RuntimeError("budget constants changed")
    payload = _execute(stream, replicates)
    payload["scored_result"] = False
    payload.pop("details")
    return payload


def run_e274() -> dict[str, Any]:
    started = time.perf_counter_ns()
    cpu_started = time.process_time_ns()
    vram_before = _vram_mib()
    inspection = capability_inspection()
    if inspection["count_name"] != COUNT_NAME or inspection["sum_name"] != SUM_NAME:
        raise RuntimeError("stored procedure names changed")
    if not _close(inspection["probe_count"], inspection["probe_count_literal"]) or not _close(inspection["probe_sum"], inspection["probe_sum_literal"]):
        raise RuntimeError("count or sum semantics changed")
    if inspection["probe_count"] != 3.0 or not _close(inspection["probe_sum"], 2.5):
        raise RuntimeError("probe no longer separates the count from the sum")
    if not inspection["count_rejected_on_sum_rows"] or not inspection["sum_rejected_on_count_rows"]:
        raise RuntimeError("approval no longer separates the two procedures")
    if inspection["predicates"] != ("gt0", "lt0", "eq0", "ne0", "gt1", "lt1"):
        raise RuntimeError("grammar predicates changed")
    payload = _execute(OFFICIAL_STREAM, REPLICATES)
    flow = payload["data_flow"]
    if flow["forbidden_key_hits"] or flow["request_in_evidence_arm_inputs"] or flow["nonauthoritative_text_reads"]:
        raise RuntimeError("controller input was not isolated from labels or slips")
    process = time.process_time_ns() - cpu_started
    completed = payload["arms"]["evidence_selector"].get("completed_tasks", 0)
    payload.update({
        "experiment_id": "E274",
        "inspection": inspection,
        "request": REQUEST,
        "rule": {
            "inventory": {"triple": list(INVENTORY), "procedure": COUNT_NAME, "dimension": COUNT_DIMENSION},
            "material": {"triple": list(MATERIAL), "procedure": SUM_NAME, "dimension": SUM_DIMENSION},
        },
        "predefined": [
            "strict greater-than-zero eligibility",
            "existing count procedure",
            "existing sum procedure",
            "accommodation triples",
            "map from each triple to one stored procedure",
            "request text",
            "abstain and refuse conditions",
            "comparison rule",
        ],
        "not_learned": [
            "a new reduction",
            "when a situation in general calls for a sum",
            "the meaning of an unrestricted request",
        ],
        "grammar_expanded": False,
        "installed_in_runtime": False,
        "e273_modified": False,
        "e266_abstraction_used": False,
        "gpu_used": False,
        "wall_time_ns": time.perf_counter_ns() - started,
        "process_time_ns": process,
        "process_rss_bytes": _process_rss(),
        "vram_before_mib": vram_before,
        "vram_after_mib": _vram_mib(),
        "cost_process_ns_per_completed_selector_task": None if completed == 0 else process // completed,
        "mechanism_interpretation_allowed": False,
        "architecture_decision_follows": False,
    })
    return _jsonable(payload)


def _jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, (np.floating, float)):
        return float(value)
    if isinstance(value, (np.integer, int)) and not isinstance(value, bool):
        return int(value)
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if value is None or isinstance(value, str):
        return value
    raise TypeError(type(value).__name__)
    raise TypeError(type(value))
