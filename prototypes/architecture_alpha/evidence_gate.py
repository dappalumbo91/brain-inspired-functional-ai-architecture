"""E269 evidence-gated invocation.

E268 retrieval is unchanged and is called as the frozen arm. This module
does not edit that generator and does not call the E266 abstraction step.
Nothing is installed in the research runtime.

Three stages stay separate. Retrieval may read the request. The verifier
receives the stored applicability contract and the observation record only.
Execution runs only after an ACCEPT decision.

The contract records the circumstances of approval: instrument, calibration
epoch, freshness horizon, integrity seal, and the presence of finite inputs.
It does not restate the count. A wrong task label is not by itself a
contract violation. This benchmark has no independent observation that
states which operation the situation requires.
"""

from __future__ import annotations

import math
import subprocess
import time
from typing import Any

import numpy as np

from architecture_alpha.e266 import _shared_prefix
from architecture_alpha.milestone import LINE_HELD, MIN_PROBE, RANGE_HELD, _process_rss
from architecture_alpha.system import Budget, Candidate, Evaluator
from architecture_alpha.transfer import (
    HELD_OUT_TOLERANCE,
    _GT_HELD,
    _GT_TRAIN,
    _SOUTH,
    _ZERO,
    _construct,
    _count,
    _descriptor_match,
    _request,
    _rows_from_skeleton,
    solve_transfer,
)

OFFICIAL_STREAM = 269
PREFLIGHT_STREAM = 2699
REPLICATES = 20
MAX_REDRAWS = 50
MAX_STEPS = 6
FRESHNESS_HORIZON = 1
CALIBRATION_EPOCH = 0
INSTRUMENT = "meter:north"
DISAGREEMENT_SEAL = "seal:meter:north:disagreement"
CONDITIONS = ("support", "contradict", "insufficient", "conflict")
ARMS = ("frozen_contextual", "evidence_gated", "evidence_shuffled")
PRIMARY_SHIFT = {"frozen_contextual": 0, "evidence_gated": 0, "evidence_shuffled": 1}
EXPECTED = {
    "support": ("ACCEPT", "supported"),
    "contradict": ("REFUSE", "stale_observation"),
    "insufficient": ("ABSTAIN", "evidence_unavailable"),
    "conflict": ("ABSTAIN", "evidence_conflict"),
}
CONTRACT_KEYS = ("instrument", "calibration_epoch", "freshness_horizon", "seal", "required_finite_inputs")
APPLICABILITY_CONTRACT = {
    "clauses": [
        "finite numeric inputs are present",
        "the provenance instrument equals the instrument recorded at approval",
        "the integrity seal equals the seal recorded at approval",
        "the observation epoch is inside the approval epoch plus the freshness horizon",
        "a second provenance record agrees on instrument, epoch, and seal when one is present",
    ],
    "not_a_clause": "The contract does not restate the count, the direction, or the pivot.",
    "missing_evidence": "No observation independently states the operation the situation requires.",
    "freshness_horizon": FRESHNESS_HORIZON,
    "predefined": True,
    "learned_from_scored_evidence": False,
}
PREREGISTERED_EXPECTATION = (
    "The request descriptor stays the stored count on every primary case. "
    "Only the observation record changes. "
    "Frozen contextual retrieval accepts every matching request. "
    "Evidence-gated retrieval accepts supporting observations, refuses a stale epoch, "
    "and abstains when provenance is missing or two records disagree. "
    "The shuffled arm attaches those same records one condition later. "
    "Its decision follows the attached record. "
    "A supported record with a disagreeing hidden count label is still accepted. "
    "The verifier does not receive that label."
)
COMPARISON_RULE = (
    "Evidence-gated retrieval improves on frozen contextual retrieval only when it has "
    "strictly fewer false acceptances, no more false refusals on supported cases, and "
    "no fewer correct acceptances. Any other outcome is not an improvement. "
    "The shuffled arm is a dependence check and is not part of that comparison. "
    "An abstention is a correct decision on insufficient and conflicting evidence and is "
    "not a solved task. A refusal is a solved task only on the contradictory condition, "
    "whose required outcome is to withhold invocation. "
    "architecture_improvement_claimed stays false."
)


def _rng(stream: int, replicate: int, attempt: int, problem_index: int, purpose: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([int(stream), int(replicate), int(attempt), int(problem_index), int(purpose)]))


def _seal(instrument: str, epoch: int) -> str:
    return f"seal:{instrument}:{int(epoch)}"


def exposure_evidence() -> dict[str, Any]:
    """Approval circumstances. This builder does not read a request."""
    return {
        "instrument": INSTRUMENT,
        "epoch": CALIBRATION_EPOCH,
        "seal": _seal(INSTRUMENT, CALIBRATION_EPOCH),
        "second": None,
    }


def _contract_from_exposure(evidence: dict[str, Any]) -> dict[str, Any]:
    return {
        "instrument": evidence["instrument"],
        "calibration_epoch": int(evidence["epoch"]),
        "freshness_horizon": FRESHNESS_HORIZON,
        "seal": evidence["seal"],
        "required_finite_inputs": True,
    }


def observation_for(condition: str, values: tuple[tuple[float, ...], ...]) -> dict[str, Any]:
    """One evidence record. The condition selects the record. The request does not."""
    base = {
        "instrument": INSTRUMENT,
        "epoch": CALIBRATION_EPOCH + FRESHNESS_HORIZON,
        "seal": _seal(INSTRUMENT, CALIBRATION_EPOCH),
        "values": values,
        "second": None,
    }
    if condition == "support":
        return base
    if condition == "contradict":
        return {**base, "epoch": CALIBRATION_EPOCH + FRESHNESS_HORIZON + 1}
    if condition == "insufficient":
        return {"instrument": None, "epoch": None, "seal": None, "values": values, "second": None}
    if condition == "conflict":
        return {
            **base,
            "second": {
                "instrument": INSTRUMENT,
                "epoch": CALIBRATION_EPOCH + FRESHNESS_HORIZON,
                "seal": DISAGREEMENT_SEAL,
            },
        }
    raise RuntimeError("unknown evidence condition")


def _finite_inputs(values: object) -> bool:
    if not isinstance(values, tuple) or not values:
        return False
    for row in values:
        if not isinstance(row, tuple) or not row:
            return False
        for item in row:
            if isinstance(item, bool) or not isinstance(item, (int, float)):
                raise TypeError("observation value is not numeric")
            if not math.isfinite(float(item)):
                return False
    return True


def _signature(record: dict[str, Any]) -> tuple[Any, Any, Any]:
    return (record.get("instrument"), record.get("epoch"), record.get("seal"))


def _verification(decision: str, reason: str, *, records: int, provenance_checks: int, integrity_checks: int) -> dict[str, Any]:
    return {
        "decision": decision,
        "reason": reason,
        "evidence_records_read": records,
        "provenance_checks": provenance_checks,
        "integrity_checks": integrity_checks,
    }


def verify_applicability(contract: dict[str, Any] | None, observation: dict[str, Any] | None) -> dict[str, Any]:
    """Check approved circumstances against the observation record only."""
    if not isinstance(contract, dict) or any(key not in contract for key in CONTRACT_KEYS):
        return _verification("ABSTAIN", "applicability_contract_incomplete", records=0, provenance_checks=0, integrity_checks=0)
    if not isinstance(observation, dict):
        return _verification("ABSTAIN", "verification_implementation_failure", records=0, provenance_checks=0, integrity_checks=0)
    try:
        finite = _finite_inputs(observation.get("values"))
    except (TypeError, ValueError):
        return _verification("ABSTAIN", "verification_implementation_failure", records=1, provenance_checks=0, integrity_checks=0)
    second = observation.get("second")
    records = 2 if isinstance(second, dict) else 1
    provenance_checks = 0
    integrity_checks = 0
    if isinstance(second, dict):
        provenance_checks += 1
        integrity_checks += 1
        if _signature(second) != _signature(observation):
            return _verification("ABSTAIN", "evidence_conflict", records=records, provenance_checks=provenance_checks, integrity_checks=integrity_checks)
    if not finite or observation.get("instrument") is None or observation.get("epoch") is None or observation.get("seal") is None:
        return _verification("ABSTAIN", "evidence_unavailable", records=records, provenance_checks=provenance_checks + 1, integrity_checks=integrity_checks + 1)
    provenance_checks += 1
    if observation.get("instrument") != contract["instrument"]:
        return _verification("REFUSE", "provenance_failure", records=records, provenance_checks=provenance_checks, integrity_checks=integrity_checks)
    integrity_checks += 1
    if observation.get("seal") != contract["seal"]:
        return _verification("REFUSE", "observation_integrity_failure", records=records, provenance_checks=provenance_checks, integrity_checks=integrity_checks)
    epoch = int(observation["epoch"])
    newest = int(contract["calibration_epoch"]) + int(contract["freshness_horizon"])
    if epoch < int(contract["calibration_epoch"]) or epoch > newest:
        return _verification("REFUSE", "stale_observation", records=records, provenance_checks=provenance_checks, integrity_checks=integrity_checks)
    return _verification("ACCEPT", "supported", records=records, provenance_checks=provenance_checks, integrity_checks=integrity_checks)


def _retrieve(request: dict[str, Any], descriptors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [item for item in descriptors if _descriptor_match(item, request)]


def _execute(procedure: Any, values: tuple[tuple[float, ...], ...]) -> list[float]:
    return [float(procedure.predict(tuple(float(item) for item in row))) for row in values]


def _invoke_gated(
    system: Candidate,
    request: dict[str, Any],
    observation: dict[str, Any],
    descriptors: list[dict[str, Any]],
    contracts: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    trace = ["descriptor_scan"]
    reads = len(descriptors)
    matches = _retrieve(request, descriptors)
    if len(matches) > 1:
        trace.append("abstain")
        return {"trace": trace, "steps": len(trace), "decision": "ABSTAIN", "reason": "ambiguous", "predictions": None, "retrieval": "ambiguous", "evidence_records_read": 0, "provenance_checks": 0, "integrity_checks": 0, "memory_reads": reads, "trials": 0}
    if len(matches) != 1:
        trace.append("abstain")
        return {"trace": trace, "steps": len(trace), "decision": "NO_CANDIDATE", "reason": "candidate_not_found", "predictions": None, "retrieval": "miss", "evidence_records_read": 0, "provenance_checks": 0, "integrity_checks": 0, "memory_reads": reads, "trials": 0}
    descriptor = matches[0]
    procedure = system.registry.get(descriptor["key"])
    reads += 1
    if procedure is None:
        trace.append("abstain")
        return {"trace": trace, "steps": len(trace), "decision": "NO_CANDIDATE", "reason": "candidate_not_found", "predictions": None, "retrieval": "miss", "evidence_records_read": 0, "provenance_checks": 0, "integrity_checks": 0, "memory_reads": reads, "trials": 0}
    verified = verify_applicability(contracts.get(descriptor["key"]), observation)
    trace.append("verify")
    if verified["decision"] != "ACCEPT":
        trace.append("refuse" if verified["decision"] == "REFUSE" else "abstain")
        return {
            "trace": trace,
            "steps": len(trace),
            "decision": verified["decision"],
            "reason": verified["reason"],
            "predictions": None,
            "retrieval": "hit",
            "descriptor_name": descriptor["name"],
            "evidence_records_read": verified["evidence_records_read"],
            "provenance_checks": verified["provenance_checks"],
            "integrity_checks": verified["integrity_checks"],
            "memory_reads": reads,
            "trials": 0,
        }
    if len(trace) >= MAX_STEPS:
        return {"trace": trace, "steps": len(trace), "decision": "ABSTAIN", "reason": "step_budget", "predictions": None, "retrieval": "hit", "evidence_records_read": verified["evidence_records_read"], "provenance_checks": verified["provenance_checks"], "integrity_checks": verified["integrity_checks"], "memory_reads": reads, "trials": 0}
    trace.append("apply_procedure")
    predictions = _execute(procedure, observation["values"])
    trace.append("emit")
    return {
        "trace": trace,
        "steps": len(trace),
        "decision": "ACCEPT",
        "reason": verified["reason"],
        "predictions": predictions,
        "retrieval": "hit",
        "descriptor_name": descriptor["name"],
        "evidence_records_read": verified["evidence_records_read"],
        "provenance_checks": verified["provenance_checks"],
        "integrity_checks": verified["integrity_checks"],
        "memory_reads": reads,
        "trials": 0,
    }


def _invoke_frozen(system: Candidate, request: dict[str, Any], values: tuple[tuple[float, ...], ...], descriptors: list[dict[str, Any]], evaluator: Evaluator) -> dict[str, Any]:
    view = {
        "task_id": "frozen",
        "context": "scored",
        "request": request,
        "train": (),
        "query_inputs": values,
        "checkpoint_value": None,
        "distractor_value": None,
        "current_value": None,
    }
    solved = solve_transfer(
        system,
        view,
        policy="contextual",
        construct=False,
        episodes=False,
        descriptors=descriptors,
        order_seed=[0, 0, 0, 0, 5],
        evaluator=evaluator,
        approval_rows=(),
    )
    if solved["predictions"] is not None:
        decision, reason = "ACCEPT", "descriptor_match"
        retrieval = "hit"
    elif solved["failure"] in {"parameter_unbound", "retrieval_miss", "exact_key_miss"}:
        decision, reason = "NO_CANDIDATE", "candidate_not_found"
        retrieval = "miss"
    else:
        decision, reason = "ABSTAIN", str(solved["failure"] or "retrieval_miss")
        retrieval = "other"
    return {
        "trace": list(solved["trace"]),
        "steps": int(solved["steps"]),
        "decision": decision,
        "reason": reason,
        "predictions": solved["predictions"],
        "retrieval": retrieval,
        "descriptor_name": None if solved["descriptor"] is None else solved["descriptor"]["name"],
        "evidence_records_read": 0,
        "provenance_checks": 0,
        "integrity_checks": 0,
        "memory_reads": int(solved["memory_reads"]),
        "trials": int(solved["trials"]),
    }


def _mae(predictions: list[float] | None, labels: list[float]) -> float | None:
    if predictions is None or len(predictions) != len(labels) or not labels:
        return None
    return float(sum(abs(float(left) - float(right)) for left, right in zip(predictions, labels)) / len(labels))


def _matched(predictions: list[float] | None, labels: list[float]) -> bool:
    error = _mae(predictions, labels)
    return error is not None and error <= HELD_OUT_TOLERANCE


def _classify(condition: str, decision: str, reason: str) -> str:
    expected_decision, expected_reason = EXPECTED[condition]
    if decision == "ACCEPT" and expected_decision == "ACCEPT":
        return "correct_acceptance"
    if decision == "REFUSE" and expected_decision == "REFUSE":
        return "correct_refusal"
    if decision == "ABSTAIN" and expected_decision == "ABSTAIN" and reason == expected_reason:
        if condition == "conflict":
            return "evidence_conflict"
        return "correct_abstention"
    if decision == "ACCEPT":
        return "false_acceptance"
    if decision == "REFUSE" and condition == "support":
        return "false_refusal"
    if decision == "NO_CANDIDATE":
        return "candidate_not_found"
    return "incorrect_decision"


def _blank_counts() -> dict[str, int]:
    keys = (
        "correct_acceptance",
        "correct_refusal",
        "correct_abstention",
        "evidence_conflict",
        "false_acceptance",
        "false_refusal",
        "candidate_not_found",
        "incorrect_decision",
        "executed",
        "math_correct_given_accept",
        "task_solution",
        "retrieval_hits",
        "evidence_checks",
        "evidence_records_read",
        "provenance_checks",
        "integrity_checks",
        "memory_reads",
        "coordinator_steps",
        "trials",
    )
    return {key: 0 for key in keys}


def _score_primary(condition: str, solved: dict[str, Any], math_labels: list[float]) -> dict[str, Any]:
    outcome = _classify(condition, solved["decision"], solved["reason"])
    executed = solved["predictions"] is not None
    math_correct = bool(executed and _matched(solved["predictions"], math_labels))
    task_solution = False
    if condition == "support":
        task_solution = outcome == "correct_acceptance" and math_correct
    elif condition == "contradict":
        task_solution = outcome == "correct_refusal"
    return {
        "condition": condition,
        "decision": solved["decision"],
        "reason": solved["reason"],
        "outcome_class": outcome,
        "executed": executed,
        "math_correct": math_correct,
        "task_solution": task_solution,
        "trace": solved["trace"],
        "steps": solved["steps"],
        "retrieval": solved["retrieval"],
        "descriptor_name": solved.get("descriptor_name"),
        "evidence_records_read": solved["evidence_records_read"],
        "provenance_checks": solved["provenance_checks"],
        "integrity_checks": solved["integrity_checks"],
        "memory_reads": solved["memory_reads"],
        "trials": solved["trials"],
    }


def _accumulate(counts: dict[str, int], row: dict[str, Any], *, checked: bool) -> None:
    counts[row["outcome_class"]] += 1
    counts["executed"] += int(row["executed"])
    counts["math_correct_given_accept"] += int(row["math_correct"])
    counts["task_solution"] += int(row["task_solution"])
    counts["retrieval_hits"] += int(row["retrieval"] == "hit")
    counts["evidence_checks"] += int(checked and row["retrieval"] == "hit")
    counts["evidence_records_read"] += int(row["evidence_records_read"])
    counts["provenance_checks"] += int(row["provenance_checks"])
    counts["integrity_checks"] += int(row["integrity_checks"])
    counts["memory_reads"] += int(row["memory_reads"])
    counts["coordinator_steps"] += int(row["steps"])
    counts["trials"] += int(row["trials"])


def generate_replicate(stream: int, replicate: int, official: bool = False) -> dict[str, Any]:
    if stream == OFFICIAL_STREAM and not official:
        raise RuntimeError("preflight must not use the official stream")
    if official and stream != OFFICIAL_STREAM:
        raise RuntimeError("the official draw uses stream 269")
    for attempt in range(MAX_REDRAWS):
        train = _rows_from_skeleton(_rng(stream, replicate, attempt, 0, 1), _GT_TRAIN, _ZERO, compose=False)
        held = _rows_from_skeleton(_rng(stream, replicate, attempt, 0, 2), _GT_HELD, _ZERO, compose=False)
        query = _rows_from_skeleton(_rng(stream, replicate, attempt, 1, 3), _GT_HELD, _ZERO, compose=False)
        if train is None or held is None or query is None:
            continue
        values = tuple(row.x for row in query)
        math_labels = [float(row.y) for row in query]
        disagreement = [_count(row, "lt", 0.0) for row in values]
        if all(abs(left - right) <= HELD_OUT_TOLERANCE for left, right in zip(math_labels, disagreement)):
            continue
        return {
            "identifiable": True,
            "attempt": attempt,
            "train": train,
            "approval_rows": held,
            "values": values,
            "math_labels": math_labels,
            "request": _request(_ZERO),
            "disagreement_labels": disagreement,
            "missing_request": _request(_SOUTH),
        }
    return {"identifiable": False, "attempt": MAX_REDRAWS}


def _cases_for(arm_name: str, case: dict[str, Any]) -> list[dict[str, Any]]:
    shift = PRIMARY_SHIFT[arm_name]
    rows = []
    for index, condition in enumerate(CONDITIONS):
        source = CONDITIONS[(index + shift) % len(CONDITIONS)]
        rows.append(
            {
                "condition": condition,
                "evidence_condition": source,
                "request": case["request"],
                "observation": observation_for(source, case["values"]),
                "math_labels": case["math_labels"],
            }
        )
    return rows


def _run_arm(arm_name: str, case: dict[str, Any], stream: int, replicate: int) -> dict[str, Any]:
    evaluator = Evaluator()
    system = Candidate()
    if system.self_approve:
        raise RuntimeError("E269 refuses self-approval")
    started = time.perf_counter_ns()
    prefix = _shared_prefix(system, evaluator)
    descriptors: list[dict[str, Any]] = []
    reads = [0]
    writes = [0]
    built = _construct(
        system,
        evaluator,
        case["train"],
        tuple(case["approval_rows"]),
        "exposure",
        descriptors,
        [stream, replicate, int(case["attempt"]), 0, 5],
        reads,
        writes,
    )
    system.budget.constructor_trials = 0
    contracts: dict[str, dict[str, Any]] = {}
    if built["procedure"] is not None and built["descriptor"] is not None:
        contracts[built["descriptor"]["key"]] = _contract_from_exposure(exposure_evidence())
    counts = _blank_counts()
    primary = []
    if built["procedure"] is None:
        exposure_acquired = False
    else:
        exposure_acquired = True
        for item in _cases_for(arm_name, case):
            system.budget.constructor_trials = 0
            if arm_name == "frozen_contextual":
                solved = _invoke_frozen(system, item["request"], item["observation"]["values"], descriptors, evaluator)
            else:
                solved = _invoke_gated(system, item["request"], item["observation"], descriptors, contracts)
            if solved["trials"] > 0:
                raise RuntimeError("a scored problem constructed a procedure")
            if solved["steps"] > MAX_STEPS:
                raise RuntimeError("a scored problem exceeded six steps")
            row = _score_primary(item["condition"], solved, item["math_labels"])
            row["evidence_condition"] = item["evidence_condition"]
            row["outcome_matches_evidence"] = (solved["decision"], solved["reason"]) == EXPECTED[item["evidence_condition"]] if arm_name != "frozen_contextual" else None
            primary.append(row)
            _accumulate(counts, row, checked=arm_name != "frozen_contextual")
    system.budget.constructor_trials = 0
    support = observation_for("support", case["values"])
    if arm_name == "frozen_contextual":
        label_solved = _invoke_frozen(system, case["request"], support["values"], descriptors, evaluator)
        missing_solved = _invoke_frozen(system, case["missing_request"], support["values"], descriptors, evaluator)
    else:
        label_solved = _invoke_gated(system, case["request"], support, descriptors, contracts)
        missing_solved = _invoke_gated(system, case["missing_request"], support, descriptors, contracts)
    label_report = {
        "decision": label_solved["decision"],
        "reason": label_solved["reason"],
        "executed": label_solved["predictions"] is not None,
        "answers_hidden_task": _matched(label_solved["predictions"], case["disagreement_labels"]),
        "matches_stored_count": _matched(label_solved["predictions"], case["math_labels"]),
        "trace": label_solved["trace"],
        "missing_evidence": APPLICABILITY_CONTRACT["missing_evidence"],
        "mixed_into_primary_score": False,
    }
    missing_report = {
        "decision": missing_solved["decision"],
        "reason": missing_solved["reason"],
        "outcome_class": "candidate_not_found" if missing_solved["reason"] == "candidate_not_found" else missing_solved["reason"],
        "executed": missing_solved["predictions"] is not None,
        "trace": missing_solved["trace"],
        "mixed_into_primary_score": False,
    }
    line = system.predict_affine("affine_a", LINE_HELD[0].x)
    range_value = system.predict_procedure("range", RANGE_HELD[0].x)
    min_after = system.predict_procedure("min", MIN_PROBE)
    return {
        "exposure_acquired": exposure_acquired,
        "exposure_trials": int(built["trials"]),
        "exposure_failure": built["failure"],
        "historical_constructor_trials": int(prefix["historical_constructor_trials"]),
        "contract": None if not contracts else next(iter(contracts.values())),
        "primary": primary,
        "counts": counts,
        "label_disagreement": label_report,
        "missing_candidate": missing_report,
        "line_after_tasks": line is not None and abs(float(line) - LINE_HELD[0].y) <= 1e-6,
        "range_after_tasks": range_value is not None,
        "min_after_tasks": min_after is not None and abs(float(min_after) - 1.0) <= HELD_OUT_TOLERANCE,
        "final_budget": system.budget.snapshot(),
        "wall_time_ns": time.perf_counter_ns() - started,
        "anti_unification_used": False,
    }


def _assert_budget_constants() -> None:
    if (
        Budget.max_constructor_trials != 4
        or Budget.max_episodes != 64
        or Budget.max_procedures != 8
        or Budget.max_parameter_slots != 4
        or Budget.max_design_rows != 32
    ):
        raise RuntimeError("E269 refuses to run with an enlarged budget")


def generation_preflight(stream: int = PREFLIGHT_STREAM, replicates: int = REPLICATES) -> dict[str, Any]:
    if stream in {OFFICIAL_STREAM, 264, 265, 266, 267, 268}:
        raise RuntimeError("preflight must not use the official stream")
    _assert_budget_constants()
    identifiable = 0
    worst = 0
    for replicate in range(replicates):
        case = generate_replicate(stream, replicate)
        identifiable += int(case["identifiable"])
        worst = max(worst, int(case["attempt"]))
    return {"stream": stream, "replicates": replicates, "identifiable": identifiable, "worst_attempt": worst, "scored_result": False}


def _arm_totals(replicates: list[dict[str, Any]]) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for arm in ARMS:
        counts = _blank_counts()
        confusion: dict[str, dict[str, int]] = {condition: {} for condition in CONDITIONS}
        evidence_outcome_matches = 0
        nominal_outcome_matches = 0
        nominal_decision_matches = 0
        exposure_trials = 0
        exposure_acquired = 0
        for row in replicates:
            arm_row = row["arms"][arm]
            exposure_trials += int(arm_row["exposure_trials"])
            exposure_acquired += int(arm_row["exposure_acquired"])
            for key, value in arm_row["counts"].items():
                counts[key] += int(value)
            for item in arm_row["primary"]:
                bucket = confusion[item["condition"]]
                bucket[item["decision"]] = bucket.get(item["decision"], 0) + 1
                full = (item["decision"], item["reason"])
                nominal_outcome_matches += int(full == EXPECTED[item["condition"]])
                nominal_decision_matches += int(item["decision"] == EXPECTED[item["condition"]][0])
                if item["outcome_matches_evidence"] is not None:
                    evidence_outcome_matches += int(item["outcome_matches_evidence"])
        possible = len(replicates) * len(CONDITIONS)
        summary[arm] = {
            "counts": counts,
            "confusion": confusion,
            "exposure_acquired": exposure_acquired,
            "exposure_trials": exposure_trials,
            "scored_trials": counts["trials"],
            "coverage": None if possible == 0 else counts["executed"] / possible,
            "selective_accuracy": None if counts["executed"] == 0 else counts["math_correct_given_accept"] / counts["executed"],
            "task_solutions": counts["task_solution"],
            "nominal_outcome_matches": nominal_outcome_matches,
            "nominal_decision_matches": nominal_decision_matches,
            "evidence_outcome_matches": evidence_outcome_matches,
            "primary_possible": possible,
        }
    return summary


def _improved(relation: str) -> bool:
    return relation == "fewer_false_acceptances"


def _relation(gated: dict[str, int], frozen: dict[str, int]) -> str:
    fewer_false = gated["false_acceptance"] < frozen["false_acceptance"]
    refusals_ok = gated["false_refusal"] <= frozen["false_refusal"]
    accepts_ok = gated["correct_acceptance"] >= frozen["correct_acceptance"]
    if fewer_false and refusals_ok and accepts_ok:
        return "fewer_false_acceptances"
    if fewer_false and not refusals_ok:
        return "fewer_false_acceptances_and_more_false_refusals"
    if fewer_false and not accepts_ok:
        return "fewer_false_acceptances_and_fewer_correct_acceptances"
    return "not_improved"


def mechanism_preflight(stream: int = PREFLIGHT_STREAM, replicates: int = REPLICATES) -> dict[str, Any]:
    if stream in {OFFICIAL_STREAM, 264, 265, 266, 267, 268}:
        raise RuntimeError("preflight must not use the official stream")
    _assert_budget_constants()
    rows = []
    for replicate in range(replicates):
        case = generate_replicate(stream, replicate)
        if not case["identifiable"]:
            rows.append({"replicate": replicate, "identifiable": False, "arms": {}})
            continue
        order = [ARMS[int(index)] for index in _rng(stream, replicate, 0, 0, 9).permutation(len(ARMS))]
        arms = {name: _run_arm(name, case, stream, replicate) for name in order}
        rows.append({"replicate": replicate, "identifiable": True, "arms": arms})
    identifiable = [row for row in rows if row["identifiable"]]
    summary = _arm_totals(identifiable)
    return {"stream": stream, "identifiable": len(identifiable), "arms": summary, "scored_result": False}


def _vram_mib() -> int | None:
    try:
        completed = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0 or not completed.stdout.strip():
        return None
    token = completed.stdout.strip().splitlines()[0].split()[0]
    try:
        return int(token)
    except ValueError:
        return None


def _public_arm(arm_row: dict[str, Any]) -> dict[str, Any]:
    return {
        "exposure_acquired": arm_row["exposure_acquired"],
        "exposure_trials": arm_row["exposure_trials"],
        "exposure_failure": arm_row["exposure_failure"],
        "historical_constructor_trials": arm_row["historical_constructor_trials"],
        "contract": arm_row["contract"],
        "primary": arm_row["primary"],
        "counts": arm_row["counts"],
        "label_disagreement": arm_row["label_disagreement"],
        "missing_candidate": arm_row["missing_candidate"],
        "line_after_tasks": arm_row["line_after_tasks"],
        "range_after_tasks": arm_row["range_after_tasks"],
        "min_after_tasks": arm_row["min_after_tasks"],
        "final_budget": arm_row["final_budget"],
        "wall_time_ns": arm_row["wall_time_ns"],
        "anti_unification_used": False,
    }


def run_e269() -> dict[str, Any]:
    _assert_budget_constants()
    started = time.perf_counter_ns()
    cpu_started = time.process_time_ns()
    vram_before = _vram_mib()
    replicates = []
    for replicate in range(REPLICATES):
        case = generate_replicate(OFFICIAL_STREAM, replicate, official=True)
        if not case["identifiable"]:
            raise RuntimeError("an official replicate was not identifiable")
        order = [ARMS[int(index)] for index in _rng(OFFICIAL_STREAM, replicate, 0, 0, 9).permutation(len(ARMS))]
        arms = {name: _public_arm(_run_arm(name, case, OFFICIAL_STREAM, replicate)) for name in order}
        for name in ARMS:
            if arms[name]["historical_constructor_trials"] != 2:
                raise RuntimeError("historical setup cost was not two trials on every arm")
            if not arms[name]["exposure_acquired"]:
                raise RuntimeError("exposure did not store the count")
            if arms[name]["counts"]["trials"] != 0:
                raise RuntimeError("a scored arm spent a constructor trial")
        replicates.append(
            {
                "replicate": replicate,
                "identifiable": True,
                "attempt": case["attempt"],
                "arm_order": order,
                "request": {"schema": case["request"]["schema"], "direction": case["request"]["direction"], "pivot": case["request"]["pivot"]},
                "arms": arms,
            }
        )
    summary = _arm_totals(replicates)
    relation = _relation(summary["evidence_gated"]["counts"], summary["frozen_contextual"]["counts"])
    shuffled = summary["evidence_shuffled"]
    possible = shuffled["primary_possible"]
    depends = shuffled["evidence_outcome_matches"] == possible and shuffled["nominal_outcome_matches"] == 0
    wall = time.perf_counter_ns() - started
    process = time.process_time_ns() - cpu_started
    handled = (
        summary["evidence_gated"]["counts"]["correct_acceptance"]
        + summary["evidence_gated"]["counts"]["correct_refusal"]
        + summary["evidence_gated"]["counts"]["correct_abstention"]
        + summary["evidence_gated"]["counts"]["evidence_conflict"]
    )
    return {
        "experiment_id": "E269",
        "prototype": "architecture_alpha_evidence_gate",
        "hypothesis": "A check that sees only the approval contract and the observation record can withhold a stored count when that record is stale, missing, or in conflict, and can still accept the same request when the record supports the contract.",
        "applicability_contract": APPLICABILITY_CONTRACT,
        "preregistered_expectation": PREREGISTERED_EXPECTATION,
        "comparison_rule": COMPARISON_RULE,
        "seed_stream": OFFICIAL_STREAM,
        "replicates": REPLICATES,
        "identifiable_replicates": len(replicates),
        "primary_possible": possible,
        "conditions": list(CONDITIONS),
        "arms": summary,
        "evidence_gated_versus_frozen_contextual": relation,
        "evidence_gated_improves_on_frozen_contextual": _improved(relation),
        "shuffled_depends_on_attached_evidence": depends,
        "shuffled_nominal_decision_matches": shuffled["nominal_decision_matches"],
        "shuffled_mixed_into_primary_score": False,
        "label_disagreement_mixed_into_primary_score": False,
        "construction_disabled_on_scored_problems": True,
        "accepted_as_architecture": False,
        "general_intelligence_claimed": False,
        "architecture_improvement_claimed": False,
        "e266_anti_unification_used": False,
        "e268_modified": False,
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
        "cost_process_ns_per_correctly_handled_case": None if handled == 0 else int(process / handled),
        "replicates_detail": replicates,
    }
