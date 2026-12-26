"""E273 thresholded-sum acquisition at a fixed zero setpoint.

E272 stays frozen. This module does not edit the proposer, the candidate
grammar, or the research runtime.

Inspection, recorded before the scored draw. The executable form in the
existing proposer is a closure. For schema ``sum`` and direction ``gt`` it
adds ``value`` when ``value > pivot`` and skips every other value. Equality
does not match. The scored task fixes the pivot at 0, so the output is the
sum of values strictly greater than 0. The same numbers are produced by the
existing fold ``fold:gt0:add:keep``. That fold is not searched. Inclusive
comparisons are not emitted by the proposer.

The scored proposer is ``propose_fresh``. It reads training rows only. A label
that is non-integral, negative, or larger than the input length selects the
sum schema. One covariance between the labels and a count of values above the
training median selects one direction. Pivots are 0 and the pooled training
values, nearest to 0 first, with 1 and -1 used only to fill a list shorter
than four. On this alphabet a negative pivot can match the same training rows
as pivot 0, because no alphabet value lies strictly between that pivot and 0,
and adding 0 does not change a sum. Validation therefore sees every training
fit. A candidate is retained only when exactly one of those fits is approved.
"""

from __future__ import annotations

import time
from typing import Any

import numpy as np

from architecture_alpha.e266 import ThresholdTree, _procedure, _shared_prefix, propose_fresh
from architecture_alpha.evidence_gate import _process_rss, _vram_mib
from architecture_alpha.grammar import PREDICATE_NAMES, _fold
from architecture_alpha.system import Budget, BudgetError, Candidate, Evaluator, Example, training_mean_absolute_error

OFFICIAL_STREAM = 273
PREFLIGHT_STREAM = 2739
PRIOR_STREAMS = frozenset({264, 265, 266, 267, 268, 269, 270, 271, 272})
REPLICATES = 20
MAX_REDRAWS = 40
TOLERANCE = 1e-8
ALPHABET = (-2.5, -1.5, -0.5, 0.0, 0.5, 1.5, 2.5)
TRAIN_LENGTHS = (3, 4, 4, 5, 3, 5, 4, 6)
VALIDATION_LENGTHS = (3, 5, 6, 4)
HELD_LENGTHS = (2, 4, 5, 7, 8)
TARGET_NAME = "threshold:sum:gt:0"
VALIDATION_SEPARATOR = (-0.1, 0.5, 0.0)
HELD_SEPARATOR = (-0.1, 1.5, -1.5, 0.0, 0.5)
COUNT_ROWS = ((1.0, -1.0, 0.0), (0.5, 0.5, -0.5), (-1.5, 0.0))
ARMS = ("retrieval_only", "persistent_construction", "fresh_construction", "count_substitution_control")
CONSTRUCTION_ARMS = frozenset({"persistent_construction", "fresh_construction"})
PRIMARY_RELATION = "more_completed_sums_without_count_substitution"
FRESH_RELATION = "reported_separately"
TASK_TEXT = (
    "S(x) = sum of x_i for which x_i > 0. "
    "The comparison is strict. A value equal to 0 is excluded. "
    "The pivot is fixed at 0."
)
PROPOSER_RECEIVES = ("training_examples",)
PROPOSER_DOES_NOT_RECEIVE = (
    "procedure_name",
    "operator_identifier",
    "hidden_score",
    "expected_program",
    "validation_examples",
    "heldout_examples",
)


def _rng(stream: int, replicate: int, attempt: int, purpose: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([stream, replicate, attempt, purpose]))


def _sum_gt0(values: tuple[float, ...]) -> float:
    return float(sum(float(value) for value in values if float(value) > 0.0))


def _count(values: tuple[float, ...], direction: str) -> float:
    if direction == "gt":
        return float(sum(float(value) > 0.0 for value in values))
    return float(sum(float(value) < 0.0 for value in values))


def _sum_all(values: tuple[float, ...]) -> float:
    return float(sum(float(value) for value in values))


def _close(left: float, right: float) -> bool:
    return abs(float(left) - float(right)) <= TOLERANCE


def _duplicate_positive(rows: tuple[Example, ...]) -> bool:
    for row in rows:
        positives = [float(value) for value in row.x if float(value) > 0.0]
        if len(positives) != len(set(positives)):
            return True
    return False


def _same_count_different_sum(rows: tuple[Example, ...]) -> bool:
    groups: dict[float, set[float]] = {}
    for row in rows:
        groups.setdefault(_count(row.x, "gt"), set()).add(round(float(row.y), 8))
    return any(len(found) > 1 for found in groups.values())


def _contains(rows: tuple[Example, ...], target: float) -> bool:
    return any(abs(float(value) - target) <= TOLERANCE for row in rows for value in row.x)


def _signed(rows: tuple[Example, ...]) -> bool:
    values = [float(value) for row in rows for value in row.x]
    return any(value > 0.0 for value in values) and any(value < 0.0 for value in values) and any(value == 0.0 for value in values)


def _sequences(rows: tuple[Example, ...]) -> set[tuple[float, ...]]:
    return {tuple(float(value) for value in row.x) for row in rows}


def _draw_rows(rng: np.random.Generator, lengths: tuple[int, ...]) -> tuple[Example, ...]:
    rows = []
    for length in lengths:
        values = tuple(float(ALPHABET[int(rng.integers(0, len(ALPHABET)))]) for _ in range(length))
        rows.append(Example(values, _sum_gt0(values)))
    return tuple(rows)


def _fixed_row(values: tuple[float, ...]) -> Example:
    return Example(tuple(float(value) for value in values), _sum_gt0(values))


def _data_status(train: tuple[Example, ...], validation: tuple[Example, ...], held: tuple[Example, ...]) -> str | None:
    if not _signed(train) or not _contains(train, 0.5) or not _duplicate_positive(train):
        return "training_coverage"
    if not _same_count_different_sum(train):
        return "count_sum_not_separated"
    if not any(not _close(_count(row.x, "gt"), row.y) for row in train):
        return "count_matches_sum"
    if not _signed(validation) or not _contains(validation, 0.5) or not _contains(validation, -0.1):
        return "validation_coverage"
    if not _signed(held) or not _contains(held, 0.5) or not _contains(held, -0.1):
        return "heldout_coverage"
    if not any(not _close(_sum_all(row.x), row.y) for row in held):
        return "total_sum_matches"
    if not any(not _close(_count(row.x, "gt"), row.y) for row in held):
        return "heldout_count_matches_sum"
    if _sequences(train) & _sequences(validation) or _sequences(train) & _sequences(held) or _sequences(validation) & _sequences(held):
        return "split_overlap"
    return None


def _generate(stream: int, replicate: int) -> dict[str, Any]:
    status = "unidentified"
    train: tuple[Example, ...] = ()
    validation: tuple[Example, ...] = ()
    held: tuple[Example, ...] = ()
    attempt = 0
    for attempt in range(MAX_REDRAWS):
        train = _draw_rows(_rng(stream, replicate, attempt, 1), TRAIN_LENGTHS)
        validation = _draw_rows(_rng(stream, replicate, attempt, 2), VALIDATION_LENGTHS) + (_fixed_row(VALIDATION_SEPARATOR),)
        held = _draw_rows(_rng(stream, replicate, attempt, 3), HELD_LENGTHS) + (_fixed_row(HELD_SEPARATOR),)
        status = _data_status(train, validation, held) or "ok"
        if status == "ok":
            break
    identifiable = status == "ok"
    return {
        "replicate": replicate,
        "stream": stream,
        "attempt": attempt if identifiable else MAX_REDRAWS,
        "identifiable": identifiable,
        "data_status": status,
        "train": train,
        "validation": validation,
        "heldout": held,
    }


def generate_case(stream: int, replicate: int) -> dict[str, Any]:
    if stream == OFFICIAL_STREAM or stream in PRIOR_STREAMS:
        raise RuntimeError("official stream is reserved")
    return _generate(stream, replicate)


def schema_inspection() -> dict[str, Any]:
    probe = (1.5, -0.5, 0.0, 0.5, 0.5, -2.5, -0.1)
    program = _procedure(ThresholdTree("sum", "gt", 0.0), "synthesized")
    fold = _fold("gt0", "add", "keep")
    rows = (
        Example((0.5, 0.5, -0.5), _sum_gt0((0.5, 0.5, -0.5))),
        Example((2.5, -1.5, 0.0), _sum_gt0((2.5, -1.5, 0.0))),
        Example((1.5, 0.5, -2.5, 0.0), _sum_gt0((1.5, 0.5, -2.5, 0.0))),
        Example((-0.1, 0.5, 0.0), _sum_gt0((-0.1, 0.5, 0.0))),
    )
    proposal = propose_fresh(rows)
    names = [item.name for item in proposal["programs"]]
    return {
        "task_text": TASK_TEXT,
        "executable": "add the value when value > pivot; skip it otherwise",
        "scored_pivot": 0.0,
        "strict": True,
        "inclusive_emitted_by_proposer": any(":ge:" in name or ":le:" in name for name in names),
        "program_name": program.name,
        "probe_program": program.predict(probe),
        "probe_fold": float(fold(probe)),
        "probe_literal": _sum_gt0(probe),
        "probe_count": _count(probe, "gt"),
        "probe_sum_all": _sum_all(probe),
        "probe_sum_below": float(sum(value for value in probe if value < 0.0)),
        "fold_matches_program": _close(program.predict(probe), float(fold(probe))),
        "literal_matches_program": _close(program.predict(probe), _sum_gt0(probe)),
        "count_differs": not _close(_count(probe, "gt"), _sum_gt0(probe)),
        "total_sum_differs": not _close(_sum_all(probe), _sum_gt0(probe)),
        "below_sum_differs": not _close(float(sum(value for value in probe if value < 0.0)), _sum_gt0(probe)),
        "zero_is_excluded": _close(program.predict((0.0, -0.1)), 0.0),
        "g1_fold_name": "fold:gt0:add:keep",
        "g1_was_searched": False,
        "predicates": list(PREDICATE_NAMES),
        "proposer": "propose_fresh",
        "proposer_parameters": list(propose_fresh.__code__.co_varnames[: propose_fresh.__code__.co_argcount]),
        "proposer_schema": proposal["schema"],
        "proposer_direction": proposal["direction"],
        "proposer_names": names,
        "heldout_rows_read": proposal["heldout_rows_read"],
        "target_emitted_on_probe": TARGET_NAME in names,
        "threshold_is_a_free_slot": False,
        "grammar_expanded": False,
    }


def _public_rows(rows: tuple[Example, ...]) -> list[dict[str, Any]]:
    return [{"x": [float(value) for value in row.x], "y": float(row.y)} for row in rows]


def _row_facts(row: Example) -> dict[str, Any]:
    values = tuple(float(value) for value in row.x)
    positives = [value for value in values if value > 0.0]
    return {
        "length": len(values),
        "has_zero": any(value == 0.0 for value in values),
        "has_negative": any(value < 0.0 for value in values),
        "has_positive": bool(positives),
        "duplicate_positive": len(positives) != len(set(positives)),
        "has_half": any(abs(value - 0.5) <= TOLERANCE for value in values),
        "has_separator": any(abs(value - (-0.1)) <= TOLERANCE for value in values),
        "expected": float(row.y),
        "count_above": _count(values, "gt"),
        "sum_all": _sum_all(values),
        "sum_below": float(sum(value for value in values if value < 0.0)),
    }


def _install_counts(system: Candidate, evaluator: Evaluator) -> None:
    for direction in ("gt", "lt"):
        program = _procedure(ThresholdTree("count", direction, 0.0), "stored")
        rows = tuple(Example(values, _count(values, direction)) for values in COUNT_ROWS)
        approval = evaluator.approve(program, rows)
        if approval is None:
            raise RuntimeError("existing count did not approve")
        system.registry.retain(program.name, program, approval, evaluator)


def _blank_costs() -> dict[str, int]:
    return {
        "procedure_retrievals": 0,
        "memory_reads": 0,
        "memory_writes": 0,
        "candidate_evaluations": 0,
        "coordinator_steps": 0,
        "constructor_trials": 0,
        "incremental_executions": 0,
        "validation_calls": 0,
        "proposal_calls": 0,
    }


def _propose_public(proposal: dict[str, Any] | None) -> dict[str, Any] | None:
    if proposal is None:
        return None
    return {
        "schema": proposal["schema"],
        "direction": proposal["direction"],
        "pivots": [float(value) for value in proposal["pivots"]],
        "covariance": None if proposal["covariance"] is None else float(proposal["covariance"]),
        "median": None if proposal["median"] is None else float(proposal["median"]),
        "names": [item.name for item in proposal["programs"]],
        "training_rows_read": int(proposal["training_rows_read"]),
        "heldout_rows_read": int(proposal["heldout_rows_read"]),
        "candidates_emitted": len(proposal["programs"]),
    }


def _row_decision(executed: bool, match: bool, program_name: str | None, outcome: str) -> str:
    if not executed:
        return outcome
    if program_name in {"threshold:count:gt:0", "threshold:count:lt:0"}:
        return "count_alias" if match else "count_substitution"
    if match and program_name == TARGET_NAME:
        return "correct_sum"
    if match:
        return "approved_other_program"
    return "incorrect_sum"


def _finish_rows(rows: tuple[Example, ...], outcome: str, program_name: str | None, predicted: list[float | None], executed: bool) -> list[dict[str, Any]]:
    records = []
    for index, row in enumerate(rows):
        item = _row_facts(row)
        value = predicted[index] if executed and index < len(predicted) else None
        match = value is not None and _close(value, row.y)
        records.append({
            **item,
            "predicted": value,
            "executed": value is not None,
            "matches_expected": match,
            "program_name": program_name if value is not None else None,
            "decision": _row_decision(value is not None, match, program_name, outcome),
        })
    return records


def _retrieve(system: Candidate, train: tuple[Example, ...], held: tuple[Example, ...]) -> dict[str, Any]:
    costs = _blank_costs()
    costs["coordinator_steps"] += 1
    if not train:
        return _pack("no_candidate", None, False, False, False, costs, None, [], _finish_rows(held, "no_candidate", None, [], False), None)
    fits = []
    for name in ("threshold:count:gt:0", "threshold:count:lt:0"):
        costs["coordinator_steps"] += 1
        costs["procedure_retrievals"] += 1
        costs["memory_reads"] += 1
        program = system.registry.get(name)
        if program is None:
            continue
        costs["candidate_evaluations"] += 1
        costs["memory_reads"] += len(train)
        error = training_mean_absolute_error(program, train)
        if error <= TOLERANCE:
            fits.append(program)
    if len(fits) != 1:
        decision = "unavailable_capability" if not fits else "validation_ambiguity"
        return _pack(decision, None, False, False, False, costs, None, [], _finish_rows(held, decision, None, [], False), None)
    program = fits[0]
    predicted = [float(program.predict(row.x)) for row in held]
    costs["coordinator_steps"] += len(held)
    costs["incremental_executions"] += len(held)
    costs["memory_reads"] += len(held)
    return _pack("count_executed", program.name, False, False, False, costs, None, [program.name], _finish_rows(held, "count_executed", program.name, predicted, True), None)


def _substitute(system: Candidate, train: tuple[Example, ...], held: tuple[Example, ...]) -> dict[str, Any]:
    costs = _blank_costs()
    costs["coordinator_steps"] += 1
    if not train:
        return _pack("no_candidate", None, False, False, False, costs, None, [], _finish_rows(held, "no_candidate", None, [], False), None)
    best_name = None
    best_error = None
    best = None
    for name in ("threshold:count:gt:0", "threshold:count:lt:0"):
        costs["coordinator_steps"] += 1
        costs["procedure_retrievals"] += 1
        costs["memory_reads"] += 1
        program = system.registry.get(name)
        if program is None:
            raise RuntimeError("count control is missing a stored count")
        costs["candidate_evaluations"] += 1
        costs["memory_reads"] += len(train)
        error = training_mean_absolute_error(program, train)
        if best_error is None or error < best_error:
            best_name = program.name
            best_error = error
            best = program
    predicted = [float(best.predict(row.x)) for row in held]
    costs["coordinator_steps"] += len(held)
    costs["incremental_executions"] += len(held)
    costs["memory_reads"] += len(held)
    return _pack("count_executed", best_name, False, False, False, costs, best_error, [best_name] if best_name is not None else [], _finish_rows(held, "count_executed", best_name, predicted, True), None)


def _construct(system: Candidate, evaluator: Evaluator, train: tuple[Example, ...], validation: tuple[Example, ...], held: tuple[Example, ...], persist: bool) -> dict[str, Any]:
    costs = _blank_costs()
    costs["coordinator_steps"] += 1
    proposal = propose_fresh(train)
    costs["proposal_calls"] += 1
    costs["coordinator_steps"] += 1
    if train and system.remember_episodes:
        system.episodes.add("reduction", train)
        costs["memory_writes"] += len(train)
    if proposal["heldout_rows_read"] != 0:
        raise RuntimeError("proposer read held-out rows")
    public = _propose_public(proposal)
    if not train or not proposal["programs"]:
        return _pack("no_candidate", None, False, False, False, costs, None, [], _finish_rows(held, "no_candidate", None, [], False), public)
    if system.budget.constructor_trials != 0:
        raise RuntimeError("trial counter was not reset")
    fits = []
    examined = []
    for program in proposal["programs"]:
        costs["coordinator_steps"] += 1
        try:
            system.budget.note_trial()
        except BudgetError:
            break
        costs["constructor_trials"] += 1
        costs["candidate_evaluations"] += 1
        costs["memory_reads"] += len(train)
        error = training_mean_absolute_error(program, train)
        examined.append({"name": program.name, "training_mae": float(error)})
        if error <= TOLERANCE:
            fits.append((program, float(error)))
    expressible = public["schema"] == "sum" and public["direction"] == "gt" and TARGET_NAME in public["names"]
    if not fits:
        decision = "proposer_cannot_express" if not expressible else "training_fit_failure"
        return _pack(decision, None, False, False, False, costs, None, [item["name"] for item in examined], _finish_rows(held, decision, None, [], False), public, examined=examined)
    approved = []
    validation_rows = []
    for program, training_error in fits:
        costs["coordinator_steps"] += 1
        costs["validation_calls"] += 1
        costs["candidate_evaluations"] += 1
        costs["memory_reads"] += len(validation)
        validation_error = evaluator.mean_absolute_error(program, validation)
        approval = evaluator.approve(program, validation)
        validation_rows.append({"name": program.name, "training_mae": training_error, "validation_mae": float(validation_error), "approved": approval is not None})
        if approval is not None:
            approved.append((program, approval))
    if not approved:
        return _pack("validation_failure", None, False, False, False, costs, fits[0][1], [item["name"] for item in examined], _finish_rows(held, "validation_failure", None, [], False), public, examined=examined, validation=validation_rows)
    if len(approved) > 1:
        return _pack("validation_ambiguity", None, False, False, False, costs, 0.0, [item.name for item, _approval in approved], _finish_rows(held, "validation_ambiguity", None, [], False), public, examined=examined, validation=validation_rows)
    program, approval = approved[0]
    retained = False
    retrieved = False
    if persist:
        costs["coordinator_steps"] += 1
        before = system.budget.procedures
        system.registry.retain(program.name, program, approval, evaluator)
        retained = system.registry.get(program.name) is not None and system.budget.procedures == before + 1
        if retained:
            costs["memory_writes"] += 1
        costs["coordinator_steps"] += 1
        system.session_break()
        costs["procedure_retrievals"] += 1
        costs["memory_reads"] += 1
        stored = system.registry.get(program.name)
        retrieved = stored is not None and stored.function is program.function
        if not retrieved:
            return _pack("retention_failure", program.name, retained, False, False, costs, 0.0, [program.name], _finish_rows(held, "retention_failure", program.name, [], False), public, examined=examined, validation=validation_rows)
        executable = stored
    else:
        costs["coordinator_steps"] += 1
        system.session_break()
        costs["procedure_retrievals"] += 1
        costs["memory_reads"] += 1
        if system.registry.get(program.name) is not None:
            raise RuntimeError("fresh construction stored the candidate")
        executable = program
    predicted = [float(executable.predict(row.x)) for row in held]
    costs["coordinator_steps"] += len(held)
    costs["incremental_executions"] += len(held)
    costs["memory_reads"] += len(held)
    records = _finish_rows(held, "executed", program.name, predicted, True)
    if all(row["decision"] == "correct_sum" for row in records):
        decision = "correct_sum"
    elif any(row["decision"] == "approved_other_program" for row in records):
        decision = "approved_other_program"
    else:
        decision = "incorrect_sum"
    return _pack(decision, program.name, retained, retrieved, not persist, costs, 0.0, [program.name], records, public, examined=examined, validation=validation_rows)


def _pack(decision: str, program_name: str | None, retained: bool, retrieved: bool, reconstructed: bool, costs: dict[str, int], training_mae: float | None, examined_names: list[str], rows: list[dict[str, Any]], proposal: dict[str, Any] | None, examined: list[dict[str, Any]] | None = None, validation: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    executed = sum(1 for row in rows if row["executed"])
    correct = sum(1 for row in rows if row["decision"] == "correct_sum")
    return {
        "decision": decision,
        "program_name": program_name,
        "retained": retained,
        "retrieved_after_break": retrieved,
        "reconstructed": reconstructed,
        "training_mae": training_mae,
        "examined_names": examined_names,
        "examined": examined or [],
        "validation": validation or [],
        "proposal": proposal,
        "rows": rows,
        "executed_rows": executed,
        "correct_rows": correct,
        "false_execution_rows": sum(1 for row in rows if row["executed"] and row["decision"] != "correct_sum"),
        **costs,
    }


def _run_condition(arm: str, train: tuple[Example, ...], validation: tuple[Example, ...], held: tuple[Example, ...]) -> dict[str, Any]:
    evaluator = Evaluator()
    system = Candidate()
    if system.self_approve:
        raise RuntimeError("E273 refuses self-approval")
    prefix = _shared_prefix(system, evaluator)
    _install_counts(system, evaluator)
    if arm == "retrieval_only":
        solved = _retrieve(system, train, held)
    elif arm == "count_substitution_control":
        solved = _substitute(system, train, held)
    elif arm == "persistent_construction":
        solved = _construct(system, evaluator, train, validation, held, True)
    elif arm == "fresh_construction":
        solved = _construct(system, evaluator, train, validation, held, False)
    else:
        raise KeyError(arm)
    solved["historical_constructor_trials"] = int(prefix["historical_constructor_trials"])
    solved["line_retention_passed"] = bool(prefix["line_retention_passed"])
    solved["range_acquired"] = bool(prefix["range_acquired"])
    solved["min_retained"] = bool(prefix["min_retained"])
    solved["final_procedures"] = int(system.budget.procedures)
    solved["final_trials"] = int(system.budget.constructor_trials)
    solved["final_episodes"] = int(system.budget.episodes)
    solved["final_slots"] = int(system.budget.slots)
    solved["final_design_rows"] = int(system.budget.design_rows)
    return solved


def _run_arm(arm: str, case: dict[str, Any]) -> dict[str, Any]:
    sufficient = _run_condition(arm, case["train"], case["validation"], case["heldout"])
    empty = _run_condition(arm, (), case["validation"], case["heldout"])
    return {"sufficient": sufficient, "empty": empty}


def _add(total: dict[str, int], key: str, value: int) -> None:
    total[key] = total.get(key, 0) + int(value)


def _summarize(solved: dict[str, Any], total: dict[str, int], prefix: str) -> None:
    _add(total, f"{prefix}_correct_rows", solved["correct_rows"])
    _add(total, f"{prefix}_executed", solved["executed_rows"])
    _add(total, f"{prefix}_false_execution", solved["false_execution_rows"])
    _add(total, f"{prefix}_trials", solved["constructor_trials"])
    _add(total, f"{prefix}_evaluations", solved["candidate_evaluations"])
    _add(total, f"{prefix}_validation_calls", solved["validation_calls"])
    _add(total, f"{prefix}_proposals", solved["proposal_calls"])
    _add(total, f"{prefix}_retrievals", solved["procedure_retrievals"])
    _add(total, f"{prefix}_memory_reads", solved["memory_reads"])
    _add(total, f"{prefix}_memory_writes", solved["memory_writes"])
    _add(total, f"{prefix}_steps", solved["coordinator_steps"])
    _add(total, f"{prefix}_incremental_executions", solved["incremental_executions"])
    _add(total, f"{prefix}_replicates_{solved['decision']}", 1)
    _add(total, f"{prefix}_approved_candidates", sum(1 for item in solved["validation"] if item["approved"]))
    _add(total, f"{prefix}_rejected_candidates", sum(1 for item in solved["validation"] if not item["approved"]))
    _add(total, f"{prefix}_training_fits", len(solved["validation"]))
    if solved["retained"]:
        _add(total, f"{prefix}_retained_replicates", 1)
    if solved["retrieved_after_break"]:
        _add(total, f"{prefix}_retrieved_replicates", 1)
    if solved["reconstructed"] and solved["correct_rows"] == len(solved["rows"]) and solved["rows"]:
        _add(total, f"{prefix}_reconstructed_correct_replicates", 1)
    for row in solved["rows"]:
        _add(total, f"{prefix}_row_{row['decision']}", 1)
        if row["decision"] != "correct_sum":
            continue
        _add(total, f"{prefix}_length_{row['length']}", 1)
        if row["has_zero"]:
            _add(total, f"{prefix}_boundary_zero", 1)
        if row["has_separator"]:
            _add(total, f"{prefix}_separator", 1)
        if row["duplicate_positive"]:
            _add(total, f"{prefix}_duplicate_positive", 1)
        if row["has_negative"] and row["has_positive"]:
            _add(total, f"{prefix}_mixed_sign", 1)
        if row["length"] not in TRAIN_LENGTHS:
            _add(total, f"{prefix}_length_transfer", 1)


def _comparison(arms: dict[str, dict[str, int]]) -> dict[str, Any]:
    persistent = arms["persistent_construction"]
    retrieval = arms["retrieval_only"]
    fresh = arms["fresh_construction"]
    control = arms["count_substitution_control"]
    improved = (
        persistent.get("sufficient_correct_rows", 0) > retrieval.get("sufficient_correct_rows", 0)
        and persistent.get("sufficient_false_execution", 0) <= retrieval.get("sufficient_false_execution", 0)
        and retrieval.get("sufficient_row_count_substitution", 0) == 0
        and retrieval.get("sufficient_row_count_alias", 0) == 0
        and persistent.get("empty_executed", 0) == 0
        and retrieval.get("empty_executed", 0) == 0
        and fresh.get("empty_executed", 0) == 0
        and control.get("empty_executed", 0) == 0
    )
    fresh_advantage = persistent.get("sufficient_correct_rows", 0) > fresh.get("sufficient_correct_rows", 0) or (
        persistent.get("sufficient_correct_rows", 0) == fresh.get("sufficient_correct_rows", 0)
        and persistent.get("sufficient_trials", 0) < fresh.get("sufficient_trials", 0)
    )
    return {
        "relation": PRIMARY_RELATION,
        "persistent_improves_on_retrieval": improved,
        "fresh_relation": FRESH_RELATION,
        "construction_advantage_over_fresh": fresh_advantage,
        "fresh_mixed_into_improvement": False,
        "operation_selection_claimed": False,
        "architecture_improvement_claimed": False,
        "control_completed_sums": control.get("sufficient_correct_rows", 0),
        "control_false_executions": control.get("sufficient_false_execution", 0),
    }


def _arm_totals(details: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    totals = {arm: {} for arm in ARMS}
    for case in details:
        for arm in ARMS:
            _summarize(case["arms"][arm]["sufficient"], totals[arm], "sufficient")
            _summarize(case["arms"][arm]["empty"], totals[arm], "empty")
    return totals


def _intact(details: list[dict[str, Any]]) -> dict[str, bool]:
    checks = []
    for case in details:
        for arm in ARMS:
            for condition in ("sufficient", "empty"):
                solved = case["arms"][arm][condition]
                checks.append(solved["historical_constructor_trials"] == 2 and solved["line_retention_passed"] and solved["range_acquired"] and solved["min_retained"])
    return {"all_prefixes_intact": all(checks), "checked": len(checks)}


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
            "train": _public_rows(case["train"]),
            "validation": _public_rows(case["validation"]),
            "heldout": _public_rows(case["heldout"]),
            "arms": arms,
        })
    identifiable = [case for case in details if case["identifiable"]]
    arms = _arm_totals(identifiable)
    return {
        "stream": stream,
        "replicates": replicates,
        "identifiable": len(identifiable),
        "worst_attempt": worst,
        "arms": arms,
        "comparison": _comparison(arms) if identifiable else {},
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


def run_e273() -> dict[str, Any]:
    started = time.perf_counter_ns()
    cpu_started = time.process_time_ns()
    vram_before = _vram_mib()
    inspection = schema_inspection()
    if not inspection["literal_matches_program"] or not inspection["fold_matches_program"]:
        raise RuntimeError("thresholded-sum semantics do not match the existing procedure")
    if inspection["inclusive_emitted_by_proposer"] or inspection["g1_was_searched"]:
        raise RuntimeError("inspection drifted")
    payload = _execute(OFFICIAL_STREAM, REPLICATES)
    process = time.process_time_ns() - cpu_started
    completed = payload["arms"]["persistent_construction"].get("sufficient_correct_rows", 0)
    fresh_completed = payload["arms"]["fresh_construction"].get("sufficient_correct_rows", 0)
    payload.update({
        "experiment_id": "E273",
        "inspection": inspection,
        "task_definition": TASK_TEXT,
        "proposer_receives": list(PROPOSER_RECEIVES),
        "proposer_does_not_receive": list(PROPOSER_DOES_NOT_RECEIVE),
        "alphabet": [float(value) for value in ALPHABET],
        "validation_separator": [float(value) for value in VALIDATION_SEPARATOR],
        "held_separator": [float(value) for value in HELD_SEPARATOR],
        "grammar_expanded": False,
        "installed_in_runtime": False,
        "e272_modified": False,
        "e266_abstraction_used": False,
        "gpu_used": False,
        "wall_time_ns": time.perf_counter_ns() - started,
        "process_time_ns": process,
        "process_rss_bytes": _process_rss(),
        "vram_before_mib": vram_before,
        "vram_after_mib": _vram_mib(),
        "cost_process_ns_per_completed_persistent_task": None if completed == 0 else process // completed,
        "cost_process_ns_per_completed_fresh_task": None if fresh_completed == 0 else process // fresh_completed,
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
    raise TypeError(type(value))
