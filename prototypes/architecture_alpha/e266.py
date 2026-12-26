"""E266 reusable-abstraction comparison.

Four arms share one setup and then receive the same per-task trial cap.
The class limits stay at the E264 values. The constructor counter is reset
before each task so a later task cannot spend trials left over from an earlier
one. That reset is declared. It does not raise Budget.max_constructor_trials.

The learned abstraction is one anti-unification of retained source programs.
Hole values come only from those programs. The abstraction is not installed
and it does not approve itself.
"""

from __future__ import annotations

import inspect
import itertools
import sys
import time
from dataclasses import dataclass
from typing import Any, Callable

import numpy as np

from architecture_alpha.milestone import (
    LINE_HELD,
    LINE_TRAIN,
    LINE_TRANSFER,
    MIN_PROBE,
    OTHER_TRAIN,
    RANGE_HELD,
    RANGE_TRAIN,
    RANGE_TRANSFER,
)
from architecture_alpha.system import (
    Budget,
    BudgetError,
    Candidate,
    Evaluator,
    Example,
    Procedure,
    training_mean_absolute_error,
)

OFFICIAL_STREAM = 266
PREFLIGHT_STREAM = 2669
REPLICATES = 20
MAX_REDRAWS = 50
HELD_OUT_TOLERANCE = 1e-8
AFFINE_TOLERANCE = 1e-6
TRIALS_PER_TASK = 4
MAIN_ALPHABET = (-1.0, -0.1, 0.0, 0.1, 0.25, 0.3, 1.0)
DIST_ALPHABET = (-2.0, -0.05, -0.1, 0.0, 0.05, 0.1, 0.2, 0.25, 0.27, 0.3, 0.4, 1.0, 2.0)
TRAIN_LENGTHS = (4, 5, 4, 5, 3)
HELD_LENGTHS = (6, 7, 6)
LONG_LENGTHS = (9, 10)
DIST_LENGTHS = (9, 7)
DIST_REQUIRED = (-2.0, -0.1, -0.05, 0.0, 0.05, 0.1, 0.2, 0.25, 0.27, 0.3, 0.4, 1.0)
SOURCE_TASKS = ("count_gt_0", "count_lt_0")
LATER_TASKS = ("count_gt_025", "count_between", "sum_gt_025", "count_gt_0_repeat")
TASKS = SOURCE_TASKS + LATER_TASKS
ARMS = ("fresh_synthesis", "exact_retrieval", "learned_abstraction", "no_expansion")
LEARNING_ARMS = ("fresh_synthesis", "exact_retrieval", "learned_abstraction")
SAVINGS_FORMULA = "(n_source - 1) * n_fixed - 1"
PREREGISTERED_EXPECTATION = (
    "Anti-unification freezes constants shared by the retained source programs and fills holes "
    "only with values those programs already used. If the sources are threshold counts at pivot "
    "0 with opposite directions, the later candidates are those two programs. That set cannot "
    "express a new pivot, an interval, or a sum. Fresh synthesis may still propose a new pivot "
    "from the new task's own training values. Fresh synthesis acquiring a new threshold while "
    "the abstraction does not is a recorded result. It is not a reason to change the rule."
)


@dataclass(frozen=True)
class ThresholdTree:
    schema: str
    direction: str
    pivot: float

    def name(self) -> str:
        return f"threshold:{self.schema}:{self.direction}:{format(self.pivot, '.12g')}"


def _normalize_pivot(pivot: float) -> float:
    return float(format(float(pivot), ".12g"))


def _procedure(tree: ThresholdTree, origin: str) -> Procedure:
    schema = tree.schema
    direction = tree.direction
    pivot = tree.pivot

    def program(values: tuple[float, ...]) -> float:
        accumulator = 0.0
        for value in values:
            matched = float(value) > pivot if direction == "gt" else float(value) < pivot
            if not matched:
                continue
            accumulator = accumulator + 1.0 if schema == "count" else accumulator + float(value)
        return accumulator

    return Procedure(tree.name(), program, origin)


def _threshold_schema(rows: tuple[Example, ...]) -> str:
    for row in rows:
        if abs(row.y - round(row.y)) > HELD_OUT_TOLERANCE:
            return "sum"
        if row.y < -HELD_OUT_TOLERANCE or row.y - len(row.x) > HELD_OUT_TOLERANCE:
            return "sum"
    return "count"


def _candidate_pivots(pooled: list[float]) -> list[float]:
    unique: list[float] = []
    ordered = sorted((_normalize_pivot(value) for value in [0.0, *pooled]), key=lambda value: (abs(value), value))
    for pivot in ordered:
        if any(abs(pivot - earlier) <= HELD_OUT_TOLERANCE for earlier in unique):
            continue
        unique.append(pivot)
    if len(unique) < TRIALS_PER_TASK:
        for pad in (1.0, -1.0):
            if all(abs(pad - earlier) > HELD_OUT_TOLERANCE for earlier in unique):
                unique.append(float(pad))
            if len(unique) >= TRIALS_PER_TASK:
                break
    return unique[:TRIALS_PER_TASK]


def propose_fresh(rows: tuple[Example, ...]) -> dict[str, Any]:
    """Propose at most four threshold programs from training rows.

    The schema is a count when every label is an integer and lies between 0
    and the input length. Otherwise it is a sum. One covariance between the
    labels and a count of values above the pooled training median chooses the
    direction. Pivots are 0 together with the pooled training values, nearest
    to 0 first. 1 and -1 are used only to fill a list shorter than four.
    """
    if not rows:
        return {
            "schema": None,
            "direction": None,
            "pivots": [],
            "covariance": None,
            "median": None,
            "trees": (),
            "programs": (),
            "training_rows_read": 0,
            "pooled_values_read": 0,
            "covariance_probes": 0,
            "heldout_rows_read": 0,
        }
    pooled = [float(value) for row in rows for value in row.x]
    median = float(np.median(np.asarray(pooled, dtype=float)))
    probe = np.asarray([float(sum(value > median for value in row.x)) for row in rows], dtype=float)
    labels = np.asarray([row.y for row in rows], dtype=float)
    covariance = float(np.mean((probe - probe.mean()) * (labels - labels.mean())))
    direction = "gt" if covariance >= 0.0 else "lt"
    schema = _threshold_schema(rows)
    pivots = _candidate_pivots(pooled)
    trees = tuple(ThresholdTree(schema, direction, pivot) for pivot in pivots)
    return {
        "schema": schema,
        "direction": direction,
        "pivots": pivots,
        "covariance": covariance,
        "median": median,
        "trees": trees,
        "programs": tuple(_procedure(tree, "synthesized") for tree in trees),
        "training_rows_read": len(rows),
        "pooled_values_read": len(pooled),
        "covariance_probes": 1,
        "heldout_rows_read": 0,
    }


def _public_proposal(proposal: dict[str, Any] | None) -> dict[str, Any] | None:
    if proposal is None:
        return None
    return {
        "schema": proposal["schema"],
        "direction": proposal["direction"],
        "pivots": list(proposal["pivots"]),
        "covariance": proposal["covariance"],
        "median": proposal["median"],
        "candidate_names": [tree.name() for tree in proposal["trees"]],
        "training_rows_read": proposal["training_rows_read"],
        "pooled_values_read": proposal["pooled_values_read"],
        "covariance_probes": proposal["covariance_probes"],
        "heldout_rows_read": proposal["heldout_rows_read"],
        "candidates_emitted": len(proposal["trees"]),
    }


def anti_unify(trees: tuple[ThresholdTree, ...]) -> dict[str, Any]:
    """Freeze shared nodes and open a hole only where source trees differ.

    Fillers are values that appear in the source trees. The savings test is
    (n_source - 1) * n_fixed - 1. A proposal with no hole, or with no shared
    node beyond an empty skeleton, is rejected and kept.
    """
    public_sources = [tree.name() for tree in trees]
    n_source = len(trees)
    if n_source < 2:
        return _abstraction_record(trees, public_sources, {}, [], {}, accepted=False, reason="fewer_than_two_source_programs")
    fixed: dict[str, Any] = {"fold": "threshold"}
    holes: list[str] = []
    fillers: dict[str, list[Any]] = {}
    for field in ("schema", "direction", "pivot"):
        values = [getattr(tree, field) for tree in trees]
        if field == "pivot":
            shared = all(abs(float(values[0]) - float(other)) <= HELD_OUT_TOLERANCE for other in values)
        else:
            shared = all(value == values[0] for value in values)
        if shared:
            fixed[field] = values[0]
            continue
        holes.append(field)
        observed: list[Any] = []
        for value in values:
            if field == "pivot" and any(abs(float(value) - float(earlier)) <= HELD_OUT_TOLERANCE for earlier in observed):
                continue
            if field != "pivot" and value in observed:
                continue
            observed.append(value)
        fillers[field] = observed
    n_fixed = len(fixed)
    n_holes = len(holes)
    savings = (n_source - 1) * n_fixed - 1
    accepted = savings > 0 and n_fixed >= 1 and n_holes >= 1
    reason = "accepted" if accepted else "savings_or_shape_rejected"
    return _abstraction_record(trees, public_sources, fixed, holes, fillers, accepted=accepted, reason=reason, savings=savings)


def _abstraction_record(
    trees: tuple[ThresholdTree, ...],
    public_sources: list[str],
    fixed: dict[str, Any],
    holes: list[str],
    fillers: dict[str, list[Any]],
    *,
    accepted: bool,
    reason: str,
    savings: int | None = None,
) -> dict[str, Any]:
    n_source = len(trees)
    n_fixed = len(fixed)
    n_holes = len(holes)
    if savings is None:
        savings = (n_source - 1) * n_fixed - 1
    instantiation_trees: tuple[ThresholdTree, ...] = ()
    if accepted:
        instantiation_trees = tuple(_instantiate(fixed, holes, fillers))
    source_set = set(trees)
    regenerates = bool(instantiation_trees) and source_set <= set(instantiation_trees)
    if accepted and not regenerates:
        raise RuntimeError("accepted abstraction did not regenerate its source programs")
    return {
        "version": "e266.anti_unify.v1",
        "accepted": accepted,
        "reason": reason,
        "source_program_names": public_sources,
        "fixed": {key: (float(value) if isinstance(value, float) else value) for key, value in fixed.items()},
        "holes": list(holes),
        "fillers": {key: [float(item) if isinstance(item, float) else item for item in values] for key, values in fillers.items()},
        "n_source": n_source,
        "n_fixed": n_fixed,
        "n_holes": n_holes,
        "savings": savings,
        "savings_formula": SAVINGS_FORMULA,
        "instantiation_names": [tree.name() for tree in instantiation_trees],
        "instantiation_trees": instantiation_trees,
        "regenerates_sources": regenerates if accepted else False,
        "installed": False,
        "approved_by_evaluator": False,
        "later_labels_read": 0,
        "heldout_rows_read": 0,
        "field_comparisons": n_source * 3,
    }


def _instantiate(fixed: dict[str, Any], holes: list[str], fillers: dict[str, list[Any]]) -> list[ThresholdTree]:
    choices = [fillers[hole] for hole in holes]
    trees = []
    for combo in itertools.product(*choices):
        values = {field: fixed[field] for field in ("schema", "direction", "pivot") if field in fixed}
        for hole, value in zip(holes, combo):
            values[hole] = value
        trees.append(ThresholdTree(str(values["schema"]), str(values["direction"]), _normalize_pivot(float(values["pivot"]))))
    return trees


def _public_abstraction(record: dict[str, Any] | None) -> dict[str, Any] | None:
    if record is None:
        return None
    return {key: value for key, value in record.items() if key != "instantiation_trees"}


def _rng(stream: int, replicate: int, task_index: int, purpose: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([stream, replicate, task_index, purpose]))


def _predict_reference(schema: str, direction: str, pivot: float, values: tuple[float, ...]) -> float:
    total = 0.0
    for value in values:
        number = float(value)
        if direction == "gt":
            matched = number > pivot
        elif direction == "lt":
            matched = number < pivot
        elif direction == "ge":
            matched = number >= pivot
        else:
            matched = number <= pivot
        if not matched:
            continue
        total = total + 1.0 if schema == "count" else total + number
    return total


def _between(values: tuple[float, ...]) -> float:
    return float(sum(1.0 for value in values if -0.1 < float(value) < 0.3))


def _target_values(task_id: str, values: tuple[float, ...]) -> float:
    if task_id in {"count_gt_0", "count_gt_0_repeat"}:
        return _predict_reference("count", "gt", 0.0, values)
    if task_id == "count_lt_0":
        return _predict_reference("count", "lt", 0.0, values)
    if task_id == "count_gt_025":
        return _predict_reference("count", "gt", 0.25, values)
    if task_id == "sum_gt_025":
        return _predict_reference("sum", "gt", 0.25, values)
    if task_id == "count_between":
        return _between(values)
    raise KeyError(task_id)


def _expected_reference_name(task_id: str) -> str | None:
    if task_id in {"count_gt_0", "count_gt_0_repeat"}:
        return "threshold:count:gt:0"
    if task_id == "count_lt_0":
        return "threshold:count:lt:0"
    if task_id == "count_gt_025":
        return "threshold:count:gt:0.25"
    if task_id == "sum_gt_025":
        return "threshold:sum:gt:0.25"
    if task_id == "count_between":
        return None
    raise KeyError(task_id)


def _reference_specs() -> tuple[tuple[str, str, str, float], ...]:
    specs = []
    for schema in ("count", "sum"):
        for direction in ("gt", "lt"):
            for pivot in MAIN_ALPHABET:
                specs.append((f"threshold:{schema}:{direction}:{format(pivot, '.12g')}", schema, direction, float(pivot)))
    for direction, pivot in (("ge", 0.0), ("le", 0.0), ("ge", 0.25), ("gt", 0.3)):
        specs.append((f"threshold:count:{direction}:{format(pivot, '.12g')}", "count", direction, float(pivot)))
    specs.append(("threshold:sum:ge:0.25", "sum", "ge", 0.25))
    specs.append(("threshold:sum:gt:0", "sum", "gt", 0.0))
    specs.append(("threshold:sum:gt:-0.1", "sum", "gt", -0.1))
    return tuple(specs)


REFERENCE_SPECS = _reference_specs()


def _labels(rows: tuple[Example, ...], function: Callable[[tuple[float, ...]], float]) -> tuple[float, ...]:
    return tuple(float(function(row.x)) for row in rows)


def _same_labels(left: tuple[float, ...], right: tuple[float, ...]) -> bool:
    return all(abs(one - other) <= HELD_OUT_TOLERANCE for one, other in zip(left, right))


def _has(values: list[float], target: float) -> bool:
    return any(abs(value - target) <= HELD_OUT_TOLERANCE for value in values)


def _split_status(rows: tuple[Example, ...], task_id: str, kind: str) -> str | None:
    values = [float(value) for row in rows for value in row.x]
    labels = _labels(rows, lambda item: _target_values(task_id, item))
    if kind == "distribution":
        required = DIST_REQUIRED
    else:
        required = (-0.1, 0.0, 0.1, 0.25, 0.3, 1.0)
        if not any(value < 0.0 for value in values):
            return "missing_negative"
    if any(not _has(values, target) for target in required):
        return "missing_boundary_value"
    if sum(labels) < 1.0:
        return "flat_or_empty_labels"
    rounded = {round(label, 8) for label in labels}
    if len(rounded) < 2:
        return "flat_or_empty_labels"
    if task_id == "sum_gt_025" and all(abs(label - round(label)) <= HELD_OUT_TOLERANCE for label in labels):
        return "sum_not_fractional"
    matches = []
    for name, schema, direction, pivot in REFERENCE_SPECS:
        predicted = _labels(rows, lambda item, schema=schema, direction=direction, pivot=pivot: _predict_reference(schema, direction, pivot, item))
        if _same_labels(predicted, labels):
            matches.append(name)
    expected = _expected_reference_name(task_id)
    if expected is None:
        if matches:
            return "reference_alias"
        return None
    if matches != [expected]:
        return "reference_alias"
    return None


def _draw_rows(rng: np.random.Generator, lengths: tuple[int, ...], alphabet: tuple[float, ...], task_id: str) -> tuple[Example, ...]:
    rows = []
    for length in lengths:
        values = tuple(float(alphabet[int(rng.integers(0, len(alphabet)))]) for _ in range(length))
        rows.append(Example(values, _target_values(task_id, values)))
    return tuple(rows)


def _draw_injected(
    rng: np.random.Generator,
    lengths: tuple[int, ...],
    alphabet: tuple[float, ...],
    task_id: str,
    required: tuple[float, ...],
) -> tuple[Example, ...]:
    total = sum(lengths)
    if total < len(required):
        raise RuntimeError("distribution split is shorter than its required probes")
    fillers = [float(alphabet[int(rng.integers(0, len(alphabet)))]) for _ in range(total - len(required))]
    pool = [float(value) for value in required] + fillers
    rng.shuffle(pool)
    rows = []
    cursor = 0
    for length in lengths:
        values = tuple(pool[cursor : cursor + length])
        cursor += length
        rows.append(Example(values, _target_values(task_id, values)))
    return tuple(rows)


def _draw_split(
    rng: np.random.Generator,
    lengths: tuple[int, ...],
    alphabet: tuple[float, ...],
    task_id: str,
    kind: str,
) -> tuple[tuple[Example, ...], int, bool, str | None]:
    def draw_once() -> tuple[Example, ...]:
        if kind == "distribution":
            return _draw_injected(rng, lengths, alphabet, task_id, DIST_REQUIRED)
        return _draw_rows(rng, lengths, alphabet, task_id)

    last = draw_once()
    status = _split_status(last, task_id, kind)
    for attempt in range(1, MAX_REDRAWS + 1):
        rows = last if attempt == 1 else draw_once()
        last = rows
        status = _split_status(rows, task_id, kind)
        if status is None:
            return rows, attempt, True, None
    return last, MAX_REDRAWS, False, status


def generate_task(stream: int, replicate: int, task_index: int, task_id: str, *, official: bool = False) -> dict[str, Any]:
    if stream == OFFICIAL_STREAM and not official:
        raise RuntimeError("official stream is drawn only by run_e266")
    if stream == OFFICIAL_STREAM and replicate not in range(REPLICATES):
        raise RuntimeError("official replicates are 0 through 19")
    train, train_draws, train_ok, train_status = _draw_split(
        _rng(stream, replicate, task_index, 1), TRAIN_LENGTHS, MAIN_ALPHABET, task_id, "main"
    )
    held, held_draws, held_ok, held_status = _draw_split(_rng(stream, replicate, task_index, 2), HELD_LENGTHS, MAIN_ALPHABET, task_id, "main")
    longer, long_draws, long_ok, long_status = _draw_split(_rng(stream, replicate, task_index, 3), LONG_LENGTHS, MAIN_ALPHABET, task_id, "main")
    shifted, dist_draws, dist_ok, dist_status = _draw_split(
        _rng(stream, replicate, task_index, 4), DIST_LENGTHS, DIST_ALPHABET, task_id, "distribution"
    )
    return {
        "task_id": task_id,
        "role": "source" if task_id in SOURCE_TASKS else "later",
        "identifiable": train_ok and held_ok and long_ok and dist_ok,
        "redraws": {"train": train_draws, "heldout": held_draws, "generalization": long_draws, "distribution": dist_draws},
        "draw_status": {"train": train_status, "heldout": held_status, "generalization": long_status, "distribution": dist_status},
        "train": train,
        "heldout": held,
        "generalization": longer,
        "distribution": shifted,
    }


def generate_replicate(stream: int, replicate: int, *, official: bool = False) -> dict[str, Any]:
    tasks = [generate_task(stream, replicate, index, task_id, official=official) for index, task_id in enumerate(TASKS)]
    return {
        "replicate": replicate,
        "identifiable": all(task["identifiable"] for task in tasks),
        "tasks": tasks,
    }


def _unique_library(library: dict[str, ThresholdTree]) -> list[ThresholdTree]:
    found: list[ThresholdTree] = []
    for tree in library.values():
        if tree not in found:
            found.append(tree)
    return found


def _tree_key(library: dict[str, ThresholdTree], tree: ThresholdTree) -> str | None:
    for capability, stored in library.items():
        if stored == tree:
            return capability
    return None


def _mae(function: Callable[[tuple[float, ...]], float], rows: tuple[Example, ...]) -> float:
    errors = [abs(float(function(row.x)) - row.y) for row in rows]
    return float(sum(errors) / len(errors))


def _shuffle(stream: int, replicate: int, task_index: int, programs: list[tuple[Procedure, ThresholdTree]]) -> list[tuple[Procedure, ThresholdTree]]:
    if not programs:
        return []
    order = _rng(stream, replicate, task_index, 5).permutation(len(programs))
    return [programs[int(index)] for index in order]


def _candidates_for(
    arm: str,
    task_id: str,
    train: tuple[Example, ...],
    library: dict[str, ThresholdTree],
    abstraction: dict[str, Any] | None,
) -> tuple[list[tuple[Procedure, ThresholdTree]], str, dict[str, Any] | None]:
    if arm == "no_expansion":
        return [], "no_expansion", None
    source = task_id in SOURCE_TASKS
    if source or arm == "fresh_synthesis" or (arm == "learned_abstraction" and (abstraction is None or not abstraction["accepted"])):
        proposal = propose_fresh(train)
        if proposal["heldout_rows_read"] != 0:
            raise RuntimeError("fresh proposal read held-out rows")
        origin = "fresh_synthesis"
        if arm == "learned_abstraction" and not source:
            origin = "fallback_fresh"
        pairs = list(zip(proposal["programs"], proposal["trees"]))
        return pairs, origin, proposal
    if arm == "exact_retrieval":
        trees = _unique_library(library)
        return [(_procedure(tree, "retrieved"), tree) for tree in trees], "exact_retrieval", None
    if arm == "learned_abstraction":
        trees = tuple(abstraction["instantiation_trees"]) if abstraction is not None else ()
        return [(_procedure(tree, "instantiated"), tree) for tree in trees], "abstraction_instantiation", None
    raise KeyError(arm)


def _search_task(
    system: Candidate,
    evaluator: Evaluator,
    *,
    arm: str,
    capability: str,
    pairs: list[tuple[Procedure, ThresholdTree]],
    origin: str,
    proposal: dict[str, Any] | None,
    train: tuple[Example, ...],
    held: tuple[Example, ...],
    longer: tuple[Example, ...],
    shifted: tuple[Example, ...],
    library: dict[str, ThresholdTree],
) -> dict[str, Any]:
    if system.self_approve:
        raise RuntimeError("E266 candidates cannot approve themselves")
    if system.budget.constructor_trials != 0:
        raise RuntimeError("trial counter was not reset before the task")
    costs = {
        "training_program_evaluations": 0,
        "heldout_program_evaluations": 0,
        "generalization_program_evaluations": 0,
        "distribution_program_evaluations": 0,
        "label_audit_evaluations": 0,
        "training_row_evaluations": 0,
        "heldout_row_evaluations": 0,
    }
    if origin == "no_expansion":
        return _task_public(origin, "no_expansion", None, None, [], 0, "not_started", costs, proposal, False, False, False, None, None, None, None, None)
    if not pairs:
        return _task_public(origin, "construction_failure", None, None, [], 0, "no_candidate", costs, proposal, False, False, False, None, None, None, None, None)
    if system.remember_episodes:
        system.episodes.add(capability, train)
    examined: list[str] = []
    best_program: Procedure | None = None
    best_tree: ThresholdTree | None = None
    best_error: float | None = None
    stopped = "catalog"
    for program, tree in pairs:
        try:
            system.budget.note_trial()
        except BudgetError:
            stopped = "budget"
            break
        error = training_mean_absolute_error(program, train)
        costs["training_program_evaluations"] += 1
        costs["training_row_evaluations"] += len(train)
        examined.append(program.name)
        if best_error is None or error < best_error:
            best_program = program
            best_tree = tree
            best_error = error
        if error <= HELD_OUT_TOLERANCE:
            stopped = "training_fit"
            break
    seen = set(examined)
    audit_fit = False
    for program, _tree in pairs:
        if program.name in seen:
            continue
        costs["label_audit_evaluations"] += 1
        costs["training_row_evaluations"] += len(train)
        if training_mean_absolute_error(program, train) <= HELD_OUT_TOLERANCE:
            audit_fit = True
    training_fit = best_error is not None and best_error <= HELD_OUT_TOLERANCE
    retained = False
    reused = False
    approved_not_retained = False
    approval_passed = False
    heldout_mae = None
    failure = "search_space_insufficiency"
    stored_under = None
    if training_fit and best_program is not None and best_tree is not None:
        heldout_mae = evaluator.mean_absolute_error(best_program, held)
        costs["heldout_program_evaluations"] += 1
        costs["heldout_row_evaluations"] += len(held)
        approval = evaluator.approve(best_program, held)
        if approval is None:
            failure = "validation_failure"
        else:
            approval_passed = True
            allow_reuse = arm in {"exact_retrieval", "learned_abstraction"}
            existing = _tree_key(library, best_tree) if allow_reuse else None
            if existing is not None:
                library[capability] = best_tree
                retained = True
                reused = True
                stored_under = existing
                failure = "acquired"
            else:
                try:
                    system.registry.retain(capability, best_program, approval, evaluator)
                except BudgetError:
                    approved_not_retained = True
                    failure = "procedure_cap"
                else:
                    library[capability] = best_tree
                    retained = True
                    stored_under = capability
                    failure = "acquired"
    elif audit_fit:
        failure = "search_failure"
    elif stopped == "budget" and not examined:
        failure = "budget_exhaustion"
    retention_mae = None
    general_mae = None
    distribution_mae = None
    if retained and best_tree is not None:
        system.session_break()
        function = _procedure(best_tree, "stored").function
        retention_mae = _mae(function, held)
        general_mae = _mae(function, longer)
        distribution_mae = _mae(function, shifted)
        costs["heldout_program_evaluations"] += 1
        costs["generalization_program_evaluations"] += 1
        costs["distribution_program_evaluations"] += 1
        costs["heldout_row_evaluations"] += len(held)
        if retention_mae > HELD_OUT_TOLERANCE:
            raise RuntimeError("a retained procedure failed the session-break check")
    return _task_public(
        origin,
        failure,
        None if best_tree is None else best_tree.name(),
        None if best_tree is None else {"schema": best_tree.schema, "direction": best_tree.direction, "pivot": best_tree.pivot},
        examined,
        len(examined),
        stopped,
        costs,
        proposal,
        retained,
        reused,
        approved_not_retained,
        None if best_error is None else float(best_error),
        heldout_mae,
        retention_mae,
        general_mae,
        distribution_mae,
        approval_passed=approval_passed,
        stored_under=stored_under,
        candidates_emitted=len(pairs),
        episodes_added=len(train),
    )


def _task_public(
    origin: str,
    failure: str,
    name: str | None,
    tree: dict[str, Any] | None,
    examined: list[str],
    trials: int,
    stopped: str,
    costs: dict[str, int],
    proposal: dict[str, Any] | None,
    retained: bool,
    reused: bool,
    approved_not_retained: bool,
    training_mae: float | None,
    heldout_mae: float | None,
    retention_mae: float | None,
    general_mae: float | None,
    distribution_mae: float | None,
    *,
    approval_passed: bool = False,
    stored_under: str | None = None,
    candidates_emitted: int = 0,
    episodes_added: int = 0,
) -> dict[str, Any]:
    heldout_passed = bool(retained and heldout_mae is not None and heldout_mae <= HELD_OUT_TOLERANCE)
    retention_passed = bool(retained and retention_mae is not None and retention_mae <= HELD_OUT_TOLERANCE)
    acquired = failure == "acquired" and heldout_passed and retention_passed
    return {
        "origin": origin,
        "failure_class": failure,
        "acquired": acquired,
        "name": name if retained else None,
        "proposed_name": name,
        "tree": tree if retained else None,
        "examined": examined,
        "trials": trials,
        "stopped": stopped,
        "candidates_emitted": candidates_emitted,
        "episodes_added": episodes_added,
        "training_mae": training_mae,
        "heldout_mae": heldout_mae,
        "retention_mae": retention_mae,
        "generalization_mae": general_mae,
        "distribution_mae": distribution_mae,
        "approval_passed": approval_passed,
        "retained": retained,
        "reused_existing": reused,
        "approved_but_not_retained": approved_not_retained,
        "stored_under": stored_under,
        "heldout_passed": heldout_passed,
        "retention_passed": retention_passed,
        "generalization_passed": general_mae is not None and general_mae <= HELD_OUT_TOLERANCE,
        "distribution_passed": distribution_mae is not None and distribution_mae <= HELD_OUT_TOLERANCE,
        "generation": _public_proposal(proposal),
        "heldout_rows_read_by_proposer": 0 if proposal is None else proposal["heldout_rows_read"],
        **costs,
    }


def _shared_prefix(arm: Candidate, evaluator: Evaluator) -> dict[str, Any]:
    arm.fit_affine("affine_a", LINE_TRAIN)
    acquisition = _affine_mae(arm, LINE_HELD)
    arm.session_break()
    retention = _affine_mae(arm, LINE_HELD)
    transfer = _affine_mae(arm, LINE_TRANSFER)
    arm.fit_affine("affine_b", OTHER_TRAIN)
    interference = _affine_mae(arm, LINE_HELD)
    range_development = arm.develop("range", RANGE_TRAIN, RANGE_HELD, evaluator)
    range_error = _procedure_mae(arm, "range", RANGE_HELD)
    range_transfer = _procedure_mae(arm, "range", RANGE_TRANSFER)
    min_development = arm.develop("min", (Example(MIN_PROBE, 1.0),), (Example(MIN_PROBE, 1.0),), evaluator)
    min_prediction = arm.predict_procedure("min", MIN_PROBE)
    historical = arm.budget.snapshot()
    if int(range_development.get("trials", 0)) != 2:
        raise RuntimeError("historical range cost changed")
    if min_development.get("origin") != "found":
        raise RuntimeError("min was not retrieved from the initial registry")
    if historical["constructor_trials"] != 2:
        raise RuntimeError("historical constructor cost changed")
    arm.budget.constructor_trials = 0
    if arm.budget.constructor_trials != 0:
        raise RuntimeError("incremental trial counter was not reset")
    prefix = {
        "line_acquisition_passed": _passed(acquisition, AFFINE_TOLERANCE),
        "line_retention_passed": _passed(retention, AFFINE_TOLERANCE),
        "line_transfer_passed": _passed(transfer, AFFINE_TOLERANCE),
        "line_interference_passed": _passed(interference, AFFINE_TOLERANCE),
        "range_acquired": _passed(range_error, HELD_OUT_TOLERANCE),
        "range_transferred": _passed(range_transfer, HELD_OUT_TOLERANCE),
        "range_origin": range_development.get("origin"),
        "range_trials": int(range_development.get("trials", 0)),
        "min_origin": min_development.get("origin"),
        "min_retained": min_prediction is not None and abs(float(min_prediction) - 1.0) <= HELD_OUT_TOLERANCE,
        "historical_budget": historical,
        "historical_constructor_trials": int(historical["constructor_trials"]),
    }
    if not all(prefix[key] for key in ("line_acquisition_passed", "line_retention_passed", "line_transfer_passed", "line_interference_passed", "range_acquired", "min_retained")):
        raise RuntimeError("shared setup did not preserve the existing capabilities")
    return prefix


def _affine_mae(arm: Candidate, rows: tuple[Example, ...]) -> float | None:
    errors = []
    for row in rows:
        predicted = arm.predict_affine("affine_a", row.x)
        if predicted is None:
            return None
        errors.append(abs(float(predicted) - row.y))
    return float(sum(errors) / len(errors))


def _procedure_mae(arm: Candidate, capability: str, rows: tuple[Example, ...]) -> float | None:
    errors = []
    for row in rows:
        predicted = arm.predict_procedure(capability, row.x)
        if predicted is None:
            return None
        errors.append(abs(float(predicted) - row.y))
    return float(sum(errors) / len(errors))


def _passed(error: float | None, tolerance: float) -> bool:
    return error is not None and error <= tolerance


def _run_arm(arm_name: str, case: dict[str, Any], stream: int, replicate: int) -> dict[str, Any]:
    evaluator = Evaluator()
    system = Candidate()
    if system.self_approve:
        raise RuntimeError("E266 refuses self-approval")
    started = time.perf_counter_ns()
    cpu_started = time.process_time_ns()
    prefix = _shared_prefix(system, evaluator)
    library: dict[str, ThresholdTree] = {}
    task_results = {}
    abstraction = None
    abstraction_ns = 0
    for index, task_id in enumerate(TASKS):
        if index == len(SOURCE_TASKS):
            formed = time.perf_counter_ns()
            if arm_name == "learned_abstraction":
                abstraction = anti_unify(tuple(_unique_library(library)))
                if abstraction["later_labels_read"] != 0 or abstraction["heldout_rows_read"] != 0:
                    raise RuntimeError("abstraction construction read task labels")
            elif arm_name == "no_expansion":
                abstraction = None
            else:
                abstraction = None
            abstraction_ns = time.perf_counter_ns() - formed
        task = case["tasks"][index]
        if task["task_id"] != task_id:
            raise RuntimeError("task order changed")
        system.budget.constructor_trials = 0
        pairs, origin, proposal = _candidates_for(arm_name, task_id, task["train"], library, abstraction)
        ordered = _shuffle(stream, replicate, index, pairs)
        if len(ordered) > TRIALS_PER_TASK:
            raise RuntimeError("a task emitted more than four candidates")
        task_results[task_id] = _search_task(
            system,
            evaluator,
            arm=arm_name,
            capability=task_id,
            pairs=ordered,
            origin=origin,
            proposal=proposal,
            train=task["train"],
            held=task["heldout"],
            longer=task["generalization"],
            shifted=task["distribution"],
            library=library,
        )
        if task_results[task_id]["trials"] > TRIALS_PER_TASK:
            raise RuntimeError("a task spent more than four trials")
    interference_line = _affine_mae(system, LINE_HELD)
    interference_range = _procedure_mae(system, "range", RANGE_HELD)
    min_after = system.predict_procedure("min", MIN_PROBE)
    final_budget = system.budget.snapshot()
    incremental_trials = [task_results[task_id]["trials"] for task_id in TASKS]
    return {
        **prefix,
        "tasks": task_results,
        "abstraction": _public_abstraction(abstraction) if arm_name == "learned_abstraction" else None,
        "fallback_fresh": bool(
            arm_name == "learned_abstraction" and abstraction is not None and not abstraction["accepted"]
        ),
        "abstraction_formation_ns": abstraction_ns,
        "unique_programs": len(_unique_library(library)),
        "library_names": [tree.name() for tree in _unique_library(library)],
        "line_interference_after_tasks": _passed(interference_line, AFFINE_TOLERANCE),
        "range_after_tasks": _passed(interference_range, HELD_OUT_TOLERANCE),
        "min_after_tasks": min_after is not None and abs(float(min_after) - 1.0) <= HELD_OUT_TOLERANCE,
        "final_budget": final_budget,
        "incremental_trials_by_task": incremental_trials,
        "incremental_constructor_executions": int(sum(incremental_trials)),
        "source_trials": int(sum(task_results[task_id]["trials"] for task_id in SOURCE_TASKS)),
        "later_trials": int(sum(task_results[task_id]["trials"] for task_id in LATER_TASKS)),
        "later_acquired": int(sum(task_results[task_id]["acquired"] for task_id in LATER_TASKS)),
        "source_acquired": int(sum(task_results[task_id]["acquired"] for task_id in SOURCE_TASKS)),
        "wall_time_ns": time.perf_counter_ns() - started,
        "process_time_ns": time.process_time_ns() - cpu_started,
    }


def _assert_budget_constants() -> None:
    if (
        Budget.max_constructor_trials != TRIALS_PER_TASK
        or Budget.max_episodes != 64
        or Budget.max_procedures != 8
        or Budget.max_parameter_slots != 4
        or Budget.max_design_rows != 32
    ):
        raise RuntimeError("E266 refuses to run with an enlarged budget")


def _assert_boundaries() -> None:
    if "heldout" in inspect.signature(propose_fresh).parameters:
        raise RuntimeError("fresh generation must not accept held-out rows")
    if "heldout" in inspect.signature(anti_unify).parameters or "rows" in inspect.signature(anti_unify).parameters:
        raise RuntimeError("abstraction construction must not accept rows")
    forbidden = (
        "count_gt_0",
        "count_lt_0",
        "count_gt_025",
        "count_between",
        "sum_gt_025",
        "count_gt_0_repeat",
        "fold:gt0:inc:keep",
        0.25,
        0.3,
        0.1,
        -0.1,
        -0.05,
    )
    for function in (propose_fresh, _threshold_schema, _candidate_pivots, anti_unify, _instantiate):
        constants = function.__code__.co_consts
        if any(item in constants for item in forbidden):
            raise RuntimeError("proposal code contains a task name or a target threshold")


def _rows_payload(rows: tuple[Example, ...]) -> list[dict[str, object]]:
    return [{"x": list(row.x), "y": row.y} for row in rows]


def _task_payload(task: dict[str, Any]) -> dict[str, Any]:
    return {
        "task_id": task["task_id"],
        "role": task["role"],
        "identifiable": task["identifiable"],
        "redraws": task["redraws"],
        "draw_status": task["draw_status"],
        "train": _rows_payload(task["train"]),
        "heldout": _rows_payload(task["heldout"]),
        "generalization": _rows_payload(task["generalization"]),
        "distribution": _rows_payload(task["distribution"]),
    }


def _relation(left: dict[str, int], right: dict[str, int]) -> str:
    if left["later_acquired"] > right["later_acquired"]:
        return "more_successes"
    if left["later_acquired"] == right["later_acquired"] and left["later_trials"] < right["later_trials"]:
        return "fewer_trials"
    if left["later_acquired"] == right["later_acquired"] and left["later_trials"] == right["later_trials"]:
        return "tie"
    return "not_improved"


def _improved(relation: str) -> bool:
    return relation in {"more_successes", "fewer_trials"}


def _arm_totals(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    identifiable = [row for row in rows if row["identifiable"]]
    summary: dict[str, dict[str, Any]] = {}
    for arm in ARMS:
        task_counts = {}
        for task_id in TASKS:
            records = [row["arms"][arm]["tasks"][task_id] for row in identifiable]
            classes: dict[str, int] = {}
            for record in records:
                classes[record["failure_class"]] = classes.get(record["failure_class"], 0) + 1
            task_counts[task_id] = {
                "acquired": sum(record["acquired"] for record in records),
                "retention": sum(record["retention_passed"] for record in records),
                "generalization": sum(record["generalization_passed"] for record in records),
                "distribution": sum(record["distribution_passed"] for record in records),
                "trials": sum(record["trials"] for record in records),
                "reused_existing": sum(record["reused_existing"] for record in records),
                "approved_but_not_retained": sum(record["approved_but_not_retained"] for record in records),
                "failure_classes": classes,
            }
        summary[arm] = {
            "tasks": task_counts,
            "source_acquired": sum(row["arms"][arm]["source_acquired"] for row in identifiable),
            "later_acquired": sum(row["arms"][arm]["later_acquired"] for row in identifiable),
            "source_trials": sum(row["arms"][arm]["source_trials"] for row in identifiable),
            "later_trials": sum(row["arms"][arm]["later_trials"] for row in identifiable),
            "incremental_constructor_executions": sum(row["arms"][arm]["incremental_constructor_executions"] for row in identifiable),
            "range_after_tasks": sum(row["arms"][arm]["range_after_tasks"] for row in identifiable),
            "min_after_tasks": sum(row["arms"][arm]["min_after_tasks"] for row in identifiable),
            "line_interference_after_tasks": sum(row["arms"][arm]["line_interference_after_tasks"] for row in identifiable),
            "fallback_fresh": sum(row["arms"][arm]["fallback_fresh"] for row in identifiable),
            "abstractions_accepted": sum(
                row["arms"][arm]["abstraction"] is not None and row["arms"][arm]["abstraction"]["accepted"] for row in identifiable
            ),
            "mean_unique_programs": (
                float(sum(row["arms"][arm]["unique_programs"] for row in identifiable) / len(identifiable)) if identifiable else None
            ),
        }
    return summary


def _proposal_fit(train: tuple[Example, ...]) -> dict[str, bool]:
    proposal = propose_fresh(train)
    fits = [training_mean_absolute_error(program, train) <= HELD_OUT_TOLERANCE for program in proposal["programs"]]
    return {"any": any(fits), "unique": sum(fits) == 1}


def generation_preflight(stream: int = PREFLIGHT_STREAM, replicates: int = REPLICATES) -> dict[str, Any]:
    if stream in {OFFICIAL_STREAM, 264, 265}:
        raise RuntimeError("preflight must not use the official stream")
    _assert_budget_constants()
    _assert_boundaries()
    identifiable = 0
    worst = 0
    reasons: dict[str, int] = {}
    fits = {task_id: {"any": 0, "unique": 0, "identifiable_tasks": 0} for task_id in TASKS}
    for replicate in range(replicates):
        case = generate_replicate(stream, replicate)
        identifiable += int(case["identifiable"])
        for task in case["tasks"]:
            worst = max(worst, max(task["redraws"].values()))
            for status in task["draw_status"].values():
                if status is not None:
                    reasons[status] = reasons.get(status, 0) + 1
            if task["identifiable"]:
                observed = _proposal_fit(task["train"])
                fits[task["task_id"]]["identifiable_tasks"] += 1
                fits[task["task_id"]]["any"] += int(observed["any"])
                fits[task["task_id"]]["unique"] += int(observed["unique"])
    return {
        "stream": stream,
        "replicates": replicates,
        "identifiable": identifiable,
        "worst_redraws": worst,
        "unresolved_draw_reasons": reasons,
        "proposal_fits_on_identifiable_tasks": fits,
        "scored_result": False,
    }


def run_e266() -> dict[str, Any]:
    _assert_budget_constants()
    _assert_boundaries()
    started = time.perf_counter_ns()
    cpu_started = time.process_time_ns()
    replicates = []
    for replicate in range(REPLICATES):
        case = generate_replicate(OFFICIAL_STREAM, replicate, official=True)
        order = [ARMS[int(index)] for index in _rng(OFFICIAL_STREAM, replicate, 0, 9).permutation(len(ARMS))]
        arms = {name: _run_arm(name, case, OFFICIAL_STREAM, replicate) for name in order}
        historical = {name: arms[name]["historical_constructor_trials"] for name in ARMS}
        if len(set(historical.values())) != 1:
            raise RuntimeError("shared setup cost differed across arms")
        for task_id in SOURCE_TASKS:
            retained = [arms[name]["tasks"][task_id]["name"] for name in LEARNING_ARMS]
            trials = [arms[name]["tasks"][task_id]["trials"] for name in LEARNING_ARMS]
            if len(set(retained)) != 1 or len(set(trials)) != 1:
                raise RuntimeError("source acquisition diverged across learning arms")
        for name in ARMS:
            if arms[name]["incremental_constructor_executions"] > TRIALS_PER_TASK * len(TASKS):
                raise RuntimeError("incremental executions exceeded the declared task budget")
            budget = arms[name]["final_budget"]
            if budget["episodes"] > Budget.max_episodes or budget["procedures"] > Budget.max_procedures:
                raise RuntimeError("an arm exceeded a declared resource cap")
            if budget["slots"] > Budget.max_parameter_slots or budget["design_rows"] > Budget.max_design_rows:
                raise RuntimeError("an arm exceeded a declared resource cap")
        replicates.append(
            {
                "replicate": replicate,
                "identifiable": case["identifiable"],
                "arm_order": order,
                "tasks": [_task_payload(task) for task in case["tasks"]],
                "arms": arms,
            }
        )
    _assert_budget_constants()
    identifiable_rows = [row for row in replicates if row["identifiable"]]
    summary = _arm_totals(replicates)
    relation_to_fresh = _relation(summary["learned_abstraction"], summary["fresh_synthesis"])
    relation_to_retrieval = _relation(summary["learned_abstraction"], summary["exact_retrieval"])
    rss = None
    try:
        import psutil

        rss = int(psutil.Process().memory_info().rss)
    except ImportError:
        rss = None
    return {
        "experiment_id": "E266",
        "prototype": "architecture_alpha",
        "hypothesis": (
            "A one-step anti-unification of independently acquired source programs makes later "
            "capabilities cheaper or more reliable than fresh synthesis at the same per-task trial cap."
        ),
        "task_family": list(TASKS),
        "source_tasks": list(SOURCE_TASKS),
        "later_tasks": list(LATER_TASKS),
        "sum_task_note": (
            "The accumulation task is the sum of values strictly greater than 0.25. "
            "On this alphabet the sum of values greater than 0 matches the sum of values greater than -0.1, "
            "so a zero-threshold sum cannot be identified."
        ),
        "seed_stream": OFFICIAL_STREAM,
        "seed_rule": (
            "SeedSequence([266, replicate, task_index, purpose]). Purposes 1 train, 2 held-out, "
            "3 longer sequences, 4 shifted distribution, and 5 candidate order. "
            "The same candidate-order seed is used for every arm, so identical candidate lists "
            "are examined in the same order. Purpose 9 at task index 0 is the arm execution order."
        ),
        "replicates": REPLICATES,
        "max_redraws": MAX_REDRAWS,
        "main_alphabet": list(MAIN_ALPHABET),
        "distribution_alphabet": list(DIST_ALPHABET),
        "distribution_required_probes": list(DIST_REQUIRED),
        "distribution_probes_placed_before_fill": True,
        "training_split_requires_unique_proposal_fit": False,
        "constructor_trial_budget": Budget.max_constructor_trials,
        "trials_per_task": TRIALS_PER_TASK,
        "declared_maximum_incremental_executions": TRIALS_PER_TASK * len(TASKS),
        "trial_counter_reset_per_task": True,
        "historical_trials_excluded_from_task_cap": True,
        "budget_enlarged": False,
        "budget_constants": {
            "episodes": Budget.max_episodes,
            "parameter_slots": Budget.max_parameter_slots,
            "procedures": Budget.max_procedures,
            "design_rows": Budget.max_design_rows,
            "constructor_trials": Budget.max_constructor_trials,
        },
        "comparison_rule": (
            "On identifiable replicates, count retained held-out successes after the session break "
            "on the four later tasks, and sum the constructor trials on those tasks. "
            "Learned abstraction improves on a baseline when it has strictly more successes, "
            "or the same number of successes and strictly fewer later trials. A tie is a tie."
        ),
        "preregistered_expectation": PREREGISTERED_EXPECTATION,
        "heldout_visible_to_search": False,
        "heldout_visible_to_abstraction": False,
        "solution_selected_by_capability_name": False,
        "self_approval_used": False,
        "abstraction_installed": False,
        "dreamcoder_reference": "Ellis, Wong, Nye, et al., Phil. Trans. R. Soc. A 381:20220050, 2023. arXiv:2006.08381.",
        "dreamcoder_copied": False,
        "identifiable_replicates": len(identifiable_rows),
        "arm_counts": summary,
        "learned_abstraction_versus_fresh_synthesis": relation_to_fresh,
        "learned_abstraction_improves_on_fresh_synthesis": _improved(relation_to_fresh),
        "learned_abstraction_versus_exact_retrieval": relation_to_retrieval,
        "learned_abstraction_improves_on_exact_retrieval": _improved(relation_to_retrieval),
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "general_intelligence_claimed": False,
        "architecture_improvement_claimed": False,
        "biological_data_used": False,
        "biological_refit": False,
        "mechanism_interpretation_allowed": False,
        "architecture_decision_follows": False,
        "comparison_is_synthetic": True,
        "gpu_used": any(name in sys.modules for name in ("torch", "cupy", "tensorflow")),
        "gpu_measured": False,
        "gpu_note": "The prototype does not allocate GPU memory. gpu_used is true only if a GPU library was already imported.",
        "process_rss_bytes": rss,
        "process_rss_note": "Resident memory is the whole Python process, not an incremental model cost.",
        "wall_time_ns": time.perf_counter_ns() - started,
        "process_time_ns": time.process_time_ns() - cpu_started,
        "implementation_inventory": {
            "already_present": [
                "held-out evaluator approval",
                "procedure registry with an 8-procedure cap",
                "persistent affine parameters",
                "episodic rows",
                "session break",
                "range and min acquisition paths",
                "a four-trial constructor counter",
            ],
            "new_in_e266": [
                "six-task boundary family",
                "fresh threshold proposals ranked by distance to zero",
                "exact retrieval of retained trees",
                "one-step anti-unification",
                "a no-expansion arm",
                "a declared per-task reset of the four-trial counter",
            ],
            "not_installed": [
                "threshold grammar",
                "abstraction library",
                "recognition model",
                "fourth loop",
            ],
        },
        "evidence": {
            "implementation_verification": "established",
            "synthetic_mechanism_evidence": "not_established",
            "biological_correspondence": "not_established",
            "architectural_evidence": "not_established",
        },
        "replicates_detail": replicates,
    }
