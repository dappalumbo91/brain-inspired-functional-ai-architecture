"""Second writing of the E232 and E233 equations.

The numeric rules are the preregistered specification. This module does not
import the decision or filter functions in ``proposed.py``. The audit compares
the two writings. A match does not retune either experiment.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

# Frozen specification. These values are the ones fixed before E232 and E233 ran.
E232_SEEDS = list(range(40))
E233_SEEDS = list(range(20))
E233_STEPS = 40
CORRECT = 1
WRONG = 0
PROCESS_STD = 0.35
PROCESS_VAR = PROCESS_STD ** 2
NOISE_FLOOR = 0.12
NOISE_SLOPE = 0.85
SENSOR_GAIN = 0.7
INITIAL_VARIANCE = 1.0
PRIMARY_TAU = 0.45
VALUE_COST = NOISE_FLOOR
CALIBRATION_Z = 1.96
TAU_GRID = (0.25, 0.45, 0.70, 1.0)
BUDGETS = (10, 20, 30, 40)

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


def assign_sources(kind: str, n_agents: int, groups: int) -> list[int]:
    """Private agents, equal index blocks, or one leading bloc plus private tails."""
    if kind == "private":
        return list(range(n_agents))
    if kind == "shared_groups":
        width = n_agents // groups
        sources: list[int] = []
        for group in range(groups):
            start = group * width
            stop = n_agents if group == groups - 1 else (group + 1) * width
            sources.extend([group] * (stop - start))
        if len(sources) != n_agents:
            raise RuntimeError("group assignment did not cover every agent")
        return sources
    if kind == "shared_bloc":
        sources = list(range(n_agents))
        bloc = n_agents // 2
        for index in range(bloc):
            sources[index] = 0
        return sources
    raise ValueError(kind)


def draw_bits(rng: np.random.Generator, sources: list[int], accuracy: float, flip_p: float) -> list[int]:
    """One Bernoulli draw per agent, then one flip draw per source id in ascending order.

    The per-source draw is consumed even when the flip probability is zero, because
    that is the stream the scored experiment used.
    """
    draws = rng.random(len(sources))
    bits = [1 if float(draws[index]) < accuracy else 0 for index in range(len(sources))]
    for source in sorted(set(sources)):
        if float(rng.random()) < flip_p:
            bits = [1 - bit if sources[index] == source else bit for index, bit in enumerate(bits)]
    return bits


def majority_choice(bits: list[int], mode: str, lead: int = 1) -> int | None:
    ones = sum(bits)
    n_agents = len(bits)
    if mode == "tie_wrong":
        return 1 if ones > (n_agents / 2) else 0
    if mode != "lead":
        raise ValueError(mode)
    margin = (2 * ones) - n_agents
    if margin >= lead:
        return CORRECT
    if -margin >= lead:
        return WRONG
    return None


def _group_slices(n_agents: int, groups: int) -> list[tuple[int, int]]:
    width = n_agents // groups
    slices: list[tuple[int, int]] = []
    for group in range(groups):
        start = group * width
        stop = n_agents if group == groups - 1 else (group + 1) * width
        slices.append((start, stop))
    return slices


def quorum_choice(bits: list[int], groups: int, mode: str, lead: int = 1) -> int | None:
    votes = [majority_choice(bits[start:stop], mode, lead) for start, stop in _group_slices(len(bits), groups)]
    ones = sum(vote == CORRECT for vote in votes)
    zeros = sum(vote == WRONG for vote in votes)
    # With three groups this is a strict group majority. A later grid with four
    # or more groups would need its own tie rule; that grid was not scored.
    if ones >= 2:
        return CORRECT
    if zeros >= 2:
        return WRONG
    return None


def source_ballots(bits: list[int], sources: list[int]) -> dict[int, int | None]:
    ballots: dict[int, int | None] = {}
    for source in sorted(set(sources)):
        members = [bit for bit, owner in zip(bits, sources) if owner == source]
        ones = sum(members)
        zeros = len(members) - ones
        if ones > zeros:
            ballots[source] = CORRECT
        elif zeros > ones:
            ballots[source] = WRONG
        else:
            ballots[source] = None
    return ballots


def corroboration_choice(bits: list[int], sources: list[int]) -> int | None:
    """Commit when at least two source ballots agree and strictly outnumber the other side."""
    votes = [vote for vote in source_ballots(bits, sources).values() if vote is not None]
    ones = votes.count(CORRECT)
    zeros = votes.count(WRONG)
    if ones >= 2 and ones > zeros:
        return CORRECT
    if zeros >= 2 and zeros > ones:
        return WRONG
    return None


def policy_choice(name: str, bits: list[int], sources: list[int], groups: int) -> int | None:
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


def rates(choices: list[int | None]) -> dict[str, float | None]:
    total = len(choices)
    if total == 0:
        raise RuntimeError("rate denominator is zero")
    false_commit = sum(choice == WRONG for choice in choices) / total
    correct_commit = sum(choice == CORRECT for choice in choices) / total
    abstain = sum(choice is None for choice in choices) / total
    decided = sum(choice is not None for choice in choices)
    conditional = None if decided == 0 else sum(choice == WRONG for choice in choices) / decided
    return {
        "n": total,
        "false_n": sum(choice == WRONG for choice in choices),
        "correct_n": sum(choice == CORRECT for choice in choices),
        "abstain_n": sum(choice is None for choice in choices),
        "false_commit": float(false_commit),
        "correct_commit": float(correct_commit),
        "abstain": float(abstain),
        "conditional_false_given_commitment": None if conditional is None else float(conditional),
        "denominator": "seeds",
        "conditional_denominator": "commitments",
    }


def run_cell(cell: dict[str, Any], seeds: list[int], cell_index: int) -> dict[str, Any]:
    sources = assign_sources(cell["kind"], cell["n_agents"], cell["groups"])
    by_policy: dict[str, list[int | None]] = {name: [] for name in POLICIES}
    for seed in seeds:
        rng = np.random.default_rng([232, seed, cell_index])
        bits = draw_bits(rng, sources, cell["accuracy"], cell["flip_p"])
        for name in POLICIES:
            by_policy[name].append(policy_choice(name, bits, sources, cell["groups"]))
    return {
        "name": cell["name"],
        "source_count": len(set(sources)),
        "delivery_ack_decisions_equal_broadcast": by_policy["delivery_ack"] == by_policy["broadcast"],
        "policies": {name: rates(choices) for name, choices in by_policy.items()},
        "choices": by_policy,
    }


def e232_hypotheses(cells: list[dict[str, Any]]) -> dict[str, bool]:
    by_name = {row["name"]: row for row in cells}
    bloc = by_name["shared_bloc_p70"]["policies"]
    independent = by_name["independent_p70"]["policies"]
    shared = by_name["shared_groups_p70"]["policies"]
    h1 = (
        bloc["corroboration"]["false_commit"] < bloc["majority_lead1"]["false_commit"]
        and bloc["corroboration"]["abstain"] < 0.90
        and bloc["corroboration"]["correct_commit"] >= 0.5 * bloc["majority_lead1"]["correct_commit"]
    )
    h2 = independent["majority_lead1"]["false_commit"] < independent["broadcast"]["false_commit"]
    h3 = all(row["delivery_ack_decisions_equal_broadcast"] for row in cells)
    h4 = shared["majority_tie_wrong"]["false_commit"] > shared["majority_lead1"]["false_commit"]
    return {
        "H1_corroboration_beats_majority_on_shared_bloc": bool(h1),
        "H2_majority_beats_broadcast_when_errors_are_independent": bool(h2),
        "H3_delivery_ack_adds_no_evidence": bool(h3),
        "H4_coding_a_tie_as_wrong_raises_false_commits": bool(h4),
    }


def e232_grid(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = E232_SEEDS if seeds is None else seeds
    cells = [run_cell(cell, seeds, index) for index, cell in enumerate(CELLS)]
    return {"cells": cells, "hypotheses": e232_hypotheses(cells)}


def measurement_variance(sensor: float, estimate: float) -> float:
    """Filter measurement variance. The hidden truth is not an argument."""
    scale = NOISE_FLOOR + NOISE_SLOPE * abs(sensor - estimate)
    return scale * scale


def world_noise_std(sensor: float, truth: float) -> float:
    """Noise that generates the observation. This uses the hidden truth."""
    return NOISE_FLOOR + NOISE_SLOPE * abs(sensor - truth)


def acquisition_decision(
    mode: str,
    index: int,
    predicted_variance: float,
    sensor: float,
    estimate: float,
    tau: float,
    budget: int | None,
) -> tuple[bool, float, float]:
    """Decide from the predictive standard deviation and the filter's own R.

    Returned values are ``take``, filter measurement variance, and predictive std.
    """
    predicted_std = float(np.sqrt(predicted_variance))
    r_var = measurement_variance(sensor, estimate)
    hypothetical_posterior = predicted_variance * r_var / (predicted_variance + r_var)
    expected_std_drop = predicted_std - float(np.sqrt(hypothetical_posterior))
    if mode == "always":
        take = True
    elif mode == "std_gate":
        take = predicted_std > tau
    elif mode == "value":
        take = expected_std_drop > VALUE_COST
    elif mode == "first_k":
        take = index < int(budget)
    else:
        raise ValueError(mode)
    return take, r_var, predicted_std


def apply_update(estimate: float, predicted_variance: float, observation: float, r_var: float) -> tuple[float, float]:
    gain = predicted_variance / (predicted_variance + r_var)
    updated = estimate + gain * (observation - estimate)
    posterior = (1.0 - gain) * predicted_variance
    return updated, posterior


def move_sensor(sensor: float, estimate: float) -> float:
    return sensor + SENSOR_GAIN * (estimate - sensor)


def kalman_episode(
    seed: int,
    mode: str,
    steps: int = E233_STEPS,
    tau: float = PRIMARY_TAU,
    budget: int | None = None,
    *,
    collect: bool = False,
) -> dict[str, Any]:
    """Predict, then maybe observe, then move the sensor.

    The filter variance added at the predict step is ``PROCESS_STD ** 2``.
    The mean is left unchanged by the predict step. Calibration uses the
    variance after that predict and after an update when one happened.
    """
    rng = np.random.default_rng(seed)
    truth = 0.0
    sensor = 0.0
    estimate = 0.0
    variance = INITIAL_VARIANCE
    errors: list[float] = []
    ratios: list[float] = []
    outside = 0
    observations = 0
    order: list[str] = []
    gap_estimate = 0.0
    gap_truth = 0.0
    r_sum = 0.0
    true_var_sum = 0.0
    r_matches_estimate = 0
    r_differs_from_truth_model = 0
    for index in range(steps):
        truth = truth + float(rng.normal(0.0, PROCESS_STD))
        predicted_variance = variance + PROCESS_VAR
        take, r_var, _predicted_std = acquisition_decision(
            mode, index, predicted_variance, sensor, estimate, tau, budget
        )
        order.append("predict")
        order.append("decide")
        if abs(r_var - measurement_variance(sensor, estimate)) <= 0.0:
            r_matches_estimate += 1
        true_var = world_noise_std(sensor, truth) ** 2
        if abs(sensor - estimate) != abs(sensor - truth) and r_var != true_var:
            r_differs_from_truth_model += 1
        if collect:
            gap_estimate += abs(sensor - estimate)
            gap_truth += abs(sensor - truth)
            r_sum += r_var
            true_var_sum += true_var
        if take:
            order.append("observe")
            noise_std = world_noise_std(sensor, truth)
            observation = truth + float(rng.normal(0.0, noise_std))
            estimate, variance = apply_update(estimate, predicted_variance, observation, r_var)
            order.append("update")
            observations += 1
        else:
            order.append("skip")
            variance = predicted_variance
            order.append("no_update")
        sensor = move_sensor(sensor, estimate)
        order.append("move_sensor")
        error = estimate - truth
        errors.append(error ** 2)
        ratios.append((error ** 2) / variance)
        if abs(error) > CALIBRATION_Z * float(np.sqrt(variance)):
            outside += 1
    report: dict[str, Any] = {
        "rmse": float(np.sqrt(np.mean(errors))),
        "observations": float(observations),
        "variance_ratio_mean": float(np.mean(ratios)),
        "fraction_outside_1_96_std": outside / steps,
        "operation_prefix": order[:5],
        "r_matches_estimate_steps": r_matches_estimate,
        "steps_where_geometry_differs_and_r_ignores_truth": r_differs_from_truth_model,
        "steps": steps,
    }
    if collect:
        report["mean_abs_sensor_minus_estimate"] = gap_estimate / steps
        report["mean_abs_sensor_minus_truth"] = gap_truth / steps
        report["mean_filter_r"] = r_sum / steps
        report["mean_world_noise_variance"] = true_var_sum / steps
    return report


def summarize_episodes(rows: list[dict[str, Any]]) -> dict[str, float]:
    summary: dict[str, float] = {}
    for name in ("rmse", "observations", "variance_ratio_mean", "fraction_outside_1_96_std"):
        values = np.array([row[name] for row in rows], dtype=float)
        summary[f"{name}_mean"] = float(values.mean())
        summary[f"{name}_std"] = float(values.std(ddof=1)) if len(values) > 1 else 0.0
    return summary


def hand_first_step(seed: int) -> dict[str, float]:
    """One always-observe step written as arithmetic, for the independent check."""
    rng = np.random.default_rng(seed)
    truth = 0.0 + float(rng.normal(0.0, PROCESS_STD))
    predicted_variance = INITIAL_VARIANCE + PROCESS_VAR
    r_var = (NOISE_FLOOR + NOISE_SLOPE * abs(0.0 - 0.0)) ** 2
    noise_std = NOISE_FLOOR + NOISE_SLOPE * abs(0.0 - truth)
    observation = truth + float(rng.normal(0.0, noise_std))
    gain = predicted_variance / (predicted_variance + r_var)
    estimate = 0.0 + gain * (observation - 0.0)
    posterior = (1.0 - gain) * predicted_variance
    sensor = 0.0 + SENSOR_GAIN * (estimate - 0.0)
    return {
        "truth": truth,
        "observation": observation,
        "estimate": estimate,
        "variance": posterior,
        "sensor": sensor,
        "gain": gain,
        "r_var": r_var,
        "predict_std": math.sqrt(predicted_variance),
    }
