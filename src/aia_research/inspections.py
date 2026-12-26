"""Read-only inspections of the frozen E238 and E239 runs.

These functions do not change parameters, hypotheses, or result.json files.
The scout trace is a second writing of the published cycle and is checked
against run_scout_trial. The oracle decomposition uses the published update.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from aia_research.reference_models import (
    CONDITIONS,
    DANCE_DECAY_PER_VISIT,
    INITIAL_CIRCUITS_AT_QUALITY_1,
    N_CYCLES,
    N_SCOUTS,
    NOISE_FLOOR,
    NOISE_SLOPE,
    P_DISCOVER,
    P_STOP,
    PROCESS_STD,
    QUALITY_NOISE,
    QUORUM,
    RECRUIT_ALPHA,
    SCENARIOS,
    SENSOR_GAIN,
    STOP_LIMIT,
    TRACK_STEPS,
    _best_index,
    _condition_flags,
    _empty_filter,
    _tracking_episode,
    _update_filter,
    oracle_measurement_variance,
    point_measurement_variance,
    predictive_measurement_variance,
    run_scout_trial,
)

PRIMARY_SEEDS = list(range(20))


def trace_scout_trial(
    rng: np.random.Generator,
    condition: str,
    qualities: tuple[float, ...],
    discover_at: tuple[int, ...],
) -> dict[str, Any]:
    """Same transitions as run_scout_trial, plus a per-cycle record."""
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
    releases = 0
    status = "none"
    decision: int | None = None
    decision_time: int | None = None
    implemented = False
    cycles: list[dict[str, Any]] = []

    def assign(scout: int, chosen: int, cycle: int) -> bool:
        nonlocal discoveries
        if discover_at[chosen] > cycle:
            return False
        estimate = float(np.clip(quality[chosen] + rng.normal(0.0, QUALITY_NOISE), 0.0, 1.0))
        site[scout] = chosen
        visits[scout] += 1
        dance[scout] = INITIAL_CIRCUITS_AT_QUALITY_1 * estimate
        stops[scout] = 0.0
        discoveries += 1
        return True

    for cycle in range(N_CYCLES):
        processes_ran = not implemented
        discovered = 0
        recruited = 0
        if processes_ran:
            open_sites = [index for index in range(n_sites) if discover_at[index] <= cycle]
            uncommitted = np.flatnonzero(site < 0)
            if len(uncommitted) and open_sites:
                discover = rng.random(len(uncommitted)) < P_DISCOVER
                picks = rng.integers(0, len(open_sites), size=len(uncommitted))
                for index, scout in enumerate(uncommitted):
                    if discover[index] and assign(int(scout), open_sites[int(picks[index])], cycle):
                        discovered += 1
            active = (site >= 0) & (dance > 0.0)
            weights = np.zeros(n_sites, dtype=float)
            for index in range(n_sites):
                weights[index] = float(dance[(site == index) & active].sum())
            dance_totals += weights
            total = float(weights.sum())
            uncommitted = np.flatnonzero(site < 0)
            if total > 0.0 and len(uncommitted):
                probability = 1.0 - np.exp(-RECRUIT_ALPHA * total / N_SCOUTS)
                join = rng.random(len(uncommitted)) < probability
                probabilities = weights / total
                picks = rng.choice(n_sites, size=len(uncommitted), p=probabilities)
                for index, scout in enumerate(uncommitted):
                    if join[index] and assign(int(scout), int(picks[index]), cycle):
                        recruited += 1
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
                releases += int(np.sum(released))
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
        silent_committed = int(np.sum((site >= 0) & (dance <= 0.0)))
        cycles.append(
            {
                "cycle": cycle,
                "processes_ran": processes_ran,
                "discovered": discovered,
                "recruited": recruited,
                "releases": releases,
                "site_counts": counts,
                "dance_positive": int(np.sum(dance > 0.0)),
                "silent_committed": silent_committed,
                "uncommitted": int(np.sum(site < 0)),
                "decision_time": decision_time,
                "implemented": implemented,
            }
        )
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
        "releases": releases,
        "max_visits": int(visits.max()) if len(visits) else 0,
        "silent_committed_end": int(np.sum((site >= 0) & (dance <= 0.0))),
        "cycles": cycles,
        "committed_counts": [int(np.sum(site == index)) for index in range(n_sites)],
    }


def _public_fields(trial: dict[str, Any]) -> dict[str, Any]:
    keys = (
        "status",
        "decision",
        "decision_time",
        "implemented",
        "single",
        "chose_best",
        "dance_totals",
        "discoveries",
        "stop_other",
        "stop_same",
        "committed_counts",
    )
    return {key: trial[key] for key in keys}


def _check_trace_matches(stream: int, scenario_index: int, condition_index: int, seed: int) -> dict[str, Any]:
    scenario = SCENARIOS[scenario_index]
    condition = CONDITIONS[condition_index]
    published = run_scout_trial(
        np.random.default_rng([stream, seed, scenario_index, condition_index]),
        condition,
        scenario["qualities"],
        scenario["discover_at"],
    )
    traced = trace_scout_trial(
        np.random.default_rng([stream, seed, scenario_index, condition_index]),
        condition,
        scenario["qualities"],
        scenario["discover_at"],
    )
    if _public_fields(published) != _public_fields(traced):
        raise RuntimeError(f"scout trace diverged from run_scout_trial at seed {seed}")
    return traced


def e238_lifecycle() -> dict[str, Any]:
    """Answer the eight lifecycle questions from the frozen transitions."""
    delayed_index = next(index for index, item in enumerate(SCENARIOS) if item["name"] == "unequal_delayed")
    decay_index = CONDITIONS.index("recruitment_decay")
    full_index = CONDITIONS.index("full_quorum")
    equal_index = next(index for index, item in enumerate(SCENARIOS) if item["name"] == "equal_high")
    for seed in PRIMARY_SEEDS:
        _check_trace_matches(238, delayed_index, decay_index, seed)
    delayed = _check_trace_matches(238, delayed_index, decay_index, 0)
    equal = _check_trace_matches(238, equal_index, full_index, 0)
    delayed_rows = []
    for seed in PRIMARY_SEEDS:
        trial = run_scout_trial(
            np.random.default_rng([238, seed, delayed_index, decay_index]),
            "recruitment_decay",
            SCENARIOS[delayed_index]["qualities"],
            SCENARIOS[delayed_index]["discover_at"],
        )
        delayed_rows.append(trial)
    single_rows = [row for row in delayed_rows if row["single"]]
    return {
        "inspection": "E238_scout_lifecycle",
        "model_changed": False,
        "parameters_adjusted_after_results": False,
        "replaces_e238_scores": False,
        "speed_result": "unresolved",
        "myerscough_2003": {
            "citation": "Myerscough MR. Proc R Soc B. 2003;270(1515):577-582.",
            "doi": "10.1098/rspb.2002.2293",
            "pmid": "12769456",
            "comparison": (
                "The matrix model treats dance aging and dance propagation as separate processes, "
                "and it gives dances an age structure across successive trips. "
                "Its equations were not copied. The Sydney PDF host was offline on the inspection date."
            ),
        },
        "rules": {
            "explorer": "Every scout starts uncommitted, site = -1. That is the only search state.",
            "discovery": "An uncommitted scout discovers an open site with probability 0.25 and is assigned in that same cycle.",
            "travel": "Visit, inspection, and dance onset are one assignment. No cycle is spent in transit.",
            "recruitment_onset": "Dance set during assignment recruits other uncommitted scouts before the cycle ends.",
            "decay_versus_commitment": (
                "Decay subtracts 15 circuits after recruitment. Dance at zero stops that scout's recruitment weight. "
                "The site index stays assigned, so the scout remains in the quorum count and cannot search."
            ),
            "disengage": "Only a stop accumulation of 3 clears the site. Decay never does.",
            "after_quorum": (
                "In full_quorum, the first unique or tied crossing sets implemented. "
                "Later cycles skip discovery, recruitment, stops, and decay."
            ),
            "implementation_timing": "The implementation flag is set on the decision cycle, which is the first headcount crossing.",
        },
        "seed0_unequal_delayed_recruitment_decay": {
            "decision_time": delayed["decision_time"],
            "decision": delayed["decision"],
            "discoveries": delayed["discoveries"],
            "releases": delayed["releases"],
            "max_visits": delayed["max_visits"],
            "silent_committed_end": delayed["silent_committed_end"],
            "dance_totals": delayed["dance_totals"],
            "cycle0": delayed["cycles"][0],
            "cycle8": delayed["cycles"][8],
        },
        "seed0_equal_high_full_quorum": {
            "decision_time": equal["decision_time"],
            "status": equal["status"],
            "implemented": equal["implemented"],
            "cycle0_processes_ran": equal["cycles"][0]["processes_ran"],
            "cycle1_processes_ran": equal["cycles"][1]["processes_ran"],
            "silent_committed_end": equal["silent_committed_end"],
        },
        "primary_unequal_delayed_recruitment_decay": {
            "n": len(delayed_rows),
            "n_single": len(single_rows),
            "decision_times": [row["decision_time"] for row in single_rows],
            "late_site_dance_max": max(row["dance_totals"][1] for row in delayed_rows),
            "late_site_committed_max": max(row["committed_counts"][1] for row in delayed_rows),
        },
        "decay_per_visit": DANCE_DECAY_PER_VISIT,
    }


def _instrumented_episode(rng: np.random.Generator, driver: str, slope: float) -> dict[str, dict[str, float]]:
    truth = 0.0
    sensor = 0.0
    states = {name: _empty_filter() for name in ("point", "predictive", "oracle")}
    bags: dict[str, dict[str, list[float]]] = {name: {"e2": [], "v": [], "inn": []} for name in states}
    for _ in range(TRACK_STEPS):
        truth = truth + float(rng.normal(0.0, PROCESS_STD))
        driver_mean = states["point"]["mean"] if driver == "point" else states["predictive"]["mean"]
        sensor = sensor + SENSOR_GAIN * (driver_mean - sensor)
        true_std = NOISE_FLOOR + slope * abs(sensor - truth)
        observation = truth + float(rng.normal(0.0, true_std))
        if slope == NOISE_SLOPE:
            variances = {
                "point": point_measurement_variance(sensor, states["point"]["mean"]),
                "predictive": predictive_measurement_variance(
                    sensor,
                    states["predictive"]["mean"],
                    states["predictive"]["variance"] + PROCESS_STD ** 2,
                ),
                "oracle": oracle_measurement_variance(sensor, truth),
            }
        else:
            constant = NOISE_FLOOR ** 2
            variances = {name: constant for name in states}
        for name, state in states.items():
            prior_mean = state["mean"]
            prior_var = state["variance"] + PROCESS_STD ** 2
            innovation = (observation - prior_mean) ** 2 / (prior_var + variances[name])
            _update_filter(state, sensor, observation, variances[name])
            bags[name]["e2"].append((state["mean"] - truth) ** 2)
            bags[name]["v"].append(state["variance"])
            bags[name]["inn"].append(float(innovation))
    summary: dict[str, dict[str, float]] = {}
    for name, bag in bags.items():
        squared = np.asarray(bag["e2"], dtype=float)
        variance = np.asarray(bag["v"], dtype=float)
        summary[name] = {
            "mean_of_ratios": float(np.mean(squared / variance)),
            "ratio_of_means": float(squared.mean() / variance.mean()),
            "innovation_ratio": float(np.mean(bag["inn"])),
        }
    return summary


def _average_filter_rows(rows: list[dict[str, dict[str, float]]]) -> dict[str, dict[str, float]]:
    names = rows[0].keys()
    averaged: dict[str, dict[str, float]] = {}
    for name in names:
        keys = rows[0][name].keys()
        averaged[name] = {key: float(np.mean([row[name][key] for row in rows])) for key in keys}
    return averaged


def e239_oracle_inspection() -> dict[str, Any]:
    """Decompose the published oracle ratio. This does not rescore E239."""
    published_blocks = {}
    for stream in (239, 2390):
        published_blocks[str(stream)] = {}
        for driver_index, driver in enumerate(("point", "predictive")):
            rows = []
            for seed in PRIMARY_SEEDS:
                key = [stream, seed, 10 + driver_index]
                instrumented = _instrumented_episode(np.random.default_rng(key), driver, NOISE_SLOPE)
                published = _tracking_episode(np.random.default_rng(key), driver)
                if abs(published["oracle_variance_ratio"] - instrumented["oracle"]["mean_of_ratios"]) > 1e-9:
                    raise RuntimeError("oracle inspection diverged from the published episode")
                rows.append(instrumented)
            published_blocks[str(stream)][f"driven_by_{driver}"] = _average_filter_rows(rows)
    constant_rows = []
    for seed in PRIMARY_SEEDS:
        constant_rows.append(_instrumented_episode(np.random.default_rng([239, seed, 10]), "point", 0.0))
    return {
        "inspection": "E239_oracle_variance_ratio",
        "model_changed": False,
        "replaces_e239_scores": False,
        "parameters_adjusted_after_results": False,
        "definition": (
            "The published ratio is the mean of posterior squared error divided by posterior variance. "
            "The innovation ratio is (observation - prior mean)^2 / (predicted variance + R)."
        ),
        "why_the_truth_scale_is_not_calibrated": (
            "Oracle R is (floor + slope * |sensor - truth|)^2. "
            "That scale is a function of the hidden state. "
            "The Kalman update treats it as a known constant and does not treat the distance as an observation of position. "
            "Knowing the distance is not the same as knowing an independent noise variance."
        ),
        "published_noise": published_blocks,
        "constant_noise_inspection": {
            "label": "same filter with slope 0, so R = floor^2 for every estimator",
            "not_an_e239_score": True,
            "stream": 239,
            "driver": "point",
            "filters": _average_filter_rows(constant_rows),
        },
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def write_inspections(root: Path) -> dict[str, str]:
    root = Path(root)
    protected = [
        root / "experiments" / name / "result.json"
        for name in ("E227", "E228", "E232", "E233", "E238", "E239")
    ]
    before = {path: path.read_bytes() if path.exists() else None for path in protected}
    written = {
        "e238_lifecycle": root / "experiments" / "E238" / "lifecycle_trace.json",
        "e239_oracle": root / "experiments" / "E239" / "oracle_inspection.json",
    }
    _write_json(written["e238_lifecycle"], e238_lifecycle())
    _write_json(written["e239_oracle"], e239_oracle_inspection())
    for path, snapshot in before.items():
        after = path.read_bytes() if path.exists() else None
        if snapshot != after:
            raise RuntimeError(f"inspection changed a protected score: {path}")
    return {key: str(path.relative_to(root)) for key, path in written.items()}
