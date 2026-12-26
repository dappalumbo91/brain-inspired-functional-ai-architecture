"""Diagnostics for E227 and E228.

These functions do not replace the scored suites in studies.py.
Probes and ablations are labeled, one-shot, and written beside result.json.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from aia_research.hashing import sha256_file
from aia_research.studies import _agent_bits, _track_policy, e227_suite, e228_suite

# Constants copied from the scored tracker. Tests check the scored function
# still matches experiments/E227/result.json, so a silent edit here cannot
# move the original score.
PROCESS_STD = 0.35
VOI_THRESHOLD = 0.45
SKIP_GROWTH = 0.2
UNCERTAINTY_CAP = 2.5
SENSOR_GAIN = 0.7
OBS_NOISE_FLOOR = 0.12
OBS_NOISE_SLOPE = 0.85
ESTIMATE_KEEP = 0.65
ESTIMATE_GAIN = 0.35
SCORED_FEEDBACK_RMSE = 0.38720408880327495
PROBE_RMSE_LIMIT = SCORED_FEEDBACK_RMSE * 1.05
E227_SEEDS = list(range(20))
E228_SEEDS = list(range(40))
E227_STEPS = 40

# Frozen before any probe output was inspected. Do not edit after a run
# in order to make a probe pass.
PROBE_RULE = (
    "A probe supports a follow-up cost claim only if its mean RMSE is at most "
    "1.05 times the scored feedback mean RMSE and its mean observation count is "
    "below 40. A pass does not replace the scored value-of-information result."
)


def probe_succeeds(rmse_mean: float, observations_mean: float) -> bool:
    return bool(rmse_mean <= PROBE_RMSE_LIMIT and observations_mean < E227_STEPS)


def sample_decision_c(uncertainty: float, steps_since_sample: int) -> bool:
    """Probe C. Uses only the tracker constants, never the hidden truth.

    predicted tracking error = uncertainty + process_std * steps waited
    observation-cost bar = original threshold + observation-noise floor
    waiting forces a sample once accumulated process noise exceeds the original threshold
    """
    predicted = uncertainty + PROCESS_STD * steps_since_sample
    cost_bar = VOI_THRESHOLD + OBS_NOISE_FLOOR
    wait_forced = (PROCESS_STD * steps_since_sample) > VOI_THRESHOLD
    return bool(predicted > cost_bar or wait_forced)


def _summarize(rows: list[dict[str, float]]) -> dict[str, float]:
    rmse = np.array([row["rmse"] for row in rows], dtype=float)
    obs = np.array([row["observations"] for row in rows], dtype=float)
    return {
        "rmse_mean": float(rmse.mean()),
        "rmse_std": float(rmse.std(ddof=1)) if len(rmse) > 1 else 0.0,
        "observations_mean": float(obs.mean()),
        "observations_std": float(obs.std(ddof=1)) if len(obs) > 1 else 0.0,
    }


def _correct_uncertainty_update(seed: int, policy: str, steps: int = E227_STEPS) -> dict[str, Any]:
    """Literal copy of studies._track_policy, plus the fields the diagnosis reads.

    A test requires rmse and observation count to equal _track_policy.
    """
    rng = np.random.default_rng(seed)
    truth = 0.0
    sensor = 0.0
    estimate = 0.0
    uncertainty = 1.0
    errors: list[float] = []
    observations = 0
    steps_out: list[dict[str, float | bool | int]] = []
    for index in range(steps):
        truth = truth + float(rng.normal(0.0, 0.35))
        uncertainty_before = uncertainty
        estimate_before = estimate
        sensor_before = sensor
        take_sample = True
        if policy == "value_of_information":
            take_sample = uncertainty > 0.45
        if take_sample:
            noise = 0.12 + 0.85 * abs(sensor - truth)
            observation = truth + float(rng.normal(0.0, noise))
            estimate = 0.65 * estimate + 0.35 * observation
            uncertainty = 0.55 * uncertainty + 0.45 * abs(observation - estimate)
            observations += 1
            if policy in {"feedback", "value_of_information"}:
                sensor = sensor + 0.7 * (estimate - sensor)
        else:
            uncertainty = min(2.5, uncertainty + 0.2)
        errors.append((estimate - truth) ** 2)
        steps_out.append(
            {
                "step": index,
                "take_sample": bool(take_sample),
                "abs_error_before_update": float(abs(estimate_before - truth)),
                "sensor_gap_before": float(abs(sensor_before - truth)),
                "uncertainty_before": float(uncertainty_before),
                "sensor_unchanged": bool(sensor == sensor_before) if not take_sample else False,
            }
        )
    return {
        "rmse": float(np.sqrt(np.mean(errors))),
        "observations": float(observations),
        "steps": steps_out,
    }


def _skip_runs(flags: list[bool]) -> list[int]:
    runs: list[int] = []
    current = 0
    for took in flags:
        if took:
            if current:
                runs.append(current)
                current = 0
        else:
            current += 1
    if current:
        runs.append(current)
    return runs


def _mean(values: list[float]) -> float | None:
    if not values:
        return None
    return float(np.mean(values))


def diagnose_voi(seeds: list[int] | None = None, steps: int = E227_STEPS) -> dict[str, Any]:
    seeds = E227_SEEDS if seeds is None else seeds
    per_seed = []
    skip_error: list[float] = []
    sample_error: list[float] = []
    skip_gap: list[float] = []
    sample_gap: list[float] = []
    skip_uncertainty: list[float] = []
    sample_uncertainty: list[float] = []
    skipped_above = 0
    skip_count = 0
    uncertainty_when_skipped_above: list[float] = []
    run_lengths: list[int] = []
    sensor_frozen_on_skip = True
    for seed in seeds:
        traced = _correct_uncertainty_update(seed, "value_of_information", steps=steps)
        scored = _track_policy(seed, "value_of_information", steps=steps)
        if traced["rmse"] != scored["rmse"] or traced["observations"] != scored["observations"]:
            raise RuntimeError(f"VoI trace diverged from the scored function at seed {seed}")
        flags = [bool(step["take_sample"]) for step in traced["steps"]]
        runs = _skip_runs(flags)
        run_lengths.extend(runs)
        for step in traced["steps"]:
            if step["take_sample"]:
                sample_error.append(float(step["abs_error_before_update"]))
                sample_gap.append(float(step["sensor_gap_before"]))
                sample_uncertainty.append(float(step["uncertainty_before"]))
            else:
                skip_count += 1
                skip_error.append(float(step["abs_error_before_update"]))
                skip_gap.append(float(step["sensor_gap_before"]))
                skip_uncertainty.append(float(step["uncertainty_before"]))
                if not step["sensor_unchanged"]:
                    sensor_frozen_on_skip = False
                if float(step["abs_error_before_update"]) > VOI_THRESHOLD:
                    skipped_above += 1
                    uncertainty_when_skipped_above.append(float(step["uncertainty_before"]))
        per_seed.append(
            {
                "seed": seed,
                "rmse": traced["rmse"],
                "observations": traced["observations"],
                "skip_count": int(flags.count(False)),
                "max_skip_run": int(max(runs) if runs else 0),
            }
        )
    notes = [
        "The scored rule samples when uncertainty is greater than 0.45.",
        "On a sample, uncertainty becomes 0.55 times its previous value plus 0.45 times the absolute innovation. That is a smoothed absolute residual, not a process-noise variance.",
        "On a skip, uncertainty increases by 0.2, capped at 2.5. The truth's random-walk standard deviation is 0.35 and is not the increment.",
        "The sampling rule does not take predicted tracking error, a separate observation cost, or a wait limit other than that flat increment.",
        "The sensor moves only when a sample is taken. A skip leaves the sensor where it is while the truth keeps walking.",
    ]
    if sensor_frozen_on_skip and skip_count:
        notes.append("Across these seeds the sensor coordinate was unchanged on every skipped step.")
    if skip_count and skipped_above:
        notes.append(
            "Some skipped steps already had absolute tracking error above 0.45. "
            "The rule cannot respond to that error, because the error is not an input. "
            "The input is the uncertainty proxy, which is below 0.45 on every skip by construction."
        )
    if run_lengths and max(run_lengths) == 1:
        notes.append(
            "Every skip on these seeds lasted one step. Adding 0.2 to the proxy put the next step back above 0.45."
        )
    return {
        "analysis_id": "E227-F1-trace",
        "domain": "synthetic_1d_tracking",
        "seeds": seeds,
        "steps": steps,
        "scored_function": "aia_research.studies._track_policy",
        "trace_matches_scored_function": True,
        "what_the_policy_treats_as_valuable": {
            "sample_when": "uncertainty > 0.45",
            "uncertainty_on_sample": "0.55 * uncertainty + 0.45 * abs(observation - estimate)",
            "uncertainty_on_skip": "min(2.5, uncertainty + 0.2)",
            "actuation": "sensor += 0.7 * (estimate - sensor) only if a sample was taken",
            "quantities_absent_from_the_decision": [
                "predicted tracking error",
                "observation cost as its own term",
                "a wait penalty tied to the 0.35 process-noise scale",
                "the true tracking error",
            ],
        },
        "aggregate": {
            "skip_step_count": skip_count,
            "sample_step_count": len(sample_error),
            "mean_abs_error_on_skip": _mean(skip_error),
            "mean_abs_error_on_sample": _mean(sample_error),
            "mean_sensor_gap_on_skip": _mean(skip_gap),
            "mean_sensor_gap_on_sample": _mean(sample_gap),
            "mean_uncertainty_on_skip": _mean(skip_uncertainty),
            "mean_uncertainty_on_sample": _mean(sample_uncertainty),
            "skipped_steps_with_abs_error_above_0_45": skipped_above,
            "fraction_of_skips_with_abs_error_above_0_45": (
                None if skip_count == 0 else skipped_above / skip_count
            ),
            "mean_uncertainty_on_those_skips": _mean(uncertainty_when_skipped_above),
            "sensor_frozen_on_every_skip": sensor_frozen_on_skip,
            "skip_run_count": len(run_lengths),
            "skip_run_length_mean": _mean([float(item) for item in run_lengths]),
            "skip_run_length_max": None if not run_lengths else int(max(run_lengths)),
        },
        "per_seed": per_seed,
        "notes": notes,
    }


def _probe_loop(seed: int, kind: str, steps: int) -> dict[str, float]:
    rng = np.random.default_rng(seed)
    truth = 0.0
    sensor = 0.0
    estimate = 0.0
    uncertainty = 1.0
    errors: list[float] = []
    observations = 0
    steps_since_sample = 0
    for _ in range(steps):
        truth = truth + float(rng.normal(0.0, PROCESS_STD))
        if kind == "A_actuate_on_skip":
            take_sample = uncertainty > VOI_THRESHOLD
        elif kind == "B_process_std_growth":
            take_sample = uncertainty > VOI_THRESHOLD
        elif kind == "C_predicted_error_cost_wait":
            take_sample = sample_decision_c(uncertainty, steps_since_sample)
        else:
            raise ValueError(kind)
        if take_sample:
            noise = OBS_NOISE_FLOOR + OBS_NOISE_SLOPE * abs(sensor - truth)
            observation = truth + float(rng.normal(0.0, noise))
            estimate = ESTIMATE_KEEP * estimate + ESTIMATE_GAIN * observation
            uncertainty = 0.55 * uncertainty + 0.45 * abs(observation - estimate)
            observations += 1
            steps_since_sample = 0
            sensor = sensor + SENSOR_GAIN * (estimate - sensor)
        else:
            growth = PROCESS_STD if kind == "B_process_std_growth" else SKIP_GROWTH
            uncertainty = min(UNCERTAINTY_CAP, uncertainty + growth)
            steps_since_sample += 1
            if kind in {"A_actuate_on_skip", "C_predicted_error_cost_wait"}:
                sensor = sensor + SENSOR_GAIN * (estimate - sensor)
        errors.append((estimate - truth) ** 2)
    return {"rmse": float(np.sqrt(np.mean(errors))), "observations": float(observations)}


PROBE_SPECS = (
    {
        "id": "A_actuate_on_skip",
        "factors_changed": ["actuation continues on a skip"],
        "factors_held": ["sample when uncertainty > 0.45", "skip growth +0.2"],
        "question": "Does moving the sensor while refusing a sample keep the feedback error band at a lower observation count?",
    },
    {
        "id": "B_process_std_growth",
        "factors_changed": ["on a skip, uncertainty grows by the 0.35 process-noise standard deviation"],
        "factors_held": ["sample when uncertainty > 0.45", "sensor moves only on a sample"],
        "question": "Does replacing the flat +0.2 growth with the known process-noise scale change the cost result?",
    },
    {
        "id": "C_predicted_error_cost_wait",
        "factors_changed": [
            "sample when predicted error exceeds 0.45 + 0.12, or when 0.35 * steps waited exceeds 0.45",
            "sensor also moves on a skip",
        ],
        "factors_held": ["on a skip the stored uncertainty still grows by 0.2", "no retune after the run"],
        "question": "Can one frozen rule that names predicted error, uncertainty, observation cost, and waiting meet the predeclared band?",
    },
)


def run_voi_probes(seeds: list[int] | None = None, steps: int = E227_STEPS) -> dict[str, Any]:
    seeds = E227_SEEDS if seeds is None else seeds
    results = []
    for spec in PROBE_SPECS:
        rows = [_probe_loop(seed, spec["id"], steps) for seed in seeds]
        summary = _summarize(rows)
        results.append(
            {
                **spec,
                "summary": summary,
                "predeclared_pass": probe_succeeds(summary["rmse_mean"], summary["observations_mean"]),
                "replaces_scored_voi": False,
            }
        )
    return {
        "analysis_id": "E227-F1-probes",
        "predeclared_rule": PROBE_RULE,
        "scored_feedback_rmse_mean": SCORED_FEEDBACK_RMSE,
        "rmse_limit": PROBE_RMSE_LIMIT,
        "observation_limit_exclusive": E227_STEPS,
        "iteration": "not_performed",
        "probes": results,
    }


def diagnose_e227(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = E227_SEEDS if seeds is None else seeds
    scored = e227_suite(seeds, steps=E227_STEPS)
    return {
        "analysis_id": "E227-F1",
        "scored_run_unchanged": True,
        "scored_summary": scored["summary"],
        "scored_support_left_as_recorded": {
            "feedback_lower_mean_rmse_than_passive": bool(
                scored["summary"]["feedback"]["rmse_mean"] < scored["summary"]["passive"]["rmse_mean"]
            ),
            "voi_lower_cost_without_higher_rmse": bool(
                scored["summary"]["value_of_information"]["observations_mean"]
                < scored["summary"]["feedback"]["observations_mean"]
                and scored["summary"]["value_of_information"]["rmse_mean"]
                <= scored["summary"]["feedback"]["rmse_mean"] * 1.05
            ),
        },
        "trace": diagnose_voi(seeds),
        "probes": run_voi_probes(seeds),
    }


def decide_from_bits(bits: np.ndarray, groups: int) -> dict[str, Any]:
    """Decision rules copied from e228_suite. Best option is coded 1."""
    n_agents = int(len(bits))
    votes = bits.astype(int)
    ack_sum = int(np.sum(votes))
    ack_choice = int(ack_sum > (n_agents / 2))
    group_size = n_agents // groups
    group_rows = []
    for group in range(groups):
        start = group * group_size
        stop = n_agents if group == groups - 1 else (group + 1) * group_size
        group_sum = int(np.sum(bits[start:stop]))
        size = stop - start
        vote = int(group_sum > (size / 2))
        group_rows.append(
            {
                "sum": group_sum,
                "size": size,
                "vote": vote,
                "tie": bool(group_sum * 2 == size),
            }
        )
    group_votes = [row["vote"] for row in group_rows]
    if group_votes.count(1) >= 2:
        quorum_choice: int | None = 1
        abstain = 0
    elif group_votes.count(0) >= 2:
        quorum_choice = 0
        abstain = 0
    else:
        quorum_choice = None
        abstain = 1
    return {
        "broadcast_choice": int(bits[0]),
        "ack_sum": ack_sum,
        "ack_choice": ack_choice,
        "ack_tie": bool(ack_sum * 2 == n_agents),
        "groups": group_rows,
        "quorum_choice": quorum_choice,
        "quorum_abstain": abstain,
    }


def _world(seed: int, n_agents: int, groups: int, accuracy: float, bias_wrong_p: float) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    private = rng.random(n_agents) < accuracy
    bits = private.astype(int)
    group_size = n_agents // groups
    flips: list[bool] = []
    for group in range(groups):
        flipped = bool(rng.random() < bias_wrong_p)
        flips.append(flipped)
        if flipped:
            start = group * group_size
            stop = n_agents if group == groups - 1 else (group + 1) * group_size
            bits[start:stop] = 1 - bits[start:stop]
    decision = decide_from_bits(bits, groups)
    reference = _agent_bits(np.random.default_rng(seed), n_agents, groups, accuracy, bias_wrong_p)
    if not np.array_equal(bits, reference):
        raise RuntimeError(f"bit generator diverged at seed {seed}")
    return {"bits": bits, "flips": flips, "decision": decision}


def _rate(rows: list[dict[str, Any]], key: str) -> float:
    return float(np.mean([row[key] for row in rows]))


def _policy_row(decision: dict[str, Any]) -> dict[str, int]:
    quorum = decision["quorum_choice"]
    return {
        "broadcast_false_commit": int(decision["broadcast_choice"] == 0),
        "ack_false_commit": int(decision["ack_choice"] == 0),
        "ack_tie": int(decision["ack_tie"]),
        "ack_false_and_tie": int(decision["ack_choice"] == 0 and decision["ack_tie"]),
        "quorum_false_commit": int(quorum == 0),
        "quorum_abstain": int(decision["quorum_abstain"]),
        "quorum_correct": int(quorum == 1),
        "broadcast_correct": int(decision["broadcast_choice"] == 1),
        "ack_correct": int(decision["ack_choice"] == 1),
    }


def diagnose_e228(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = E228_SEEDS if seeds is None else seeds
    scored = e228_suite(seeds)
    original_rows = []
    flip_counts = []
    group_vote_when_flipped = []
    group_vote_when_not = []
    group_tie_count = 0
    group_vote_count = 0
    quorum_false_with_a_tie = 0
    quorum_false = 0
    individual_wrong = []
    group_outcomes = {
        "flipped": {"tie": 0, "wrong_majority": 0, "correct": 0},
        "unflipped": {"tie": 0, "wrong_majority": 0, "correct": 0},
    }
    for seed in seeds:
        world = _world(seed, 12, 3, 0.7, 0.45)
        decision = world["decision"]
        # Pair the scored suite's means with this replay through the shared generator.
        original_rows.append(_policy_row(decision))
        flip_counts.append(sum(world["flips"]))
        individual_wrong.append(float(np.mean(world["bits"] == 0)))
        for flipped, group in zip(world["flips"], decision["groups"]):
            group_vote_count += 1
            bucket = group_outcomes["flipped" if flipped else "unflipped"]
            if group["tie"]:
                group_tie_count += 1
                bucket["tie"] += 1
            elif group["vote"] == 1:
                bucket["correct"] += 1
            else:
                bucket["wrong_majority"] += 1
            target = group_vote_when_flipped if flipped else group_vote_when_not
            target.append(group["vote"])
        if decision["quorum_choice"] == 0:
            quorum_false += 1
            if any(group["tie"] for group in decision["groups"]):
                quorum_false_with_a_tie += 1
    replay_means = {key: _rate(original_rows, key) for key in original_rows[0]}
    for key in ("broadcast_false_commit", "ack_false_commit", "quorum_false_commit"):
        if replay_means[key] != scored["means"][key]:
            raise RuntimeError(f"E228 replay diverged on {key}")
    bias_off_rows = []
    for seed in seeds:
        world = _world(seed, 12, 3, 0.7, 0.0)
        bias_off_rows.append(_policy_row(world["decision"]))
    odd_rows = []
    for seed in seeds:
        world = _world(seed, 15, 3, 0.7, 0.45)
        odd_rows.append(_policy_row(world["decision"]))
    ack_false = sum(row["ack_false_commit"] for row in original_rows)
    ack_false_ties = sum(row["ack_false_and_tie"] for row in original_rows)
    notes = [
        "Delayed feedback is absent. Every vote is applied in the same draw that created it.",
        "Sender incentives are absent. Broadcast is agent 0's bit. There is no payoff and no choice to withhold.",
        "Correlated evidence is present. Each group inverts all of its bits with probability 0.45.",
        "The acknowledgement rule is a strict majority. With 12 agents, a 6-6 tie is coded as option 0, the wrong option.",
        "Each group has 4 agents. A 2-2 group is coded as option 0 by the same strict comparison.",
        "The bias-off ablation keeps 12 agents and the same generator, so it is paired with the original private bits. The flip coins are still drawn and then ignored because the probability is 0.",
        "The odd-size ablation uses 15 agents and 3 groups of 5, so an integer tie cannot occur. It consumes a different number of random values, so it is not paired with the original worlds.",
        "Neither ablation is written into experiments/E228/result.json.",
    ]
    bias_broadcast = _rate(bias_off_rows, "broadcast_false_commit")
    bias_ack = _rate(bias_off_rows, "ack_false_commit")
    bias_quorum = _rate(bias_off_rows, "quorum_false_commit")
    odd_broadcast = _rate(odd_rows, "broadcast_false_commit")
    odd_ack = _rate(odd_rows, "ack_false_commit")
    odd_quorum = _rate(odd_rows, "quorum_false_commit")
    if bias_ack < replay_means["ack_false_commit"] and bias_quorum < replay_means["quorum_false_commit"]:
        notes.append(
            "Removing the group flip, and changing nothing else, lowers both receiver-policy false-commit rates. "
            "Under this simulator the correlated flip is sufficient to make those policies worse than they are without it."
        )
    else:
        notes.append(
            "Removing the group flip did not lower both receiver-policy false-commit rates. "
            "Correlation is not a sufficient account of the gap in this diagnostic."
        )
    if bias_ack < bias_broadcast:
        notes.append(
            "On those paired worlds, acknowledgement's false-commit rate is below broadcast. "
            "The correlated flip is what puts acknowledgement above broadcast in the scored run."
        )
    else:
        notes.append(
            "On those paired worlds, acknowledgement's false-commit rate is still at or above broadcast. "
            "Removing the flip does not by itself explain acknowledgement's loss."
        )
    if bias_quorum < bias_broadcast:
        notes.append("On those paired worlds, quorum's false-commit rate is also below broadcast.")
    else:
        notes.append(
            "On those paired worlds, quorum's false-commit rate is not below broadcast. "
            "Removing the flip lowers quorum's error and still leaves it at least as high as one-sender broadcast."
        )
    if odd_ack < odd_broadcast and odd_quorum < odd_broadcast:
        notes.append(
            "With groups of five, so a tie cannot be coded as option 0, both receiver policies have a lower false-commit rate than broadcast. "
            "That ablation still contains the correlated flip, and its draws are not the original worlds."
        )
    else:
        notes.append(
            "With groups of five, a tie cannot be coded as option 0, and the correlated flip remains. "
            "The receiver policies still do not both beat broadcast. The tie rule is not required for that failure."
        )
    if ack_false and ack_false_ties:
        notes.append(
            f"{ack_false_ties} of {ack_false} acknowledgement false commits are 6-6 ties coded as option 0."
        )
    if ack_false and ack_false_ties == 0:
        notes.append("No acknowledgement false commit on these seeds is a 6-6 tie. The tie rule does not explain those errors.")
    return {
        "analysis_id": "E228-F1-mechanism",
        "domain": "synthetic_receiver_policies",
        "empirical_honeybee_used": False,
        "scored_means_left_as_recorded": {
            "broadcast_false_commit": scored["means"]["broadcast_false_commit"],
            "ack_false_commit": scored["means"]["ack_false_commit"],
            "quorum_false_commit": scored["means"]["quorum_false_commit"],
        },
        "replay_matches_scored_means": True,
        "original_decomposition": {
            "seeds": seeds,
            "n_agents": 12,
            "groups": 3,
            "mean_groups_flipped": float(np.mean(flip_counts)),
            "mean_individual_wrong_rate": float(np.mean(individual_wrong)),
            "expected_individual_wrong_rate": 0.7 * 0.45 + 0.3 * 0.55,
            "ack_false_commits": int(ack_false),
            "ack_false_commits_that_are_ties": int(ack_false_ties),
            "group_votes": group_vote_count,
            "group_votes_that_are_ties": group_tie_count,
            "group_outcomes": group_outcomes,
            "mean_group_vote_when_flipped": _mean([float(item) for item in group_vote_when_flipped]),
            "mean_group_vote_when_not_flipped": _mean([float(item) for item in group_vote_when_not]),
            "quorum_false_commits": quorum_false,
            "quorum_false_commits_with_at_least_one_tied_group": quorum_false_with_a_tie,
        },
        "ablation_bias_off": {
            "label": "one_factor_paired",
            "bias_wrong_p": 0.0,
            "n_agents": 12,
            "groups": 3,
            "false_commit_means": {
                "broadcast": bias_broadcast,
                "ack": bias_ack,
                "quorum": bias_quorum,
            },
            "adopted": False,
        },
        "ablation_odd_groups": {
            "label": "one_factor_unpaired_because_the_generator_consumes_more_uniforms",
            "bias_wrong_p": 0.45,
            "n_agents": 15,
            "groups": 3,
            "false_commit_means": {
                "broadcast": odd_broadcast,
                "ack": odd_ack,
                "quorum": odd_quorum,
            },
            "adopted": False,
        },
        "notes": notes,
    }


def _bee_column(columns: list[Any]) -> Any | None:
    for column in columns:
        if str(column).strip().lower().replace(" ", "") == "beeid":
            return column
    return None


def _colony_column(columns: list[Any]) -> Any | None:
    for column in columns:
        if str(column).strip().lower() == "colony":
            return column
    return None


def column_roles(name: str) -> list[str]:
    lowered = name.lower()
    roles: list[str] = []
    if any(token in lowered for token in ("dance floor", "audience", "adult bees", "young bees", "bees on comb", "total bees")):
        roles.append("audience_or_colony_composition")
    if any(token in lowered for token in ("returning", "forager", "dancing propensity", "follower")):
        roles.append("recruitment")
    if any(token in lowered for token in ("waggle", "return phase", "return run", "return duration", "trophall", "peak area", "divergence")):
        roles.append("signaling")
    if any(token in lowered for token in ("nest-site", "nest site", "swarm")):
        roles.append("nest_site_selection")
    return roles


def _sample_key(sheet_name: str) -> str | None:
    lowered = " ".join(sheet_name.split()).lower()
    if lowered.startswith("exp 1"):
        return "1"
    if lowered.startswith("exp 2") or lowered.startswith("exp2"):
        return "2"
    if lowered.startswith("ctrl 1"):
        return "Ctrl 1"
    if lowered.startswith("ctrl 2"):
        return "Ctrl 2"
    if lowered.startswith("ctrl 3"):
        return "Ctrl 3"
    if lowered.startswith("ctrl 4"):
        return "Ctrl 4"
    if lowered.startswith("ctrl image"):
        return "Ctrl 4-image"
    return None


def _experiment_label(value: Any) -> str:
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def parse_sample_sizes(frame: pd.DataFrame) -> list[dict[str, Any]]:
    columns = list(frame.columns)
    if len(columns) < 4:
        return []
    experiment, description, colony, bees = columns[:4]
    current_experiment = None
    current_description = None
    rows = []
    for _, record in frame.iterrows():
        if pd.notna(record[experiment]):
            current_experiment = _experiment_label(record[experiment])
            current_description = None if pd.isna(record[description]) else str(record[description])
        if pd.isna(record[colony]):
            continue
        stated = None if pd.isna(record[bees]) else float(record[bees])
        rows.append(
            {
                "experiment": current_experiment,
                "description": current_description,
                "colony": str(record[colony]).strip(),
                "stated_bees": stated,
            }
        )
    return rows


def _sheet_summary(name: str, frame: pd.DataFrame) -> dict[str, Any]:
    if frame.empty and len(frame.columns) == 0:
        return {
            "name": name,
            "rows": 0,
            "colony_column": None,
            "bee_column": None,
            "note": "empty sheet",
            "colonies": [],
        }
    colony_col = _colony_column(list(frame.columns))
    bee_col = _bee_column(list(frame.columns))
    role_map = {str(column): column_roles(str(column)) for column in frame.columns}
    summary: dict[str, Any] = {
        "name": name,
        "rows": int(len(frame)),
        "columns": [str(column) for column in frame.columns],
        "column_roles": {key: value for key, value in role_map.items() if value},
        "colony_column": None if colony_col is None else str(colony_col),
        "bee_column": None if bee_col is None else str(bee_col),
        "bee_identity": "absent" if bee_col is None else "nested_in_colony",
        "colonies": [],
    }
    if colony_col is None:
        summary["note"] = "no colony column"
        return summary
    for colony, sub in frame.groupby(colony_col, dropna=False):
        entry: dict[str, Any] = {
            "colony": None if pd.isna(colony) else str(colony),
            "rows": int(len(sub)),
        }
        if bee_col is not None:
            labels = sub[bee_col].dropna().astype(str)
            counts = labels.value_counts()
            entry["unique_bees"] = int(labels.nunique())
            repeated = counts[counts > 1]
            entry["bees_observed_more_than_once"] = [
                {"bee_id": str(bee_id), "rows": int(times)} for bee_id, times in repeated.items()
            ]
        means = {}
        for column in frame.columns:
            if column == colony_col or not pd.api.types.is_numeric_dtype(frame[column]):
                continue
            numeric = pd.to_numeric(sub[column], errors="coerce")
            if numeric.notna().sum() == 0:
                continue
            means[str(column)] = float(numeric.mean())
        entry["numeric_means"] = means
        summary["colonies"].append(entry)
    summary["colonies"].sort(key=lambda item: str(item["colony"]))
    return summary


def _conflicts(sample_rows: list[dict[str, Any]], sheets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    stated: dict[str, dict[str, float | None]] = {}
    for row in sample_rows:
        stated.setdefault(str(row["experiment"]), {})[str(row["colony"])] = row["stated_bees"]
    found: list[dict[str, Any]] = []
    for sheet in sheets:
        key = _sample_key(str(sheet["name"]))
        if key is None or not sheet.get("colonies"):
            continue
        compare = "Ctrl 4" if key == "Ctrl 4-image" else key
        table = stated.get(compare, {})
        present = {str(item["colony"]) for item in sheet["colonies"]}
        for item in sheet["colonies"]:
            colony = str(item["colony"])
            if colony not in table:
                found.append(
                    {
                        "type": "colony_label_not_in_sample_sizes_table",
                        "sheet": sheet["name"],
                        "colony": colony,
                        "sample_experiment": compare,
                        "resolution": "unresolved",
                    }
                )
                continue
            stated_bees = table[colony]
            unique = item.get("unique_bees")
            if unique is not None and stated_bees is not None and float(unique) != float(stated_bees):
                found.append(
                    {
                        "type": "unique_bee_count_differs_from_sample_sizes",
                        "sheet": sheet["name"],
                        "colony": colony,
                        "unique_bees": unique,
                        "stated_bees": stated_bees,
                        "resolution": "unresolved",
                    }
                )
            if unique is None and stated_bees is not None and float(item["rows"]) != float(stated_bees):
                found.append(
                    {
                        "type": "no_bee_id_so_row_count_is_not_a_bee_count",
                        "sheet": sheet["name"],
                        "colony": colony,
                        "rows": item["rows"],
                        "stated_bees": stated_bees,
                        "resolution": "unresolved",
                    }
                )
        for colony in sorted(table):
            if colony not in present:
                found.append(
                    {
                        "type": "stated_colony_absent_from_sheet",
                        "sheet": sheet["name"],
                        "colony": colony,
                        "sample_experiment": compare,
                        "resolution": "unresolved",
                    }
                )
    return found


def _question_block(sheets: list[dict[str, Any]], role: str) -> dict[str, Any]:
    covered = []
    for sheet in sheets:
        columns = [name for name, roles in sheet.get("column_roles", {}).items() if role in roles]
        if not columns:
            continue
        colony_means = []
        for colony in sheet.get("colonies", []):
            kept = {column: colony["numeric_means"][column] for column in columns if column in colony.get("numeric_means", {})}
            if kept:
                colony_means.append({"colony": colony["colony"], "rows": colony["rows"], "means": kept})
        covered.append(
            {
                "sheet": sheet["name"],
                "columns": columns,
                "colony_count": len(sheet.get("colonies", [])),
                "colony_means": colony_means,
            }
        )
    return {
        "role": role,
        "sheets": covered,
        "confirmatory_difference": False,
        "reason": (
            "Colony means are a description of the labels on each sheet. "
            "Bees and trials sit inside those labels. No confirmatory test was computed."
        ),
    }


def analyze_honeybee_workbook(path: Path) -> dict[str, Any]:
    path = Path(path)
    book = pd.ExcelFile(path)
    sample_frame = pd.read_excel(book, sheet_name="Sample sizes table")
    sample_rows = parse_sample_sizes(sample_frame)
    sheets = []
    for name in book.sheet_names:
        if name == "Sample sizes table":
            continue
        sheets.append(_sheet_summary(name, pd.read_excel(book, sheet_name=name)))
    conflicts = _conflicts(sample_rows, sheets)
    nest_columns = [
        column
        for sheet in sheets
        for column, roles in sheet.get("column_roles", {}).items()
        if "nest_site_selection" in roles
    ]
    return {
        "analysis_id": "E228-F1-colony",
        "path": "data/raw/D21/Results_Final_030426.xlsx",
        "sha256": sha256_file(path),
        "byte_length": path.stat().st_size,
        "experimental_unit": "Colony",
        "nesting": "When a sheet has a bee identifier, that identifier is nested in Colony. Rows are not colonies.",
        "confirmatory_statistics": "not_computed",
        "synthetic_policies_used_as_input": False,
        "dataset": {
            "what_the_sheets_contain": "Audience, waggle-dance, removal-control, and volatile measurements, with a sample-sizes table.",
            "nest_site_selection": "absent",
            "nest_site_columns": nest_columns,
            "dryad_nest_site_file": "not_acquired",
        },
        "sample_sizes_table": sample_rows,
        "sheet_count_including_sample_sizes_and_empty": len(book.sheet_names),
        "sheets": sheets,
        "conflicts_left_unresolved": conflicts,
        "questions": {
            "audience_or_colony_composition": _question_block(sheets, "audience_or_colony_composition"),
            "recruitment": _question_block(sheets, "recruitment"),
            "signaling": _question_block(sheets, "signaling"),
            "nest_site_selection": {
                "present": bool(nest_columns),
                "supports_a_nest_site_claim": False,
                "reason": "No nest-site column is in this workbook. The Dryad nest-site zip was not acquired.",
            },
        },
        "reading": (
            "Colony is the independent unit. Bee identifiers, where the sheet has them, are nested in a colony. "
            "The sample-sizes table and the data sheets disagree where the conflict list says so, and those disagreements stay unresolved. "
            "Columns for audience composition, recruitment, and signaling are present, so those topics can be described at the colony grain. "
            "Three colony labels and nested rows do not support a confirmatory claim that colonies differ. "
            "Nest-site selection is not in this file."
        ),
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def assert_scored_files_match(root: Path) -> None:
    root = Path(root)
    e227 = json.loads((root / "experiments" / "E227" / "result.json").read_text(encoding="utf-8"))
    fresh = e227_suite(E227_SEEDS, steps=E227_STEPS)
    for policy in ("passive", "feedback", "value_of_information"):
        for key in ("rmse_mean", "observations_mean"):
            recorded = e227["suite"]["summary"][policy][key]
            if fresh["summary"][policy][key] != recorded:
                raise RuntimeError(f"E227 scored {policy} {key} changed: {fresh['summary'][policy][key]} vs {recorded}")
    e228 = json.loads((root / "experiments" / "E228" / "result.json").read_text(encoding="utf-8"))
    replay = e228_suite(E228_SEEDS)
    for key in ("broadcast_false_commit", "ack_false_commit", "quorum_false_commit"):
        if replay["means"][key] != e228["synthetic"]["means"][key]:
            raise RuntimeError(f"E228 scored {key} changed")


def write_followup_artifacts(root: Path) -> dict[str, str]:
    root = Path(root)
    assert_scored_files_match(root)
    written = {
        "e227": root / "experiments" / "E227" / "voi_diagnosis.json",
        "e228_colony": root / "experiments" / "E228" / "colony_analysis.json",
        "e228_mechanism": root / "experiments" / "E228" / "false_commit_diagnosis.json",
    }
    _write_json(written["e227"], diagnose_e227())
    _write_json(written["e228_colony"], analyze_honeybee_workbook(root / "data" / "raw" / "D21" / "Results_Final_030426.xlsx"))
    _write_json(written["e228_mechanism"], diagnose_e228())
    assert_scored_files_match(root)
    return {key: str(path.relative_to(root)) for key, path in written.items()}
