"""E258. A training-only mixture of a class prior and temporal order.

The mixture weight is chosen on training-distribution rows. Evaluation rows
do not select it. A shift of the class prior keeps the successor step. A
shift of the temporal rule keeps the class-prior process. The mixture is
not required to win every row, and it is not installed.

A score against a label is not the property that label was meant to name.
Accuracy and calibration stay separate measurements.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from aia_research.baseline_experiments import (
    ZERO_PROBABILITIES,
    _classification_metrics,
    _majority_probabilities,
    _predict_rows,
    _train_order,
)
from aia_research.condition_experiments import PRIMARY_SEEDS
from aia_research.followup_extensions import (
    ALPHABET,
    BASE_FIDELITY,
    BASE_WALK,
    BASE_WINDOW,
    FEATURE_DIM,
    ORDER_MARGIN,
    RETENTION_STEPS,
)

FIT_STEPS = 160
CALIBRATION_STEPS = 40
# Prior weight in the mixture. Zero leaves the temporal probabilities unchanged.
PRIOR_WEIGHTS = (0.0, 0.25, 0.5, 0.75, 1.0)
PRIOR_SHIFT_LEVEL = 0.70
E258_PRIMARY_STREAM = 258
E258_HELDOUT_STREAM = 2580
ARMS = ("prior", "temporal", "shuffled", "combined")

CONDITIONS = (
    {"name": "matched_unforced", "id": 1, "train_zero": 0.0, "eval_zero": 0.0, "train_step": 1, "eval_step": 1, "kind": "matched"},
    {"name": "matched_zero_0.25", "id": 2, "train_zero": 0.25, "eval_zero": 0.25, "train_step": 1, "eval_step": 1, "kind": "matched"},
    {"name": "matched_zero_0.40", "id": 3, "train_zero": 0.40, "eval_zero": 0.40, "train_step": 1, "eval_step": 1, "kind": "matched"},
    {"name": "matched_zero_0.55", "id": 4, "train_zero": 0.55, "eval_zero": 0.55, "train_step": 1, "eval_step": 1, "kind": "matched"},
    {"name": "matched_zero_0.70", "id": 5, "train_zero": 0.70, "eval_zero": 0.70, "train_step": 1, "eval_step": 1, "kind": "matched"},
    {"name": "matched_zero_0.85", "id": 6, "train_zero": 0.85, "eval_zero": 0.85, "train_step": 1, "eval_step": 1, "kind": "matched"},
    {"name": "prior_shift_to_zero_0.70", "id": 7, "train_zero": 0.0, "eval_zero": PRIOR_SHIFT_LEVEL, "train_step": 1, "eval_step": 1, "kind": "prior_shift"},
    {"name": "prior_shift_from_zero_0.70", "id": 8, "train_zero": PRIOR_SHIFT_LEVEL, "eval_zero": 0.0, "train_step": 1, "eval_step": 1, "kind": "prior_shift"},
    {"name": "temporal_shift_inverse", "id": 9, "train_zero": 0.0, "eval_zero": 0.0, "train_step": 1, "eval_step": -1, "kind": "temporal_shift"},
)


def _sequence(rng: np.random.Generator, length: int, fidelity: float, zero_probability: float, step: int) -> np.ndarray:
    sequence = np.empty(length, dtype=int)
    sequence[0] = int(rng.integers(0, ALPHABET))
    for index in range(1, length):
        if zero_probability > 0.0 and float(rng.random()) < zero_probability:
            sequence[index] = 0
        elif float(rng.random()) < fidelity:
            sequence[index] = (int(sequence[index - 1]) + int(step)) % ALPHABET
        else:
            sequence[index] = int(rng.integers(0, ALPHABET))
    return sequence


def _examples(rng: np.random.Generator, count: int, zero_probability: float, step: int) -> tuple[np.ndarray, np.ndarray]:
    windows = np.empty((count, BASE_WINDOW), dtype=int)
    labels = np.empty(count, dtype=int)
    for index in range(count):
        sequence = _sequence(rng, BASE_WALK, BASE_FIDELITY, zero_probability, step)
        labels[index] = int(sequence[-1])
        windows[index] = sequence[-(BASE_WINDOW + 1) : -1]
    return windows, labels


def _mix(temporal: np.ndarray, prior: np.ndarray, prior_weight: float) -> np.ndarray:
    return (1.0 - prior_weight) * temporal + prior_weight * prior


def _brier(probabilities: np.ndarray, labels: np.ndarray) -> float:
    onehot = np.eye(ALPHABET)[labels]
    return float(np.mean(np.sum((probabilities - onehot) ** 2, axis=1)))


def select_weight(temporal: np.ndarray, prior: np.ndarray, labels: np.ndarray) -> tuple[float, float]:
    """Lowest training Brier on the declared grid. Ties keep the smaller prior weight."""
    chosen = PRIOR_WEIGHTS[0]
    best = None
    for weight in PRIOR_WEIGHTS:
        score = _brier(_mix(temporal, prior, weight), labels)
        if best is None or score < best:
            best = score
            chosen = weight
    return chosen, float(best)


def _mean(rows: list[dict[str, Any]], key: str) -> float | None:
    values = [row[key] for row in rows if row[key] is not None]
    if not values:
        return None
    return float(np.mean(values))


def _arm_summary(rows: list[dict[str, Any]], updates: int) -> dict[str, Any]:
    return {
        "accuracy": _mean(rows, "accuracy"),
        "balanced_accuracy": _mean(rows, "balanced_accuracy"),
        "per_class_recall": [
            _mean([{"recall": row["per_class_recall"][cls]} for row in rows if row["per_class_recall"][cls] is not None], "recall")
            for cls in range(ALPHABET)
        ],
        "mean_support": [float(np.mean([row["per_class_support"][cls] for row in rows])) for cls in range(ALPHABET)],
        "brier": _mean(rows, "brier"),
        "log_loss": _mean(rows, "log_loss"),
        "calibration_ece": _mean(rows, "calibration_ece"),
        "updates": updates,
    }


def _condition(stream: int, seeds: list[int], spec: dict[str, Any]) -> dict[str, Any]:
    collected = {arm: [] for arm in ARMS}
    selected = []
    fit_zero_rate = []
    eval_zero_rate = []
    for seed in seeds:
        rng = np.random.default_rng([stream, int(seed), int(spec["id"])])
        fit = _examples(rng, FIT_STEPS, float(spec["train_zero"]), int(spec["train_step"]))
        calibration = _examples(rng, CALIBRATION_STEPS, float(spec["train_zero"]), int(spec["train_step"]))
        _mode, prior_calibration = _majority_probabilities(fit[1], len(calibration[1]))
        fit_seed = int(seed) + int(spec["id"]) * 100
        temporal_weights = _train_order(fit[0], fit[1], "order", fit_seed)
        shuffled_weights = _train_order(fit[0], fit[1], "shuffled", fit_seed)
        temporal_calibration = _predict_rows(temporal_weights, calibration[0], "order", fit_seed)
        chosen, _training_brier = select_weight(temporal_calibration, prior_calibration, calibration[1])
        if chosen not in PRIOR_WEIGHTS:
            raise RuntimeError("mixture weight left the declared grid")
        evaluation = _examples(rng, RETENTION_STEPS, float(spec["eval_zero"]), int(spec["eval_step"]))
        _mode, prior_evaluation = _majority_probabilities(fit[1], len(evaluation[1]))
        temporal_evaluation = _predict_rows(temporal_weights, evaluation[0], "order", fit_seed)
        shuffled_evaluation = _predict_rows(shuffled_weights, evaluation[0], "shuffled", fit_seed)
        combined_evaluation = _mix(temporal_evaluation, prior_evaluation, chosen)
        collected["prior"].append(_classification_metrics(evaluation[1], prior_evaluation))
        collected["temporal"].append(_classification_metrics(evaluation[1], temporal_evaluation))
        collected["shuffled"].append(_classification_metrics(evaluation[1], shuffled_evaluation))
        collected["combined"].append(_classification_metrics(evaluation[1], combined_evaluation))
        selected.append(float(chosen))
        fit_zero_rate.append(float(np.mean(fit[1] == 0)))
        eval_zero_rate.append(float(np.mean(evaluation[1] == 0)))
    summary = {
        "kind": spec["kind"],
        "train_zero": spec["train_zero"],
        "eval_zero": spec["eval_zero"],
        "train_step": spec["train_step"],
        "eval_step": spec["eval_step"],
        "fit_label_zero_rate": float(np.mean(fit_zero_rate)),
        "eval_label_zero_rate": float(np.mean(eval_zero_rate)),
        "selected_prior_weights": selected,
        "mean_prior_weight": float(np.mean(selected)),
        "prior_weight_counts": [{"weight": weight, "seeds": sum(item == weight for item in selected)} for weight in PRIOR_WEIGHTS],
        "comparisons_are_a_pass_rule": False,
    }
    updates = {"prior": 0, "temporal": FIT_STEPS, "shuffled": FIT_STEPS, "combined": FIT_STEPS}
    for arm in ARMS:
        summary[arm] = _arm_summary(collected[arm], updates[arm])
    combined_accuracy = summary["combined"]["accuracy"]
    combined_brier = summary["combined"]["brier"]
    combined_ece = summary["combined"]["calibration_ece"]
    summary["combined_versus_sources"] = {
        "accuracy_exceeds_prior": combined_accuracy > summary["prior"]["accuracy"],
        "accuracy_exceeds_temporal": combined_accuracy > summary["temporal"]["accuracy"],
        "accuracy_exceeds_both": combined_accuracy > summary["prior"]["accuracy"] and combined_accuracy > summary["temporal"]["accuracy"],
        "brier_below_prior": combined_brier < summary["prior"]["brier"],
        "brier_below_temporal": combined_brier < summary["temporal"]["brier"],
        "ece_below_prior": combined_ece < summary["prior"]["calibration_ece"],
        "ece_below_temporal": combined_ece < summary["temporal"]["calibration_ece"],
        "pass_rule": False,
    }
    return summary


def _block(stream: int, seeds: list[int]) -> dict[str, Any]:
    packed = {spec["name"]: _condition(stream, seeds, spec) for spec in CONDITIONS}
    packed["structure"] = {
        "conditions": [{key: spec[key] for key in ("name", "id", "kind", "train_zero", "eval_zero", "train_step", "eval_step")} for spec in CONDITIONS],
        "heldout_sets_parameters": False,
        "evaluation_labels_used_for_weight": False,
        "combination_required_to_win_every_row": False,
    }
    return packed


def e258_hypotheses(primary: dict[str, Any], heldout: dict[str, Any], seeds: list[int]) -> dict[str, Any]:
    def implementation_ok(block: dict[str, Any]) -> bool:
        if block["structure"]["heldout_sets_parameters"] is not False:
            return False
        if block["structure"]["evaluation_labels_used_for_weight"] is not False:
            return False
        if block["structure"]["combination_required_to_win_every_row"] is not False:
            return False
        for spec in CONDITIONS:
            row = block[spec["name"]]
            if row["kind"] != spec["kind"]:
                return False
            if row["train_step"] != spec["train_step"] or row["eval_step"] != spec["eval_step"]:
                return False
            if row["train_zero"] != spec["train_zero"] or row["eval_zero"] != spec["eval_zero"]:
                return False
            if len(row["selected_prior_weights"]) != len(seeds):
                return False
            if any(weight not in PRIOR_WEIGHTS for weight in row["selected_prior_weights"]):
                return False
            if row["comparisons_are_a_pass_rule"] is not False or row["combined_versus_sources"]["pass_rule"] is not False:
                return False
            for arm in ARMS:
                metrics = row[arm]
                if any(metrics[key] is None for key in ("accuracy", "balanced_accuracy", "brier", "log_loss", "calibration_ece")):
                    return False
                if len(metrics["per_class_recall"]) != ALPHABET:
                    return False
            if row["prior"]["updates"] != 0 or row["temporal"]["updates"] != FIT_STEPS:
                return False
        kinds = {spec["kind"] for spec in CONDITIONS}
        return {"matched", "prior_shift", "temporal_shift"} <= kinds

    def order_gap(block: dict[str, Any]) -> bool:
        row = block["matched_unforced"]
        return row["temporal"]["accuracy"] >= row["shuffled"]["accuracy"] + ORDER_MARGIN

    shifts_present = any(
        spec["kind"] == "prior_shift" and spec["train_step"] == spec["eval_step"] and spec["train_zero"] != spec["eval_zero"] for spec in CONDITIONS
    ) and any(
        spec["kind"] == "temporal_shift" and spec["train_step"] != spec["eval_step"] and spec["train_zero"] == spec["eval_zero"] for spec in CONDITIONS
    )
    level_declared = PRIOR_SHIFT_LEVEL in ZERO_PROBABILITIES and BASE_FIDELITY == 0.85 and BASE_WINDOW == 6
    return {
        "H1_the_mixture_is_fit_on_training_rows_and_both_shifts_are_scored": {
            "supported": implementation_ok(primary) and implementation_ok(heldout) and shifts_present and level_declared and seeds == list(range(20)),
            "evidence_label": "implementation_verification",
            "rule": "The prior, the ordered temporal model, the shuffled window, and the mixture share examples. The mixture weight is the training-calibration Brier minimum on 0, 0.25, 0.5, 0.75, and 1. Ties keep the smaller prior weight. Evaluation labels do not select it. One shift changes the zero-injection rate and keeps the successor step. One shift changes the successor step and keeps the zero-injection rate. Matched rows use the unforced successor and the declared zero rates 0.25, 0.40, 0.55, 0.70, and 0.85. Accuracy, balanced accuracy, per-class recall, Brier, log loss, and calibration are stored separately. The mixture is not required to win every row. Fidelity stays 0.85 and the window stays 6.",
        },
        "H2_matched_unforced_order_beats_the_shuffled_window": {
            "supported": order_gap(primary) and order_gap(heldout),
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "On the matched unforced successor, ordered retention accuracy exceeds the shuffled window by at least 0.08 on both blocks. That margin is the frozen order margin. It is not a rule for the mixture. The mixture is not required to beat the prior or the ordered model.",
        },
    }


def e258_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    if PRIOR_SHIFT_LEVEL not in ZERO_PROBABILITIES:
        raise RuntimeError("prior shift level is not one of the declared zero rates")
    if FIT_STEPS + CALIBRATION_STEPS != 200:
        raise RuntimeError("fit and calibration no longer partition the training length")
    seeds = list(PRIMARY_SEEDS) if seeds is None else [int(seed) for seed in seeds]
    primary = _block(E258_PRIMARY_STREAM, seeds)
    heldout = _block(E258_HELDOUT_STREAM, seeds)
    hypotheses = e258_hypotheses(primary, heldout, seeds)
    synthetic_items = [item for item in hypotheses.values() if item["evidence_label"] == "synthetic_mechanism_evidence"]
    implementation_items = [item for item in hypotheses.values() if item["evidence_label"] == "implementation_verification"]
    synthetic = bool(synthetic_items) and all(item["supported"] for item in synthetic_items)
    implementation = bool(implementation_items) and all(item["supported"] for item in implementation_items)
    return {
        "experiment_id": "E258",
        "follows": "D-030",
        "research_question": "RQ-003",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "adds_a_loop": False,
        "runtime_combiner": False,
        "parameters_adjusted_after_results": False,
        "replaces_e247_scores": False,
        "replaces_e255_scores": False,
        "replaces_e257_scores": False,
        "combination_required_to_win_every_row": False,
        "accuracy_alone_is_the_claim": False,
        "a_score_against_a_label_is_not_the_property": True,
        "heldout_sets_parameters": False,
        "evidence_labels": {
            "implementation_verification": "established" if implementation else "not_established",
            "synthetic_mechanism_evidence": "established" if synthetic else "not_established",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "comparison": (
            "Four arms share each draw. The prior uses training-fit label frequencies and takes no gradient steps. "
            "The temporal arm is the ordered successor model. The shuffled arm destroys window order. "
            "The mixture is a convex combination. Its prior weight minimizes multiclass Brier on calibration rows drawn from the training distribution, after the temporal model has been fit on earlier training rows. "
            "Evaluation rows are drawn after that choice and do not change it. "
            "A class-prior shift changes zero injection and keeps the successor step. A temporal shift replaces the successor step with its inverse and does not inject zeros. "
            "Accuracy, balanced accuracy, Brier, log loss, and calibration are stored separately. Beating both sources is recorded and is not a pass rule. "
            "The mixture is not a runtime component."
        ),
        "constants": {
            "fidelity": BASE_FIDELITY,
            "window": BASE_WINDOW,
            "walk": BASE_WALK,
            "alphabet": ALPHABET,
            "feature_dim": FEATURE_DIM,
            "fit_steps": FIT_STEPS,
            "calibration_steps": CALIBRATION_STEPS,
            "retention_steps": RETENTION_STEPS,
            "prior_weights": list(PRIOR_WEIGHTS),
            "tie_break": "smallest_prior_weight",
            "prior_shift_level": PRIOR_SHIFT_LEVEL,
            "order_margin": ORDER_MARGIN,
            "order_margin_applies_to_the_mixture": False,
            "fit_updates_temporal": FIT_STEPS,
            "fit_updates_prior": 0,
            "cpu_time_measured": False,
        },
        "seeds": seeds,
        "primary_stream": E258_PRIMARY_STREAM,
        "heldout_stream": E258_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
    }
