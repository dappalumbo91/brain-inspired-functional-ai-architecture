"""E232 and E233. New experiments. They do not edit E227 or E228 scores.

Rules in this file were fixed before the results were inspected.
A later edit that changes a threshold to obtain a pass is a different experiment.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from aia_research.followups import E227_SEEDS, E227_STEPS, PROBE_RMSE_LIMIT, SCORED_FEEDBACK_RMSE
from aia_research.studies import _track_policy

E232_SEEDS = list(range(40))
CORRECT = 1
WRONG = 0

# Frozen E233 constants. The random-walk scale and the noise floor are the
# scored tracker's constants. Tau 0.45 is the scored value-of-information
# threshold, now applied to a predictive standard deviation.
PROCESS_STD = 0.35
PROCESS_VAR = PROCESS_STD ** 2
NOISE_FLOOR = 0.12
NOISE_SLOPE = 0.85
SENSOR_GAIN = 0.7
INITIAL_VARIANCE = 1.0
PRIMARY_TAU = 0.45
VALUE_COST = NOISE_FLOOR
TAU_GRID = (0.25, 0.45, 0.70, 1.0)
BUDGETS = (10, 20, 30, 40)
CALIBRATION_Z = 1.96


def e233_cost_claim(rmse_mean: float, observations_mean: float) -> bool:
    """Same band as the E227 probes. A pass does not replace that score."""
    return bool(rmse_mean <= PROBE_RMSE_LIMIT and observations_mean < E227_STEPS)


def assign_sources(kind: str, n_agents: int, groups: int) -> np.ndarray:
    if kind == "private":
        return np.arange(n_agents)
    if kind == "shared_groups":
        sources = np.empty(n_agents, dtype=int)
        size = n_agents // groups
        for group in range(groups):
            start = group * size
            stop = n_agents if group == groups - 1 else (group + 1) * size
            sources[start:stop] = group
        return sources
    if kind == "shared_bloc":
        sources = np.arange(n_agents)
        sources[: n_agents // 2] = 0
        return sources
    raise ValueError(kind)


def draw_bits(rng: np.random.Generator, sources: np.ndarray, accuracy: float, flip_p: float) -> np.ndarray:
    bits = (rng.random(len(sources)) < accuracy).astype(int)
    for source in np.unique(sources):
        if float(rng.random()) < flip_p:
            bits[sources == source] = 1 - bits[sources == source]
    return bits


def majority_choice(bits: np.ndarray, mode: str, lead: int = 1) -> int | None:
    """Option 1 is correct. `tie_wrong` reproduces the E228 coding and is not a rescore."""
    ones = int(np.sum(bits))
    n_agents = int(len(bits))
    if mode == "tie_wrong":
        return int(ones > (n_agents / 2))
    if mode != "lead":
        raise ValueError(mode)
    margin = 2 * ones - n_agents
    if margin >= lead:
        return CORRECT
    if -margin >= lead:
        return WRONG
    return None


def quorum_choice(bits: np.ndarray, groups: int, mode: str, lead: int = 1) -> int | None:
    size = len(bits) // groups
    votes: list[int | None] = []
    for group in range(groups):
        start = group * size
        stop = len(bits) if group == groups - 1 else (group + 1) * size
        votes.append(majority_choice(bits[start:stop], mode, lead))
    ones = sum(vote == CORRECT for vote in votes)
    zeros = sum(vote == WRONG for vote in votes)
    if ones >= 2:
        return CORRECT
    if zeros >= 2:
        return WRONG
    return None


def source_ballots(bits: np.ndarray, sources: np.ndarray) -> dict[int, int | None]:
    ballots: dict[int, int | None] = {}
    for source in np.unique(sources):
        members = bits[sources == source]
        ones = int(np.sum(members))
        zeros = int(len(members) - ones)
        if ones > zeros:
            ballots[int(source)] = CORRECT
        elif zeros > ones:
            ballots[int(source)] = WRONG
        else:
            ballots[int(source)] = None
    return ballots


def corroboration_choice(bits: np.ndarray, sources: np.ndarray) -> int | None:
    """Commit only when two distinct sources agree and outnumber the other side.

    A shared bloc is one source, however many agents sit on it.
    One source alone is not corroboration, so the decision abstains.
    """
    ballots = source_ballots(bits, sources)
    votes = [vote for vote in ballots.values() if vote is not None]
    ones = votes.count(CORRECT)
    zeros = votes.count(WRONG)
    if ones >= 2 and ones > zeros:
        return CORRECT
    if zeros >= 2 and zeros > ones:
        return WRONG
    return None


def policy_choice(name: str, bits: np.ndarray, sources: np.ndarray, groups: int) -> int | None:
    if name in {"broadcast", "delivery_ack"}:
        return int(bits[0])
    if name == "majority_tie_wrong":
        return majority_choice(bits, "tie_wrong")
    if name == "majority_lead1":
        return majority_choice(bits, "lead", 1)
    if name == "majority_lead4":
        return majority_choice(bits, "lead", 4)
    if name == "quorum_tie_wrong":
        return quorum_choice(bits, groups, "tie_wrong")
    if name == "quorum_lead1":
        return quorum_choice(bits, groups, "lead", 1)
    if name == "corroboration":
        return corroboration_choice(bits, sources)
    raise ValueError(name)


POLICIES = (
    "broadcast",
    "delivery_ack",
    "majority_tie_wrong",
    "majority_lead1",
    "majority_lead4",
    "quorum_tie_wrong",
    "quorum_lead1",
    "corroboration",
)

CELLS = (
    {"name": "independent_p55", "kind": "private", "n_agents": 12, "groups": 3, "accuracy": 0.55, "flip_p": 0.0},
    {"name": "independent_p70", "kind": "private", "n_agents": 12, "groups": 3, "accuracy": 0.70, "flip_p": 0.0},
    {"name": "independent_p90", "kind": "private", "n_agents": 12, "groups": 3, "accuracy": 0.90, "flip_p": 0.0},
    {"name": "shared_groups_p70", "kind": "shared_groups", "n_agents": 12, "groups": 3, "accuracy": 0.70, "flip_p": 0.45},
    {"name": "shared_bloc_p70", "kind": "shared_bloc", "n_agents": 12, "groups": 3, "accuracy": 0.70, "flip_p": 0.45},
    {"name": "shared_groups_n9", "kind": "shared_groups", "n_agents": 9, "groups": 3, "accuracy": 0.70, "flip_p": 0.45},
    {"name": "shared_groups_n15", "kind": "shared_groups", "n_agents": 15, "groups": 3, "accuracy": 0.70, "flip_p": 0.45},
)


def _rates(choices: list[int | None]) -> dict[str, float | None]:
    total = len(choices)
    false_commit = sum(choice == WRONG for choice in choices) / total
    correct_commit = sum(choice == CORRECT for choice in choices) / total
    abstain = sum(choice is None for choice in choices) / total
    decided = sum(choice is not None for choice in choices)
    conditional_false = None if decided == 0 else sum(choice == WRONG for choice in choices) / decided
    return {
        "false_commit": float(false_commit),
        "correct_commit": float(correct_commit),
        "abstain": float(abstain),
        "conditional_false_given_commitment": None if conditional_false is None else float(conditional_false),
    }


def run_cell(cell: dict[str, Any], seeds: list[int], cell_index: int) -> dict[str, Any]:
    sources = assign_sources(cell["kind"], cell["n_agents"], cell["groups"])
    by_policy: dict[str, list[int | None]] = {name: [] for name in POLICIES}
    for seed in seeds:
        rng = np.random.default_rng([232, seed, cell_index])
        bits = draw_bits(rng, sources, cell["accuracy"], cell["flip_p"])
        for name in POLICIES:
            by_policy[name].append(policy_choice(name, bits, sources, cell["groups"]))
    delivery_matches = by_policy["delivery_ack"] == by_policy["broadcast"]
    return {
        **cell,
        "source_count": int(len(np.unique(sources))),
        "seeds": seeds,
        "delivery_ack_decisions_equal_broadcast": bool(delivery_matches),
        "messages": {
            "broadcast": 1,
            "delivery_ack": 1 + cell["n_agents"],
            "majority_tie_wrong": cell["n_agents"],
            "majority_lead1": cell["n_agents"],
            "majority_lead4": cell["n_agents"],
            "quorum_tie_wrong": cell["groups"],
            "quorum_lead1": cell["groups"],
            "corroboration": cell["n_agents"],
        },
        "policies": {name: _rates(choices) for name, choices in by_policy.items()},
    }


def _cell_map(results: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {row["name"]: row for row in results}


def e232_hypotheses(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Comparisons declared with the grid. They do not select a new coordinator."""
    cells = _cell_map(results)
    independent = cells["independent_p70"]["policies"]
    shared = cells["shared_groups_p70"]["policies"]
    bloc = cells["shared_bloc_p70"]["policies"]
    h1 = (
        bloc["corroboration"]["false_commit"] < bloc["majority_lead1"]["false_commit"]
        and bloc["corroboration"]["abstain"] < 0.90
        and bloc["corroboration"]["correct_commit"] >= 0.5 * bloc["majority_lead1"]["correct_commit"]
    )
    h2 = independent["majority_lead1"]["false_commit"] < independent["broadcast"]["false_commit"]
    h3 = all(row["delivery_ack_decisions_equal_broadcast"] for row in results)
    h4 = shared["majority_tie_wrong"]["false_commit"] > shared["majority_lead1"]["false_commit"]
    return {
        "H1_corroboration_beats_majority_on_shared_bloc": {
            "supported": bool(h1),
            "rule": (
                "On shared_bloc_p70, corroboration false_commit is below majority_lead1, "
                "abstain is below 0.90, and correct_commit is at least half of majority_lead1."
            ),
        },
        "H2_majority_beats_broadcast_when_errors_are_independent": {
            "supported": bool(h2),
            "rule": "On independent_p70, majority_lead1 false_commit is below broadcast.",
        },
        "H3_delivery_ack_adds_no_evidence": {
            "supported": bool(h3),
            "rule": "delivery_ack chooses the sender bit on every seed. Extra messages do not change the decision.",
        },
        "H4_coding_a_tie_as_wrong_raises_false_commits": {
            "supported": bool(h4),
            "rule": "On shared_groups_p70, majority_tie_wrong false_commit is above majority_lead1.",
        },
        "comprehension_acknowledgement": "not_simulated",
        "accepted_as_architecture": False,
    }


def e232_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = E232_SEEDS if seeds is None else seeds
    results = [run_cell(cell, seeds, index) for index, cell in enumerate(CELLS)]
    return {
        "experiment_id": "E232",
        "status": "executed_not_accepted",
        "domain": "synthetic_evidence_policies",
        "empirical_honeybee_used": False,
        "replaces_e228_scores": False,
        "seeds": seeds,
        "seed_stream": "[232, seed, cell_index]",
        "option_coding": "1 is correct, 0 is a false commit, null is abstention",
        "responsibilities_under_test": {
            "delivery_acknowledgement": "delivery_ack",
            "comprehension_acknowledgement": "not_simulated",
            "evidence_corroboration": "corroboration",
            "decision_commitment": "majority, quorum, and corroboration commit or abstain",
        },
        "cells": results,
        "hypotheses": e232_hypotheses(results),
    }


def _observation_noise_std(sensor: float, truth: float) -> float:
    return NOISE_FLOOR + NOISE_SLOPE * abs(sensor - truth)


def _filter_noise_var(sensor: float, estimate: float) -> float:
    scale = NOISE_FLOOR + NOISE_SLOPE * abs(sensor - estimate)
    return scale ** 2


def _kalman_episode(seed: int, mode: str, steps: int, tau: float = PRIMARY_TAU, budget: int | None = None) -> dict[str, float]:
    rng = np.random.default_rng(seed)
    truth = 0.0
    sensor = 0.0
    estimate = 0.0
    variance = INITIAL_VARIANCE
    errors: list[float] = []
    ratios: list[float] = []
    covered = 0
    observations = 0
    for index in range(steps):
        truth = truth + float(rng.normal(0.0, PROCESS_STD))
        variance = variance + PROCESS_VAR
        report_std = float(np.sqrt(variance))
        noise_var = _filter_noise_var(sensor, estimate)
        posterior = variance * noise_var / (variance + noise_var)
        info_gain = report_std - float(np.sqrt(posterior))
        if mode == "always":
            take = True
        elif mode == "std_gate":
            take = report_std > tau
        elif mode == "value":
            take = info_gain > VALUE_COST
        elif mode == "first_k":
            take = index < int(budget)
        else:
            raise ValueError(mode)
        if take:
            noise_std = _observation_noise_std(sensor, truth)
            observation = truth + float(rng.normal(0.0, noise_std))
            gain = variance / (variance + noise_var)
            estimate = estimate + gain * (observation - estimate)
            variance = (1.0 - gain) * variance
            observations += 1
        sensor = sensor + SENSOR_GAIN * (estimate - sensor)
        error = estimate - truth
        errors.append(error ** 2)
        ratios.append((error ** 2) / variance)
        if abs(error) > CALIBRATION_Z * float(np.sqrt(variance)):
            covered += 1
    return {
        "rmse": float(np.sqrt(np.mean(errors))),
        "observations": float(observations),
        "variance_ratio_mean": float(np.mean(ratios)),
        "fraction_outside_1_96_std": covered / steps,
    }


def _summarize_episodes(rows: list[dict[str, float]]) -> dict[str, float]:
    def column(name: str) -> np.ndarray:
        return np.array([row[name] for row in rows], dtype=float)

    summary = {}
    for name in ("rmse", "observations", "variance_ratio_mean", "fraction_outside_1_96_std"):
        values = column(name)
        summary[f"{name}_mean"] = float(values.mean())
        summary[f"{name}_std"] = float(values.std(ddof=1)) if len(values) > 1 else 0.0
    return summary


def _voi_calibration(seed: int, steps: int) -> dict[str, float]:
    """Scored value-of-information loop, plus a ratio that treats the proxy as a std.

    The proxy is not a variance. The ratio is a misuse check.
    """
    rng = np.random.default_rng(seed)
    truth = 0.0
    sensor = 0.0
    estimate = 0.0
    uncertainty = 1.0
    errors: list[float] = []
    ratios: list[float] = []
    outside = 0
    observations = 0
    for _ in range(steps):
        truth = truth + float(rng.normal(0.0, 0.35))
        take_sample = uncertainty > 0.45
        if take_sample:
            noise = 0.12 + 0.85 * abs(sensor - truth)
            observation = truth + float(rng.normal(0.0, noise))
            estimate = 0.65 * estimate + 0.35 * observation
            uncertainty = 0.55 * uncertainty + 0.45 * abs(observation - estimate)
            observations += 1
            sensor = sensor + 0.7 * (estimate - sensor)
        else:
            uncertainty = min(2.5, uncertainty + 0.2)
        error = estimate - truth
        errors.append(error ** 2)
        ratios.append((error ** 2) / (uncertainty ** 2))
        if abs(error) > CALIBRATION_Z * uncertainty:
            outside += 1
    scored = _track_policy(seed, "value_of_information", steps=steps)
    rmse = float(np.sqrt(np.mean(errors)))
    if rmse != scored["rmse"] or float(observations) != scored["observations"]:
        raise RuntimeError(f"E233 reference copy diverged from the scored VoI policy at seed {seed}")
    return {
        "rmse": rmse,
        "observations": float(observations),
        "proxy_ratio_mean": float(np.mean(ratios)),
        "fraction_outside_1_96_proxy": outside / steps,
    }


def e233_suite(seeds: list[int] | None = None, steps: int = E227_STEPS) -> dict[str, Any]:
    seeds = list(E227_SEEDS) if seeds is None else seeds
    feedback = [_track_policy(seed, "feedback", steps=steps) for seed in seeds]
    feedback_rmse = float(np.mean([row["rmse"] for row in feedback]))
    if seeds == list(E227_SEEDS) and steps == E227_STEPS and feedback_rmse != SCORED_FEEDBACK_RMSE:
        raise RuntimeError("Feedback reference diverged from the scored E227 mean")
    arms: list[dict[str, Any]] = []

    def add(name: str, rows: list[dict[str, float]], *, primary: bool, notes: str) -> None:
        summary = _summarize_episodes(rows)
        meets_band = e233_cost_claim(summary["rmse_mean"], summary["observations_mean"])
        arms.append(
            {
                "name": name,
                "primary": primary,
                "notes": notes,
                "summary": summary,
                "meets_numeric_band": meets_band,
                "cost_claim": bool(meets_band and primary),
                "cost_claim_eligible": primary,
            }
        )

    add(
        "kalman_always",
        [_kalman_episode(seed, "always", steps) for seed in seeds],
        primary=False,
        notes="Predict every step, observe every step, move the sensor every step.",
    )
    for tau in TAU_GRID:
        add(
            f"kalman_std_{tau:.2f}",
            [_kalman_episode(seed, "std_gate", steps, tau=tau) for seed in seeds],
            primary=tau == PRIMARY_TAU,
            notes="Sample after the predict step when sqrt(variance) exceeds this tau. Tau 0.45 is the only arm eligible for the cost claim.",
        )
    add(
        "kalman_value",
        [_kalman_episode(seed, "value", steps) for seed in seeds],
        primary=False,
        notes="Sample when the expected drop in standard deviation exceeds the 0.12 noise floor.",
    )
    for budget in BUDGETS:
        add(
            f"kalman_first_{budget}",
            [_kalman_episode(seed, "first_k", steps, budget=budget) for seed in seeds],
            primary=False,
            notes="Observe the first K steps, then predict without observations. The sensor still moves.",
        )
    voi_rows = [_voi_calibration(seed, steps) for seed in seeds]
    primary = next(arm for arm in arms if arm["primary"])
    return {
        "experiment_id": "E233",
        "status": "executed_not_accepted",
        "domain": "synthetic_1d_tracking",
        "replaces_e227_scores": False,
        "biological_dataset": "not_used",
        "filter": {
            "state": "random walk, prediction leaves the mean unchanged and adds process variance 0.35**2",
            "initial_variance": INITIAL_VARIANCE,
            "measurement_variance_uses": "abs(sensor - estimate), never the hidden truth",
            "actual_observation_noise_uses": "abs(sensor - truth)",
            "sensor_moves": "every step, including steps with no observation",
        },
        "scored_feedback_rmse_mean": SCORED_FEEDBACK_RMSE,
        "recomputed_feedback_rmse_mean": feedback_rmse,
        "recomputed_feedback_observations_mean": float(np.mean([row["observations"] for row in feedback])),
        "cost_claim_rule": (
            "Only kalman_std_0.45 can support a cost claim, and only if its mean RMSE is at most "
            "1.05 times the scored feedback mean and its mean observation count is below 40. "
            "The tau grid and the budget grid are reported in full and are not a search."
        ),
        "rmse_limit": PROBE_RMSE_LIMIT,
        "primary_supported": bool(primary["cost_claim"]),
        "arms": arms,
        "scored_voi_proxy_treated_as_std": {
            "rmse_mean": float(np.mean([row["rmse"] for row in voi_rows])),
            "observations_mean": float(np.mean([row["observations"] for row in voi_rows])),
            "proxy_ratio_mean": float(np.mean([row["proxy_ratio_mean"] for row in voi_rows])),
            "fraction_outside_1_96_proxy_mean": float(np.mean([row["fraction_outside_1_96_proxy"] for row in voi_rows])),
            "interpretation": "The scored proxy is a smoothed residual, not a standard deviation. This ratio shows that misuse.",
        },
        "accepted_as_architecture": False,
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def write_proposed_results(root: Path) -> dict[str, str]:
    root = Path(root)
    written = {
        "e232": root / "experiments" / "E232" / "result.json",
        "e233": root / "experiments" / "E233" / "result.json",
    }
    _write_json(written["e232"], e232_suite())
    _write_json(written["e233"], e233_suite())
    return {key: str(path.relative_to(root)) for key, path in written.items()}
