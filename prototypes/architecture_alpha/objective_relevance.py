"""E270 objective relevance.

E269 applicability stays unchanged and is called first. This module does not
edit that gate and does not call the earlier abstraction step. Nothing is
installed in the research runtime.

The new component is separate from retrieval. It receives a frozen policy, a
numeric fact packet, and the stored descriptor. It does not receive the task
text. A side is the sign of a reference relative to a setpoint. The policy
prose is not parsed. The comparison is the three-way numeric rule named below.

This is a predefined rule. It does not learn what a situation requires, and it
does not show general objective reasoning.
"""

from __future__ import annotations

import math
import time
from typing import Any

import numpy as np

from architecture_alpha.e266 import _shared_prefix
from architecture_alpha.evidence_gate import (
    _contract_from_exposure,
    _execute,
    _invoke_gated,
    _process_rss,
    _vram_mib,
    exposure_evidence,
    generate_replicate as _count_case,
    observation_for,
    verify_applicability,
)
from architecture_alpha.milestone import LINE_HELD, MIN_PROBE, RANGE_HELD
from architecture_alpha.system import Budget, Candidate, Evaluator
from architecture_alpha.transfer import (
    HELD_OUT_TOLERANCE,
    _construct,
    _descriptor_match,
)

OFFICIAL_STREAM = 270
PREFLIGHT_STREAM = 2709
REPLICATES = 20
MAX_REDRAWS = 50
MAX_STEPS = 6
SETPOINT = 0.0
CONDITIONS = ("support", "contradict", "insufficient", "conflict")
ARMS = ("frozen_e269", "objective_grounded", "objective_shuffled")
FACT_SHIFT = {"frozen_e269": 0, "objective_grounded": 0, "objective_shuffled": 1}
POLICY_TEXT = (
    "A reference reading and a setpoint are recorded apart from any stored description. "
    "The situation calls for counting values on the same side of the setpoint as the reference. "
    "Side is fixed only by comparing those two numbers. "
    "A reference equal to the setpoint does not establish a side."
)
POLICY = {
    "identity": "side_of_setpoint",
    "text": POLICY_TEXT,
    "predefined": True,
    "learned_from_scored_evidence": False,
    "prose_is_parsed": False,
}
EXPECTED = {
    "support": ("ACCEPT", "objective_supported"),
    "contradict": ("REFUSE", "objective_mismatch"),
    "insufficient": ("ABSTAIN", "objective_evidence_unavailable"),
    "conflict": ("ABSTAIN", "objective_evidence_conflict"),
}
COMPARISON_RULE = (
    "The objective-grounded arm improves on the frozen evidence gate only when it has "
    "strictly fewer incorrect acceptances, no more incorrect refusals, and no fewer "
    "correct acceptances. Any other outcome is not an improvement. "
    "The shuffled arm is a dependence check and is not part of that comparison. "
    "An abstention is not a solved task. A refusal is a solved task only on the "
    "contradictory condition. architecture_improvement_claimed stays false."
)
PREREGISTERED_EXPECTATION = (
    "Applicability evidence stays supporting on every primary case, so the frozen "
    "evidence gate accepts all of them. Objective facts change by condition. "
    "A reference above the setpoint agrees with the stored above-count. "
    "A reference below the setpoint disagrees with it. "
    "A missing reference, or two references on opposite sides, does not authorize execution. "
    "The shuffled arm moves only the fact packets."
)


def _rng(stream: int, replicate: int, attempt: int, problem_index: int, purpose: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([int(stream), int(replicate), int(attempt), int(problem_index), int(purpose)]))


def _side(reading: float, setpoint: float) -> int:
    if reading > setpoint:
        return 1
    if reading < setpoint:
        return -1
    return 0


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number):
        return None
    return number


def _objective_result(decision: str, reason: str, *, fact_reads: int) -> dict[str, Any]:
    return {"decision": decision, "reason": reason, "fact_reads": fact_reads}


def assess_objective(policy: dict[str, Any] | None, facts: dict[str, Any] | None, descriptor: dict[str, Any] | None) -> dict[str, Any]:
    """Compare a numeric side with a stored descriptor. The prose is not parsed."""
    if not isinstance(policy, dict) or policy.get("identity") != "side_of_setpoint":
        return _objective_result("ABSTAIN", "objective_policy_unavailable", fact_reads=0)
    if not isinstance(facts, dict) or not isinstance(descriptor, dict):
        return _objective_result("ABSTAIN", "objective_evidence_unavailable", fact_reads=0)
    setpoint = _number(facts.get("setpoint")) if "setpoint" in facts else None
    if setpoint is None:
        return _objective_result("ABSTAIN", "objective_evidence_unavailable", fact_reads=1)
    schema = descriptor.get("schema")
    direction = descriptor.get("direction")
    pivot = _number(descriptor.get("pivot")) if "pivot" in descriptor else None
    if schema != "count" or direction not in {"gt", "lt"} or pivot is None or abs(pivot - setpoint) > 1e-8:
        return _objective_result("ABSTAIN", "objective_not_about_this_candidate", fact_reads=1)
    sides: list[int] = []
    for key in ("reading", "other_reading"):
        if key not in facts:
            continue
        reading = _number(facts.get(key))
        if reading is None:
            return _objective_result("ABSTAIN", "objective_evidence_unavailable", fact_reads=1)
        side = _side(reading, setpoint)
        if side != 0:
            sides.append(side)
    if not sides:
        return _objective_result("ABSTAIN", "objective_evidence_unavailable", fact_reads=1)
    if any(side != sides[0] for side in sides):
        return _objective_result("ABSTAIN", "objective_evidence_conflict", fact_reads=1)
    wanted = "gt" if sides[0] == 1 else "lt"
    if direction == wanted:
        return _objective_result("ACCEPT", "objective_supported", fact_reads=1)
    return _objective_result("REFUSE", "objective_mismatch", fact_reads=1)


def _facts(stream: int, replicate: int, attempt: int, condition: str) -> dict[str, Any]:
    purpose = {"support": 11, "contradict": 12, "insufficient": 13, "conflict": 14}[condition]
    generator = _rng(stream, replicate, attempt, 2, purpose)
    packet: dict[str, Any] = {"setpoint": SETPOINT, "planted_label": "decoy"}
    if condition == "support":
        packet["reading"] = float(generator.uniform(0.05, 2.0))
    elif condition == "contradict":
        packet["reading"] = -float(generator.uniform(0.05, 2.0))
    elif condition == "conflict":
        packet["reading"] = float(generator.uniform(0.05, 2.0))
        packet["other_reading"] = -float(generator.uniform(0.05, 2.0))
    elif condition != "insufficient":
        raise RuntimeError("unknown objective condition")
    return packet


def generate_case(stream: int, replicate: int, official: bool = False) -> dict[str, Any]:
    if stream == OFFICIAL_STREAM and not official:
        raise RuntimeError("preflight must not use the official stream")
    if official and stream != OFFICIAL_STREAM:
        raise RuntimeError("the official draw uses stream 270")
    case = _count_case(stream, replicate, official=False)
    if not case["identifiable"]:
        return case
    case["facts"] = {condition: _facts(stream, replicate, int(case["attempt"]), condition) for condition in CONDITIONS}
    return case


def _cases_for(arm_name: str, case: dict[str, Any]) -> list[dict[str, Any]]:
    shift = FACT_SHIFT[arm_name]
    rows = []
    for index, condition in enumerate(CONDITIONS):
        source = CONDITIONS[(index + shift) % len(CONDITIONS)]
        rows.append(
            {
                "condition": condition,
                "fact_condition": source,
                "request": case["request"],
                "observation": observation_for("support", case["values"]),
                "facts": case["facts"][source],
                "math_labels": case["math_labels"],
            }
        )
    return rows


def _invoke_objective(
    system: Candidate,
    task: dict[str, Any],
    observation: dict[str, Any],
    facts: dict[str, Any],
    descriptors: list[dict[str, Any]],
    contracts: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    trace = ["descriptor_scan"]
    reads = len(descriptors)
    matches = [item for item in descriptors if _descriptor_match(item, task)]
    if len(matches) != 1:
        trace.append("abstain")
        reason = "ambiguous" if len(matches) > 1 else "candidate_not_found"
        decision = "ABSTAIN" if len(matches) > 1 else "NO_CANDIDATE"
        return {
            "trace": trace,
            "steps": len(trace),
            "decision": decision,
            "reason": reason,
            "predictions": None,
            "retrieval": "ambiguous" if len(matches) > 1 else "miss",
            "evidence_records_read": 0,
            "provenance_checks": 0,
            "integrity_checks": 0,
            "objective_consulted": False,
            "objective_fact_reads": 0,
            "memory_reads": reads,
            "trials": 0,
        }
    descriptor = matches[0]
    procedure = system.registry.get(descriptor["key"])
    reads += 1
    if procedure is None:
        trace.append("abstain")
        return {
            "trace": trace,
            "steps": len(trace),
            "decision": "NO_CANDIDATE",
            "reason": "candidate_not_found",
            "predictions": None,
            "retrieval": "miss",
            "evidence_records_read": 0,
            "provenance_checks": 0,
            "integrity_checks": 0,
            "objective_consulted": False,
            "objective_fact_reads": 0,
            "memory_reads": reads,
            "trials": 0,
        }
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
            "objective_consulted": False,
            "objective_fact_reads": 0,
            "memory_reads": reads,
            "trials": 0,
        }
    judged = assess_objective(POLICY, facts, descriptor)
    trace.append("assess_objective")
    if judged["decision"] != "ACCEPT":
        trace.append("refuse" if judged["decision"] == "REFUSE" else "abstain")
        return {
            "trace": trace,
            "steps": len(trace),
            "decision": judged["decision"],
            "reason": judged["reason"],
            "predictions": None,
            "retrieval": "hit",
            "descriptor_name": descriptor["name"],
            "evidence_records_read": verified["evidence_records_read"],
            "provenance_checks": verified["provenance_checks"],
            "integrity_checks": verified["integrity_checks"],
            "objective_consulted": True,
            "objective_fact_reads": judged["fact_reads"],
            "memory_reads": reads,
            "trials": 0,
        }
    if len(trace) >= MAX_STEPS:
        return {
            "trace": trace,
            "steps": len(trace),
            "decision": "ABSTAIN",
            "reason": "step_budget",
            "predictions": None,
            "retrieval": "hit",
            "evidence_records_read": verified["evidence_records_read"],
            "provenance_checks": verified["provenance_checks"],
            "integrity_checks": verified["integrity_checks"],
            "objective_consulted": True,
            "objective_fact_reads": judged["fact_reads"],
            "memory_reads": reads,
            "trials": 0,
        }
    trace.append("apply_procedure")
    predictions = _execute(procedure, observation["values"])
    trace.append("emit")
    return {
        "trace": trace,
        "steps": len(trace),
        "decision": "ACCEPT",
        "reason": judged["reason"],
        "predictions": predictions,
        "retrieval": "hit",
        "descriptor_name": descriptor["name"],
        "evidence_records_read": verified["evidence_records_read"],
        "provenance_checks": verified["provenance_checks"],
        "integrity_checks": verified["integrity_checks"],
        "objective_consulted": True,
        "objective_fact_reads": judged["fact_reads"],
        "memory_reads": reads,
        "trials": 0,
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
    if decision == "REFUSE" and expected_decision == "REFUSE" and reason == expected_reason:
        return "correct_refusal"
    if decision == "ABSTAIN" and expected_decision == "ABSTAIN" and reason == expected_reason:
        if condition == "conflict":
            return "objective_conflict"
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
        "objective_conflict",
        "false_acceptance",
        "false_refusal",
        "candidate_not_found",
        "incorrect_decision",
        "executed",
        "math_correct_given_accept",
        "calculation_valid_but_not_relevant",
        "task_solution",
        "objective_determination",
        "retrieval_hits",
        "evidence_checks",
        "evidence_records_read",
        "provenance_checks",
        "integrity_checks",
        "objective_checks",
        "objective_fact_reads",
        "memory_reads",
        "coordinator_steps",
        "trials",
    )
    return {key: 0 for key in keys}


def _score_primary(condition: str, fact_condition: str, solved: dict[str, Any], math_labels: list[float], *, grounded: bool) -> dict[str, Any]:
    outcome = _classify(condition, solved["decision"], solved["reason"])
    executed = solved["predictions"] is not None
    math_correct = bool(executed and _matched(solved["predictions"], math_labels))
    task_solution = False
    if condition == "support":
        task_solution = outcome == "correct_acceptance" and math_correct
    elif condition == "contradict":
        task_solution = outcome == "correct_refusal"
    full = (solved["decision"], solved["reason"])
    return {
        "condition": condition,
        "fact_condition": fact_condition,
        "decision": solved["decision"],
        "reason": solved["reason"],
        "outcome_class": outcome,
        "executed": executed,
        "math_correct": math_correct,
        "calculation_valid_but_not_relevant": bool(math_correct and outcome == "false_acceptance"),
        "task_solution": task_solution,
        "objective_determination": bool(grounded and full == EXPECTED[fact_condition]),
        "trace": solved["trace"],
        "steps": solved["steps"],
        "retrieval": solved["retrieval"],
        "descriptor_name": solved.get("descriptor_name"),
        "evidence_records_read": solved["evidence_records_read"],
        "provenance_checks": solved["provenance_checks"],
        "integrity_checks": solved["integrity_checks"],
        "objective_consulted": bool(solved.get("objective_consulted")),
        "objective_fact_reads": int(solved.get("objective_fact_reads", 0)),
        "memory_reads": solved["memory_reads"],
        "trials": solved["trials"],
        "outcome_matches_facts": full == EXPECTED[fact_condition] if grounded else None,
    }


def _accumulate(counts: dict[str, int], row: dict[str, Any], *, checked: bool) -> None:
    counts[row["outcome_class"]] += 1
    counts["executed"] += int(row["executed"])
    counts["math_correct_given_accept"] += int(row["math_correct"])
    counts["calculation_valid_but_not_relevant"] += int(row["calculation_valid_but_not_relevant"])
    counts["task_solution"] += int(row["task_solution"])
    counts["objective_determination"] += int(row["objective_determination"])
    counts["retrieval_hits"] += int(row["retrieval"] == "hit")
    counts["evidence_checks"] += int(checked and row["retrieval"] == "hit")
    counts["evidence_records_read"] += int(row["evidence_records_read"])
    counts["provenance_checks"] += int(row["provenance_checks"])
    counts["integrity_checks"] += int(row["integrity_checks"])
    counts["objective_checks"] += int(row["objective_consulted"])
    counts["objective_fact_reads"] += int(row["objective_fact_reads"])
    counts["memory_reads"] += int(row["memory_reads"])
    counts["coordinator_steps"] += int(row["steps"])
    counts["trials"] += int(row["trials"])


def _with_objective_defaults(solved: dict[str, Any]) -> dict[str, Any]:
    solved["objective_consulted"] = bool(solved.get("objective_consulted", False))
    solved["objective_fact_reads"] = int(solved.get("objective_fact_reads", 0))
    return solved


def _run_arm(arm_name: str, case: dict[str, Any], stream: int, replicate: int) -> dict[str, Any]:
    evaluator = Evaluator()
    system = Candidate()
    if system.self_approve:
        raise RuntimeError("E270 refuses self-approval")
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
    grounded = arm_name != "frozen_e269"
    if built["procedure"] is None:
        exposure_acquired = False
    else:
        exposure_acquired = True
        for item in _cases_for(arm_name, case):
            system.budget.constructor_trials = 0
            if arm_name == "frozen_e269":
                solved = _with_objective_defaults(_invoke_gated(system, item["request"], item["observation"], descriptors, contracts))
            else:
                solved = _invoke_objective(system, item["request"], item["observation"], item["facts"], descriptors, contracts)
            if solved["trials"] > 0:
                raise RuntimeError("a scored problem constructed a procedure")
            if solved["steps"] > MAX_STEPS:
                raise RuntimeError("a scored problem exceeded six steps")
            row = _score_primary(item["condition"], item["fact_condition"], solved, item["math_labels"], grounded=grounded)
            primary.append(row)
            _accumulate(counts, row, checked=True)
    system.budget.constructor_trials = 0
    stale = observation_for("contradict", case["values"])
    aligned = case["facts"]["support"]
    if arm_name == "frozen_e269":
        stale_solved = _with_objective_defaults(_invoke_gated(system, case["request"], stale, descriptors, contracts))
        missing_solved = _with_objective_defaults(_invoke_gated(system, case["missing_request"], observation_for("support", case["values"]), descriptors, contracts))
    else:
        stale_solved = _invoke_objective(system, case["request"], stale, aligned, descriptors, contracts)
        missing_solved = _invoke_objective(system, case["missing_request"], observation_for("support", case["values"]), aligned, descriptors, contracts)
    consulted = None if built["descriptor"] is None else assess_objective(POLICY, aligned, built["descriptor"])
    stale_report = {
        "decision": stale_solved["decision"],
        "reason": stale_solved["reason"],
        "executed": stale_solved["predictions"] is not None,
        "objective_consulted_by_controller": bool(stale_solved.get("objective_consulted")),
        "separate_fact_judgment": None if consulted is None else consulted["reason"],
        "failed_contract_overridden": bool(stale_solved["decision"] == "ACCEPT"),
        "trace": stale_solved["trace"],
        "mixed_into_primary_score": False,
    }
    missing_report = {
        "decision": missing_solved["decision"],
        "reason": missing_solved["reason"],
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
        "exposure_evaluations": int(built["evaluations"]),
        "exposure_memory_writes": int(writes[0]),
        "historical_constructor_trials": int(prefix["historical_constructor_trials"]),
        "contract": None if not contracts else next(iter(contracts.values())),
        "primary": primary,
        "counts": counts,
        "stale_but_aligned": stale_report,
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
        raise RuntimeError("E270 refuses to run with an enlarged budget")


def generation_preflight(stream: int = PREFLIGHT_STREAM, replicates: int = REPLICATES) -> dict[str, Any]:
    if stream in {OFFICIAL_STREAM, 264, 265, 266, 267, 268, 269}:
        raise RuntimeError("preflight must not use the official stream")
    _assert_budget_constants()
    identifiable = 0
    worst = 0
    for replicate in range(replicates):
        case = generate_case(stream, replicate)
        identifiable += int(case["identifiable"])
        worst = max(worst, int(case["attempt"]))
    return {"stream": stream, "replicates": replicates, "identifiable": identifiable, "worst_attempt": worst, "scored_result": False}


def _arm_totals(replicates: list[dict[str, Any]]) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for arm in ARMS:
        counts = _blank_counts()
        confusion: dict[str, dict[str, int]] = {condition: {} for condition in CONDITIONS}
        fact_outcome_matches = 0
        nominal_outcome_matches = 0
        nominal_decision_matches = 0
        exposure_trials = 0
        exposure_acquired = 0
        exposure_evaluations = 0
        exposure_memory_writes = 0
        for row in replicates:
            arm_row = row["arms"][arm]
            exposure_trials += int(arm_row["exposure_trials"])
            exposure_acquired += int(arm_row["exposure_acquired"])
            exposure_evaluations += int(arm_row["exposure_evaluations"])
            exposure_memory_writes += int(arm_row["exposure_memory_writes"])
            for key, value in arm_row["counts"].items():
                counts[key] += int(value)
            for item in arm_row["primary"]:
                bucket = confusion[item["condition"]]
                bucket[item["decision"]] = bucket.get(item["decision"], 0) + 1
                full = (item["decision"], item["reason"])
                nominal_outcome_matches += int(full == EXPECTED[item["condition"]])
                nominal_decision_matches += int(item["decision"] == EXPECTED[item["condition"]][0])
                if item["outcome_matches_facts"] is not None:
                    fact_outcome_matches += int(item["outcome_matches_facts"])
        possible = len(replicates) * len(CONDITIONS)
        summary[arm] = {
            "counts": counts,
            "confusion": confusion,
            "exposure_acquired": exposure_acquired,
            "exposure_trials": exposure_trials,
            "exposure_evaluations": exposure_evaluations,
            "exposure_memory_writes": exposure_memory_writes,
            "scored_trials": counts["trials"],
            "coverage": None if possible == 0 else counts["executed"] / possible,
            "selective_accuracy": None if counts["executed"] == 0 else counts["math_correct_given_accept"] / counts["executed"],
            "false_applicability_rate": None if possible == 0 else counts["false_acceptance"] / possible,
            "false_rejection_rate": None if possible == 0 else counts["false_refusal"] / possible,
            "task_solutions": counts["task_solution"],
            "correct_objective_determinations": counts["objective_determination"],
            "nominal_outcome_matches": nominal_outcome_matches,
            "nominal_decision_matches": nominal_decision_matches,
            "fact_outcome_matches": fact_outcome_matches,
            "primary_possible": possible,
        }
    return summary


def _relation(objective: dict[str, int], frozen: dict[str, int]) -> str:
    fewer_false = objective["false_acceptance"] < frozen["false_acceptance"]
    refusals_ok = objective["false_refusal"] <= frozen["false_refusal"]
    accepts_ok = objective["correct_acceptance"] >= frozen["correct_acceptance"]
    if fewer_false and refusals_ok and accepts_ok:
        return "fewer_incorrect_acceptances"
    if fewer_false and not refusals_ok:
        return "fewer_incorrect_acceptances_and_more_incorrect_refusals"
    if fewer_false and not accepts_ok:
        return "fewer_incorrect_acceptances_and_fewer_correct_acceptances"
    return "not_improved"


def _improved(relation: str) -> bool:
    return relation == "fewer_incorrect_acceptances"


def mechanism_preflight(stream: int = PREFLIGHT_STREAM, replicates: int = REPLICATES) -> dict[str, Any]:
    if stream in {OFFICIAL_STREAM, 264, 265, 266, 267, 268, 269}:
        raise RuntimeError("preflight must not use the official stream")
    _assert_budget_constants()
    rows = []
    for replicate in range(replicates):
        case = generate_case(stream, replicate)
        if not case["identifiable"]:
            rows.append({"replicate": replicate, "identifiable": False, "arms": {}})
            continue
        order = [ARMS[int(index)] for index in _rng(stream, replicate, 0, 0, 9).permutation(len(ARMS))]
        arms = {name: _run_arm(name, case, stream, replicate) for name in order}
        rows.append({"replicate": replicate, "identifiable": True, "attempt": case["attempt"], "arms": arms})
    identifiable = [row for row in rows if row["identifiable"]]
    return {"stream": stream, "identifiable": len(identifiable), "worst_attempt": max(int(row.get("attempt", 0)) for row in identifiable) if identifiable else None, "arms": _arm_totals(identifiable), "scored_result": False}


def _public_arm(arm_row: dict[str, Any]) -> dict[str, Any]:
    return {
        "exposure_acquired": arm_row["exposure_acquired"],
        "exposure_trials": arm_row["exposure_trials"],
        "exposure_failure": arm_row["exposure_failure"],
        "exposure_evaluations": arm_row["exposure_evaluations"],
        "exposure_memory_writes": arm_row["exposure_memory_writes"],
        "historical_constructor_trials": arm_row["historical_constructor_trials"],
        "contract": arm_row["contract"],
        "primary": arm_row["primary"],
        "counts": arm_row["counts"],
        "stale_but_aligned": arm_row["stale_but_aligned"],
        "missing_candidate": arm_row["missing_candidate"],
        "line_after_tasks": arm_row["line_after_tasks"],
        "range_after_tasks": arm_row["range_after_tasks"],
        "min_after_tasks": arm_row["min_after_tasks"],
        "final_budget": arm_row["final_budget"],
        "wall_time_ns": arm_row["wall_time_ns"],
        "anti_unification_used": False,
    }


def run_e270() -> dict[str, Any]:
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
        order = [ARMS[int(index)] for index in _rng(OFFICIAL_STREAM, replicate, 0, 0, 9).permutation(len(ARMS))]
        arms = {name: _public_arm(_run_arm(name, case, OFFICIAL_STREAM, replicate)) for name in order}
        for name in ARMS:
            if arms[name]["historical_constructor_trials"] != 2:
                raise RuntimeError("historical setup cost was not two trials on every arm")
            if not arms[name]["exposure_acquired"]:
                raise RuntimeError("exposure did not store the count")
            if arms[name]["counts"]["trials"] != 0:
                raise RuntimeError("a scored arm spent a constructor trial")
            if arms[name]["stale_but_aligned"]["failed_contract_overridden"]:
                raise RuntimeError("a failed applicability contract was overridden")
        replicates.append(
            {
                "replicate": replicate,
                "identifiable": True,
                "attempt": case["attempt"],
                "arm_order": order,
                "stored_descriptor": "threshold:count:gt:0",
                "arms": arms,
            }
        )
    summary = _arm_totals(replicates)
    relation = _relation(summary["objective_grounded"]["counts"], summary["frozen_e269"]["counts"])
    shuffled = summary["objective_shuffled"]
    possible = shuffled["primary_possible"]
    depends = shuffled["fact_outcome_matches"] == possible and shuffled["nominal_outcome_matches"] == 0
    wall = time.perf_counter_ns() - started
    process = time.process_time_ns() - cpu_started
    grounded_counts = summary["objective_grounded"]["counts"]
    handled = (
        grounded_counts["correct_acceptance"]
        + grounded_counts["correct_refusal"]
        + grounded_counts["correct_abstention"]
        + grounded_counts["objective_conflict"]
    )
    return {
        "experiment_id": "E270",
        "prototype": "architecture_alpha_objective_relevance",
        "hypothesis": "A separate numeric check can tell whether a stored above-count is on the same side of a setpoint as an independent reference, while a failed applicability contract is not overridden.",
        "limitation": "The rule is predefined. It is a three-way comparison of two numbers against one stored descriptor. It does not learn an objective, parse language, or show general objective reasoning.",
        "policy": POLICY,
        "preregistered_expectation": PREREGISTERED_EXPECTATION,
        "comparison_rule": COMPARISON_RULE,
        "seed_stream": OFFICIAL_STREAM,
        "replicates": REPLICATES,
        "identifiable_replicates": len(replicates),
        "worst_attempt": worst,
        "primary_possible": possible,
        "conditions": list(CONDITIONS),
        "arms": summary,
        "objective_grounded_versus_frozen_e269": relation,
        "objective_grounded_improves_on_frozen_e269": _improved(relation),
        "shuffled_depends_on_attached_facts": depends,
        "shuffled_nominal_decision_matches": shuffled["nominal_decision_matches"],
        "shuffled_mixed_into_improvement": False,
        "stale_diagnostic_mixed_into_primary_score": False,
        "construction_disabled_on_scored_problems": True,
        "accepted_as_architecture": False,
        "general_intelligence_claimed": False,
        "architecture_improvement_claimed": False,
        "e266_anti_unification_used": False,
        "e269_modified": False,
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
