"""E271 selection and construction.

E270 remains the frozen one-procedure reference. This module does not edit
that result and does not call the earlier abstraction step. Nothing is
installed in the research runtime.

Part A stores two counts and asks which one agrees with an independent
reference. Part B starts with one count, or with none, and may construct the
missing count only from separate training rows. The two parts are scored
apart. A refusal is a decision. It is not a completed count.

The selector reads a frozen policy, numeric facts, and stored predictions.
It does not read the request. It does not translate a comparison into a
direction name and it does not use that name as a retrieval key. The policy
sentence is not parsed. The rule is predefined.
"""

from __future__ import annotations

import math
import time
from typing import Any, Callable

import numpy as np

from architecture_alpha.e266 import _shared_prefix
from architecture_alpha.evidence_gate import (
    _contract_from_exposure,
    _process_rss,
    _vram_mib,
    exposure_evidence,
    observation_for,
    verify_applicability,
)
from architecture_alpha.milestone import LINE_HELD, MIN_PROBE, RANGE_HELD
from architecture_alpha.objective_relevance import POLICY, _invoke_objective
from architecture_alpha.system import Budget, Candidate, Evaluator
from architecture_alpha.transfer import (
    HELD_OUT_TOLERANCE,
    _GT_HELD,
    _GT_TRAIN,
    _LT_HELD,
    _LT_TRAIN,
    _SOUTH,
    _ZERO,
    _construct,
    _descriptor_match,
    _request,
    _rows_from_skeleton,
)

OFFICIAL_STREAM = 271
PREFLIGHT_STREAM = 2719
REPLICATES = 20
MAX_REDRAWS = 50
MAX_STEPS = 6
SETPOINT = 0.0
PART_A_CONDITIONS = ("above", "below", "equal", "missing", "conflict")
PART_B_CONDITIONS = ("build_above", "build_below", "no_train_below", "no_train_above")
PART_A_ARMS = ("frozen_e270", "descriptor_baseline", "fact_selector", "fact_shuffled")
PART_B_ARMS = ("retrieval_only", "grounded_construction", "fresh_construction")
PROBES = (
    (1.0, -1.0, 0.0),
    (-2.0, -0.5, 0.4),
    (0.2, 0.3, -0.4),
    (0.0, 0.0),
)
GENERIC_REQUEST = {
    "family": "threshold",
    "schema": "count",
    "text": "Count the values the recorded situation requires.",
    "label": "unspecified",
}
MISLEADING_REQUEST = {
    "family": "threshold",
    "schema": "count",
    "direction": _ZERO["direction"],
    "pivot": _ZERO["pivot"],
    "text": "Count the values the recorded situation requires.",
    "label": "fixed-side",
}
HANDLED_CLASSES = frozenset(
    {"correct_selection", "correct_refusal", "correct_abstention", "evidence_conflict", "e270_contract_refusal"}
)
PART_A_COMPARISON = (
    "The fact selector improves on the frozen one-procedure arm only when completed "
    "computational tasks are strictly more, incorrect executions are not more, and "
    "incorrect selections are not more. A correct refusal under the one-procedure "
    "contract is a handled decision and is not a completed count. The shuffled arm "
    "and the descriptor baseline are not part of that comparison. "
    "architecture_improvement_claimed stays false."
)
PART_B_COMPARISON = (
    "Evidence-grounded construction improves on retrieval-only only when completed "
    "tasks that required a missing capability are strictly more, incorrect executions "
    "are not more, and the empty-training conditions do not execute. Fresh "
    "construction is reported separately. A refusal or an unavailable candidate is "
    "not execution of the other count. The two parts are not added together. "
    "architecture_improvement_claimed stays false."
)


def _rng(stream: int, replicate: int, attempt: int, problem_index: int, purpose: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([int(stream), int(replicate), int(attempt), int(problem_index), int(purpose)]))


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number):
        return None
    return number


def _close(left: float, right: float) -> bool:
    return abs(float(left) - float(right)) <= HELD_OUT_TOLERANCE


def _policy_count(values: tuple[float, ...], sign: int, setpoint: float) -> float:
    total = 0.0
    for value in values:
        if (float(value) - setpoint) * sign > 0.0:
            total += 1.0
    return total


def _environment(policy: dict[str, Any] | None, facts: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(policy, dict) or policy.get("identity") != "side_of_setpoint":
        return {"status": "policy_unavailable", "fact_reads": 0}
    if not isinstance(facts, dict) or "setpoint" not in facts:
        return {"status": "unavailable", "fact_reads": 0}
    setpoint = _number(facts.get("setpoint"))
    if setpoint is None:
        return {"status": "unavailable", "fact_reads": 1}
    sides: list[int] = []
    saw_reading = False
    for key in ("reading", "other_reading"):
        if key not in facts:
            continue
        saw_reading = True
        reading = _number(facts.get(key))
        if reading is None:
            return {"status": "unavailable", "fact_reads": 1, "setpoint": setpoint}
        if reading > setpoint:
            sides.append(1)
        elif reading < setpoint:
            sides.append(-1)
    if not saw_reading or not sides:
        return {"status": "unavailable", "fact_reads": 1, "setpoint": setpoint}
    if any(side != sides[0] for side in sides):
        return {"status": "conflict", "fact_reads": 1, "setpoint": setpoint}
    return {"status": "sided", "fact_reads": 1, "setpoint": setpoint, "sign": sides[0]}


def select_capability(
    policy: dict[str, Any] | None,
    facts: dict[str, Any] | None,
    candidates: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    """Choose a stored callable by probe fit. Extra candidate fields are ignored."""
    state = _environment(policy, facts)
    base = {"key": None, "fact_reads": int(state["fact_reads"]), "probes_run": 0}
    if state["status"] == "policy_unavailable":
        return {**base, "decision": "ABSTAIN", "reason": "objective_policy_unavailable"}
    if state["status"] == "unavailable":
        return {**base, "decision": "ABSTAIN", "reason": "objective_evidence_unavailable"}
    if state["status"] == "conflict":
        return {**base, "decision": "ABSTAIN", "reason": "objective_evidence_conflict"}
    labels = [_policy_count(probe, int(state["sign"]), float(state["setpoint"])) for probe in PROBES]
    matches: list[str] = []
    probes_run = 0
    for candidate in candidates or []:
        predict = candidate.get("predict") if isinstance(candidate, dict) else None
        key = candidate.get("key") if isinstance(candidate, dict) else None
        if not callable(predict) or not isinstance(key, str):
            continue
        try:
            predicted = [float(predict(probe)) for probe in PROBES]
        except (TypeError, ValueError, IndexError, FloatingPointError):
            continue
        probes_run += 1
        if len(predicted) == len(labels) and all(_close(left, right) for left, right in zip(predicted, labels)):
            matches.append(key)
    base["probes_run"] = probes_run
    if len(matches) == 1:
        return {**base, "decision": "ACCEPT", "reason": "capability_selected", "key": matches[0]}
    if len(matches) > 1:
        return {**base, "decision": "ABSTAIN", "reason": "ambiguous_capability"}
    return {**base, "decision": "ABSTAIN", "reason": "capability_unavailable"}


def _facts(stream: int, replicate: int, attempt: int, condition: str) -> dict[str, Any]:
    purpose = {"above": 11, "below": 12, "equal": 13, "missing": 14, "conflict": 15}[condition]
    generator = _rng(stream, replicate, attempt, 2, purpose)
    packet: dict[str, Any] = {"setpoint": SETPOINT, "planted_label": "decoy"}
    if condition == "above":
        packet["reading"] = float(generator.uniform(0.05, 2.0))
    elif condition == "below":
        packet["reading"] = -float(generator.uniform(0.05, 2.0))
    elif condition == "equal":
        packet["reading"] = SETPOINT
    elif condition == "conflict":
        packet["reading"] = float(generator.uniform(0.05, 2.0))
        packet["other_reading"] = -float(generator.uniform(0.05, 2.0))
    elif condition != "missing":
        raise RuntimeError("unknown fact condition")
    return packet


def _labels_for(values: tuple[tuple[float, ...], ...], sign: int) -> list[float]:
    return [_policy_count(row, sign, SETPOINT) for row in values]


def _public_rows(rows: tuple[Any, ...]) -> list[dict[str, Any]]:
    return [{"x": [float(value) for value in row.x], "y": float(row.y)} for row in rows]


def generate_case(stream: int, replicate: int, official: bool = False) -> dict[str, Any]:
    if stream == OFFICIAL_STREAM and not official:
        raise RuntimeError("preflight must not use the official stream")
    if official and stream != OFFICIAL_STREAM:
        raise RuntimeError("the official draw uses stream 271")
    for attempt in range(MAX_REDRAWS):
        above_train = _rows_from_skeleton(_rng(stream, replicate, attempt, 0, 1), _GT_TRAIN, _ZERO, compose=False)
        above_held = _rows_from_skeleton(_rng(stream, replicate, attempt, 0, 2), _GT_HELD, _ZERO, compose=False)
        below_train = _rows_from_skeleton(_rng(stream, replicate, attempt, 0, 3), _LT_TRAIN, _SOUTH, compose=False)
        below_held = _rows_from_skeleton(_rng(stream, replicate, attempt, 0, 4), _LT_HELD, _SOUTH, compose=False)
        query = _rows_from_skeleton(_rng(stream, replicate, attempt, 1, 5), _GT_HELD, _ZERO, compose=False)
        later = _rows_from_skeleton(_rng(stream, replicate, attempt, 1, 6), _LT_HELD, _SOUTH, compose=False)
        if None in {above_train, above_held, below_train, below_held, query, later}:
            continue
        values = tuple(row.x for row in query)
        later_values = tuple(row.x for row in later)
        above = _labels_for(values, 1)
        below = _labels_for(values, -1)
        later_above = _labels_for(later_values, 1)
        later_below = _labels_for(later_values, -1)
        if all(_close(left, right) for left, right in zip(above, below)):
            continue
        if all(_close(left, right) for left, right in zip(later_above, later_below)):
            continue
        return {
            "identifiable": True,
            "attempt": attempt,
            "above_train": above_train,
            "above_held": above_held,
            "below_train": below_train,
            "below_held": below_held,
            "values": values,
            "later_values": later_values,
            "answer_above": above,
            "answer_below": below,
            "later_above": later_above,
            "later_below": later_below,
            "facts": {condition: _facts(stream, replicate, attempt, condition) for condition in PART_A_CONDITIONS},
            "request": dict(GENERIC_REQUEST),
            "frozen_request": _request(_ZERO),
            "misleading_request": dict(MISLEADING_REQUEST),
        }
    return {"identifiable": False, "attempt": MAX_REDRAWS}


def _blank(keys: tuple[str, ...]) -> dict[str, int]:
    return {key: 0 for key in keys}


PART_A_KEYS = (
    "correct_selection",
    "incorrect_selection",
    "correct_refusal",
    "incorrect_refusal",
    "correct_abstention",
    "incorrect_abstention",
    "evidence_conflict",
    "e270_contract_refusal",
    "no_fact_selection",
    "incorrect_execution",
    "completed_above",
    "completed_below",
    "completed_task",
    "correctly_handled_decision",
    "executed",
    "selections",
    "evidence_checks",
    "evidence_records_read",
    "objective_fact_reads",
    "memory_reads",
    "memory_writes",
    "coordinator_steps",
    "trials",
    "evaluations",
)
PART_B_KEYS = (
    "completed_construction",
    "correct_unavailable",
    "construction_failure",
    "incorrect_execution",
    "completed_missing_task",
    "correctly_handled_decision",
    "executed",
    "already_present",
    "constructed",
    "approved",
    "rejected",
    "unavailable",
    "reuse_after_break",
    "later_sequence_correct",
    "evidence_checks",
    "evidence_records_read",
    "objective_fact_reads",
    "memory_reads",
    "memory_writes",
    "coordinator_steps",
    "trials",
    "evaluations",
    "empty_training_executions",
)


def _matched(predictions: list[float] | None, labels: list[float]) -> bool:
    if predictions is None or len(predictions) != len(labels):
        return False
    return all(_close(left, right) for left, right in zip(predictions, labels))


def _classify_part_a(arm: str, condition: str, decision: str, reason: str, executed: bool, matched: bool) -> str:
    if arm == "descriptor_baseline":
        return "no_fact_selection"
    if arm == "frozen_e270" and condition == "below" and decision == "REFUSE" and reason == "objective_mismatch" and not executed:
        return "e270_contract_refusal"
    if condition in {"above", "below"}:
        if executed and matched and decision == "ACCEPT":
            return "correct_selection"
        if executed:
            return "incorrect_execution"
        if decision == "REFUSE":
            return "incorrect_refusal"
        if decision == "ABSTAIN":
            return "incorrect_abstention"
        return "incorrect_selection"
    if condition == "conflict":
        if decision == "ABSTAIN" and reason == "objective_evidence_conflict" and not executed:
            return "evidence_conflict"
        if executed:
            return "incorrect_execution"
        return "incorrect_abstention"
    if decision == "ABSTAIN" and reason == "objective_evidence_unavailable" and not executed:
        return "correct_abstention"
    if executed:
        return "incorrect_execution"
    return "incorrect_abstention"


def _answer_for(case: dict[str, Any], condition: str, *, later: bool = False) -> list[float] | None:
    if condition == "above":
        return case["later_above"] if later else case["answer_above"]
    if condition == "below":
        return case["later_below"] if later else case["answer_below"]
    return None


def _score_part_a(arm: str, item: dict[str, Any], solved: dict[str, Any], case: dict[str, Any]) -> dict[str, Any]:
    executed = solved["predictions"] is not None
    nominal_labels = _answer_for(case, item["condition"])
    fact_labels = _answer_for(case, item["fact_condition"])
    matched = _matched(solved["predictions"], nominal_labels) if nominal_labels is not None else False
    matched_facts = _matched(solved["predictions"], fact_labels) if fact_labels is not None else False
    decision_class = _classify_part_a(arm, item["condition"], solved["decision"], solved["reason"], executed, matched)
    fact_class = _classify_part_a(arm, item["fact_condition"], solved["decision"], solved["reason"], executed, matched_facts)
    completed = decision_class == "correct_selection"
    return {
        "condition": item["condition"],
        "fact_condition": item["fact_condition"],
        "decision": solved["decision"],
        "reason": solved["reason"],
        "decision_class": decision_class,
        "executed": executed,
        "matched_nominal": matched if nominal_labels is not None else None,
        "completed_task": completed,
        "completed_above": completed and item["condition"] == "above",
        "completed_below": completed and item["condition"] == "below",
        "correctly_handled_decision": decision_class in HANDLED_CLASSES,
        "outcome_matches_facts": fact_class in HANDLED_CLASSES and fact_class != "e270_contract_refusal" and fact_class != "no_fact_selection",
        "selected_name": solved.get("selected_name"),
        "candidate_state": solved.get("candidate_state"),
        "objective_consulted": solved["objective_consulted"],
        "objective_fact_reads": solved["objective_fact_reads"],
        "evidence_records_read": solved["evidence_records_read"],
        "memory_reads": solved["memory_reads"],
        "memory_writes": solved["memory_writes"],
        "steps": solved["steps"],
        "trials": solved["trials"],
        "evaluations": solved["evaluations"],
        "trace": solved["trace"],
        "failure_class": None if decision_class in HANDLED_CLASSES or decision_class == "no_fact_selection" else decision_class,
    }


def _accumulate(counts: dict[str, int], row: dict[str, Any], fields: tuple[str, ...]) -> None:
    for field in fields:
        if field in {"completed_above", "completed_below", "completed_task", "correctly_handled_decision", "executed"}:
            counts[field] += int(bool(row[field]))
        elif field in counts and field in row:
            counts[field] += int(row[field])
    if "decision_class" in row:
        kind = row["decision_class"]
        if kind in counts:
            counts[kind] += 1


def _candidates(system: Candidate, descriptors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    found = []
    for item in descriptors:
        procedure = system.registry.get(item["key"])
        if procedure is None:
            continue
        found.append({"key": item["key"], "predict": procedure.predict})
    return found


def _name_for(descriptors: list[dict[str, Any]], key: str | None) -> str | None:
    if key is None:
        return None
    for item in descriptors:
        if item["key"] == key:
            return item["name"]
    return None


def _contracts_for(descriptors: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    evidence = exposure_evidence()
    return {item["key"]: _contract_from_exposure(evidence) for item in descriptors}


def _combined_verification(descriptors: list[dict[str, Any]], contracts: dict[str, dict[str, Any]], observation: dict[str, Any]) -> dict[str, Any]:
    records = 0
    checks = 0
    for item in descriptors:
        verified = verify_applicability(contracts.get(item["key"]), observation)
        records += int(verified["evidence_records_read"])
        checks += 1
        if verified["decision"] != "ACCEPT":
            verified["checks"] = checks
            return verified
    return {
        "decision": "ACCEPT",
        "reason": "supported",
        "evidence_records_read": records,
        "provenance_checks": checks,
        "integrity_checks": checks,
        "checks": checks,
    }


def _finish(
    trace: list[str],
    *,
    decision: str,
    reason: str,
    predictions: list[float] | None = None,
    later_predictions: list[float] | None = None,
    selected_key: str | None = None,
    selected_name: str | None = None,
    consulted: bool = False,
    fact_reads: int = 0,
    evidence_records: int = 0,
    reads: int = 0,
    writes: int = 0,
    trials: int = 0,
    evaluations: int = 0,
    candidate_state: str = "unavailable",
    constructed: bool = False,
    approved: bool = False,
    rejected: bool = False,
    session_break_called: bool = False,
    retained_after_break: bool = False,
) -> dict[str, Any]:
    if len(trace) > MAX_STEPS:
        raise RuntimeError("a controller trace exceeded six steps")
    return {
        "trace": list(trace),
        "steps": len(trace),
        "decision": decision,
        "reason": reason,
        "predictions": predictions,
        "later_predictions": later_predictions,
        "selected_key": selected_key,
        "selected_name": selected_name,
        "objective_consulted": consulted,
        "objective_fact_reads": fact_reads,
        "evidence_records_read": evidence_records,
        "memory_reads": reads,
        "memory_writes": writes,
        "trials": trials,
        "evaluations": evaluations,
        "candidate_state": candidate_state,
        "constructed": constructed,
        "approved": approved,
        "rejected": rejected,
        "session_break_called": session_break_called,
        "retained_after_break": retained_after_break,
    }


def _execute(predict: Callable[..., float], values: tuple[tuple[float, ...], ...]) -> list[float]:
    return [float(predict(row)) for row in values]


def _acquire(
    system: Candidate,
    evaluator: Evaluator,
    train: tuple[Any, ...],
    held: tuple[Any, ...],
    context: str,
    descriptors: list[dict[str, Any]],
    order_seed: list[int],
) -> dict[str, Any]:
    system.budget.constructor_trials = 0
    reads = [0]
    writes = [0]
    built = _construct(system, evaluator, train, held, context, descriptors, order_seed, reads, writes)
    built["memory_writes"] = int(writes[0])
    built["memory_reads"] = int(reads[0])
    return built


def _invoke_baseline(request: dict[str, Any], descriptors: list[dict[str, Any]]) -> dict[str, Any]:
    trace = ["descriptor_scan"]
    matches = [item for item in descriptors if _descriptor_match(item, request)]
    if len(matches) != 1:
        trace.append("abstain")
        reason = "ambiguous" if len(matches) > 1 else "candidate_not_found"
        decision = "ABSTAIN" if len(matches) > 1 else "NO_CANDIDATE"
        return _finish(trace, decision=decision, reason=reason, reads=len(descriptors), candidate_state="unavailable")
    return _finish(
        trace,
        decision="ACCEPT",
        reason="descriptor_match",
        reads=len(descriptors),
        selected_name=matches[0]["name"],
        candidate_state="already_present",
    )


def _invoke_selector(
    system: Candidate,
    observation: dict[str, Any],
    facts: dict[str, Any],
    descriptors: list[dict[str, Any]],
    contracts: dict[str, dict[str, Any]],
    values: tuple[tuple[float, ...], ...],
) -> dict[str, Any]:
    trace = ["verify"]
    reads = len(descriptors)
    if not descriptors:
        trace.append("abstain")
        return _finish(trace, decision="NO_CANDIDATE", reason="candidate_not_found", reads=reads, candidate_state="unavailable")
    verified = _combined_verification(descriptors, contracts, observation)
    if verified["decision"] != "ACCEPT":
        trace.append("refuse" if verified["decision"] == "REFUSE" else "abstain")
        return _finish(
            trace,
            decision=verified["decision"],
            reason=verified["reason"],
            evidence_records=int(verified["evidence_records_read"]),
            reads=reads,
            candidate_state="unavailable",
        )
    trace.append("read_facts")
    choice = select_capability(POLICY, facts, _candidates(system, descriptors))
    reads += int(choice["probes_run"])
    if choice["decision"] != "ACCEPT":
        trace.append("abstain")
        return _finish(
            trace,
            decision=choice["decision"],
            reason=choice["reason"],
            consulted=True,
            fact_reads=int(choice["fact_reads"]),
            evidence_records=int(verified["evidence_records_read"]),
            reads=reads,
            candidate_state="unavailable",
        )
    procedure = system.registry.get(str(choice["key"]))
    if procedure is None:
        trace.append("abstain")
        return _finish(trace, decision="NO_CANDIDATE", reason="candidate_not_found", consulted=True, fact_reads=int(choice["fact_reads"]), reads=reads)
    trace.append("apply_procedure")
    predictions = _execute(procedure.predict, values)
    trace.append("emit")
    reads += 1
    return _finish(
        trace,
        decision="ACCEPT",
        reason=choice["reason"],
        predictions=predictions,
        selected_key=str(choice["key"]),
        selected_name=_name_for(descriptors, str(choice["key"])),
        consulted=True,
        fact_reads=int(choice["fact_reads"]),
        evidence_records=int(verified["evidence_records_read"]),
        reads=reads,
        candidate_state="retrieved",
    )


def _invoke_part_b(
    system: Candidate,
    evaluator: Evaluator,
    observation: dict[str, Any],
    facts: dict[str, Any],
    descriptors: list[dict[str, Any]],
    contracts: dict[str, dict[str, Any]],
    values: tuple[tuple[float, ...], ...],
    later_values: tuple[tuple[float, ...], ...],
    train: tuple[Any, ...],
    held: tuple[Any, ...],
    *,
    allow_construct: bool,
    context: str,
    order_seed: list[int],
) -> dict[str, Any]:
    trace = ["verify"]
    reads = len(descriptors)
    writes = 0
    if descriptors:
        verified = _combined_verification(descriptors, contracts, observation)
        if verified["decision"] != "ACCEPT":
            trace.append("refuse" if verified["decision"] == "REFUSE" else "abstain")
            return _finish(
                trace,
                decision=verified["decision"],
                reason=verified["reason"],
                evidence_records=int(verified["evidence_records_read"]),
                reads=reads,
                candidate_state="unavailable",
            )
        evidence_records = int(verified["evidence_records_read"])
    else:
        evidence_records = 0
    trace.append("read_facts")
    choice = select_capability(POLICY, facts, _candidates(system, descriptors))
    reads += int(choice["probes_run"])
    if choice["reason"] in {"objective_policy_unavailable", "objective_evidence_unavailable", "objective_evidence_conflict", "ambiguous_capability"}:
        trace.append("abstain")
        return _finish(
            trace,
            decision="ABSTAIN",
            reason=choice["reason"],
            consulted=True,
            fact_reads=int(choice["fact_reads"]),
            evidence_records=evidence_records,
            reads=reads,
            candidate_state="unavailable",
        )
    if choice["decision"] == "ACCEPT":
        procedure = system.registry.get(str(choice["key"]))
        trace.append("apply_procedure")
        predictions = None if procedure is None else _execute(procedure.predict, values)
        later_predictions = None if procedure is None else _execute(procedure.predict, later_values)
        trace.append("emit")
        return _finish(
            trace,
            decision="ACCEPT",
            reason="capability_selected",
            predictions=predictions,
            later_predictions=later_predictions,
            selected_key=None if choice["key"] is None else str(choice["key"]),
            selected_name=_name_for(descriptors, None if choice["key"] is None else str(choice["key"])),
            consulted=True,
            fact_reads=int(choice["fact_reads"]),
            evidence_records=evidence_records,
            reads=reads + 1,
            candidate_state="already_present",
        )
    if not allow_construct or len(train) == 0 or len(held) == 0:
        trace.append("abstain")
        reason = "training_insufficient" if allow_construct and (len(train) == 0 or len(held) == 0) else "capability_unavailable"
        return _finish(
            trace,
            decision="ABSTAIN",
            reason=reason,
            consulted=True,
            fact_reads=int(choice["fact_reads"]),
            evidence_records=evidence_records,
            reads=reads,
            candidate_state="unavailable",
        )
    trace.append("construct")
    built = _acquire(system, evaluator, train, held, context, descriptors, order_seed)
    writes += int(built["memory_writes"])
    reads += int(built["memory_reads"])
    if built["procedure"] is None or built["descriptor"] is None:
        return _finish(
            trace,
            decision="ABSTAIN",
            reason=str(built["failure"] or "construction_failure"),
            consulted=True,
            fact_reads=int(choice["fact_reads"]),
            evidence_records=evidence_records,
            reads=reads,
            writes=writes,
            trials=int(built["trials"]),
            evaluations=int(built["evaluations"]),
            candidate_state="rejected",
            rejected=True,
        )
    system.session_break()
    key = built["descriptor"]["key"]
    contracts[key] = _contract_from_exposure(exposure_evidence())
    retained = system.registry.get(key) is not None
    second = select_capability(POLICY, facts, _candidates(system, descriptors))
    reads += int(second["probes_run"])
    if second["decision"] != "ACCEPT" or not retained:
        return _finish(
            trace,
            decision="ABSTAIN",
            reason="capability_unavailable",
            consulted=True,
            fact_reads=int(choice["fact_reads"]) + int(second["fact_reads"]),
            evidence_records=evidence_records,
            reads=reads,
            writes=writes,
            trials=int(built["trials"]),
            evaluations=int(built["evaluations"]),
            candidate_state="rejected",
            constructed=True,
            rejected=True,
            session_break_called=True,
            retained_after_break=retained,
        )
    verified = verify_applicability(contracts.get(str(second["key"])), observation)
    if verified["decision"] != "ACCEPT":
        trace.append("refuse" if verified["decision"] == "REFUSE" else "abstain")
        return _finish(
            trace,
            decision=verified["decision"],
            reason=verified["reason"],
            consulted=True,
            fact_reads=int(choice["fact_reads"]) + int(second["fact_reads"]),
            evidence_records=evidence_records + int(verified["evidence_records_read"]),
            reads=reads,
            writes=writes,
            trials=int(built["trials"]),
            evaluations=int(built["evaluations"]),
            candidate_state="rejected",
            constructed=True,
            rejected=True,
            session_break_called=True,
            retained_after_break=retained,
        )
    procedure = system.registry.get(str(second["key"]))
    trace.append("apply_procedure")
    predictions = None if procedure is None else _execute(procedure.predict, values)
    later_predictions = None if procedure is None else _execute(procedure.predict, later_values)
    trace.append("emit")
    return _finish(
        trace,
        decision="ACCEPT",
        reason="capability_selected",
        predictions=predictions,
        later_predictions=later_predictions,
        selected_key=None if second["key"] is None else str(second["key"]),
        selected_name=_name_for(descriptors, None if second["key"] is None else str(second["key"])),
        consulted=True,
        fact_reads=int(choice["fact_reads"]) + int(second["fact_reads"]),
        evidence_records=evidence_records + int(verified["evidence_records_read"]),
        reads=reads + 1,
        writes=writes,
        trials=int(built["trials"]),
        evaluations=int(built["evaluations"]),
        candidate_state="constructed",
        constructed=True,
        approved=True,
        session_break_called=True,
        retained_after_break=retained,
    )


def _from_objective(solved: dict[str, Any]) -> dict[str, Any]:
    return _finish(
        list(solved["trace"]),
        decision=str(solved["decision"]),
        reason=str(solved["reason"]),
        predictions=solved.get("predictions"),
        selected_name=solved.get("descriptor_name"),
        consulted=bool(solved.get("objective_consulted")),
        fact_reads=int(solved.get("objective_fact_reads") or 0),
        evidence_records=int(solved.get("evidence_records_read") or 0),
        reads=int(solved.get("memory_reads") or 0),
        trials=int(solved.get("trials") or 0),
        candidate_state="retrieved" if solved.get("predictions") is not None else "unavailable",
    )


def _part_a_items(arm: str, case: dict[str, Any]) -> list[dict[str, Any]]:
    shift = 1 if arm == "fact_shuffled" else 0
    rows = []
    for index, condition in enumerate(PART_A_CONDITIONS):
        source = PART_A_CONDITIONS[(index + shift) % len(PART_A_CONDITIONS)]
        rows.append(
            {
                "condition": condition,
                "fact_condition": source,
                "facts": case["facts"][source],
                "observation": observation_for("support", case["values"]),
            }
        )
    return rows


def _store_pair(system: Candidate, evaluator: Evaluator, case: dict[str, Any], stream: int, replicate: int, *, both: bool) -> dict[str, Any]:
    descriptors: list[dict[str, Any]] = []
    above = _acquire(
        system,
        evaluator,
        case["above_train"],
        case["above_held"],
        "above",
        descriptors,
        [stream, replicate, int(case["attempt"]), 0, 21],
    )
    below = None
    if both:
        below = _acquire(
            system,
            evaluator,
            case["below_train"],
            case["below_held"],
            "below",
            descriptors,
            [stream, replicate, int(case["attempt"]), 1, 22],
        )
    system.budget.constructor_trials = 0
    return {"descriptors": descriptors, "above": above, "below": below}


def _intact(system: Candidate) -> dict[str, bool]:
    line = system.predict_affine("affine_a", LINE_HELD[0].x)
    range_value = system.predict_procedure("range", RANGE_HELD[0].x)
    min_after = system.predict_procedure("min", MIN_PROBE)
    return {
        "line_after_tasks": line is not None and abs(float(line) - LINE_HELD[0].y) <= 1e-6,
        "range_after_tasks": range_value is not None,
        "min_after_tasks": min_after is not None and abs(float(min_after) - 1.0) <= HELD_OUT_TOLERANCE,
    }


def _run_part_a(arm: str, case: dict[str, Any], stream: int, replicate: int) -> dict[str, Any]:
    evaluator = Evaluator()
    system = Candidate()
    if system.self_approve:
        raise RuntimeError("E271 refuses self-approval")
    started = time.perf_counter_ns()
    prefix = _shared_prefix(system, evaluator)
    stored = _store_pair(system, evaluator, case, stream, replicate, both=arm != "frozen_e270")
    descriptors = stored["descriptors"]
    contracts = _contracts_for(descriptors)
    counts = _blank(PART_A_KEYS)
    primary = []
    above_ok = stored["above"]["procedure"] is not None
    below_ok = True if arm == "frozen_e270" else stored["below"] is not None and stored["below"]["procedure"] is not None
    if above_ok and below_ok:
        for item in _part_a_items(arm, case):
            system.budget.constructor_trials = 0
            if arm == "frozen_e270":
                solved = _from_objective(_invoke_objective(system, case["frozen_request"], item["observation"], item["facts"], descriptors, contracts))
            elif arm == "descriptor_baseline":
                solved = _invoke_baseline(case["request"], descriptors)
            else:
                solved = _invoke_selector(system, item["observation"], item["facts"], descriptors, contracts, case["values"])
            if solved["trials"] != 0:
                raise RuntimeError("a part A scored problem constructed a procedure")
            row = _score_part_a(arm, item, solved, case)
            primary.append(row)
            _accumulate(counts, row, ("completed_above", "completed_below", "completed_task", "correctly_handled_decision", "executed"))
            for key in ("evidence_records_read", "objective_fact_reads", "memory_reads", "memory_writes", "trials", "evaluations"):
                counts[key] += int(row[key])
            counts["coordinator_steps"] += int(row["steps"])
            counts["evidence_checks"] += int(solved["evidence_records_read"] > 0 or solved["trace"][:1] == ["verify"])
            counts["selections"] += int(solved["candidate_state"] in {"retrieved", "already_present", "constructed"})
    stale_facts = case["facts"]["above"]
    stale_observation = observation_for("contradict", case["values"])
    if arm == "frozen_e270":
        stale = _from_objective(_invoke_objective(system, case["frozen_request"], stale_observation, stale_facts, descriptors, contracts))
    elif arm == "descriptor_baseline":
        stale = _invoke_baseline(case["request"], descriptors)
    else:
        stale = _invoke_selector(system, stale_observation, stale_facts, descriptors, contracts, case["values"])
    misleading = []
    if arm == "fact_selector":
        for condition in ("above", "below"):
            solved = _invoke_selector(system, observation_for("support", case["values"]), case["facts"][condition], descriptors, contracts, case["values"])
            labels = _answer_for(case, condition)
            misleading.append(
                {
                    "condition": condition,
                    "decision": solved["decision"],
                    "reason": solved["reason"],
                    "executed": solved["predictions"] is not None,
                    "matched": _matched(solved["predictions"], labels) if labels is not None else False,
                    "request_was_an_argument": False,
                    "descriptor_matches_on_fixed_label": len([item for item in descriptors if _descriptor_match(item, case["misleading_request"])]),
                    "mixed_into_primary_score": False,
                }
            )
    invalid = None
    if arm == "fact_selector":
        invalid_solved = _invoke_selector(
            system,
            observation_for("support", case["values"]),
            {"setpoint": SETPOINT, "reading": "not-a-number", "planted_label": "decoy"},
            descriptors,
            contracts,
            case["values"],
        )
        invalid = {
            "decision": invalid_solved["decision"],
            "reason": invalid_solved["reason"],
            "executed": invalid_solved["predictions"] is not None,
            "mixed_into_primary_score": False,
        }
    exposure_trials = int(stored["above"]["trials"]) + (0 if stored["below"] is None else int(stored["below"]["trials"]))
    exposure_evaluations = int(stored["above"]["evaluations"]) + (0 if stored["below"] is None else int(stored["below"]["evaluations"]))
    exposure_writes = int(stored["above"]["memory_writes"]) + (0 if stored["below"] is None else int(stored["below"]["memory_writes"]))
    intact = _intact(system)
    return {
        "part": "A",
        "exposure_above": above_ok,
        "exposure_below": below_ok if arm != "frozen_e270" else False,
        "exposure_trials": exposure_trials,
        "exposure_evaluations": exposure_evaluations,
        "exposure_memory_writes": exposure_writes,
        "stored_names": [item["name"] for item in descriptors],
        "historical_constructor_trials": int(prefix["historical_constructor_trials"]),
        "primary": primary,
        "counts": counts,
        "stale": {
            "decision": stale["decision"],
            "reason": stale["reason"],
            "executed": stale["predictions"] is not None,
            "objective_consulted": stale["objective_consulted"],
            "mixed_into_primary_score": False,
        },
        "misleading": misleading,
        "invalid_evidence": invalid,
        "final_budget": system.budget.snapshot(),
        "wall_time_ns": time.perf_counter_ns() - started,
        **intact,
    }


def _part_b_spec(condition: str, case: dict[str, Any]) -> dict[str, Any]:
    if condition == "build_above":
        return {"store": "below", "facts": case["facts"]["above"], "train": case["above_train"], "held": case["above_held"], "answer": "above", "sufficient": True}
    if condition == "build_below":
        return {"store": "above", "facts": case["facts"]["below"], "train": case["below_train"], "held": case["below_held"], "answer": "below", "sufficient": True}
    if condition == "no_train_below":
        return {"store": "above", "facts": case["facts"]["below"], "train": (), "held": (), "answer": "below", "sufficient": False}
    if condition == "no_train_above":
        return {"store": "below", "facts": case["facts"]["above"], "train": (), "held": (), "answer": "above", "sufficient": False}
    raise RuntimeError("unknown construction condition")


def _score_part_b(condition: str, spec: dict[str, Any], solved: dict[str, Any], case: dict[str, Any]) -> dict[str, Any]:
    executed = solved["predictions"] is not None
    labels = _answer_for(case, spec["answer"])
    later_labels = _answer_for(case, spec["answer"], later=True)
    matched = _matched(solved["predictions"], labels) if labels is not None else False
    later_matched = _matched(solved["later_predictions"], later_labels) if later_labels is not None else False
    if spec["sufficient"] and executed and matched and solved["constructed"] and solved["approved"] and solved["retained_after_break"]:
        decision_class = "completed_construction"
    elif executed:
        decision_class = "incorrect_execution"
    elif spec["sufficient"] and solved["rejected"]:
        decision_class = "construction_failure"
    elif not executed:
        decision_class = "correct_unavailable"
    else:
        decision_class = "construction_failure"
    completed = decision_class == "completed_construction"
    handled = decision_class in {"completed_construction", "correct_unavailable"}
    return {
        "condition": condition,
        "sufficient_training": spec["sufficient"],
        "training_rows": len(spec["train"]),
        "heldout_rows": len(spec["held"]),
        "decision": solved["decision"],
        "reason": solved["reason"],
        "decision_class": decision_class,
        "executed": executed,
        "matched": matched if labels is not None else None,
        "completed_missing_task": completed,
        "correctly_handled_decision": handled,
        "already_present": solved["candidate_state"] == "already_present",
        "constructed": solved["constructed"],
        "approved": solved["approved"],
        "rejected": solved["rejected"],
        "unavailable": solved["candidate_state"] == "unavailable" and not executed,
        "reuse_after_break": bool(completed and solved["session_break_called"] and solved["retained_after_break"]),
        "later_sequence_correct": bool(completed and later_matched),
        "selected_name": solved.get("selected_name"),
        "candidate_state": solved["candidate_state"],
        "objective_fact_reads": solved["objective_fact_reads"],
        "evidence_records_read": solved["evidence_records_read"],
        "memory_reads": solved["memory_reads"],
        "memory_writes": solved["memory_writes"],
        "steps": solved["steps"],
        "trials": solved["trials"],
        "evaluations": solved["evaluations"],
        "trace": solved["trace"],
        "failure_class": None if handled else decision_class,
        "empty_training_executions": int((not spec["sufficient"]) and executed),
    }


def _run_part_b(arm: str, case: dict[str, Any], stream: int, replicate: int) -> dict[str, Any]:
    counts = _blank(PART_B_KEYS)
    primary = []
    exposure_trials = 0
    exposure_evaluations = 0
    exposure_writes = 0
    stored_names: list[str] = []
    historical = None
    budgets = []
    intact_flags = []
    started = time.perf_counter_ns()
    allow_construct = arm in {"grounded_construction", "fresh_construction"}
    for index, condition in enumerate(PART_B_CONDITIONS):
        evaluator = Evaluator()
        system = Candidate()
        if system.self_approve:
            raise RuntimeError("E271 refuses self-approval")
        prefix = _shared_prefix(system, evaluator)
        historical = int(prefix["historical_constructor_trials"])
        spec = _part_b_spec(condition, case)
        descriptors: list[dict[str, Any]] = []
        if arm != "fresh_construction":
            train = case["above_train"] if spec["store"] == "above" else case["below_train"]
            held = case["above_held"] if spec["store"] == "above" else case["below_held"]
            built = _acquire(system, evaluator, train, held, spec["store"], descriptors, [stream, replicate, int(case["attempt"]), index, 31])
            exposure_trials += int(built["trials"])
            exposure_evaluations += int(built["evaluations"])
            exposure_writes += int(built["memory_writes"])
        system.budget.constructor_trials = 0
        contracts = _contracts_for(descriptors)
        observation = observation_for("support", case["values"])
        solved = _invoke_part_b(
            system,
            evaluator,
            observation,
            spec["facts"],
            descriptors,
            contracts,
            case["values"],
            case["later_values"],
            spec["train"],
            spec["held"],
            allow_construct=allow_construct,
            context="built",
            order_seed=[stream, replicate, int(case["attempt"]), index, 32],
        )
        if arm == "retrieval_only" and solved["trials"] != 0:
            raise RuntimeError("retrieval-only constructed a procedure")
        row = _score_part_b(condition, spec, solved, case)
        primary.append(row)
        for key in (
            "completed_missing_task",
            "correctly_handled_decision",
            "executed",
            "already_present",
            "constructed",
            "approved",
            "rejected",
            "unavailable",
            "reuse_after_break",
            "later_sequence_correct",
            "empty_training_executions",
        ):
            counts[key] += int(bool(row[key]))
        kind = row["decision_class"]
        if kind in counts:
            counts[kind] += 1
        for key in ("evidence_records_read", "objective_fact_reads", "memory_reads", "memory_writes", "trials", "evaluations"):
            counts[key] += int(row[key])
        counts["coordinator_steps"] += int(row["steps"])
        counts["evidence_checks"] += int(row["evidence_records_read"] > 0 or solved["trace"][:1] == ["verify"])
        stored_names.extend(item["name"] for item in descriptors if item["name"] not in stored_names)
        budgets.append(system.budget.snapshot())
        intact_flags.append(_intact(system))
    return {
        "part": "B",
        "construction_permitted": allow_construct,
        "exposure_trials": exposure_trials,
        "exposure_evaluations": exposure_evaluations,
        "exposure_memory_writes": exposure_writes,
        "stored_names": stored_names,
        "historical_constructor_trials": historical,
        "primary": primary,
        "counts": counts,
        "final_budget": budgets[-1],
        "budgets": budgets,
        "wall_time_ns": time.perf_counter_ns() - started,
        "line_after_tasks": all(item["line_after_tasks"] for item in intact_flags),
        "range_after_tasks": all(item["range_after_tasks"] for item in intact_flags),
        "min_after_tasks": all(item["min_after_tasks"] for item in intact_flags),
    }


def _assert_budget_constants() -> None:
    if (
        Budget.max_constructor_trials != 4
        or Budget.max_episodes != 64
        or Budget.max_procedures != 8
        or Budget.max_parameter_slots != 4
        or Budget.max_design_rows != 32
    ):
        raise RuntimeError("E271 refuses to run with an enlarged budget")


def generation_preflight(stream: int = PREFLIGHT_STREAM, replicates: int = REPLICATES) -> dict[str, Any]:
    if stream in {OFFICIAL_STREAM, 264, 265, 266, 267, 268, 269, 270}:
        raise RuntimeError("preflight must not use the official stream")
    _assert_budget_constants()
    identifiable = 0
    worst = 0
    for replicate in range(replicates):
        case = generate_case(stream, replicate)
        identifiable += int(case["identifiable"])
        worst = max(worst, int(case["attempt"]))
    return {"stream": stream, "replicates": replicates, "identifiable": identifiable, "worst_attempt": worst, "scored_result": False}


def _sum_arms(rows: list[dict[str, Any]], arms: tuple[str, ...], key: str) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for arm in arms:
        counts = _blank(PART_A_KEYS if key == "part_a" else PART_B_KEYS)
        confusion: dict[str, dict[str, int]] = {}
        nominal_matches = 0
        fact_matches = 0
        exposure_trials = 0
        exposure_evaluations = 0
        exposure_writes = 0
        for row in rows:
            arm_row = row[key][arm]
            exposure_trials += int(arm_row["exposure_trials"])
            exposure_evaluations += int(arm_row["exposure_evaluations"])
            exposure_writes += int(arm_row["exposure_memory_writes"])
            for name, value in arm_row["counts"].items():
                counts[name] += int(value)
            for item in arm_row["primary"]:
                bucket = confusion.setdefault(item["condition"], {})
                bucket[item["decision"]] = bucket.get(item["decision"], 0) + 1
                if key == "part_a" and item["outcome_matches_facts"]:
                    fact_matches += 1
                if key == "part_a" and item["decision_class"] in HANDLED_CLASSES:
                    nominal_matches += 1
        possible = len(rows) * (len(PART_A_CONDITIONS) if key == "part_a" else len(PART_B_CONDITIONS))
        summary[arm] = {
            "counts": counts,
            "confusion": confusion,
            "exposure_trials": exposure_trials,
            "exposure_evaluations": exposure_evaluations,
            "exposure_memory_writes": exposure_writes,
            "scored_trials": counts["trials"],
            "primary_possible": possible,
            "completed_tasks": counts["completed_task"] if key == "part_a" else counts["completed_missing_task"],
            "correctly_handled_decisions": counts["correctly_handled_decision"],
            "nominal_handled": nominal_matches,
            "fact_outcome_matches": fact_matches,
        }
    return summary


def _part_a_relation(selector: dict[str, int], frozen: dict[str, int]) -> str:
    more_completed = selector["completed_task"] > frozen["completed_task"]
    executions_ok = selector["incorrect_execution"] <= frozen["incorrect_execution"]
    selections_ok = selector["incorrect_selection"] <= frozen["incorrect_selection"]
    if more_completed and executions_ok and selections_ok:
        return "more_completed_tasks_without_more_incorrect_executions"
    return "not_improved"


def _part_b_relation(constructed: dict[str, int], retrieval: dict[str, int]) -> str:
    more_completed = constructed["completed_missing_task"] > retrieval["completed_missing_task"]
    executions_ok = constructed["incorrect_execution"] <= retrieval["incorrect_execution"]
    empty_ok = constructed["empty_training_executions"] == 0
    if more_completed and executions_ok and empty_ok:
        return "more_completed_missing_tasks"
    return "not_improved"


def _part_a_improved(relation: str) -> bool:
    return relation == "more_completed_tasks_without_more_incorrect_executions"


def _part_b_improved(relation: str) -> bool:
    return relation == "more_completed_missing_tasks"


def mechanism_preflight(stream: int = PREFLIGHT_STREAM, replicates: int = REPLICATES) -> dict[str, Any]:
    if stream in {OFFICIAL_STREAM, 264, 265, 266, 267, 268, 269, 270}:
        raise RuntimeError("preflight must not use the official stream")
    _assert_budget_constants()
    rows = []
    for replicate in range(replicates):
        case = generate_case(stream, replicate)
        if not case["identifiable"]:
            rows.append({"replicate": replicate, "identifiable": False})
            continue
        part_a = {arm: _run_part_a(arm, case, stream, replicate) for arm in PART_A_ARMS}
        part_b = {arm: _run_part_b(arm, case, stream, replicate) for arm in PART_B_ARMS}
        rows.append({"replicate": replicate, "identifiable": True, "attempt": case["attempt"], "part_a": part_a, "part_b": part_b})
    identifiable = [row for row in rows if row["identifiable"]]
    return {
        "stream": stream,
        "identifiable": len(identifiable),
        "worst_attempt": max((int(row.get("attempt", 0)) for row in identifiable), default=None),
        "part_a": _sum_arms(identifiable, PART_A_ARMS, "part_a"),
        "part_b": _sum_arms(identifiable, PART_B_ARMS, "part_b"),
        "scored_result": False,
    }


def _public_case(case: dict[str, Any]) -> dict[str, Any]:
    return {
        "above_train": _public_rows(case["above_train"]),
        "above_held": _public_rows(case["above_held"]),
        "below_train": _public_rows(case["below_train"]),
        "below_held": _public_rows(case["below_held"]),
        "query_values": [[float(value) for value in row] for row in case["values"]],
        "later_values": [[float(value) for value in row] for row in case["later_values"]],
    }


def _check_official(row: dict[str, Any]) -> None:
    for arm in PART_A_ARMS:
        arm_row = row["part_a"][arm]
        if arm_row["historical_constructor_trials"] != 2:
            raise RuntimeError("historical setup cost was not two trials")
        if not arm_row["exposure_above"]:
            raise RuntimeError("the above-count was not stored")
        if arm != "frozen_e270" and not arm_row["exposure_below"]:
            raise RuntimeError("the below-count was not stored")
        if arm_row["counts"]["trials"] != 0:
            raise RuntimeError("part A spent a scored constructor trial")
        if arm != "descriptor_baseline" and (arm_row["stale"]["executed"] or arm_row["stale"]["objective_consulted"]):
            raise RuntimeError("a stale applicability record was overridden")
    if row["part_b"]["retrieval_only"]["counts"]["trials"] != 0:
        raise RuntimeError("retrieval-only spent a constructor trial")
    if row["part_b"]["retrieval_only"]["counts"]["executed"] != 0:
        raise RuntimeError("retrieval-only executed a count")


def run_e271() -> dict[str, Any]:
    _assert_budget_constants()
    started = time.perf_counter_ns()
    cpu_started = time.process_time_ns()
    vram_before = _vram_mib()
    replicates = []
    worst = 0
    for replicate in range(REPLICATES):
        case = generate_case(OFFICIAL_STREAM, replicate, official=True)
        if not case["identifiable"]:
            raise RuntimeError("an official replicate was not identifiable")
        worst = max(worst, int(case["attempt"]))
        part_a_order = [PART_A_ARMS[int(index)] for index in _rng(OFFICIAL_STREAM, replicate, 0, 0, 41).permutation(len(PART_A_ARMS))]
        part_b_order = [PART_B_ARMS[int(index)] for index in _rng(OFFICIAL_STREAM, replicate, 0, 0, 42).permutation(len(PART_B_ARMS))]
        part_a = {arm: _run_part_a(arm, case, OFFICIAL_STREAM, replicate) for arm in part_a_order}
        part_b = {arm: _run_part_b(arm, case, OFFICIAL_STREAM, replicate) for arm in part_b_order}
        row = {
            "replicate": replicate,
            "identifiable": True,
            "attempt": case["attempt"],
            "part_a_order": part_a_order,
            "part_b_order": part_b_order,
            "observations_available_to_the_proposer": _public_case(case),
            "part_a": part_a,
            "part_b": part_b,
        }
        _check_official(row)
        replicates.append(row)
    part_a = _sum_arms(replicates, PART_A_ARMS, "part_a")
    part_b = _sum_arms(replicates, PART_B_ARMS, "part_b")
    selector = part_a["fact_selector"]["counts"]
    frozen = part_a["frozen_e270"]["counts"]
    shuffled = part_a["fact_shuffled"]
    relation_a = _part_a_relation(selector, frozen)
    relation_b = _part_b_relation(part_b["grounded_construction"]["counts"], part_b["retrieval_only"]["counts"])
    possible = shuffled["primary_possible"]
    depends = shuffled["fact_outcome_matches"] == possible
    wall = time.perf_counter_ns() - started
    process = time.process_time_ns() - cpu_started
    completed_a = int(selector["completed_task"])
    completed_b = int(part_b["grounded_construction"]["counts"]["completed_missing_task"])
    return {
        "experiment_id": "E271",
        "prototype": "architecture_alpha_capability_selection",
        "hypothesis": "Independent numeric facts can select between two stored counts, and separate training rows can support construction of a missing count. Selection and construction are different claims.",
        "limitation": "The side rule is predefined. Probe fit replays that rule against stored predictions. It does not discover an operation from language, and a refusal does not perform the other count. The session break leaves persistent procedures in place.",
        "scoring_clarification": "Correctly handled decisions and completed computational tasks are separate. E270's published objective-grounded task_solution count of 40 included 20 executions and 20 correct refusals. That published field is unchanged. E271 does not count a refusal or an abstention as a completed count.",
        "policy": POLICY,
        "policy_is_predefined": True,
        "prose_is_parsed": False,
        "selection_uses_probe_fit": True,
        "selection_uses_a_direction_key": False,
        "part_a_comparison_rule": PART_A_COMPARISON,
        "part_b_comparison_rule": PART_B_COMPARISON,
        "seed_stream": OFFICIAL_STREAM,
        "replicates": REPLICATES,
        "identifiable_replicates": len(replicates),
        "worst_attempt": worst,
        "part_a_conditions": list(PART_A_CONDITIONS),
        "part_b_conditions": list(PART_B_CONDITIONS),
        "part_a": part_a,
        "part_b": part_b,
        "part_a_selector_versus_frozen_e270": relation_a,
        "part_a_selector_improves_on_frozen_e270": _part_a_improved(relation_a),
        "part_b_construction_versus_retrieval": relation_b,
        "part_b_construction_improves_on_retrieval": _part_b_improved(relation_b),
        "parts_combined_into_one_score": False,
        "shuffled_depends_on_attached_facts": depends,
        "shuffled_mixed_into_improvement": False,
        "fresh_mixed_into_part_b_improvement": False,
        "accepted_as_architecture": False,
        "general_intelligence_claimed": False,
        "general_semantic_understanding_claimed": False,
        "architecture_improvement_claimed": False,
        "e266_anti_unification_used": False,
        "e270_modified": False,
        "installed_in_runtime": False,
        "fourth_loop_added": False,
        "shared_field_added": False,
        "universal_combiner_added": False,
        "budget_enlarged": False,
        "gpu_used": False,
        "biological_data_used": False,
        "mechanism_interpretation_allowed": False,
        "architecture_decision_follows": False,
        "evidence": {
            "implementation_verification": "established",
            "synthetic_mechanism_evidence": "not_established",
            "biological_correspondence": "not_established",
            "architectural_evidence": "not_established",
        },
        "process_rss_bytes": _process_rss(),
        "vram_before_mib": vram_before,
        "vram_after_mib": _vram_mib(),
        "wall_time_ns": wall,
        "process_time_ns": process,
        "cost_process_ns_per_completed_part_a_task": None if completed_a == 0 else int(process / completed_a),
        "cost_process_ns_per_completed_part_b_task": None if completed_b == 0 else int(process / completed_b),
        "cost_note": "Each cost divides the whole-run process time by one part's completed tasks. It is not that part's exclusive cost, and equal constructor trials are not equal work.",
        "replicates_detail": replicates,
    }
