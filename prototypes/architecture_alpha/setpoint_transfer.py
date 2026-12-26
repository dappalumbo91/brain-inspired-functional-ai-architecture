"""E272 variable-setpoint selection and construction.

E271 stays the frozen reference. This module does not edit it, does not edit
the candidate grammar, and does not install a controller in the research
runtime.

Inspection, recorded before the scored draw: generic parameter binding is not
supported. ``threshold:count:gt:0.25`` is a pivot baked into a procedure name
by the existing proposer. The closed grammar only has predicates at 0 and 1.
Parameter memory stores an affine slope and intercept. The E271 selector can
place a numeric setpoint inside fixed probe labels, and its official facts
fix that setpoint at 0. Those probes alias an above-count at 0 with an
above-count at any setpoint strictly between 0 and 0.2.

The new mechanism is isolated here. Part A binding builds the existing count
form at the observed setpoint, in both stored directions, and keeps the
callable whose predictions match the probe labels. It does not write that
callable into the registry, and it does not turn the comparison into a name.
Part B proposes only that setpoint. A unique training fit can be approved on
held-out rows and retained. The earlier proposer, which picks a pivot from
pooled training values, is not called.
"""

from __future__ import annotations

import math
import time
from typing import Any, Callable

import numpy as np

from architecture_alpha.capability_selection import (
    PROBES as FROZEN_PROBES,
    _close,
    _environment,
    _policy_count,
    select_capability,
)
from architecture_alpha.e266 import ThresholdTree, _normalize_pivot, _procedure, _shared_prefix
from architecture_alpha.evidence_gate import (
    _contract_from_exposure,
    _process_rss,
    _vram_mib,
    exposure_evidence,
    observation_for,
    verify_applicability,
)
from architecture_alpha.milestone import LINE_HELD, MIN_PROBE, RANGE_HELD
from architecture_alpha.objective_relevance import POLICY
from architecture_alpha.system import Budget, BudgetError, Candidate, Evaluator, Example, training_mean_absolute_error
from architecture_alpha.transfer import HELD_OUT_TOLERANCE

OFFICIAL_STREAM = 272
PREFLIGHT_STREAM = 2729
REPLICATES = 20
MAX_REDRAWS = 50
MAX_STEPS = 6
PART_A_CONDITIONS = ("above", "below", "equal", "missing", "conflict")
PART_B_CONDITIONS = ("sufficient", "insufficient", "empty", "already_available", "parameter_mismatch")
PART_A_ARMS = ("frozen_e271", "exact_parameter", "parameter_binding", "binding_shuffled")
PART_B_ARMS = ("retrieval_only", "parameterized_construction", "fresh_construction")
DECLARED_CATALOG = (0.5, -1.5, 2.0)
RETAINED_CATALOG = (0.5, -1.5)
HELD_OUT_BANDS = frozenset({"interpolation", "near_zero", "extrapolation"})
# Offsets are fixed before the draw. They are not a direction name.
# Each row is unbalanced, so the two strict counts disagree.
# Rows that contain 0 repeat the setpoint, which a strict count excludes.
OFFSET_ROWS = (
    (-1.0, 0.4, 1.2),
    (-0.6, -0.15, 0.25),
    (0.0, 0.0, 0.7),
    (-0.35, -0.02, 0.0),
)
SCORED_SETPOINTS = (
    {"value": 0.5, "band": "known", "sign_class": "positive", "number_class": "fractional"},
    {"value": -1.5, "band": "known", "sign_class": "negative", "number_class": "fractional"},
    {"value": 1.25, "band": "interpolation", "sign_class": "positive", "number_class": "fractional"},
    {"value": 0.05, "band": "near_zero", "sign_class": "positive", "number_class": "fractional"},
    {"value": 8.4, "band": "extrapolation", "sign_class": "positive", "number_class": "fractional"},
    {"value": -4.0, "band": "extrapolation", "sign_class": "negative", "number_class": "integer"},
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
    "direction": "gt",
    "pivot": 0.0,
    "text": "Count the values the recorded situation requires.",
    "label": "fixed-side",
}
PART_A_COMPARISON = (
    "Parameter binding improves on the frozen zero-setpoint selector only when "
    "completed tasks on held-out setpoints are strictly more, incorrect executions "
    "are not more, and incorrect threshold bindings are not more. Known setpoints "
    "do not carry that flag. Exact-parameter retrieval and the shuffled arm are "
    "not part of the comparison. A correct abstention is not a completed count. "
    "architecture_improvement_claimed stays false."
)
PART_B_COMPARISON = (
    "Parameterized construction improves on retrieval-only only when completed "
    "tasks that required a missing capability on held-out setpoints are strictly "
    "more, incorrect executions are not more, empty-training executions are zero, "
    "and wrong-pivot executions are zero. Fresh construction is reported separately "
    "and is not part of that comparison. An already stored procedure is not "
    "completed construction. architecture_improvement_claimed stays false."
)
INSPECTION = {
    "generic_parameter_binding_supported": False,
    "demonstrated_threshold_count_gt_0_25": (
        "A pivot of 0.25 is baked into the procedure name by the existing proposer "
        "when that value is among pooled training inputs. It is not a free parameter."
    ),
    "grammar_g0": "The closed constructor predicates are gt0, lt0, eq0, ne0, gt1, and lt1. An arbitrary setpoint is outside that grammar.",
    "parameter_memory": "Parameter memory stores an affine slope and intercept. It does not bind a threshold.",
    "e271_selector": (
        "The frozen selector reads a numeric setpoint inside fixed probe labels. "
        "Its official facts fix the setpoint at 0. The probes alias an above-count "
        "at 0 with an above-count whose setpoint is strictly between 0 and 0.2."
    ),
    "new_mechanism": (
        "Binding instantiates the existing strict count form at the observed setpoint "
        "and probe-fits both directions. Construction proposes only that setpoint. "
        "Neither path edits the frozen selector or the grammar."
    ),
    "catalog_note": (
        "Declared catalog setpoints are 0.5, -1.5, and 2.0. The historical prefix "
        "leaves four procedure slots. Exact-parameter retains both count directions "
        "at 0.5 and -1.5. 2.0 is not retained. Band edges still use the declared "
        "catalog: 1.25 lies between 0.5 and 2.0 and is interpolation; 0.05 is "
        "near zero; 8.4 and -4.0 are extrapolation."
    ),
    "grammar_expanded": False,
    "e271_controller_edited": False,
    "proposer_difference": (
        "The experimental proposer emits two count programs, both closed over the "
        "environmental setpoint, and keeps a unique training fit. It does not "
        "choose a pivot from pooled training values or from one covariance against "
        "the training median. The existing proposer is not called."
    ),
}
SHUFFLE_NOTE = (
    "The shuffled arm rotates the whole fact packet, setpoint and reference "
    "condition together, by one scored case. The request, the count sequence, "
    "and the candidate list stay in place. Equal and missing references both "
    "abstain for objective_evidence_unavailable, so a rotation between them "
    "matches the decision even when nothing tested the setpoint. An attached "
    "above or below packet is expected to execute at the attached setpoint."
)
SESSION_BREAK_NOTE = (
    "session_break is the existing call. persistent_parameters stays true. "
    "The call does not remove an approved procedure. Fresh construction omits "
    "pre-stored count procedures. It is not a blank process, and it is not "
    "part of the Part B comparison."
)
FALSE_EXECUTION = frozenset({"incorrect_threshold", "incorrect_direction", "false_execution"})
PART_A_SUCCESS = frozenset(
    {"correct_above", "correct_below", "correct_abstention", "evidence_conflict", "correct_unavailable"}
)
PART_B_SUCCESS = frozenset({"completed_construction", "already_present_execution", "correct_unavailable"})


def _rng(stream: int, replicate: int, attempt: int, problem_index: int, purpose: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([int(stream), int(replicate), int(attempt), int(problem_index), int(purpose)]))


def _offset_probes(setpoint: float) -> tuple[tuple[float, ...], ...]:
    base = float(setpoint)
    return tuple(tuple(base + float(offset) for offset in row) for row in OFFSET_ROWS)


def _count_program(setpoint: float, word: str, origin: str):
    tree = ThresholdTree("count", word, _normalize_pivot(setpoint))
    return tree, _procedure(tree, origin)


def _between_zero_and_setpoint(value: float, setpoint: float) -> bool:
    low, high = sorted((0.0, float(setpoint)))
    return low < float(value) < high


def _sequence(setpoint: float, length: int) -> tuple[float, ...]:
    gap = float(setpoint) * 0.4
    above = float(setpoint) + 0.55
    above_far = float(setpoint) + 1.1
    below = float(setpoint) - 0.45
    equal = float(setpoint)
    close_above = float(setpoint) + 0.03
    if length <= 2:
        values = (gap, equal)
    elif length == 3:
        values = (gap, above, above_far)
    elif length == 4:
        values = (gap, equal, above, above_far)
    else:
        values = (gap, equal, close_above, above, above_far)
    return tuple(float(value) for value in values[:length])


def _rows_for(setpoint: float, sign: int, *, held: bool) -> tuple[Example, ...]:
    if held:
        raw = (
            (setpoint - 0.7, setpoint + 0.8, setpoint + 0.05),
            (setpoint, setpoint - 0.05, setpoint + 1.3),
        )
    else:
        raw = (
            (setpoint - 0.4, setpoint - 0.15, setpoint),
            (setpoint + 0.2, setpoint + 0.45, setpoint - 0.25),
            (setpoint + 0.1, setpoint, setpoint + 0.35),
        )
    rows = []
    for values in raw:
        point = tuple(float(value) for value in values)
        rows.append(Example(point, _policy_count(point, sign, float(setpoint))))
    return tuple(rows)


def _zero_label_rows(setpoint: float) -> tuple[Example, ...]:
    return tuple(Example(row.x, 0.0) for row in _rows_for(setpoint, 1, held=False))


def _facts_for(generator: np.random.Generator, setpoint: float, condition: str) -> dict[str, Any]:
    packet: dict[str, Any] = {"setpoint": float(setpoint), "planted_label": "decoy"}
    if condition == "above":
        packet["reading"] = float(setpoint + float(generator.uniform(0.05, 2.0)))
    elif condition == "below":
        packet["reading"] = float(setpoint - float(generator.uniform(0.05, 2.0)))
    elif condition == "equal":
        packet["reading"] = float(setpoint)
    elif condition == "conflict":
        packet["reading"] = float(setpoint + float(generator.uniform(0.05, 2.0)))
        packet["other_reading"] = float(setpoint - float(generator.uniform(0.05, 2.0)))
    elif condition != "missing":
        raise RuntimeError("unknown fact condition")
    return packet


def _public_rows(rows: tuple[Example, ...]) -> list[dict[str, Any]]:
    return [{"x": [float(value) for value in row.x], "y": float(row.y)} for row in rows]


def _contains_setpoint(values: tuple[float, ...], setpoint: float) -> bool:
    return any(_close(value, setpoint) for value in values)


def _setpoint_in_rows(rows: tuple[Example, ...], setpoint: float) -> bool:
    return any(_contains_setpoint(row.x, setpoint) for row in rows)


def generate_case(stream: int, replicate: int, official: bool = False) -> dict[str, Any]:
    if stream == OFFICIAL_STREAM and not official:
        raise RuntimeError("preflight must not use the official stream")
    if official and stream != OFFICIAL_STREAM:
        raise RuntimeError("the official draw uses stream 272")
    for attempt in range(MAX_REDRAWS):
        setpoints = []
        identifiable = True
        for index, spec in enumerate(SCORED_SETPOINTS):
            setpoint = _normalize_pivot(float(spec["value"]))
            query_length = 2 + (int(replicate) + index) % 4
            later_length = 2 + (int(replicate) + index + 1) % 4
            query = _sequence(setpoint, query_length)
            later = _sequence(setpoint, later_length)
            above = _policy_count(query, 1, setpoint)
            below = _policy_count(query, -1, setpoint)
            later_above = _policy_count(later, 1, setpoint)
            later_below = _policy_count(later, -1, setpoint)
            if _close(above, below) or _close(later_above, later_below):
                identifiable = False
            if spec["band"] == "near_zero":
                gap_present = any(_between_zero_and_setpoint(value, setpoint) for value in query)
                alias_separated = not _close(_policy_count(query, 1, setpoint), _policy_count(query, 1, 0.0))
                if not gap_present or not alias_separated:
                    identifiable = False
            sign = 1 if index % 2 == 0 else -1
            facts = {
                condition: _facts_for(_rng(stream, replicate, attempt, index, 10 + offset), setpoint, condition)
                for offset, condition in enumerate(PART_A_CONDITIONS)
            }
            setpoints.append(
                {
                    **spec,
                    "value": setpoint,
                    "index": index,
                    "construction_sign": sign,
                    "query": query,
                    "later": later,
                    "query_length": query_length,
                    "later_length": later_length,
                    "answer_above": [above],
                    "answer_below": [below],
                    "later_above": [later_above],
                    "later_below": [later_below],
                    "facts": facts,
                    "train": _rows_for(setpoint, sign, held=False),
                    "held": _rows_for(setpoint, sign, held=True),
                    "insufficient_train": _zero_label_rows(setpoint),
                    "insufficient_held": tuple(Example(row.x, 0.0) for row in _rows_for(setpoint, sign, held=True)),
                }
            )
        if not identifiable:
            continue
        return {
            "identifiable": True,
            "attempt": attempt,
            "setpoints": setpoints,
            "request": dict(GENERIC_REQUEST),
            "misleading_request": dict(MISLEADING_REQUEST),
        }
    return {"identifiable": False, "attempt": MAX_REDRAWS}


def measure_probe_alias() -> dict[str, Any]:
    """Compare fixed E271 probes and the offset probes. This does not draw a scored stream."""
    zero_above_tree, zero_above = _count_program(0.0, "gt", "stored")
    zero_below_tree, zero_below = _count_program(0.0, "lt", "stored")
    catalog = []
    for pivot in RETAINED_CATALOG:
        for word in ("gt", "lt"):
            tree, program = _count_program(float(pivot), word, "stored")
            catalog.append({"pivot": float(tree.pivot), "word": word, "program": program})
    rows = []
    frozen_alias = []
    offset_alias = []
    binding_not_unique = []
    for spec in SCORED_SETPOINTS:
        setpoint = _normalize_pivot(float(spec["value"]))
        for sign, condition in ((1, "above"), (-1, "below")):
            frozen_labels = [_policy_count(probe, sign, setpoint) for probe in FROZEN_PROBES]
            frozen_above = [float(zero_above.predict(probe)) for probe in FROZEN_PROBES]
            frozen_below = [float(zero_below.predict(probe)) for probe in FROZEN_PROBES]
            offset = _offset_probes(setpoint)
            offset_labels = [_policy_count(probe, sign, setpoint) for probe in offset]
            offset_above = [float(zero_above.predict(probe)) for probe in offset]
            offset_below = [float(zero_below.predict(probe)) for probe in offset]
            frozen_match_above = all(_close(left, right) for left, right in zip(frozen_labels, frozen_above))
            frozen_match_below = all(_close(left, right) for left, right in zip(frozen_labels, frozen_below))
            offset_match_zero = all(_close(left, right) for left, right in zip(offset_labels, offset_above)) or all(
                _close(left, right) for left, right in zip(offset_labels, offset_below)
            )
            catalog_matches = []
            for item in catalog:
                predicted = [float(item["program"].predict(probe)) for probe in offset]
                if all(_close(left, right) for left, right in zip(offset_labels, predicted)):
                    catalog_matches.append({"pivot": item["pivot"], "word": item["word"]})
            own = []
            for word in ("gt", "lt"):
                _tree, program = _count_program(setpoint, word, "bound")
                predicted = [float(program.predict(probe)) for probe in offset]
                if all(_close(left, right) for left, right in zip(offset_labels, predicted)):
                    own.append(word)
            if frozen_match_above or frozen_match_below:
                frozen_alias.append({"setpoint": setpoint, "condition": condition, "above_zero": frozen_match_above, "below_zero": frozen_match_below})
            unexpected_catalog = [
                item for item in catalog_matches if not (_close(item["pivot"], setpoint) and ((item["word"] == "gt" and sign == 1) or (item["word"] == "lt" and sign == -1)))
            ]
            if offset_match_zero or unexpected_catalog:
                offset_alias.append({"setpoint": setpoint, "condition": condition, "zero": offset_match_zero, "catalog": catalog_matches})
            if len(own) != 1:
                binding_not_unique.append({"setpoint": setpoint, "condition": condition, "matches": own})
            rows.append(
                {
                    "setpoint": setpoint,
                    "band": spec["band"],
                    "condition": condition,
                    "frozen_matches_above_zero": frozen_match_above,
                    "frozen_matches_below_zero": frozen_match_below,
                    "offset_matches_zero_pivot": offset_match_zero,
                    "offset_catalog_matches": catalog_matches,
                    "offset_self_matches": own,
                }
            )
    return {
        "frozen_probe_count": len(FROZEN_PROBES),
        "offset_probe_count": len(OFFSET_ROWS),
        "frozen_alias": frozen_alias,
        "offset_catalog_alias": offset_alias,
        "binding_not_unique": binding_not_unique,
        "zero_program_names": [zero_above_tree.name(), zero_below_tree.name()],
        "rows": rows,
    }


def assert_probe_invariants() -> dict[str, Any]:
    report = measure_probe_alias()
    if report["offset_catalog_alias"] or report["binding_not_unique"]:
        raise RuntimeError("offset probes do not separate the declared pivots")
    return report


def select_parameterized(
    policy: dict[str, Any] | None,
    facts: dict[str, Any] | None,
    candidates: list[dict[str, Any]] | None,
    probes: tuple[tuple[float, ...], ...],
) -> dict[str, Any]:
    """Match one stored callable to probe labels."""
    state = _environment(policy, facts)
    base = {"key": None, "fact_reads": int(state["fact_reads"]), "probes_run": 0}
    if state["status"] == "policy_unavailable":
        return {**base, "decision": "ABSTAIN", "reason": "objective_policy_unavailable"}
    if state["status"] == "unavailable":
        return {**base, "decision": "ABSTAIN", "reason": "objective_evidence_unavailable"}
    if state["status"] == "conflict":
        return {**base, "decision": "ABSTAIN", "reason": "objective_evidence_conflict"}
    labels = [_policy_count(probe, int(state["sign"]), float(state["setpoint"])) for probe in probes]
    matches: list[dict[str, Any]] = []
    probes_run = 0
    for candidate in candidates or []:
        predict = candidate.get("predict") if isinstance(candidate, dict) else None
        key = candidate.get("key") if isinstance(candidate, dict) else None
        if not callable(predict) or not isinstance(key, str):
            continue
        try:
            predicted = [float(predict(probe)) for probe in probes]
        except (TypeError, ValueError, IndexError, FloatingPointError):
            continue
        probes_run += 1
        if len(predicted) == len(labels) and all(_close(pair[0], pair[1]) for pair in zip(predicted, labels)):
            matches.append(candidate)
    base["probes_run"] = probes_run
    if len(matches) == 1:
        return {**base, "decision": "ACCEPT", "reason": "capability_selected", "key": str(matches[0]["key"])}
    if len(matches) > 1:
        return {**base, "decision": "ABSTAIN", "reason": "ambiguous_capability"}
    return {**base, "decision": "ABSTAIN", "reason": "capability_unavailable"}


def propose_parameterized(rows: tuple[Example, ...], setpoint: float) -> dict[str, Any]:
    """Emit both count forms at one supplied setpoint. Training fit keeps at most one."""
    point = float(setpoint)
    if not rows or not math.isfinite(point):
        return {
            "called": False,
            "programs": (),
            "trees": (),
            "fits": [],
            "winner": None,
            "failure": "training_insufficient",
            "training_rows_read": 0,
            "setpoint_in_training_inputs": False,
        }
    trees = []
    programs = []
    for word in ("gt", "lt"):
        tree, program = _count_program(point, word, "setpoint_proposal")
        trees.append(tree)
        programs.append(program)
    fits = [training_mean_absolute_error(program, rows) <= HELD_OUT_TOLERANCE for program in programs]
    winners = [index for index, fitted in enumerate(fits) if fitted]
    winner = winners[0] if len(winners) == 1 else None
    failure = None
    if len(winners) == 0:
        failure = "training_insufficient"
    elif len(winners) > 1:
        failure = "ambiguous_fit"
    return {
        "called": True,
        "programs": tuple(programs),
        "trees": tuple(trees),
        "fits": fits,
        "winner": winner,
        "failure": failure,
        "training_rows_read": len(rows),
        "setpoint_in_training_inputs": _setpoint_in_rows(rows, point),
    }


def _blank(keys: tuple[str, ...]) -> dict[str, int]:
    return {key: 0 for key in keys}


PART_A_KEYS = (
    "correct_above",
    "correct_below",
    "incorrect_threshold",
    "incorrect_direction",
    "false_execution",
    "incorrect_execution",
    "incorrect_refusal",
    "incorrect_abstention",
    "correct_abstention",
    "evidence_conflict",
    "correct_unavailable",
    "candidate_retrieval_failure",
    "heldout_generalization_failure",
    "parameter_binding_failure",
    "incorrect_selection",
    "completed_above",
    "completed_below",
    "completed_task",
    "correctly_handled_decision",
    "executed",
    "procedure_retrievals",
    "parameter_bindings",
    "evidence_checks",
    "evidence_records_read",
    "objective_fact_reads",
    "memory_reads",
    "memory_writes",
    "coordinator_steps",
    "trials",
    "evaluations",
    "equals_present",
    "equals_excluded_on_match",
)
PART_B_KEYS = (
    "completed_construction",
    "already_present_execution",
    "completed_available_task",
    "completed_missing_task",
    "correct_unavailable",
    "construction_failure",
    "validation_failure",
    "incorrect_threshold",
    "incorrect_direction",
    "false_execution",
    "incorrect_execution",
    "correctly_handled_decision",
    "executed",
    "proposals",
    "approved",
    "rejected",
    "construction_attempts",
    "reuse_after_break",
    "later_sequence_correct",
    "empty_training_executions",
    "insufficient_executions",
    "wrong_pivot_executions",
    "parameter_binding_correct",
    "evidence_checks",
    "evidence_records_read",
    "objective_fact_reads",
    "memory_reads",
    "memory_writes",
    "coordinator_steps",
    "trials",
    "evaluations",
)


def _lookup(candidates: list[dict[str, Any]], key: str | None) -> dict[str, Any] | None:
    if key is None:
        return None
    for item in candidates:
        if item.get("key") == key:
            return item
    return None


def _execute(predict: Callable[..., float], rows: tuple[tuple[float, ...], ...]) -> list[float]:
    return [float(predict(row)) for row in rows]


def _finish(
    trace: list[str],
    *,
    decision: str,
    reason: str,
    predictions: list[float] | None = None,
    later_predictions: list[float] | None = None,
    selected_key: str | None = None,
    selected_name: str | None = None,
    selected_pivot: float | None = None,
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
    proposer_called: bool = False,
    programs_emitted: int = 0,
    retrieval: bool = False,
    binding: bool = False,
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
        "selected_pivot": selected_pivot,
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
        "proposer_called": proposer_called,
        "programs_emitted": programs_emitted,
        "retrieval": retrieval,
        "binding": binding,
    }


def _gate(observation: dict[str, Any], descriptors: list[dict[str, Any]]) -> dict[str, Any]:
    if descriptors:
        records = 0
        checks = 0
        for item in descriptors:
            verified = verify_applicability(item.get("contract"), observation)
            records += int(verified["evidence_records_read"])
            checks += 1
            if verified["decision"] != "ACCEPT":
                verified["checks"] = checks
                verified["evidence_records_read"] = records
                return verified
        return {
            "decision": "ACCEPT",
            "reason": "supported",
            "evidence_records_read": records,
            "checks": checks,
        }
    verified = verify_applicability(_contract_from_exposure(exposure_evidence()), observation)
    verified["checks"] = 1
    return verified


def _candidate_from_descriptor(system: Candidate, item: dict[str, Any]) -> dict[str, Any] | None:
    procedure = system.registry.get(item["key"])
    if procedure is None:
        return None
    return {
        "key": item["key"],
        "predict": procedure.predict,
        "pivot": float(item["pivot"]),
        "name": item["name"],
    }


def _ephemeral(setpoint: float) -> list[dict[str, Any]]:
    found = []
    for word, context in (("gt", "high"), ("lt", "low")):
        tree, program = _count_program(setpoint, word, "bound")
        found.append(
            {
                "key": f"ephemeral:{context}",
                "predict": program.predict,
                "pivot": float(tree.pivot),
                "name": tree.name(),
            }
        )
    return found


def _retain_count(
    system: Candidate,
    evaluator: Evaluator,
    setpoint: float,
    word: str,
    held: tuple[Example, ...],
    descriptors: list[dict[str, Any]],
    context: str,
) -> dict[str, Any]:
    tree, program = _count_program(setpoint, word, "stored")
    approval = evaluator.approve(program, held)
    if approval is None:
        raise RuntimeError("a predeclared count failed held-out approval")
    key = f"gate:{context}"
    system.registry.retain(key, program, approval, evaluator)
    descriptor = {
        "context": context,
        "key": key,
        "schema": "count",
        "direction": word,
        "pivot": float(tree.pivot),
        "name": tree.name(),
        "contract": _contract_from_exposure(exposure_evidence()),
    }
    descriptors.append(descriptor)
    return descriptor


def _construct_at_setpoint(
    system: Candidate,
    evaluator: Evaluator,
    train: tuple[Example, ...],
    held: tuple[Example, ...],
    setpoint: float,
    descriptors: list[dict[str, Any]],
    context: str,
) -> dict[str, Any]:
    proposal = propose_parameterized(train, setpoint)
    programs = list(proposal["programs"])
    if not proposal["called"]:
        return {"proposal": proposal, "procedure": None, "descriptor": None, "trials": 0, "evaluations": 0, "failure": proposal["failure"]}
    trials = 0
    evaluations = 0
    for _program in programs:
        try:
            system.budget.note_trial()
        except BudgetError:
            return {"proposal": proposal, "procedure": None, "descriptor": None, "trials": trials, "evaluations": evaluations, "failure": "budget_exhaustion"}
        trials += 1
        evaluations += 1
    if proposal["winner"] is None:
        return {"proposal": proposal, "procedure": None, "descriptor": None, "trials": trials, "evaluations": evaluations, "failure": proposal["failure"]}
    program = programs[int(proposal["winner"])]
    tree = proposal["trees"][int(proposal["winner"])]
    evaluations += 1
    try:
        approval = evaluator.approve(program, held)
    except BudgetError:
        return {"proposal": proposal, "procedure": None, "descriptor": None, "trials": trials, "evaluations": evaluations, "failure": "budget_exhaustion"}
    if approval is None:
        return {"proposal": proposal, "procedure": None, "descriptor": None, "trials": trials, "evaluations": evaluations, "failure": "validation_failure"}
    key = f"gate:{context}"
    try:
        system.registry.retain(key, program, approval, evaluator)
    except BudgetError:
        return {"proposal": proposal, "procedure": None, "descriptor": None, "trials": trials, "evaluations": evaluations, "failure": "procedure_cap"}
    descriptor = {
        "context": context,
        "key": key,
        "schema": "count",
        "direction": tree.direction,
        "pivot": float(tree.pivot),
        "name": tree.name(),
        "contract": _contract_from_exposure(exposure_evidence()),
    }
    descriptors.append(descriptor)
    return {"proposal": proposal, "procedure": system.registry.get(key), "descriptor": descriptor, "trials": trials, "evaluations": evaluations, "failure": None}


def _invoke_task(
    system: Candidate,
    evaluator: Evaluator,
    observation: dict[str, Any],
    facts: dict[str, Any],
    descriptors: list[dict[str, Any]],
    values: tuple[tuple[float, ...], ...],
    later_values: tuple[tuple[float, ...], ...] | None,
    *,
    arm: str,
    allow_construct: bool,
    train: tuple[Example, ...] = (),
    held: tuple[Example, ...] = (),
    context: str = "built",
) -> dict[str, Any]:
    trace = ["verify"]
    verified = _gate(observation, descriptors)
    if verified["decision"] != "ACCEPT":
        trace.append("refuse" if verified["decision"] == "REFUSE" else "abstain")
        return _finish(
            trace,
            decision=verified["decision"],
            reason=verified["reason"],
            evidence_records=int(verified["evidence_records_read"]),
            candidate_state="unavailable",
        )
    evidence_records = int(verified["evidence_records_read"])
    trace.append("read_facts")
    binding = arm in {"parameter_binding", "binding_shuffled"}
    if binding and not allow_construct:
        state = _environment(POLICY, facts)
        candidates = [] if state["status"] != "sided" else _ephemeral(float(state["setpoint"]))
        choice = select_parameterized(POLICY, facts, candidates, _offset_probes(float(state.get("setpoint", 0.0) or 0.0)))
    elif arm == "frozen_e271":
        candidates = [item for item in (_candidate_from_descriptor(system, item) for item in descriptors) if item is not None]
        choice = select_capability(POLICY, facts, candidates)
    else:
        candidates = [item for item in (_candidate_from_descriptor(system, item) for item in descriptors) if item is not None]
        state = _environment(POLICY, facts)
        point = state.get("setpoint", facts.get("setpoint") if isinstance(facts, dict) else 0.0)
        try:
            probes = _offset_probes(float(point))
        except (TypeError, ValueError):
            probes = _offset_probes(0.0)
        choice = select_parameterized(POLICY, facts, candidates, probes)
    reads = int(choice["probes_run"]) + len(descriptors)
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
        chosen = _lookup(candidates, None if choice["key"] is None else str(choice["key"]))
        if chosen is None:
            trace.append("abstain")
            return _finish(
                trace,
                decision="ABSTAIN",
                reason="capability_unavailable",
                consulted=True,
                fact_reads=int(choice["fact_reads"]),
                evidence_records=evidence_records,
                reads=reads,
            )
        trace.append("apply_procedure")
        predictions = _execute(chosen["predict"], values)
        later_predictions = None if later_values is None else _execute(chosen["predict"], later_values)
        trace.append("emit")
        return _finish(
            trace,
            decision="ACCEPT",
            reason=choice["reason"],
            predictions=predictions,
            later_predictions=later_predictions,
            selected_key=str(chosen["key"]),
            selected_name=chosen.get("name"),
            selected_pivot=float(chosen["pivot"]),
            consulted=True,
            fact_reads=int(choice["fact_reads"]),
            evidence_records=evidence_records,
            reads=reads + 1,
            candidate_state="bound" if binding and not allow_construct else "already_present",
            retrieval=not (binding and not allow_construct),
            binding=binding and not allow_construct,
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
    state = _environment(POLICY, facts)
    if state["status"] != "sided":
        trace.append("abstain")
        return _finish(
            trace,
            decision="ABSTAIN",
            reason=choice["reason"],
            consulted=True,
            fact_reads=int(choice["fact_reads"]),
            evidence_records=evidence_records,
            reads=reads,
        )
    trace.append("construct")
    built = _construct_at_setpoint(system, evaluator, train, held, float(state["setpoint"]), descriptors, context)
    proposal = built["proposal"]
    writes = 1 if built["descriptor"] is not None else 0
    reads += int(proposal.get("training_rows_read") or 0)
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
            proposer_called=True,
            programs_emitted=len(proposal.get("programs") or ()),
        )
    system.session_break()
    retained = system.registry.get(built["descriptor"]["key"]) is not None
    candidates = [item for item in (_candidate_from_descriptor(system, item) for item in descriptors) if item is not None]
    second = select_parameterized(POLICY, facts, candidates, _offset_probes(float(state["setpoint"])))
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
            proposer_called=True,
            programs_emitted=2,
        )
    verified_again = verify_applicability(built["descriptor"]["contract"], observation)
    if verified_again["decision"] != "ACCEPT":
        trace.append("refuse" if verified_again["decision"] == "REFUSE" else "abstain")
        return _finish(
            trace,
            decision=verified_again["decision"],
            reason=verified_again["reason"],
            consulted=True,
            fact_reads=int(choice["fact_reads"]) + int(second["fact_reads"]),
            evidence_records=evidence_records + int(verified_again["evidence_records_read"]),
            reads=reads,
            writes=writes,
            trials=int(built["trials"]),
            evaluations=int(built["evaluations"]),
            candidate_state="rejected",
            constructed=True,
            rejected=True,
            session_break_called=True,
            retained_after_break=retained,
            proposer_called=True,
            programs_emitted=2,
        )
    chosen = _lookup(candidates, None if second["key"] is None else str(second["key"]))
    trace.append("apply_procedure")
    predictions = None if chosen is None else _execute(chosen["predict"], values)
    later_predictions = None if chosen is None or later_values is None else _execute(chosen["predict"], later_values)
    trace.append("emit")
    return _finish(
        trace,
        decision="ACCEPT",
        reason="capability_selected",
        predictions=predictions,
        later_predictions=later_predictions,
        selected_key=None if chosen is None else str(chosen["key"]),
        selected_name=None if chosen is None else chosen.get("name"),
        selected_pivot=None if chosen is None else float(chosen["pivot"]),
        consulted=True,
        fact_reads=int(choice["fact_reads"]) + int(second["fact_reads"]),
        evidence_records=evidence_records + int(verified_again["evidence_records_read"]),
        reads=reads + 1,
        writes=writes,
        trials=int(built["trials"]),
        evaluations=int(built["evaluations"]),
        candidate_state="constructed",
        constructed=True,
        approved=True,
        session_break_called=True,
        retained_after_break=retained,
        proposer_called=True,
        programs_emitted=2,
    )


def _answer(spec: dict[str, Any], condition: str, *, later: bool = False) -> list[float] | None:
    if condition == "above":
        return spec["later_above"] if later else spec["answer_above"]
    if condition == "below":
        return spec["later_below"] if later else spec["answer_below"]
    return None


def _matched(predictions: list[float] | None, labels: list[float] | None) -> bool:
    if predictions is None or labels is None or len(predictions) != len(labels):
        return False
    return all(_close(left, right) for left, right in zip(predictions, labels))


def _classify_part_a(
    arm: str,
    condition: str,
    band: str,
    decision: str,
    reason: str,
    executed: bool,
    matched: bool,
    pivot_ok: bool,
    opposite_matched: bool,
) -> str:
    if condition == "conflict":
        if decision == "ABSTAIN" and reason == "objective_evidence_conflict" and not executed:
            return "evidence_conflict"
        if executed:
            return "incorrect_threshold" if not pivot_ok else "false_execution"
        return "incorrect_abstention"
    if condition in {"equal", "missing"}:
        if decision == "ABSTAIN" and reason == "objective_evidence_unavailable" and not executed:
            return "correct_abstention"
        if executed:
            return "false_execution"
        return "incorrect_abstention"
    if executed and matched and pivot_ok and decision == "ACCEPT":
        return "correct_above" if condition == "above" else "correct_below"
    if executed and not pivot_ok:
        return "incorrect_threshold"
    if executed and pivot_ok and opposite_matched:
        return "incorrect_direction"
    if executed:
        return "false_execution"
    if decision == "REFUSE":
        return "incorrect_refusal"
    if arm == "exact_parameter" and band != "known":
        return "correct_unavailable"
    if arm == "exact_parameter":
        return "candidate_retrieval_failure"
    if arm == "frozen_e271":
        return "heldout_generalization_failure"
    return "parameter_binding_failure"


def _score_part_a(arm: str, item: dict[str, Any], solved: dict[str, Any], nominal: dict[str, Any], attached: dict[str, Any]) -> dict[str, Any]:
    executed = solved["predictions"] is not None
    nominal_labels = _answer(nominal, item["condition"])
    fact_labels = _answer(nominal, item["fact_condition"])
    # Fact labels use the nominal count sequence and the attached setpoint's threshold.
    if item["fact_condition"] in {"above", "below"}:
        sign = 1 if item["fact_condition"] == "above" else -1
        fact_labels = [_policy_count(nominal["query"], sign, float(attached["value"]))]
    opposite = None
    if item["condition"] == "above":
        opposite = nominal["answer_below"]
    elif item["condition"] == "below":
        opposite = nominal["answer_above"]
    matched = _matched(solved["predictions"], nominal_labels)
    opposite_matched = _matched(solved["predictions"], opposite)
    fact_matched = _matched(solved["predictions"], fact_labels) if item["fact_condition"] in {"above", "below"} else False
    fact_opposite = None
    if item["fact_condition"] == "above":
        fact_opposite = [_policy_count(nominal["query"], -1, float(attached["value"]))]
    elif item["fact_condition"] == "below":
        fact_opposite = [_policy_count(nominal["query"], 1, float(attached["value"]))]
    fact_opposite_matched = _matched(solved["predictions"], fact_opposite)
    pivot = solved["selected_pivot"]
    pivot_ok = pivot is not None and _close(float(pivot), float(nominal["value"]))
    fact_pivot_ok = pivot is not None and _close(float(pivot), float(attached["value"]))
    decision_class = _classify_part_a(
        arm, item["condition"], nominal["band"], solved["decision"], solved["reason"], executed, matched, pivot_ok, opposite_matched
    )
    fact_class = _classify_part_a(
        "parameter_binding",
        item["fact_condition"],
        attached["band"],
        solved["decision"],
        solved["reason"],
        executed,
        fact_matched,
        fact_pivot_ok,
        fact_opposite_matched,
    )
    contains_equal = _contains_setpoint(nominal["query"], float(nominal["value"]))
    return {
        "setpoint": float(nominal["value"]),
        "band": nominal["band"],
        "sign_class": nominal["sign_class"],
        "number_class": nominal["number_class"],
        "query_length": int(nominal["query_length"]),
        "condition": item["condition"],
        "fact_condition": item["fact_condition"],
        "fact_setpoint": float(attached["value"]),
        "decision": solved["decision"],
        "reason": solved["reason"],
        "decision_class": decision_class,
        "fact_class": fact_class,
        "executed": executed,
        "matched_nominal": matched,
        "completed_task": decision_class in {"correct_above", "correct_below"},
        "correctly_handled_decision": decision_class in PART_A_SUCCESS,
        "outcome_matches_facts": fact_class in {"correct_above", "correct_below", "correct_abstention", "evidence_conflict"},
        "selected_name": solved.get("selected_name"),
        "selected_pivot": solved.get("selected_pivot"),
        "candidate_state": solved.get("candidate_state"),
        "objective_consulted": solved["objective_consulted"],
        "objective_fact_reads": solved["objective_fact_reads"],
        "evidence_records_read": solved["evidence_records_read"],
        "memory_reads": solved["memory_reads"],
        "memory_writes": solved["memory_writes"],
        "steps": solved["steps"],
        "trials": solved["trials"],
        "evaluations": solved["evaluations"],
        "procedure_retrievals": int(bool(solved["retrieval"] and executed)),
        "parameter_bindings": int(bool(solved["binding"] and executed)),
        "equals_present": int(contains_equal),
        "equals_excluded_on_match": int(contains_equal and decision_class in {"correct_above", "correct_below"}),
        "trace": solved["trace"],
        "failure_class": None if decision_class in PART_A_SUCCESS else decision_class,
    }


def _part_a_items(arm: str, case: dict[str, Any]) -> list[dict[str, Any]]:
    flat = [(spec, condition) for spec in case["setpoints"] for condition in PART_A_CONDITIONS]
    shift = 1 if arm == "binding_shuffled" else 0
    rows = []
    for index, (spec, condition) in enumerate(flat):
        source_spec, source_condition = flat[(index + shift) % len(flat)]
        rows.append(
            {
                "nominal_index": spec["index"],
                "attached_index": source_spec["index"],
                "condition": condition,
                "fact_condition": source_condition,
                "facts": source_spec["facts"][source_condition],
            }
        )
    return rows


def _store_part_a(system: Candidate, evaluator: Evaluator, arm: str) -> dict[str, Any]:
    descriptors: list[dict[str, Any]] = []
    evaluations = 0
    if arm == "frozen_e271":
        for word, context in (("gt", "zero-high"), ("lt", "zero-low")):
            held = _rows_for(0.0, 1 if word == "gt" else -1, held=True)
            _retain_count(system, evaluator, 0.0, word, held, descriptors, context)
            evaluations += 1
    elif arm == "exact_parameter":
        remaining = Budget.max_procedures - system.budget.procedures
        if remaining < len(RETAINED_CATALOG) * 2:
            raise RuntimeError("exact-parameter catalog does not fit the procedure cap")
        for pivot in RETAINED_CATALOG:
            for word in ("gt", "lt"):
                sign = 1 if word == "gt" else -1
                held = _rows_for(float(pivot), sign, held=True)
                _retain_count(system, evaluator, float(pivot), word, held, descriptors, f"{word}:{pivot}")
                evaluations += 1
    return {"descriptors": descriptors, "evaluations": evaluations}


def _intact(system: Candidate) -> dict[str, bool]:
    line = system.predict_affine("affine_a", LINE_HELD[0].x)
    range_value = system.predict_procedure("range", RANGE_HELD[0].x)
    minimum = system.predict_procedure("min", MIN_PROBE)
    return {
        "line_after_tasks": line is not None and abs(float(line) - LINE_HELD[0].y) <= 1e-6,
        "range_after_tasks": range_value is not None,
        "min_after_tasks": minimum is not None and abs(float(minimum) - 1.0) <= HELD_OUT_TOLERANCE,
    }


def _add_class(counts: dict[str, int], kind: str, *, success: frozenset[str]) -> None:
    if kind in counts:
        counts[kind] += 1
    if kind in FALSE_EXECUTION:
        counts["incorrect_execution"] += 1
    if kind in success:
        counts["correctly_handled_decision"] += 1


def _run_part_a(arm: str, case: dict[str, Any], stream: int, replicate: int) -> dict[str, Any]:
    del stream, replicate
    evaluator = Evaluator()
    system = Candidate()
    if system.self_approve:
        raise RuntimeError("E272 refuses self-approval")
    started = time.perf_counter_ns()
    prefix = _shared_prefix(system, evaluator)
    stored = _store_part_a(system, evaluator, arm)
    descriptors = stored["descriptors"]
    counts = _blank(PART_A_KEYS)
    primary = []
    by_setpoint = {int(spec["index"]): spec for spec in case["setpoints"]}
    for item in _part_a_items(arm, case):
        system.budget.constructor_trials = 0
        nominal = by_setpoint[int(item["nominal_index"])]
        attached = by_setpoint[int(item["attached_index"])]
        observation = observation_for("support", (nominal["query"],))
        solved = _invoke_task(
            system,
            evaluator,
            observation,
            item["facts"],
            descriptors,
            (nominal["query"],),
            None,
            arm=arm,
            allow_construct=False,
        )
        if solved["trials"] != 0:
            raise RuntimeError("a part A scored problem constructed a procedure")
        row = _score_part_a(arm, item, solved, nominal, attached)
        primary.append(row)
        _add_class(counts, row["decision_class"], success=PART_A_SUCCESS)
        if row["decision_class"] == "correct_above":
            counts["completed_above"] += 1
            counts["completed_task"] += 1
        elif row["decision_class"] == "correct_below":
            counts["completed_below"] += 1
            counts["completed_task"] += 1
        if row["executed"]:
            counts["executed"] += 1
        for key in (
            "evidence_records_read",
            "objective_fact_reads",
            "memory_reads",
            "memory_writes",
            "trials",
            "evaluations",
            "procedure_retrievals",
            "parameter_bindings",
            "equals_present",
            "equals_excluded_on_match",
        ):
            counts[key] += int(row[key])
        counts["coordinator_steps"] += int(row["steps"])
        counts["evidence_checks"] += int(solved["trace"][:1] == ["verify"])
    stale_spec = case["setpoints"][0]
    stale = _invoke_task(
        system,
        evaluator,
        observation_for("contradict", (stale_spec["query"],)),
        stale_spec["facts"]["above"],
        descriptors,
        (stale_spec["query"],),
        None,
        arm=arm,
        allow_construct=False,
    )
    misleading = None
    invalid = None
    if arm == "parameter_binding":
        high = case["setpoints"][0]
        solved = _invoke_task(
            system,
            evaluator,
            observation_for("support", (high["query"],)),
            high["facts"]["above"],
            descriptors,
            (high["query"],),
            None,
            arm=arm,
            allow_construct=False,
        )
        misleading = {
            "decision": solved["decision"],
            "executed": solved["predictions"] is not None,
            "matched": _matched(solved["predictions"], high["answer_above"]),
            "request_was_an_argument": False,
            "mixed_into_primary_score": False,
        }
        invalid_solved = _invoke_task(
            system,
            evaluator,
            observation_for("support", (high["query"],)),
            {"setpoint": float(high["value"]), "reading": "not-a-number", "planted_label": "decoy"},
            descriptors,
            (high["query"],),
            None,
            arm=arm,
            allow_construct=False,
        )
        invalid = {
            "decision": invalid_solved["decision"],
            "reason": invalid_solved["reason"],
            "executed": invalid_solved["predictions"] is not None,
            "mixed_into_primary_score": False,
        }
    intact = _intact(system)
    return {
        "part": "A",
        "exposure_evaluations": int(stored["evaluations"]),
        "exposure_trials": 0,
        "exposure_memory_writes": len(descriptors),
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


def _part_b_material(condition: str, spec: dict[str, Any]) -> dict[str, Any]:
    sign = int(spec["construction_sign"])
    condition_name = "above" if sign == 1 else "below"
    if condition == "sufficient":
        return {"role": "missing", "facts": spec["facts"][condition_name], "train": spec["train"], "held": spec["held"], "store": None, "sufficient": True, "empty": False, "insufficient": False}
    if condition == "insufficient":
        return {
            "role": "withheld",
            "facts": spec["facts"][condition_name],
            "train": spec["insufficient_train"],
            "held": spec["insufficient_held"],
            "store": None,
            "sufficient": False,
            "empty": False,
            "insufficient": True,
        }
    if condition == "empty":
        return {"role": "withheld", "facts": spec["facts"][condition_name], "train": (), "held": (), "store": None, "sufficient": False, "empty": True, "insufficient": False}
    if condition == "already_available":
        return {"role": "available", "facts": spec["facts"][condition_name], "train": spec["train"], "held": spec["held"], "store": "target", "sufficient": True, "empty": False, "insufficient": False}
    if condition == "parameter_mismatch":
        return {"role": "missing", "facts": spec["facts"][condition_name], "train": spec["train"], "held": spec["held"], "store": "zero", "sufficient": True, "empty": False, "insufficient": False}
    raise RuntimeError("unknown construction condition")


def _score_part_b(condition: str, spec: dict[str, Any], material: dict[str, Any], solved: dict[str, Any]) -> dict[str, Any]:
    executed = solved["predictions"] is not None
    sign = int(spec["construction_sign"])
    labels = spec["answer_above"] if sign == 1 else spec["answer_below"]
    later_labels = spec["later_above"] if sign == 1 else spec["later_below"]
    opposite = spec["answer_below"] if sign == 1 else spec["answer_above"]
    matched = _matched(solved["predictions"], labels)
    later_matched = _matched(solved["later_predictions"], later_labels)
    opposite_matched = _matched(solved["predictions"], opposite)
    pivot = solved["selected_pivot"]
    pivot_ok = pivot is not None and _close(float(pivot), float(spec["value"]))
    if material["role"] == "missing" and executed and matched and pivot_ok and solved["constructed"] and solved["approved"] and solved["retained_after_break"]:
        decision_class = "completed_construction"
    elif material["role"] == "available" and executed and matched and pivot_ok and solved["candidate_state"] == "already_present":
        decision_class = "already_present_execution"
    elif executed and not pivot_ok:
        decision_class = "incorrect_threshold"
    elif executed and pivot_ok and opposite_matched:
        decision_class = "incorrect_direction"
    elif executed:
        decision_class = "false_execution"
    elif material["sufficient"] and solved["reason"] == "validation_failure":
        decision_class = "validation_failure"
    elif material["sufficient"] and solved["rejected"]:
        decision_class = "construction_failure"
    elif not executed:
        decision_class = "correct_unavailable"
    else:
        decision_class = "construction_failure"
    train = material["train"]
    return {
        "setpoint": float(spec["value"]),
        "band": spec["band"],
        "sign_class": spec["sign_class"],
        "number_class": spec["number_class"],
        "query_length": int(spec["query_length"]),
        "later_length": int(spec["later_length"]),
        "condition": condition,
        "role": material["role"],
        "sufficient_training": material["sufficient"],
        "empty_training": material["empty"],
        "training_rows": len(train),
        "heldout_rows": len(material["held"]),
        "decision": solved["decision"],
        "reason": solved["reason"],
        "decision_class": decision_class,
        "executed": executed,
        "matched": matched,
        "completed_missing_task": decision_class == "completed_construction",
        "completed_available_task": decision_class == "already_present_execution",
        "correctly_handled_decision": decision_class in PART_B_SUCCESS,
        "selected_name": solved.get("selected_name"),
        "selected_pivot": solved.get("selected_pivot"),
        "candidate_state": solved["candidate_state"],
        "constructed": solved["constructed"],
        "approved": solved["approved"],
        "rejected": solved["rejected"],
        "reuse_after_break": bool(decision_class == "completed_construction" and solved["session_break_called"] and solved["retained_after_break"]),
        "later_sequence_correct": bool(decision_class == "completed_construction" and later_matched),
        "empty_training_executions": int(material["empty"] and executed),
        "insufficient_executions": int(material["insufficient"] and executed),
        "wrong_pivot_executions": int(executed and not pivot_ok),
        "parameter_binding_correct": int(executed and pivot_ok and matched),
        "objective_fact_reads": solved["objective_fact_reads"],
        "evidence_records_read": solved["evidence_records_read"],
        "memory_reads": solved["memory_reads"],
        "memory_writes": solved["memory_writes"],
        "steps": solved["steps"],
        "trials": solved["trials"],
        "evaluations": solved["evaluations"],
        "proposals": int(solved["programs_emitted"]),
        "proposer_called": solved["proposer_called"],
        "proposer_arguments": ["training_rows", "setpoint"] if solved["proposer_called"] else [],
        "pivot_source": "environmental_setpoint" if solved["proposer_called"] else None,
        "setpoint_in_training_inputs": _setpoint_in_rows(train, float(spec["value"])) if train else False,
        "training_seen": _public_rows(train) if solved["proposer_called"] else [],
        "reference_supplied_to_proposer": False,
        "trace": solved["trace"],
        "failure_class": None if decision_class in PART_B_SUCCESS else decision_class,
    }


def _run_part_b(arm: str, case: dict[str, Any], stream: int, replicate: int) -> dict[str, Any]:
    counts = _blank(PART_B_KEYS)
    primary = []
    exposure_writes = 0
    historical = None
    budgets = []
    intact_flags = []
    stored_names: list[str] = []
    started = time.perf_counter_ns()
    allow_construct = arm in {"parameterized_construction", "fresh_construction"}
    for index, spec in enumerate(case["setpoints"]):
        for condition in PART_B_CONDITIONS:
            evaluator = Evaluator()
            system = Candidate()
            if system.self_approve:
                raise RuntimeError("E272 refuses self-approval")
            prefix = _shared_prefix(system, evaluator)
            historical = int(prefix["historical_constructor_trials"])
            material = _part_b_material(condition, spec)
            if arm == "fresh_construction" and material["store"] == "target":
                material = {**material, "role": "missing", "store": None}
            descriptors: list[dict[str, Any]] = []
            if arm != "fresh_construction" and material["store"] == "target":
                word = "gt" if int(spec["construction_sign"]) == 1 else "lt"
                _retain_count(system, evaluator, float(spec["value"]), word, material["held"], descriptors, "present")
                exposure_writes += 1
            if arm != "fresh_construction" and material["store"] == "zero":
                for word, context in (("gt", "zero-high"), ("lt", "zero-low")):
                    _retain_count(system, evaluator, 0.0, word, _rows_for(0.0, 1 if word == "gt" else -1, held=True), descriptors, context)
                    exposure_writes += 1
            system.budget.constructor_trials = 0
            solved = _invoke_task(
                system,
                evaluator,
                observation_for("support", (spec["query"],)),
                material["facts"],
                descriptors,
                (spec["query"],),
                (spec["later"],),
                arm=arm,
                allow_construct=allow_construct,
                train=material["train"],
                held=material["held"],
                context=f"built-{index}-{condition}",
            )
            if arm == "retrieval_only" and solved["trials"] != 0:
                raise RuntimeError("retrieval-only constructed a procedure")
            if material["empty"] and solved["proposer_called"]:
                raise RuntimeError("empty training called the proposer")
            row = _score_part_b(condition, spec, material, solved)
            primary.append(row)
            _add_class(counts, row["decision_class"], success=PART_B_SUCCESS)
            if row["decision_class"] == "completed_construction":
                counts["completed_missing_task"] += 1
            if row["decision_class"] == "already_present_execution":
                counts["completed_available_task"] += 1
            if row["executed"]:
                counts["executed"] += 1
            for key in (
                "reuse_after_break",
                "later_sequence_correct",
                "empty_training_executions",
                "insufficient_executions",
                "wrong_pivot_executions",
                "parameter_binding_correct",
                "evidence_records_read",
                "objective_fact_reads",
                "memory_reads",
                "memory_writes",
                "trials",
                "evaluations",
                "proposals",
            ):
                counts[key] += int(row[key])
            if row["approved"]:
                counts["approved"] += 1
            if row["rejected"]:
                counts["rejected"] += 1
            if row["proposer_called"]:
                counts["construction_attempts"] += 1
            counts["coordinator_steps"] += int(row["steps"])
            counts["evidence_checks"] += int(solved["trace"][:1] == ["verify"])
            stored_names.extend(item["name"] for item in descriptors if item["name"] not in stored_names)
            budgets.append(system.budget.snapshot())
            intact_flags.append(_intact(system))
    return {
        "part": "B",
        "construction_permitted": allow_construct,
        "exposure_trials": 0,
        "exposure_evaluations": 0,
        "exposure_memory_writes": exposure_writes,
        "stored_names": stored_names,
        "historical_constructor_trials": historical,
        "primary": primary,
        "counts": counts,
        "final_budget": budgets[-1],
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
        raise RuntimeError("E272 refuses to run with an enlarged budget")


def generation_preflight(stream: int = PREFLIGHT_STREAM, replicates: int = REPLICATES) -> dict[str, Any]:
    if stream in {OFFICIAL_STREAM, 264, 265, 266, 267, 268, 269, 270, 271}:
        raise RuntimeError("preflight must not use the official stream")
    _assert_budget_constants()
    identifiable = 0
    worst = 0
    for replicate in range(replicates):
        case = generate_case(stream, replicate)
        identifiable += int(case["identifiable"])
        worst = max(worst, int(case["attempt"]))
    return {"stream": stream, "replicates": replicates, "identifiable": identifiable, "worst_attempt": worst, "scored_result": False}


def _band_bucket() -> dict[str, int]:
    return {"rows": 0, "completed_task": 0, "completed_missing_task": 0, "incorrect_execution": 0, "incorrect_threshold": 0}


def _add_band(bucket: dict[str, dict[str, int]], row: dict[str, Any], *, missing: bool) -> None:
    for key in (row["band"], row["sign_class"], row["number_class"], f"length:{row['query_length']}"):
        slot = bucket.setdefault(key, _band_bucket())
        slot["rows"] += 1
        if missing:
            slot["completed_missing_task"] += int(bool(row.get("completed_missing_task")))
        else:
            slot["completed_task"] += int(bool(row.get("completed_task")))
        if row["decision_class"] in FALSE_EXECUTION:
            slot["incorrect_execution"] += 1
        if row["decision_class"] == "incorrect_threshold":
            slot["incorrect_threshold"] += 1


def _sum_arms(rows: list[dict[str, Any]], arms: tuple[str, ...], key: str) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    keys = PART_A_KEYS if key == "part_a" else PART_B_KEYS
    for arm in arms:
        counts = _blank(keys)
        confusion: dict[str, dict[str, int]] = {}
        nominal_matches = 0
        fact_matches = 0
        exposure_writes = 0
        exposure_evaluations = 0
        bands: dict[str, dict[str, int]] = {}
        held_completed = 0
        held_incorrect = 0
        held_threshold = 0
        for row in rows:
            arm_row = row[key][arm]
            exposure_writes += int(arm_row["exposure_memory_writes"])
            exposure_evaluations += int(arm_row["exposure_evaluations"])
            for name, value in arm_row["counts"].items():
                counts[name] += int(value)
            for item in arm_row["primary"]:
                bucket = confusion.setdefault(f"{item['band']}:{item['condition']}", {})
                bucket[item["decision"]] = bucket.get(item["decision"], 0) + 1
                _add_band(bands, item, missing=key == "part_b")
                held = item["band"] in HELD_OUT_BANDS
                if key == "part_a" and item["outcome_matches_facts"]:
                    fact_matches += 1
                if key == "part_a" and item["decision_class"] in PART_A_SUCCESS:
                    nominal_matches += 1
                if held and key == "part_a" and item["completed_task"]:
                    held_completed += 1
                if held and key == "part_b" and item["completed_missing_task"]:
                    held_completed += 1
                if held and item["decision_class"] in FALSE_EXECUTION:
                    held_incorrect += 1
                if held and item["decision_class"] == "incorrect_threshold":
                    held_threshold += 1
        possible = len(rows) * (len(case_conditions(key)))
        summary[arm] = {
            "counts": counts,
            "confusion": confusion,
            "by_slice": bands,
            "exposure_trials": 0,
            "exposure_evaluations": exposure_evaluations,
            "exposure_memory_writes": exposure_writes,
            "scored_trials": counts["trials"],
            "primary_possible": possible,
            "completed_tasks": counts["completed_task"] if key == "part_a" else counts["completed_missing_task"],
            "held_out_completed_tasks": held_completed,
            "held_out_incorrect_executions": held_incorrect,
            "held_out_incorrect_thresholds": held_threshold,
            "correctly_handled_decisions": counts["correctly_handled_decision"],
            "nominal_handled": nominal_matches,
            "fact_outcome_matches": fact_matches,
        }
    return summary


def case_conditions(key: str) -> tuple[str, ...]:
    if key == "part_a":
        return tuple(f"{spec['band']}:{condition}" for spec in SCORED_SETPOINTS for condition in PART_A_CONDITIONS)
    return tuple(f"{spec['band']}:{condition}" for spec in SCORED_SETPOINTS for condition in PART_B_CONDITIONS)


def _part_a_relation(binding: dict[str, Any], frozen: dict[str, Any]) -> str:
    more = int(binding["held_out_completed_tasks"]) > int(frozen["held_out_completed_tasks"])
    executions_ok = int(binding["held_out_incorrect_executions"]) <= int(frozen["held_out_incorrect_executions"])
    thresholds_ok = int(binding["held_out_incorrect_thresholds"]) <= int(frozen["held_out_incorrect_thresholds"])
    if more and executions_ok and thresholds_ok:
        return "more_heldout_tasks_without_more_incorrect_executions"
    return "not_improved"


def _part_b_relation(constructed: dict[str, Any], retrieval: dict[str, Any]) -> str:
    more = int(constructed["held_out_completed_tasks"]) > int(retrieval["held_out_completed_tasks"])
    executions_ok = int(constructed["counts"]["incorrect_execution"]) <= int(retrieval["counts"]["incorrect_execution"])
    empty_ok = int(constructed["counts"]["empty_training_executions"]) == 0
    wrong_ok = int(constructed["counts"]["wrong_pivot_executions"]) == 0
    if more and executions_ok and empty_ok and wrong_ok:
        return "more_heldout_missing_tasks"
    return "not_improved"


def _public_case(case: dict[str, Any]) -> list[dict[str, Any]]:
    public = []
    for spec in case["setpoints"]:
        public.append(
            {
                "setpoint": float(spec["value"]),
                "band": spec["band"],
                "sign_class": spec["sign_class"],
                "number_class": spec["number_class"],
                "query": [float(value) for value in spec["query"]],
                "later": [float(value) for value in spec["later"]],
                "query_length": int(spec["query_length"]),
                "later_length": int(spec["later_length"]),
                "facts": spec["facts"],
                "train": _public_rows(spec["train"]),
                "held": _public_rows(spec["held"]),
            }
        )
    return public


def _check_official(row: dict[str, Any]) -> None:
    for arm in PART_A_ARMS:
        arm_row = row["part_a"][arm]
        if arm_row["historical_constructor_trials"] != 2:
            raise RuntimeError("historical setup cost was not two trials")
        if arm_row["counts"]["trials"] != 0:
            raise RuntimeError("part A spent a scored constructor trial")
        if arm_row["stale"]["executed"] or arm_row["stale"]["objective_consulted"]:
            raise RuntimeError("a stale applicability record was overridden")
    retrieval = row["part_b"]["retrieval_only"]
    if retrieval["counts"]["trials"] != 0:
        raise RuntimeError("retrieval-only spent a constructor trial")
    if retrieval["counts"]["empty_training_executions"] != 0:
        raise RuntimeError("retrieval-only executed on empty training")
    if row["part_b"]["parameterized_construction"]["counts"]["empty_training_executions"] != 0:
        raise RuntimeError("construction executed on empty training")


def mechanism_preflight(stream: int = PREFLIGHT_STREAM, replicates: int = REPLICATES) -> dict[str, Any]:
    if stream in {OFFICIAL_STREAM, 264, 265, 266, 267, 268, 269, 270, 271}:
        raise RuntimeError("preflight must not use the official stream")
    _assert_budget_constants()
    alias = assert_probe_invariants()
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
    part_a = _sum_arms(identifiable, PART_A_ARMS, "part_a")
    part_b = _sum_arms(identifiable, PART_B_ARMS, "part_b")
    return {
        "stream": stream,
        "identifiable": len(identifiable),
        "worst_attempt": max((int(row.get("attempt", 0)) for row in identifiable), default=None),
        "probe_alias": {"frozen_alias": alias["frozen_alias"], "offset_catalog_alias": alias["offset_catalog_alias"]},
        "part_a": part_a,
        "part_b": part_b,
        "part_a_relation": _part_a_relation(part_a["parameter_binding"], part_a["frozen_e271"]),
        "part_b_relation": _part_b_relation(part_b["parameterized_construction"], part_b["retrieval_only"]),
        "scored_result": False,
    }


def run_e272() -> dict[str, Any]:
    _assert_budget_constants()
    alias = assert_probe_invariants()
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
            "observations": _public_case(case),
            "part_a": part_a,
            "part_b": part_b,
        }
        _check_official(row)
        replicates.append(row)
    part_a = _sum_arms(replicates, PART_A_ARMS, "part_a")
    part_b = _sum_arms(replicates, PART_B_ARMS, "part_b")
    relation_a = _part_a_relation(part_a["parameter_binding"], part_a["frozen_e271"])
    relation_b = _part_b_relation(part_b["parameterized_construction"], part_b["retrieval_only"])
    shuffled = part_a["binding_shuffled"]
    depends = shuffled["fact_outcome_matches"] == shuffled["primary_possible"]
    wall = time.perf_counter_ns() - started
    process = time.process_time_ns() - cpu_started
    completed_a = int(part_a["parameter_binding"]["counts"]["completed_task"])
    completed_b = int(part_b["parameterized_construction"]["counts"]["completed_missing_task"])
    return {
        "experiment_id": "E272",
        "prototype": "architecture_alpha_setpoint_transfer",
        "hypothesis": (
            "Independent numeric facts can select or construct a strict count at an "
            "unfamiliar nonzero setpoint. Selection and construction remain separate claims."
        ),
        "inspection": INSPECTION,
        "implementation_difference": INSPECTION["new_mechanism"],
        "shuffle_note": SHUFFLE_NOTE,
        "session_break_note": SESSION_BREAK_NOTE,
        "limitation": (
            "The side rule is the predefined E270 sentence. Probe fit replays that rule. "
            "It does not discover an operation from language. A nonzero threshold is a "
            "closed-over pivot in the existing count form, not a free parameter slot. "
            "Equality stays an abstention because no further resolving observation is supplied."
        ),
        "policy": POLICY,
        "policy_is_predefined": True,
        "prose_is_parsed": False,
        "selection_uses_probe_fit": True,
        "selection_uses_a_direction_key": False,
        "part_a_comparison_rule": PART_A_COMPARISON,
        "part_b_comparison_rule": PART_B_COMPARISON,
        "declared_catalog": list(DECLARED_CATALOG),
        "retained_catalog": list(RETAINED_CATALOG),
        "scored_setpoints": [{"value": float(item["value"]), "band": item["band"], "sign_class": item["sign_class"], "number_class": item["number_class"]} for item in SCORED_SETPOINTS],
        "probe_alias": alias,
        "seed_stream": OFFICIAL_STREAM,
        "replicates": REPLICATES,
        "identifiable_replicates": len(replicates),
        "worst_attempt": worst,
        "part_a_conditions": list(PART_A_CONDITIONS),
        "part_b_conditions": list(PART_B_CONDITIONS),
        "part_a": part_a,
        "part_b": part_b,
        "part_a_binding_versus_frozen_e271": relation_a,
        "part_a_binding_improves_on_frozen_e271": relation_a == "more_heldout_tasks_without_more_incorrect_executions",
        "part_b_construction_versus_retrieval": relation_b,
        "part_b_construction_improves_on_retrieval": relation_b == "more_heldout_missing_tasks",
        "parts_combined_into_one_score": False,
        "shuffled_depends_on_attached_facts": depends,
        "shuffled_mixed_into_improvement": False,
        "exact_parameter_mixed_into_improvement": False,
        "fresh_mixed_into_part_b_improvement": False,
        "accepted_as_architecture": False,
        "general_intelligence_claimed": False,
        "general_semantic_understanding_claimed": False,
        "architecture_improvement_claimed": False,
        "e266_anti_unification_used": False,
        "e271_modified": False,
        "e270_modified": False,
        "installed_in_runtime": False,
        "fourth_loop_added": False,
        "shared_field_added": False,
        "universal_combiner_added": False,
        "budget_enlarged": False,
        "grammar_expanded": False,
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
        "cost_note": (
            "Each cost divides the whole-run process time by one part's completed "
            "computational tasks. It is not that part's exclusive cost. A refusal "
            "and an abstention are not completed counts."
        ),
        "replicates_detail": replicates,
    }
