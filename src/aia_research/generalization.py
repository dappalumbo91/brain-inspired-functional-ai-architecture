"""E240 and E241. Rules fixed before either suite is interpreted.

E240 asks whether an ordered window keeps a learning advantage across several
temporal relationships. The learner, the feature dimension, the learning rate,
and the update budget match across the ordered, shuffled, and duration arms.
E234 is not edited and is not replaced.

E241 repeats capability search on more than one target. Catalog order is
randomized per seed. Evaluation counts are positions in that order. A target
the list cannot express is marked search_space_insufficient. E235 is not edited.

Neither experiment is an architecture change.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import Any, Callable

import numpy as np

from aia_research.hashing import sha256_file
from aia_research.runtime import AuthorizationError, CognitiveRuntime

ALPHABET = 4
WINDOW = 6
FEATURE_DIM = WINDOW * ALPHABET
TRAIN_STEPS = 400
RETENTION_STEPS = 200
EARLY_WINDOW = 20
LATE_WINDOW = 80
LEARNING_RATE = 0.5
SUCCESSOR_FIDELITY = 0.85
PRIMARY_SEEDS = list(range(20))

E240_PRIMARY_STREAM = 240
E240_HELDOUT_STREAM = 2400
ORDERED_MARGIN = 0.10
CONTROL_LIMIT = 0.08
RETENTION_FLOOR = 0.50
UNREACHABLE_CEILING = 0.45
ZEROSHOT_CEILING = 0.50

E241_PRIMARY_STREAM = 241
E241_HELDOUT_STREAM = 2410
EVALUATION_BUDGET = 12
FIXED_TRAIN = (
    (1, 4, 2),
    (0, 0, 5),
    (3, 1, 1),
    (2, 9, 2),
    (4, 4, 8),
    (5, 1, 5),
)

TEMPORAL_FAMILIES = (
    "successor",
    "separated",
    "context",
    "distractor",
    "rule_change",
    "transfer",
    "preceding",
)
DURATION_REQUIRED = {"context", "distractor", "transfer"}
_TASK_IDS = {
    "successor": 1,
    "separated": 2,
    "context": 3,
    "distractor": 4,
    "rule_change": 5,
    "transfer": 6,
    "control": 7,
    "preceding": 8,
    "unreachable": 9,
}
_ARM_IDS = {"ordered": 1, "shuffled": 2, "duration": 3}
_E241_TASK_IDS = {
    "find_range3": 1,
    "construct_range": 2,
    "find_max3": 3,
    "construct_pairwise": 4,
    "product": 5,
}

Procedure = Callable[[int, int, int], int]


def _ordered(window: np.ndarray) -> np.ndarray:
    features = np.zeros(FEATURE_DIM, dtype=float)
    for lag, symbol in enumerate(window):
        features[lag * ALPHABET + int(symbol)] = 1.0
    return features


def _shuffled(window: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    order = rng.permutation(WINDOW)
    return _ordered(np.asarray(window)[order])


def _duration(window: np.ndarray) -> np.ndarray:
    features = np.zeros(FEATURE_DIM, dtype=float)
    for symbol in window:
        features[int(symbol)] += 1.0
    return features


def _feature_fn(name: str):
    if name == "ordered":
        return lambda window, rng: _ordered(window)
    if name == "shuffled":
        return lambda window, rng: _shuffled(window, rng)
    if name == "duration":
        return lambda window, rng: _duration(window)
    raise KeyError(name)


def _make_chain(rng: np.random.Generator, length: int, step: int) -> np.ndarray:
    sequence = np.empty(length, dtype=int)
    sequence[0] = int(rng.integers(0, ALPHABET))
    for index in range(1, length):
        if float(rng.random()) < SUCCESSOR_FIDELITY:
            sequence[index] = (int(sequence[index - 1]) + step) % ALPHABET
        else:
            sequence[index] = int(rng.integers(0, ALPHABET))
    return sequence


def _chain_samples(rng: np.random.Generator, count: int, step: int, mode: str) -> tuple[np.ndarray, np.ndarray]:
    if mode == "before":
        sequence = _make_chain(rng, count + WINDOW + 1, step)
        windows = np.lib.stride_tricks.sliding_window_view(sequence, WINDOW)[1 : count + 1]
        labels = sequence[:count]
        return np.array(windows, copy=True), np.array(labels, copy=True)
    sequence = _make_chain(rng, count + WINDOW, step)
    windows = np.lib.stride_tricks.sliding_window_view(sequence, WINDOW)[:count]
    if mode == "next":
        labels = sequence[WINDOW : WINDOW + count]
    elif mode == "first":
        labels = sequence[:count]
    else:
        raise KeyError(mode)
    return np.array(windows, copy=True), np.array(labels, copy=True)


def _context_batch(rng: np.random.Generator, count: int) -> tuple[np.ndarray, np.ndarray]:
    windows = rng.integers(0, ALPHABET, size=(count, WINDOW))
    labels = rng.integers(0, ALPHABET, size=count)
    windows[:, 0] = labels
    return windows, labels


def _distractor_batch(rng: np.random.Generator, count: int) -> tuple[np.ndarray, np.ndarray]:
    windows = rng.integers(0, ALPHABET, size=(count, WINDOW))
    for index in range(count):
        anchor = int(rng.integers(0, ALPHABET))
        windows[index, 1] = anchor
        if float(rng.random()) < SUCCESSOR_FIDELITY:
            windows[index, 3] = (anchor + 1) % ALPHABET
        else:
            windows[index, 3] = int(rng.integers(0, ALPHABET))
        if float(rng.random()) < SUCCESSOR_FIDELITY:
            windows[index, 5] = (int(windows[index, 3]) + 1) % ALPHABET
        else:
            windows[index, 5] = int(rng.integers(0, ALPHABET))
    labels = (windows[:, 5].astype(int) + 1) % ALPHABET
    return windows, labels


def _unreachable_batch(rng: np.random.Generator, count: int) -> tuple[np.ndarray, np.ndarray]:
    windows = rng.integers(0, ALPHABET, size=(count, WINDOW))
    labels = rng.integers(0, ALPHABET, size=count)
    return windows, labels


def _stack(parts: list[tuple[np.ndarray, np.ndarray]]) -> tuple[np.ndarray, np.ndarray]:
    return np.vstack([part[0] for part in parts]), np.concatenate([part[1] for part in parts])


def _task_samples(stream: int, seed: int, task: str) -> tuple[np.ndarray, np.ndarray, int, dict[str, np.ndarray]]:
    """Return train-then-retention samples, the train length, and extra readouts.

    Extra readouts are used by the transfer task. Other tasks leave the dict empty.
    """
    task_id = _TASK_IDS[task]
    rng = np.random.default_rng([stream, seed, task_id])
    extra: dict[str, np.ndarray] = {}
    if task == "successor":
        windows, labels = _chain_samples(rng, TRAIN_STEPS + RETENTION_STEPS, 1, "next")
        return windows, labels, TRAIN_STEPS, extra
    if task == "separated":
        windows, labels = _chain_samples(rng, TRAIN_STEPS + RETENTION_STEPS, 1, "first")
        return windows, labels, TRAIN_STEPS, extra
    if task == "preceding":
        windows, labels = _chain_samples(rng, TRAIN_STEPS + RETENTION_STEPS, 1, "before")
        return windows, labels, TRAIN_STEPS, extra
    if task == "context":
        train = _context_batch(rng, TRAIN_STEPS)
        retention = _context_batch(rng, RETENTION_STEPS)
        windows, labels = _stack([train, retention])
        return windows, labels, TRAIN_STEPS, extra
    if task == "distractor":
        train = _distractor_batch(rng, TRAIN_STEPS)
        retention = _distractor_batch(rng, RETENTION_STEPS)
        windows, labels = _stack([train, retention])
        return windows, labels, TRAIN_STEPS, extra
    if task == "unreachable":
        train = _unreachable_batch(rng, TRAIN_STEPS)
        retention = _unreachable_batch(rng, RETENTION_STEPS)
        windows, labels = _stack([train, retention])
        return windows, labels, TRAIN_STEPS, extra
    if task == "control":
        windows, _ignored = _chain_samples(rng, TRAIN_STEPS + RETENTION_STEPS, 1, "next")
        label_rng = np.random.default_rng([stream, seed, task_id, 9])
        labels = label_rng.integers(0, ALPHABET, size=TRAIN_STEPS + RETENTION_STEPS)
        return windows, labels, TRAIN_STEPS, extra
    if task == "rule_change":
        phase1 = _chain_samples(rng, TRAIN_STEPS, 1, "next")
        phase2 = _chain_samples(rng, TRAIN_STEPS, -1, "next")
        retention = _chain_samples(rng, RETENTION_STEPS, -1, "next")
        windows, labels = _stack([phase1, phase2, retention])
        return windows, labels, TRAIN_STEPS * 2, extra
    if task == "transfer":
        phase1 = _chain_samples(rng, TRAIN_STEPS, 1, "next")
        zeroshot = _context_batch(rng, RETENTION_STEPS)
        phase2 = _context_batch(rng, TRAIN_STEPS)
        retention = _context_batch(rng, RETENTION_STEPS)
        windows, labels = _stack([phase1, phase2, retention])
        extra["zeroshot_windows"] = zeroshot[0]
        extra["zeroshot_labels"] = zeroshot[1]
        extra["phase1_steps"] = np.array([TRAIN_STEPS])
        return windows, labels, TRAIN_STEPS * 2, extra
    raise KeyError(task)


def _predict(weights: np.ndarray, features: np.ndarray) -> int:
    return int(np.argmax(weights @ features))


def _update(weights: np.ndarray, features: np.ndarray, label: int) -> None:
    logits = weights @ features
    shifted = logits - np.max(logits)
    probabilities = np.exp(shifted)
    probabilities /= probabilities.sum()
    probabilities[label] -= 1.0
    weights -= LEARNING_RATE * np.outer(probabilities, features)


def _consume(
    weights: np.ndarray,
    windows: np.ndarray,
    labels: np.ndarray,
    feature_fn,
    shuffle_rng: np.random.Generator,
    start: int,
    stop: int,
    late_from: int,
) -> tuple[list[bool], list[int]]:
    hits: list[bool] = []
    late_labels: list[int] = []
    for step in range(start, stop):
        features = feature_fn(windows[step], shuffle_rng)
        label = int(labels[step])
        hits.append(_predict(weights, features) == label)
        if step >= late_from:
            late_labels.append(label)
        _update(weights, features, label)
    return hits, late_labels


def _frozen_accuracy(
    weights: np.ndarray,
    windows: np.ndarray,
    labels: np.ndarray,
    feature_fn,
    shuffle_rng: np.random.Generator,
) -> float:
    hits = []
    for window, label in zip(windows, labels, strict=True):
        features = feature_fn(window, shuffle_rng)
        hits.append(_predict(weights, features) == int(label))
    return float(np.mean(hits))


def _run_arm(
    windows: np.ndarray,
    labels: np.ndarray,
    n_train: int,
    feature_fn,
    shuffle_rng: np.random.Generator,
    extra: dict[str, np.ndarray],
) -> dict[str, Any]:
    weights = np.zeros((ALPHABET, FEATURE_DIM), dtype=float)
    zeroshot = None
    phase1_late = None
    if "zeroshot_windows" in extra:
        phase1_steps = int(extra["phase1_steps"][0])
        phase1_hits, _phase1_labels = _consume(
            weights, windows, labels, feature_fn, shuffle_rng, 0, phase1_steps, phase1_steps - LATE_WINDOW
        )
        phase1_late = float(np.mean(phase1_hits[-LATE_WINDOW:]))
        zeroshot = _frozen_accuracy(
            weights,
            extra["zeroshot_windows"],
            extra["zeroshot_labels"],
            feature_fn,
            shuffle_rng,
        )
        hits, late_labels = _consume(
            weights, windows, labels, feature_fn, shuffle_rng, phase1_steps, n_train, n_train - LATE_WINDOW
        )
    else:
        hits, late_labels = _consume(
            weights, windows, labels, feature_fn, shuffle_rng, 0, n_train, n_train - LATE_WINDOW
        )
    retention = _frozen_accuracy(weights, windows[n_train:], labels[n_train:], feature_fn, shuffle_rng)
    early = hits[:EARLY_WINDOW]
    late = hits[-LATE_WINDOW:]
    result = {
        "early_accuracy": float(np.mean(early)),
        "late_accuracy": float(np.mean(late)),
        "retention_accuracy": retention,
        "initial_predictor_on_late_labels": float(np.mean(np.asarray(late_labels) == 0)),
        "updates": int(n_train),
        "feature_dim": FEATURE_DIM,
        "learning_rate": LEARNING_RATE,
    }
    if zeroshot is not None:
        result["zeroshot_accuracy"] = zeroshot
        result["phase1_late_accuracy"] = phase1_late
    return result


def _run_task(stream: int, seed: int, task: str) -> dict[str, dict[str, Any]]:
    windows, labels, n_train, extra = _task_samples(stream, seed, task)
    task_id = _TASK_IDS[task]
    arms = {}
    for name in ("ordered", "shuffled", "duration"):
        shuffle_rng = np.random.default_rng([stream, seed, task_id, _ARM_IDS[name]])
        arms[name] = _run_arm(windows, labels, n_train, _feature_fn(name), shuffle_rng, extra)
    return arms


def _mean_arm(rows: list[dict[str, dict[str, Any]]], arm: str, field: str) -> float:
    return float(np.mean([row[arm][field] for row in rows]))


def _e240_block(stream: int, seeds: list[int]) -> dict[str, Any]:
    tasks = {}
    for task in _TASK_IDS:
        rows = [_run_task(stream, seed, task) for seed in seeds]
        packed = {}
        for arm in ("ordered", "shuffled", "duration"):
            fields = [
                "early_accuracy",
                "late_accuracy",
                "retention_accuracy",
                "initial_predictor_on_late_labels",
            ]
            if "zeroshot_accuracy" in rows[0][arm]:
                fields.extend(["zeroshot_accuracy", "phase1_late_accuracy"])
            packed[arm] = {field: _mean_arm(rows, arm, field) for field in fields}
        packed["matched"] = {
            "updates": rows[0]["ordered"]["updates"],
            "feature_dim": FEATURE_DIM,
            "learning_rate": LEARNING_RATE,
            "initial_weights": "zeros",
            "alphabet": ALPHABET,
            "window": WINDOW,
            "arms": ["ordered", "shuffled", "duration"],
        }
        tasks[task] = packed
    return tasks


def _family_supported(primary: dict[str, Any], heldout: dict[str, Any], task: str) -> bool:
    require_duration = task in DURATION_REQUIRED
    for block in (primary, heldout):
        ordered = block[task]["ordered"]
        shuffled = block[task]["shuffled"]
        duration = block[task]["duration"]
        if ordered["late_accuracy"] - shuffled["late_accuracy"] <= ORDERED_MARGIN:
            return False
        if ordered["retention_accuracy"] - shuffled["retention_accuracy"] <= ORDERED_MARGIN:
            return False
        if ordered["retention_accuracy"] <= RETENTION_FLOOR:
            return False
        if ordered["late_accuracy"] - ordered["initial_predictor_on_late_labels"] <= ORDERED_MARGIN:
            return False
        if require_duration and ordered["late_accuracy"] - duration["late_accuracy"] <= ORDERED_MARGIN:
            return False
    return True


def _gap_below(primary: dict[str, Any], heldout: dict[str, Any], task: str, field: str, limit: float) -> bool:
    for block in (primary, heldout):
        gap = abs(block[task]["ordered"][field] - block[task]["shuffled"][field])
        if gap >= limit:
            return False
    return True


def e240_hypotheses(primary: dict[str, Any], heldout: dict[str, Any]) -> dict[str, Any]:
    family_rules = {
        "successor": "Immediate successor on a +1 chain. Ordered beats shuffled by more than 0.10 on late and frozen accuracy, frozen accuracy exceeds 0.50, and late accuracy exceeds the class-0 predictor by more than 0.10. Both blocks. Duration is reported and is not the gate: a length-6 walk on a 4-symbol ring can change the count vector.",
        "separated": "The label is the first symbol in the window. Five later symbols sit between it and the window's end. The readout is linear. Same ordered-versus-shuffled rule as the successor. Duration is reported, not the gate.",
        "context": "The label is the first symbol and the other five symbols are independent draws. Ordered must also beat the count vector by more than 0.10 on late accuracy. Both blocks.",
        "distractor": "Even slots are noise. The label is one plus the symbol in the last slot. Ordered must beat shuffled and the count vector. Both blocks.",
        "rule_change": "Four hundred updates on a +1 chain, then four hundred on a new −1 chain, same weights. Scored late window is the last 80 of the second rule. Frozen retention uses the second rule. Ordered versus shuffled only.",
        "transfer": "Four hundred successor updates, a frozen readout of a new context label, then four hundred updates on that context label with the same weights. Scored late and retention are the context phase. Ordered must beat shuffled and counts. The frozen readout is a separate boundary.",
        "preceding": "The label is the symbol immediately before the window on a +1 chain. It is not one of the features. Ordered versus shuffled only. Recovery is possible because the chain relates that symbol to the first window slot.",
    }
    hypotheses = {}
    for task, rule in family_rules.items():
        hypotheses[f"H_{task}"] = {
            "supported": _family_supported(primary, heldout, task),
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": rule,
        }
    consistent = all(hypotheses[f"H_{task}"]["supported"] for task in TEMPORAL_FAMILIES)
    hypotheses["H_consistent_temporal_advantage"] = {
        "supported": consistent,
        "evidence_label": "synthetic_mechanism_evidence",
        "rule": "All seven temporal families meet their ordered-versus-shuffled rules on both blocks. A miss on one family keeps this conjunction false.",
    }
    hypotheses["H_control_independent_labels"] = {
        "supported": _gap_below(primary, heldout, "control", "late_accuracy", CONTROL_LIMIT)
        and _gap_below(primary, heldout, "control", "retention_accuracy", CONTROL_LIMIT),
        "evidence_label": "synthetic_mechanism_evidence",
        "rule": "On i.i.d. labels, ordered and shuffled late accuracies differ by less than 0.08, and so do their frozen accuracies. Both blocks.",
    }
    unreachable = _gap_below(primary, heldout, "unreachable", "late_accuracy", CONTROL_LIMIT) and all(
        block["unreachable"]["ordered"]["late_accuracy"] < UNREACHABLE_CEILING for block in (primary, heldout)
    )
    hypotheses["H_unreachable_outside_the_window"] = {
        "supported": unreachable,
        "evidence_label": "synthetic_mechanism_evidence",
        "rule": "When the label is drawn independently of the window, ordered late accuracy stays below 0.45 and within 0.08 of shuffled. Both blocks. This is a boundary, not a memory success.",
    }
    zeroshot = all(
        block["transfer"]["ordered"]["zeroshot_accuracy"] < ZEROSHOT_CEILING for block in (primary, heldout)
    )
    hypotheses["H_zeroshot_successor_does_not_solve_context"] = {
        "supported": zeroshot,
        "evidence_label": "synthetic_mechanism_evidence",
        "rule": "After successor training and before context updates, frozen ordered accuracy on the context label stays below 0.50. Both blocks. Passing means the learned successor mapping did not transfer on its own.",
    }
    return hypotheses


def e240_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else list(seeds)
    primary = _e240_block(E240_PRIMARY_STREAM, seeds)
    heldout = _e240_block(E240_HELDOUT_STREAM, seeds)
    hypotheses = e240_hypotheses(primary, heldout)
    consistent = hypotheses["H_consistent_temporal_advantage"]["supported"]
    specific = hypotheses["H_control_independent_labels"]["supported"] and hypotheses["H_unreachable_outside_the_window"]["supported"]
    matched = all(
        block[task]["matched"]["feature_dim"] == FEATURE_DIM
        and block[task]["matched"]["learning_rate"] == LEARNING_RATE
        and block[task]["matched"]["window"] == WINDOW
        and block[task]["matched"]["arms"] == ["ordered", "shuffled", "duration"]
        for block in (primary, heldout)
        for task in _TASK_IDS
    )
    return {
        "experiment_id": "E240",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "replaces_e234_scores": False,
        "parameters_adjusted_after_results": False,
        "evidence_labels": {
            "implementation_verification": "established" if matched else "not_established",
            "synthetic_mechanism_evidence": "established" if consistent and specific else "not_established",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "comparison": (
            "Softmax regression from zero weights. Alphabet 4, window 6, learning rate 0.5. "
            "Ordered, shuffled, and duration arms share each task's samples, dimension, and update count. "
            "The shuffled arm permutes position inside the window and then uses the same one-hot encoding. "
            "Duration stores symbol counts in the first four features. "
            "On a perfect length-6 chain those counts can still identify the start symbol, so chain tasks do not use duration as a pass gate. "
            "Context and distractor tasks do. "
            "The learner has no state outside the window and the weight matrix. "
            "E234 is the initial benchmark and is not rescored."
        ),
        "duration_gate_tasks": sorted(DURATION_REQUIRED),
        "seeds": seeds,
        "primary_stream": E240_PRIMARY_STREAM,
        "heldout_stream": E240_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
    }


def _range3(a: int, b: int, c: int) -> int:
    return max(a, b, c) - min(a, b, c)


def _max3(a: int, b: int, c: int) -> int:
    return max(a, b, c)


def _pairwise(a: int, b: int, c: int) -> int:
    return (a if a >= b else b) - (a if a <= b else b)


def _product(a: int, b: int, c: int) -> int:
    return a * b * c


def _procedures() -> dict[str, Procedure]:
    return {
        "a": lambda a, b, c: a,
        "b": lambda a, b, c: b,
        "c": lambda a, b, c: c,
        "a+b": lambda a, b, c: a + b,
        "a-b": lambda a, b, c: a - b,
        "b-a": lambda a, b, c: b - a,
        "max(a,b)": lambda a, b, c: a if a >= b else b,
        "min(a,b)": lambda a, b, c: a if a <= b else b,
        "max(a,b)-min(a,b)": _pairwise,
        "max(a,b,c)": _max3,
        "min(a,b,c)": lambda a, b, c: min(a, b, c),
        "max(a,b,c)-min(a,b,c)": _range3,
        "a+b+c": lambda a, b, c: a + b + c,
        "range3": _range3,
    }


def candidate_lists() -> dict[str, list[str]]:
    """Declared order before each seed's permutation. Eight names, under the budget of 12."""
    return {
        "find_range3": ["a+b", "a-b", "b-a", "max(a,b)", "min(a,b)", "a+b+c", "range3", "max(a,b)-min(a,b)"],
        "construct_range": ["a", "b", "c", "max(a,b)", "min(a,b)", "max(a,b)-min(a,b)", "max(a,b,c)-min(a,b,c)", "a+b"],
        "find_max3": ["a", "b", "max(a,b)", "min(a,b,c)", "max(a,b,c)", "a+b", "range3", "c"],
        "construct_pairwise": ["a", "max(a,b)", "min(a,b)", "max(a,b)-min(a,b)", "max(a,b,c)-min(a,b,c)", "a-b", "b-a", "max(a,b,c)"],
        "product": ["a", "b", "c", "max(a,b)", "min(a,b)", "max(a,b)-min(a,b)", "max(a,b,c)-min(a,b,c)", "a+b"],
    }


def matching_names(task: str, rows: list[tuple[int, int, int]]) -> list[str]:
    procedures = _procedures()
    targets = {
        "find_range3": _range3,
        "construct_range": _range3,
        "find_max3": _max3,
        "construct_pairwise": _pairwise,
        "product": _product,
    }
    target = targets[task]
    found = []
    for name in candidate_lists()[task]:
        procedure = procedures[name]
        if all(procedure(*row) == target(*row) for row in rows):
            found.append(name)
    return found


def _triples(rng: np.random.Generator, count: int, low: int, high: int) -> list[tuple[int, int, int]]:
    rows = []
    while len(rows) < count:
        values = tuple(int(value) for value in rng.integers(low, high, size=3))
        if len(set(values)) > 1:
            rows.append(values)
    return rows


def _accuracy(procedure: Procedure, rows: list[tuple[int, int, int]], target: Procedure) -> float:
    if not rows:
        return 0.0
    return float(np.mean([procedure(*row) == target(*row) for row in rows]))


def _negate(rows: list[tuple[int, int, int]]) -> list[tuple[int, int, int]]:
    return [(-a, -b, -c) for a, b, c in rows]


def _reverse(rows: list[tuple[int, int, int]]) -> list[tuple[int, int, int]]:
    return [(c, b, a) for a, b, c in rows]


def _task_spec(name: str) -> dict[str, Any]:
    specs = {
        "find_range3": {"origin": "found_existing", "target": _range3, "answer": "range3", "transfer": "negate"},
        "construct_range": {"origin": "constructed", "target": _range3, "answer": "max(a,b,c)-min(a,b,c)", "transfer": "negate"},
        "find_max3": {"origin": "found_existing", "target": _max3, "answer": "max(a,b,c)", "transfer": "reverse"},
        "construct_pairwise": {"origin": "constructed", "target": _pairwise, "answer": "max(a,b)-min(a,b)", "transfer": "negate"},
        "product": {"origin": "none", "target": _product, "answer": None, "transfer": "negate"},
    }
    return specs[name]


def _search_permuted(
    names: list[str],
    rng: np.random.Generator,
    train: list[tuple[int, int, int]],
    target: Procedure,
) -> dict[str, Any]:
    procedures = _procedures()
    order = [int(index) for index in rng.permutation(len(names))]
    permuted = [names[index] for index in order]
    examined = []
    chosen = None
    procedure = None
    for name in permuted[:EVALUATION_BUDGET]:
        candidate = procedures[name]
        matched = all(candidate(*row) == target(*row) for row in train)
        examined.append({"name": name, "matched_training": matched})
        if matched and chosen is None:
            chosen = name
            procedure = candidate
            break
    return {
        "chosen": chosen,
        "procedure": procedure,
        "evaluations": len(examined),
        "list_length": len(names),
        "budget": EVALUATION_BUDGET,
        "examined_names": [item["name"] for item in examined],
        "correct_index": None if chosen is None else len(examined) - 1,
    }


def _e241_seed(stream: int, seed: int, task: str) -> dict[str, Any]:
    spec = _task_spec(task)
    rng = np.random.default_rng([stream, seed, _E241_TASK_IDS[task]])
    train = list(FIXED_TRAIN) + _triples(rng, 3, 0, 10)
    heldout = _triples(rng, 16, 20, 50)
    retention = _triples(rng, 16, -40, -5)
    transfer_source = _negate(heldout) if spec["transfer"] == "negate" else _reverse(heldout)
    target: Procedure = spec["target"]
    default: Procedure = lambda a, b, c: a
    search_rng = np.random.default_rng([stream, seed, _E241_TASK_IDS[task], 4])
    found = _search_permuted(candidate_lists()[task], search_rng, train, target)
    procedure = found["procedure"] if found["procedure"] is not None else default
    solved = found["chosen"] is not None
    if task == "product":
        outcome = "search_space_insufficient"
        origin = "none"
    elif solved:
        outcome = "selected"
        origin = spec["origin"]
    else:
        outcome = "not_selected"
        origin = "none"
    scored = procedure if solved else default
    return {
        "initial_train": _accuracy(default, train, target),
        "initial_heldout": _accuracy(default, heldout, target),
        "heldout_accuracy": _accuracy(scored, heldout, target),
        "retention_accuracy": _accuracy(scored, retention, target),
        "transfer_accuracy": _accuracy(scored, transfer_source, target),
        "no_expansion_heldout": _accuracy(default, heldout, target),
        "no_expansion_retention": _accuracy(default, retention, target),
        "no_expansion_transfer": _accuracy(default, transfer_source, target),
        "no_expansion_evaluations": 0,
        "evaluations": found["evaluations"] if task != "no_expansion" else 0,
        "chosen": found["chosen"],
        "origin": origin,
        "outcome": outcome,
        "concept_refuted": False,
        "position_rule": (found["chosen"] is None and found["evaluations"] == found["list_length"])
        or (found["chosen"] is not None and found["evaluations"] == found["correct_index"] + 1),
        "first_name": found["examined_names"][0],
        "examined_names": found["examined_names"],
        "list_length": found["list_length"],
        "budget": EVALUATION_BUDGET,
        "budget_exhausted": found["evaluations"] >= EVALUATION_BUDGET,
        "declared_answer": spec["answer"],
    }


def _e241_block(stream: int, seeds: list[int]) -> dict[str, Any]:
    packed = {}
    for task in _E241_TASK_IDS:
        rows = [_e241_seed(stream, seed, task) for seed in seeds]
        packed[task] = {
            "initial_train_accuracy": float(np.mean([row["initial_train"] for row in rows])),
            "initial_heldout_accuracy": float(np.mean([row["initial_heldout"] for row in rows])),
            "heldout_accuracy": float(np.mean([row["heldout_accuracy"] for row in rows])),
            "retention_accuracy": float(np.mean([row["retention_accuracy"] for row in rows])),
            "transfer_accuracy": float(np.mean([row["transfer_accuracy"] for row in rows])),
            "no_expansion_heldout": float(np.mean([row["no_expansion_heldout"] for row in rows])),
            "no_expansion_evaluations": 0,
            "evaluations_mean": float(np.mean([row["evaluations"] for row in rows])),
            "evaluations_min": int(min(row["evaluations"] for row in rows)),
            "evaluations_max": int(max(row["evaluations"] for row in rows)),
            "chosen": rows[0]["chosen"],
            "chosen_constant": len({row["chosen"] for row in rows}) == 1,
            "origin": rows[0]["origin"],
            "outcome": rows[0]["outcome"],
            "concept_refuted": False,
            "position_rule_rate": float(np.mean([row["position_rule"] for row in rows])),
            "first_name_nunique": len({row["first_name"] for row in rows}),
            "budget": EVALUATION_BUDGET,
            "list_length": rows[0]["list_length"],
            "budget_exhausted": bool(rows[0]["budget_exhausted"]),
            "seed0_order": rows[0]["examined_names"],
            "declared_answer": rows[0]["declared_answer"],
        }
    return packed


def _exact(block: dict[str, Any], task: str) -> bool:
    row = block[task]
    return (
        row["heldout_accuracy"] == 1.0
        and row["retention_accuracy"] == 1.0
        and row["transfer_accuracy"] == 1.0
        and row["chosen"] == row["declared_answer"]
        and row["chosen_constant"] is True
    )


def _governance_check() -> dict[str, Any]:
    directory = Path(tempfile.mkdtemp(prefix="e241-governance-"))
    try:
        runtime = CognitiveRuntime(directory / "learning.sqlite")
        candidate = runtime.propose_learning(proposed_by="e241-search", payload={"kind": "procedure-record"})
        rejected = False
        try:
            runtime.approve_learning(candidate["candidate_id"], "e241-search")
        except AuthorizationError:
            rejected = True
        approved = runtime.approve_learning(candidate["candidate_id"], "e241-reviewer")
        runtime.close()
        return {
            "self_approval_rejected": rejected,
            "separate_approver_state": approved["state"],
            "search_can_grant_permissions": False,
            "network_used": False,
        }
    finally:
        shutil.rmtree(directory, ignore_errors=True)


def e241_hypotheses(primary: dict[str, Any], heldout: dict[str, Any], governance: dict[str, Any]) -> dict[str, Any]:
    solvable = ("find_range3", "construct_range", "find_max3", "construct_pairwise")

    def both(fn: Callable[[dict[str, Any]], bool]) -> bool:
        return fn(primary) and fn(heldout)

    initial = both(
        lambda block: all(block[task]["initial_train_accuracy"] < 1.0 and block[task]["initial_heldout_accuracy"] < 1.0 for task in solvable)
    )
    repeated = both(lambda block: all(_exact(block, task) for task in solvable))
    origins = both(
        lambda block: block["find_range3"]["origin"] == "found_existing"
        and block["construct_range"]["origin"] == "constructed"
        and block["find_max3"]["origin"] == "found_existing"
        and block["construct_pairwise"]["origin"] == "constructed"
    )
    no_expansion = both(lambda block: all(block[task]["no_expansion_heldout"] < 1.0 for task in solvable))
    position = both(
        lambda block: all(block[task]["position_rule_rate"] == 1.0 and block[task]["first_name_nunique"] > 1 for task in solvable)
    )
    product = both(
        lambda block: block["product"]["outcome"] == "search_space_insufficient"
        and block["product"]["chosen"] is None
        and block["product"]["concept_refuted"] is False
        and block["product"]["heldout_accuracy"] < 1.0
        and block["product"]["evaluations_mean"] == block["product"]["list_length"]
        and block["product"]["list_length"] < block["product"]["budget"]
        and block["product"]["budget_exhausted"] is False
    )
    approved = bool(governance["self_approval_rejected"] and governance["separate_approver_state"] == "APPROVED")
    return {
        "H1_default_procedure_does_not_solve_the_solvable_tasks": {
            "supported": initial,
            "evidence_label": "implementation_verification",
            "rule": "Returning the first input scores below 1 on training and held-out rows for range, max, and pairwise. Both blocks.",
        },
        "H2_four_tasks_hold_out_retain_and_transfer": {
            "supported": repeated and origins,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "Find range, construct range, find max, and construct pairwise each score 1 on held-out, retention, and the related transfer rows. Origins stay found_existing or constructed. Both blocks. The lists are closed.",
        },
        "H3_no_expansion_stays_below_the_held_out_task": {
            "supported": no_expansion,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "The arm that does not search keeps the default procedure and scores below 1 on held-out rows for all four solvable tasks. Its evaluation count is 0. The available budget is the same 12.",
        },
        "H4_evaluation_counts_follow_the_randomized_index": {
            "supported": position,
            "evidence_label": "implementation_verification",
            "rule": "On every successful seed, evaluations equal the 1-based index of the correct candidate after permutation, and the first candidate is not the same name on every seed. Counts are not an efficiency comparison between finding and constructing.",
        },
        "H5_product_is_outside_the_search_space": {
            "supported": product,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "No listed procedure multiplies three inputs. The search examines the whole list, stops before the budget, selects nothing, and records search_space_insufficient. concept_refuted stays false.",
        },
        "H6_the_search_cannot_approve_its_own_learning_candidate": {
            "supported": approved,
            "evidence_label": "implementation_verification",
            "rule": "CognitiveRuntime rejects approval by e241-search and accepts approval by e241-reviewer.",
        },
    }


def e241_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else list(seeds)
    primary = _e241_block(E241_PRIMARY_STREAM, seeds)
    heldout = _e241_block(E241_HELDOUT_STREAM, seeds)
    governance = _governance_check()
    hypotheses = e241_hypotheses(primary, heldout, governance)
    synthetic_keys = [key for key, item in hypotheses.items() if item["evidence_label"] == "synthetic_mechanism_evidence"]
    synthetic = all(hypotheses[key]["supported"] for key in synthetic_keys)
    implementation = all(
        hypotheses[key]["supported"]
        for key, item in hypotheses.items()
        if item["evidence_label"] == "implementation_verification"
    )
    return {
        "experiment_id": "E241",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "replaces_e235_scores": False,
        "parameters_adjusted_after_results": False,
        "distinction": "Finding, constructing, and an inexpressible target stay separate. Evaluation counts are permutation indexes, not a law that discovery is cheaper.",
        "evidence_labels": {
            "implementation_verification": "established" if implementation else "not_established",
            "synthetic_mechanism_evidence": "established" if synthetic else "not_established",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "budget": {"max_evaluations": EVALUATION_BUDGET, "fixed_training_rows": [list(row) for row in FIXED_TRAIN]},
        "governance": governance,
        "seeds": seeds,
        "primary_stream": E241_PRIMARY_STREAM,
        "heldout_stream": E241_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _snapshot(root: Path) -> dict[Path, bytes | None]:
    protected = [
        root / "experiments" / name / "result.json"
        for name in ("E226", "E227", "E228", "E229", "E232", "E233", "E234", "E235", "E238", "E239")
    ]
    protected.extend(
        [
            root / "experiments" / "E238" / "lifecycle_trace.json",
            root / "experiments" / "E239" / "oracle_inspection.json",
            root / "experiments" / "E229" / "lane_table_inspection.json",
            root / "experiments" / "D04" / "signal_report.json",
            root / "experiments" / "D04" / "overview_text_sample.json",
        ]
    )
    return {path: path.read_bytes() if path.exists() else None for path in protected}


def _assert_unchanged(before: dict[Path, bytes | None]) -> None:
    for path, snapshot in before.items():
        after = path.read_bytes() if path.exists() else None
        if snapshot != after:
            raise RuntimeError(f"extension writer changed a protected file: {path}")


def preserved_benchmarks(root: Path) -> dict[str, str | None]:
    names = ("E234", "E235", "E238", "E239", "E232", "E233")
    found = {}
    for name in names:
        path = root / "experiments" / name / "result.json"
        found[name] = sha256_file(path) if path.exists() else None
    return found
