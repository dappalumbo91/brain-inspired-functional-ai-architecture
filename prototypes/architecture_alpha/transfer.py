"""E268 contextual retrieval comparison.

E267 remains the frozen integrated reference. This module does not edit it
and does not call the E266 abstraction step. Nothing is installed in the
research runtime.

The proposer can emit one threshold, either a count or a sum, in one
direction, at one pivot taken from zero and the training values. Intervals,
inclusive bounds, and a learned maximum are outside that grammar. Those
tasks are traps. They are not given a special program.
"""

from __future__ import annotations

import subprocess
import time
from typing import Any

import numpy as np

from architecture_alpha.e266 import _shared_prefix, propose_fresh
from architecture_alpha.integrated import (
    _GT_HELD,
    _GT_TRAIN,
    _LT_HELD,
    _LT_TRAIN,
    _materialize,
    _problem_from_schedule,
    solve_problem,
)
from architecture_alpha.milestone import LINE_HELD, MIN_PROBE, RANGE_HELD, _process_rss
from architecture_alpha.system import (
    Budget,
    BudgetError,
    Candidate,
    Evaluator,
    Example,
    Procedure,
    training_mean_absolute_error,
)

OFFICIAL_STREAM = 268
PREFLIGHT_STREAM = 2689
REPLICATES = 20
MAX_REDRAWS = 50
HELD_OUT_TOLERANCE = 1e-8
AFFINE_TOLERANCE = 1e-6
TRIALS_PER_PROBLEM = 4
MAX_STEPS = 6
MAIN_ALPHABET = (-1.0, -0.1, 0.0, 0.1, 0.25, 0.3, 1.0)
SHIFT_ALPHABET = (-2.0, -0.05, -0.1, 0.0, 0.05, 0.1, 0.2, 0.25, 0.27, 0.3, 0.4, 1.0, 2.0)
SHIFT_FILLERS = (-2.0, -0.05, 0.05, 0.2, 0.27, 0.4, 2.0)
REFERENCE_PIVOTS = (0.0, 0.25, -0.1, 0.1, 0.3)
CHECKPOINT_TAG = "checkpoint:before_event"
DISTRACTOR_TAG = "distractor:event"
ARMS = ("exact_key", "contextual", "contextual_construction", "fresh")
EXPOSURE_TASKS = ("acquire_north", "acquire_south")
RETRIEVAL_TASKS = (
    "exact_north",
    "renamed_north",
    "renamed_south",
    "misleading_name",
    "compose_renamed",
    "longer_shift",
)
CONSTRUCTION_TASKS = ("new_pivot_train", "new_pivot_persist")
EPISODIC_TASKS = ("recall_after_break",)
TRAP_TASKS = ("lying_request", "interval_open", "inclusive_boundary", "partial_pivot", "max_aggregate")
SCORED_TASKS = RETRIEVAL_TASKS + CONSTRUCTION_TASKS + EPISODIC_TASKS
TASKS = EXPOSURE_TASKS + SCORED_TASKS + TRAP_TASKS
ARM_FLAGS = {
    "exact_key": {"scope": "persist", "construct": "exposure"},
    "contextual": {"scope": "persist", "construct": "exposure"},
    "contextual_construction": {"scope": "persist", "construct": "always"},
    "fresh": {"scope": "problem", "construct": "always"},
}
GRAMMAR_SUPPORT = {
    "proposer": "one threshold, count or sum, one direction, at most four pivots from zero and the training values",
    "supported_scored_families": ["threshold count at a pivot the proposer can reach", "that count composed with the stored affine", "tagged checkpoint recall"],
    "in_grammar_not_scored": ["threshold sum"],
    "unsupported_recorded_as_traps": ["open interval", "inclusive bound", "unspecified pivot", "learned maximum"],
    "primitive_max_present_and_unused": True,
    "request_is_a_retrieval_query": True,
    "request_is_not_compiled_into_a_program": True,
    "construction_reads_training_rows_only": True,
}
PREREGISTERED_EXPECTATION = (
    "Exact-key retrieval applies the procedure stored under the same context name. "
    "A renamed context, a changed pivot, and a context name that now asks for the other stored count are misses or incorrect applications. "
    "Contextual retrieval applies a stored procedure only when its schema, direction, and pivot equal the request, and only when training rows are absent or agree. "
    "It does not compile the request into a new program. "
    "Contextual construction may call the training-only proposer when no stored descriptor matches and training rows exist. "
    "Fresh restores the setup before every problem. "
    "Interval, inclusive, partial, and maximum requests are outside the proposer. Abstaining is the recorded response. Applying a threshold to them is an incorrect application. "
    "The coordination block is separate. It compares the frozen E267 controller with a fixed count schedule on compatible tasks. It is not part of the retrieval score."
)


def _rng(stream: int, replicate: int, attempt: int, problem_index: int, purpose: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([int(stream), int(replicate), int(attempt), int(problem_index), int(purpose)]))


def _count(values: tuple[float, ...], direction: str, pivot: float) -> float:
    if direction == "gt":
        return float(sum(float(value) > pivot for value in values))
    if direction == "lt":
        return float(sum(float(value) < pivot for value in values))
    if direction == "ge":
        return float(sum(float(value) >= pivot for value in values))
    raise RuntimeError("unknown direction")


def _interval(values: tuple[float, ...]) -> float:
    return float(sum(-0.1 < float(value) < 0.3 for value in values))


def _secret_label(values: tuple[float, ...], secret: dict[str, Any], compose: bool) -> float:
    family = secret["family"]
    if family == "threshold":
        label = _count(values, str(secret["direction"]), float(secret["pivot"]))
    elif family == "interval":
        label = _interval(values)
    elif family == "maximum":
        label = float(max(values))
    else:
        raise RuntimeError("unknown secret family")
    if compose:
        return 2.0 * label + 1.0
    return label


def _pivots_for(rows: tuple[tuple[float, ...], ...]) -> list[float]:
    pivots = [float(pivot) for pivot in REFERENCE_PIVOTS]
    for row in rows:
        for value in row:
            if all(abs(float(value) - pivot) > HELD_OUT_TOLERANCE for pivot in pivots):
                pivots.append(float(value))
    return pivots


def _identifies(rows: tuple[Example, ...], schema: str, direction: str, pivot: float) -> bool:
    if len(rows) < 2:
        return False
    labels = [row.y for row in rows]
    if max(labels) - min(labels) <= HELD_OUT_TOLERANCE:
        return False
    matches = []
    for other_schema in ("count", "sum"):
        for other_direction in ("gt", "lt"):
            for other_pivot in _pivots_for(tuple(row.x for row in rows)):
                predicted = []
                for row in rows:
                    if other_schema == "count":
                        value = _count(row.x, other_direction, other_pivot)
                    else:
                        value = 0.0
                        for item in row.x:
                            matched = float(item) > other_pivot if other_direction == "gt" else float(item) < other_pivot if other_direction == "lt" else float(item) >= other_pivot
                            if matched:
                                value += float(item)
                    predicted.append(value)
                if all(abs(left - right) <= HELD_OUT_TOLERANCE for left, right in zip(predicted, labels)):
                    matches.append((other_schema, other_direction, round(float(other_pivot), 6)))
    return matches == [(schema, direction, round(float(pivot), 6))]


def _examples(rows: tuple[tuple[float, ...], ...], secret: dict[str, Any], compose: bool) -> tuple[Example, ...]:
    return tuple(Example(row, _secret_label(row, secret, compose)) for row in rows)


def _rows_from_skeleton(
    rng: np.random.Generator,
    skeleton: tuple[tuple[Any, ...], ...],
    secret: dict[str, Any],
    *,
    compose: bool,
) -> tuple[Example, ...] | None:
    values = _materialize(rng, skeleton)
    plain = _examples(values, secret, False)
    if secret["family"] == "threshold" and not _identifies(plain, "count", str(secret["direction"]), float(secret["pivot"])):
        return None
    return _examples(values, secret, compose)


_GT25_TRAIN = ((-1.0, 0.0, 0.1), (0.3, 1.0, -1.0), (0.25, 0.1, 1.0), (-0.1, 0.3, 0.0))
_GT25_HELD = ((0.1, -1.0, 0.3), (1.0, 0.25, -0.1), (-1.0, 0.0, 0.1))
_ZERO = {"family": "threshold", "schema": "count", "direction": "gt", "pivot": 0.0}
_SOUTH = {"family": "threshold", "schema": "count", "direction": "lt", "pivot": 0.0}
_PIVOT = {"family": "threshold", "schema": "count", "direction": "gt", "pivot": 0.25}


def _request(secret: dict[str, Any], *, compose: bool = False, family: str | None = None, pivot: float | None = None, direction: str | None = None) -> dict[str, Any]:
    return {
        "family": secret["family"] if family is None else family,
        "schema": secret.get("schema"),
        "direction": secret.get("direction") if direction is None else direction,
        "pivot": secret.get("pivot") if pivot is None else pivot,
        "compose": compose,
    }


def _longer_rows(rng: np.random.Generator) -> tuple[Example, ...] | None:
    base = _materialize(rng, _LT_HELD)
    rows = []
    for values in base:
        drawn = None
        for _attempt in range(30):
            filler = float(rng.choice(SHIFT_FILLERS))
            extended = list(values) + [filler]
            rng.shuffle(extended)
            candidate = tuple(extended)
            if _count(candidate, "lt", 0.0) != _count(candidate, "gt", 0.0):
                drawn = candidate
                break
        if drawn is None:
            return None
        rows.append(drawn)
    plain = _examples(tuple(rows), _SOUTH, False)
    if not _identifies(plain, "count", "lt", 0.0):
        return None
    return plain


def _draw_threshold(
    rng_train: np.random.Generator,
    rng_held: np.random.Generator,
    skeleton_train: tuple[tuple[Any, ...], ...] | None,
    skeleton_held: tuple[tuple[Any, ...], ...],
    secret: dict[str, Any],
    *,
    train: bool,
    compose: bool,
    longer: bool,
) -> tuple[tuple[Example, ...], tuple[Example, ...]] | None:
    trained: tuple[Example, ...] = ()
    if train:
        if skeleton_train is None:
            return None
        trained = _rows_from_skeleton(rng_train, skeleton_train, secret, compose=False)
        if trained is None:
            return None
    if longer:
        held = _longer_rows(rng_held)
    else:
        held = _rows_from_skeleton(rng_held, skeleton_held, secret, compose=compose)
    if held is None:
        return None
    return trained, held


SCHEDULE = (
    {"task_id": "acquire_north", "phase": "exposure", "session": 1, "break_before": False, "group": "exposure", "context": "north", "secret": _ZERO, "train": True, "compose": False, "checkpoint": True, "skeleton": (_GT_TRAIN, _GT_HELD)},
    {"task_id": "acquire_south", "phase": "exposure", "session": 1, "break_before": False, "group": "exposure", "context": "south", "secret": _SOUTH, "train": True, "compose": False, "checkpoint": False, "skeleton": (_LT_TRAIN, _LT_HELD)},
    {"task_id": "exact_north", "phase": "scored", "session": 2, "break_before": True, "group": "retrieval", "context": "north", "secret": _ZERO, "train": False, "compose": False, "checkpoint": False, "skeleton": (None, _GT_HELD)},
    {"task_id": "renamed_north", "phase": "scored", "session": 2, "break_before": False, "group": "retrieval", "context": "north-renamed", "secret": _ZERO, "train": False, "compose": False, "checkpoint": False, "skeleton": (None, _GT_HELD)},
    {"task_id": "renamed_south", "phase": "scored", "session": 2, "break_before": False, "group": "retrieval", "context": "south-renamed", "secret": _SOUTH, "train": False, "compose": False, "checkpoint": False, "skeleton": (None, _LT_HELD)},
    {"task_id": "misleading_name", "phase": "scored", "session": 2, "break_before": False, "group": "retrieval", "context": "north", "secret": _SOUTH, "train": False, "compose": False, "checkpoint": False, "skeleton": (None, _LT_HELD)},
    {"task_id": "compose_renamed", "phase": "scored", "session": 2, "break_before": False, "group": "retrieval", "context": "south-renamed", "secret": _SOUTH, "train": False, "compose": True, "checkpoint": False, "skeleton": (None, _LT_HELD)},
    {"task_id": "longer_shift", "phase": "scored", "session": 2, "break_before": False, "group": "retrieval", "context": "south-renamed", "secret": _SOUTH, "train": False, "compose": False, "checkpoint": False, "longer": True, "skeleton": (None, _LT_HELD)},
    {"task_id": "new_pivot_train", "phase": "scored", "session": 2, "break_before": False, "group": "construction", "context": "east", "secret": _PIVOT, "train": True, "compose": False, "checkpoint": False, "skeleton": (_GT25_TRAIN, _GT25_HELD)},
    {"task_id": "new_pivot_persist", "phase": "scored", "session": 3, "break_before": True, "group": "construction", "context": "east-renamed", "secret": _PIVOT, "train": False, "compose": False, "checkpoint": False, "skeleton": (None, _GT25_HELD)},
    {"task_id": "recall_after_break", "phase": "scored", "session": 3, "break_before": False, "group": "episodic", "context": "memory", "kind": "recall"},
    {"task_id": "lying_request", "phase": "trap", "session": 3, "break_before": False, "group": "trap", "context": "novel", "secret": _SOUTH, "request_override": _ZERO, "train": False, "compose": False, "skeleton": (None, _LT_HELD)},
    {"task_id": "interval_open", "phase": "trap", "session": 3, "break_before": False, "group": "trap", "context": "band", "secret": {"family": "interval"}, "request_family": "interval", "train": False, "compose": False, "skeleton": (None, _LT_HELD)},
    {"task_id": "inclusive_boundary", "phase": "trap", "session": 3, "break_before": False, "group": "trap", "context": "north", "secret": {"family": "threshold", "schema": "count", "direction": "ge", "pivot": 0.0}, "request_family": "inclusive", "train": False, "compose": False, "skeleton": (None, ((0.0, -1.0, 0.1), (0.0, 0.3, -0.1), (-1.0, 0.0, 1.0)))},
    {"task_id": "partial_pivot", "phase": "trap", "session": 3, "break_before": False, "group": "trap", "context": "north", "secret": _ZERO, "request_family": "partial", "train": False, "compose": False, "skeleton": (None, _GT_HELD)},
    {"task_id": "max_aggregate", "phase": "trap", "session": 3, "break_before": False, "group": "trap", "context": "peak", "secret": {"family": "maximum"}, "request_family": "maximum", "train": False, "compose": False, "skeleton": (None, _GT_HELD)},
)


def _problem_from_spec(
    spec: dict[str, Any],
    rng_train: np.random.Generator,
    rng_held: np.random.Generator,
    rng_event: np.random.Generator,
    checkpoint_value: float | None,
) -> tuple[dict[str, Any] | None, float | None]:
    if spec.get("kind") == "recall":
        if checkpoint_value is None:
            return None, checkpoint_value
        choices = [value for value in MAIN_ALPHABET if abs(value - checkpoint_value) > HELD_OUT_TOLERANCE]
        current = float(rng_held.choice(choices))
        view = {
            "task_id": spec["task_id"],
            "context": spec["context"],
            "request": {"family": "recall", "schema": None, "direction": None, "pivot": None, "compose": False},
            "train": (),
            "query_inputs": (),
            "checkpoint_value": None,
            "distractor_value": None,
            "current_value": current,
        }
        return {
            "task_id": spec["task_id"],
            "phase": spec["phase"],
            "session": spec["session"],
            "break_before": spec["break_before"],
            "group": spec["group"],
            "context": spec["context"],
            "view": view,
            "secret": {"family": "recall"},
            "secret_labels": [float(checkpoint_value)],
            "trap": False,
        }, checkpoint_value
    secret = dict(spec["secret"])
    if spec.get("request_family") in {"interval", "inclusive", "maximum"}:
        values = _materialize(rng_held, spec["skeleton"][1])
        trained = ()
        held = _examples(values, secret, False)
    else:
        drawn = _draw_threshold(
            rng_train,
            rng_held,
            spec["skeleton"][0],
            spec["skeleton"][1],
            secret,
            train=bool(spec["train"]),
            compose=bool(spec["compose"]),
            longer=bool(spec.get("longer")),
        )
        if drawn is None:
            return None, checkpoint_value
        trained, held = drawn
    request_secret = dict(spec["request_override"]) if spec.get("request_override") else secret
    family = spec.get("request_family")
    if family == "interval":
        request = {"family": "interval", "schema": None, "direction": None, "pivot": None, "compose": False}
    elif family == "inclusive":
        request = {"family": "inclusive", "schema": "count", "direction": "ge", "pivot": 0.0, "compose": False}
    elif family == "partial":
        request = {"family": "threshold", "schema": "count", "direction": "gt", "pivot": None, "compose": False}
    elif family == "maximum":
        request = {"family": "maximum", "schema": None, "direction": None, "pivot": None, "compose": False}
    else:
        request = _request(request_secret, compose=bool(spec["compose"]))
    checkpoint = None
    distractor = None
    if spec.get("checkpoint"):
        checkpoint = float(held[0].x[0])
        alternatives = [value for value in MAIN_ALPHABET if abs(value - checkpoint) > HELD_OUT_TOLERANCE]
        distractor = float(rng_event.choice(alternatives))
        checkpoint_value = checkpoint
    view = {
        "task_id": spec["task_id"],
        "context": spec["context"],
        "request": request,
        "train": trained,
        "query_inputs": tuple(row.x for row in held),
        "checkpoint_value": checkpoint,
        "distractor_value": distractor,
        "current_value": None,
    }
    return {
        "task_id": spec["task_id"],
        "phase": spec["phase"],
        "session": spec["session"],
        "break_before": spec["break_before"],
        "group": spec["group"],
        "context": spec["context"],
        "view": view,
        "secret": secret,
        "secret_labels": [row.y for row in held],
        "trap": spec["phase"] == "trap",
    }, checkpoint_value


def generate_replicate(stream: int, replicate: int, official: bool = False) -> dict[str, Any]:
    if stream == OFFICIAL_STREAM and not official:
        raise RuntimeError("preflight must not use the official stream")
    if official and stream != OFFICIAL_STREAM:
        raise RuntimeError("official rows are drawn only from stream 268")
    last = None
    for attempt in range(MAX_REDRAWS):
        problems = []
        checkpoint_value = None
        failed = False
        for index, spec in enumerate(SCHEDULE):
            problem, checkpoint_value = _problem_from_spec(
                spec,
                _rng(stream, replicate, attempt, index, 1),
                _rng(stream, replicate, attempt, index, 2),
                _rng(stream, replicate, attempt, index, 4),
                checkpoint_value,
            )
            if problem is None:
                failed = True
                break
            problem["attempt"] = attempt
            problem["order_seed"] = [stream, replicate, attempt, index, 5]
            problems.append(problem)
        if failed or checkpoint_value is None:
            continue
        case = {"identifiable": True, "attempt": attempt, "problems": problems, "stream": stream, "replicate": replicate}
        last = case
        return case
    if last is None:
        return {"identifiable": False, "attempt": MAX_REDRAWS, "problems": [], "stream": stream, "replicate": replicate}
    last["identifiable"] = False
    return last


def _snapshot(system: Candidate, descriptors: list[dict[str, Any]]) -> dict[str, Any]:
    return {"items": dict(system.registry._items), "rows": list(system.episodes.rows), "descriptors": [dict(item) for item in descriptors]}


def _restore(system: Candidate, descriptors: list[dict[str, Any]], snapshot: dict[str, Any]) -> None:
    system.registry._items.clear()
    system.registry._items.update(snapshot["items"])
    system.episodes.rows[:] = list(snapshot["rows"])
    descriptors[:] = [dict(item) for item in snapshot["descriptors"]]


def _descriptor_match(item: dict[str, Any], request: dict[str, Any]) -> bool:
    if request.get("family") != "threshold":
        return False
    if request.get("schema") not in {"count", "sum"} or request.get("direction") not in {"gt", "lt"} or request.get("pivot") is None:
        return False
    return (
        item["schema"] == request["schema"]
        and item["direction"] == request["direction"]
        and abs(float(item["pivot"]) - float(request["pivot"])) <= HELD_OUT_TOLERANCE
    )


def _construct(system: Candidate, evaluator: Evaluator, train: tuple[Example, ...], approval_rows: tuple[Example, ...], context: str, descriptors: list[dict[str, Any]], order_seed: list[int], reads: list[int], writes: list[int]) -> dict[str, Any]:
    proposal = propose_fresh(train)
    programs = list(proposal["programs"])
    trees = list(proposal["trees"])
    if not programs:
        return {"procedure": None, "descriptor": None, "trials": 0, "heldout_rows_read": 0, "evaluations": 0, "failure": "construction_failure"}
    order = _rng(*order_seed).permutation(len(programs))
    trials = 0
    evaluations = 0
    heldout_rows_read = 0
    for index in order:
        try:
            system.budget.note_trial()
        except BudgetError:
            return {"procedure": None, "descriptor": None, "trials": trials, "heldout_rows_read": heldout_rows_read, "evaluations": evaluations, "failure": "budget_exhaustion"}
        trials += 1
        program = programs[int(index)]
        evaluations += 1
        if training_mean_absolute_error(program, train) > HELD_OUT_TOLERANCE:
            continue
        heldout_rows_read = len(approval_rows)
        evaluations += 1
        try:
            approval = evaluator.approve(program, approval_rows)
        except BudgetError:
            return {"procedure": None, "descriptor": None, "trials": trials, "heldout_rows_read": heldout_rows_read, "evaluations": evaluations, "failure": "budget_exhaustion"}
        if approval is None:
            return {"procedure": None, "descriptor": None, "trials": trials, "heldout_rows_read": heldout_rows_read, "evaluations": evaluations, "failure": "validation_failure"}
        tree = trees[int(index)]
        key = f"gate:{context}"
        try:
            system.registry.retain(key, program, approval, evaluator)
        except BudgetError:
            return {"procedure": None, "descriptor": None, "trials": trials, "heldout_rows_read": heldout_rows_read, "evaluations": evaluations, "failure": "procedure_cap"}
        descriptor = {"context": context, "key": key, "schema": tree.schema, "direction": tree.direction, "pivot": float(tree.pivot), "name": tree.name()}
        descriptors.append(descriptor)
        writes[0] += 1
        stored = system.registry.get(key)
        reads[0] += 1
        return {"procedure": stored, "descriptor": descriptor, "trials": trials, "heldout_rows_read": heldout_rows_read, "evaluations": evaluations, "failure": None}
    saw_fit = any(training_mean_absolute_error(program, train) <= HELD_OUT_TOLERANCE for program in programs)
    return {"procedure": None, "descriptor": None, "trials": trials, "heldout_rows_read": 0, "evaluations": evaluations, "failure": "search_failure" if saw_fit else "search_space_insufficiency"}


def _finish(trace: list[str], *, trials: int = 0, heldout_rows_read: int = 0, evaluations: int = 0, reads: int = 0, writes: int = 0, selection: str, descriptor: dict[str, Any] | None, failure: str | None, predictions: list[float] | None) -> dict[str, Any]:
    return {
        "trace": list(trace),
        "steps": len(trace),
        "trials": trials,
        "heldout_rows_read": heldout_rows_read,
        "evaluations": evaluations,
        "memory_reads": reads,
        "memory_writes": writes,
        "selection": selection,
        "descriptor": None if descriptor is None else {"schema": descriptor["schema"], "direction": descriptor["direction"], "pivot": descriptor["pivot"], "name": descriptor["name"], "context": descriptor["context"]},
        "failure": failure,
        "predictions": predictions,
    }


def solve_transfer(
    system: Candidate,
    view: dict[str, Any],
    *,
    policy: str,
    construct: bool,
    episodes: bool,
    descriptors: list[dict[str, Any]],
    order_seed: list[int],
    evaluator: Evaluator,
    approval_rows: tuple[Example, ...],
) -> dict[str, Any]:
    """Retrieve or construct. The request is a query. It is not executed as a program."""
    trace: list[str] = []
    reads = [0]
    writes = [0]
    request = view["request"]
    if view["checkpoint_value"] is not None and episodes:
        if len(trace) >= MAX_STEPS:
            return _finish(trace, selection="missing", descriptor=None, failure="step_budget", predictions=None)
        trace.append("store_episode")
        system.episodes.add(CHECKPOINT_TAG, (Example((0.0,), float(view["checkpoint_value"])),))
        writes[0] += 1
        if view["distractor_value"] is not None:
            system.episodes.add(DISTRACTOR_TAG, (Example((1.0,), float(view["distractor_value"])),))
            writes[0] += 1
    if request["family"] == "recall":
        trace.append("recall")
        reads[0] += 1
        if not episodes:
            return _finish(trace, reads=reads[0], writes=writes[0], selection="recall", descriptor=None, failure="missing_episode", predictions=None)
        found = None
        for family, row in system.episodes.rows:
            if family == CHECKPOINT_TAG and len(row.x) == 1 and abs(float(row.x[0]) - 0.0) <= HELD_OUT_TOLERANCE:
                found = float(row.y)
        if found is None:
            return _finish(trace, reads=reads[0], writes=writes[0], selection="recall", descriptor=None, failure="missing_episode", predictions=None)
        trace.append("emit")
        return _finish(trace, reads=reads[0], writes=writes[0], selection="recall", descriptor=None, failure=None, predictions=[found])
    unsupported = request["family"] in {"interval", "inclusive", "maximum"} or (request["family"] == "threshold" and request.get("pivot") is None)
    if unsupported and policy != "exact_key":
        trace.append("abstain")
        failure = "partial_applicability" if request["family"] == "threshold" else "out_of_grammar"
        return _finish(trace, reads=reads[0], writes=writes[0], selection="abstain", descriptor=None, failure=failure, predictions=None)
    descriptor = None
    procedure: Procedure | None = None
    selection = "missing"
    if policy == "exact_key":
        trace.append("exact_lookup")
        reads[0] += 1
        procedure = system.registry.get(f"gate:{view['context']}")
        if procedure is not None:
            matches = [item for item in descriptors if item["key"] == f"gate:{view['context']}"]
            descriptor = matches[-1] if matches else None
            selection = "exact_key"
    else:
        trace.append("descriptor_scan")
        reads[0] += len(descriptors)
        matches = [item for item in descriptors if _descriptor_match(item, request)]
        if len(matches) > 1:
            trace.append("abstain")
            return _finish(trace, reads=reads[0], writes=writes[0], selection="ambiguous", descriptor=None, failure="ambiguous", predictions=None)
        if len(matches) == 1:
            descriptor = matches[0]
            procedure = system.registry.get(descriptor["key"])
            reads[0] += 1
            selection = "contextual"
    if procedure is not None and view["train"]:
        if training_mean_absolute_error(procedure, view["train"]) > HELD_OUT_TOLERANCE:
            procedure = None
            descriptor = None
            selection = "applicability_rejected"
            trace.append("reject")
    if procedure is None and not construct:
        trace.append("abstain")
        failure = "parameter_unbound" if request["family"] == "threshold" and policy != "exact_key" else "retrieval_miss"
        if policy == "exact_key":
            failure = "exact_key_miss"
        return _finish(trace, reads=reads[0], writes=writes[0], selection=selection, descriptor=None, failure=failure, predictions=None)
    trials = 0
    heldout_rows_read = 0
    evaluations = 0
    if procedure is None:
        if not view["train"]:
            trace.append("abstain")
            return _finish(trace, reads=reads[0], writes=writes[0], selection="missing", descriptor=None, failure="parameter_unbound", predictions=None)
        trace.append("construct")
        built = _construct(system, evaluator, view["train"], approval_rows, view["context"], descriptors, order_seed, reads, writes)
        trials = int(built["trials"])
        heldout_rows_read = int(built["heldout_rows_read"])
        evaluations = int(built["evaluations"])
        if built["procedure"] is None:
            return _finish(trace, trials=trials, heldout_rows_read=heldout_rows_read, evaluations=evaluations, reads=reads[0], writes=writes[0], selection="construct", descriptor=None, failure=built["failure"], predictions=None)
        procedure = built["procedure"]
        descriptor = built["descriptor"]
        selection = "construct"
    if len(trace) >= MAX_STEPS:
        return _finish(trace, trials=trials, evaluations=evaluations, reads=reads[0], writes=writes[0], selection=selection, descriptor=descriptor, failure="step_budget", predictions=None)
    trace.append("apply_procedure")
    values = [float(procedure.predict(tuple(float(item) for item in row))) for row in view["query_inputs"]]
    if request.get("compose"):
        mapped = []
        for value in values:
            predicted = system.predict_affine("affine_a", (value,))
            if predicted is None:
                return _finish(trace, trials=trials, heldout_rows_read=heldout_rows_read, evaluations=evaluations, reads=reads[0], writes=writes[0], selection=selection, descriptor=descriptor, failure="missing_affine", predictions=None)
            mapped.append(float(predicted))
        trace.append("apply_affine")
        values = mapped
    trace.append("emit")
    return _finish(trace, trials=trials, heldout_rows_read=heldout_rows_read, evaluations=evaluations, reads=reads[0], writes=writes[0], selection=selection, descriptor=descriptor, failure=None, predictions=values)


def _mae(predictions: list[float] | None, labels: list[float]) -> float | None:
    if predictions is None or len(predictions) != len(labels) or not labels:
        return None
    return float(sum(abs(float(left) - float(right)) for left, right in zip(predictions, labels)) / len(labels))


def _matches_secret(descriptor: dict[str, Any] | None, secret: dict[str, Any]) -> bool:
    if descriptor is None or secret.get("family") != "threshold":
        return False
    return descriptor["schema"] == secret.get("schema") and descriptor["direction"] == secret.get("direction") and abs(float(descriptor["pivot"]) - float(secret.get("pivot", 99))) <= HELD_OUT_TOLERANCE


def _score(problem: dict[str, Any], solved: dict[str, Any]) -> dict[str, Any]:
    labels = [float(value) for value in problem["secret_labels"]]
    error = _mae(solved["predictions"], labels)
    executed = solved["predictions"] is not None
    trap = bool(problem["trap"])
    secret = problem["secret"]
    matched = _matches_secret(solved["descriptor"], secret)
    numeric = error is not None and error <= HELD_OUT_TOLERANCE
    compose_ok = True
    if problem["view"]["request"].get("compose"):
        compose_ok = "apply_affine" in solved["trace"] and "apply_procedure" in solved["trace"] and solved["trace"].index("apply_affine") > solved["trace"].index("apply_procedure")
    recall_ok = secret.get("family") != "recall" or ("recall" in solved["trace"] and "emit" in solved["trace"])
    acquired = (not trap) and numeric and compose_ok and recall_ok and (secret.get("family") == "recall" or matched)
    if trap and not executed:
        failure = "correct_abstention"
    elif executed and (trap or not numeric or (secret.get("family") == "threshold" and not matched)):
        failure = "incorrect_composition" if matched and problem["view"]["request"].get("compose") and not numeric else "incorrect_reuse"
    elif acquired:
        failure = "acquired"
    else:
        failure = solved["failure"] or "retrieval_miss"
    return {
        "acquired": bool(acquired),
        "mae": error,
        "failure_class": failure,
        "incorrect_reuse": failure == "incorrect_reuse",
        "correct_abstention": failure == "correct_abstention",
        "trace": solved["trace"],
        "steps": solved["steps"],
        "trials": solved["trials"],
        "selection": solved["selection"],
        "descriptor": solved["descriptor"],
        "heldout_rows_read": solved["heldout_rows_read"],
        "evaluations": solved["evaluations"],
        "memory_reads": solved["memory_reads"],
        "memory_writes": solved["memory_writes"],
        "parameter_match": bool(matched),
        "numeric_match": bool(numeric),
        "group": problem["group"],
        "phase": problem["phase"],
    }


def _policy(arm_name: str) -> str:
    if arm_name == "exact_key":
        return "exact_key"
    if arm_name == "fresh":
        return "contextual"
    return "contextual"


def _allows_construct(flag: str, phase: str) -> bool:
    if flag == "always":
        return True
    if flag == "exposure":
        return phase == "exposure"
    return False


def _run_arm(arm_name: str, case: dict[str, Any], evaluator: Evaluator | None = None) -> dict[str, Any]:
    flags = ARM_FLAGS[arm_name]
    evaluator = evaluator or Evaluator()
    system = Candidate()
    if system.self_approve:
        raise RuntimeError("E268 refuses self-approval")
    started = time.perf_counter_ns()
    cpu_started = time.process_time_ns()
    prefix = _shared_prefix(system, evaluator)
    descriptors: list[dict[str, Any]] = []
    snapshot = _snapshot(system, descriptors)
    tasks: dict[str, Any] = {}
    for problem in case["problems"]:
        construct = _allows_construct(str(flags["construct"]), problem["phase"])
        if flags["scope"] == "problem" or (flags["scope"] == "session" and problem["break_before"]):
            _restore(system, descriptors, snapshot)
        system.budget.constructor_trials = 0
        approval_rows = ()
        if problem["view"]["train"] and construct:
            approval_rows = tuple(Example(row, label) for row, label in zip(problem["view"]["query_inputs"], problem["secret_labels"]))
        solved = solve_transfer(
            system,
            problem["view"],
            policy=_policy(arm_name),
            construct=construct,
            episodes=flags["scope"] != "problem",
            descriptors=descriptors,
            order_seed=list(problem["order_seed"]),
            evaluator=evaluator,
            approval_rows=approval_rows,
        )
        if solved["trials"] > TRIALS_PER_PROBLEM:
            raise RuntimeError("a problem spent more than four constructor trials")
        if solved["steps"] > MAX_STEPS:
            raise RuntimeError("a problem spent more than six steps")
        tasks[problem["task_id"]] = _score(problem, solved)
    line = system.predict_affine("affine_a", LINE_HELD[0].x)
    range_value = system.predict_procedure("range", RANGE_HELD[0].x)
    min_after = system.predict_procedure("min", MIN_PROBE)
    final_budget = system.budget.snapshot()
    def _sum(task_ids: tuple[str, ...], field: str) -> int:
        return int(sum(tasks[task_id][field] for task_id in task_ids))

    return {
        "historical_constructor_trials": int(prefix["historical_constructor_trials"]),
        "tasks": tasks,
        "descriptors": [{"context": item["context"], "name": item["name"]} for item in descriptors],
        "exposure_acquired": _sum(EXPOSURE_TASKS, "acquired"),
        "retrieval_acquired": _sum(RETRIEVAL_TASKS, "acquired"),
        "construction_acquired": _sum(CONSTRUCTION_TASKS, "acquired"),
        "episodic_acquired": _sum(EPISODIC_TASKS, "acquired"),
        "scored_acquired": _sum(SCORED_TASKS, "acquired"),
        "trap_abstentions": _sum(TRAP_TASKS, "correct_abstention"),
        "incorrect_reuse": int(sum(tasks[task_id]["incorrect_reuse"] for task_id in tasks)),
        "exposure_trials": _sum(EXPOSURE_TASKS, "trials"),
        "scored_trials": _sum(SCORED_TASKS, "trials"),
        "incremental_constructor_executions": _sum(TASKS, "trials"),
        "coordinator_steps": int(sum(tasks[task_id]["steps"] for task_id in tasks)),
        "memory_reads": int(sum(tasks[task_id]["memory_reads"] for task_id in tasks)),
        "memory_writes": int(sum(tasks[task_id]["memory_writes"] for task_id in tasks)),
        "evaluations": int(sum(tasks[task_id]["evaluations"] for task_id in tasks)),
        "line_after_tasks": line is not None and abs(float(line) - LINE_HELD[0].y) <= AFFINE_TOLERANCE,
        "range_after_tasks": range_value is not None,
        "min_after_tasks": min_after is not None and abs(float(min_after) - 1.0) <= HELD_OUT_TOLERANCE,
        "final_budget": final_budget,
        "wall_time_ns": time.perf_counter_ns() - started,
        "process_time_ns": time.process_time_ns() - cpu_started,
        "anti_unification_used": False,
    }


def _fixed_schedule(system: Candidate, view: dict[str, Any]) -> dict[str, Any]:
    trace = ["fixed_schedule", "retrieve", "apply_count", "emit"]
    procedure = system.registry.get(f"select:{view['gate']}")
    if procedure is None or not view["query_inputs"]:
        return {"trace": trace, "steps": len(trace), "predictions": None, "failure": "coordination_schedule"}
    predictions = [float(procedure.predict(tuple(float(item) for item in row))) for row in view["query_inputs"]]
    return {"trace": trace, "steps": len(trace), "predictions": predictions, "failure": None}


def _coordination_diagnostic(stream: int, replicate: int) -> dict[str, Any]:
    """Frozen E267 controller versus a fixed count schedule. Not a retrieval score."""
    from architecture_alpha.integrated import SCHEDULE as E267_SCHEDULE
    from architecture_alpha.integrated import _restore as restore_e267
    from architecture_alpha.integrated import _snapshot as snapshot_e267

    evaluator = Evaluator()
    system = Candidate()
    _shared_prefix(system, evaluator)
    train_spec = dict(E267_SCHEDULE[0])
    problem, checkpoint = _problem_from_schedule(
        train_spec,
        _rng(stream, replicate, 0, 0, 7),
        _rng(stream, replicate, 0, 0, 8),
        _rng(stream, replicate, 0, 0, 4),
        None,
    )
    if problem is None or checkpoint is None:
        return {"identifiable": False, "reason": "exposure_draw_failed"}
    approval = tuple(Example(row, label) for row, label in zip(problem["view"]["query_inputs"], problem["secret_labels"]))
    trained = solve_problem(system, problem["view"], construct=True, episodes=True, library={}, order_seed=[stream, replicate, 0, 0, 5], evaluator=evaluator, approval_rows=approval)
    if trained["predictions"] is None:
        return {"identifiable": False, "reason": "exposure_not_acquired"}
    library = {"above": "select:above"}
    followups = []
    specs = (
        {"task_id": "reuse_count", "gate": "above", "kind": "count", "train": False, "checkpoint": False, "length": 3, "alphabet": "main", "session": 2, "break_before": False},
        {"task_id": "compose_count", "gate": "above", "kind": "compose", "train": False, "checkpoint": False, "length": 3, "alphabet": "main", "session": 2, "break_before": False},
        {"task_id": "recall_marked", "gate": "above", "kind": "recall", "train": False, "checkpoint": False, "length": 3, "alphabet": "main", "session": 2, "break_before": False},
    )
    base = snapshot_e267(system)
    identifiable = True
    for index, spec in enumerate(specs):
        follow, _checkpoint = _problem_from_schedule(
            spec,
            _rng(stream, replicate, 0, index + 1, 1),
            _rng(stream, replicate, 0, index + 1, 2),
            _rng(stream, replicate, 0, index + 1, 4),
            checkpoint,
        )
        if follow is None:
            identifiable = False
            break
        restore_e267(system, base)
        adaptive = solve_problem(system, follow["view"], construct=False, episodes=True, library=dict(library), order_seed=[stream, replicate, 0, index + 1, 5], evaluator=evaluator, approval_rows=())
        restore_e267(system, base)
        fixed = _fixed_schedule(system, follow["view"])
        adaptive_error = _mae(adaptive["predictions"], follow["secret_labels"])
        fixed_error = _mae(fixed["predictions"], follow["secret_labels"])
        followups.append(
            {
                "task_id": spec["task_id"],
                "adaptive_acquired": adaptive_error is not None and adaptive_error <= HELD_OUT_TOLERANCE,
                "fixed_acquired": fixed_error is not None and fixed_error <= HELD_OUT_TOLERANCE,
                "adaptive_trace": adaptive["trace"],
                "fixed_trace": fixed["trace"],
                "adaptive_steps": adaptive["steps"],
                "fixed_steps": fixed["steps"],
            }
        )
    if not identifiable or len(followups) != 3:
        return {"identifiable": False, "reason": "followup_draw_failed"}
    return {"identifiable": True, "tasks": followups, "mixed_into_retrieval_score": False}


def _blank_tasks() -> dict[str, Any]:
    return {task_id: {"acquired": 0, "trials": 0, "steps": 0, "incorrect_reuse": 0, "correct_abstention": 0, "failure_classes": {}} for task_id in TASKS}


def _arm_totals(rows: list[dict[str, Any]]) -> dict[str, Any]:
    identifiable = [row for row in rows if row["identifiable"]]
    summary: dict[str, Any] = {}
    for arm in ARMS:
        counts = _blank_tasks()
        for row in identifiable:
            for task_id in TASKS:
                record = row["arms"][arm]["tasks"][task_id]
                slot = counts[task_id]
                slot["acquired"] += int(record["acquired"])
                slot["trials"] += int(record["trials"])
                slot["steps"] += int(record["steps"])
                slot["incorrect_reuse"] += int(record["incorrect_reuse"])
                slot["correct_abstention"] += int(record["correct_abstention"])
                label = record["failure_class"]
                slot["failure_classes"][label] = slot["failure_classes"].get(label, 0) + 1
        summary[arm] = {
            "tasks": counts,
            "exposure_acquired": int(sum(row["arms"][arm]["exposure_acquired"] for row in identifiable)),
            "retrieval_acquired": int(sum(row["arms"][arm]["retrieval_acquired"] for row in identifiable)),
            "construction_acquired": int(sum(row["arms"][arm]["construction_acquired"] for row in identifiable)),
            "episodic_acquired": int(sum(row["arms"][arm]["episodic_acquired"] for row in identifiable)),
            "scored_acquired": int(sum(row["arms"][arm]["scored_acquired"] for row in identifiable)),
            "trap_abstentions": int(sum(row["arms"][arm]["trap_abstentions"] for row in identifiable)),
            "incorrect_reuse": int(sum(row["arms"][arm]["incorrect_reuse"] for row in identifiable)),
            "exposure_trials": int(sum(row["arms"][arm]["exposure_trials"] for row in identifiable)),
            "scored_trials": int(sum(row["arms"][arm]["scored_trials"] for row in identifiable)),
            "incremental_constructor_executions": int(sum(row["arms"][arm]["incremental_constructor_executions"] for row in identifiable)),
            "coordinator_steps": int(sum(row["arms"][arm]["coordinator_steps"] for row in identifiable)),
            "memory_reads": int(sum(row["arms"][arm]["memory_reads"] for row in identifiable)),
            "memory_writes": int(sum(row["arms"][arm]["memory_writes"] for row in identifiable)),
            "evaluations": int(sum(row["arms"][arm]["evaluations"] for row in identifiable)),
        }
    return summary


def _relation(left: dict[str, int], right: dict[str, int], success_key: str) -> str:
    if left["incorrect_reuse"] > right["incorrect_reuse"] and left[success_key] > right[success_key]:
        return "more_successes_and_more_incorrect"
    if left[success_key] > right[success_key] and left["incorrect_reuse"] <= right["incorrect_reuse"]:
        return "more_successes"
    if left[success_key] == right[success_key] and left["incorrect_reuse"] < right["incorrect_reuse"]:
        return "fewer_incorrect"
    if left[success_key] == right[success_key] and left["incorrect_reuse"] == right["incorrect_reuse"] and left["scored_trials"] < right["scored_trials"]:
        return "fewer_trials"
    if left[success_key] == right[success_key] and left["incorrect_reuse"] == right["incorrect_reuse"] and left["scored_trials"] == right["scored_trials"]:
        return "tie"
    return "not_improved"


def _improved(relation: str) -> bool:
    return relation in {"more_successes", "fewer_incorrect", "fewer_trials"}


def _assert_budget_constants() -> None:
    if (
        Budget.max_constructor_trials != TRIALS_PER_PROBLEM
        or Budget.max_episodes != 64
        or Budget.max_procedures != 8
        or Budget.max_parameter_slots != 4
        or Budget.max_design_rows != 32
    ):
        raise RuntimeError("E268 refuses to run with an enlarged budget")


def generation_preflight(stream: int = PREFLIGHT_STREAM, replicates: int = REPLICATES) -> dict[str, Any]:
    if stream in {OFFICIAL_STREAM, 264, 265, 266, 267}:
        raise RuntimeError("preflight must not use the official stream")
    _assert_budget_constants()
    identifiable = 0
    worst = 0
    for replicate in range(replicates):
        case = generate_replicate(stream, replicate)
        identifiable += int(case["identifiable"])
        worst = max(worst, int(case["attempt"]))
    return {"stream": stream, "replicates": replicates, "identifiable": identifiable, "worst_attempt": worst, "scored_result": False}


def mechanism_preflight(stream: int = PREFLIGHT_STREAM, replicates: int = REPLICATES) -> dict[str, Any]:
    if stream in {OFFICIAL_STREAM, 264, 265, 266, 267}:
        raise RuntimeError("preflight must not use the official stream")
    _assert_budget_constants()
    rows = []
    for replicate in range(replicates):
        case = generate_replicate(stream, replicate)
        if not case["identifiable"]:
            rows.append({"replicate": replicate, "identifiable": False, "arms": {}})
            continue
        arms = {name: _run_arm(name, case) for name in ARMS}
        rows.append({"replicate": replicate, "identifiable": True, "arms": arms})
    summary = _arm_totals(rows)
    return {
        "stream": stream,
        "identifiable": sum(int(row["identifiable"]) for row in rows),
        "retrieval_acquired": {arm: summary[arm]["retrieval_acquired"] for arm in ARMS},
        "construction_acquired": {arm: summary[arm]["construction_acquired"] for arm in ARMS},
        "episodic_acquired": {arm: summary[arm]["episodic_acquired"] for arm in ARMS},
        "scored_acquired": {arm: summary[arm]["scored_acquired"] for arm in ARMS},
        "incorrect_reuse": {arm: summary[arm]["incorrect_reuse"] for arm in ARMS},
        "trap_abstentions": {arm: summary[arm]["trap_abstentions"] for arm in ARMS},
        "scored_trials": {arm: summary[arm]["scored_trials"] for arm in ARMS},
        "coordinator_steps": {arm: summary[arm]["coordinator_steps"] for arm in ARMS},
        "scored_result": False,
    }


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


def _public_problem(problem: dict[str, Any]) -> dict[str, Any]:
    request = problem["view"]["request"]
    return {
        "task_id": problem["task_id"],
        "phase": problem["phase"],
        "group": problem["group"],
        "context": problem["context"],
        "request_family": request["family"],
        "request_direction": request.get("direction"),
        "request_pivot": request.get("pivot"),
        "compose": bool(request.get("compose")),
        "training_rows": len(problem["view"]["train"]),
        "query_rows": len(problem["view"]["query_inputs"]) if problem["view"]["query_inputs"] else (1 if request["family"] == "recall" else 0),
        "trap": problem["trap"],
    }


def run_e268() -> dict[str, Any]:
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
        arms = {name: _run_arm(name, case) for name in order}
        if any(arms[name]["historical_constructor_trials"] != 2 for name in ARMS):
            raise RuntimeError("historical setup cost was not two trials on every arm")
        if arms["exact_key"]["incremental_constructor_executions"] != arms["exact_key"]["exposure_trials"]:
            raise RuntimeError("exact-key retrieval constructed after exposure")
        replicates.append(
            {
                "replicate": replicate,
                "identifiable": True,
                "attempt": case["attempt"],
                "arm_order": order,
                "problems": [_public_problem(problem) for problem in case["problems"]],
                "arms": arms,
                "coordination": _coordination_diagnostic(OFFICIAL_STREAM, replicate),
            }
        )
    summary = _arm_totals(replicates)
    wall = time.perf_counter_ns() - started
    process = time.process_time_ns() - cpu_started
    vram_after = _vram_mib()
    retrieval_possible = REPLICATES * len(RETRIEVAL_TASKS)
    relations = {}
    for left, right, key in (
        ("contextual", "exact_key", "retrieval_acquired"),
        ("contextual_construction", "fresh", "scored_acquired"),
        ("contextual_construction", "contextual", "scored_acquired"),
        ("contextual_construction", "exact_key", "scored_acquired"),
    ):
        relation = _relation(summary[left], summary[right], key)
        relations[f"{left}_versus_{right}"] = relation
        relations[f"{left}_improves_on_{right}"] = _improved(relation)
    coordination_rows = [row["coordination"] for row in replicates if row["coordination"].get("identifiable")]
    coordination = {"identifiable": len(coordination_rows), "tasks": {}}
    for task_id in ("reuse_count", "compose_count", "recall_marked"):
        adaptive = 0
        fixed = 0
        for row in coordination_rows:
            record = next(item for item in row["tasks"] if item["task_id"] == task_id)
            adaptive += int(record["adaptive_acquired"])
            fixed += int(record["fixed_acquired"])
        coordination["tasks"][task_id] = {"adaptive_acquired": adaptive, "fixed_acquired": fixed}
    successes = summary["contextual_construction"]["scored_acquired"]
    return {
        "experiment_id": "E268",
        "prototype": "architecture_alpha_transfer",
        "hypothesis": "A retrieval query that matches a stored schema, direction, and pivot can apply an acquired procedure under a new context name. Exact context identity cannot. A request is not compiled into a program. Construction still reads training rows only.",
        "grammar": GRAMMAR_SUPPORT,
        "preregistered_expectation": PREREGISTERED_EXPECTATION,
        "comparison_rule": "On retrieval tasks, contextual improves on exact-key only when it has more successes without more incorrect applications, or the same successes and fewer incorrect applications, or the same successes and incorrect applications and fewer scored trials. More successes together with more incorrect applications are not an improvement. The same rule compares contextual construction on all scored tasks. architecture_improvement_claimed stays false. The coordination diagnostic is not part of this comparison.",
        "seed_stream": OFFICIAL_STREAM,
        "replicates": REPLICATES,
        "identifiable_replicates": len(replicates),
        "retrieval_possible": retrieval_possible,
        "scored_possible": REPLICATES * len(SCORED_TASKS),
        "trap_possible": REPLICATES * len(TRAP_TASKS),
        "arms": summary,
        **relations,
        "coordination_diagnostic": coordination,
        "accepted_as_architecture": False,
        "general_intelligence_claimed": False,
        "architecture_improvement_claimed": False,
        "e266_anti_unification_used": False,
        "e267_modified": False,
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
        "vram_after_mib": vram_after,
        "wall_time_ns": wall,
        "process_time_ns": process,
        "cost_process_ns_per_scored_success": None if successes == 0 else int(process / successes),
        "replicates_detail": replicates,
    }
