"""E247 through E250. Rules fixed before the suites are interpreted.

E247 separates local order, window length at a fixed parameter count, and
transfer. E240 is not retuned. E248 composes primitives instead of searching
a list of finished procedures. E241 is not retuned. The search does not
approve itself.

E249 reads the Physarum geometry and, finding no edge list, summarizes the
workbook as a lane time series. E250 records which Chara metadata each trace
actually contains. Unknown units stay unknown. No event count is produced.
"""

from __future__ import annotations

import io
import json
import re
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

from aia_research.data_experiments import (
    D04_EXPECTED_SHA,
    D19_EXPECTED_SHA,
    D19_MEMBER_MASK,
    D19_MEMBER_README,
    D19_MEMBER_TABLE,
    D19_MEMBER_XVK,
    classical_membrane_mV,
)
from aia_research.hashing import sha256_file
from aia_research.runtime import AuthorizationError, CognitiveRuntime
from aia_research.signals import inspect_chara_zip

PRIMARY_SEEDS = list(range(20))

ALPHABET = 4
CONTEXT_SLOTS = 8
FEATURE_DIM = CONTEXT_SLOTS * ALPHABET
LEARNING_RATE = 0.5
TRAIN_STEPS = 200
RETENTION_STEPS = 80
LATE_WINDOW = 40
BASE_WINDOW = 6
BASE_FIDELITY = 0.85
BASE_WALK = 24
ORDER_MARGIN = 0.08
TRANSITION_MARGIN = 0.05
RETENTION_MARGIN = 0.05
LAG_GAIN = 0.20
COPY_CEILING = 0.10
COPY_FLOOR = 0.80
SHORT_LAG_CEILING = 0.40
TRANSFER_FLOOR = 0.70
INVERSE_CEILING = 0.45
E247_PRIMARY_STREAM = 247
E247_HELDOUT_STREAM = 2470
_TEMPORAL_ARMS = ("order", "symbol_count", "transition", "shuffled")

BUDGET = 64
E248_PRIMARY_STREAM = 248
E248_HELDOUT_STREAM = 2480
PAIRS = ((0, 1), (1, 0), (0, 2), (2, 0), (1, 2), (2, 1))
OPS = ("add", "sub", "min", "max", "mul")
FIXED_TRAIN = (
    (2, 3, 4),
    (1, 4, 2),
    (0, 5, 2),
    (3, 3, 3),
    (4, 1, 2),
    (5, 2, 2),
    (6, 1, 1),
    (7, 2, 1),
    (5, 5, 1),
    (0, 9, 1),
)
PROBE_LOW = -1
PROBE_HIGH = 5
_TASKS = ("add2", "max2", "abs2", "product3", "range3", "modulo3")

D19_ZIP = Path("data/raw/D19/Image_processing_and_Lane_states_extraction-main.zip")
D04_ZIP = Path("data/raw/D04/1_raw_data.zip")
MEDIA_SUFFIXES = {".bmp", ".mov", ".mp4", ".avi", ".png", ".jpg"}
GRAPH_TOKENS = ("networkx", "adjacency", "edge_list", "add_edge", "neighbor")
HEADER_TOKENS = ("offset", "kcl", "classical", "convention", "mv")


def _order_features(window: np.ndarray) -> np.ndarray:
    features = np.zeros(FEATURE_DIM, dtype=float)
    start = CONTEXT_SLOTS - len(window)
    if start < 0:
        window = window[-CONTEXT_SLOTS:]
        start = 0
    for offset, symbol in enumerate(window):
        features[(start + offset) * ALPHABET + int(symbol)] = 1.0
    return features


def _count_features(window: np.ndarray) -> np.ndarray:
    features = np.zeros(FEATURE_DIM, dtype=float)
    for symbol in window:
        features[int(symbol)] += 1.0
    return features


def _transition_features(window: np.ndarray) -> np.ndarray:
    features = np.zeros(FEATURE_DIM, dtype=float)
    for left, right in zip(window[:-1], window[1:]):
        features[int(left) * ALPHABET + int(right)] += 1.0
    return features


def _features(window: np.ndarray, arm: str, rng: np.random.Generator) -> np.ndarray:
    if arm == "shuffled":
        window = np.array(window, copy=True)
        rng.shuffle(window)
        return _order_features(window)
    if arm == "order":
        return _order_features(window)
    if arm == "symbol_count":
        return _count_features(window)
    if arm == "transition":
        return _transition_features(window)
    raise KeyError(arm)


def _update(weights: np.ndarray, features: np.ndarray, label: int) -> None:
    logits = weights @ features
    shifted = logits - np.max(logits)
    probabilities = np.exp(shifted)
    probabilities /= np.sum(probabilities)
    probabilities[int(label)] -= 1.0
    weights -= LEARNING_RATE * np.outer(probabilities, features)


def _online(windows: np.ndarray, labels: np.ndarray, arm: str, seed: int) -> tuple[np.ndarray, float]:
    weights = np.zeros((ALPHABET, FEATURE_DIM), dtype=float)
    rng = np.random.default_rng([seed, 17 if arm == "shuffled" else 3])
    hits = np.zeros(len(labels), dtype=bool)
    for step in range(len(labels)):
        features = _features(windows[step], arm, rng)
        hits[step] = int(np.argmax(weights @ features)) == int(labels[step])
        _update(weights, features, int(labels[step]))
    return weights, float(np.mean(hits[-LATE_WINDOW:]))


def _frozen(weights: np.ndarray, windows: np.ndarray, labels: np.ndarray, arm: str, seed: int) -> float:
    rng = np.random.default_rng([seed, 19 if arm == "shuffled" else 5])
    hits = 0
    for step in range(len(labels)):
        features = _features(windows[step], arm, rng)
        hits += int(np.argmax(weights @ features)) == int(labels[step])
    return float(hits / len(labels)) if len(labels) else 0.0


def _walk(rng: np.random.Generator, length: int, fidelity: float, step: int, biased: bool) -> np.ndarray:
    sequence = np.empty(length, dtype=int)
    sequence[0] = int(rng.integers(0, ALPHABET))
    for index in range(1, length):
        if biased and float(rng.random()) < 0.70:
            sequence[index] = 0
        elif float(rng.random()) < fidelity:
            sequence[index] = (int(sequence[index - 1]) + step) % ALPHABET
        else:
            sequence[index] = int(rng.integers(0, ALPHABET))
    return sequence


def _successor_examples(
    rng: np.random.Generator,
    count: int,
    window: int,
    fidelity: float,
    step: int,
    biased: bool,
    walk_length: int,
) -> tuple[np.ndarray, np.ndarray]:
    if walk_length < window + 1:
        raise ValueError("walk_length must hold the window and the label")
    windows = np.empty((count, window), dtype=int)
    labels = np.empty(count, dtype=int)
    for index in range(count):
        sequence = _walk(rng, walk_length, fidelity, step, biased)
        labels[index] = int(sequence[-1])
        windows[index] = sequence[-(window + 1) : -1]
    return windows, labels


def _lag_examples(rng: np.random.Generator, count: int, window: int, lag: int) -> tuple[np.ndarray, np.ndarray]:
    """I.i.d. symbols. The label sits inside the window only when lag is small enough."""
    span = CONTEXT_SLOTS + lag + 2
    windows = np.empty((count, window), dtype=int)
    labels = np.empty(count, dtype=int)
    for index in range(count):
        sequence = rng.integers(0, ALPHABET, size=span)
        end = span - 1
        windows[index] = sequence[end - window : end]
        labels[index] = int(sequence[end - 1 - lag])
    return windows, labels


def _fit_pair(train: tuple[np.ndarray, np.ndarray], retention: tuple[np.ndarray, np.ndarray], arm: str, seed: int) -> dict[str, float]:
    weights, late = _online(train[0], train[1], arm, seed)
    return {"late_accuracy": late, "retention_accuracy": _frozen(weights, retention[0], retention[1], arm, seed)}


def _successor_condition(
    stream: int,
    seeds: list[int],
    fidelity: float,
    biased: bool,
    walk_length: int,
    condition_id: int,
) -> dict[str, Any]:
    packed = {arm: {"late": [], "retention": []} for arm in _TEMPORAL_ARMS}
    for seed in seeds:
        rng = np.random.default_rng([stream, seed, condition_id])
        train = _successor_examples(rng, TRAIN_STEPS, BASE_WINDOW, fidelity, 1, biased, walk_length)
        retention = _successor_examples(rng, RETENTION_STEPS, BASE_WINDOW, fidelity, 1, biased, walk_length)
        for arm in _TEMPORAL_ARMS:
            scored = _fit_pair(train, retention, arm, seed)
            packed[arm]["late"].append(scored["late_accuracy"])
            packed[arm]["retention"].append(scored["retention_accuracy"])
    return {
        arm: {
            "late_accuracy": float(np.mean(values["late"])),
            "retention_accuracy": float(np.mean(values["retention"])),
        }
        for arm, values in packed.items()
    }


def _lag_condition(stream: int, seeds: list[int], lag: int, condition_id: int) -> dict[str, Any]:
    packed = {window: {"late": [], "retention": []} for window in (2, 4, 8)}
    for seed in seeds:
        rng = np.random.default_rng([stream, seed, condition_id, lag])
        generated = {window: (
            _lag_examples(rng, TRAIN_STEPS, window, lag),
            _lag_examples(rng, RETENTION_STEPS, window, lag),
        ) for window in (2, 4, 8)}
        for window, (train, retention) in generated.items():
            scored = _fit_pair(train, retention, "order", seed)
            packed[window]["late"].append(scored["late_accuracy"])
            packed[window]["retention"].append(scored["retention_accuracy"])
    return {
        f"window_{window}": {
            "late_accuracy": float(np.mean(values["late"])),
            "retention_accuracy": float(np.mean(values["retention"])),
        }
        for window, values in packed.items()
    }


def _transfer_condition(stream: int, seeds: list[int]) -> dict[str, Any]:
    rows = {arm: {"same": [], "inverse": []} for arm in ("order", "shuffled")}
    for seed in seeds:
        rng = np.random.default_rng([stream, seed, 30])
        train = _successor_examples(rng, TRAIN_STEPS, BASE_WINDOW, BASE_FIDELITY, 1, False, BASE_WALK)
        same = _successor_examples(rng, RETENTION_STEPS, BASE_WINDOW, BASE_FIDELITY, 1, False, BASE_WALK)
        inverse = _successor_examples(rng, RETENTION_STEPS, BASE_WINDOW, BASE_FIDELITY, -1, False, BASE_WALK)
        for arm in ("order", "shuffled"):
            weights, _late = _online(train[0], train[1], arm, seed)
            rows[arm]["same"].append(_frozen(weights, same[0], same[1], arm, seed))
            rows[arm]["inverse"].append(_frozen(weights, inverse[0], inverse[1], arm, seed))
    return {
        arm: {"same_rule": float(np.mean(values["same"])), "inverse_rule": float(np.mean(values["inverse"]))}
        for arm, values in rows.items()
    }


def _gap(block: dict[str, Any], left: str, right: str, field: str = "late_accuracy") -> float:
    return block[left][field] - block[right][field]


def e247_hypotheses(primary: dict[str, Any], heldout: dict[str, Any]) -> dict[str, Any]:
    def base_gap(block: dict[str, Any]) -> bool:
        base = block["successor_base"]
        late = (
            _gap(base, "order", "symbol_count") >= ORDER_MARGIN
            and _gap(base, "order", "shuffled") >= ORDER_MARGIN
            and _gap(base, "order", "transition") >= TRANSITION_MARGIN
        )
        retained = (
            _gap(base, "order", "symbol_count", "retention_accuracy") >= RETENTION_MARGIN
            and _gap(base, "order", "shuffled", "retention_accuracy") >= RETENTION_MARGIN
        )
        return late and retained

    def context(block: dict[str, Any]) -> bool:
        copy = block["copy_last"]
        lag = block["lag5"]
        copy_ok = copy["window_2"]["late_accuracy"] >= COPY_FLOOR and (
            copy["window_8"]["late_accuracy"] - copy["window_2"]["late_accuracy"] <= COPY_CEILING
        )
        lag_ok = lag["window_2"]["late_accuracy"] <= SHORT_LAG_CEILING and (
            lag["window_8"]["late_accuracy"] >= lag["window_2"]["late_accuracy"] + LAG_GAIN
        )
        return copy_ok and lag_ok

    def transfer(block: dict[str, Any]) -> bool:
        row = block["transfer"]
        return (
            row["order"]["same_rule"] >= TRANSFER_FLOOR
            and row["order"]["same_rule"] >= row["shuffled"]["same_rule"] + ORDER_MARGIN
            and row["order"]["inverse_rule"] <= INVERSE_CEILING
        )

    def boundary_gap(block: dict[str, Any], name: str) -> bool:
        return _gap(block[name], "order", "shuffled") >= RETENTION_MARGIN

    boundary_names = ("fidelity_1", "fidelity_0.55", "biased", "walk_12", "walk_48")
    boundary = all(boundary_gap(block, name) for block in (primary, heldout) for name in boundary_names)
    return {
        "H1_local_order_beats_frequency_transition_and_shuffle": {
            "supported": base_gap(primary) and base_gap(heldout),
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "Successor label, fidelity 0.85, window 6, walk 24. The order arm's late accuracy exceeds symbol counts and shuffled windows by 0.08 and transition counts by 0.05. Retention keeps a 0.05 gap against symbol counts and shuffled windows. Same parameter count and update count. Both blocks.",
        },
        "H2_longer_window_helps_only_when_the_label_is_inside_it": {
            "supported": context(primary) and context(heldout),
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "Capacity is 8 slots by 4 symbols for every window. On an i.i.d. copy of the last symbol, window 2 reaches at least 0.80 and window 8 is not more than 0.10 above it. On a symbol five steps back, window 2 stays at or below 0.40 and window 8 leads it by at least 0.20. Both blocks.",
        },
        "H3_same_rule_sequences_transfer_and_the_inverse_rule_does_not": {
            "supported": transfer(primary) and transfer(heldout),
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "After successor training, a frozen readout on new successor walks reaches at least 0.70 and beats the shuffled arm by 0.08. The same weights on predecessor walks stay at or below 0.45. Both blocks.",
        },
        "H4_boundary_noise_bias_and_walk_length": {
            "supported": boundary,
            "evidence_label": "boundary_report",
            "rule": "The ordered-minus-shuffled late gap stays at least 0.05 at fidelity 1, fidelity 0.55, a 0.70 bias toward symbol 0, and walk lengths 12 and 48. This boundary does not decide the synthetic label. A miss is a condition, not a retune.",
        },
    }


def e247_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else list(seeds)

    def block(stream: int) -> dict[str, Any]:
        return {
            "successor_base": _successor_condition(stream, seeds, BASE_FIDELITY, False, BASE_WALK, 1),
            "fidelity_1": _successor_condition(stream, seeds, 1.0, False, BASE_WALK, 2),
            "fidelity_0.55": _successor_condition(stream, seeds, 0.55, False, BASE_WALK, 3),
            "biased": _successor_condition(stream, seeds, BASE_FIDELITY, True, BASE_WALK, 4),
            "walk_12": _successor_condition(stream, seeds, BASE_FIDELITY, False, 12, 5),
            "walk_48": _successor_condition(stream, seeds, BASE_FIDELITY, False, 48, 6),
            "copy_last": _lag_condition(stream, seeds, 0, 7),
            "lag5": _lag_condition(stream, seeds, 5, 8),
            "transfer": _transfer_condition(stream, seeds),
        }

    primary = block(E247_PRIMARY_STREAM)
    heldout = block(E247_HELDOUT_STREAM)
    hypotheses = e247_hypotheses(primary, heldout)
    synthetic = all(item["supported"] for item in hypotheses.values() if item["evidence_label"] == "synthetic_mechanism_evidence")
    return {
        "experiment_id": "E247",
        "follows": "E240",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "replaces_e240_scores": False,
        "parameters_adjusted_after_results": False,
        "evidence_labels": {
            "implementation_verification": "not_applicable",
            "synthetic_mechanism_evidence": "established" if synthetic else "not_established",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "comparison": (
            "Four arms share each draw, the update count, and a weight matrix of shape 4 by 32. "
            "Order features are right-aligned one-hots in eight slots. Symbol counts ignore order. "
            "Transition counts are adjacent pairs. Shuffled order features permute each window. "
            "Window-length arms use the same eight slots, so a shorter window leaves the left slots at zero. "
            "This does not choose a temporal-memory architecture."
        ),
        "constants": {
            "alphabet": ALPHABET,
            "feature_dim": FEATURE_DIM,
            "train_steps": TRAIN_STEPS,
            "retention_steps": RETENTION_STEPS,
            "late_window": LATE_WINDOW,
            "learning_rate": LEARNING_RATE,
            "base_window": BASE_WINDOW,
            "base_fidelity": BASE_FIDELITY,
            "base_walk": BASE_WALK,
        },
        "seeds": seeds,
        "primary_stream": E247_PRIMARY_STREAM,
        "heldout_stream": E247_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
    }


def iter_programs():
    """Breadth of composition. Conditionals, then pair operations, then one nesting."""
    for left, right in PAIRS:
        yield ("if", ("lt", ("var", left), ("var", right)), ("sub", ("var", right), ("var", left)), ("sub", ("var", left), ("var", right)))
        yield ("if", ("lt", ("var", left), ("var", right)), ("sub", ("var", left), ("var", right)), ("sub", ("var", right), ("var", left)))
    for op in OPS:
        for left, right in PAIRS:
            yield ("bin", op, ("var", left), ("var", right))
    for outer in OPS:
        for inner in OPS:
            for left, right in PAIRS:
                leftover = 3 - left - right
                yield ("bin", outer, ("bin", inner, ("var", left), ("var", right)), ("var", leftover))
                yield ("bin", outer, ("var", leftover), ("bin", inner, ("var", left), ("var", right)))


def evaluate_program(program: tuple, a: int, b: int, c: int) -> int:
    kind = program[0]
    if kind == "var":
        return (a, b, c)[program[1]]
    if kind == "lt":
        return 1 if evaluate_program(program[1], a, b, c) < evaluate_program(program[2], a, b, c) else 0
    if kind == "sub":
        return evaluate_program(program[1], a, b, c) - evaluate_program(program[2], a, b, c)
    if kind == "if":
        branch = program[2] if evaluate_program(program[1], a, b, c) else program[3]
        return evaluate_program(branch, a, b, c)
    if kind == "bin":
        left = evaluate_program(program[2], a, b, c)
        right = evaluate_program(program[3], a, b, c)
        op = program[1]
        if op == "add":
            return left + right
        if op == "sub":
            return left - right
        if op == "mul":
            return left * right
        if op == "min":
            return left if left < right else right
        if op == "max":
            return left if left > right else right
    raise KeyError(kind)


def _target(name: str) -> Callable[[int, int, int], int]:
    if name == "add2":
        return lambda a, b, c: a + b
    if name == "max2":
        return lambda a, b, c: a if a > b else b
    if name == "abs2":
        return lambda a, b, c: abs(a - b)
    if name == "product3":
        return lambda a, b, c: a * b * c
    if name == "range3":
        return lambda a, b, c: max(a, b, c) - min(a, b, c)
    if name == "modulo3":
        return lambda a, b, _c: a % 3
    raise KeyError(name)


def _probe_rows() -> list[tuple[int, int, int]]:
    rows = []
    for a in range(PROBE_LOW, PROBE_HIGH):
        for b in range(PROBE_LOW, PROBE_HIGH):
            for c in range(PROBE_LOW, PROBE_HIGH):
                rows.append((a, b, c))
    return rows


def language_contains(name: str, programs: list[tuple] | None = None) -> bool:
    target = _target(name)
    rows = _probe_rows()
    programs = list(iter_programs()) if programs is None else programs
    return any(all(evaluate_program(program, *row) == target(*row) for row in rows) for program in programs)


def program_index(predicate: Callable[[tuple], bool]) -> int | None:
    for index, program in enumerate(iter_programs()):
        if predicate(program):
            return index
    return None


def _catalog() -> list[tuple[str, Callable[[int, int, int], int]]]:
    return [
        ("add2", _target("add2")),
        ("max2", _target("max2")),
        ("min2", lambda a, b, _c: a if a < b else b),
        ("sub2", lambda a, b, _c: a - b),
        ("first", lambda a, _b, _c: a),
        ("second", lambda _a, b, _c: b),
        ("zero", lambda _a, _b, _c: 0),
        ("sum3", lambda a, b, c: a + b + c),
    ]


def _triples(rng: np.random.Generator, count: int, low: int, high: int) -> list[tuple[int, int, int]]:
    return [tuple(int(value) for value in rng.integers(low, high, size=3)) for _ in range(count)]


def _holds_callable(fn: Callable[[int, int, int], int], rows: list[tuple[int, int, int]], target: Callable) -> bool:
    return all(fn(*row) == target(*row) for row in rows)


def _accuracy(fn: Callable[[int, int, int], int], rows: list[tuple[int, int, int]], target: Callable) -> float:
    if not rows:
        return 0.0
    return float(np.mean([fn(*row) == target(*row) for row in rows]))


def _evaluator_program(program: tuple, rows: list[tuple[int, int, int]], target: Callable) -> bool:
    return all(evaluate_program(program, *row) == target(*row) for row in rows)


def _search_catalog(rng: np.random.Generator, train: list[tuple[int, int, int]], target: Callable) -> dict[str, Any]:
    catalog = _catalog()
    order = [catalog[int(index)] for index in rng.permutation(len(catalog))]
    examined = []
    chosen = None
    procedure = None
    for name, fn in order:
        if len(examined) >= BUDGET:
            break
        matched = _holds_callable(fn, train, target)
        examined.append(name)
        if matched:
            chosen = name
            procedure = fn
            break
    return {
        "chosen": chosen,
        "procedure": procedure,
        "evaluations": len(examined),
        "list_length": len(catalog),
        "budget_exhausted": len(examined) >= BUDGET and chosen is None,
        "examined_names": examined,
    }


def _search_programs(train: list[tuple[int, int, int]], target: Callable, programs: list[tuple]) -> dict[str, Any]:
    examined = 0
    chosen = None
    tree = None
    for program in programs:
        if examined >= BUDGET:
            break
        examined += 1
        if _evaluator_program(program, train, target):
            chosen = program
            tree = program
            break
    outcome = "selected" if chosen is not None else ("budget_exhausted" if examined >= BUDGET else "search_space_insufficient")
    return {"chosen": chosen, "tree": tree, "evaluations": examined, "outcome": outcome, "search_sets_approved": False}


def _rows_for(rng: np.random.Generator) -> dict[str, list[tuple[int, int, int]]]:
    train = list(FIXED_TRAIN) + _triples(rng, 4, 0, 10)
    heldout = _triples(rng, 16, 20, 50)
    retention = _triples(rng, 16, -40, -5)
    transfer = [(-a, -b, -c) for a, b, c in heldout]
    return {"train": train, "heldout": heldout, "retention": retention, "transfer": transfer}


def _score_callable(fn: Callable, rows: dict[str, list], target: Callable) -> dict[str, float]:
    return {
        "heldout_accuracy": _accuracy(fn, rows["heldout"], target),
        "retention_accuracy": _accuracy(fn, rows["retention"], target),
        "transfer_accuracy": _accuracy(fn, rows["transfer"], target),
    }


def _e248_seed(stream: int, seed: int, task: str, programs: list[tuple], expressed: bool) -> dict[str, Any]:
    rng = np.random.default_rng([stream, seed, _TASKS.index(task) + 1])
    rows = _rows_for(rng)
    target = _target(task)
    default = lambda a, _b, _c: a
    catalog = _search_catalog(np.random.default_rng([stream, seed, _TASKS.index(task) + 1, 4]), rows["train"], target)
    constructed = _search_programs(rows["train"], target, programs)
    catalog_fn = catalog["procedure"] if catalog["procedure"] is not None else default
    construct_fn = (lambda a, b, c, program=constructed["tree"]: evaluate_program(program, a, b, c)) if constructed["tree"] is not None else default
    catalog_scores = _score_callable(catalog_fn, rows, target)
    construct_scores = _score_callable(construct_fn, rows, target)
    expansion_scores = _score_callable(default, rows, target)
    if catalog["chosen"] is None:
        catalog_outcome = "not_in_catalog"
    else:
        catalog_outcome = "selected"
    return {
        "retrieval_chosen": catalog["chosen"],
        "retrieval_outcome": catalog_outcome,
        "retrieval_evaluations": catalog["evaluations"],
        "retrieval_list_length": catalog["list_length"],
        "retrieval_budget_exhausted": catalog["budget_exhausted"],
        "retrieval_first": catalog["examined_names"][0],
        "retrieval_heldout": catalog_scores["heldout_accuracy"],
        "retrieval_retention": catalog_scores["retention_accuracy"],
        "retrieval_transfer": catalog_scores["transfer_accuracy"],
        "construction_outcome": constructed["outcome"],
        "construction_evaluations": constructed["evaluations"],
        "construction_tree": None if constructed["tree"] is None else str(constructed["tree"]),
        "construction_heldout": construct_scores["heldout_accuracy"],
        "construction_retention": construct_scores["retention_accuracy"],
        "construction_transfer": construct_scores["transfer_accuracy"],
        "no_expansion_heldout": expansion_scores["heldout_accuracy"],
        "no_expansion_evaluations": 0,
        "language_contains": expressed,
        "concept_refuted": False,
        "search_sets_approved": False,
        "budget": BUDGET,
    }


def _e248_block(stream: int, seeds: list[int], programs: list[tuple], expressed: dict[str, bool]) -> dict[str, Any]:
    packed = {}
    for task in _TASKS:
        rows = [_e248_seed(stream, seed, task, programs, expressed[task]) for seed in seeds]
        packed[task] = {
            "retrieval_chosen": rows[0]["retrieval_chosen"],
            "retrieval_chosen_constant": len({row["retrieval_chosen"] for row in rows}) == 1,
            "retrieval_outcome": rows[0]["retrieval_outcome"],
            "retrieval_evaluations_mean": float(np.mean([row["retrieval_evaluations"] for row in rows])),
            "retrieval_evaluations_min": int(min(row["retrieval_evaluations"] for row in rows)),
            "retrieval_evaluations_max": int(max(row["retrieval_evaluations"] for row in rows)),
            "retrieval_list_length": rows[0]["retrieval_list_length"],
            "retrieval_budget_exhausted": rows[0]["retrieval_budget_exhausted"],
            "retrieval_first_nunique": len({row["retrieval_first"] for row in rows}),
            "retrieval_heldout": float(np.mean([row["retrieval_heldout"] for row in rows])),
            "retrieval_retention": float(np.mean([row["retrieval_retention"] for row in rows])),
            "retrieval_transfer": float(np.mean([row["retrieval_transfer"] for row in rows])),
            "construction_outcome": rows[0]["construction_outcome"],
            "construction_outcome_constant": len({row["construction_outcome"] for row in rows}) == 1,
            "construction_evaluations_mean": float(np.mean([row["construction_evaluations"] for row in rows])),
            "construction_tree": rows[0]["construction_tree"],
            "construction_tree_constant": len({row["construction_tree"] for row in rows}) == 1,
            "construction_heldout": float(np.mean([row["construction_heldout"] for row in rows])),
            "construction_retention": float(np.mean([row["construction_retention"] for row in rows])),
            "construction_transfer": float(np.mean([row["construction_transfer"] for row in rows])),
            "no_expansion_heldout": float(np.mean([row["no_expansion_heldout"] for row in rows])),
            "no_expansion_evaluations": 0,
            "language_contains": expressed[task],
            "concept_refuted": False,
            "search_sets_approved": False,
            "budget": BUDGET,
        }
    return packed


def _exact_retrieval(row: dict[str, Any], name: str) -> bool:
    return (
        row["retrieval_chosen"] == name
        and row["retrieval_outcome"] == "selected"
        and row["retrieval_heldout"] == 1.0
        and row["retrieval_retention"] == 1.0
        and row["retrieval_transfer"] == 1.0
        and row["retrieval_first_nunique"] > 1
        and row["retrieval_list_length"] < row["budget"]
    )


def _exact_construction(row: dict[str, Any]) -> bool:
    return (
        row["construction_outcome"] == "selected"
        and row["construction_outcome_constant"] is True
        and row["construction_tree_constant"] is True
        and row["construction_heldout"] == 1.0
        and row["construction_retention"] == 1.0
        and row["construction_transfer"] == 1.0
    )


def _budget_miss(row: dict[str, Any], contains: bool) -> bool:
    return (
        row["construction_outcome"] == "budget_exhausted"
        and row["construction_evaluations_mean"] == float(BUDGET)
        and row["language_contains"] is contains
        and row["concept_refuted"] is False
        and row["construction_heldout"] < 1.0
    )


def _governance() -> dict[str, Any]:
    directory = Path(tempfile.mkdtemp(prefix="e248-governance-"))
    try:
        runtime = CognitiveRuntime(directory / "learning.sqlite")
        candidate = runtime.propose_learning(proposed_by="e248-search", payload={"kind": "procedure-record"})
        rejected = False
        try:
            runtime.approve_learning(candidate["candidate_id"], "e248-search")
        except AuthorizationError:
            rejected = True
        approved = runtime.approve_learning(candidate["candidate_id"], "e248-reviewer")
        runtime.close()
        return {"self_approval_rejected": rejected, "separate_approver_state": approved["state"], "network_used": False}
    finally:
        shutil.rmtree(directory, ignore_errors=True)


def e248_hypotheses(primary: dict[str, Any], heldout: dict[str, Any], governance: dict[str, Any]) -> dict[str, Any]:
    def both(task: str, fn: Callable[[dict[str, Any]], bool]) -> bool:
        return fn(primary[task]) and fn(heldout[task])

    retrieval = both("add2", lambda row: _exact_retrieval(row, "add2")) and both("max2", lambda row: _exact_retrieval(row, "max2"))
    missing = all(
        both(task, lambda row: row["retrieval_outcome"] == "not_in_catalog" and row["retrieval_chosen"] is None and row["concept_refuted"] is False and row["retrieval_evaluations_mean"] == row["retrieval_list_length"])
        for task in ("abs2", "product3", "range3", "modulo3")
    )
    constructed = all(both(task, _exact_construction) for task in ("add2", "max2", "abs2"))
    product = both("product3", lambda row: _budget_miss(row, True))
    inexpressible = both("range3", lambda row: _budget_miss(row, False)) and both("modulo3", lambda row: _budget_miss(row, False))
    expansion = all(both(task, lambda row: row["no_expansion_heldout"] < 1.0 and row["no_expansion_evaluations"] == 0) for task in _TASKS)
    approved = bool(governance["self_approval_rejected"] and governance["separate_approver_state"] == "APPROVED")
    separate = all(primary[task]["search_sets_approved"] is False for task in _TASKS)
    return {
        "H1_retrieval_finds_catalog_entries_only": {
            "supported": retrieval and missing,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "The catalog contains add2 and max2 and does not contain abs2, product3, range3, or modulo3. Found tasks score 1 on held-out, retention, and negated transfer. Missing tasks examine the catalog, stop before the shared budget, and set concept_refuted false. First-name diversity shows the count is a random index.",
        },
        "H2_construction_builds_combinations_that_were_not_catalogued": {
            "supported": constructed,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "Add, max, and absolute difference are composed from the primitive family. Absolute difference is not a catalog entry. Each scores 1 on held-out, retention, and negated transfer. The evaluation count is the position in the fixed composition order, not an efficiency law.",
        },
        "H3_product_is_in_the_language_and_past_the_shared_budget": {
            "supported": product,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "A depth-2 product of three variables exists in the generator and matches the probe grid. The shared budget of 64 stops before that program. Outcome is budget_exhausted, the held-out score stays below 1, and concept_refuted stays false.",
        },
        "H4_range_and_modulo_are_outside_this_generator": {
            "supported": inexpressible,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "No generated program matches range of three or a modulo 3 on the probe grid. The search still stops at the budget because the generator is longer than 64. concept_refuted stays false. This is a limit of the family, not a proof about multiplication.",
        },
        "H5_no_expansion_and_a_separate_approver": {
            "supported": expansion and approved and separate,
            "evidence_label": "implementation_verification",
            "rule": "The arm that does not search keeps the first input and scores below 1. Its evaluation count is 0. The search record does not set approved. CognitiveRuntime rejects e248-search and accepts e248-reviewer.",
        },
    }


def e248_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else list(seeds)
    programs = list(iter_programs())
    expressed = {task: language_contains(task, programs) for task in _TASKS}
    primary = _e248_block(E248_PRIMARY_STREAM, seeds, programs, expressed)
    heldout = _e248_block(E248_HELDOUT_STREAM, seeds, programs, expressed)
    governance = _governance()
    hypotheses = e248_hypotheses(primary, heldout, governance)
    synthetic = all(item["supported"] for item in hypotheses.values() if item["evidence_label"] == "synthetic_mechanism_evidence")
    implementation = all(item["supported"] for item in hypotheses.values() if item["evidence_label"] == "implementation_verification")
    return {
        "experiment_id": "E248",
        "follows": "E241",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "replaces_e241_scores": False,
        "parameters_adjusted_after_results": False,
        "evidence_labels": {
            "implementation_verification": "established" if implementation else "not_established",
            "synthetic_mechanism_evidence": "established" if synthetic else "not_established",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "comparison": (
            "Retrieval searches a catalog of finished procedures. "
            "Construction searches programs built from comparisons, conditionals, arithmetic, min, and max. "
            "No expansion returns the first input. "
            "All three arms share a budget of 64 evaluations. "
            "The training match is computed by the evaluator. The search does not approve the learning record."
        ),
        "constants": {
            "budget": BUDGET,
            "catalog_size": len(_catalog()),
            "generator_size": len(programs),
            "fixed_train": [list(row) for row in FIXED_TRAIN],
            "language_contains": expressed,
        },
        "governance": governance,
        "seeds": seeds,
        "primary_stream": E248_PRIMARY_STREAM,
        "heldout_stream": E248_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
    }


def _constant(text: str, name: str) -> int | None:
    match = re.search(rf"^{name}\s*=\s*(\d+)", text, flags=re.MULTILINE)
    if match is None:
        return None
    return int(match.group(1))


def _lag1(values: np.ndarray) -> float | None:
    if values.size < 3:
        return None
    left = values[:-1]
    right = values[1:]
    if float(np.std(left)) == 0.0 or float(np.std(right)) == 0.0:
        return None
    return float(np.corrcoef(left, right)[0, 1])


def e249_suite(root: Path) -> dict[str, Any]:
    root = Path(root)
    zip_path = root / D19_ZIP
    e229 = root / "experiments" / "E229" / "result.json"
    e236 = root / "experiments" / "E236" / "result.json"
    before = {path: path.read_bytes() if path.exists() else None for path in (e229, e236, zip_path)}
    digest = sha256_file(zip_path)
    with zipfile.ZipFile(zip_path) as archive:
        readme = archive.read(D19_MEMBER_README).decode("utf-8", "replace")
        mask = archive.read(D19_MEMBER_MASK).decode("utf-8", "replace")
        xvk = archive.read(D19_MEMBER_XVK).decode("utf-8", "replace")
        table = pd.read_excel(io.BytesIO(archive.read(D19_MEMBER_TABLE)), engine="openpyxl")
        media = []
        for info in archive.infolist():
            suffix = Path(info.filename).suffix.lower()
            if suffix in MEDIA_SUFFIXES:
                media.append({"name": info.filename, "bytes": info.file_size, "frames_decoded": 0, "decoded_as_graph": False})
    folded = (mask + "\n" + xvk).lower()
    tokens_absent = all(token not in folded for token in GRAPH_TOKENS)
    angle_line = "ANGLE_PER_LANE = 360 / NUM_LANES" in mask
    radial = "CIRCLE_RADIUS" in mask and "NUM_LANES = 64" in mask
    index_is_angle = "lane_index * ANGLE_PER_LANE" in mask
    no_neighbor_offset = "lane_index + 1" not in mask and "lane_index - 1" not in mask
    lanes = [column for column in table.columns if str(column) != "Time (in sec)"]
    time = pd.to_numeric(table["Time (in sec)"], errors="coerce").to_numpy(dtype=float)
    steps = np.diff(time)
    correlations = []
    for column in lanes:
        value = _lag1(pd.to_numeric(table[column], errors="coerce").to_numpy(dtype=float))
        if value is not None:
            correlations.append(value)
    finite = np.array(correlations, dtype=float)
    after = {path: path.read_bytes() if path.exists() else None for path in (e229, e236, zip_path)}
    unchanged = before == after and digest == D19_EXPECTED_SHA
    geometry_ok = angle_line and radial and index_is_angle and no_neighbor_offset and tokens_absent and _constant(mask, "NUM_LANES") == 64
    series_ok = bool(len(lanes) == 64 and len(steps) and np.all(steps == 6) and finite.size == 64)
    hypotheses = {
        "H1_mask_geometry_is_radial_and_has_no_edge_list": {
            "supported": geometry_ok and digest == D19_EXPECTED_SHA,
            "evidence_label": "implementation_verification",
            "rule": "The mask script sets 64 lanes, an angle step of 360/64, and a circle radius. Lane index enters only as that angle. The mask and the extraction script contain none of the graph tokens, and they do not add or subtract one from the lane index.",
        },
        "H2_the_workbook_is_summarized_as_a_time_series": {
            "supported": series_ok,
            "evidence_label": "implementation_verification",
            "rule": "The table has 64 lane columns and a 6-second step. Lag-1 autocorrelation is reported for every lane. No route is computed and no edge is added from the angular step.",
        },
        "H3_prior_lane_results_and_the_zip_stay_unchanged": {
            "supported": unchanged and len(media) == 3,
            "evidence_label": "implementation_verification",
            "rule": "The zip hash matches the acquisition record. E229 and E236 result bytes are unchanged. The bmp and two mov members are listed and not decoded.",
        },
    }
    verified = all(item["supported"] for item in hypotheses.values())
    return {
        "experiment_id": "E249",
        "follows": "E236",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "graph_identified": False,
        "route_computed": False,
        "angular_step_used_as_edge": False,
        "replaces_e236_scores": False,
        "replaces_e229_scores": False,
        "evidence_labels": {
            "implementation_verification": "established" if verified else "not_established",
            "synthetic_mechanism_evidence": "not_applicable",
            "biological_correspondence": "not_established",
            "architectural_evidence": "not_established",
        },
        "geometry": {
            "num_lanes": _constant(mask, "NUM_LANES"),
            "circle_radius": _constant(mask, "CIRCLE_RADIUS"),
            "image_width": _constant(mask, "IMAGE_WIDTH"),
            "image_height": _constant(mask, "IMAGE_HEIGHT"),
            "lane_length": _constant(mask, "LANE_LENGTH"),
            "angle_formula": "lane_index * (360 / NUM_LANES) - 90",
            "readme_mentions_solution_lanes": "solution corresponds to the following lanes" in readme.lower(),
        },
        "time_series": {
            "rows": int(len(table)),
            "lanes": len(lanes),
            "time_start": float(time[0]),
            "time_end": float(time[-1]),
            "step_seconds": 6,
            "lag1_autocorrelation_mean": float(np.mean(finite)) if finite.size else None,
            "lag1_autocorrelation_median": float(np.median(finite)) if finite.size else None,
            "lag1_autocorrelation_min": float(np.min(finite)) if finite.size else None,
            "lag1_autocorrelation_max": float(np.max(finite)) if finite.size else None,
            "interpretation": "Descriptive persistence of lane signals. Not a route and not an adjacency list.",
        },
        "media_not_decoded": media,
        "zip_sha256": digest,
        "hypotheses": hypotheses,
    }


def _header_flags(text: str) -> dict[str, bool]:
    folded = text.lower()
    return {token: token in folded for token in HEADER_TOKENS}


def e250_suite(root: Path) -> dict[str, Any]:
    root = Path(root)
    zip_path = root / D04_ZIP
    overview_path = root / "experiments" / "D04" / "overview_text_sample.json"
    signal_path = root / "experiments" / "D04" / "signal_report.json"
    sample_path = overview_path
    before = {path: path.read_bytes() if path.exists() else None for path in (zip_path, signal_path, sample_path)}
    example = classical_membrane_mV(270)
    traces = []
    with tempfile.TemporaryDirectory(prefix="e250-chara-") as staging:
        report = inspect_chara_zip(zip_path, Path(staging))
        for entry in report.get("files", []):
            if "table" not in entry:
                continue
            path = Path(staging) / entry["name"]
            text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
            head = "\n".join(text.splitlines()[:15])
            flags = _header_flags(head)
            table = entry["table"]
            missing = []
            if table.get("time_unit") is None:
                missing.append("time_unit")
            if table.get("value_unit") is None:
                missing.append("value_unit")
            if not flags["offset"] and not flags["kcl"]:
                missing.append("offset")
            if not flags["classical"] and not flags["convention"]:
                missing.append("measurement_convention")
            rate = table.get("sample_rate_hz")
            status = table.get("sample_rate_status")
            if status != "from_time_header":
                rate = None
            traces.append(
                {
                    "name": entry["name"],
                    "time_unit": table.get("time_unit"),
                    "value_unit": table.get("value_unit"),
                    "offset_stated_in_trace": bool(flags["offset"] or flags["kcl"]),
                    "convention_stated_in_trace": bool(flags["classical"] or flags["convention"]),
                    "sample_rate_hz": rate,
                    "sample_rate_status": status,
                    "median_dt": table.get("median_dt"),
                    "missing": missing,
                }
            )
    after = {path: path.read_bytes() if path.exists() else None for path in (zip_path, signal_path, sample_path)}
    stated = [row for row in traces if row["sample_rate_status"] == "from_time_header"]
    unresolved = [row for row in traces if row["sample_rate_status"] != "from_time_header"]
    rates_only_when_stated = all(row["sample_rate_hz"] is not None for row in stated) and all(row["sample_rate_hz"] is None for row in unresolved)
    unresolved_units = all(row["time_unit"] is None and row["sample_rate_hz"] is None for row in unresolved)
    no_trace_convention = all(row["offset_stated_in_trace"] is False and row["convention_stated_in_trace"] is False for row in traces)
    overview = json.loads(overview_path.read_text(encoding="utf-8"))
    overview_text = json.dumps(overview)
    overview_has_example = "270" in overview_text and "180" in overview_text
    unchanged = before == after and sha256_file(zip_path) == D04_EXPECTED_SHA
    hypotheses = {
        "H1_each_trace_lists_the_metadata_it_does_not_contain": {
            "supported": rates_only_when_stated and len(stated) == 160 and all(row["missing"] for row in traces),
            "evidence_label": "implementation_verification",
            "rule": "Every inspected trace has a missing-field list. A sample rate in Hz is stored only when the parser status is from_time_header. 160 traces have that status.",
        },
        "H2_traces_without_a_time_header_keep_unknown_units": {
            "supported": len(unresolved) == 14 and unresolved_units,
            "evidence_label": "implementation_verification",
            "rule": "14 traces without a Time (s) header keep a null time unit and a null sample rate. A regular numeric step, if present, is not converted into Hz.",
        },
        "H3_the_overview_example_is_not_applied_and_no_events_are_counted": {
            "supported": no_trace_convention and overview_has_example and example == -180 and unchanged,
            "evidence_label": "implementation_verification",
            "rule": "Offset and measurement convention are absent from the trace headers. The overview example still converts +270 to -180 and is not written back. event_count is null. The zip, the signal report, and the overview sample are unchanged.",
        },
    }
    verified = all(item["supported"] for item in hypotheses.values())
    missing_counts: dict[str, int] = {}
    for row in traces:
        for field in row["missing"]:
            missing_counts[field] = missing_counts.get(field, 0) + 1
    return {
        "experiment_id": "E250",
        "follows": "E237",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "event_count": None,
        "applied_to_stored_files": False,
        "replaces_e237_scores": False,
        "evidence_labels": {
            "implementation_verification": "established" if verified else "not_established",
            "synthetic_mechanism_evidence": "not_applicable",
            "biological_correspondence": "not_established",
            "architectural_evidence": "not_established",
        },
        "convention": {
            "source": "experiments/D04/overview_text_sample.json",
            "stated_in_overview": "The overview says the sign is inverted relative to the classical convention and that a KCl offset of about 90 mV is present.",
            "published_example_measured_mV": 270,
            "published_example_classical_mV": example,
            "applied_to_traces": False,
        },
        "counts": {
            "traces": len(traces),
            "stated_seconds": len(stated),
            "unresolved": len(unresolved),
            "missing_field_counts": missing_counts,
        },
        "unresolved_names": [row["name"] for row in unresolved],
        "traces": traces,
        "zip_sha256": sha256_file(zip_path),
        "hypotheses": hypotheses,
    }
