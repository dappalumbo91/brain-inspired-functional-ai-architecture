"""E242 and E243. Independent follow-ups. E238 and E239 are not edited.

E242 is the time-resolved scout model registered as FQ-238. Travel, inspection,
return, and recruitment are separate cycles. Dance reaching zero does not lock
a scout in place. A quorum count is not the same event as the swarm's move.
Myerscough 2003 is the reason those processes stay separate. Her coefficients
were not copied. Seeley et al. 2012 stop signals are not implemented here.

E243 is the observation-noise comparison registered as FQ-239. Estimators other
than the oracle do not receive the hidden truth. One condition uses the slope
the estimators assume. A second condition uses a different world slope. The
sensor position is an open-loop sinusoid, not the mean of a scored filter.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

N_SCOUTS = 48
N_CYCLES = 40
TRAVEL = 2
QUORUM = 15
HOLD = 3
DECAY = 15.0
INITIAL_CIRCUITS = 90.0
P_DISCOVER = 0.35
P_REVISIT = 0.40
P_LEAVE = 0.30
RECRUIT_ALPHA = 0.15
QUALITY_NOISE = 0.05
LATE_OPEN = 3
FIRST_DANCE_CYCLE = 2 * TRAVEL + 1
PRIMARY_SEEDS = list(range(20))
E242_PRIMARY_STREAM = 242
E242_HELDOUT_STREAM = 2420

PHASE_UNASSOC = 0
PHASE_OUT = 1
PHASE_INSPECT = 2
PHASE_IN = 3
PHASE_DANCE = 4
PHASE_SILENT = 5
PHASE_COMMIT = 6

PROCESS_STD = 0.35
NOISE_FLOOR = 0.12
WORLD_SLOPE = 0.85
ASSUMED_SLOPE_MATCHED = 0.85
ASSUMED_SLOPE_MISMATCHED = 0.25
INITIAL_VARIANCE = 1.0
TRACK_STEPS = 40
CALIBRATION_Z = 1.96
PARTICLE_COUNT = 32
PARTICLE_GAP = 0.15
RESIDUAL_NEW_WEIGHT = 0.2
E243_PRIMARY_STREAM = 243
E243_HELDOUT_STREAM = 2430

_SCENARIOS = {
    "equal": {"id": 1, "qualities": (0.8, 0.8), "discover_at": (0, 0)},
    "delayed": {"id": 2, "qualities": (0.4, 0.9), "discover_at": (0, LATE_OPEN)},
}
_CONDITIONS = {"time_resolved": 1, "dance_stop_is_commit": 2}
_NOISE_CONDITIONS = {"matched": 1, "mismatched": 2}


def run_time_resolved_trial(
    rng: np.random.Generator,
    condition: str,
    qualities: tuple[float, ...],
    discover_at: tuple[int, ...],
) -> dict[str, Any]:
    """One swarm with separate travel, inspection, return, dance, and move events.

    A phase change is visible to later steps in the same cycle only when the
    docstring says so. Travel, inspection, decay, and silent decisions use the
    phase from the start of the cycle, so an arrival does not inspect or decay
    in the same cycle. Discovery and recruitment then see the updated phases.
    Recruitment uses dances that are still positive after decay, including a
    scout who returned and started dancing this cycle.
    The move cannot be recorded until the later site has been open long enough
    for a scout who found it on its opening cycle to return, and until that
    unique count has held for HOLD cycles.
    """
    if condition not in _CONDITIONS:
        raise KeyError(condition)
    lock_on_silence = condition == "dance_stop_is_commit"
    n_sites = len(qualities)
    quality = np.asarray(qualities, dtype=float)
    site = np.full(N_SCOUTS, -1, dtype=int)
    phase = np.zeros(N_SCOUTS, dtype=int)
    timer = np.zeros(N_SCOUTS, dtype=int)
    dance = np.zeros(N_SCOUTS, dtype=float)
    visits = np.zeros((N_SCOUTS, n_sites), dtype=int)
    revisit_events = 0
    silent_scout_cycles = 0
    processes_after_quorum = 0
    min_first_dance: int | None = None
    quorum_time: int | None = None
    quorum_site: int | None = None
    implementation_time: int | None = None
    implementation_site: int | None = None
    eligible = max(discover_at) + FIRST_DANCE_CYCLE
    hold = 0
    pending: int | None = None

    def start_outbound(scout: int, chosen: int) -> None:
        site[scout] = chosen
        phase[scout] = PHASE_OUT
        timer[scout] = TRAVEL
        dance[scout] = 0.0

    for cycle in range(N_CYCLES):
        phase_at_start = phase.copy()
        timer_at_start = timer.copy()
        dance_at_start = dance.copy()
        discoveries = 0
        revisits_now = 0
        for scout in range(N_SCOUTS):
            if phase_at_start[scout] in (PHASE_OUT, PHASE_IN) and timer_at_start[scout] > 0:
                timer[scout] = int(timer_at_start[scout] - 1)
                if timer[scout] == 0 and phase_at_start[scout] == PHASE_OUT:
                    phase[scout] = PHASE_INSPECT
                elif timer[scout] == 0 and phase_at_start[scout] == PHASE_IN:
                    estimate = float(np.clip(quality[site[scout]] + rng.normal(0.0, QUALITY_NOISE), 0.0, 1.0))
                    dance[scout] = INITIAL_CIRCUITS * estimate
                    phase[scout] = PHASE_DANCE
                    if min_first_dance is None or cycle < min_first_dance:
                        min_first_dance = cycle
        for scout in range(N_SCOUTS):
            if phase_at_start[scout] == PHASE_INSPECT:
                visits[scout, site[scout]] += 1
                phase[scout] = PHASE_IN
                timer[scout] = TRAVEL
        for scout in range(N_SCOUTS):
            if phase_at_start[scout] == PHASE_DANCE:
                dance[scout] = max(0.0, float(dance_at_start[scout]) - DECAY)
                if dance[scout] <= 0.0:
                    dance[scout] = 0.0
                    phase[scout] = PHASE_COMMIT if lock_on_silence else PHASE_SILENT
        for scout in range(N_SCOUTS):
            if phase_at_start[scout] != PHASE_SILENT:
                continue
            silent_scout_cycles += 1
            draw = float(rng.random())
            if draw < P_REVISIT:
                phase[scout] = PHASE_OUT
                timer[scout] = TRAVEL
                revisit_events += 1
                revisits_now += 1
            elif draw < P_REVISIT + P_LEAVE:
                site[scout] = -1
                phase[scout] = PHASE_UNASSOC
                timer[scout] = 0
                dance[scout] = 0.0
        open_sites = [index for index in range(n_sites) if discover_at[index] <= cycle]
        for scout in range(N_SCOUTS):
            if phase[scout] != PHASE_UNASSOC or not open_sites:
                continue
            if float(rng.random()) < P_DISCOVER:
                chosen = open_sites[int(rng.integers(0, len(open_sites)))]
                start_outbound(scout, chosen)
                discoveries += 1
        weights = np.zeros(n_sites, dtype=float)
        for scout in range(N_SCOUTS):
            if phase[scout] == PHASE_DANCE and site[scout] >= 0 and dance[scout] > 0.0:
                weights[site[scout]] += float(dance[scout])
        total = float(weights.sum())
        if total > 0.0:
            probability = 1.0 - math.exp(-RECRUIT_ALPHA * total / N_SCOUTS)
            for scout in range(N_SCOUTS):
                if phase[scout] != PHASE_UNASSOC:
                    continue
                if float(rng.random()) >= probability:
                    continue
                pick = int(rng.choice(n_sites, p=weights / total))
                if discover_at[pick] <= cycle:
                    start_outbound(scout, pick)
        counts = np.zeros(n_sites, dtype=int)
        for scout in range(N_SCOUTS):
            if site[scout] >= 0 and phase[scout] in (PHASE_DANCE, PHASE_SILENT, PHASE_COMMIT):
                counts[site[scout]] += 1
        leaders = [index for index, count in enumerate(counts) if count >= QUORUM]
        if quorum_time is None and len(leaders) == 1:
            quorum_time = cycle
            quorum_site = leaders[0]
        if cycle >= eligible and len(leaders) == 1:
            if leaders[0] == pending:
                hold += 1
            else:
                pending = leaders[0]
                hold = 1
            if hold >= HOLD and implementation_time is None:
                implementation_time = cycle
                implementation_site = leaders[0]
        elif cycle >= eligible:
            pending = None
            hold = 0
        if quorum_time is not None and cycle > quorum_time and (discoveries or revisits_now):
            processes_after_quorum += discoveries + revisits_now

    best = max(qualities)
    winners = [index for index, value in enumerate(qualities) if value == best]
    best_index = winners[0] if len(winners) == 1 else None
    chose_best = None
    if implementation_site is not None and best_index is not None:
        chose_best = implementation_site == best_index
    dual = int(np.sum(np.all(visits > 0, axis=1)))
    late_visits = int(visits[:, 1].sum()) if n_sites > 1 else 0
    return {
        "min_first_dance": min_first_dance,
        "revisit_events": int(revisit_events),
        "dual_visitors": dual,
        "late_site_visits": late_visits,
        "quorum_time": quorum_time,
        "quorum_site": quorum_site,
        "implementation_time": implementation_time,
        "implementation_site": implementation_site,
        "chose_best": chose_best,
        "processes_after_quorum": int(processes_after_quorum),
        "silent_scout_cycles": int(silent_scout_cycles),
        "eligible_cycle": int(eligible),
        "final_unassociated": int(np.sum(phase == PHASE_UNASSOC)),
    }


def _summarize_trials(rows: list[dict[str, Any]]) -> dict[str, Any]:
    dances = [row["min_first_dance"] for row in rows if row["min_first_dance"] is not None]
    quorums = [row["quorum_time"] for row in rows if row["quorum_time"] is not None]
    moves = [row for row in rows if row["implementation_time"] is not None and row["quorum_time"] is not None]
    separated = [row["implementation_time"] > row["quorum_time"] for row in moves]
    chose = [row["chose_best"] for row in rows if row["chose_best"] is not None]
    return {
        "trials": len(rows),
        "first_dance_min": None if not dances else int(min(dances)),
        "first_dance_all_at_or_after_trip": all(
            row["min_first_dance"] is None or row["min_first_dance"] >= FIRST_DANCE_CYCLE for row in rows
        )
        and bool(dances),
        "revisit_events_mean": float(np.mean([row["revisit_events"] for row in rows])),
        "revisit_events_max": int(max(row["revisit_events"] for row in rows)),
        "dual_visitor_rate": float(np.mean([row["dual_visitors"] > 0 for row in rows])),
        "dual_visitors_mean": float(np.mean([row["dual_visitors"] for row in rows])),
        "late_site_visits_mean": float(np.mean([row["late_site_visits"] for row in rows])),
        "quorum_fraction": len(quorums) / len(rows),
        "implementation_fraction": float(np.mean([row["implementation_time"] is not None for row in rows])),
        "separation_holds": all(separated) if moves else False,
        "any_separated_pair": bool(moves) and all(separated),
        "mean_quorum_time": None if not quorums else float(np.mean(quorums)),
        "mean_implementation_time": None
        if not moves
        else float(np.mean([row["implementation_time"] for row in moves])),
        "chose_best_rate": None if not chose else float(np.mean(chose)),
        "processes_after_quorum_mean": float(np.mean([row["processes_after_quorum"] for row in rows])),
        "silent_scout_cycles_mean": float(np.mean([row["silent_scout_cycles"] for row in rows])),
        "eligible_cycle": rows[0]["eligible_cycle"],
    }


def _e242_block(stream: int, seeds: list[int]) -> dict[str, Any]:
    block: dict[str, Any] = {}
    for scenario, spec in _SCENARIOS.items():
        block[scenario] = {}
        for condition, condition_id in _CONDITIONS.items():
            rows = []
            for seed in seeds:
                rng = np.random.default_rng([stream, seed, spec["id"], condition_id])
                rows.append(run_time_resolved_trial(rng, condition, spec["qualities"], spec["discover_at"]))
            summary = _summarize_trials(rows)
            summary["seed0"] = {
                key: rows[0][key]
                for key in (
                    "min_first_dance",
                    "revisit_events",
                    "dual_visitors",
                    "quorum_time",
                    "implementation_time",
                    "late_site_visits",
                    "chose_best",
                )
            }
            block[scenario][condition] = summary
    return block


def e242_hypotheses(primary: dict[str, Any], heldout: dict[str, Any]) -> dict[str, Any]:
    def cells():
        for block in (primary, heldout):
            for scenario in _SCENARIOS:
                for condition in _CONDITIONS:
                    yield block[scenario][condition]

    timing = all(cell["first_dance_all_at_or_after_trip"] for cell in cells())
    revisit_free = all(
        block[scenario]["time_resolved"]["revisit_events_mean"] > 0
        and block[scenario]["dance_stop_is_commit"]["revisit_events_max"] == 0
        for block in (primary, heldout)
        for scenario in _SCENARIOS
    )
    any_move = all(
        any(block[scenario]["time_resolved"]["any_separated_pair"] for scenario in _SCENARIOS)
        for block in (primary, heldout)
    )
    times_differ = all(cell["separation_holds"] or not cell["any_separated_pair"] for cell in cells())
    if any_move and times_differ:
        move_status = "supported"
        move_supported = True
    elif times_differ and not any_move:
        move_status = "inconclusive"
        move_supported = False
    else:
        move_status = "unsupported"
        move_supported = False
    dual = all(
        block["delayed"]["time_resolved"]["dual_visitor_rate"] > 0
        and block["delayed"]["dance_stop_is_commit"]["dual_visitor_rate"] == 0
        for block in (primary, heldout)
    )
    return {
        "H1_dance_does_not_start_before_a_trip": {
            "supported": timing,
            "evidence_label": "implementation_verification",
            "rule": "Every trial that produces a dance does so at or after cycle 5, which is outbound travel, one inspection, and the return. Both conditions, both scenarios, both blocks.",
        },
        "H2_ending_a_dance_is_not_a_permanent_commit": {
            "supported": revisit_free,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "In the time-resolved arm, mean revisits after silence are above 0. In the arm that treats dance cessation as commitment, the revisit count is 0. Both scenarios and both blocks.",
        },
        "H3_quorum_time_and_move_time_are_different_events": {
            "supported": move_supported,
            "status": move_status,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "Where a move is recorded, its cycle is later than the first unique quorum cycle. At least one time-resolved scenario on each comparison must actually record both. If no move is recorded, the check is inconclusive rather than a pass. Chose-best is not part of this rule.",
        },
        "H4_a_scout_can_visit_both_sites_only_when_silence_does_not_lock_it": {
            "supported": dual,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "On the delayed scenario, the time-resolved arm has a dual-site visitor on more than zero of the trials, and the permanent-commit arm has none. Both blocks. This does not require the better site to win.",
        },
    }


def e242_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else list(seeds)
    primary = _e242_block(E242_PRIMARY_STREAM, seeds)
    heldout = _e242_block(E242_HELDOUT_STREAM, seeds)
    hypotheses = e242_hypotheses(primary, heldout)
    synthetic_keys = [key for key, item in hypotheses.items() if item["evidence_label"] == "synthetic_mechanism_evidence"]
    synthetic = all(hypotheses[key]["supported"] for key in synthetic_keys)
    return {
        "experiment_id": "E242",
        "follows": "FQ-238",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "replaces_e238_scores": False,
        "parameters_adjusted_after_results": False,
        "speed_comparison": "unresolved",
        "evidence_labels": {
            "implementation_verification": "established" if hypotheses["H1_dance_does_not_start_before_a_trip"]["supported"] else "not_established",
            "synthetic_mechanism_evidence": "established" if synthetic else "not_established",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "references": [
            {
                "citation": "Myerscough, Proc. R. Soc. Lond. B 270:577-582, 2003",
                "doi": "10.1098/rspb.2002.2293",
                "pmid": "12769456",
                "used": "Dance aging, cessation, and recruitment propagation are kept as separate events. Equations were not copied.",
            },
            {
                "citation": "Seeley, Visscher, Schlegel, Hogan, Franks, and Marshall, Science, 2012",
                "pmid": "22157081",
                "doi": "10.1126/science.1210361",
                "used": "Targeted stop signals are a separate cross-inhibition mechanism. They are not implemented in this follow-up.",
            },
        ],
        "parameters": {
            "n_scouts": N_SCOUTS,
            "n_cycles": N_CYCLES,
            "travel_cycles_each_way": TRAVEL,
            "first_dance_cycle": FIRST_DANCE_CYCLE,
            "quorum": QUORUM,
            "hold_cycles": HOLD,
            "decay_per_dancing_cycle": DECAY,
            "initial_circuits_at_quality_1": INITIAL_CIRCUITS,
            "declared_scale": True,
            "p_discover": P_DISCOVER,
            "p_revisit": P_REVISIT,
            "p_leave": P_LEAVE,
            "recruit_alpha": RECRUIT_ALPHA,
            "recruit_alpha_note": "Same expression as the frozen E238 rule, not refit. The lifecycle around it is different.",
            "late_open": LATE_OPEN,
            "move_eligible": "max(discover_at) + first_dance_cycle",
            "quorum_counts": "returned scouts in dance, silent, or locked-commit phases",
            "stop_signals": "not implemented",
        },
        "scenarios": {
            name: {"qualities": list(spec["qualities"]), "discover_at": list(spec["discover_at"])}
            for name, spec in _SCENARIOS.items()
        },
        "seeds": seeds,
        "primary_stream": E242_PRIMARY_STREAM,
        "heldout_stream": E242_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
        "chose_best_is_descriptive_only": True,
    }


def expected_absolute_normal(mean: float, variance: float) -> float:
    """E|X| for X ~ Normal(mean, variance). Redeclared here. Not imported."""
    if variance <= 0.0:
        return abs(mean)
    sigma = math.sqrt(variance)
    z = mean / sigma
    density = math.exp(-0.5 * z * z)
    cdf = 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))
    return sigma * math.sqrt(2.0 / math.pi) * density + mean * (2.0 * cdf - 1.0)


def expected_measurement_variance(sensor: float, mean: float, variance: float, slope: float) -> float:
    """E[(floor + slope |sensor − X|)^2] for X ~ Normal(mean, variance). No truth argument."""
    gap_mean = sensor - mean
    absolute = expected_absolute_normal(gap_mean, variance)
    second = variance + gap_mean * gap_mean
    return (
        NOISE_FLOOR * NOISE_FLOOR
        + 2.0 * NOISE_FLOOR * slope * absolute
        + slope * slope * second
    )


def point_measurement_variance(sensor: float, mean: float, slope: float) -> float:
    scale = NOISE_FLOOR + slope * abs(sensor - mean)
    return scale * scale


def oracle_measurement_variance(sensor: float, truth: float, slope: float) -> float:
    scale = NOISE_FLOOR + slope * abs(sensor - truth)
    return scale * scale


def particle_measurement_variance(
    sensor: float,
    mean: float,
    variance: float,
    slope: float,
    rng: np.random.Generator,
) -> float:
    """Average the noise law over particles from the belief. No truth argument."""
    width = math.sqrt(variance) if variance > 0.0 else 0.0
    draw = rng.normal(mean, width, size=PARTICLE_COUNT) if width > 0.0 else np.full(PARTICLE_COUNT, mean)
    scales = NOISE_FLOOR + slope * np.abs(sensor - draw)
    return float(np.mean(scales * scales))


def open_loop_sensor(step: int) -> float:
    return 1.5 * math.sin(2.0 * math.pi * step / 17.0)


def _update(state: dict[str, float], observation: float, measurement_var: float) -> None:
    predicted = state["variance"] + PROCESS_STD ** 2
    gain = predicted / (predicted + measurement_var)
    state["mean"] = state["mean"] + gain * (observation - state["mean"])
    state["variance"] = (1.0 - gain) * predicted


def _empty(residual: float) -> dict[str, float]:
    return {"mean": 0.0, "variance": INITIAL_VARIANCE, "residual_second": residual, "residual_variance": NOISE_FLOOR ** 2}


def run_noise_trial(rng: np.random.Generator, assumed_slope: float, world_slope: float) -> dict[str, Any]:
    states = {
        name: _empty(NOISE_FLOOR ** 2 + INITIAL_VARIANCE)
        for name in ("point", "predictive", "particle", "residual", "fixed", "oracle")
    }
    records = {name: [] for name in states}
    truth = 0.0
    for step in range(TRACK_STEPS):
        truth = truth + float(rng.normal(0.0, PROCESS_STD))
        sensor = open_loop_sensor(step)
        true_std = NOISE_FLOOR + world_slope * abs(sensor - truth)
        observation = truth + float(rng.normal(0.0, true_std))
        variances = {}
        for name, state in states.items():
            predicted = state["variance"] + PROCESS_STD ** 2
            if name == "point":
                variances[name] = point_measurement_variance(sensor, state["mean"], assumed_slope)
            elif name == "predictive":
                variances[name] = expected_measurement_variance(sensor, state["mean"], predicted, assumed_slope)
            elif name == "particle":
                variances[name] = particle_measurement_variance(sensor, state["mean"], predicted, assumed_slope, rng)
            elif name == "residual":
                variances[name] = max(NOISE_FLOOR ** 2, state["residual_variance"])
            elif name == "fixed":
                variances[name] = NOISE_FLOOR ** 2
            elif name == "oracle":
                variances[name] = oracle_measurement_variance(sensor, truth, world_slope)
            else:
                raise KeyError(name)
        for name, state in states.items():
            if name == "residual":
                innovation = observation - state["mean"]
                predicted = state["variance"] + PROCESS_STD ** 2
                state["residual_second"] = (1.0 - RESIDUAL_NEW_WEIGHT) * state["residual_second"] + RESIDUAL_NEW_WEIGHT * (innovation ** 2)
                state["residual_variance"] = max(NOISE_FLOOR ** 2, state["residual_second"] - predicted)
            _update(state, observation, variances[name])
            error = state["mean"] - truth
            variance = max(state["variance"], 1e-12)
            records[name].append((error * error, variance, abs(error) > CALIBRATION_Z * math.sqrt(variance)))
    summary = {}
    for name, rows in records.items():
        squared = np.array([row[0] for row in rows], dtype=float)
        variance = np.array([row[1] for row in rows], dtype=float)
        summary[name] = {
            "rmse": float(np.sqrt(squared.mean())),
            "variance_ratio": float(np.mean(squared / variance)),
            "outside": float(np.mean([row[2] for row in rows])),
            "receives_truth": name == "oracle",
        }
    return summary


def _average_noise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    names = rows[0].keys()
    packed = {}
    for name in names:
        packed[name] = {
            "rmse": float(np.mean([row[name]["rmse"] for row in rows])),
            "variance_ratio": float(np.mean([row[name]["variance_ratio"] for row in rows])),
            "outside": float(np.mean([row[name]["outside"] for row in rows])),
            "receives_truth": rows[0][name]["receives_truth"],
        }
    return packed


def _e243_block(stream: int, seeds: list[int]) -> dict[str, Any]:
    block = {}
    for name, condition_id in _NOISE_CONDITIONS.items():
        assumed = ASSUMED_SLOPE_MATCHED if name == "matched" else ASSUMED_SLOPE_MISMATCHED
        rows = []
        for seed in seeds:
            rng = np.random.default_rng([stream, seed, condition_id])
            rows.append(run_noise_trial(rng, assumed, WORLD_SLOPE))
        block[name] = {
            "world_slope": WORLD_SLOPE,
            "assumed_slope": assumed,
            "sensor": "open_loop_sinusoid",
            "estimators": _average_noise(rows),
        }
    return block


def _deviation(block: dict[str, Any], condition: str, name: str) -> float:
    return abs(block[condition]["estimators"][name]["variance_ratio"] - 1.0)


def e243_hypotheses(primary: dict[str, Any], heldout: dict[str, Any]) -> dict[str, Any]:
    def closer(block: dict[str, Any], condition: str, left: str, right: str) -> bool:
        return _deviation(block, condition, left) < _deviation(block, condition, right)

    matched = all(
        closer(block, "matched", "predictive", "point") and closer(block, "matched", "predictive", "fixed")
        for block in (primary, heldout)
    )
    particle = all(
        abs(
            block["matched"]["estimators"]["particle"]["variance_ratio"]
            - block["matched"]["estimators"]["predictive"]["variance_ratio"]
        )
        < PARTICLE_GAP
        for block in (primary, heldout)
    )
    mismatch = all(
        closer(block, "mismatched", "residual", "predictive")
        and closer(block, "mismatched", "residual", "point")
        and closer(block, "mismatched", "residual", "fixed")
        for block in (primary, heldout)
    )
    truth_flags = all(
        block[condition]["estimators"][name]["receives_truth"] is (name == "oracle")
        for block in (primary, heldout)
        for condition in _NOISE_CONDITIONS
        for name in ("point", "predictive", "particle", "residual", "fixed", "oracle")
    )
    metrics = all(
        {"rmse", "variance_ratio", "outside"} <= set(block[condition]["estimators"][name])
        for block in (primary, heldout)
        for condition in _NOISE_CONDITIONS
        for name in ("point", "predictive", "particle", "residual", "fixed", "oracle")
    )
    return {
        "H1_predictive_variance_beats_point_and_fixed_when_the_slope_matches": {
            "supported": matched,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "With world slope 0.85 and the same assumed slope, the belief expectation is closer to a variance ratio of 1 than the point estimate and closer than the fixed floor. Both blocks. RMSE is not this rule.",
        },
        "H2_particles_track_the_closed_form_expectation": {
            "supported": particle,
            "evidence_label": "implementation_verification",
            "rule": "On the matched slope, the particle average and the closed-form expectation differ by less than 0.15 in variance ratio. Both blocks. Neither receives the truth.",
        },
        "H3_residual_variance_is_closer_than_slope_assuming_arms_under_mismatch": {
            "supported": mismatch,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "World slope 0.85, assumed slope 0.25. The innovation residual, which does not use a slope or the truth, is closer to a variance ratio of 1 than the point arm, the belief expectation, and the fixed floor. Both blocks. A miss means this residual rule did not generalize.",
        },
        "H4_truth_is_available_only_to_the_diagnostic_oracle": {
            "supported": truth_flags and metrics,
            "evidence_label": "implementation_verification",
            "rule": "Point, predictive, particle, residual, and fixed set receives_truth false. Oracle sets it true and is not an available estimator. Every arm records RMSE, variance ratio, and the fraction of errors outside 1.96 posterior standard deviations.",
        },
    }


def e243_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else list(seeds)
    primary = _e243_block(E243_PRIMARY_STREAM, seeds)
    heldout = _e243_block(E243_HELDOUT_STREAM, seeds)
    hypotheses = e243_hypotheses(primary, heldout)
    synthetic = all(
        item["supported"] for item in hypotheses.values() if item["evidence_label"] == "synthetic_mechanism_evidence"
    )
    implementation = all(
        item["supported"] for item in hypotheses.values() if item["evidence_label"] == "implementation_verification"
    )
    return {
        "experiment_id": "E243",
        "follows": "FQ-239",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "replaces_e233_scores": False,
        "replaces_e239_scores": False,
        "parameters_adjusted_after_results": False,
        "evidence_labels": {
            "implementation_verification": "established" if implementation else "not_established",
            "synthetic_mechanism_evidence": "established" if synthetic else "not_established",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "comparison": (
            "The world noise is floor + slope * |sensor - truth|. "
            "The sensor follows a declared sinusoid and is not moved by any filter. "
            "Point and predictive and particle use an assumed slope and the filter's own belief. "
            "Residual uses only past innovations and the filter's predicted variance. "
            "Fixed uses the floor squared. "
            "Oracle uses the truth and the world slope and is diagnostic only. "
            "The mismatched condition keeps the world slope at 0.85 and sets the assumed slope to 0.25. "
            "This does not replace E233 or E239."
        ),
        "nominal_outside": 0.05,
        "seeds": seeds,
        "primary_stream": E243_PRIMARY_STREAM,
        "heldout_stream": E243_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
    }
