"""E267 integrated task solving.

Four arms share one setup and the same problems. The class limits stay at
the E264 values. The constructor counter is reset before each problem. That
reset is declared. It does not raise Budget.max_constructor_trials.

The controller may retrieve a procedure, construct one from training rows, or
report that none applies. It does not receive completed solutions. The E266
anti-unification step is not used. Nothing is installed in the research runtime.
"""

from __future__ import annotations

import subprocess
import time
from typing import Any

import numpy as np

from architecture_alpha.e266 import _shared_prefix, propose_fresh
from architecture_alpha.milestone import LINE_HELD, MIN_PROBE, RANGE_HELD
from architecture_alpha.system import (
    Budget,
    BudgetError,
    Candidate,
    Evaluator,
    Example,
    Procedure,
    training_mean_absolute_error,
)

OFFICIAL_STREAM = 267
PREFLIGHT_STREAM = 2679
REPLICATES = 20
MAX_REDRAWS = 50
HELD_OUT_TOLERANCE = 1e-8
AFFINE_TOLERANCE = 1e-6
TRIALS_PER_PROBLEM = 4
MAX_STEPS = 6
MAIN_ALPHABET = (-1.0, -0.1, 0.0, 0.1, 0.25, 0.3, 1.0)
SHIFT_ALPHABET = (-2.0, -0.05, -0.1, 0.0, 0.05, 0.1, 0.2, 0.25, 0.27, 0.3, 0.4, 1.0, 2.0)
REFERENCE_PIVOTS = (0.0, 0.25, -0.1, 0.1)
TRAIN_ROWS = 4
HELD_ROWS = 3
CHECKPOINT_TAG = "checkpoint:before_event"
ARMS = ("fresh", "retrieval", "session_construction", "full")
EXPOSURE_TASKS = ("count_above_train", "count_above_reuse")
SCORED_TASKS = (
    "count_above_persist",
    "count_below_train",
    "count_below_reuse",
    "compose_affine",
    "compose_persist",
    "recall_checkpoint",
    "min_with_memory",
    "unfamiliar_longer",
)
TASKS = EXPOSURE_TASKS + SCORED_TASKS
SCHEDULE = (
    {"task_id": "count_above_train", "session": 1, "break_before": False, "gate": "above", "kind": "count", "train": True, "checkpoint": True, "length": 3, "alphabet": "main"},
    {"task_id": "count_above_reuse", "session": 1, "break_before": False, "gate": "above", "kind": "count", "train": False, "checkpoint": False, "length": 3, "alphabet": "main"},
    {"task_id": "count_above_persist", "session": 2, "break_before": True, "gate": "above", "kind": "count", "train": False, "checkpoint": False, "length": 3, "alphabet": "main"},
    {"task_id": "count_below_train", "session": 2, "break_before": False, "gate": "below", "kind": "count", "train": True, "checkpoint": False, "length": 3, "alphabet": "main"},
    {"task_id": "count_below_reuse", "session": 2, "break_before": False, "gate": "below", "kind": "count", "train": False, "checkpoint": False, "length": 3, "alphabet": "main"},
    {"task_id": "compose_affine", "session": 2, "break_before": False, "gate": "below", "kind": "compose", "train": False, "checkpoint": False, "length": 3, "alphabet": "main"},
    {"task_id": "compose_persist", "session": 3, "break_before": True, "gate": "below", "kind": "compose", "train": False, "checkpoint": False, "length": 3, "alphabet": "main"},
    {"task_id": "recall_checkpoint", "session": 3, "break_before": False, "gate": "above", "kind": "recall", "train": False, "checkpoint": False, "length": 3, "alphabet": "main"},
    {"task_id": "min_with_memory", "session": 3, "break_before": False, "gate": "above", "kind": "min_recall", "train": False, "checkpoint": False, "length": 3, "alphabet": "main"},
    {"task_id": "unfamiliar_longer", "session": 3, "break_before": False, "gate": "below", "kind": "unfamiliar", "train": False, "checkpoint": False, "length": 4, "alphabet": "shift"},
)
ARM_FLAGS = {
    "fresh": {"scope": "problem", "construct": True, "episodes": False},
    "retrieval": {"scope": "persist", "construct": False, "episodes": True},
    "session_construction": {"scope": "session", "construct": True, "episodes": True},
    "full": {"scope": "persist", "construct": True, "episodes": True},
}
PREREGISTERED_EXPECTATION = (
    "Fresh keeps no task experience, so later problems that lack training rows have no procedure to run. "
    "Retrieval keeps episodes and cannot construct, so it can recall a marked reading and cannot acquire a count. "
    "Session construction keeps a procedure until the next session break and then loses it. "
    "Full keeps both the procedure and the marked reading across both breaks. "
    "A gate change does not by itself select a direction. The controller uses a procedure only when that procedure "
    "was retained for the current gate. A miss by the training-only proposer is a recorded construction failure. "
    "It is not a reason to add candidates or to keep a procedure the gate does not name."
)


def _rng(stream: int, replicate: int, attempt: int, problem_index: int, purpose: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([int(stream), int(replicate), int(attempt), int(problem_index), int(purpose)]))


def _direction_for_gate(gate: str) -> str:
    if gate == "above":
        return "gt"
    if gate == "below":
        return "lt"
    raise RuntimeError("unknown gate")


def _count(values: tuple[float, ...], direction: str, pivot: float) -> float:
    if direction == "gt":
        return float(sum(float(value) > pivot for value in values))
    return float(sum(float(value) < pivot for value in values))


def _row_discriminates(values: tuple[float, ...], direction: str) -> bool:
    """The row separates the zero threshold from the opposite direction and from pivot 0.25."""
    target = _count(values, direction, 0.0)
    opposite = "lt" if direction == "gt" else "gt"
    return target != _count(values, opposite, 0.0) and target != _count(values, direction, 0.25)


def _training_identifies(rows: tuple[Example, ...], direction: str) -> bool:
    if len(rows) < 2:
        return False
    labels = [row.y for row in rows]
    if max(labels) - min(labels) <= HELD_OUT_TOLERANCE:
        return False
    pivots = [float(pivot) for pivot in REFERENCE_PIVOTS]
    for row in rows:
        for value in row.x:
            if all(abs(float(value) - pivot) > HELD_OUT_TOLERANCE for pivot in pivots):
                pivots.append(float(value))
    matches = []
    for other in ("gt", "lt"):
        for pivot in pivots:
            if all(abs(_count(row.x, other, pivot) - row.y) <= HELD_OUT_TOLERANCE for row in rows):
                matches.append((other, round(float(pivot), 6)))
    return matches == [(direction, 0.0)]


_LARGE = (0.3, 1.0)
_GT_TRAIN = ((-1.0, -0.1, 0.0), (0.1, -1.0, -0.1), ("large", 0.25, -1.0), ("large", 0.1, 0.0))
_LT_TRAIN = ((1.0, 0.25, 0.0), (-0.1, 1.0, 0.1), (-1.0, 0.1, "large"), (-1.0, -0.1, 0.1))
_GT_HELD = ((0.1, -1.0, -0.1), ("large", 0.25, -1.0), (0.3, 0.1, 0.0))
_LT_HELD = ((1.0, 0.3, 0.0), (-1.0, 0.1, "large"), (-1.0, -0.1, 0.1))
_SHIFT_FILLERS = (-2.0, -0.05, 0.05, 0.2, 0.27, 0.4, 2.0)


def _materialize(rng: np.random.Generator, skeleton: tuple[tuple[Any, ...], ...]) -> tuple[tuple[float, ...], ...]:
    rows = []
    for pattern in skeleton:
        values = [float(rng.choice(_LARGE)) if item == "large" else float(item) for item in pattern]
        rng.shuffle(values)
        rows.append(tuple(values))
    return tuple(rows)


def _examples(rows: tuple[tuple[float, ...], ...], direction: str, compose: bool) -> tuple[Example, ...]:
    examples = []
    for values in rows:
        count = _count(values, direction, 0.0)
        label = (2.0 * count + 1.0) if compose else count
        examples.append(Example(values, label))
    return tuple(examples)


def _rows_from_template(
    rng: np.random.Generator,
    skeleton: tuple[tuple[Any, ...], ...],
    direction: str,
    compose: bool,
    *,
    each_row: bool,
) -> tuple[Example, ...] | None:
    values = _materialize(rng, skeleton)
    if each_row and any(not _row_discriminates(row, direction) for row in values):
        return None
    counts = _examples(values, direction, False)
    if not _training_identifies(counts, direction):
        return None
    return _examples(values, direction, compose)


def _unfamiliar_rows(rng: np.random.Generator) -> tuple[Example, ...] | None:
    base = _materialize(rng, _LT_HELD)
    rows = []
    for values in base:
        drawn = None
        for _attempt in range(30):
            filler = float(rng.choice(_SHIFT_FILLERS))
            extended = list(values) + [filler]
            rng.shuffle(extended)
            candidate = tuple(extended)
            if _row_discriminates(candidate, "lt"):
                drawn = candidate
                break
        if drawn is None:
            return None
        rows.append(drawn)
    counts = _examples(tuple(rows), "lt", False)
    if not _training_identifies(counts, "lt"):
        return None
    return counts


def _problem_from_schedule(
    spec: dict[str, Any],
    rng_train: np.random.Generator,
    rng_held: np.random.Generator,
    rng_event: np.random.Generator,
    checkpoint_value: float | None,
) -> tuple[dict[str, Any] | None, float | None]:
    direction = _direction_for_gate(spec["gate"]) if spec["kind"] != "recall" and spec["kind"] != "min_recall" else "gt"
    alphabet = MAIN_ALPHABET if spec["alphabet"] == "main" else SHIFT_ALPHABET
    train: tuple[Example, ...] = ()
    held: tuple[Example, ...] = ()
    checkpoint = None
    event_value = None
    current_objects = None
    secret_labels: list[float] = []
    secret_scalar = None
    if spec["kind"] in {"count", "compose", "unfamiliar"}:
        use_direction = _direction_for_gate(spec["gate"])
        compose = spec["kind"] == "compose"
        if spec["kind"] == "unfamiliar":
            held = _unfamiliar_rows(rng_held)
        else:
            if spec["train"]:
                train = _rows_from_template(rng_train, _GT_TRAIN if spec["gate"] == "above" else _LT_TRAIN, use_direction, False, each_row=False)
                if train is None:
                    return None, checkpoint_value
            held = _rows_from_template(rng_held, _GT_HELD if spec["gate"] == "above" else _LT_HELD, use_direction, compose, each_row=True)
        if held is None:
            return None, checkpoint_value
        secret_labels = [row.y for row in held]
        if spec["checkpoint"]:
            base = held[0].x
            checkpoint_value = float(base[0])
            alternatives = [value for value in alphabet if abs(value - checkpoint_value) > HELD_OUT_TOLERANCE]
            event_value = None
            for _ in range(20):
                candidate = float(rng_event.choice(alternatives))
                changed = (float(candidate), *base[1:])
                if abs(_count(changed, use_direction, 0.0) - _count(base, use_direction, 0.0)) > HELD_OUT_TOLERANCE:
                    event_value = candidate
                    break
            if event_value is None:
                return None, checkpoint_value
            checkpoint = {"tag": CHECKPOINT_TAG, "object_index": 0, "value": checkpoint_value}
    elif spec["kind"] == "recall":
        if checkpoint_value is None:
            return None, checkpoint_value
        choices = [value for value in MAIN_ALPHABET if abs(value - checkpoint_value) > HELD_OUT_TOLERANCE]
        current_objects = (float(rng_held.choice(choices)), float(rng_held.choice(MAIN_ALPHABET)), float(rng_held.choice(MAIN_ALPHABET)))
        secret_scalar = checkpoint_value
        secret_labels = [checkpoint_value]
    elif spec["kind"] == "min_recall":
        if checkpoint_value is None:
            return None, checkpoint_value
        larger = [value for value in MAIN_ALPHABET if value > checkpoint_value + HELD_OUT_TOLERANCE]
        if len(larger) < 2:
            return None, checkpoint_value
        second = float(rng_held.choice(larger))
        third = float(rng_held.choice(larger))
        first = float(rng_held.choice(MAIN_ALPHABET))
        current_objects = (first, second, third)
        secret_scalar = float(checkpoint_value)
        secret_labels = [secret_scalar]
    else:
        raise RuntimeError("unknown problem kind")
    view = {
        "task_id": spec["task_id"],
        "kind": spec["kind"],
        "gate": spec["gate"],
        "train": train,
        "query_inputs": tuple(row.x for row in held) if held else (),
        "checkpoint": checkpoint,
        "event_value": event_value,
        "current_objects": current_objects,
    }
    problem = {
        "task_id": spec["task_id"],
        "phase": "exposure" if spec["task_id"] in EXPOSURE_TASKS else "scored",
        "session": spec["session"],
        "break_before": spec["break_before"],
        "kind": spec["kind"],
        "gate": spec["gate"],
        "view": view,
        "secret_labels": secret_labels,
    }
    return problem, checkpoint_value


def generate_replicate(stream: int, replicate: int, official: bool = False) -> dict[str, Any]:
    if stream == OFFICIAL_STREAM and not official:
        raise RuntimeError("preflight must not use the official stream")
    if official and stream != OFFICIAL_STREAM:
        raise RuntimeError("official rows are drawn only from stream 267")
    last = None
    for attempt in range(MAX_REDRAWS):
        problems = []
        checkpoint_value = None
        failed = False
        for index, spec in enumerate(SCHEDULE):
            problem, checkpoint_value = _problem_from_schedule(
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


def _snapshot(system: Candidate) -> dict[str, Any]:
    return {
        "items": dict(system.registry._items),
        "rows": list(system.episodes.rows),
    }


def _restore(system: Candidate, snapshot: dict[str, Any]) -> None:
    system.registry._items.clear()
    system.registry._items.update(snapshot["items"])
    system.episodes.rows[:] = list(snapshot["rows"])


def _recall(system: Candidate) -> float | None:
    found = None
    for family, row in system.episodes.rows:
        if family == CHECKPOINT_TAG and len(row.x) == 1 and abs(float(row.x[0]) - 0.0) <= HELD_OUT_TOLERANCE:
            found = float(row.y)
    return found


def _store_checkpoint(system: Candidate, value: float) -> None:
    system.episodes.add(CHECKPOINT_TAG, (Example((0.0,), float(value)),))


def _step(trace: list[str]) -> bool:
    return len(trace) < MAX_STEPS


def _construct(
    system: Candidate,
    evaluator: Evaluator,
    train: tuple[Example, ...],
    approval_rows: tuple[Example, ...],
    gate: str,
    order_seed: list[int],
) -> dict[str, Any]:
    proposal = propose_fresh(train)
    programs = list(proposal["programs"])
    if not programs:
        return {"procedure": None, "name": None, "trials": 0, "heldout_rows_read": 0, "failure": "construction_failure", "retained": False}
    order = _rng(*order_seed).permutation(len(programs))
    trials = 0
    heldout_rows_read = 0
    for index in order:
        try:
            system.budget.note_trial()
        except BudgetError:
            return {"procedure": None, "name": None, "trials": trials, "heldout_rows_read": heldout_rows_read, "failure": "budget_exhaustion", "retained": False}
        trials += 1
        program = programs[int(index)]
        if training_mean_absolute_error(program, train) > HELD_OUT_TOLERANCE:
            continue
        heldout_rows_read = len(approval_rows)
        try:
            approval = evaluator.approve(program, approval_rows)
        except BudgetError:
            return {"procedure": None, "name": program.name, "trials": trials, "heldout_rows_read": heldout_rows_read, "failure": "budget_exhaustion", "retained": False}
        if approval is None:
            return {"procedure": None, "name": program.name, "trials": trials, "heldout_rows_read": heldout_rows_read, "failure": "validation_failure", "retained": False}
        try:
            system.registry.retain(f"select:{gate}", program, approval, evaluator)
        except BudgetError:
            return {"procedure": program, "name": program.name, "trials": trials, "heldout_rows_read": heldout_rows_read, "failure": "procedure_cap", "retained": False}
        stored = system.registry.get(f"select:{gate}")
        return {"procedure": stored, "name": program.name, "trials": trials, "heldout_rows_read": heldout_rows_read, "failure": None, "retained": True}
    failure = "search_failure" if any(training_mean_absolute_error(program, train) <= HELD_OUT_TOLERANCE for program in programs) else "search_space_insufficiency"
    return {"procedure": None, "name": None, "trials": trials, "heldout_rows_read": 0, "failure": failure, "retained": False}


def solve_problem(
    system: Candidate,
    view: dict[str, Any],
    *,
    construct: bool,
    episodes: bool,
    library: dict[str, str],
    order_seed: list[int],
    evaluator: Evaluator,
    approval_rows: tuple[Example, ...],
) -> dict[str, Any]:
    """Choose and run a step sequence. Query labels are not an argument."""
    trace: list[str] = []
    trials = 0
    heldout_rows_read = 0
    other_gates = [gate for gate in library if gate != view["gate"]]
    selected_name = None
    selected_gate = None
    selection = "missing"
    retained = False
    failure = None
    predictions: list[float] | None = None
    if view["checkpoint"] is not None:
        if not _step(trace):
            return _unsolved(trace, "step_budget", other_gates)
        trace.append("checkpoint")
        if episodes:
            _store_checkpoint(system, float(view["checkpoint"]["value"]))
            trace.append("store_episode")
        if view["event_value"] is not None:
            if not _step(trace):
                return _unsolved(trace, "step_budget", other_gates)
            trace.append("apply_event")
    kind = view["kind"]
    if kind in {"recall", "min_recall"}:
        if not _step(trace):
            return _unsolved(trace, "step_budget", other_gates)
        trace.append("recall")
        recalled = _recall(system) if episodes else None
        if recalled is None:
            return _finish(trace, 0, 0, "recall_missing", None, None, "recall_missing", False, None, other_gates)
        if kind == "recall":
            if not _step(trace):
                return _unsolved(trace, "step_budget", other_gates)
            trace.append("emit")
            return _finish(trace, 0, 0, "recall", None, None, None, False, [recalled], other_gates)
        procedure = system.registry.get("min")
        if procedure is None or view["current_objects"] is None:
            return _finish(trace, 0, 0, "missing", None, None, "missing_procedure", False, None, other_gates)
        if not _step(trace):
            return _unsolved(trace, "step_budget", other_gates)
        trace.append("apply_min")
        objects = view["current_objects"]
        predicted = procedure.predict((recalled, float(objects[1]), float(objects[2])))
        if not _step(trace):
            return _unsolved(trace, "step_budget", other_gates)
        trace.append("emit")
        return _finish(trace, 0, 0, "retrieve", "min", None, None, False, [float(predicted)], other_gates)
    capability = library.get(view["gate"])
    procedure: Procedure | None = None
    if capability is not None:
        procedure = system.registry.get(capability)
    if procedure is not None and view["train"]:
        if training_mean_absolute_error(procedure, view["train"]) > HELD_OUT_TOLERANCE:
            procedure = None
            selection = "applicability_rejected"
    if procedure is not None:
        if not _step(trace):
            return _unsolved(trace, "step_budget", other_gates)
        trace.append("retrieve")
        selection = "retrieve"
        selected_name = procedure.name
        selected_gate = view["gate"]
    elif not construct:
        if not _step(trace):
            return _unsolved(trace, "step_budget", other_gates)
        trace.append("construction_disabled")
        return _finish(trace, 0, 0, "disabled", None, None, "construction_disabled", False, None, other_gates)
    elif not view["train"]:
        if not _step(trace):
            return _unsolved(trace, "step_budget", other_gates)
        trace.append("missing")
        return _finish(trace, 0, 0, "missing", None, None, "missing_procedure", False, None, other_gates)
    else:
        if not _step(trace):
            return _unsolved(trace, "step_budget", other_gates)
        trace.append("construct")
        built = _construct(system, evaluator, view["train"], approval_rows, view["gate"], order_seed)
        trials = int(built["trials"])
        heldout_rows_read = int(built["heldout_rows_read"])
        retained = bool(built["retained"])
        selected_name = built["name"]
        if built["procedure"] is None:
            return _finish(trace, trials, heldout_rows_read, "construct", selected_name, view["gate"], built["failure"], False, None, other_gates)
        procedure = built["procedure"]
        library[view["gate"]] = f"select:{view['gate']}"
        selection = "construct"
        selected_gate = view["gate"]
    if procedure is None:
        return _finish(trace, trials, heldout_rows_read, selection, selected_name, selected_gate, "missing_procedure", retained, None, other_gates)
    if not _step(trace):
        return _unsolved(trace, "step_budget", other_gates)
    trace.append("apply_count")
    values = [float(procedure.predict(tuple(float(item) for item in row))) for row in view["query_inputs"]]
    if kind in {"compose"}:
        mapped = []
        for value in values:
            predicted = system.predict_affine("affine_a", (value,))
            if predicted is None:
                return _finish(trace, trials, heldout_rows_read, selection, selected_name, selected_gate, "missing_affine", retained, None, other_gates)
            mapped.append(float(predicted))
        if not _step(trace):
            return _unsolved(trace, "step_budget", other_gates)
        trace.append("apply_affine")
        values = mapped
    if not _step(trace):
        return _unsolved(trace, "step_budget", other_gates)
    trace.append("emit")
    return _finish(trace, trials, heldout_rows_read, selection, selected_name, selected_gate, failure, retained, values, other_gates)


def _unsolved(trace: list[str], failure: str, other_gates: list[str]) -> dict[str, Any]:
    return _finish(trace, 0, 0, "missing", None, None, failure, False, None, other_gates)


def _finish(
    trace: list[str],
    trials: int,
    heldout_rows_read: int,
    selection: str,
    selected_name: str | None,
    selected_gate: str | None,
    failure: str | None,
    retained: bool,
    predictions: list[float] | None,
    other_gates: list[str],
) -> dict[str, Any]:
    return {
        "trace": list(trace),
        "steps": len(trace),
        "trials": trials,
        "heldout_rows_read": heldout_rows_read,
        "selection": selection,
        "selected_name": selected_name,
        "selected_gate": selected_gate,
        "other_gates_skipped": len(other_gates),
        "failure": failure,
        "retained": retained,
        "predictions": predictions,
    }


def _required_trace(kind: str, trace: list[str]) -> bool:
    if kind in {"count", "unfamiliar"}:
        return "apply_count" in trace and ("retrieve" in trace or "construct" in trace)
    if kind == "compose":
        if "apply_count" not in trace or "apply_affine" not in trace:
            return False
        return trace.index("apply_affine") > trace.index("apply_count")
    if kind == "recall":
        return "recall" in trace and "emit" in trace
    if kind == "min_recall":
        return "recall" in trace and "apply_min" in trace and trace.index("apply_min") > trace.index("recall")
    return False


def _mae(predictions: list[float] | None, labels: list[float]) -> float | None:
    if predictions is None or len(predictions) != len(labels) or not labels:
        return None
    return float(sum(abs(float(left) - float(right)) for left, right in zip(predictions, labels)) / len(labels))


def _score(kind: str, solved: dict[str, Any], labels: list[float]) -> dict[str, Any]:
    error = _mae(solved["predictions"], labels)
    passed = error is not None and error <= HELD_OUT_TOLERANCE and _required_trace(kind, solved["trace"])
    if solved["selected_gate"] is not None and kind in {"count", "compose", "unfamiliar"}:
        passed = passed and solved["failure"] is None
    failure = solved["failure"]
    if passed:
        failure = "acquired"
    elif failure is None:
        failure = "validation_failure" if error is not None else "missing_procedure"
    return {
        "acquired": bool(passed),
        "mae": error,
        "failure_class": failure,
        "trace": solved["trace"],
        "steps": solved["steps"],
        "trials": solved["trials"],
        "selection": solved["selection"],
        "selected_name": solved["selected_name"],
        "selected_gate": solved["selected_gate"],
        "other_gates_skipped": solved["other_gates_skipped"],
        "heldout_rows_read": solved["heldout_rows_read"],
        "retained": solved["retained"],
        "multistep_passed": bool(passed and kind in {"compose", "min_recall"}),
        "reuse": solved["selection"] == "retrieve" and bool(passed),
        "constructed": solved["selection"] == "construct" and bool(passed),
    }


def _run_arm(arm_name: str, case: dict[str, Any], evaluator: Evaluator | None = None) -> dict[str, Any]:
    flags = ARM_FLAGS[arm_name]
    evaluator = evaluator or Evaluator()
    system = Candidate()
    if system.self_approve:
        raise RuntimeError("E267 refuses self-approval")
    started = time.perf_counter_ns()
    cpu_started = time.process_time_ns()
    prefix = _shared_prefix(system, evaluator)
    if not flags["construct"]:
        system.constructor = False
    snapshot = _snapshot(system)
    library: dict[str, str] = {}
    tasks: dict[str, Any] = {}
    for problem in case["problems"]:
        if flags["scope"] == "problem" or (flags["scope"] == "session" and problem["break_before"]):
            _restore(system, snapshot)
            library.clear()
        system.budget.constructor_trials = 0
        view = problem["view"]
        approval_rows = ()
        if view["train"] and flags["construct"]:
            approval_rows = tuple(Example(row, label) for row, label in zip(view["query_inputs"], problem["secret_labels"]))
        solved = solve_problem(
            system,
            view,
            construct=flags["construct"],
            episodes=flags["episodes"],
            library=library,
            order_seed=list(problem["order_seed"]),
            evaluator=evaluator,
            approval_rows=approval_rows,
        )
        if solved["trials"] > TRIALS_PER_PROBLEM:
            raise RuntimeError("a problem spent more than four constructor trials")
        if solved["steps"] > MAX_STEPS:
            raise RuntimeError("a problem spent more than six steps")
        tasks[problem["task_id"]] = _score(problem["kind"], solved, list(problem["secret_labels"]))
        tasks[problem["task_id"]]["phase"] = problem["phase"]
        tasks[problem["task_id"]]["session"] = problem["session"]
        tasks[problem["task_id"]]["break_before"] = problem["break_before"]
        tasks[problem["task_id"]]["gate"] = problem["gate"]
        tasks[problem["task_id"]]["kind"] = problem["kind"]
    interference_line = _affine_mae(system, LINE_HELD)
    interference_range = _procedure_mae(system, "range", RANGE_HELD)
    min_after = system.predict_procedure("min", MIN_PROBE)
    final_budget = system.budget.snapshot()
    exposure_acquired = sum(tasks[task_id]["acquired"] for task_id in EXPOSURE_TASKS if task_id in tasks)
    scored_acquired = sum(tasks[task_id]["acquired"] for task_id in SCORED_TASKS if task_id in tasks)
    exposure_trials = sum(tasks[task_id]["trials"] for task_id in EXPOSURE_TASKS if task_id in tasks)
    scored_trials = sum(tasks[task_id]["trials"] for task_id in SCORED_TASKS if task_id in tasks)
    return {
        **prefix,
        "tasks": tasks,
        "library_gates": sorted(library),
        "exposure_acquired": int(exposure_acquired),
        "scored_acquired": int(scored_acquired),
        "exposure_trials": int(exposure_trials),
        "scored_trials": int(scored_trials),
        "incremental_constructor_executions": int(exposure_trials + scored_trials),
        "coordinator_steps": int(sum(tasks[task_id]["steps"] for task_id in tasks)),
        "line_interference_after_tasks": interference_line is not None and interference_line <= AFFINE_TOLERANCE,
        "range_after_tasks": interference_range is not None and interference_range <= HELD_OUT_TOLERANCE,
        "min_after_tasks": min_after is not None and abs(float(min_after) - 1.0) <= HELD_OUT_TOLERANCE,
        "final_budget": final_budget,
        "wall_time_ns": time.perf_counter_ns() - started,
        "process_time_ns": time.process_time_ns() - cpu_started,
        "nearest_neighbor_used": False,
        "anti_unification_used": False,
    }


def _affine_mae(system: Candidate, rows: tuple[Example, ...]) -> float | None:
    errors = []
    for row in rows:
        predicted = system.predict_affine("affine_a", row.x)
        if predicted is None:
            return None
        errors.append(abs(float(predicted) - row.y))
    return float(sum(errors) / len(errors))


def _procedure_mae(system: Candidate, capability: str, rows: tuple[Example, ...]) -> float | None:
    errors = []
    for row in rows:
        predicted = system.predict_procedure(capability, row.x)
        if predicted is None:
            return None
        errors.append(abs(float(predicted) - row.y))
    return float(sum(errors) / len(errors))


def _relation(left: dict[str, int], right: dict[str, int]) -> str:
    if left["scored_acquired"] > right["scored_acquired"]:
        return "more_successes"
    if left["scored_acquired"] == right["scored_acquired"] and left["scored_trials"] < right["scored_trials"]:
        return "fewer_trials"
    if left["scored_acquired"] == right["scored_acquired"] and left["scored_trials"] == right["scored_trials"]:
        return "tie"
    return "not_improved"


def _improved(relation: str) -> bool:
    return relation in {"more_successes", "fewer_trials"}


def _public_problem(problem: dict[str, Any]) -> dict[str, Any]:
    return {
        "task_id": problem["task_id"],
        "phase": problem["phase"],
        "session": problem["session"],
        "break_before": problem["break_before"],
        "kind": problem["kind"],
        "gate": problem["gate"],
        "training_rows": len(problem["view"]["train"]),
        "query_rows": len(problem["view"]["query_inputs"]) if problem["view"]["query_inputs"] else (1 if problem["kind"] in {"recall", "min_recall"} else 0),
        "checkpoint": problem["view"]["checkpoint"] is not None,
    }


def _arm_totals(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    identifiable = [row for row in rows if row["identifiable"]]
    summary: dict[str, dict[str, Any]] = {}
    for arm in ARMS:
        task_counts: dict[str, Any] = {}
        for task_id in TASKS:
            records = [row["arms"][arm]["tasks"][task_id] for row in identifiable]
            classes: dict[str, int] = {}
            for record in records:
                classes[record["failure_class"]] = classes.get(record["failure_class"], 0) + 1
            task_counts[task_id] = {
                "acquired": int(sum(record["acquired"] for record in records)),
                "trials": int(sum(record["trials"] for record in records)),
                "steps": int(sum(record["steps"] for record in records)),
                "reuse": int(sum(record["reuse"] for record in records)),
                "constructed": int(sum(record["constructed"] for record in records)),
                "multistep_passed": int(sum(record["multistep_passed"] for record in records)),
                "failure_classes": classes,
            }
        summary[arm] = {
            "tasks": task_counts,
            "exposure_acquired": int(sum(row["arms"][arm]["exposure_acquired"] for row in identifiable)),
            "scored_acquired": int(sum(row["arms"][arm]["scored_acquired"] for row in identifiable)),
            "exposure_trials": int(sum(row["arms"][arm]["exposure_trials"] for row in identifiable)),
            "scored_trials": int(sum(row["arms"][arm]["scored_trials"] for row in identifiable)),
            "incremental_constructor_executions": int(sum(row["arms"][arm]["incremental_constructor_executions"] for row in identifiable)),
            "coordinator_steps": int(sum(row["arms"][arm]["coordinator_steps"] for row in identifiable)),
            "range_after_tasks": int(sum(row["arms"][arm]["range_after_tasks"] for row in identifiable)),
            "min_after_tasks": int(sum(row["arms"][arm]["min_after_tasks"] for row in identifiable)),
            "line_interference_after_tasks": int(sum(row["arms"][arm]["line_interference_after_tasks"] for row in identifiable)),
        }
    return summary


def _assert_budget_constants() -> None:
    if (
        Budget.max_constructor_trials != TRIALS_PER_PROBLEM
        or Budget.max_episodes != 64
        or Budget.max_procedures != 8
        or Budget.max_parameter_slots != 4
        or Budget.max_design_rows != 32
    ):
        raise RuntimeError("E267 refuses to run with an enlarged budget")


def generation_preflight(stream: int = PREFLIGHT_STREAM, replicates: int = REPLICATES) -> dict[str, Any]:
    if stream in {OFFICIAL_STREAM, 264, 265, 266}:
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
    """Run the arms on a non-official stream. The return value is not an E267 result."""
    if stream in {OFFICIAL_STREAM, 264, 265, 266}:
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
        "scored_acquired": {arm: summary[arm]["scored_acquired"] for arm in ARMS},
        "scored_trials": {arm: summary[arm]["scored_trials"] for arm in ARMS},
        "exposure_acquired": {arm: summary[arm]["exposure_acquired"] for arm in ARMS},
        "tasks": {arm: {task_id: summary[arm]["tasks"][task_id]["acquired"] for task_id in SCORED_TASKS} for arm in ARMS},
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


def run_e267() -> dict[str, Any]:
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
        historical = {name: arms[name]["historical_constructor_trials"] for name in ARMS}
        if set(historical.values()) != {2}:
            raise RuntimeError("historical setup cost was not two trials on every arm")
        for name in ARMS:
            if arms[name]["incremental_constructor_executions"] > TRIALS_PER_PROBLEM * len(TASKS):
                raise RuntimeError("incremental executions exceeded the declared problem budget")
            budget = arms[name]["final_budget"]
            if budget["episodes"] > Budget.max_episodes or budget["procedures"] > Budget.max_procedures:
                raise RuntimeError("an arm exceeded a declared resource cap")
            if arms[name]["anti_unification_used"] or arms[name]["nearest_neighbor_used"]:
                raise RuntimeError("a forbidden solver was used")
            if name == "retrieval" and arms[name]["incremental_constructor_executions"] != 0:
                raise RuntimeError("retrieval spent a constructor trial")
        replicates.append(
            {
                "replicate": replicate,
                "identifiable": True,
                "attempt": case["attempt"],
                "arm_order": order,
                "problems": [_public_problem(problem) for problem in case["problems"]],
                "arms": arms,
            }
        )
    summary = _arm_totals(replicates)
    relations = {arm: _relation(summary["full"], summary[arm]) for arm in ARMS if arm != "full"}
    vram_after = _vram_mib()
    rss = None
    try:
        import psutil

        rss = int(psutil.Process().memory_info().rss)
    except ImportError:
        rss = None
    wall = time.perf_counter_ns() - started
    cpu = time.process_time_ns() - cpu_started
    return {
        "experiment_id": "E267",
        "prototype": "architecture_alpha_0_2",
        "hypothesis": (
            "Persistent memory, procedure retrieval, constructive learning, and multi-step coordination "
            "together solve more later problems than matched arms that lack persistence, construction, "
            "or cross-session retention, at the same per-problem trial cap."
        ),
        "task_family": list(TASKS),
        "exposure_tasks": list(EXPOSURE_TASKS),
        "scored_tasks": list(SCORED_TASKS),
        "environment": {
            "objects": 3,
            "gates": ["above", "below"],
            "checkpoint_tag": CHECKPOINT_TAG,
            "event": "The marked object's reading changes after the checkpoint. The count uses the pre-event reading.",
            "unfamiliar": "Four readings from the shifted alphabet, gate below, no training rows.",
            "hidden_rule_location": "The gate-to-direction map and the reference labels live in the generator. The controller selects on the stored gate.",
        },
        "arm_definitions": {
            "fresh": "Constructs within a problem and restores the setup snapshot before every problem.",
            "retrieval": "Keeps episodes and procedures, and cannot construct after setup.",
            "session_construction": "Constructs and keeps them until the next session break, then restores the setup snapshot.",
            "full": "Keeps episodes and constructed procedures across both session breaks, and can construct.",
        },
        "seed_stream": OFFICIAL_STREAM,
        "seed_rule": (
            "SeedSequence([267, replicate, attempt, problem_index, purpose]). "
            "Purposes 1 training, 2 held-out or visible bench, 4 event, 5 candidate order, 9 arm order. "
            "Candidate order does not include the arm name."
        ),
        "replicates": REPLICATES,
        "max_redraws": MAX_REDRAWS,
        "main_alphabet": list(MAIN_ALPHABET),
        "shift_alphabet": list(SHIFT_ALPHABET),
        "training_split_requires_proposer_fit": False,
        "constructor_trial_budget": Budget.max_constructor_trials,
        "trials_per_problem": TRIALS_PER_PROBLEM,
        "max_steps": MAX_STEPS,
        "declared_maximum_incremental_executions": TRIALS_PER_PROBLEM * len(TASKS),
        "trial_counter_reset_per_problem": True,
        "historical_trials_excluded_from_problem_cap": True,
        "procedure_counter_not_refunded_on_restore": True,
        "budget_enlarged": False,
        "budget_constants": {
            "episodes": Budget.max_episodes,
            "parameter_slots": Budget.max_parameter_slots,
            "procedures": Budget.max_procedures,
            "design_rows": Budget.max_design_rows,
            "constructor_trials": Budget.max_constructor_trials,
        },
        "comparison_rule": (
            "On identifiable replicates, count acquired scored problems and sum constructor trials on those problems. "
            "Exposure problems are reported separately. Full improves on a baseline when it has strictly more scored successes, "
            "or the same number and strictly fewer scored trials. A tie is a tie. "
            "architecture_improvement_claimed stays false under every outcome."
        ),
        "preregistered_expectation": PREREGISTERED_EXPECTATION,
        "heldout_visible_to_search": False,
        "heldout_visible_to_evaluator": True,
        "self_approval_used": False,
        "abstraction_installed": False,
        "e266_anti_unification_used": False,
        "fourth_loop_added": False,
        "shared_field_added": False,
        "universal_combiner_added": False,
        "installed_in_runtime": False,
        "identifiable_replicates": len(replicates),
        "arm_counts": summary,
        "full_versus_fresh": relations["fresh"],
        "full_improves_on_fresh": _improved(relations["fresh"]),
        "full_versus_retrieval": relations["retrieval"],
        "full_improves_on_retrieval": _improved(relations["retrieval"]),
        "full_versus_session_construction": relations["session_construction"],
        "full_improves_on_session_construction": _improved(relations["session_construction"]),
        "accepted_as_architecture": False,
        "general_intelligence_claimed": False,
        "architecture_improvement_claimed": False,
        "biological_data_used": False,
        "biological_refit": False,
        "mechanism_interpretation_allowed": False,
        "architecture_decision_follows": False,
        "comparison_is_synthetic": True,
        "evidence": {
            "implementation_verification": "established",
            "synthetic_mechanism_evidence": "not_established",
            "biological_correspondence": "not_established",
            "architectural_evidence": "not_established",
        },
        "implementation_inventory": {
            "already_present": [
                "held-out evaluator approval",
                "procedure registry",
                "persistent affine parameters",
                "episodic rows",
                "range and min",
                "a four-trial constructor counter",
            ],
            "new_in_e267": [
                "a three-object bench with a visible gate and one event",
                "a six-step controller",
                "gate-keyed retrieval",
                "checkpoint recall",
                "composition of a retrieved count with the stored affine",
                "four persistence ablations",
            ],
            "not_installed": [
                "E266 abstraction",
                "recognition model",
                "fourth loop",
                "shared field",
                "universal combiner",
            ],
        },
        "gpu_used": False,
        "vram_before_mib": vram_before,
        "vram_after_mib": vram_after,
        "vram_note": "memory.used from the driver, as an integer. No device name is stored. The run does not allocate a GPU buffer.",
        "process_rss_bytes": rss,
        "process_rss_note": "Resident memory is the whole Python process, not an incremental model cost.",
        "wall_time_ns": wall,
        "process_time_ns": cpu,
        "replicates_detail": replicates,
    }
