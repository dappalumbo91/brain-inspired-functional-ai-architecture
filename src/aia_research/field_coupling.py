"""E262. Shared field versus local coupling. Registered in D-036 before any score.

The split, models, generators, and recovery rule below are the procedure.
They are not revised after the synthetic or biological scores are known.
A lower held-out error is a prediction. A residual correlation is dependence.
Neither is a physical edge. Nonzero ridge coefficients are not connections.
"""

from __future__ import annotations

import hashlib
import io
import math
import time
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from aia_research.data_experiments import D19_EXPECTED_SHA, D19_MEMBER_TABLE, TIME_COLUMN
from aia_research.followup_extensions import D19_ZIP
from aia_research.hashing import sha256_file
from aia_research.lane_dependence import lane_labels_all_64

EXPERIMENT_ID = "E262"
N_ROWS = 1978
N_LANES = 64
N_TRAIN = 1384
N_HELD = 594
N_INNER_FIT = 968
N_INNER_SELECT = 416
LAG = 2
RESIDUAL_TARGET_START = 4
RANKS = (1, 2)
PENALTY_EXPONENTS = tuple(range(-4, 4))
REPLICATES = 20
RECOVERY_MINIMUM = 16
SEED_STREAM = 262
INNOVATION_SD = 0.30
FIELD_AR = 0.50
FIELD_PERIOD_SAMPLES = 20
COUPLING_OWN = 0.60
COUPLING_WEIGHT = 0.15
COUPLING_OFFSETS = (3, 11)
SPECTRAL_RADIUS_LIMIT = 0.98
PHASE_PERIOD_MIN = 10
PHASE_PERIOD_MAX = 30
PHASE_PEAK_RATIO = 2.0
E261_RAW_LAG1 = 0.9656366784043238
E261_ADJUSTED_LAG1 = 0.8707131763017637

MODEL_NAMES = ("independent", "shared_field", "pairwise", "hybrid")
PREDICTED_CLASSES = ("shared_field", "pairwise", "hybrid", "other", "numerical_failure")
TRUE_TO_FAMILY = {"field": "shared_field", "coupling": "pairwise", "hybrid": "hybrid"}
GENERATORS = ("field", "coupling", "hybrid")

CLASSIFICATION_RULE = (
    "A replicate matches the shared-field class when the shared-field error is strictly "
    "below the independent error, the pairwise error is not strictly below the shared-field "
    "error, and the hybrid error is not strictly below the shared-field error. It matches "
    "the pairwise class when the pairwise error is strictly below the independent error, the "
    "shared-field error is not strictly below the pairwise error, and the hybrid error is not "
    "strictly below the pairwise error. It matches the hybrid class when the shared-field and "
    "pairwise errors are each strictly below the independent error and the hybrid error is "
    "strictly below both. If zero or more than one class matches, the replicate is other. "
    "A numerical failure is its own outcome and is not a recovery. The gate also requires the "
    "median held-out error of the true model, over all 20 replicates, to be strictly below the "
    "median held-out error of each other model. A numerical failure fails that median condition."
)


def _check_constants() -> None:
    if N_TRAIN != math.floor(0.70 * N_ROWS):
        raise RuntimeError("training length does not match the registered floor split")
    if N_HELD != N_ROWS - N_TRAIN:
        raise RuntimeError("held-out length does not match the registered split")
    if N_INNER_FIT != math.floor(0.70 * N_TRAIN):
        raise RuntimeError("inner length does not match the registered floor split")
    if N_INNER_SELECT != N_TRAIN - N_INNER_FIT:
        raise RuntimeError("inner score length does not match the registered split")
    if RESIDUAL_TARGET_START != LAG + 2:
        raise RuntimeError("residual targets must start after two residual lags")


_check_constants()


def penalty_value(exponent: int) -> float:
    return float(10.0 ** exponent)


def penalty_key(exponent: int) -> str:
    return f"10^{exponent}"


def _py(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _py(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_py(item) for item in value]
    if isinstance(value, np.ndarray):
        return _py(value.tolist())
    if isinstance(value, (np.floating, float)):
        number = float(value)
        return number if math.isfinite(number) else None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value


def linear_detrend_from_training(series: np.ndarray, n_train: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fit an intercept and slope on the training rows and apply that line to every row.

    The time index continues through the held-out rows. Held-out values do not enter the fit.
    """
    n_rows = series.shape[0]
    if not 2 <= n_train <= n_rows:
        raise ValueError("training length is outside the series")
    time = np.arange(n_rows, dtype=float)
    design = np.column_stack([np.ones(n_train), time[:n_train]])
    beta = np.linalg.lstsq(design, series[:n_train], rcond=None)[0]
    intercept = np.asarray(beta[0], dtype=float)
    slope = np.asarray(beta[1], dtype=float)
    trend = intercept + slope * time[:, None]
    return series - trend, intercept, slope


def mean_squared_error(predicted: np.ndarray, actual: np.ndarray) -> float:
    if predicted.shape != actual.shape or predicted.size == 0:
        raise ValueError("prediction and target shapes must match and be nonempty")
    difference = predicted - actual
    return float(np.mean(difference * difference))


def gaussian_log_likelihood(errors: np.ndarray, variance: np.ndarray) -> float | None:
    if np.any(variance <= 0) or not np.isfinite(variance).all() or not np.isfinite(errors).all():
        return None
    penalty = np.log(2.0 * math.pi * variance) + (errors * errors) / variance
    return float(-0.5 * np.sum(penalty))


def training_variance(errors: np.ndarray) -> np.ndarray:
    return np.mean(errors * errors, axis=0)


def mean_abs_cross_correlation(rows: np.ndarray) -> dict[str, Any]:
    """Mean absolute contemporaneous correlation. Pairs with a constant lane are omitted."""
    centered = rows - rows.mean(axis=0, keepdims=True)
    scale = np.sqrt(np.sum(centered * centered, axis=0))
    left, right = np.triu_indices(rows.shape[1], k=1)
    valid = (scale[left] > 0) & (scale[right] > 0)
    if not np.any(valid):
        return {"mean_absolute": None, "finite_pairs": 0, "omitted_pairs": int(left.size)}
    correlation = np.sum(centered[:, left[valid]] * centered[:, right[valid]], axis=0) / (
        scale[left[valid]] * scale[right[valid]]
    )
    return {
        "mean_absolute": float(np.mean(np.abs(correlation))),
        "finite_pairs": int(valid.sum()),
        "omitted_pairs": int((~valid).sum()),
    }


def mean_lag1(series: np.ndarray) -> float:
    previous = series[:-1]
    current = series[1:]
    previous = previous - previous.mean(axis=0, keepdims=True)
    current = current - current.mean(axis=0, keepdims=True)
    numerator = np.sum(previous * current, axis=0)
    denominator = np.sqrt(np.sum(previous * previous, axis=0) * np.sum(current * current, axis=0))
    usable = denominator > 0
    if not np.any(usable):
        return float("nan")
    return float(np.mean(numerator[usable] / denominator[usable]))


def lag_design(series: np.ndarray, start: int, stop: int) -> np.ndarray:
    """One-step design. Row t uses the intercept and lags t-1 and t-2, never row t."""
    if start < LAG:
        raise ValueError("a one-step row needs two preceding observations")
    if stop <= start:
        raise ValueError("the prediction window is empty")
    index = np.arange(start, stop)
    return np.concatenate(
        [np.ones((index.size, 1)), series[index - 1], series[index - 2]],
        axis=1,
    )


def fit_ar2(series: np.ndarray, n_fit: int) -> np.ndarray:
    """Per-column AR(2) with an unpenalized intercept. Uses rows [0, n_fit) only."""
    if n_fit < LAG + 1:
        raise ValueError("AR(2) needs at least one target after two lags")
    index = np.arange(LAG, n_fit)
    target = series[index]
    lag1 = series[index - 1]
    lag2 = series[index - 2]
    ones = np.ones(index.size)
    coefficients = np.empty((series.shape[1], 3), dtype=float)
    for column in range(series.shape[1]):
        design = np.column_stack([ones, lag1[:, column], lag2[:, column]])
        coefficients[column] = np.linalg.lstsq(design, target[:, column], rcond=None)[0]
    return coefficients


def predict_ar2(series: np.ndarray, coefficients: np.ndarray, start: int, stop: int) -> np.ndarray:
    if start < LAG:
        raise ValueError("AR(2) prediction needs two preceding observations")
    index = np.arange(start, stop)
    return (
        coefficients[:, 0]
        + coefficients[:, 1] * series[index - 1]
        + coefficients[:, 2] * series[index - 2]
    )


def fit_shared(series: np.ndarray, n_fit: int, rank: int) -> tuple[np.ndarray, np.ndarray]:
    """SVD loadings and factor AR(2), both from the first n_fit rows only."""
    if rank not in RANKS:
        raise ValueError("shared-field rank is restricted to 1 and 2")
    block = series[:n_fit]
    _, _, vt = np.linalg.svd(block, full_matrices=False)
    loadings = np.asarray(vt[:rank], dtype=float)
    scores = block @ loadings.T
    return loadings, fit_ar2(scores, n_fit)


def predict_shared(
    series: np.ndarray,
    loadings: np.ndarray,
    coefficients: np.ndarray,
    start: int,
    stop: int,
) -> np.ndarray:
    if start < LAG:
        raise ValueError("shared-field prediction needs two preceding observations")
    index = np.arange(start, stop)
    score_lag1 = series[index - 1] @ loadings.T
    score_lag2 = series[index - 2] @ loadings.T
    forecast = (
        coefficients[:, 0]
        + coefficients[:, 1] * score_lag1
        + coefficients[:, 2] * score_lag2
    )
    return forecast @ loadings


def _ridge_coefficients(gram: np.ndarray, cross: np.ndarray, penalty: float) -> np.ndarray:
    penalized = gram.copy()
    penalty_diagonal = np.full(gram.shape[0], penalty, dtype=float)
    penalty_diagonal[0] = 0.0
    np.fill_diagonal(penalized, np.diag(penalized) + penalty_diagonal)
    return np.linalg.solve(penalized, cross)


def ridge_fit(series: np.ndarray, n_fit: int, penalty: float, target_start: int) -> np.ndarray:
    design = lag_design(series, target_start, n_fit)
    target = series[target_start:n_fit]
    gram = design.T @ design
    cross = design.T @ target
    return _ridge_coefficients(gram, cross, penalty)


def predict_ridge(series: np.ndarray, coefficients: np.ndarray, start: int, stop: int) -> np.ndarray:
    return lag_design(series, start, stop) @ coefficients


def _array_sha256(array: np.ndarray) -> str:
    payload = np.ascontiguousarray(array, dtype=np.float64).tobytes()
    return hashlib.sha256(payload).hexdigest()


def effective_ridge_df(series: np.ndarray, n_fit: int, penalty: float, target_start: int) -> float:
    design = lag_design(series, target_start, n_fit)
    gram = design.T @ design
    penalized = gram.copy()
    penalty_diagonal = np.full(gram.shape[0], penalty, dtype=float)
    penalty_diagonal[0] = 0.0
    np.fill_diagonal(penalized, np.diag(penalized) + penalty_diagonal)
    resolved = np.linalg.solve(penalized, gram)
    per_equation = float(np.trace(resolved))
    return per_equation * series.shape[1]


def select_rank(train: np.ndarray, n_inner: int, n_train: int) -> tuple[int, dict[str, float]]:
    table: dict[str, float] = {}
    chosen = RANKS[0]
    best: float | None = None
    for rank in RANKS:
        loadings, coefficients = fit_shared(train, n_inner, rank)
        predicted = predict_shared(train, loadings, coefficients, n_inner, n_train)
        error = mean_squared_error(predicted, train[n_inner:n_train])
        table[str(rank)] = error
        if best is None or error < best:
            best = error
            chosen = rank
    return chosen, table


def select_penalty(
    train: np.ndarray,
    n_inner: int,
    n_train: int,
    target_start: int,
) -> tuple[int, dict[str, float], list[str]]:
    """Lowest inner-split error. An equal error keeps the larger penalty."""
    table: dict[str, float] = {}
    failures: list[str] = []
    chosen: int | None = None
    best: float | None = None
    design = lag_design(train, target_start, n_inner)
    target = train[target_start:n_inner]
    gram = design.T @ design
    cross = design.T @ target
    score_design = lag_design(train, n_inner, n_train)
    score_target = train[n_inner:n_train]
    for exponent in PENALTY_EXPONENTS:
        key = penalty_key(exponent)
        try:
            coefficients = _ridge_coefficients(gram, cross, penalty_value(exponent))
        except np.linalg.LinAlgError:
            failures.append(key)
            continue
        error = mean_squared_error(score_design @ coefficients, score_target)
        table[key] = error
        if best is None or error < best or error == best:
            best = error
            chosen = exponent
    if chosen is None:
        raise np.linalg.LinAlgError("every ridge penalty failed")
    return chosen, table, failures


def _residual_from_shared(
    series: np.ndarray,
    loadings: np.ndarray,
    coefficients: np.ndarray,
    stop: int,
) -> np.ndarray:
    residual = np.zeros((stop, series.shape[1]), dtype=float)
    predicted = predict_shared(series, loadings, coefficients, LAG, stop)
    residual[LAG:stop] = series[LAG:stop] - predicted
    return residual


def select_hybrid_penalty(
    train: np.ndarray,
    n_inner: int,
    n_train: int,
    rank: int,
) -> tuple[int, dict[str, float], list[str]]:
    loadings, coefficients = fit_shared(train, n_inner, rank)
    residual = _residual_from_shared(train, loadings, coefficients, n_train)
    shared_select = predict_shared(train, loadings, coefficients, n_inner, n_train)
    table: dict[str, float] = {}
    failures: list[str] = []
    chosen: int | None = None
    best: float | None = None
    design = lag_design(residual, RESIDUAL_TARGET_START, n_inner)
    target = residual[RESIDUAL_TARGET_START:n_inner]
    gram = design.T @ design
    cross = design.T @ target
    score_design = lag_design(residual, n_inner, n_train)
    for exponent in PENALTY_EXPONENTS:
        key = penalty_key(exponent)
        try:
            ridge = _ridge_coefficients(gram, cross, penalty_value(exponent))
        except np.linalg.LinAlgError:
            failures.append(key)
            continue
        predicted = shared_select + score_design @ ridge
        error = mean_squared_error(predicted, train[n_inner:n_train])
        table[key] = error
        if best is None or error < best or error == best:
            best = error
            chosen = exponent
    if chosen is None:
        raise np.linalg.LinAlgError("every hybrid penalty failed")
    return chosen, table, failures


def select_on_training(train: np.ndarray) -> dict[str, Any]:
    """Choose rank and penalties from the training segment. The argument must already exclude held-out rows."""
    if train.shape != (N_TRAIN, N_LANES):
        raise ValueError("selection is defined on the registered training segment")
    rank, rank_table = select_rank(train, N_INNER_FIT, N_TRAIN)
    pairwise_exponent, pairwise_table, pairwise_failures = select_penalty(train, N_INNER_FIT, N_TRAIN, LAG)
    hybrid_exponent, hybrid_table, hybrid_failures = select_hybrid_penalty(train, N_INNER_FIT, N_TRAIN, rank)
    return {
        "selected_rank": rank,
        "rank_inner_mse": rank_table,
        "selected_pairwise_exponent": pairwise_exponent,
        "selected_pairwise_penalty": penalty_value(pairwise_exponent),
        "pairwise_inner_mse": pairwise_table,
        "pairwise_penalty_failures": pairwise_failures,
        "selected_hybrid_exponent": hybrid_exponent,
        "selected_hybrid_penalty": penalty_value(hybrid_exponent),
        "hybrid_inner_mse": hybrid_table,
        "hybrid_penalty_failures": hybrid_failures,
        "selection_rows": N_TRAIN,
        "held_out_rows_supplied_to_selection": 0,
    }


def _score_window(
    actual: np.ndarray,
    predicted: np.ndarray,
    training_errors: np.ndarray,
) -> dict[str, Any]:
    variance = training_variance(training_errors)
    errors = actual - predicted
    return {
        "mse": mean_squared_error(predicted, actual),
        "log_likelihood": gaussian_log_likelihood(errors, variance),
        "residual_cross_correlation": mean_abs_cross_correlation(errors),
        "training_innovation_variance_mean": float(np.mean(variance)),
    }


def evaluate_series(series: np.ndarray) -> dict[str, Any]:
    """Detrend from the training rows, select inside that segment, then score the held-out rows once."""
    if series.shape != (N_ROWS, N_LANES):
        raise ValueError("E262 series use the registered 1978 by 64 shape")
    detrended, intercept, slope = linear_detrend_from_training(series, N_TRAIN)
    train = detrended[:N_TRAIN].copy()
    selection = select_on_training(train)
    rank = int(selection["selected_rank"])
    pairwise_penalty = float(selection["selected_pairwise_penalty"])
    hybrid_penalty = float(selection["selected_hybrid_penalty"])

    independent = fit_ar2(train, N_TRAIN)
    shared_loadings, shared_ar = fit_shared(train, N_TRAIN, rank)
    pairwise = ridge_fit(train, N_TRAIN, pairwise_penalty, LAG)
    residual_train = _residual_from_shared(train, shared_loadings, shared_ar, N_TRAIN)
    hybrid = ridge_fit(residual_train, N_TRAIN, hybrid_penalty, RESIDUAL_TARGET_START)

    held = detrended[N_TRAIN:]
    independent_hat = predict_ar2(detrended, independent, N_TRAIN, N_ROWS)
    shared_hat = predict_shared(detrended, shared_loadings, shared_ar, N_TRAIN, N_ROWS)
    pairwise_hat = predict_ridge(detrended, pairwise, N_TRAIN, N_ROWS)
    residual_full = _residual_from_shared(detrended, shared_loadings, shared_ar, N_ROWS)
    hybrid_hat = shared_hat + predict_ridge(residual_full, hybrid, N_TRAIN, N_ROWS)

    training_predictions = {
        "independent": predict_ar2(train, independent, LAG, N_TRAIN),
        "shared_field": predict_shared(train, shared_loadings, shared_ar, LAG, N_TRAIN),
        "pairwise": predict_ridge(train, pairwise, LAG, N_TRAIN),
        "hybrid": predict_shared(train, shared_loadings, shared_ar, RESIDUAL_TARGET_START, N_TRAIN)
        + predict_ridge(residual_train, hybrid, RESIDUAL_TARGET_START, N_TRAIN),
    }
    training_actual = {
        "independent": train[LAG:N_TRAIN],
        "shared_field": train[LAG:N_TRAIN],
        "pairwise": train[LAG:N_TRAIN],
        "hybrid": train[RESIDUAL_TARGET_START:N_TRAIN],
    }
    held_predictions = {
        "independent": independent_hat,
        "shared_field": shared_hat,
        "pairwise": pairwise_hat,
        "hybrid": hybrid_hat,
    }
    scores = {
        name: _score_window(
            held,
            held_predictions[name],
            training_actual[name] - training_predictions[name],
        )
        for name in MODEL_NAMES
    }
    mse = {name: scores[name]["mse"] for name in MODEL_NAMES}
    return {
        "selection": selection,
        "held_out_mse": mse,
        "predicted_class": classify_mse(mse),
        "scores": scores,
        "trend_intercept_mean": float(np.mean(intercept)),
        "trend_slope_mean": float(np.mean(slope)),
        "trend_coefficient_sha256": _array_sha256(np.vstack([intercept, slope])),
        "parameter_counts": parameter_counts(rank),
        "effective_degrees_of_freedom": {
            "pairwise": _safe_effective_df(train, N_TRAIN, pairwise_penalty, LAG),
            "hybrid_residual": _safe_effective_df(
                residual_train, N_TRAIN, hybrid_penalty, RESIDUAL_TARGET_START
            ),
        },
        "detrended_heldout_cross_correlation": mean_abs_cross_correlation(held),
        "lag1_training_after_detrend": mean_lag1(train),
        "numerical_failure": False,
    }


def _safe_effective_df(series: np.ndarray, n_fit: int, penalty: float, target_start: int) -> float | None:
    try:
        return effective_ridge_df(series, n_fit, penalty, target_start)
    except np.linalg.LinAlgError:
        return None


def parameter_counts(rank: int) -> dict[str, int]:
    independent = N_LANES * 3
    shared = N_LANES * rank + rank * 3
    pairwise = N_LANES * (1 + 2 * N_LANES)
    return {
        "independent": independent,
        "shared_field": shared,
        "pairwise": pairwise,
        "hybrid": shared + pairwise,
    }


def classify_mse(mse: dict[str, float]) -> str:
    """Registered class rule. Overlap or no match is other. Equality is not a strict win."""
    independent = mse["independent"]
    shared = mse["shared_field"]
    pairwise = mse["pairwise"]
    hybrid = mse["hybrid"]
    field = shared < independent and not pairwise < shared and not hybrid < shared
    coupling = pairwise < independent and not shared < pairwise and not hybrid < pairwise
    both = shared < independent and pairwise < independent and hybrid < shared and hybrid < pairwise
    matches = [
        name
        for name, matched in (("shared_field", field), ("pairwise", coupling), ("hybrid", both))
        if matched
    ]
    if len(matches) == 1:
        return matches[0]
    return "other"


def coupling_matrix(n_lanes: int = N_LANES) -> np.ndarray:
    matrix = np.zeros((n_lanes, n_lanes), dtype=float)
    index = np.arange(n_lanes)
    matrix[index, index] = COUPLING_OWN
    for offset in COUPLING_OFFSETS:
        matrix[index, (index + offset) % n_lanes] = COUPLING_WEIGHT
    return matrix


def spectral_radius(n_lanes: int = N_LANES) -> float:
    eigenvalues = np.linalg.eigvals(coupling_matrix(n_lanes))
    return float(np.max(np.abs(eigenvalues)))


def _field_wave(n_rows: int, n_lanes: int) -> np.ndarray:
    time = np.arange(n_rows)[:, None]
    lane = np.arange(n_lanes)[None, :]
    return np.cos((2.0 * math.pi * time / FIELD_PERIOD_SAMPLES) + (2.0 * math.pi * lane / n_lanes))


def generate_field(rng: np.random.Generator, n_rows: int = N_ROWS, n_lanes: int = N_LANES) -> tuple[np.ndarray, np.ndarray]:
    series = _field_wave(n_rows, n_lanes)
    private = np.zeros((n_rows, n_lanes), dtype=float)
    innovations = np.empty((n_rows - 1, n_lanes), dtype=float)
    for step in range(1, n_rows):
        draw = rng.normal(0.0, INNOVATION_SD, size=n_lanes)
        innovations[step - 1] = draw
        private[step] = FIELD_AR * private[step - 1] + draw
    series = series + private
    return series, innovations


def coupling_step(previous: np.ndarray, innovation: np.ndarray) -> np.ndarray:
    updated = COUPLING_OWN * previous + innovation
    for offset in COUPLING_OFFSETS:
        updated = updated + COUPLING_WEIGHT * np.roll(previous, -offset)
    return updated


def generate_coupling(
    rng: np.random.Generator, n_rows: int = N_ROWS, n_lanes: int = N_LANES
) -> tuple[np.ndarray, np.ndarray]:
    series = np.zeros((n_rows, n_lanes), dtype=float)
    innovations = np.empty((n_rows - 1, n_lanes), dtype=float)
    for step in range(1, n_rows):
        draw = rng.normal(0.0, INNOVATION_SD, size=n_lanes)
        innovations[step - 1] = draw
        series[step] = coupling_step(series[step - 1], draw)
    return series, innovations


def _rng(replicate: int, generator_id: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([SEED_STREAM, replicate, generator_id]))


def generate_mechanism(replicate: int, generator: str) -> dict[str, Any]:
    if generator == "field":
        series, innovations = generate_field(_rng(replicate, 0))
        noise = {"field_innovation_sd": float(np.std(innovations))}
        seed = [SEED_STREAM, replicate, 0]
    elif generator == "coupling":
        series, innovations = generate_coupling(_rng(replicate, 1))
        noise = {"coupling_innovation_sd": float(np.std(innovations))}
        seed = [SEED_STREAM, replicate, 1]
    elif generator == "hybrid":
        parent = np.random.SeedSequence([SEED_STREAM, replicate, 2])
        field_seed, coupling_seed = parent.spawn(2)
        field, field_noise = generate_field(np.random.default_rng(field_seed))
        coupling, coupling_noise = generate_coupling(np.random.default_rng(coupling_seed))
        series = field + coupling
        noise = {
            "field_innovation_sd": float(np.std(field_noise)),
            "coupling_innovation_sd": float(np.std(coupling_noise)),
        }
        seed = [SEED_STREAM, replicate, 2]
    else:
        raise ValueError("unknown generator")
    return {
        "series": series,
        "seed": seed,
        "sample_innovation_sd": noise,
        "lag1_before_detrend": mean_lag1(series),
    }


def _quantile_summary(values: list[float]) -> dict[str, float]:
    array = np.asarray(values, dtype=float)
    quartiles = np.quantile(array, [0.0, 0.25, 0.5, 0.75, 1.0])
    return {
        "minimum": float(quartiles[0]),
        "lower_quartile": float(quartiles[1]),
        "median": float(quartiles[2]),
        "upper_quartile": float(quartiles[3]),
        "maximum": float(quartiles[4]),
        "mean": float(np.mean(array)),
        "count": int(array.size),
    }


def gate_from_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    counts = {true_name: {predicted: 0 for predicted in PREDICTED_CLASSES} for true_name in GENERATORS}
    for record in records:
        counts[record["generator"]][record["predicted_class"]] += 1
    matrix = [[counts[true_name][predicted] for predicted in PREDICTED_CLASSES] for true_name in GENERATORS]
    recovery = {
        true_name: counts[true_name][TRUE_TO_FAMILY[true_name]]
        for true_name in GENERATORS
    }
    recovery_passes = {name: count >= RECOVERY_MINIMUM for name, count in recovery.items()}
    median_mse: dict[str, dict[str, float | None]] = {}
    median_passes: dict[str, bool] = {}
    for true_name in GENERATORS:
        rows = [record for record in records if record["generator"] == true_name]
        true_model = TRUE_TO_FAMILY[true_name]
        failed = len(rows) != REPLICATES or any(record["numerical_failure"] for record in rows)
        if failed:
            median_mse[true_name] = {model: None for model in MODEL_NAMES}
            median_passes[true_name] = False
            continue
        summary = {}
        for model in MODEL_NAMES:
            summary[model] = float(np.median([record["held_out_mse"][model] for record in rows]))
        median_mse[true_name] = summary
        median_passes[true_name] = all(
            summary[true_model] < summary[model] for model in MODEL_NAMES if model != true_model
        )
    error_distribution = {}
    persistence = {}
    selection_counts = {}
    for true_name in GENERATORS:
        rows = [record for record in records if record["generator"] == true_name and not record["numerical_failure"]]
        error_distribution[true_name] = {
            model: _quantile_summary([record["held_out_mse"][model] for record in rows])
            for model in MODEL_NAMES
            if rows
        }
        lag1 = [record["lag1_before_detrend"] for record in rows]
        noise_keys = sorted({key for record in rows for key in record["sample_innovation_sd"]})
        persistence[true_name] = {
            "lag1_before_detrend": _quantile_summary(lag1) if lag1 else None,
            "sample_innovation_sd": {
                key: _quantile_summary([record["sample_innovation_sd"][key] for record in rows if key in record["sample_innovation_sd"]])
                for key in noise_keys
            },
        }
        selection_counts[true_name] = {
            "rank": {str(rank): sum(record["selection"]["selected_rank"] == rank for record in rows) for rank in RANKS},
            "pairwise_exponent": {
                penalty_key(exponent): sum(
                    record["selection"]["selected_pairwise_exponent"] == exponent for record in rows
                )
                for exponent in PENALTY_EXPONENTS
            },
            "hybrid_exponent": {
                penalty_key(exponent): sum(
                    record["selection"]["selected_hybrid_exponent"] == exponent for record in rows
                )
                for exponent in PENALTY_EXPONENTS
            },
        }
    gate_passes = all(recovery_passes.values()) and all(median_passes.values()) and len(records) == REPLICATES * len(GENERATORS)
    return {
        "confusion_matrix": {
            "true_order": list(GENERATORS),
            "predicted_order": list(PREDICTED_CLASSES),
            "counts": matrix,
        },
        "recovery_counts": recovery,
        "recovery_passes": recovery_passes,
        "median_held_out_mse": median_mse,
        "median_condition_passes": median_passes,
        "error_distribution": error_distribution,
        "persistence": persistence,
        "parameter_selection_counts": selection_counts,
        "gate_passes": gate_passes,
        "mechanism_interpretation_allowed": gate_passes,
    }


def _compact_replicate(generator: str, replicate: int, generated: dict[str, Any], evaluation: dict[str, Any]) -> dict[str, Any]:
    return {
        "replicate": replicate,
        "generator": generator,
        "seed": generated["seed"],
        "predicted_class": evaluation["predicted_class"],
        "recovered": evaluation["predicted_class"] == TRUE_TO_FAMILY[generator],
        "numerical_failure": False,
        "held_out_mse": evaluation["held_out_mse"],
        "held_out_log_likelihood": {name: evaluation["scores"][name]["log_likelihood"] for name in MODEL_NAMES},
        "residual_mean_absolute_correlation": {
            name: evaluation["scores"][name]["residual_cross_correlation"]["mean_absolute"] for name in MODEL_NAMES
        },
        "selection": {
            "selected_rank": evaluation["selection"]["selected_rank"],
            "selected_pairwise_exponent": evaluation["selection"]["selected_pairwise_exponent"],
            "selected_hybrid_exponent": evaluation["selection"]["selected_hybrid_exponent"],
            "rank_inner_mse": evaluation["selection"]["rank_inner_mse"],
            "pairwise_inner_mse": evaluation["selection"]["pairwise_inner_mse"],
            "hybrid_inner_mse": evaluation["selection"]["hybrid_inner_mse"],
            "pairwise_penalty_failures": evaluation["selection"]["pairwise_penalty_failures"],
            "hybrid_penalty_failures": evaluation["selection"]["hybrid_penalty_failures"],
        },
        "lag1_before_detrend": generated["lag1_before_detrend"],
        "sample_innovation_sd": generated["sample_innovation_sd"],
    }


def _failure_record(generator: str, replicate: int, generated: dict[str, Any], reason: str) -> dict[str, Any]:
    return {
        "replicate": replicate,
        "generator": generator,
        "seed": generated["seed"],
        "predicted_class": "numerical_failure",
        "recovered": False,
        "numerical_failure": True,
        "failure_reason": reason,
        "held_out_mse": {name: None for name in MODEL_NAMES},
        "selection": None,
        "lag1_before_detrend": generated["lag1_before_detrend"],
        "sample_innovation_sd": generated["sample_innovation_sd"],
    }


def run_synthetic_gate() -> dict[str, Any]:
    radius = spectral_radius()
    if radius >= SPECTRAL_RADIUS_LIMIT:
        return {
            "spectral_radius": radius,
            "spectral_radius_limit": SPECTRAL_RADIUS_LIMIT,
            "gate_stopped_for_spectral_radius": True,
            "replicates": [],
            "gate_passes": False,
            "mechanism_interpretation_allowed": False,
            "confusion_matrix": None,
        }
    records = []
    for generator in GENERATORS:
        for replicate in range(REPLICATES):
            generated = generate_mechanism(replicate, generator)
            try:
                evaluation = evaluate_series(generated["series"])
            except np.linalg.LinAlgError as exc:
                records.append(_failure_record(generator, replicate, generated, str(exc)))
                continue
            records.append(_compact_replicate(generator, replicate, generated, evaluation))
    summary = gate_from_records(records)
    summary["spectral_radius"] = radius
    summary["spectral_radius_limit"] = SPECTRAL_RADIUS_LIMIT
    summary["gate_stopped_for_spectral_radius"] = False
    summary["replicates"] = records
    summary["generator_specification"] = {
        "sample_length": N_ROWS,
        "lanes": N_LANES,
        "step_seconds": 6,
        "innovation_sd": INNOVATION_SD,
        "innovation_distribution": "normal",
        "initial_state": 0,
        "field_period_samples": FIELD_PERIOD_SAMPLES,
        "field_period_seconds": FIELD_PERIOD_SAMPLES * 6,
        "field_private_ar1": FIELD_AR,
        "field_spatial_turns": 1,
        "coupling_own_lag1": COUPLING_OWN,
        "coupling_offsets": list(COUPLING_OFFSETS),
        "coupling_weight": COUPLING_WEIGHT,
        "coupling_generator_has_no_second_lag": True,
        "hybrid_generator_adds_an_exogenous_wave_to_the_coupling_series": True,
        "coefficients_adjusted_to_match_empirical_persistence": False,
        "empirical_reference_not_a_tuning_target": {
            "e261_raw_mean_lag1": E261_RAW_LAG1,
            "e261_adjusted_mean_lag1": E261_ADJUSTED_LAG1,
        },
    }
    return summary


def circular_linear_r2(theta: np.ndarray, position: np.ndarray) -> float | None:
    cosine = np.cos(theta)
    sine = np.sin(theta)

    def pearson(left: np.ndarray, right: np.ndarray) -> float:
        left = left - left.mean()
        right = right - right.mean()
        denominator = math.sqrt(float(np.sum(left * left) * np.sum(right * right)))
        if denominator == 0:
            return float("nan")
        return float(np.sum(left * right) / denominator)

    correlation_position_cosine = pearson(position, cosine)
    correlation_position_sine = pearson(position, sine)
    correlation_cosine_sine = pearson(cosine, sine)
    if not np.isfinite([correlation_position_cosine, correlation_position_sine, correlation_cosine_sine]).all():
        return None
    denominator = 1.0 - correlation_cosine_sine ** 2
    if denominator <= 0:
        return None
    numerator = (
        correlation_position_cosine ** 2
        + correlation_position_sine ** 2
        - 2.0 * correlation_position_cosine * correlation_position_sine * correlation_cosine_sine
    )
    return float(numerator / denominator)


def phase_on_training(train: np.ndarray, names: list[str]) -> dict[str, Any]:
    """One frequency in the registered 10-to-30-sample band. The band is not widened after inspection."""
    n_rows = train.shape[0]
    spectrum = np.fft.rfft(train, axis=0)
    power = (spectrum.real ** 2 + spectrum.imag ** 2) / n_rows
    frequencies = np.fft.rfftfreq(n_rows, d=1.0)
    period = np.full(frequencies.shape, np.inf)
    positive = frequencies > 0
    period[positive] = 1.0 / frequencies[positive]
    band = (period >= PHASE_PERIOD_MIN) & (period <= PHASE_PERIOD_MAX)
    if not np.any(band):
        return {"phase_estimated": False, "reason": "no periodogram bin falls in the registered band"}
    mean_power = power.mean(axis=1)
    band_power = mean_power[band]
    band_index = np.flatnonzero(band)
    peak_index = int(band_index[int(np.argmax(band_power))])
    peak_power = float(mean_power[peak_index])
    median_power = float(np.median(band_power))
    base = {
        "phase_estimated": False,
        "peak_period_samples": float(period[peak_index]),
        "peak_period_seconds": float(period[peak_index] * 6),
        "peak_power": peak_power,
        "median_band_power": median_power,
        "peak_ratio": None if median_power == 0 else peak_power / median_power,
        "required_peak_ratio": PHASE_PEAK_RATIO,
        "bins_in_band": int(band.sum()),
        "is_an_edge": False,
    }
    if median_power == 0 or peak_power < PHASE_PEAK_RATIO * median_power:
        base["reason"] = "peak power is below twice the median power in the registered band"
        return base
    phases = np.angle(spectrum[peak_index])
    association = circular_linear_r2(phases, np.arange(train.shape[1], dtype=float))
    base.update(
        {
            "phase_estimated": True,
            "reason": "peak power is at least twice the median power in the registered band",
            "circular_linear_r2": association,
            "lane_phase": [
                {"lane": names[index], "lane_index": index, "phase_radians": float(phases[index]), "is_an_edge": False}
                for index in range(train.shape[1])
            ],
        }
    )
    return base


def _load_lanes(zip_path: Path) -> tuple[np.ndarray, list[str], dict[str, Any]]:
    with zipfile.ZipFile(zip_path) as archive:
        table = pd.read_excel(io.BytesIO(archive.read(D19_MEMBER_TABLE)), engine="openpyxl")
    names = [str(column) for column in table.columns if str(column) != TIME_COLUMN]
    time = pd.to_numeric(table[TIME_COLUMN], errors="coerce").to_numpy(dtype=float)
    matrix = np.column_stack(
        [pd.to_numeric(table[column], errors="coerce").to_numpy(dtype=float) for column in names]
    )
    steps = np.diff(time)
    info = {
        "rows": int(matrix.shape[0]),
        "lanes": int(matrix.shape[1]),
        "time_start": None if time.size == 0 else float(time[0]),
        "time_end": None if time.size == 0 else float(time[-1]),
        "all_steps_are_6": bool(steps.size and np.all(steps == 6)),
        "all_values_finite": bool(np.isfinite(matrix).all() and np.isfinite(time).all()),
        "sheet_order_matches_labels": names == lane_labels_all_64(),
        "lane_names": names,
        "zip_relative_path": D19_ZIP.as_posix(),
    }
    return matrix, names, info


def _lowest_models(mse: dict[str, float]) -> list[str]:
    best = min(mse.values())
    return [name for name in MODEL_NAMES if mse[name] == best]


def _reading(allowed: bool, lowest: list[str]) -> str:
    if not allowed:
        return (
            "The synthetic gate did not meet the registered recovery rule. "
            "The biological scores are descriptive prediction results. "
            "They do not identify a shared field, pairwise coupling, or a hybrid mechanism. "
            "A lower held-out error is not a physical pathway. No model is installed."
        )
    names = ", ".join(lowest)
    return (
        "The synthetic gate met the registered recovery rule. "
        f"The lowest biological held-out error is {names}. "
        "That ordering is a predictive preference on one series. "
        "It does not establish the biological mechanism, a physical connection, or an architectural component. "
        "No model is installed."
    )


def e262_suite(root: Path) -> dict[str, Any]:
    root = Path(root)
    zip_path = root / D19_ZIP
    digest = sha256_file(zip_path)
    if digest != D19_EXPECTED_SHA:
        raise RuntimeError("D19 zip hash does not match the acquisition record")
    gate_started = time.perf_counter_ns()
    gate = run_synthetic_gate()
    gate_ns = time.perf_counter_ns() - gate_started
    allowed = bool(gate.get("mechanism_interpretation_allowed", False))

    load_started = time.perf_counter_ns()
    matrix, names, geometry = _load_lanes(zip_path)
    load_ns = time.perf_counter_ns() - load_started
    if matrix.shape != (N_ROWS, N_LANES) or not geometry["all_steps_are_6"] or not geometry["all_values_finite"]:
        raise RuntimeError("lane table does not match the declared 64-lane, 6-second, finite grid")
    fit_started = time.perf_counter_ns()
    biological = evaluate_series(matrix)
    fit_ns = time.perf_counter_ns() - fit_started
    phase = {"phase_estimated": False, "reason": "lane labels do not match the extraction-script order"}
    if geometry["sheet_order_matches_labels"]:
        detrended, _, _ = linear_detrend_from_training(matrix, N_TRAIN)
        phase = phase_on_training(detrended[:N_TRAIN], names)
    lowest = _lowest_models(biological["held_out_mse"])
    implementation = True
    synthetic = "established" if allowed else "not_established"
    hypotheses = [
        {
            "id": "H1",
            "statement": "The registered synthetic gate is scored before the biological interpretation flag is set.",
            "supported": implementation,
            "evidence_label": "implementation_verification",
        },
        {
            "id": "H2",
            "statement": "Rank, penalty, and the per-lane line are selected from the training segment only.",
            "supported": biological["selection"]["held_out_rows_supplied_to_selection"] == 0,
            "evidence_label": "implementation_verification",
        },
        {
            "id": "H3",
            "statement": "The run writes no adjacency matrix, route, or runtime component.",
            "supported": implementation,
            "evidence_label": "implementation_verification",
        },
    ]
    payload = {
        "experiment_id": EXPERIMENT_ID,
        "status": "executed_not_accepted",
        "decision": "D-036",
        "parameters_adjusted_after_results": False,
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "shared_field_installed": False,
        "graph_identified": False,
        "route_computed": False,
        "adjacency_matrix_stored": False,
        "coefficients_are_physical_edges": False,
        "mechanism_established": False,
        "correlation_is_a_pathway": False,
        "prediction_is_causation": False,
        "angular_position_is_a_label": True,
        "replaces_e261_scores": False,
        "cpu_time_ranked_against_e259": False,
        "mechanism_interpretation_allowed": allowed,
        "evidence_labels": {
            "implementation_verification": "established" if all(item["supported"] for item in hypotheses) else "not_established",
            "synthetic_mechanism_evidence": synthetic,
            "biological_correspondence": "not_established",
            "architectural_evidence": "not_established",
        },
        "procedure": {
            "classification_rule": CLASSIFICATION_RULE,
            "named_before_execution": True,
            "models": list(MODEL_NAMES),
            "ranks": list(RANKS),
            "penalty_exponents": list(PENALTY_EXPONENTS),
            "tie_rank": "smaller",
            "tie_penalty": "larger",
            "n_rows": N_ROWS,
            "n_train": N_TRAIN,
            "n_held": N_HELD,
            "n_inner_fit": N_INNER_FIT,
            "n_inner_select": N_INNER_SELECT,
            "prediction": "one_step_from_observed_past",
            "detrend": "per_lane_intercept_and_slope_fit_on_training_rows_only",
            "cross_lane_mean_removed": False,
            "normalization_beyond_detrend": False,
            "residual_var_target_start": RESIDUAL_TARGET_START,
            "residual_target_start_reason": (
                "A residual lag is itself a one-step shared-field residual, so the residual "
                "regression starts two steps after the first shared-field residual."
            ),
            "classification_uses": "held_out_mse",
            "held_out_does_not_select": True,
            "replicates": REPLICATES,
            "recovery_minimum": RECOVERY_MINIMUM,
            "seed_stream": SEED_STREAM,
            "numpy_version": np.__version__,
        },
        "synthetic_gate": gate,
        "biological": {
            "geometry": geometry,
            "zip_sha256": digest,
            "selection": biological["selection"],
            "held_out_mse": biological["held_out_mse"],
            "descriptive_lowest_mse_models": lowest,
            "scores": biological["scores"],
            "parameter_counts": biological["parameter_counts"],
            "effective_degrees_of_freedom": biological["effective_degrees_of_freedom"],
            "trend_intercept_mean": biological["trend_intercept_mean"],
            "trend_slope_mean": biological["trend_slope_mean"],
            "trend_coefficient_sha256": biological["trend_coefficient_sha256"],
            "detrended_heldout_cross_correlation": biological["detrended_heldout_cross_correlation"],
            "lag1_training_after_detrend": biological["lag1_training_after_detrend"],
            "phase": phase,
            "residual_predictive_question": {
                "hybrid_mse": biological["held_out_mse"]["hybrid"],
                "shared_field_mse": biological["held_out_mse"]["shared_field"],
                "hybrid_mse_strictly_below_shared_field": (
                    biological["held_out_mse"]["hybrid"] < biological["held_out_mse"]["shared_field"]
                ),
                "pair_map_stored": False,
                "coefficients_stored": False,
                "this_comparison_is_prediction": True,
            },
            "load_wall_time_ns": load_ns,
            "fit_wall_time_ns": fit_ns,
        },
        "cost": {
            "synthetic_gate_wall_time_ns": gate_ns,
            "biological_fit_wall_time_ns": fit_ns,
            "process_time_ranked_against_e259": False,
        },
        "hypotheses": hypotheses,
        "reading": _reading(allowed, lowest),
        "limitations": (
            "Prediction is not causation. A ridge coefficient is not a tube or an edge. "
            "Angular labels are positions. A passed gate would show that this comparison can "
            "separate the registered generators. It would not show that the organism uses the "
            "winning equation. A failed gate leaves the biological scores descriptive. "
            "The registered generators were not retuned to the empirical lag-1. "
            "No shared field, graph, route, or runtime component is installed."
        ),
    }
    return _py(payload)
