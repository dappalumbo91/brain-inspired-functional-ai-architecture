"""E261. Cross-lane dependence against surrogates. No route is built.

The comparisons, lags, nulls, and multiple-comparison rules below are the
procedure. They are not revised after the pairwise correlations are known.
Correlation is not a pathway. A lagged correlation is not a transmission.
Angular position is a label. A shared driver that is not an instantaneous
mean can remain after the common-mode adjustment, and the circular-shift
null removes that alignment too, so a rejection does not identify an edge.
"""

from __future__ import annotations

import io
import json
import math
import time
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from aia_research.baseline_experiments import _detrend, _series_summary
from aia_research.data_experiments import D19_EXPECTED_SHA, D19_MEMBER_TABLE, TIME_COLUMN
from aia_research.followup_extensions import D19_ZIP
from aia_research.hashing import sha256_file

EXPERIMENT_ID = "E261"
N_LANES = 64
LAGS = (0, 1, 2)
SURROGATE_DRAWS = 200
SHUFFLE_DRAWS = 200
SURROGATE_STREAM = 261
SHUFFLE_STREAM = 2612
FDR_Q = 0.05
BONFERRONI_ALPHA = 0.05
TOP_LABELS = 10
ANGLE_FORMULA = "lane_index * (360 / NUM_LANES) - 90"
ADJUSTED = "common_mode_then_detrend"

# Aggregates that enter the corrected summary family when the sheet order
# matches the extraction script. Distance contrasts are added only then.
# That switch uses column names, not correlation magnitudes.
BASE_SUMMARIES = (
    "mean_within_lane_lag1_raw",
    "mean_within_lane_lag1_common_mode_then_detrend",
    "mean_abs_cross_lag0_raw",
    "mean_abs_cross_lag0_common_mode_then_detrend",
    "mean_abs_cross_lag1_common_mode_then_detrend",
    "mean_abs_cross_lag2_common_mode_then_detrend",
    "max_abs_cross_lag0_common_mode_then_detrend",
)
DISTANCE_SUMMARIES = (
    "mean_abs_cross_lag0_adjusted_circular_distance_1",
    "mean_abs_cross_lag0_adjusted_circular_distance_32",
)
WITHIN_LANE_SUMMARIES = frozenset(
    {
        "mean_within_lane_lag1_raw",
        "mean_within_lane_lag1_common_mode_then_detrend",
    }
)

SHARED_DRIVER_LIMITATION = (
    "Dependence that remains after subtracting the instantaneous cross-lane mean, "
    "and that exceeds a circular-shift null, is still compatible with a shared "
    "spatiotemporal driver such as a traveling wave. The adjustment removes only "
    "that instantaneous mean. Independent circular shifts destroy both a direct "
    "alignment and a shared driver's alignment, so the test does not separate "
    "those accounts. Correlation is not a pathway. Lagged correlation is not "
    "causal transmission. No graph edge and no route is inferred."
)


def lane_labels_all_64() -> list[str]:
    """Row-major labels A1..A8, B1..B8, ..., H1..H8, matching the extraction script."""
    labels = []
    for row in range(8):
        letter = chr(ord("A") + row)
        for column in range(1, 9):
            labels.append(f"{letter}{column}")
    return labels


def summary_names(sheet_order_matches_lane_index: bool) -> tuple[str, ...]:
    if sheet_order_matches_lane_index:
        return BASE_SUMMARIES + DISTANCE_SUMMARIES
    return BASE_SUMMARIES


def pairwise_family_size(n_lanes: int = N_LANES, lags: tuple[int, ...] = LAGS) -> int:
    if 0 not in lags:
        raise ValueError("lag 0 is part of the declared family")
    positive = sum(1 for lag in lags if lag > 0)
    contemporaneous = n_lanes * (n_lanes - 1) // 2
    directed = positive * n_lanes * (n_lanes - 1)
    return contemporaneous + directed


def minimum_monte_carlo_p(draws: int) -> float:
    return 1.0 / (draws + 1.0)


def bonferroni_threshold(family_size: int, alpha: float = BONFERRONI_ALPHA) -> float:
    return alpha / family_size


def bonferroni_rejection_impossible(draws: int, family_size: int, alpha: float = BONFERRONI_ALPHA) -> bool:
    """True when every attainable Monte Carlo p-value sits above the Bonferroni bound."""
    return minimum_monte_carlo_p(draws) > bonferroni_threshold(family_size, alpha)


def circular_distance(left: int, right: int, n_lanes: int = N_LANES) -> int:
    span = abs(left - right) % n_lanes
    return min(span, n_lanes - span)


def distance_pairs(distance: int, n_lanes: int = N_LANES) -> list[tuple[int, int]]:
    """Unique unordered pairs at one circular distance, including the wrap-around pair."""
    found = []
    seen: set[tuple[int, int]] = set()
    for left in range(n_lanes):
        right = (left + distance) % n_lanes
        key = (left, right) if left < right else (right, left)
        if key not in seen:
            seen.add(key)
            found.append(key)
    return found


def benjamini_hochberg_reject(p_values: np.ndarray, q: float = FDR_Q) -> np.ndarray:
    """Reject the prefix through the largest rank that meets its BH threshold."""
    p_values = np.asarray(p_values, dtype=float)
    reject = np.zeros(p_values.shape, dtype=bool)
    if p_values.size == 0:
        return reject
    if not np.all(np.isfinite(p_values)):
        raise ValueError("Benjamini-Hochberg received a non-finite p-value")
    order = np.argsort(p_values, kind="mergesort")
    ranked = p_values[order]
    thresholds = (np.arange(1, p_values.size + 1, dtype=float) / p_values.size) * q
    below = ranked <= thresholds
    if not np.any(below):
        return reject
    cutoff_rank = int(np.max(np.flatnonzero(below)))
    reject[order[: cutoff_rank + 1]] = True
    return reject


def lagged_correlation(matrix: np.ndarray, lag: int) -> np.ndarray:
    """Pearson correlation of every column pair at a fixed non-circular lag."""
    if lag < 0:
        raise ValueError("lag is non-negative")
    if lag == 0:
        left = matrix
        right = matrix
    else:
        left = matrix[:-lag]
        right = matrix[lag:]
    left = left - left.mean(axis=0, keepdims=True)
    right = right - right.mean(axis=0, keepdims=True)
    left_norm = np.linalg.norm(left, axis=0)
    right_norm = np.linalg.norm(right, axis=0)
    denominator = np.outer(left_norm, right_norm)
    correlation = (left.T @ right) / denominator
    correlation = np.where(denominator == 0.0, np.nan, correlation)
    return correlation


def shift_columns(matrix: np.ndarray, offsets: np.ndarray) -> np.ndarray:
    """Circularly shift each column. Do not detrend or reorder values inside the column."""
    shifted = np.empty_like(matrix)
    for index, offset in enumerate(offsets):
        shifted[:, index] = np.roll(matrix[:, index], int(offset))
    return shifted


def permute_columns(matrix: np.ndarray, generator: np.random.Generator) -> np.ndarray:
    """Independently permute time inside each column."""
    permuted = np.empty_like(matrix)
    for index in range(matrix.shape[1]):
        permuted[:, index] = generator.permutation(matrix[:, index])
    return permuted


def mean_lag1(matrix: np.ndarray) -> float:
    left = matrix[:-1]
    right = matrix[1:]
    left = left - left.mean(axis=0, keepdims=True)
    right = right - right.mean(axis=0, keepdims=True)
    denominator = np.linalg.norm(left, axis=0) * np.linalg.norm(right, axis=0)
    correlation = np.sum(left * right, axis=0) / denominator
    usable = correlation[denominator > 0.0]
    if usable.size == 0 or not np.all(np.isfinite(usable)):
        return float("nan")
    return float(np.mean(usable))


def _upper_abs(correlation: np.ndarray) -> np.ndarray:
    return np.abs(correlation[np.triu_indices(correlation.shape[0], k=1)])


def _directed_abs(correlation: np.ndarray) -> np.ndarray:
    mask = ~np.eye(correlation.shape[0], dtype=bool)
    return np.abs(correlation[mask])


def _pair_mean(correlation: np.ndarray, pairs: list[tuple[int, int]]) -> float:
    values = np.array([correlation[left, right] for left, right in pairs], dtype=float)
    return float(np.mean(np.abs(values)))


def adjusted_cross_stats(
    correlations: dict[int, np.ndarray],
    near_pairs: list[tuple[int, int]] | None,
    far_pairs: list[tuple[int, int]] | None,
) -> dict[str, float]:
    lag0 = _upper_abs(correlations[0])
    stats = {
        "mean_abs_cross_lag0_common_mode_then_detrend": float(np.mean(lag0)),
        "mean_abs_cross_lag1_common_mode_then_detrend": float(np.mean(_directed_abs(correlations[1]))),
        "mean_abs_cross_lag2_common_mode_then_detrend": float(np.mean(_directed_abs(correlations[2]))),
        "max_abs_cross_lag0_common_mode_then_detrend": float(np.max(lag0)),
    }
    if near_pairs is not None and far_pairs is not None:
        stats["mean_abs_cross_lag0_adjusted_circular_distance_1"] = _pair_mean(correlations[0], near_pairs)
        stats["mean_abs_cross_lag0_adjusted_circular_distance_32"] = _pair_mean(correlations[0], far_pairs)
    return stats


def _representations(matrix: np.ndarray) -> dict[str, np.ndarray]:
    detrended = np.column_stack([_detrend(matrix[:, column]) for column in range(matrix.shape[1])])
    common = matrix - matrix.mean(axis=1, keepdims=True)
    both = np.column_stack([_detrend(common[:, column]) for column in range(common.shape[1])])
    return {
        "raw": matrix,
        "linear_detrend": detrended,
        "common_mode": common,
        ADJUSTED: both,
    }


def _pairwise_indices(n_lanes: int = N_LANES) -> dict[int, tuple[np.ndarray, np.ndarray]]:
    lag0_rows, lag0_cols = np.triu_indices(n_lanes, k=1)
    directed = ~np.eye(n_lanes, dtype=bool)
    directed_rows, directed_cols = np.where(directed)
    return {
        0: (lag0_rows, lag0_cols),
        1: (directed_rows, directed_cols),
        2: (directed_rows, directed_cols),
    }


def _gather(correlation: np.ndarray, rows: np.ndarray, cols: np.ndarray) -> np.ndarray:
    return correlation[rows, cols]


def _load_table(zip_path: Path) -> tuple[np.ndarray, list[str], dict[str, Any]]:
    with zipfile.ZipFile(zip_path) as archive:
        table = pd.read_excel(io.BytesIO(archive.read(D19_MEMBER_TABLE)), engine="openpyxl")
    names = [str(column) for column in table.columns if str(column) != TIME_COLUMN]
    time = pd.to_numeric(table[TIME_COLUMN], errors="coerce").to_numpy(dtype=float)
    matrix = np.column_stack([pd.to_numeric(table[column], errors="coerce").to_numpy(dtype=float) for column in names])
    steps = np.diff(time)
    info = {
        "rows": int(matrix.shape[0]),
        "lanes": int(matrix.shape[1]),
        "time_start": None if time.size == 0 else float(time[0]),
        "time_end": None if time.size == 0 else float(time[-1]),
        "step_seconds_unique": [float(value) for value in np.unique(steps)] if steps.size else [],
        "all_steps_are_6": bool(steps.size and np.all(steps == 6)),
        "all_values_finite": bool(np.isfinite(matrix).all()),
        "lane_names": names,
    }
    return matrix, names, info


def _persistence_block(matrix: np.ndarray) -> dict[str, Any]:
    summary = _series_summary(matrix)
    values = []
    for column in range(matrix.shape[1]):
        column_values = matrix[:, column]
        left = column_values[:-1]
        right = column_values[1:]
        if float(np.std(left)) == 0.0 or float(np.std(right)) == 0.0:
            continue
        values.append(float(np.corrcoef(left, right)[0, 1]))
    array = np.array(values, dtype=float)
    descriptive_se = None if array.size < 2 else float(np.std(array, ddof=1) / math.sqrt(array.size))
    summary["descriptive_sd"] = None if array.size < 2 else float(np.std(array, ddof=1))
    summary["descriptive_se_lanes_not_independent"] = descriptive_se
    return summary


def _jackknife_se(correlation: np.ndarray, selector: str, pairs: list[tuple[int, int]] | None = None) -> float | None:
    n_lanes = correlation.shape[0]
    partials = []
    for omitted in range(n_lanes):
        keep = np.ones(n_lanes, dtype=bool)
        keep[omitted] = False
        kept = correlation[np.ix_(keep, keep)]
        if selector == "upper":
            partials.append(float(np.mean(_upper_abs(kept))))
        elif selector == "directed":
            partials.append(float(np.mean(_directed_abs(kept))))
        elif selector == "pairs":
            assert pairs is not None
            retained = [(left, right) for left, right in pairs if left != omitted and right != omitted]
            remapped = []
            index_map = {old: new for new, old in enumerate(np.flatnonzero(keep))}
            for left, right in retained:
                remapped.append((index_map[left], index_map[right]))
            partials.append(_pair_mean(kept, remapped))
        else:
            raise ValueError(selector)
    array = np.array(partials, dtype=float)
    if not np.all(np.isfinite(array)):
        return None
    center = float(np.mean(array))
    return float(math.sqrt(((n_lanes - 1) / n_lanes) * np.sum((array - center) ** 2)))


def _interval(center: float, se: float | None) -> dict[str, float | None]:
    if se is None or not math.isfinite(se):
        return {"low": None, "high": None, "se": None}
    return {"low": center - 1.96 * se, "high": center + 1.96 * se, "se": se}


def _exceedance_p(null_values: list[float], observed: float) -> float:
    exceedances = sum(value >= observed for value in null_values)
    return (1.0 + exceedances) / (1.0 + len(null_values))


def _half_p(null_values: list[float], observed: float) -> tuple[float, float, bool]:
    midpoint = len(null_values) // 2
    first = _exceedance_p(null_values[:midpoint], observed)
    second = _exceedance_p(null_values[midpoint:], observed)
    agree = (first < 0.05) == (second < 0.05)
    return first, second, agree


def _null_block(null_values: list[float], observed: float) -> dict[str, Any]:
    array = np.array(null_values, dtype=float)
    first, second, agree = _half_p(null_values, observed)
    return {
        "observed": observed,
        "null_mean": float(np.mean(array)),
        "null_sd": float(np.std(array, ddof=1)),
        "null_quantile_95": float(np.quantile(array, 0.95)),
        "p_greater": _exceedance_p(null_values, observed),
        "first_half_p_greater": first,
        "second_half_p_greater": second,
        "halves_agree_uncorrected_0_05": agree,
        "draws": len(null_values),
    }


def _top_labels(
    names: list[str],
    correlations: dict[int, np.ndarray],
    p_values: np.ndarray,
    reject: np.ndarray,
    sheet_order_matches: bool,
) -> list[dict[str, Any]]:
    indices = _pairwise_indices()
    pieces = []
    cursor = 0
    for lag in LAGS:
        rows, cols = indices[lag]
        gathered = _gather(correlations[lag], rows, cols)
        piece_p = p_values[cursor : cursor + gathered.size]
        piece_reject = reject[cursor : cursor + gathered.size]
        cursor += gathered.size
        pieces.append((lag, rows, cols, gathered, piece_p, piece_reject))
    candidates = []
    for lag, rows, cols, gathered, piece_p, piece_reject in pieces:
        for position, value in enumerate(gathered):
            candidates.append(
                (
                    abs(float(value)),
                    lag,
                    int(rows[position]),
                    int(cols[position]),
                    float(value),
                    float(piece_p[position]),
                    bool(piece_reject[position]),
                )
            )
    candidates.sort(key=lambda item: (-item[0], item[1], item[2], item[3]))
    labels = []
    for absolute, lag, left, right, value, p_value, rejected in candidates[:TOP_LABELS]:
        entry = {
            "left_lane": names[left],
            "right_lane": names[right],
            "left_index": left,
            "right_index": right,
            "lag": lag,
            "correlation": value,
            "absolute_correlation": absolute,
            "surrogate_p": p_value,
            "benjamini_hochberg_rejects": rejected,
            "is_an_edge": False,
        }
        if sheet_order_matches:
            entry["circular_distance_label"] = circular_distance(left, right)
        labels.append(entry)
    return labels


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


def e261_suite(root: Path) -> dict[str, Any]:
    root = Path(root)
    zip_path = root / D19_ZIP
    e256_path = root / "experiments" / "E256" / "result.json"
    e260_path = root / "experiments" / "E260" / "result.json"
    e256_before = e256_path.read_bytes() if e256_path.exists() else None
    e260_before = e260_path.read_bytes() if e260_path.exists() else None
    digest = sha256_file(zip_path)
    load_started = time.perf_counter_ns()
    matrix, names, table_info = _load_table(zip_path)
    load_ns = time.perf_counter_ns() - load_started
    if digest != D19_EXPECTED_SHA:
        raise RuntimeError("D19 zip hash does not match the acquisition record")
    if table_info["lanes"] != N_LANES or not table_info["all_steps_are_6"] or not table_info["all_values_finite"]:
        raise RuntimeError("lane table does not match the declared 64-lane, 6-second, finite grid")
    sheet_order_matches = names == lane_labels_all_64()
    representations = _representations(matrix)
    persistence = {name: _persistence_block(values) for name, values in representations.items()}
    stored_e256 = json.loads(e256_before.decode("utf-8")) if e256_before is not None else None
    stored_means = None
    if isinstance(stored_e256, dict):
        block = stored_e256.get("physarum_persistence", {})
        stored_means = {
            "raw": block.get("raw_lag1", {}).get("mean"),
            "linear_detrend": block.get("after_linear_detrend", {}).get("mean"),
            "common_mode": block.get("after_common_mode", {}).get("mean"),
            ADJUSTED: block.get("after_common_mode_and_detrend", {}).get("mean"),
        }
    recomputed_means = {name: persistence[name]["mean"] for name in persistence}
    e256_abs_diff = None
    if stored_means is not None and all(value is not None for value in stored_means.values()):
        e256_abs_diff = {
            name: abs(float(recomputed_means[name]) - float(stored_means[name])) for name in stored_means
        }
        if any(diff > 1e-12 for diff in e256_abs_diff.values()):
            raise RuntimeError("within-lane recomputation does not match the E256 record")
    vector_means = {name: mean_lag1(values) for name, values in representations.items()}
    if any(abs(vector_means[name] - recomputed_means[name]) > 1e-12 for name in vector_means):
        raise RuntimeError("vectorized lag-1 does not match the E256 lag-1 definition")

    near = distance_pairs(1) if sheet_order_matches else None
    far = distance_pairs(32) if sheet_order_matches else None
    indices = _pairwise_indices()
    family_size = pairwise_family_size()
    names_in_family = summary_names(sheet_order_matches)

    score_started = time.perf_counter_ns()
    cpu_started = time.process_time()
    observed_correlations = {
        "raw": {lag: lagged_correlation(representations["raw"], lag) for lag in LAGS},
        ADJUSTED: {lag: lagged_correlation(representations[ADJUSTED], lag) for lag in LAGS},
        "linear_detrend": {0: lagged_correlation(representations["linear_detrend"], 0)},
        "common_mode": {0: lagged_correlation(representations["common_mode"], 0)},
    }
    observed_stats = {
        "mean_within_lane_lag1_raw": recomputed_means["raw"],
        "mean_within_lane_lag1_common_mode_then_detrend": recomputed_means[ADJUSTED],
        "mean_abs_cross_lag0_raw": float(np.mean(_upper_abs(observed_correlations["raw"][0]))),
    }
    observed_stats.update(adjusted_cross_stats(observed_correlations[ADJUSTED], near, far))
    observed_pair = np.concatenate(
        [_gather(observed_correlations[ADJUSTED][lag], *indices[lag]) for lag in LAGS]
    )
    if observed_pair.size != family_size or not np.all(np.isfinite(observed_pair)):
        raise RuntimeError("adjusted pairwise family is not the declared finite set")

    surrogate = np.random.default_rng(SURROGATE_STREAM)
    shuffle = np.random.default_rng(SHUFFLE_STREAM)
    n_time = matrix.shape[0]
    null_samples: dict[str, list[float]] = {name: [] for name in names_in_family}
    secondary_samples: dict[str, list[float]] = {
        name: [] for name in names_in_family if name not in WITHIN_LANE_SUMMARIES
    }
    preservation_samples: list[float] = []
    pair_exceedances = np.zeros(family_size, dtype=np.int32)
    for _draw in range(SURROGATE_DRAWS):
        raw_offsets = surrogate.integers(1, n_time, size=N_LANES)
        adjusted_offsets = surrogate.integers(1, n_time, size=N_LANES)
        shifted_raw = shift_columns(representations["raw"], raw_offsets)
        shifted_adjusted = shift_columns(representations[ADJUSTED], adjusted_offsets)
        preservation_samples.append(mean_lag1(shifted_adjusted))
        shifted_raw_lag0 = lagged_correlation(shifted_raw, 0)
        shifted_adjusted_corr = {lag: lagged_correlation(shifted_adjusted, lag) for lag in LAGS}
        draw_stats = {
            "mean_within_lane_lag1_raw": mean_lag1(shifted_raw),
            "mean_within_lane_lag1_common_mode_then_detrend": preservation_samples[-1],
            "mean_abs_cross_lag0_raw": float(np.mean(_upper_abs(shifted_raw_lag0))),
        }
        draw_stats.update(adjusted_cross_stats(shifted_adjusted_corr, near, far))
        for name in names_in_family:
            if name not in WITHIN_LANE_SUMMARIES:
                null_samples[name].append(draw_stats[name])
        shifted_pair = np.concatenate(
            [_gather(shifted_adjusted_corr[lag], *indices[lag]) for lag in LAGS]
        )
        pair_exceedances += np.abs(shifted_pair) >= np.abs(observed_pair)

    for _draw in range(SHUFFLE_DRAWS):
        permuted_raw = permute_columns(representations["raw"], shuffle)
        permuted_adjusted = permute_columns(representations[ADJUSTED], shuffle)
        permuted_corr = {lag: lagged_correlation(permuted_adjusted, lag) for lag in LAGS}
        draw_stats = {
            "mean_within_lane_lag1_raw": mean_lag1(permuted_raw),
            "mean_within_lane_lag1_common_mode_then_detrend": mean_lag1(permuted_adjusted),
            "mean_abs_cross_lag0_raw": float(np.mean(_upper_abs(lagged_correlation(permuted_raw, 0)))),
        }
        draw_stats.update(adjusted_cross_stats(permuted_corr, near, far))
        for name in secondary_samples:
            secondary_samples[name].append(draw_stats[name])
        for name in WITHIN_LANE_SUMMARIES:
            null_samples[name].append(draw_stats[name])

    summary_rows = []
    summary_p = []
    for name in names_in_family:
        block = _null_block(null_samples[name], float(observed_stats[name]))
        block["name"] = name
        block["null"] = "within_lane_permutation" if name in WITHIN_LANE_SUMMARIES else "circular_shift"
        block["in_benjamini_hochberg_family"] = True
        if name in secondary_samples:
            block["secondary_shuffle_p_greater"] = _exceedance_p(secondary_samples[name], float(observed_stats[name]))
            block["secondary_shuffle_is_not_the_primary_null"] = True
        summary_rows.append(block)
        summary_p.append(block["p_greater"])
    summary_p_array = np.array(summary_p, dtype=float)
    summary_reject = benjamini_hochberg_reject(summary_p_array, FDR_Q)
    for row, rejected in zip(summary_rows, summary_reject):
        row["benjamini_hochberg_rejects"] = bool(rejected)

    pair_p = (1.0 + pair_exceedances) / (1.0 + SURROGATE_DRAWS)
    pair_reject = benjamini_hochberg_reject(pair_p, FDR_Q)
    bonferroni_cut = bonferroni_threshold(family_size)
    bonferroni_reject = pair_p <= bonferroni_cut
    score_ns = time.perf_counter_ns() - score_started
    cpu_seconds = time.process_time() - cpu_started
    clock = time.get_clock_info("process_time")

    jackknife = {
        "mean_abs_cross_lag0_raw": _jackknife_se(observed_correlations["raw"][0], "upper"),
        "mean_abs_cross_lag0_common_mode_then_detrend": _jackknife_se(observed_correlations[ADJUSTED][0], "upper"),
        "mean_abs_cross_lag1_common_mode_then_detrend": _jackknife_se(observed_correlations[ADJUSTED][1], "directed"),
        "mean_abs_cross_lag2_common_mode_then_detrend": _jackknife_se(observed_correlations[ADJUSTED][2], "directed"),
    }
    if near is not None and far is not None:
        jackknife["mean_abs_cross_lag0_adjusted_circular_distance_1"] = _jackknife_se(
            observed_correlations[ADJUSTED][0], "pairs", near
        )
        jackknife["mean_abs_cross_lag0_adjusted_circular_distance_32"] = _jackknife_se(
            observed_correlations[ADJUSTED][0], "pairs", far
        )
    for row in summary_rows:
        se = jackknife.get(row["name"])
        if se is None:
            row["lane_jackknife_interval_95"] = None
        else:
            row["lane_jackknife_interval_95"] = _interval(row["observed"], se)
            row["lane_jackknife_does_not_replace_the_surrogate_test"] = True
    within_lane_se = {
        "mean_within_lane_lag1_raw": persistence["raw"]["descriptive_se_lanes_not_independent"],
        "mean_within_lane_lag1_common_mode_then_detrend": persistence[ADJUSTED]["descriptive_se_lanes_not_independent"],
    }
    for row in summary_rows:
        if row["name"] in within_lane_se:
            row["descriptive_se_lanes_not_independent"] = within_lane_se[row["name"]]
            row["descriptive_se_is_not_an_independent_sample_interval"] = True

    descriptive = {
        "within_lane_lag1": persistence,
        "mean_abs_cross_lag0_linear_detrend": float(np.mean(_upper_abs(observed_correlations["linear_detrend"][0]))),
        "mean_abs_cross_lag0_common_mode": float(np.mean(_upper_abs(observed_correlations["common_mode"][0]))),
        "mean_abs_cross_lag1_raw": float(np.mean(_directed_abs(observed_correlations["raw"][1]))),
        "mean_abs_cross_lag2_raw": float(np.mean(_directed_abs(observed_correlations["raw"][2]))),
        "role": "measured_and_not_added_to_the_corrected_family",
    }
    e256_after = e256_path.read_bytes() if e256_path.exists() else None
    e260_after = e260_path.read_bytes() if e260_path.exists() else None
    sources_unchanged = (
        e256_before == e256_after
        and e260_before == e260_after
        and sha256_file(zip_path) == D19_EXPECTED_SHA
    )
    no_route = True
    hypotheses = {
        "H1_declared_dependence_procedure_runs_and_writes_no_route": {
            "supported": bool(sources_unchanged and no_route and family_size == 10080 and len(summary_rows) == len(names_in_family)),
            "evidence_label": "implementation_verification",
            "rule": "Lags are 0, 1, and 2. The pairwise family is the 10080 fully adjusted pairs. Benjamini-Hochberg at q=0.05 is the correction. Bonferroni is a sensitivity bound. The primary cross-lane null is an independent circular shift after adjustment. The within-lane null is a time permutation. No edge list is written.",
        },
        "H2_e256_and_the_source_zip_stay_unchanged": {
            "supported": bool(sources_unchanged and e256_abs_diff is not None and all(diff <= 1e-12 for diff in e256_abs_diff.values())),
            "evidence_label": "implementation_verification",
            "rule": "The D19 zip hash stays on the acquisition record. The E256 result bytes stay in place. Recomputed within-lane means match that record. E260 bytes stay in place.",
        },
        "H3_angle_is_a_label_and_dependence_is_not_a_path": {
            "supported": bool(no_route),
            "evidence_label": "implementation_verification",
            "rule": "Column order is compared with the extraction script's lane labels. A distance contrast uses that label only when the names match, and it is not an edge. The shared-driver limitation is stored either way.",
        },
    }
    verified = all(item["supported"] for item in hypotheses.values())
    payload = {
        "experiment_id": EXPERIMENT_ID,
        "follows": "E256",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "adds_a_loop": False,
        "graph_identified": False,
        "route_computed": False,
        "angular_step_used_as_edge": False,
        "correlation_is_a_pathway": False,
        "lagged_correlation_is_causal": False,
        "shared_driver_distinguished": False,
        "solution_partition_tested": False,
        "full_correlation_matrix_stored": False,
        "adjacency_matrix_stored": False,
        "chara_rescanned": False,
        "replaces_e256_scores": False,
        "replaces_e260_scores": False,
        "ess_gated_resampling_is_this_experiment": False,
        "parameters_adjusted_after_results": False,
        "inhibition_installed": False,
        "evidence_labels": {
            "implementation_verification": "established" if verified else "not_established",
            "synthetic_mechanism_evidence": "not_applicable",
            "biological_correspondence": "not_established",
            "architectural_evidence": "not_established",
        },
        "procedure": {
            "lags": list(LAGS),
            "adjusted_representation": "subtract the cross-lane mean, then linear-detrend each lane",
            "re_detrend_after_shift": False,
            "summary_correction": "benjamini_hochberg",
            "pairwise_correction": "benjamini_hochberg",
            "fdr_q": FDR_Q,
            "pairwise_family_size": family_size,
            "pairwise_representation": ADJUSTED,
            "lag0_pairs": "upper triangle i<j",
            "positive_lag_pairs": "directed i!=j",
            "summary_tests": list(names_in_family),
            "within_lane_null": "independent time permutation",
            "cross_lane_null": "independent circular shift of each lane by an offset uniform on 1..n-1",
            "surrogate_draws": SURROGATE_DRAWS,
            "shuffle_draws": SHUFFLE_DRAWS,
            "surrogate_stream": SURROGATE_STREAM,
            "shuffle_stream": SHUFFLE_STREAM,
            "surrogate_draw_order": "raw offsets, then adjusted offsets, from stream 261",
            "shuffle_draw_order": "permute raw columns in index order, then adjusted columns, from stream 2612",
            "surrogate_preserves": [
                "each lane's multiset of values",
                "each lane's circular autocovariance at every lag",
            ],
            "surrogate_destroys": [
                "cross-lane time alignment",
                "alignment of a synchronous shared driver",
                "fixed-lag alignment across lanes",
            ],
            "surrogate_is_not_a_null_for": "within-lane persistence",
            "shuffle_preserves": ["each lane's marginal distribution"],
            "shuffle_destroys": [
                "within-lane temporal order",
                "within-lane autocorrelation",
                "cross-lane alignment",
            ],
            "shuffle_warning": "A time shuffle underestimates correlation variance when series are persistent. It is not the primary cross-lane null.",
            "bonferroni_alpha": BONFERRONI_ALPHA,
            "bonferroni_threshold": bonferroni_cut,
            "minimum_pairwise_p": minimum_monte_carlo_p(SURROGATE_DRAWS),
            "bonferroni_rejection_impossible_at_this_draw_budget": bonferroni_rejection_impossible(
                SURROGATE_DRAWS, family_size
            ),
            "named_before_pairwise_inspection": True,
        },
        "limitation": SHARED_DRIVER_LIMITATION,
        "geometry_label": {
            "angle_formula": ANGLE_FORMULA,
            "sheet_order_matches_lane_labels_all_64": sheet_order_matches,
            "sheet_order_check_uses_names_not_correlations": True,
            "distance_contrasts_estimated": sheet_order_matches,
            "distance_contrast_is_an_edge": False,
        },
        "source": {
            "zip_relative_path": D19_ZIP.as_posix(),
            "zip_sha256": digest,
            "table_member": D19_MEMBER_TABLE,
            "e256_sha256": sha256_file(e256_path) if e256_path.exists() else None,
            "e260_sha256": sha256_file(e260_path) if e260_path.exists() else None,
            "e256_mean_absolute_difference": e256_abs_diff,
            "table": {key: value for key, value in table_info.items() if key != "lane_names"},
        },
        "within_lane_persistence": persistence,
        "circular_shift_preservation_check": {
            "statistic": "mean within-lane lag-1 on the adjusted series after each circular shift",
            "observed": recomputed_means[ADJUSTED],
            "surrogate_mean": float(np.mean(preservation_samples)),
            "role": "The shift is not a null for persistence. The surrogate mean should stay near the observed mean.",
        },
        "summary_tests": summary_rows,
        "descriptive_not_in_the_corrected_family": descriptive,
        "pairwise": {
            "family_size": family_size,
            "benjamini_hochberg_rejections": int(np.sum(pair_reject)),
            "bonferroni_rejections": int(np.sum(bonferroni_reject)),
            "smallest_p": float(np.min(pair_p)),
            "pairs_at_minimum_p": int(np.sum(pair_p <= minimum_monte_carlo_p(SURROGATE_DRAWS) + 1e-15)),
            "mean_absolute_correlation": float(np.mean(np.abs(observed_pair))),
            "median_absolute_correlation": float(np.median(np.abs(observed_pair))),
            "max_absolute_correlation": float(np.max(np.abs(observed_pair))),
            "largest_absolute_correlations_not_edges": _top_labels(
                names, observed_correlations[ADJUSTED], pair_p, pair_reject, sheet_order_matches
            ),
        },
        "cost": {
            "load_wall_nanoseconds": load_ns,
            "score_wall_nanoseconds": score_ns,
            "score_process_seconds": cpu_seconds,
            "process_time_resolution_seconds": clock.resolution,
            "cpu_time_ranked_against_e259": False,
            "timer": "time.perf_counter_ns for wall time; time.process_time reported with its resolution and not used to rank E259",
        },
        "hypotheses": hypotheses,
    }
    return _py(payload)
