"""E263. Diagnose the E262 recovery failure without changing E262.

The criteria are D-038. They are not revised after these scores.
A biological series is not loaded. A cause label is not an architecture decision.
"""

from __future__ import annotations

import math
import time
from pathlib import Path
from typing import Any

import numpy as np

from aia_research.field_coupling import (
    LAG,
    MODEL_NAMES,
    N_HELD,
    N_LANES,
    N_ROWS,
    N_TRAIN,
    PENALTY_EXPONENTS,
    _field_wave,
    _py,
    classify_mse,
    evaluate_series,
    fit_shared,
    generate_coupling,
    generate_field,
    linear_detrend_from_training,
    mean_squared_error,
    penalty_key,
    penalty_value,
    predict_ridge,
    predict_shared,
    ridge_fit,
)
from aia_research.hashing import sha256_file

EXPERIMENT_ID = "E263"
SEED_STREAM = 263
REPLICATES = 20
RECOVERY_MINIMUM = 16
PENALTY_DISAGREE_MINIMUM = 10
PENALTY_RELATIVE_GAP = 1.1
NOISELESS_VAF_MIN = 0.99
QUADRATURE_CONTEMPORANEOUS_MAX = 0.05
QUADRATURE_LAG_MIN = 0.99
NOISELESS_SHARED_MSE_MAX = 1e-3
FIELD_VISIBLE_VAF = 0.30
NOISE_SD_TARGET = 0.30
NOISE_SD_TOLERANCE = 0.02
INDEPENDENT_AR = (0.50, 0.20)
INDEPENDENT_SD = 0.30
FACTOR_INNOVATION_SD = 0.05
FACTOR_PRIVATE_SD = 0.05
E262_SHA = "789ad550ba6e474128abedc8673da4d4b31697a975f23fc3740ccbc848a0a55b"
CAUSE_ORDER = (
    "model_specification",
    "model_complexity",
    "fundamental_ambiguity",
    "selection_methodology",
    "insufficient_statistical_information",
)
READINGS = {
    "model_specification": (
        "A preregistered specification check failed. The noiseless wave was not in the "
        "rank-2 field representation, the registered detrend left it unpredictable, the "
        "selected rank was not 2, or a generator's innovation scale disagreed with 0.30."
    ),
    "model_complexity": (
        "On data with no cross-lane terms, the dense ridge VAR had a lower median held-out "
        "error than the independent model that generated the data. Flexibility can win the "
        "unchanged comparison without a cross-lane mechanism."
    ),
    "fundamental_ambiguity": (
        "The factor generator met the shared-field recovery rule, and the traveling-field "
        "generator was still labeled pairwise. One-step error can prefer a different family "
        "from the one that generated the series."
    ),
    "selection_methodology": (
        "On the traveling-field generator, the penalty chosen inside the training segment "
        "disagreed with the penalty that scored best on the held-out segment often enough "
        "to meet the preregistered count."
    ),
    "insufficient_statistical_information": (
        "The rank-2 fraction of the detrended traveling-field training block stayed below 0.30. "
        "The shared wave was not a large part of the matrix the field model factorizes."
    ),
    "mixed_or_unresolved": (
        "None of the preregistered cause flags met its rule. The E262 failure is not assigned "
        "to one of the five named causes by this diagnostic."
    ),
}


def classify_diagnosis(flags: dict[str, bool]) -> dict[str, Any]:
    contributing = [name for name in CAUSE_ORDER if flags[name]]
    primary = contributing[0] if contributing else "mixed_or_unresolved"
    return {
        "primary_cause": primary,
        "contributing_causes": contributing,
        "multiple_causes": len(contributing) >= 2,
        "mechanism_interpretation_allowed": False,
        "architecture_decision_follows": False,
    }


def _correlation(left: np.ndarray, right: np.ndarray) -> float:
    left = left - float(np.mean(left))
    right = right - float(np.mean(right))
    scale = float(np.linalg.norm(left) * np.linalg.norm(right))
    if scale == 0.0:
        return 0.0
    return float(np.dot(left, right) / scale)


def quadrature(scores: np.ndarray) -> dict[str, float | int | None]:
    contemporaneous = abs(_correlation(scores[:, 0], scores[:, 1]))
    best = 0.0
    best_lag = 0
    for lag in range(1, 11):
        forward = abs(_correlation(scores[:-lag, 0], scores[lag:, 1]))
        backward = abs(_correlation(scores[:-lag, 1], scores[lag:, 0]))
        if forward >= best:
            best = forward
            best_lag = lag
        if backward >= best:
            best = backward
            best_lag = -lag
    return {
        "contemporaneous_absolute_correlation": contemporaneous,
        "best_lag_absolute_correlation": best,
        "best_lag": best_lag,
    }


def rank2_fraction(block: np.ndarray) -> float:
    singular = np.linalg.svd(block, full_matrices=False, compute_uv=False)
    total = float(np.sum(singular**2))
    if total == 0.0:
        return 0.0
    return float((singular[0] ** 2 + singular[1] ** 2) / total)


def _median(values: list[float]) -> float:
    return float(np.median(np.asarray(values, dtype=float)))


def _completed(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [record for record in records if not record["numerical_failure"]]


def _mse_medians(records: list[dict[str, Any]]) -> dict[str, float] | None:
    if len(records) != REPLICATES or len(_completed(records)) != REPLICATES:
        return None
    return {name: _median([record["held_out_mse"][name] for record in records]) for name in MODEL_NAMES}


def _class_count(records: list[dict[str, Any]], label: str) -> int:
    return sum(record["predicted_class"] == label for record in _completed(records))


def _family_recovered(records: list[dict[str, Any]], family: str) -> bool:
    medians = _mse_medians(records)
    if medians is None:
        return False
    enough_labels = _class_count(records, family) >= RECOVERY_MINIMUM
    true_model_leads = all(medians[family] < medians[name] for name in MODEL_NAMES if name != family)
    return enough_labels and true_model_leads


def _bic(mse: dict[str, float], rank: int, pairwise_df: float | None, hybrid_df: float | None) -> dict[str, float]:
    observations = float(N_HELD * N_LANES)
    penalty = math.log(observations)
    shared_parameters = N_LANES * rank + rank * 3
    complexity = {
        "independent": float(N_LANES * 3),
        "shared_field": float(shared_parameters),
        "pairwise": float(pairwise_df if pairwise_df is not None else N_LANES * (1 + 2 * N_LANES)),
        "hybrid": float(shared_parameters + (hybrid_df if hybrid_df is not None else N_LANES * (1 + 2 * N_LANES))),
    }
    return {
        name: observations * math.log(mse[name]) + complexity[name] * penalty
        for name in MODEL_NAMES
    }


def _independent_series(rng: np.random.Generator) -> tuple[np.ndarray, float]:
    series = np.zeros((N_ROWS, N_LANES), dtype=float)
    draws = []
    own_lag1, own_lag2 = INDEPENDENT_AR
    for step in range(2, N_ROWS):
        draw = rng.normal(0.0, INDEPENDENT_SD, size=N_LANES)
        draws.append(draw)
        series[step] = own_lag1 * series[step - 1] + own_lag2 * series[step - 2] + draw
    return series, float(np.std(np.concatenate(draws)))


def _factor_series(rng: np.random.Generator) -> tuple[np.ndarray, dict[str, float]]:
    angle = 2.0 * math.pi / 20.0
    ar1 = 2.0 * math.cos(angle)
    lane = np.arange(N_LANES)
    loadings = np.vstack([np.cos(2.0 * math.pi * lane / N_LANES), np.sin(2.0 * math.pi * lane / N_LANES)])
    loadings /= np.linalg.norm(loadings, axis=1, keepdims=True)
    scores = np.zeros((N_ROWS, 2), dtype=float)
    factor_draws = []
    for step in range(2, N_ROWS):
        draw = rng.normal(0.0, FACTOR_INNOVATION_SD, size=2)
        factor_draws.append(draw)
        scores[step] = ar1 * scores[step - 1] - scores[step - 2] + draw
    private = rng.normal(0.0, FACTOR_PRIVATE_SD, size=(N_ROWS, N_LANES))
    series = scores @ loadings + private
    return series, {
        "factor_innovation_sd": float(np.std(np.concatenate(factor_draws))),
        "private_sd": float(np.std(private)),
    }


def _combined_series(replicate: int) -> tuple[np.ndarray, dict[str, float], list[int]]:
    parent = np.random.SeedSequence([SEED_STREAM, 5, replicate])
    field_seed, coupling_seed = parent.spawn(2)
    field, field_noise = generate_field(np.random.default_rng(field_seed))
    coupling, coupling_noise = generate_coupling(np.random.default_rng(coupling_seed))
    return field + coupling, {
        "field_innovation_sd": float(np.std(field_noise)),
        "coupling_innovation_sd": float(np.std(coupling_noise)),
    }, [SEED_STREAM, 5, replicate]


def _case_series(case_code: int, replicate: int) -> tuple[np.ndarray, dict[str, float], list[int]]:
    if case_code == 5:
        return _combined_series(replicate)
    rng = np.random.default_rng(np.random.SeedSequence([SEED_STREAM, case_code, replicate]))
    seed = [SEED_STREAM, case_code, replicate]
    if case_code == 1:
        series, scale = _independent_series(rng)
        return series, {"innovation_sd": scale}, seed
    if case_code == 2:
        series, scale = _factor_series(rng)
        return series, scale, seed
    if case_code == 3:
        series, innovations = generate_field(rng)
        return series, {"field_innovation_sd": float(np.std(innovations))}, seed
    if case_code == 4:
        series, innovations = generate_coupling(rng)
        return series, {"coupling_innovation_sd": float(np.std(innovations))}, seed
    raise ValueError("unknown case")


def _penalty_audit(series: np.ndarray, selected_exponent: int) -> dict[str, Any]:
    detrended, _intercept, _slope = linear_detrend_from_training(series, N_TRAIN)
    train = detrended[:N_TRAIN]
    held = detrended[N_TRAIN:]
    scores: dict[str, float] = {}
    for exponent in PENALTY_EXPONENTS:
        coefficients = ridge_fit(train, N_TRAIN, penalty_value(exponent), LAG)
        predicted = predict_ridge(detrended, coefficients, N_TRAIN, N_ROWS)
        scores[penalty_key(exponent)] = mean_squared_error(predicted, held)
    selected = scores[penalty_key(selected_exponent)]
    best = min(scores.values())
    return {
        "held_out_mse_by_penalty": scores,
        "selected_held_out_mse": selected,
        "best_held_out_mse": best,
        "disagrees": bool(selected > best * PENALTY_RELATIVE_GAP),
    }


def _restricted_coupling_mse(series: np.ndarray) -> float:
    detrended, _intercept, _slope = linear_detrend_from_training(series, N_TRAIN)
    index = np.arange(LAG, N_TRAIN)
    target = detrended[index]
    own = detrended[index - 1]
    lag3 = np.roll(detrended[index - 1], -3, axis=1)
    lag11 = np.roll(detrended[index - 1], -11, axis=1)
    ones = np.ones(index.size)
    coefficients = np.empty((N_LANES, 4), dtype=float)
    for lane in range(N_LANES):
        design = np.column_stack([ones, own[:, lane], lag3[:, lane], lag11[:, lane]])
        coefficients[lane] = np.linalg.lstsq(design, target[:, lane], rcond=None)[0]
    held_index = np.arange(N_TRAIN, N_ROWS)
    prediction = (
        coefficients[:, 0]
        + coefficients[:, 1] * detrended[held_index - 1]
        + coefficients[:, 2] * np.roll(detrended[held_index - 1], -3, axis=1)
        + coefficients[:, 3] * np.roll(detrended[held_index - 1], -11, axis=1)
    )
    return mean_squared_error(prediction, detrended[held_index])


def _evaluate_case(case: str, case_code: int, replicate: int, audit_penalty: bool) -> dict[str, Any]:
    series, noise, seed = _case_series(case_code, replicate)
    detrended, _intercept, _slope = linear_detrend_from_training(series, N_TRAIN)
    try:
        evaluation = evaluate_series(series)
    except np.linalg.LinAlgError as exc:
        return {
            "case": case,
            "replicate": replicate,
            "seed": seed,
            "numerical_failure": True,
            "failure_reason": str(exc),
            "predicted_class": "numerical_failure",
            "sample_innovation_sd": noise,
            "rank2_vaf_detrended_training": rank2_fraction(detrended[:N_TRAIN]),
        }
    rank = int(evaluation["selection"]["selected_rank"])
    pairwise_df = evaluation["effective_degrees_of_freedom"]["pairwise"]
    hybrid_df = evaluation["effective_degrees_of_freedom"]["hybrid_residual"]
    mse = evaluation["held_out_mse"]
    bic = _bic(mse, rank, pairwise_df, hybrid_df)
    record = {
        "case": case,
        "replicate": replicate,
        "seed": seed,
        "numerical_failure": False,
        "predicted_class": evaluation["predicted_class"],
        "bic_class": classify_mse(bic),
        "held_out_mse": mse,
        "bic": bic,
        "selected_rank": rank,
        "selected_pairwise_exponent": evaluation["selection"]["selected_pairwise_exponent"],
        "selected_hybrid_exponent": evaluation["selection"]["selected_hybrid_exponent"],
        "held_out_rows_supplied_to_selection": evaluation["selection"]["held_out_rows_supplied_to_selection"],
        "pairwise_effective_df": pairwise_df,
        "hybrid_effective_df": hybrid_df,
        "rank2_vaf_detrended_training": rank2_fraction(detrended[:N_TRAIN]),
        "sample_innovation_sd": noise,
    }
    if audit_penalty:
        record["penalty_audit"] = _penalty_audit(series, int(evaluation["selection"]["selected_pairwise_exponent"]))
    if case == "sparse_coupling":
        record["restricted_sparse_mse"] = _restricted_coupling_mse(series)
    return record


def _noiseless_specification() -> dict[str, Any]:
    wave = _field_wave(N_ROWS, N_LANES)
    training = wave[:N_TRAIN]
    fraction = rank2_fraction(training)
    loadings, coefficients = fit_shared(wave, N_TRAIN, 2)
    scores = training @ loadings.T
    phase = quadrature(scores)
    one_step = predict_shared(wave, loadings, coefficients, N_TRAIN, N_ROWS)
    raw_mse = mean_squared_error(one_step, wave[N_TRAIN:])
    evaluation = evaluate_series(wave)
    return {
        "rank2_fraction_raw_training": fraction,
        "quadrature": phase,
        "raw_shared_held_out_mse": raw_mse,
        "detrended_shared_held_out_mse": evaluation["held_out_mse"]["shared_field"],
        "detrended_independent_held_out_mse": evaluation["held_out_mse"]["independent"],
        "selected_rank": evaluation["selection"]["selected_rank"],
        "held_out_rows_supplied_to_selection": evaluation["selection"]["held_out_rows_supplied_to_selection"],
    }


def _noise_scale(records: list[dict[str, Any]], key: str) -> float | None:
    values = []
    for record in _completed(records):
        scale = record["sample_innovation_sd"]
        if key in scale:
            values.append(scale[key])
    if len(values) != REPLICATES:
        return None
    return _median(values)


def _within_noise(scale: float | None) -> bool:
    return scale is not None and abs(scale - NOISE_SD_TARGET) <= NOISE_SD_TOLERANCE


def diagnose_records(specification: dict[str, Any], cases: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    quadrature_report = specification["quadrature"]
    specification_failed = any(
        (
            specification["rank2_fraction_raw_training"] < NOISELESS_VAF_MIN,
            quadrature_report["contemporaneous_absolute_correlation"] > QUADRATURE_CONTEMPORANEOUS_MAX,
            quadrature_report["best_lag_absolute_correlation"] < QUADRATURE_LAG_MIN,
            specification["detrended_shared_held_out_mse"] > NOISELESS_SHARED_MSE_MAX,
            specification["selected_rank"] != 2,
            not _within_noise(_noise_scale(cases["traveling_field"], "field_innovation_sd")),
            not _within_noise(_noise_scale(cases["sparse_coupling"], "coupling_innovation_sd")),
        )
    )
    independent_medians = _mse_medians(cases["independent_ar"])
    var_beats = (
        independent_medians is not None
        and independent_medians["pairwise"] < independent_medians["independent"]
    )
    factor_recovered = _family_recovered(cases["factor_ar"], "shared_field")
    field_medians = _mse_medians(cases["traveling_field"])
    field_pairwise_dominated = (
        field_medians is not None
        and _class_count(cases["traveling_field"], "pairwise") >= RECOVERY_MINIMUM
        and field_medians["shared_field"] < field_medians["independent"]
    )
    field_vaf = _median(
        [record["rank2_vaf_detrended_training"] for record in _completed(cases["traveling_field"])]
    ) if len(_completed(cases["traveling_field"])) == REPLICATES else None
    audits = [record["penalty_audit"]["disagrees"] for record in _completed(cases["traveling_field"]) if "penalty_audit" in record]
    penalty_disagrees = len(audits) >= RECOVERY_MINIMUM and sum(bool(item) for item in audits) >= PENALTY_DISAGREE_MINIMUM
    flags = {
        "model_specification": specification_failed,
        "model_complexity": var_beats,
        "fundamental_ambiguity": (not specification_failed) and factor_recovered and field_pairwise_dominated,
        "selection_methodology": penalty_disagrees,
        "insufficient_statistical_information": field_vaf is not None and field_vaf < FIELD_VISIBLE_VAF,
    }
    diagnosis = classify_diagnosis(flags)
    diagnosis["identifiability_limitation"] = (
        (not specification_failed) and field_pairwise_dominated and field_vaf is not None and field_vaf >= FIELD_VISIBLE_VAF
    )
    diagnosis["field_pairwise_dominated"] = field_pairwise_dominated
    diagnosis["factor_recovered"] = factor_recovered
    diagnosis["var_beats_true_independent"] = var_beats
    diagnosis["traveling_field_rank2_vaf_median"] = field_vaf
    diagnosis["reading"] = READINGS[diagnosis["primary_cause"]]
    return diagnosis


def _case_summary(records: list[dict[str, Any]]) -> dict[str, Any]:
    completed = _completed(records)
    summary: dict[str, Any] = {
        "replicates": len(records),
        "completed": len(completed),
        "class_counts": {
            label: _class_count(records, label)
            for label in ("shared_field", "pairwise", "hybrid", "other", "numerical_failure")
        },
        "median_held_out_mse": _mse_medians(records),
        "median_rank2_vaf_detrended_training": (
            _median([record["rank2_vaf_detrended_training"] for record in completed]) if completed else None
        ),
    }
    if completed and "bic_class" in completed[0]:
        summary["bic_class_counts"] = {
            label: sum(record["bic_class"] == label for record in completed)
            for label in ("shared_field", "pairwise", "hybrid", "other")
        }
        degrees = [record["pairwise_effective_df"] for record in completed if record["pairwise_effective_df"] is not None]
        summary["median_pairwise_effective_df"] = _median(degrees) if degrees else None
    if completed and "restricted_sparse_mse" in completed[0]:
        summary["median_restricted_sparse_mse"] = _median([record["restricted_sparse_mse"] for record in completed])
        medians = summary["median_held_out_mse"]
        summary["restricted_sparse_beats_dense_var"] = (
            medians is not None and summary["median_restricted_sparse_mse"] < medians["pairwise"]
        )
    if completed and "penalty_audit" in completed[0]:
        summary["penalty_disagreement_count"] = sum(bool(record["penalty_audit"]["disagrees"]) for record in completed)
    return summary


def e263_suite(root: Path) -> dict[str, Any]:
    e262_path = root / "experiments" / "E262" / "result.json"
    if sha256_file(e262_path) != E262_SHA:
        raise RuntimeError("E262 result hash does not match the pinned bytes")
    estimator = Path(__file__).resolve().parent / "field_coupling.py"
    started = time.perf_counter_ns()
    specification = _noiseless_specification()
    case_order = (
        ("independent_ar", 1, False),
        ("factor_ar", 2, False),
        ("traveling_field", 3, True),
        ("sparse_coupling", 4, False),
        ("combined", 5, False),
    )
    cases: dict[str, list[dict[str, Any]]] = {}
    for name, code, audit in case_order:
        cases[name] = [_evaluate_case(name, code, replicate, audit) for replicate in range(REPLICATES)]
    diagnosis = diagnose_records(specification, cases)
    elapsed = time.perf_counter_ns() - started
    payload = {
        "experiment_id": EXPERIMENT_ID,
        "status": "executed_not_accepted",
        "registered_in": "D-038",
        "e262_result_sha256": E262_SHA,
        "estimator_source_sha256": sha256_file(estimator),
        "biological_refit": False,
        "biological_series_loaded": False,
        "e262_protocol_modified": False,
        "parameters_adjusted_after_results": False,
        "mechanism_interpretation_allowed": False,
        "mechanism_established": False,
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "shared_field_installed": False,
        "graph_identified": False,
        "route_computed": False,
        "adjacency_matrix_stored": False,
        "coefficients_are_physical_edges": False,
        "prediction_is_causation": False,
        "architecture_decision_follows": False,
        "evidence_labels": {
            "implementation_verification": "not_established",
            "synthetic_mechanism_evidence": "not_established",
            "biological_correspondence": "not_established",
            "architectural_evidence": "not_established",
        },
        "procedure": {
            "seed_stream": SEED_STREAM,
            "replicates": REPLICATES,
            "cases": [name for name, _code, _audit in case_order],
            "classification_rule": "unchanged E262 classify_mse on held-out mean squared error",
            "bic_is_a_selector": False,
            "penalty_audit_selects_the_class": False,
            "biological_fit": "not run",
        },
        "specification": specification,
        "cases": {name: _case_summary(records) for name, records in cases.items()},
        "replicates": [record for records in cases.values() for record in records],
        "diagnosis": diagnosis,
        "reading": (
            diagnosis["reading"]
            + " Biological mechanism identification is not permitted. No architecture decision follows."
        ),
        "cost": {"wall_time_ns": elapsed, "process_time_ranked_against_e259": False},
    }
    verification = (
        specification["held_out_rows_supplied_to_selection"] == 0
        and all(
            record.get("held_out_rows_supplied_to_selection", 0) == 0
            for record in payload["replicates"]
            if not record["numerical_failure"]
        )
        and payload["biological_refit"] is False
    )
    if verification and "model_specification" not in diagnosis["contributing_causes"]:
        payload["evidence_labels"]["implementation_verification"] = "established"
    return _py(payload)
