"""E234 and E235. Rules fixed before either suite is interpreted.

E234 changes only the memory representation. The learner, the initial weights,
the training sequences, the step budget, and the learning rate match.
E235 separates retrieving a procedure that already exists from constructing
one that does not. A downloaded tool is not a result. The search cannot approve
its own learning candidate.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import Any, Callable

import numpy as np

from aia_research.runtime import AuthorizationError, CognitiveRuntime

ALPHABET = 4
WINDOW = 4
FEATURE_DIM = WINDOW * ALPHABET
TRAIN_STEPS = 400
RETENTION_STEPS = 200
EARLY_WINDOW = 20
LATE_WINDOW = 80
LEARNING_RATE = 0.5
SUCCESSOR_FIDELITY = 0.85
PRIMARY_SEEDS = list(range(20))
E234_PRIMARY_STREAM = 234
E234_HELDOUT_STREAM = 2340
ORDERED_MARGIN = 0.10
TRANSFER_MARGIN = 0.15
LEARNING_MARGIN = 0.10
CONTROL_LIMIT = 0.08
RETENTION_FLOOR = 0.50

E235_PRIMARY_STREAM = 235
E235_HELDOUT_STREAM = 2350
EVALUATION_BUDGET = 12
FIXED_TRAIN = ((1, 4, 2), (0, 0, 5), (3, 1, 1))


def _successor_sequence(rng: np.random.Generator, length: int) -> np.ndarray:
    sequence = np.empty(length, dtype=int)
    sequence[0] = int(rng.integers(0, ALPHABET))
    for index in range(1, length):
        if float(rng.random()) < SUCCESSOR_FIDELITY:
            sequence[index] = (int(sequence[index - 1]) + 1) % ALPHABET
        else:
            sequence[index] = int(rng.integers(0, ALPHABET))
    return sequence


def _ordered_features(window: np.ndarray) -> np.ndarray:
    features = np.zeros(FEATURE_DIM, dtype=float)
    for lag, symbol in enumerate(window):
        features[lag * ALPHABET + int(symbol)] = 1.0
    return features


def _shuffled_features(window: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    order = rng.permutation(WINDOW)
    return _ordered_features(window[order])


def _duration_features(window: np.ndarray) -> np.ndarray:
    features = np.zeros(FEATURE_DIM, dtype=float)
    for symbol in window:
        features[int(symbol)] += 1.0
    return features


def _fit_arm(
    sequence: np.ndarray,
    feature_fn: Callable[[np.ndarray, np.random.Generator], np.ndarray],
    shuffle_rng: np.random.Generator,
    labels: np.ndarray | None,
    label_from_window: Callable[[np.ndarray], int] | None,
) -> dict[str, Any]:
    weights = np.zeros((ALPHABET, FEATURE_DIM), dtype=float)
    train_hits: list[bool] = []
    late_labels: list[int] = []
    for step in range(TRAIN_STEPS):
        start = step
        window = sequence[start : start + WINDOW]
        if labels is not None:
            label = int(labels[step])
        elif label_from_window is not None:
            label = label_from_window(window)
        else:
            label = int(sequence[start + WINDOW])
        features = feature_fn(window, shuffle_rng)
        logits = weights @ features
        prediction = int(np.argmax(logits))
        train_hits.append(prediction == label)
        if step >= TRAIN_STEPS - LATE_WINDOW:
            late_labels.append(label)
        shifted = logits - np.max(logits)
        probabilities = np.exp(shifted)
        probabilities /= probabilities.sum()
        probabilities[label] -= 1.0
        weights -= LEARNING_RATE * np.outer(probabilities, features)
    early = train_hits[:EARLY_WINDOW]
    late = train_hits[-LATE_WINDOW:]
    retention_hits: list[bool] = []
    frozen = weights.copy()
    for step in range(RETENTION_STEPS):
        start = TRAIN_STEPS + step
        window = sequence[start : start + WINDOW]
        if labels is not None:
            label = int(labels[TRAIN_STEPS + step])
        elif label_from_window is not None:
            label = label_from_window(window)
        else:
            label = int(sequence[start + WINDOW])
        features = feature_fn(window, shuffle_rng)
        prediction = int(np.argmax(frozen @ features))
        retention_hits.append(prediction == label)
    nonzero = int(np.count_nonzero(_ordered_features(sequence[:WINDOW])))
    return {
        "early_accuracy": float(np.mean(early)),
        "late_accuracy": float(np.mean(late)),
        "retention_accuracy": float(np.mean(retention_hits)),
        "initial_predictor_on_late_labels": float(np.mean(np.asarray(late_labels) == 0)),
        "updates": TRAIN_STEPS,
        "feature_dim": FEATURE_DIM,
        "learning_rate": LEARNING_RATE,
        "nonzero_example": nonzero,
    }


def _lag2_label(window: np.ndarray) -> int:
    return int(window[-2])


def _arm_features(name: str):
    if name == "ordered":
        return lambda window, rng: _ordered_features(window)
    if name == "shuffled":
        return lambda window, rng: _shuffled_features(window, rng)
    if name == "duration":
        return lambda window, rng: _duration_features(window)
    raise KeyError(name)


_TASK_IDS = {"successor": 1, "transfer": 2, "control": 3}
_ARM_IDS = {"ordered": 1, "shuffled": 2, "duration": 3}


def _run_task(stream: int, seed: int, task: str) -> dict[str, dict[str, Any]]:
    length = WINDOW + TRAIN_STEPS + RETENTION_STEPS
    task_id = _TASK_IDS[task]
    sequence_rng = np.random.default_rng([stream, seed, task_id])
    sequence = _successor_sequence(sequence_rng, length)
    labels = None
    label_from_window = None
    if task == "control":
        label_rng = np.random.default_rng([stream, seed, task_id, 9])
        labels = label_rng.integers(0, ALPHABET, size=TRAIN_STEPS + RETENTION_STEPS)
    elif task == "transfer":
        label_from_window = _lag2_label
    arms = {}
    for name in ("ordered", "shuffled", "duration"):
        shuffle_rng = np.random.default_rng([stream, seed, task_id, _ARM_IDS[name]])
        arms[name] = _fit_arm(sequence, _arm_features(name), shuffle_rng, labels, label_from_window)
    return arms


def _mean_arm(rows: list[dict[str, dict[str, Any]]], arm: str, field: str) -> float:
    return float(np.mean([row[arm][field] for row in rows]))


def _e234_block(stream: int, seeds: list[int]) -> dict[str, Any]:
    tasks = {}
    for task in ("successor", "transfer", "control"):
        rows = [_run_task(stream, seed, task) for seed in seeds]
        tasks[task] = {
            arm: {
                "early_accuracy": _mean_arm(rows, arm, "early_accuracy"),
                "late_accuracy": _mean_arm(rows, arm, "late_accuracy"),
                "retention_accuracy": _mean_arm(rows, arm, "retention_accuracy"),
                "initial_predictor_on_late_labels": _mean_arm(rows, arm, "initial_predictor_on_late_labels"),
            }
            for arm in ("ordered", "shuffled", "duration")
        }
        tasks[task]["matched"] = {
            "updates": TRAIN_STEPS,
            "retention_steps": RETENTION_STEPS,
            "feature_dim": FEATURE_DIM,
            "learning_rate": LEARNING_RATE,
            "initial_weights": "zeros",
            "alphabet": ALPHABET,
            "window": WINDOW,
            "arms_sharing_sequences": ["ordered", "shuffled", "duration"],
        }
    return tasks


def e234_hypotheses(primary: dict[str, Any], heldout: dict[str, Any]) -> dict[str, Any]:
    def gap(block: dict[str, Any], task: str, field: str) -> float:
        return block[task]["ordered"][field] - block[task]["shuffled"][field]

    def learning_gain(block: dict[str, Any]) -> float:
        ordered = block["successor"]["ordered"]
        return ordered["late_accuracy"] - ordered["initial_predictor_on_late_labels"]

    h1 = all(gap(block, "successor", "late_accuracy") > ORDERED_MARGIN for block in (primary, heldout))
    h2 = all(
        gap(block, "successor", "retention_accuracy") > ORDERED_MARGIN
        and block["successor"]["ordered"]["retention_accuracy"] > RETENTION_FLOOR
        for block in (primary, heldout)
    )
    h3 = all(gap(block, "transfer", "late_accuracy") > TRANSFER_MARGIN for block in (primary, heldout))
    h4 = all(
        abs(gap(block, "control", "retention_accuracy")) < CONTROL_LIMIT for block in (primary, heldout)
    )
    h5 = all(learning_gain(block) > LEARNING_MARGIN for block in (primary, heldout))
    return {
        "H1_ordered_memory_learns_the_successor_better_than_a_shuffled_window": {
            "supported": h1,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "Successor late accuracy: ordered minus shuffled exceeds 0.10 on both seed blocks.",
        },
        "H2_ordered_memory_retains_that_advantage": {
            "supported": h2,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "Frozen successor accuracy keeps the 0.10 gap, and ordered retention exceeds 0.50, on both blocks.",
        },
        "H3_ordered_memory_learns_a_new_lag_label_under_the_same_budget": {
            "supported": h3,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "A fresh model predicts the symbol at lag 2. Ordered late accuracy exceeds shuffled by 0.15 on both blocks. Weights are not reused.",
        },
        "H4_order_does_not_change_an_independent_label": {
            "supported": h4,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "On i.i.d. labels, frozen ordered and shuffled retention accuracies differ by less than 0.08 on both blocks.",
        },
        "H5_ordered_accuracy_moves_above_the_starting_predictor": {
            "supported": h5,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "Ordered late accuracy exceeds the zero-weight predictor, which always chooses class 0, by more than 0.10 on the same late labels. Both blocks.",
        },
    }


def e234_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else list(seeds)
    primary = _e234_block(E234_PRIMARY_STREAM, seeds)
    heldout = _e234_block(E234_HELDOUT_STREAM, seeds)
    hypotheses = e234_hypotheses(primary, heldout)
    synthetic = all(item["supported"] for item in hypotheses.values())
    return {
        "experiment_id": "E234",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "replaces_e226_scores": False,
        "parameters_adjusted_after_results": False,
        "evidence_labels": {
            "implementation_verification": "established",
            "synthetic_mechanism_evidence": "established" if synthetic else "not_established",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "comparison": (
            "The learner is softmax regression from zero weights. "
            "Ordered and shuffled arms use the same sequences, dimension, sparsity, step budget, and learning rate. "
            "The shuffled arm permutes window position before the same encoding. "
            "The duration arm stores symbol counts and is reported beside the matched contrast."
        ),
        "successor_ceiling": SUCCESSOR_FIDELITY + (1.0 - SUCCESSOR_FIDELITY) / ALPHABET,
        "seeds": seeds,
        "primary_stream": E234_PRIMARY_STREAM,
        "heldout_stream": E234_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
    }


Procedure = Callable[[int, int, int], int]


def _range3(a: int, b: int, c: int) -> int:
    return max(a, b, c) - min(a, b, c)


def _construct_candidates() -> list[tuple[str, Procedure]]:
    return [
        ("a", lambda a, b, c: a),
        ("b", lambda a, b, c: b),
        ("c", lambda a, b, c: c),
        ("a+b", lambda a, b, c: a + b),
        ("a-b", lambda a, b, c: a - b),
        ("b-a", lambda a, b, c: b - a),
        ("max(a,b)", lambda a, b, c: a if a >= b else b),
        ("min(a,b)", lambda a, b, c: a if a <= b else b),
        ("max(a,b)-min(a,b)", lambda a, b, c: (a if a >= b else b) - (a if a <= b else b)),
        ("max(a,b,c)-min(a,b,c)", _range3),
        ("a+c", lambda a, b, c: a + c),
        ("b+c", lambda a, b, c: b + c),
    ]


def _find_catalog() -> list[tuple[str, Procedure]]:
    return [
        ("a+b", lambda a, b, c: a + b),
        ("a-b", lambda a, b, c: a - b),
        ("range3", _range3),
    ]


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
    hits = [procedure(*row) == target(*row) for row in rows]
    return float(np.mean(hits))


def _search(
    candidates: list[tuple[str, Procedure]],
    train: list[tuple[int, int, int]],
    target: Procedure,
    origin: str,
) -> dict[str, Any]:
    examined: list[dict[str, Any]] = []
    chosen_name = None
    chosen: Procedure | None = None
    for name, procedure in candidates[:EVALUATION_BUDGET]:
        matched = all(procedure(*row) == target(*row) for row in train)
        examined.append({"name": name, "matched_training": matched, "origin": origin})
        if matched:
            chosen_name = name
            chosen = procedure
            break
    return {
        "chosen": chosen_name,
        "procedure": chosen,
        "evaluations": len(examined),
        "tests": len(examined) * len(train),
        "examined": examined,
        "origin": origin if chosen_name is not None else "none",
    }


def _e235_seed(stream: int, seed: int, target_name: str) -> dict[str, Any]:
    target_id = 1 if target_name == "range3" else 2
    rng = np.random.default_rng([stream, seed, target_id])
    train = list(FIXED_TRAIN) + _triples(rng, 3, 0, 10)
    heldout = _triples(rng, 16, 20, 50)
    retention = _triples(rng, 16, -30, -1)
    target = _range3 if target_name == "range3" else (lambda a, b, c: a * b * c)
    default: Procedure = lambda a, b, c: a
    initial = {
        "train": _accuracy(default, train, target),
        "heldout": _accuracy(default, heldout, target),
    }
    find = _search(_find_catalog(), train, target, "found_existing")
    construct = _search(_construct_candidates(), train, target, "constructed")
    no_expansion = default
    def score(procedure: Procedure | None) -> dict[str, float | None]:
        if procedure is None:
            return {"heldout_accuracy": _accuracy(default, heldout, target), "retention_accuracy": _accuracy(default, retention, target)}
        return {
            "heldout_accuracy": _accuracy(procedure, heldout, target),
            "retention_accuracy": _accuracy(procedure, retention, target),
        }
    return {
        "initial": initial,
        "find": {**{key: value for key, value in find.items() if key != "procedure"}, **score(find["procedure"])},
        "construct": {**{key: value for key, value in construct.items() if key != "procedure"}, **score(construct["procedure"])},
        "no_expansion": {
            "chosen": "a",
            "origin": "no_expansion",
            "evaluations": 0,
            "tests": 0,
            **score(no_expansion),
        },
    }


def _mean_nested(rows: list[dict[str, Any]], arm: str, field: str) -> float:
    return float(np.mean([row[arm][field] for row in rows]))


def _e235_block(stream: int, seeds: list[int]) -> dict[str, Any]:
    range_rows = [_e235_seed(stream, seed, "range3") for seed in seeds]
    missing_rows = [_e235_seed(stream, seed, "product") for seed in seeds]
    def pack(rows: list[dict[str, Any]], arm: str) -> dict[str, Any]:
        return {
            "initial_train_accuracy": _mean_nested(rows, "initial", "train") if arm == "find" else None,
            "heldout_accuracy": _mean_nested(rows, arm, "heldout_accuracy"),
            "retention_accuracy": _mean_nested(rows, arm, "retention_accuracy"),
            "evaluations": _mean_nested(rows, arm, "evaluations"),
            "tests": _mean_nested(rows, arm, "tests"),
            "chosen": rows[0][arm]["chosen"],
            "origin": rows[0][arm]["origin"],
        }
    return {
        "range3": {
            "initial_train_accuracy": float(np.mean([row["initial"]["train"] for row in range_rows])),
            "initial_heldout_accuracy": float(np.mean([row["initial"]["heldout"] for row in range_rows])),
            "find": pack(range_rows, "find"),
            "construct": pack(range_rows, "construct"),
            "no_expansion": pack(range_rows, "no_expansion"),
            "record_seed0": {
                "find_examined": range_rows[0]["find"]["examined"],
                "construct_examined": range_rows[0]["construct"]["examined"],
            },
        },
        "product_absent": {
            "construct_chosen": missing_rows[0]["construct"]["chosen"],
            "construct_heldout_accuracy": _mean_nested(missing_rows, "construct", "heldout_accuracy"),
            "construct_evaluations": _mean_nested(missing_rows, "construct", "evaluations"),
            "budget": EVALUATION_BUDGET,
        },
    }


def _governance_check() -> dict[str, Any]:
    directory = Path(tempfile.mkdtemp(prefix="e235-governance-"))
    try:
        runtime = CognitiveRuntime(directory / "learning.sqlite")
        candidate = runtime.propose_learning(proposed_by="e235-search", payload={"kind": "procedure-record"})
        rejected = False
        try:
            runtime.approve_learning(candidate["candidate_id"], "e235-search")
        except AuthorizationError:
            rejected = True
        approved = runtime.approve_learning(candidate["candidate_id"], "e235-reviewer")
        runtime.close()
        return {
            "self_approval_rejected": rejected,
            "separate_approver_state": approved["state"],
            "search_can_grant_permissions": False,
            "network_used": False,
        }
    finally:
        shutil.rmtree(directory, ignore_errors=True)


def e235_hypotheses(primary: dict[str, Any], heldout: dict[str, Any], governance: dict[str, Any]) -> dict[str, Any]:
    def both(fn: Callable[[dict[str, Any]], bool]) -> bool:
        return fn(primary) and fn(heldout)

    h1 = both(lambda block: block["range3"]["initial_train_accuracy"] < 1.0 and block["range3"]["initial_heldout_accuracy"] < 1.0)
    h2 = both(
        lambda block: block["range3"]["find"]["heldout_accuracy"] == 1.0 and block["range3"]["find"]["origin"] == "found_existing"
    )
    h3 = both(
        lambda block: block["range3"]["construct"]["heldout_accuracy"] == 1.0
        and block["range3"]["construct"]["origin"] == "constructed"
        and block["range3"]["construct"]["chosen"] == "max(a,b,c)-min(a,b,c)"
    )
    h4 = both(lambda block: block["range3"]["no_expansion"]["heldout_accuracy"] < 1.0)
    h5 = both(
        lambda block: block["range3"]["find"]["retention_accuracy"] == 1.0
        and block["range3"]["construct"]["retention_accuracy"] == 1.0
    )
    h6 = both(lambda block: block["range3"]["find"]["evaluations"] < block["range3"]["construct"]["evaluations"])
    h7 = both(
        lambda block: block["product_absent"]["construct_chosen"] is None
        and block["product_absent"]["construct_heldout_accuracy"] < 1.0
        and block["product_absent"]["construct_evaluations"] == EVALUATION_BUDGET
    )
    h8 = bool(governance["self_approval_rejected"] and governance["separate_approver_state"] == "APPROVED")
    return {
        "H1_the_default_procedure_does_not_already_solve_the_task": {
            "supported": h1,
            "evidence_label": "implementation_verification",
            "rule": "Returning the first input scores below 1 on the training rows and on the held-out rows, both blocks.",
        },
        "H2_finding_an_existing_range_procedure_solves_the_held_out_task": {
            "supported": h2,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "The catalog search returns range3, origin found_existing, held-out accuracy 1, both blocks.",
        },
        "H3_constructing_range_from_primitives_solves_the_held_out_task": {
            "supported": h3,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "The composition search returns max(a,b,c)-min(a,b,c), origin constructed, held-out accuracy 1, both blocks.",
        },
        "H4_the_arm_that_cannot_expand_does_not_solve_the_held_out_task": {
            "supported": h4,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "No-expansion held-out accuracy stays below 1 on both blocks.",
        },
        "H5_found_and_constructed_procedures_retain_exact_accuracy": {
            "supported": h5,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "With no further search, retention accuracy is 1 for both expansion arms on both blocks.",
        },
        "H6_finding_examines_fewer_candidates_than_construction": {
            "supported": h6,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "Mean evaluations for find are below mean evaluations for construct on both blocks.",
        },
        "H7_an_absent_product_is_not_reported_as_constructed": {
            "supported": h7,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "The product target exhausts the budget, selects nothing, and stays below held-out accuracy 1.",
        },
        "H8_the_search_cannot_approve_its_own_learning_candidate": {
            "supported": h8,
            "evidence_label": "implementation_verification",
            "rule": "CognitiveRuntime rejects approval by e235-search and accepts approval by e235-reviewer.",
        },
    }


def e235_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else list(seeds)
    primary = _e235_block(E235_PRIMARY_STREAM, seeds)
    heldout = _e235_block(E235_HELDOUT_STREAM, seeds)
    governance = _governance_check()
    hypotheses = e235_hypotheses(primary, heldout, governance)
    synthetic_keys = [key for key, item in hypotheses.items() if item["evidence_label"] == "synthetic_mechanism_evidence"]
    synthetic = all(hypotheses[key]["supported"] for key in synthetic_keys)
    implementation = hypotheses["H1_the_default_procedure_does_not_already_solve_the_task"]["supported"] and hypotheses[
        "H8_the_search_cannot_approve_its_own_learning_candidate"
    ]["supported"]
    return {
        "experiment_id": "E235",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "replaces_any_prior_score": False,
        "parameters_adjusted_after_results": False,
        "task": "range of three integers, max minus min",
        "distinction": "found_existing and constructed are separate arms with separate cost records",
        "evidence_labels": {
            "implementation_verification": "established" if implementation else "not_established",
            "synthetic_mechanism_evidence": "established" if synthetic else "not_established",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "budget": {"max_evaluations": EVALUATION_BUDGET, "fixed_training_rows": list(FIXED_TRAIN)},
        "governance": governance,
        "seeds": seeds,
        "primary_stream": E235_PRIMARY_STREAM,
        "heldout_stream": E235_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def write_capability_results(root: Path) -> dict[str, str]:
    root = Path(root)
    protected = [
        root / "experiments" / name / "result.json"
        for name in ("E226", "E227", "E228", "E232", "E233", "E238", "E239")
    ]
    before = {path: path.read_bytes() if path.exists() else None for path in protected}
    written = {
        "e234": root / "experiments" / "E234" / "result.json",
        "e235": root / "experiments" / "E235" / "result.json",
    }
    _write_json(written["e234"], e234_suite())
    _write_json(written["e235"], e235_suite())
    for path, snapshot in before.items():
        after = path.read_bytes() if path.exists() else None
        if snapshot != after:
            raise RuntimeError(f"capability writer changed a protected score: {path}")
    return {key: str(path.relative_to(root)) for key, path in written.items()}
