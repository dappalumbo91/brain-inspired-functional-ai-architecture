"""E259. Does the existing particle update approximate the posterior it was given?

The collapsed update redraws every step from a Gaussian and does not resample.
The carried update keeps particles and resamples on every step. Neither update
is edited here. A matched linear-Gaussian cell gives both the same constant
observation scale as an analytical Kalman filter. A second cell gives both a
shared wrong scale. Agreement with that Kalman filter is approximation quality.
Coverage of the hidden state is a separate score. The 0.25 band is diagnostic.
Neither result installs a filter.
"""

from __future__ import annotations

import math
import time
import tracemalloc
from typing import Any

import numpy as np

from aia_research.baseline_experiments import (
    PARTICLE_ALGORITHMS,
    PARTICLE_COUNTS,
    VARIANCE_FLOOR,
    _carried_step,
    _collapsed_step,
    _systematic_resample,
)
from aia_research.condition_experiments import PRIMARY_SEEDS, TRACK_STEPS, _kalman
from aia_research.followup_models import (
    CALIBRATION_Z,
    INITIAL_VARIANCE,
    NOISE_FLOOR,
    PARTICLE_COUNT,
    PROCESS_STD,
)

# Declared before any E259 score. Not a search.
MISMATCHED_OBSERVATION_STD = 0.50
TIMING_REPEATS = 100
MEMORY_PROBE_STREAM = 2591
E259_PRIMARY_STREAM = 259
E259_HELDOUT_STREAM = 2590
DIAGNOSTIC_GAP = 0.25
CONDITIONS = (
    {
        "name": "matched_linear_gaussian",
        "id": 1,
        "generating_std": NOISE_FLOOR,
        "assumed_std": NOISE_FLOOR,
        "use_existing_slope_zero": True,
        "kalman_is_the_generating_process_posterior": True,
    },
    {
        "name": "shared_wrong_noise",
        "id": 2,
        "generating_std": NOISE_FLOOR,
        "assumed_std": MISMATCHED_OBSERVATION_STD,
        "use_existing_slope_zero": False,
        "kalman_is_the_generating_process_posterior": False,
    },
)


def _constant_weights(draw: np.ndarray, observation: float, observation_std: float) -> np.ndarray:
    """Constant-scale version of the existing weight formula. The 2π term still cancels."""
    scales = np.maximum(np.full(draw.shape, observation_std), 1e-6)
    log_weight = -0.5 * ((observation - draw) / scales) ** 2 - np.log(scales)
    log_weight -= np.max(log_weight)
    weight = np.exp(log_weight)
    total = float(np.sum(weight))
    if total <= 0.0:
        return np.full(draw.shape, 1.0 / draw.size)
    return weight / total


def _collapsed_constant(
    state: dict[str, float],
    observation: float,
    observation_std: float,
    rng: np.random.Generator,
    count: int,
) -> dict[str, float]:
    """Same collapse as E254. The scale is an argument because the frozen floor cannot move."""
    predicted = state["variance"] + PROCESS_STD ** 2
    width = math.sqrt(predicted) if predicted > 0.0 else 0.0
    draw = rng.normal(state["mean"], width, size=count) if width > 0.0 else np.full(count, state["mean"])
    weight = _constant_weights(draw, observation, observation_std)
    mean = float(np.sum(weight * draw))
    variance = max(float(np.sum(weight * (draw - mean) ** 2)), VARIANCE_FLOOR)
    state["mean"] = mean
    state["variance"] = variance
    ess = 1.0 / float(np.sum(weight * weight))
    return {"ess": ess, "max_weight": float(np.max(weight)), "resampled": False}


def _carried_constant(
    particles: np.ndarray,
    observation: float,
    observation_std: float,
    rng: np.random.Generator,
) -> tuple[np.ndarray, dict[str, float], float, float]:
    """Same bootstrap step as E254. Systematic resampling still runs on every step."""
    predicted = particles + rng.normal(0.0, PROCESS_STD, size=particles.size)
    weight = _constant_weights(predicted, observation, observation_std)
    mean = float(np.sum(weight * predicted))
    variance = max(float(np.sum(weight * (predicted - mean) ** 2)), VARIANCE_FLOOR)
    ess = 1.0 / float(np.sum(weight * weight))
    resampled = _systematic_resample(predicted, weight, rng)
    stats = {"ess": ess, "max_weight": float(np.max(weight)), "resampled": True}
    return resampled, stats, mean, variance


def _assert_adapter_matches_slope_zero() -> None:
    """The adapter at the noise floor must reproduce the frozen slope-zero update."""
    rng_left = np.random.default_rng([E259_PRIMARY_STREAM, 0, 0])
    rng_right = np.random.default_rng([E259_PRIMARY_STREAM, 0, 0])
    left = {"mean": 0.2, "variance": 0.8}
    right = {"mean": 0.2, "variance": 0.8}
    _collapsed_step(left, 0.35, 1.7, 0.0, rng_left, PARTICLE_COUNT)
    _collapsed_constant(right, 0.35, NOISE_FLOOR, rng_right, PARTICLE_COUNT)
    if left["mean"] != right["mean"] or left["variance"] != right["variance"]:
        raise RuntimeError("constant-scale collapsed step does not match slope zero")
    start = np.random.default_rng([E259_PRIMARY_STREAM, 1, 0]).normal(0.0, 1.0, size=PARTICLE_COUNT)
    carried_left = _carried_step(start.copy(), 0.2, 0.0, 0.0, np.random.default_rng([E259_PRIMARY_STREAM, 2, 0]))
    carried_right = _carried_constant(start.copy(), 0.2, NOISE_FLOOR, np.random.default_rng([E259_PRIMARY_STREAM, 2, 0]))
    if not np.array_equal(carried_left[0], carried_right[0]) or carried_left[2] != carried_right[2] or carried_left[3] != carried_right[3]:
        raise RuntimeError("constant-scale carried step does not match slope zero")


def _trajectory(rng: np.random.Generator, observation_std: float) -> list[tuple[float, float]]:
    """Draw the initial state from the filter prior, then apply the linear-Gaussian transition."""
    state = float(rng.normal(0.0, math.sqrt(INITIAL_VARIANCE)))
    rows = []
    for _step in range(TRACK_STEPS):
        state = state + float(rng.normal(0.0, PROCESS_STD))
        observation = state + float(rng.normal(0.0, observation_std))
        rows.append((state, observation))
    return rows


def _run_kalman(observations: list[float], measurement_var: float) -> tuple[list[tuple[float, float]], float]:
    state = {"mean": 0.0, "variance": INITIAL_VARIANCE}
    started = time.process_time()
    path = []
    for observation in observations:
        _kalman(state, observation, measurement_var)
        path.append((state["mean"], state["variance"]))
    return path, time.process_time() - started


def _run_particles(
    observations: list[float],
    algorithm: str,
    count: int,
    assumed_std: float,
    use_existing: bool,
    rng: np.random.Generator,
) -> tuple[list[dict[str, float]], float]:
    """Particle update. The argument list has observations and no hidden state."""
    started = time.process_time()
    steps = []
    if algorithm == "collapsed":
        state = {"mean": 0.0, "variance": INITIAL_VARIANCE}
        for observation in observations:
            if use_existing:
                stats = _collapsed_step(state, observation, 0.0, 0.0, rng, count)
            else:
                stats = _collapsed_constant(state, observation, assumed_std, rng, count)
            steps.append(
                {
                    "mean": state["mean"],
                    "variance": state["variance"],
                    "ess_fraction": stats["ess"] / count,
                    "max_weight": stats["max_weight"],
                    "resampled": bool(stats["resampled"]),
                }
            )
    elif algorithm == "carried":
        particles = rng.normal(0.0, math.sqrt(INITIAL_VARIANCE), size=count)
        for observation in observations:
            if use_existing:
                particles, stats, mean, variance = _carried_step(particles, observation, 0.0, 0.0, rng)
            else:
                particles, stats, mean, variance = _carried_constant(particles, observation, assumed_std, rng)
            steps.append(
                {
                    "mean": mean,
                    "variance": variance,
                    "ess_fraction": stats["ess"] / count,
                    "max_weight": stats["max_weight"],
                    "resampled": bool(stats["resampled"]),
                }
            )
    else:
        raise KeyError(algorithm)
    return steps, time.process_time() - started


def _coverage(errors: list[float], variances: list[float]) -> float:
    inside = [
        abs(error) <= CALIBRATION_Z * math.sqrt(variance)
        for error, variance in zip(errors, variances, strict=True)
    ]
    return float(np.mean(inside))


def _rmse(values: list[float]) -> float:
    array = np.array(values, dtype=float)
    return float(np.sqrt(np.mean(array * array)))


def _mean(values: list[float]) -> float:
    return float(np.mean(values))


def _std(values: list[float]) -> float:
    if len(values) < 2:
        return 0.0
    return float(np.std(values, ddof=1))


def _nominal_coverage() -> float:
    return float(math.erf(CALIBRATION_Z / math.sqrt(2.0)))


def _particle_metrics(
    steps: list[dict[str, float]],
    truths: list[float],
    kalman_path: list[tuple[float, float]],
) -> dict[str, float]:
    mean_gap = [step["mean"] - kalman_mean for step, (kalman_mean, _variance) in zip(steps, kalman_path, strict=True)]
    variance_gap = [step["variance"] - kalman_variance for step, (_mean, kalman_variance) in zip(steps, kalman_path, strict=True)]
    variance_ratio = [
        step["variance"] / kalman_variance
        for step, (_mean, kalman_variance) in zip(steps, kalman_path, strict=True)
    ]
    truth_error = [step["mean"] - truth for step, truth in zip(steps, truths, strict=True)]
    truth_variance = [step["variance"] for step in steps]
    return {
        "rmse_mean_vs_kalman": _rmse(mean_gap),
        "mean_signed_mean_error_vs_kalman": _mean(mean_gap),
        "rmse_variance_vs_kalman": _rmse(variance_gap),
        "mean_variance_ratio_vs_kalman": _mean(variance_ratio),
        "rmse_vs_truth": _rmse(truth_error),
        "variance_ratio_vs_truth": _mean([(error * error) / variance for error, variance in zip(truth_error, truth_variance, strict=True)]),
        "truth_coverage": _coverage(truth_error, truth_variance),
        "mean_ess_fraction": _mean([step["ess_fraction"] for step in steps]),
        "mean_max_weight": _mean([step["max_weight"] for step in steps]),
        "resamples_every_step": all(step["resampled"] for step in steps),
        "any_step_resampled": any(step["resampled"] for step in steps),
    }


def _kalman_metrics(truths: list[float], kalman_path: list[tuple[float, float]]) -> dict[str, float]:
    errors = [mean - truth for truth, (mean, _variance) in zip(truths, kalman_path, strict=True)]
    variances = [variance for _mean, variance in kalman_path]
    return {
        "rmse_vs_truth": _rmse(errors),
        "variance_ratio_vs_truth": _mean([(error * error) / variance for error, variance in zip(errors, variances, strict=True)]),
        "truth_coverage": _coverage(errors, variances),
    }


def _timing_probe(
    observations: list[float],
    algorithm: str,
    count: int,
    assumed_std: float,
    use_existing: bool,
) -> float:
    """Repeat one trajectory so the process-time clock can resolve the cost. The repeats are not error scores."""
    elapsed = 0.0
    algorithm_id = 1 if algorithm == "carried" else 0
    for repeat in range(TIMING_REPEATS):
        probe_rng = np.random.default_rng([MEMORY_PROBE_STREAM, 2, algorithm_id, count, repeat])
        _steps, duration = _run_particles(observations, algorithm, count, assumed_std, use_existing, probe_rng)
        elapsed += duration
    return elapsed


def _memory_probe(
    observations: list[float],
    algorithm: str,
    count: int,
    assumed_std: float,
    use_existing: bool,
) -> int:
    tracemalloc.start()
    probe_rng = np.random.default_rng([MEMORY_PROBE_STREAM, 3, 1 if algorithm == "carried" else 0, count])
    _run_particles(observations, algorithm, count, assumed_std, use_existing, probe_rng)
    _current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return int(peak)


def _finish_particle_cell(per_seed: list[dict[str, float]], scoring_seconds: float, timing_seconds: float, peak_bytes: int, count: int) -> dict[str, Any]:
    resample_every = {row["resamples_every_step"] for row in per_seed}
    any_resample = {row["any_step_resampled"] for row in per_seed}
    if len(resample_every) != 1 or len(any_resample) != 1:
        raise RuntimeError("resampling behavior changed across seeds")
    ratio_vs_kalman = _mean([row["mean_variance_ratio_vs_kalman"] for row in per_seed])
    ratio_vs_truth = _mean([row["variance_ratio_vs_truth"] for row in per_seed])
    return {
        "particle_count": count,
        "receives_truth": False,
        "resamples_every_step": resample_every.pop(),
        "any_step_resampled": any_resample.pop(),
        "ess_gates_resampling": False,
        "approximation_to_kalman": {
            "rmse_mean": _mean([row["rmse_mean_vs_kalman"] for row in per_seed]),
            "std_rmse_mean_across_seeds": _std([row["rmse_mean_vs_kalman"] for row in per_seed]),
            "mean_signed_mean_error": _mean([row["mean_signed_mean_error_vs_kalman"] for row in per_seed]),
            "rmse_variance": _mean([row["rmse_variance_vs_kalman"] for row in per_seed]),
            "std_rmse_variance_across_seeds": _std([row["rmse_variance_vs_kalman"] for row in per_seed]),
            "mean_variance_ratio": ratio_vs_kalman,
            "within_0.25_of_kalman_variance": abs(ratio_vs_kalman - 1.0) < DIAGNOSTIC_GAP,
            "within_gap_is_a_pass_rule": False,
        },
        "calibration_to_generating_process": {
            "rmse": _mean([row["rmse_vs_truth"] for row in per_seed]),
            "std_rmse_across_seeds": _std([row["rmse_vs_truth"] for row in per_seed]),
            "variance_ratio": ratio_vs_truth,
            "within_0.25_of_one": abs(ratio_vs_truth - 1.0) < DIAGNOSTIC_GAP,
            "coverage": _mean([row["truth_coverage"] for row in per_seed]),
            "std_coverage_across_seeds": _std([row["truth_coverage"] for row in per_seed]),
            "nominal_coverage": _nominal_coverage(),
            "within_gap_is_a_pass_rule": False,
            "coverage_is_a_pass_rule": False,
        },
        "weights": {
            "mean_ess_fraction": _mean([row["mean_ess_fraction"] for row in per_seed]),
            "mean_max_weight": _mean([row["mean_max_weight"] for row in per_seed]),
        },
        "cost": {
            "scoring_process_time_seconds": scoring_seconds,
            "timing_repeats": TIMING_REPEATS,
            "probe_process_time_seconds": timing_seconds,
            "probe_process_time_seconds_per_repeat": timing_seconds / TIMING_REPEATS,
            "tracemalloc_peak_bytes": peak_bytes,
            "resource_updates": TRACK_STEPS * count,
            "process_time_clock_resolution_seconds": time.get_clock_info("process_time").resolution,
            "scoring_time_is_one_pass_over_the_seeds": True,
            "probe_is_not_an_error_score": True,
            "memory_is_tracemalloc_peak_of_one_trajectory": True,
        },
    }


def _condition_block(stream: int, seeds: list[int], spec: dict[str, Any]) -> dict[str, Any]:
    assumed_std = float(spec["assumed_std"])
    measurement_var = assumed_std ** 2
    use_existing = bool(spec["use_existing_slope_zero"])
    collected = {algorithm: {count: [] for count in PARTICLE_COUNTS} for algorithm in PARTICLE_ALGORITHMS}
    scoring_seconds = {algorithm: {count: 0.0 for count in PARTICLE_COUNTS} for algorithm in PARTICLE_ALGORITHMS}
    kalman_rows = []
    kalman_seconds = 0.0
    first_observations: list[float] | None = None
    for seed in seeds:
        data_rng = np.random.default_rng([stream, seed, spec["id"], 0])
        rows = _trajectory(data_rng, float(spec["generating_std"]))
        truths = [truth for truth, _observation in rows]
        observations = [observation for _truth, observation in rows]
        if first_observations is None:
            first_observations = observations
        kalman_path, kalman_elapsed = _run_kalman(observations, measurement_var)
        kalman_seconds += kalman_elapsed
        kalman_rows.append(_kalman_metrics(truths, kalman_path))
        for algorithm_index, algorithm in enumerate(PARTICLE_ALGORITHMS):
            for count in PARTICLE_COUNTS:
                filter_rng = np.random.default_rng([stream, seed, spec["id"], algorithm_index + 1, count])
                steps, elapsed = _run_particles(observations, algorithm, count, assumed_std, use_existing, filter_rng)
                scoring_seconds[algorithm][count] += elapsed
                collected[algorithm][count].append(_particle_metrics(steps, truths, kalman_path))
    if first_observations is None:
        raise RuntimeError("E259 received no seeds")
    estimators = {}
    for algorithm in PARTICLE_ALGORITHMS:
        estimators[algorithm] = {}
        for count in PARTICLE_COUNTS:
            timing = _timing_probe(first_observations, algorithm, count, assumed_std, use_existing)
            peak = _memory_probe(first_observations, algorithm, count, assumed_std, use_existing)
            estimators[algorithm][str(count)] = _finish_particle_cell(
                collected[algorithm][count],
                scoring_seconds[algorithm][count],
                timing,
                peak,
                count,
            )
    truth_ratio = _mean([row["variance_ratio_vs_truth"] for row in kalman_rows])
    return {
        "generating_observation_std": float(spec["generating_std"]),
        "assumed_observation_std": assumed_std,
        "generating_observation_variance": float(spec["generating_std"]) ** 2,
        "assumed_observation_variance": measurement_var,
        "use_existing_slope_zero_update": use_existing,
        "kalman_is_the_generating_process_posterior": bool(spec["kalman_is_the_generating_process_posterior"]),
        "kalman": {
            "receives_truth": False,
            "rmse_vs_truth": _mean([row["rmse_vs_truth"] for row in kalman_rows]),
            "std_rmse_across_seeds": _std([row["rmse_vs_truth"] for row in kalman_rows]),
            "variance_ratio_vs_truth": truth_ratio,
            "within_0.25_of_one": abs(truth_ratio - 1.0) < DIAGNOSTIC_GAP,
            "coverage": _mean([row["truth_coverage"] for row in kalman_rows]),
            "std_coverage_across_seeds": _std([row["truth_coverage"] for row in kalman_rows]),
            "nominal_coverage": _nominal_coverage(),
            "within_gap_is_a_pass_rule": False,
            "coverage_is_a_pass_rule": False,
            "scoring_process_time_seconds": kalman_seconds,
            "resource_updates": TRACK_STEPS,
        },
        "estimators": estimators,
    }


def _block(stream: int, seeds: list[int]) -> dict[str, Any]:
    return {spec["name"]: _condition_block(stream, seeds, spec) for spec in CONDITIONS}


def _audit() -> dict[str, Any]:
    return {
        "e246_particle_count": PARTICLE_COUNT,
        "e246_update": (
            "Each step draws a new cloud from a normal distribution centered on the previous posterior mean, "
            "with width equal to the square root of the previous posterior variance plus the process variance. "
            "Particles do not persist. Weights do not persist. "
            "The likelihood is the state-dependent Gaussian: scale equals the noise floor plus the slope times the absolute sensor gap, floored at 1e-6. "
            "The log weight is minus one half of the squared residual over the squared scale, minus the log scale. "
            "The largest log weight is subtracted before the exponential. The constant 2π term is omitted and cancels. "
            "The posterior mean is the weighted mean. The posterior variance is the weighted second moment, floored at 1e-8. "
            "The E246 update does not resample and does not compute an effective sample size. The hidden state is not an argument."
        ),
        "collapsed_is_a_resampling_particle_filter": False,
        "collapsed_persists_particles": False,
        "collapsed_persists_weights": False,
        "carried_is_a_bootstrap_filter": True,
        "carried_resamples_every_step": True,
        "carried_resample_method": "systematic",
        "carried_resample_is_ess_gated": False,
        "carried_variance_scored_before_resample": True,
        "proposal_collapsed": "normal(previous mean, sqrt(previous variance + process variance))",
        "proposal_carried": "previous particle plus an independent normal process draw",
        "truth_enters_proposal_or_weights": False,
        "matched_cell_calls_existing_functions_at_slope_zero": True,
        "slope_zero_scale": NOISE_FLOOR,
        "mismatched_scale_uses_adapter": True,
        "adapter_matches_existing_functions_at_the_noise_floor": True,
        "state_dependent_law_has_no_closed_form_kalman_posterior": True,
        "e246_and_e254_are_not_rescored": True,
        "within_gap_is_a_pass_rule": False,
        "particle_counts": list(PARTICLE_COUNTS),
        "diagnostic_gap": DIAGNOSTIC_GAP,
    }


def e259_hypotheses(primary: dict[str, Any], heldout: dict[str, Any], seeds: list[int]) -> dict[str, Any]:
    def particle_cells():
        for block in (primary, heldout):
            for spec in CONDITIONS:
                for algorithm in PARTICLE_ALGORITHMS:
                    for count in PARTICLE_COUNTS:
                        yield block[spec["name"]]["estimators"][algorithm][str(count)]

    cells = list(particle_cells())
    structure = (
        PARTICLE_COUNTS == (32, 128, 512)
        and DIAGNOSTIC_GAP == 0.25
        and seeds == list(range(20))
        and {spec["name"] for spec in CONDITIONS} == {"matched_linear_gaussian", "shared_wrong_noise"}
        and all(block["matched_linear_gaussian"]["kalman_is_the_generating_process_posterior"] is True for block in (primary, heldout))
        and all(block["shared_wrong_noise"]["kalman_is_the_generating_process_posterior"] is False for block in (primary, heldout))
        and all(block["matched_linear_gaussian"]["use_existing_slope_zero_update"] is True for block in (primary, heldout))
        and all(block["shared_wrong_noise"]["use_existing_slope_zero_update"] is False for block in (primary, heldout))
        and all(block["shared_wrong_noise"]["assumed_observation_std"] != block["shared_wrong_noise"]["generating_observation_std"] for block in (primary, heldout))
        and all(cell["receives_truth"] is False for cell in cells)
        and all(block[spec["name"]]["kalman"]["receives_truth"] is False for block in (primary, heldout) for spec in CONDITIONS)
        and all(
            block[spec["name"]]["estimators"]["collapsed"][str(count)]["any_step_resampled"] is False
            and block[spec["name"]]["estimators"]["carried"][str(count)]["resamples_every_step"] is True
            and block[spec["name"]]["estimators"][algorithm][str(count)]["ess_gates_resampling"] is False
            and block[spec["name"]]["estimators"][algorithm][str(count)]["approximation_to_kalman"]["within_gap_is_a_pass_rule"] is False
            and block[spec["name"]]["estimators"][algorithm][str(count)]["calibration_to_generating_process"]["coverage_is_a_pass_rule"] is False
            and block[spec["name"]]["estimators"][algorithm][str(count)]["cost"]["resource_updates"] == TRACK_STEPS * count
            and block[spec["name"]]["estimators"][algorithm][str(count)]["cost"]["tracemalloc_peak_bytes"] > 0
            for block in (primary, heldout)
            for spec in CONDITIONS
            for algorithm in PARTICLE_ALGORITHMS
            for count in PARTICLE_COUNTS
        )
    )
    closer_at_512 = all(
        block["matched_linear_gaussian"]["estimators"][algorithm]["512"]["approximation_to_kalman"]["rmse_mean"]
        < block["matched_linear_gaussian"]["estimators"][algorithm]["32"]["approximation_to_kalman"]["rmse_mean"]
        for block in (primary, heldout)
        for algorithm in PARTICLE_ALGORITHMS
    )
    return {
        "H1_the_audit_separates_the_kalman_posterior_from_the_generating_process": {
            "supported": structure,
            "evidence_label": "implementation_verification",
            "rule": (
                "The collapsed arm is the existing redraw from the predictive Gaussian and does not resample. "
                "The carried arm is the existing bootstrap filter and resamples on every step, without an effective-sample-size gate. "
                "The matched cell calls those functions at slope zero, where the scale is the constant noise floor, and the analytical Kalman filter uses that same variance. "
                "The shared-wrong-noise cell generates data at the noise floor and runs both the particles and the Kalman filter at the declared standard deviation 0.50. "
                "On that cell the Kalman posterior is not the generating-process posterior. "
                "Counts are 32, 128, and 512. No other count is scored. "
                "Truth is used after the update, as a score. "
                "Mean error, variance error, interval coverage, seed-to-seed spread, effective sample size, process time, and a one-trajectory tracemalloc peak are stored separately. "
                "A mark inside 0.25 of 1 is stored and is not a pass rule. "
                "E246 and E254 are not rescored."
            ),
        },
        "H2_on_the_matched_cell_512_particles_are_closer_to_the_kalman_mean_than_32": {
            "supported": closer_at_512,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": (
                "On the matched linear-Gaussian cell only, for both the collapsed arm and the carried arm, "
                "the mean across seeds of the posterior-mean RMSE against the analytical Kalman mean is smaller at 512 particles than at 32, on both blocks. "
                "This compares the particle approximation with the posterior of the model it was given. "
                "It does not apply to the shared wrong noise law. It does not make the 0.25 band a pass rule. It does not install a filter."
            ),
        },
    }


def e259_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    if PARTICLE_COUNTS != (32, 128, 512):
        raise RuntimeError("E259 particle counts are no longer the registered counts")
    if MISMATCHED_OBSERVATION_STD == NOISE_FLOOR:
        raise RuntimeError("the mismatched scale is not different from the generating scale")
    if MEMORY_PROBE_STREAM in (E259_PRIMARY_STREAM, E259_HELDOUT_STREAM):
        raise RuntimeError("the memory probe stream collides with an evaluation stream")
    _assert_adapter_matches_slope_zero()
    seeds = list(PRIMARY_SEEDS) if seeds is None else [int(seed) for seed in seeds]
    primary = _block(E259_PRIMARY_STREAM, seeds)
    heldout = _block(E259_HELDOUT_STREAM, seeds)
    hypotheses = e259_hypotheses(primary, heldout, seeds)
    implementation_items = [item for item in hypotheses.values() if item["evidence_label"] == "implementation_verification"]
    synthetic_items = [item for item in hypotheses.values() if item["evidence_label"] == "synthetic_mechanism_evidence"]
    implementation = bool(implementation_items) and all(item["supported"] for item in implementation_items)
    synthetic = bool(synthetic_items) and all(item["supported"] for item in synthetic_items)
    return {
        "experiment_id": "E259",
        "follows": "D-030",
        "continues": "E254",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "adds_a_loop": False,
        "filter_promoted": False,
        "parameters_adjusted_after_results": False,
        "replaces_e246_scores": False,
        "replaces_e254_scores": False,
        "replaces_e233_scores": False,
        "replaces_e258_scores": False,
        "within_0_25_is_a_pass_rule": False,
        "truth_is_an_input_to_the_estimator": False,
        "additional_particle_counts_were_added": False,
        "evidence_labels": {
            "implementation_verification": "established" if implementation else "not_established",
            "synthetic_mechanism_evidence": "established" if synthetic else "not_established",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "implementation_audit": _audit(),
        "references": {
            "kalman_linear_gaussian": "https://link.springer.com/article/10.1186/s13634-015-0216-z",
            "doucet_johansen_tutorial": "https://www.cs.miami.edu/home/visser/csc398-files/doucet-johansen-particle-filter-tutorial.pdf",
            "equations_copied_from_those_documents": False,
            "analytical_update": "the existing scalar _kalman predict-update",
        },
        "comparison": (
            "Two questions stay separate. Approximation asks whether the particle cloud matches the posterior of the model it was given. "
            "Model accuracy asks whether that model describes the process that generated the observations. "
            "On the matched cell the observation scale is the constant noise floor, the existing slope-zero update is that model, "
            "and the Kalman filter is the analytical posterior of the generating process. "
            "On the shared-wrong-noise cell both the particles and the Kalman filter use standard deviation 0.50 while the data were generated at the noise floor. "
            "Agreement with that Kalman filter is still approximation quality. It is not accuracy against the generating process. "
            "The collapsed arm is not a resampling particle filter. The carried arm is a bootstrap filter with systematic resampling on every step. "
            "Counts stay at 32, 128, and 512. The 0.25 band stays a diagnostic. Truth is a score and not an input. "
            "A smaller error at 512 particles does not install a filter."
        ),
        "constants": {
            "process_std": PROCESS_STD,
            "initial_variance": INITIAL_VARIANCE,
            "initial_mean": 0.0,
            "noise_floor": NOISE_FLOOR,
            "mismatched_observation_std": MISMATCHED_OBSERVATION_STD,
            "track_steps": TRACK_STEPS,
            "calibration_z": CALIBRATION_Z,
            "nominal_coverage": _nominal_coverage(),
            "variance_floor": VARIANCE_FLOOR,
            "particle_counts": list(PARTICLE_COUNTS),
            "timing_repeats": TIMING_REPEATS,
            "memory_probe_stream": MEMORY_PROBE_STREAM,
            "diagnostic_gap": DIAGNOSTIC_GAP,
            "e246_trajectory_starts_at_zero": True,
            "e259_initial_state_is_drawn_from_the_filter_prior": True,
        },
        "seeds": seeds,
        "primary_stream": E259_PRIMARY_STREAM,
        "heldout_stream": E259_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
    }
