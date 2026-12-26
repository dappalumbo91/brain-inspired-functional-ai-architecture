"""E238 and E239. Independent reference models.

These functions do not import or modify the E232 or E233 implementations.
Parameters below were fixed from the cited sources and from the stability
bound of the slip update. They are not adjusted after the simulation runs.

E238 is an individual-scout process for Apis mellifera nest-site selection.
It is not the Perdriau and Myerscough 2007 Markov chain. That paper supplies
the scenarios (delayed discovery, low-quality pairs versus high-quality pairs).
Dance decay of 15 circuits per visit is the Seeley 2003 figure used by Passino
and Seeley 2006. The quorum of 15 is the midpoint of the 10–20 bee range
reported by Seeley and Visscher 2004. Initial dance scale, recruitment rate,
stop probability, and stop accumulation are declared scales, not fitted
constants.

E239 part A uses the Biswas et al. 2018 slip identity. With refuge gain γ,
sensory slip scales as (1 − γ) times active movement, and β = 1 / (1 − γ).
Their sampled endpoints were γ = −1 and γ = +0.5, a fourfold span in β.
Part B is a predictive measurement variance for the synthetic distance-dependent
noise law. Part C is a separate Gnathonemus-labeled learning task. It does not
share state with the Eigenmannia controller.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from aia_research.hashing import sha256_file

# --- E238 frozen scales -------------------------------------------------------

N_SCOUTS = 48
N_CYCLES = 30
PRIMARY_SEEDS = list(range(20))
QUORUM = 15
DANCE_DECAY_PER_VISIT = 15
INITIAL_CIRCUITS_AT_QUALITY_1 = 90.0
RECRUIT_ALPHA = 0.15
P_DISCOVER = 0.25
P_STOP = 0.30
STOP_LIMIT = 3
QUALITY_NOISE = 0.05
MIN_DECISIONS_FOR_SPEED = 5
E238_PRIMARY_STREAM = 238
E238_HELDOUT_STREAM = 2380

CONDITIONS = (
    "recruitment",
    "recruitment_decay",
    "indiscriminate_inhibition",
    "targeted_inhibition",
    "full_quorum",
)

# discover_at is the first cycle on which a site can be found.
SCENARIOS: tuple[dict[str, Any], ...] = (
    {"name": "equal_high", "qualities": (1.0, 1.0), "discover_at": (0, 0)},
    {"name": "unequal_delayed", "qualities": (0.4, 0.9), "discover_at": (0, 8)},
    {"name": "low_pair", "qualities": (0.3, 0.6), "discover_at": (0, 0)},
    {"name": "high_pair", "qualities": (0.7, 1.0), "discover_at": (0, 0)},
    {"name": "single_cavity", "qualities": (0.8,), "discover_at": (0,)},
    {"name": "split_cavities", "qualities": (0.8, 0.8), "discover_at": (0, 0)},
)

# --- E239 frozen scales -------------------------------------------------------

GAMMA_ENHANCED = -1.0
GAMMA_ILLUSTRATED = 0.22
GAMMA_ATTENUATED = 0.5
SLIP_SETPOINT = 1.0
SENSE_GAIN = 0.4
TASK_GAIN = 0.35
FIXED_AMPLITUDE = 1.0
SLIP_NOISE = 0.02
POSITION_NOISE = 0.05
SENSING_STEPS = 120
STEADY_WINDOW = 30
AMPLITUDE_RATIO_MIN = 0.1
AMPLITUDE_RATIO_MAX = 0.5
FIXED_RATIO_MIN = 0.9
FIXED_RATIO_MAX = 1.1
SLIP_RATIO_CONTROLLED_MAX = 1.5
SLIP_RATIO_FIXED_MIN = 3.0
E239_PRIMARY_STREAM = 239
E239_HELDOUT_STREAM = 2390

# Synthetic observation law, redeclared here so E233 is not imported.
PROCESS_STD = 0.35
NOISE_FLOOR = 0.12
NOISE_SLOPE = 0.85
INITIAL_VARIANCE = 1.0
SENSOR_GAIN = 0.7
TRACK_STEPS = 40
CALIBRATION_Z = 1.96

LEARN_START = 1.6
LEARN_PEAK = 0.8
LEARN_WIDTH = 0.35
LEARN_STEP = 0.1
LEARN_NOISE = 0.15
LEARN_UPDATES = 25
LEARN_DISTANCE_MIN = 0.2
LEARN_DISTANCE_MAX = 2.5


def _condition_flags(name: str) -> tuple[bool, bool, bool, bool]:
    decay = name != "recruitment"
    inhibit = name in {"indiscriminate_inhibition", "targeted_inhibition", "full_quorum"}
    targeted = name in {"targeted_inhibition", "full_quorum"}
    quorum = name == "full_quorum"
    return decay, inhibit, targeted, quorum


def _best_index(qualities: tuple[float, ...] | list[float]) -> int | None:
    best = max(qualities)
    winners = [index for index, value in enumerate(qualities) if value == best]
    if len(winners) != 1:
        return None
    return winners[0]


def run_scout_trial(
    rng: np.random.Generator,
    condition: str,
    qualities: tuple[float, ...],
    discover_at: tuple[int, ...],
) -> dict[str, Any]:
    """One swarm. Scouts explore, dance, and optionally inhibit or reach quorum.

    Order inside a cycle: independent discovery, recruitment from current dances,
    stop signals, dance decay, then the quorum count. A scout silenced by the
    stop limit becomes uncommitted. A scout whose dance decays to zero stays
    committed and still counts toward the site headcount.
    """
    decay, inhibit, targeted, use_quorum = _condition_flags(condition)
    n_sites = len(qualities)
    quality = np.asarray(qualities, dtype=float)
    site = np.full(N_SCOUTS, -1, dtype=int)
    dance = np.zeros(N_SCOUTS, dtype=float)
    visits = np.zeros(N_SCOUTS, dtype=int)
    stops = np.zeros(N_SCOUTS, dtype=float)
    dance_totals = np.zeros(n_sites, dtype=float)
    discoveries = 0
    stop_other = 0
    stop_same = 0
    status = "none"
    decision: int | None = None
    decision_time: int | None = None
    implemented = False

    def assign(scout: int, chosen: int, cycle: int) -> None:
        nonlocal discoveries
        if discover_at[chosen] > cycle:
            return
        estimate = float(np.clip(quality[chosen] + rng.normal(0.0, QUALITY_NOISE), 0.0, 1.0))
        site[scout] = chosen
        visits[scout] += 1
        dance[scout] = INITIAL_CIRCUITS_AT_QUALITY_1 * estimate
        stops[scout] = 0.0
        discoveries += 1

    for cycle in range(N_CYCLES):
        if not implemented:
            open_sites = [index for index in range(n_sites) if discover_at[index] <= cycle]
            uncommitted = np.flatnonzero(site < 0)
            if len(uncommitted) and open_sites:
                discover = rng.random(len(uncommitted)) < P_DISCOVER
                picks = rng.integers(0, len(open_sites), size=len(uncommitted))
                for index, scout in enumerate(uncommitted):
                    if discover[index]:
                        assign(int(scout), open_sites[int(picks[index])], cycle)

            active = (site >= 0) & (dance > 0.0)
            weights = np.zeros(n_sites, dtype=float)
            for index in range(n_sites):
                weights[index] = float(dance[(site == index) & active].sum())
            dance_totals += weights
            total = float(weights.sum())
            uncommitted = np.flatnonzero(site < 0)
            if total > 0.0 and len(uncommitted):
                probability = 1.0 - math.exp(-RECRUIT_ALPHA * total / N_SCOUTS)
                join = rng.random(len(uncommitted)) < probability
                probabilities = weights / total
                picks = rng.choice(n_sites, size=len(uncommitted), p=probabilities)
                for index, scout in enumerate(uncommitted):
                    if join[index]:
                        assign(int(scout), int(picks[index]), cycle)

            if inhibit:
                dancers = np.flatnonzero((site >= 0) & (dance > 0.0))
                hits: list[int] = []
                for dancer in dancers:
                    if float(rng.random()) >= P_STOP:
                        continue
                    others = dancers[dancers != dancer]
                    if targeted:
                        others = others[site[others] != site[dancer]]
                    if len(others) == 0:
                        continue
                    target = int(rng.choice(others))
                    hits.append(target)
                    if int(site[target]) == int(site[dancer]):
                        stop_same += 1
                    else:
                        stop_other += 1
                for target in hits:
                    stops[target] += 1.0
                released = stops >= STOP_LIMIT
                site[released] = -1
                dance[released] = 0.0
                stops[released] = 0.0

            if decay:
                committed = site >= 0
                dance[committed] = np.maximum(0.0, dance[committed] - DANCE_DECAY_PER_VISIT)

        counts = [int(np.sum(site == index)) for index in range(n_sites)]
        leaders = [index for index, count in enumerate(counts) if count >= QUORUM]
        if decision_time is None and len(leaders) == 1:
            decision_time = cycle
            decision = leaders[0]
            status = "single"
        elif decision_time is None and len(leaders) > 1:
            decision_time = cycle
            decision = None
            status = "tie"
        if use_quorum and decision_time is not None:
            implemented = True

    best = _best_index(qualities)
    return {
        "status": status,
        "decision": decision,
        "decision_time": decision_time,
        "implemented": implemented,
        "single": status == "single",
        "chose_best": bool(status == "single" and best is not None and decision == best),
        "dance_totals": [float(value) for value in dance_totals],
        "discoveries": discoveries,
        "stop_other": stop_other,
        "stop_same": stop_same,
        "committed_counts": [int(np.sum(site == index)) for index in range(n_sites)],
    }


def _mean(values: list[float]) -> float | None:
    if not values:
        return None
    return float(np.mean(values))


def _aggregate_trials(trials: list[dict[str, Any]]) -> dict[str, Any]:
    decided = [trial["decision_time"] for trial in trials if trial["decision_time"] is not None and trial["single"]]
    dance_rows = np.array([trial["dance_totals"] for trial in trials], dtype=float)
    return {
        "n": len(trials),
        "single_rate": float(np.mean([trial["single"] for trial in trials])),
        "chose_best_rate": float(np.mean([trial["chose_best"] for trial in trials])),
        "implementation_rate": float(np.mean([trial["implemented"] for trial in trials])),
        "n_single": int(sum(trial["single"] for trial in trials)),
        "mean_decision_time": _mean([float(value) for value in decided]),
        "mean_discoveries": float(np.mean([trial["discoveries"] for trial in trials])),
        "mean_dance_totals": [float(value) for value in dance_rows.mean(axis=0)],
        "stop_other": int(sum(trial["stop_other"] for trial in trials)),
        "stop_same": int(sum(trial["stop_same"] for trial in trials)),
    }


def _run_block(stream: int, seeds: list[int]) -> dict[str, dict[str, Any]]:
    blocks: dict[str, dict[str, Any]] = {}
    for scenario_index, scenario in enumerate(SCENARIOS):
        blocks[scenario["name"]] = {}
        for condition_index, condition in enumerate(CONDITIONS):
            trials = []
            for seed in seeds:
                rng = np.random.default_rng([stream, seed, scenario_index, condition_index])
                trials.append(
                    run_scout_trial(rng, condition, scenario["qualities"], scenario["discover_at"])
                )
            blocks[scenario["name"]][condition] = _aggregate_trials(trials)
    return blocks


def _rate(block: dict[str, dict[str, Any]], scenario: str, condition: str, field: str) -> float:
    return float(block[scenario][condition][field])


def _speed_difference(block: dict[str, dict[str, Any]]) -> tuple[float | None, str]:
    single = block["single_cavity"]["full_quorum"]
    split = block["split_cavities"]["full_quorum"]
    if single["n_single"] < MIN_DECISIONS_FOR_SPEED or split["n_single"] < MIN_DECISIONS_FOR_SPEED:
        return None, "inconclusive"
    if single["mean_decision_time"] is None or split["mean_decision_time"] is None:
        return None, "inconclusive"
    return float(split["mean_decision_time"] - single["mean_decision_time"]), "compared"


def e238_hypotheses(primary: dict[str, Any], heldout: dict[str, Any]) -> dict[str, Any]:
    """Supported only when the primary block and the held-out block agree."""

    def agree(direction: bool, held_direction: bool) -> bool:
        return bool(direction and held_direction)

    h1 = agree(
        _rate(primary, "equal_high", "targeted_inhibition", "single_rate")
        > _rate(primary, "equal_high", "recruitment_decay", "single_rate"),
        _rate(heldout, "equal_high", "targeted_inhibition", "single_rate")
        > _rate(heldout, "equal_high", "recruitment_decay", "single_rate"),
    )
    h2 = agree(
        _rate(primary, "unequal_delayed", "recruitment_decay", "chose_best_rate")
        > _rate(primary, "unequal_delayed", "recruitment", "chose_best_rate"),
        _rate(heldout, "unequal_delayed", "recruitment_decay", "chose_best_rate")
        > _rate(heldout, "unequal_delayed", "recruitment", "chose_best_rate"),
    )
    def stops_are_targeted(block: dict[str, Any]) -> bool:
        targeted = block["equal_high"]["targeted_inhibition"]
        full = block["equal_high"]["full_quorum"]
        broad = block["equal_high"]["indiscriminate_inhibition"]
        return targeted["stop_same"] == 0 and full["stop_same"] == 0 and broad["stop_same"] > 0

    h3_primary = stops_are_targeted(primary)
    h3_held = stops_are_targeted(heldout)
    primary_gap, primary_speed = _speed_difference(primary)
    held_gap, held_speed = _speed_difference(heldout)
    h4 = primary_speed == "compared" and held_speed == "compared" and primary_gap is not None and held_gap is not None and primary_gap > 0 and held_gap > 0
    h4_status = "supported" if h4 else ("inconclusive" if "inconclusive" in {primary_speed, held_speed} else "unsupported")
    full_primary = primary["high_pair"]["full_quorum"]["mean_dance_totals"]
    full_held = heldout["high_pair"]["full_quorum"]["mean_dance_totals"]
    h5 = full_primary[1] > full_primary[0] and full_held[1] > full_held[0]
    h6 = agree(
        _rate(primary, "equal_high", "targeted_inhibition", "single_rate")
        > _rate(primary, "equal_high", "indiscriminate_inhibition", "single_rate"),
        _rate(heldout, "equal_high", "targeted_inhibition", "single_rate")
        > _rate(heldout, "equal_high", "indiscriminate_inhibition", "single_rate"),
    )
    h7 = agree(
        _rate(primary, "low_pair", "full_quorum", "chose_best_rate")
        > _rate(primary, "high_pair", "full_quorum", "chose_best_rate"),
        _rate(heldout, "low_pair", "full_quorum", "chose_best_rate")
        > _rate(heldout, "high_pair", "full_quorum", "chose_best_rate"),
    )
    return {
        "H1_targeted_inhibition_breaks_equal_site_deadlock_more_than_decay_alone": {
            "supported": h1,
            "rule": "On equal_high, targeted_inhibition single_rate exceeds recruitment_decay on both seed blocks.",
        },
        "H2_dance_decay_improves_choice_when_the_better_site_is_found_later": {
            "supported": h2,
            "rule": "On unequal_delayed, recruitment_decay chose_best_rate exceeds recruitment on both seed blocks.",
        },
        "H3_targeted_stops_do_not_hit_the_same_site": {
            "supported": bool(h3_primary and h3_held),
            "kind": "implementation_check",
            "rule": "On equal_high, targeted_inhibition and full_quorum record stop_same = 0. Indiscriminate inhibition records stop_same > 0.",
        },
        "H4_splitting_one_site_across_two_cavities_delays_quorum": {
            "supported": h4,
            "status": h4_status,
            "primary_time_gap": primary_gap,
            "heldout_time_gap": held_gap,
            "rule": "In full_quorum, mean decision time is later for split_cavities than single_cavity on both blocks, and each block has at least 5 single decisions.",
        },
        "H5_better_site_accumulates_more_dance_circuits": {
            "supported": bool(h5),
            "kind": "specification_check",
            "rule": "On high_pair, full_quorum mean dance total is higher for quality 1.0 than for quality 0.7 on both blocks. Initial circuits scale with the scout's quality estimate.",
        },
        "H6_targeted_inhibition_resolves_equal_sites_more_often_than_indiscriminate": {
            "supported": h6,
            "rule": "On equal_high, targeted_inhibition single_rate exceeds indiscriminate_inhibition on both seed blocks.",
        },
        "H7_low_quality_pair_is_chosen_more_reliably_than_high_quality_pair": {
            "supported": h7,
            "kind": "perdriau_scenario_not_their_equations",
            "rule": "full_quorum chose_best_rate on low_pair exceeds high_pair on both blocks. This is the 2007 scenario, not a port of that Markov chain.",
        },
    }


def e238_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else seeds
    primary = _run_block(E238_PRIMARY_STREAM, seeds)
    heldout = _run_block(E238_HELDOUT_STREAM, seeds)
    return {
        "experiment_id": "E238",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "replaces_e232_scores": False,
        "empirical_honeybee_workbook_used": False,
        "parameters_adjusted_after_results": False,
        "organism": "Apis mellifera",
        "model": "individual scouts, competing cavities, nested mechanisms",
        "omitted": [
            "spatial waggle angle and distance code",
            "a scout visiting both cavities before choosing",
            "piping and flight biomechanics",
            "the Perdriau and Myerscough transition matrix",
            "travel time between cavity and cluster",
        ],
        "information_roles": {
            "acquisition": "independent discovery and site inspection",
            "processing": "dance circuits scaled by the quality estimate",
            "control": "decay, stop signals, and the quorum transition",
        },
        "seeds": seeds,
        "primary_stream": [E238_PRIMARY_STREAM, "seed", "scenario_index", "condition_index"],
        "heldout_stream": [E238_HELDOUT_STREAM, "seed", "scenario_index", "condition_index"],
        "parameters": {
            "n_scouts": N_SCOUTS,
            "n_cycles": N_CYCLES,
            "quorum": QUORUM,
            "dance_decay_per_visit": DANCE_DECAY_PER_VISIT,
            "initial_circuits_at_quality_1": INITIAL_CIRCUITS_AT_QUALITY_1,
            "recruit_alpha": RECRUIT_ALPHA,
            "p_discover": P_DISCOVER,
            "p_stop": P_STOP,
            "stop_limit": STOP_LIMIT,
            "quality_noise": QUALITY_NOISE,
        },
        "primary": primary,
        "heldout": heldout,
        "hypotheses": e238_hypotheses(primary, heldout),
    }


def expected_absolute_normal(mean: float, variance: float) -> float:
    """E|X| for X ~ Normal(mean, variance)."""
    if variance <= 0.0:
        return abs(mean)
    sigma = math.sqrt(variance)
    z = mean / sigma
    density = math.exp(-0.5 * z * z)
    cdf = 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))
    return sigma * math.sqrt(2.0 / math.pi) * density + mean * (2.0 * cdf - 1.0)


def predictive_measurement_variance(sensor: float, mean: float, variance: float) -> float:
    """E[(floor + slope |sensor − X|)^2] for X ~ Normal(mean, variance).

    The hidden truth is not an argument. As variance → 0 this approaches the
    point-estimate measurement variance.
    """
    gap_mean = sensor - mean
    absolute = expected_absolute_normal(gap_mean, variance)
    second = variance + gap_mean * gap_mean
    return (
        NOISE_FLOOR * NOISE_FLOOR
        + 2.0 * NOISE_FLOOR * NOISE_SLOPE * absolute
        + NOISE_SLOPE * NOISE_SLOPE * second
    )


def point_measurement_variance(sensor: float, mean: float) -> float:
    scale = NOISE_FLOOR + NOISE_SLOPE * abs(sensor - mean)
    return scale * scale


def oracle_measurement_variance(sensor: float, truth: float) -> float:
    scale = NOISE_FLOOR + NOISE_SLOPE * abs(sensor - truth)
    return scale * scale


def ideal_amplitude(gamma: float, setpoint: float = SLIP_SETPOINT) -> float:
    """A = setpoint / |1 − γ|, the equilibrium of the slip controller."""
    return setpoint / abs(1.0 - gamma)


def _sensing_episode(rng: np.random.Generator, mode: str, gamma: float) -> dict[str, float]:
    """Task position and active amplitude for one gain.

    mode is task_only, sensing_only, independent, interacting, or fixed_amplitude.
    Slip uses the Biswas identity slip = (1 − γ) * amplitude.
    """
    position = 1.5
    amplitude = FIXED_AMPLITUDE
    positions: list[float] = []
    amplitudes: list[float] = []
    slips: list[float] = []
    for step in range(SENSING_STEPS):
        phase = 2.0 * math.pi * step / 12.0
        if mode == "fixed_amplitude":
            amplitude = FIXED_AMPLITUDE
        if mode in {"sensing_only", "independent", "interacting"}:
            measured_slip = (1.0 - gamma) * amplitude + float(rng.normal(0.0, SLIP_NOISE))
            amplitude = max(0.0, amplitude + SENSE_GAIN * (SLIP_SETPOINT - abs(measured_slip)))
        disturbance = (1.0 - gamma) * amplitude * math.sin(phase)
        if mode == "sensing_only":
            position = position + float(rng.normal(0.0, POSITION_NOISE))
        elif mode == "interacting":
            measured = position + disturbance + float(rng.normal(0.0, POSITION_NOISE))
            position = position - TASK_GAIN * measured
        elif mode in {"task_only", "independent", "fixed_amplitude"}:
            measured = position + float(rng.normal(0.0, POSITION_NOISE))
            position = position - TASK_GAIN * measured
        slip = (1.0 - gamma) * amplitude
        positions.append(position)
        amplitudes.append(amplitude)
        slips.append(slip)
    tail_p = np.array(positions[-STEADY_WINDOW:], dtype=float)
    tail_a = np.array(amplitudes[-STEADY_WINDOW:], dtype=float)
    tail_s = np.array(slips[-STEADY_WINDOW:], dtype=float)
    return {
        "position_rms": float(np.sqrt(np.mean(tail_p ** 2))),
        "amplitude": float(tail_a.mean()),
        "slip": float(np.mean(np.abs(tail_s))),
    }


def _empty_filter() -> dict[str, float]:
    return {"mean": 0.0, "variance": INITIAL_VARIANCE}


def _update_filter(state: dict[str, float], sensor: float, observation: float, measurement_var: float) -> None:
    predicted = state["variance"] + PROCESS_STD ** 2
    gain = predicted / (predicted + measurement_var)
    state["mean"] = state["mean"] + gain * (observation - state["mean"])
    state["variance"] = (1.0 - gain) * predicted


def _tracking_episode(rng: np.random.Generator, driver: str) -> dict[str, float]:
    """One shared observation sequence. The named driver moves the sensor.

    point and predictive filters both see that sequence. The oracle measurement
    variance uses the hidden truth and is a ceiling, not an available estimator.
    """
    truth = 0.0
    sensor = 0.0
    point = _empty_filter()
    predictive = _empty_filter()
    oracle = _empty_filter()
    records = {"point": [], "predictive": [], "oracle": []}
    states = {"point": point, "predictive": predictive, "oracle": oracle}
    for _ in range(TRACK_STEPS):
        truth = truth + float(rng.normal(0.0, PROCESS_STD))
        driver_mean = point["mean"] if driver == "point" else predictive["mean"]
        sensor = sensor + SENSOR_GAIN * (driver_mean - sensor)
        true_std = NOISE_FLOOR + NOISE_SLOPE * abs(sensor - truth)
        observation = truth + float(rng.normal(0.0, true_std))
        variances = {
            "point": point_measurement_variance(sensor, point["mean"]),
            "predictive": predictive_measurement_variance(sensor, predictive["mean"], predictive["variance"] + PROCESS_STD ** 2),
            "oracle": oracle_measurement_variance(sensor, truth),
        }
        # Predictive R uses the variance after the process-noise prediction.
        for name, state in states.items():
            _update_filter(state, sensor, observation, variances[name])
            error = state["mean"] - truth
            records[name].append((error * error, state["variance"], abs(error) > CALIBRATION_Z * math.sqrt(state["variance"])))
    summary = {}
    for name, rows in records.items():
        squared = np.array([row[0] for row in rows], dtype=float)
        variance = np.array([row[1] for row in rows], dtype=float)
        summary[f"{name}_rmse"] = float(np.sqrt(squared.mean()))
        summary[f"{name}_variance_ratio"] = float(np.mean(squared / variance))
        summary[f"{name}_outside"] = float(np.mean([row[2] for row in rows]))
    return summary


def information_curve(distance: float) -> float:
    """Noise-free sensory proxy. It peaks at LEARN_PEAK and falls off on both sides."""
    return math.exp(-((distance - LEARN_PEAK) ** 2) / (2.0 * LEARN_WIDTH ** 2))


def learn_distance(rng: np.random.Generator) -> float:
    """Finite-difference climb on noisy samples of the information curve."""
    distance = LEARN_START
    for _ in range(LEARN_UPDATES):
        left = information_curve(distance - LEARN_STEP) + float(rng.normal(0.0, LEARN_NOISE))
        right = information_curve(distance + LEARN_STEP) + float(rng.normal(0.0, LEARN_NOISE))
        if left > right:
            distance = max(LEARN_DISTANCE_MIN, distance - LEARN_STEP)
        elif right > left:
            distance = min(LEARN_DISTANCE_MAX, distance + LEARN_STEP)
    return distance


def _average_episodes(rows: list[dict[str, float]]) -> dict[str, float]:
    keys = rows[0].keys()
    return {key: float(np.mean([row[key] for row in rows])) for key in keys}


def _e239_block(stream: int, seeds: list[int]) -> dict[str, Any]:
    modes = ("task_only", "sensing_only", "independent", "interacting", "fixed_amplitude")
    gains = (GAMMA_ENHANCED, GAMMA_ILLUSTRATED, GAMMA_ATTENUATED)
    sensing: dict[str, dict[str, dict[str, float]]] = {}
    for mode_index, mode in enumerate(modes):
        sensing[mode] = {}
        for gain_index, gamma in enumerate(gains):
            label = f"{gamma:.2f}"
            rows = []
            for seed in seeds:
                rng = np.random.default_rng([stream, seed, mode_index, gain_index])
                rows.append(_sensing_episode(rng, mode, gamma))
            sensing[mode][label] = _average_episodes(rows)
    tracking = {}
    for driver_index, driver in enumerate(("point", "predictive")):
        rows = []
        for seed in seeds:
            rng = np.random.default_rng([stream, seed, 10 + driver_index])
            rows.append(_tracking_episode(rng, driver))
        tracking[f"driven_by_{driver}"] = _average_episodes(rows)
    learned = []
    for seed in seeds:
        rng = np.random.default_rng([stream, seed, 30])
        distance = learn_distance(rng)
        learned.append({"distance": distance, "proxy": information_curve(distance)})
    return {
        "sensing": sensing,
        "tracking": tracking,
        "learning": {
            "mean_distance": float(np.mean([row["distance"] for row in learned])),
            "mean_proxy": float(np.mean([row["proxy"] for row in learned])),
            "initial_proxy": information_curve(LEARN_START),
            "species_label": "Gnathonemus petersii scenario, separate from the Eigenmannia controller",
        },
    }


def _closer(block: dict[str, Any], world: str) -> bool:
    predictive = abs(block["tracking"][world]["predictive_variance_ratio"] - 1.0)
    point = abs(block["tracking"][world]["point_variance_ratio"] - 1.0)
    return predictive < point


def e239_hypotheses(primary: dict[str, Any], heldout: dict[str, Any]) -> dict[str, Any]:
    def amplitude(block: dict[str, Any], mode: str, gamma: float) -> float:
        return float(block["sensing"][mode][f"{gamma:.2f}"]["amplitude"])

    def slip(block: dict[str, Any], mode: str, gamma: float) -> float:
        return float(block["sensing"][mode][f"{gamma:.2f}"]["slip"])

    def ratio(block: dict[str, Any], mode: str) -> float:
        return amplitude(block, mode, GAMMA_ENHANCED) / amplitude(block, mode, GAMMA_ATTENUATED)

    def slip_ratio(block: dict[str, Any], mode: str) -> float:
        return slip(block, mode, GAMMA_ENHANCED) / slip(block, mode, GAMMA_ATTENUATED)

    def amplitude_ordered(block: dict[str, Any]) -> bool:
        enhanced = amplitude(block, "interacting", GAMMA_ENHANCED)
        illustrated = amplitude(block, "interacting", GAMMA_ILLUSTRATED)
        attenuated = amplitude(block, "interacting", GAMMA_ATTENUATED)
        controlled = ratio(block, "interacting")
        fixed = ratio(block, "fixed_amplitude")
        return (
            enhanced < illustrated < attenuated
            and AMPLITUDE_RATIO_MIN < controlled < AMPLITUDE_RATIO_MAX
            and FIXED_RATIO_MIN < fixed < FIXED_RATIO_MAX
        )

    def slip_regulated(block: dict[str, Any]) -> bool:
        return slip_ratio(block, "interacting") < SLIP_RATIO_CONTROLLED_MAX and slip_ratio(block, "fixed_amplitude") > SLIP_RATIO_FIXED_MIN

    def position_restored(block: dict[str, Any]) -> bool:
        label = f"{GAMMA_ENHANCED:.2f}"
        task = block["sensing"]["task_only"][label]["position_rms"]
        sensing = block["sensing"]["sensing_only"][label]["position_rms"]
        return task < sensing

    def coupling_costs_position(block: dict[str, Any]) -> bool:
        label = f"{GAMMA_ENHANCED:.2f}"
        interacting = block["sensing"]["interacting"][label]["position_rms"]
        independent = block["sensing"]["independent"][label]["position_rms"]
        return interacting > independent

    h_amp = amplitude_ordered(primary) and amplitude_ordered(heldout)
    h_slip = slip_regulated(primary) and slip_regulated(heldout)
    h_task = position_restored(primary) and position_restored(heldout)
    h_couple = coupling_costs_position(primary) and coupling_costs_position(heldout)
    h_calibration = all(
        _closer(block, world)
        for block in (primary, heldout)
        for world in ("driven_by_point", "driven_by_predictive")
    )
    h_learn = (
        primary["learning"]["mean_proxy"] > primary["learning"]["initial_proxy"]
        and heldout["learning"]["mean_proxy"] > heldout["learning"]["initial_proxy"]
    )
    return {
        "H1_active_amplitude_falls_as_reafferent_gain_enhances_slip": {
            "supported": h_amp,
            "rule": (
                "Interacting controller amplitudes satisfy A(γ=-1) < A(γ=0.22) < A(γ=0.5), "
                "the ratio A(-1)/A(0.5) lies in (0.1, 0.5), and the fixed-amplitude ratio stays near 1. "
                "Both seed blocks."
            ),
        },
        "H2_slip_controller_holds_slip_while_fixed_amplitude_does_not": {
            "supported": h_slip,
            "rule": "Slip ratio between γ=-1 and γ=0.5 is below 1.5 for the interacting controller and above 3 for fixed amplitude. Both seed blocks.",
        },
        "H3_task_controller_reduces_position_rms_relative_to_sensing_only": {
            "supported": h_task,
            "rule": "At γ=-1, task_only position RMS is below sensing_only on both seed blocks.",
        },
        "H4_feeding_active_slip_into_the_task_measurement_raises_position_rms": {
            "supported": h_couple,
            "rule": "At γ=-1, interacting position RMS exceeds independent position RMS on both seed blocks.",
        },
        "H5_predictive_measurement_variance_is_closer_to_calibrated_than_point_variance": {
            "supported": h_calibration,
            "rule": (
                "|variance_ratio − 1| is smaller for the predictive filter than for the point filter "
                "in both sensor-driver worlds and both seed blocks. The oracle uses the hidden truth and is not an available estimator."
            ),
        },
        "H6_gnathonemus_labeled_learning_raises_the_information_proxy": {
            "supported": h_learn,
            "kind": "separate_species_scenario",
            "rule": "Mean noise-free proxy at the learned distance exceeds the proxy at the start distance on both seed blocks.",
        },
    }


def e239_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else seeds
    primary = _e239_block(E239_PRIMARY_STREAM, seeds)
    heldout = _e239_block(E239_HELDOUT_STREAM, seeds)
    return {
        "experiment_id": "E239",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "replaces_e233_scores": False,
        "parameters_adjusted_after_results": False,
        "organisms": {
            "part_a": "Eigenmannia virescens, two controllers and the (1-γ) slip identity",
            "part_b": "synthetic distance-dependent noise, predictive variance, not a fish dataset",
            "part_c": "Gnathonemus petersii label for a separate learning curve, not the same controller",
        },
        "ideal_amplitudes": {
            "-1.00": ideal_amplitude(GAMMA_ENHANCED),
            "0.22": ideal_amplitude(GAMMA_ILLUSTRATED),
            "0.50": ideal_amplitude(GAMMA_ATTENUATED),
        },
        "information_roles": {
            "acquisition": "active amplitude regulated against sensory slip",
            "processing": "predictive measurement variance from the belief, sensor position, and noise law",
            "control": "task correction of position, separate from the sensing controller",
        },
        "seeds": seeds,
        "primary_stream": E239_PRIMARY_STREAM,
        "heldout_stream": E239_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": e239_hypotheses(primary, heldout),
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def write_reference_results(root: Path) -> dict[str, str]:
    root = Path(root)
    protected = [
        root / "experiments" / "E232" / "result.json",
        root / "experiments" / "E233" / "result.json",
        root / "experiments" / "E227" / "result.json",
        root / "experiments" / "E228" / "result.json",
    ]
    before = {path: path.read_bytes() if path.exists() else None for path in protected}
    written = {
        "e238": root / "experiments" / "E238" / "result.json",
        "e239": root / "experiments" / "E239" / "result.json",
    }
    _write_json(written["e238"], e238_suite())
    _write_json(written["e239"], e239_suite())
    for path, snapshot in before.items():
        after = path.read_bytes() if path.exists() else None
        if snapshot != after:
            raise RuntimeError(f"reference writer changed a protected score: {path}")
    return {key: str(path.relative_to(root)) for key, path in written.items()}


def protected_score_hashes(root: Path) -> dict[str, str | None]:
    hashes = {}
    for name in ("E227", "E228", "E232", "E233"):
        path = Path(root) / "experiments" / name / "result.json"
        hashes[name] = sha256_file(path) if path.exists() else None
    return hashes
