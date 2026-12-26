"""E252 through E256. Rules fixed before the suites are interpreted.

Nothing here is installed in the runtime. E244 through E251 are not rescored.

E252 repeats the RQ-002 decision on fixed observation values and changes only
the provenance record. Abstention has a declared cost. Strict accuracy and
the error rate among committed decisions are stored separately.

E253 crosses three site conditions with the three E251 inhibition arms.
Parameters are the E242 and E251 values. No arm is required to select the
better site, and no overall score combines the conditions.

E254 audits the E246 particle update and repeats it at 32, 128, and 512
particles, plus a bootstrap filter that resamples. The E246 slopes stay the
recorded choices. Calibration is reported and is not a pass rule.

E255 adds a majority-class baseline under declared label distributions.
Beating that baseline is required only on the unforced successor task.

E256 recomputes lane autocorrelation after a trend and a common mode, and
searches trace text for a measurement convention. No edges and no voltage
rewrite are produced.
"""

from __future__ import annotations

import io
import math
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from aia_research.condition_experiments import (
    BRIER_MARGIN,
    E242_RECORDED_QUORUM_MEAN,
    FIRST_DANCE_CYCLE,
    P_STOP_SIGNAL,
    PRIMARY_SEEDS,
    SCHEDULE_QUALITIES,
    TRIALS_PER_SEED,
    WORLD_SLOPES,
    _CASES,
    _FIELD_COST,
    _decide,
    _trajectory,
    generate_case,
    run_scheduled_trial,
)
from aia_research.data_experiments import (
    D04_EXPECTED_SHA,
    D19_EXPECTED_SHA,
    D19_MEMBER_TABLE,
    classical_membrane_mV,
)
from aia_research.followup_extensions import (
    ALPHABET,
    BASE_FIDELITY,
    BASE_WALK,
    BASE_WINDOW,
    D04_ZIP,
    D19_ZIP,
    FEATURE_DIM,
    RETENTION_STEPS,
    TRAIN_STEPS,
    _features,
    _lag1,
    _update,
)
from aia_research.followup_models import (
    CALIBRATION_Z,
    INITIAL_VARIANCE,
    NOISE_FLOOR,
    PROCESS_STD,
    TRACK_STEPS,
)
from aia_research.hashing import sha256_file
from aia_research.signals import inspect_chara_zip

# E252. The abstention cost is declared here and is not searched after the run.
ABSTAIN_COST = 0.25
COMMIT_PAYOFF = 1.0
FALSE_COMMIT_COST = 1.0
PROBABILITY_CLIP = 1e-6
ECE_BINS = 5
E252_ARMS = ("blind", "source", "dependency", "full")
E252_REGIMES = (
    "complete",
    "missing",
    "misleading_independent",
    "misleading_merged",
    "incorrect_parent",
)
E252_PRIMARY_STREAM = 252
E252_HELDOUT_STREAM = 2520

# E253. Qualities and open times are a new cross of conditions, not a refit.
E253_CONDITIONS = {
    "equal_simultaneous": {"id": 1, "qualities": (0.7, 0.7), "discover_at": (0, 0)},
    "unequal_simultaneous": {"id": 2, "qualities": SCHEDULE_QUALITIES, "discover_at": (0, 0)},
    "late_better": {"id": 3, "qualities": SCHEDULE_QUALITIES, "discover_at": (0, 8)},
}
E253_ARMS = ("none", "indiscriminate", "targeted")
E253_PRIMARY_STREAM = 253
E253_HELDOUT_STREAM = 2530

# E254. Slopes are the recorded E246 choices. They are not selected again.
E246_RECORDED_SLOPES = {"specified": 0.75, "mismatched": 1.5}
PARTICLE_COUNTS = (32, 128, 512)
PARTICLE_ALGORITHMS = ("collapsed", "carried")
VARIANCE_FLOOR = 1e-8
E254_PRIMARY_STREAM = 254
E254_HELDOUT_STREAM = 2540

# E255. The unforced task is the only place the majority margin is a rule.
ZERO_PROBABILITIES = (0.25, 0.40, 0.55, 0.70, 0.85)
MAJORITY_MARGIN = 0.08
E255_PRIMARY_STREAM = 255
E255_HELDOUT_STREAM = 2550

# E256. Header tokens that would state a convention. "mv" is not used: it is
# a substring that numeric rows can contain without stating a unit.
CONVENTION_TOKENS = ("offset", "kcl", "classical", "convention")
SCAN_LINE_LIMIT = 100
SCAN_BYTE_LIMIT = 2_000_000


def _corrupt(observations: list[dict[str, Any]], regime: str) -> list[dict[str, Any]]:
    """Copy the values. Change only provenance fields."""
    rows = [dict(obs) for obs in observations]
    if regime == "complete":
        return rows
    if regime == "missing":
        for index, obs in enumerate(rows):
            obs["parent_id"] = None
            obs["dependency"] = "unspecified"
            obs["group_id"] = 1000 + index
        return rows
    if regime == "misleading_independent":
        for index, obs in enumerate(rows):
            obs["source_id"] = 1000 + index
            obs["parent_id"] = None
            obs["dependency"] = "independent"
            obs["group_id"] = 1000 + index
        return rows
    if regime == "misleading_merged":
        for obs in rows:
            obs["parent_id"] = None
            obs["dependency"] = "correlated"
            obs["group_id"] = 7
        return rows
    if regime == "incorrect_parent":
        for obs in rows:
            obs["parent_id"] = -1
            obs["dependency"] = "action_influenced"
        return rows
    raise KeyError(regime)


def _clip_probability(probability: float) -> float:
    return min(1.0 - PROBABILITY_CLIP, max(PROBABILITY_CLIP, probability))


def _ece(probabilities: list[float], outcomes: list[int]) -> float | None:
    if not probabilities:
        return None
    total = 0.0
    count = len(probabilities)
    for bin_index in range(ECE_BINS):
        left = bin_index / ECE_BINS
        right = (bin_index + 1) / ECE_BINS
        chosen = []
        for probability, outcome in zip(probabilities, outcomes):
            if bin_index == ECE_BINS - 1:
                inside = left <= probability <= right
            else:
                inside = left <= probability < right
            if inside:
                chosen.append((probability, outcome))
        if not chosen:
            continue
        mean_probability = sum(item[0] for item in chosen) / len(chosen)
        mean_outcome = sum(item[1] for item in chosen) / len(chosen)
        total += (len(chosen) / count) * abs(mean_probability - mean_outcome)
    return float(total)


def _empty_risk() -> dict[str, Any]:
    return {
        "n": 0,
        "correct": 0,
        "abstain": 0,
        "commits": 0,
        "false_commits": 0,
        "brier": 0.0,
        "log_loss": 0.0,
        "utility": 0.0,
        "fields": 0.0,
        "accepted": 0.0,
        "probabilities": [],
        "outcomes": [],
    }


def _add_risk(bucket: dict[str, Any], latent: int, decision: dict[str, Any]) -> None:
    probability = _clip_probability(float(decision["probability"]))
    committed = decision["decision"] is not None
    correct = decision["decision"] == latent
    false_commit = committed and decision["decision"] != latent
    bucket["n"] += 1
    bucket["correct"] += int(correct)
    bucket["abstain"] += int(not committed)
    bucket["commits"] += int(committed)
    bucket["false_commits"] += int(false_commit)
    bucket["brier"] += (float(decision["probability"]) - latent) ** 2
    bucket["log_loss"] += -(latent * math.log(probability) + (1 - latent) * math.log(1.0 - probability))
    if correct and committed:
        bucket["utility"] += COMMIT_PAYOFF
    elif false_commit:
        bucket["utility"] -= FALSE_COMMIT_COST
    else:
        bucket["utility"] -= ABSTAIN_COST
    bucket["fields"] += decision["fields_read"]
    bucket["accepted"] += len(decision["accepted"])
    bucket["probabilities"].append(float(decision["probability"]))
    bucket["outcomes"].append(int(latent))


def _finish_risk(bucket: dict[str, Any]) -> dict[str, Any]:
    count = max(bucket["n"], 1)
    commits = bucket["commits"]
    selective = None if commits == 0 else bucket["false_commits"] / commits
    return {
        "trials": bucket["n"],
        "strict_accuracy": bucket["correct"] / count,
        "coverage": bucket["commits"] / count,
        "selective_risk": selective,
        "committed_accuracy": None if selective is None else 1.0 - selective,
        "false_commit_rate": bucket["false_commits"] / count,
        "abstention": bucket["abstain"] / count,
        "brier": bucket["brier"] / count,
        "log_loss": bucket["log_loss"] / count,
        "utility": bucket["utility"] / count,
        "calibration_ece": _ece(bucket["probabilities"], bucket["outcomes"]),
        "mean_fields_read": bucket["fields"] / count,
        "mean_likelihood_terms": bucket["accepted"] / count,
    }


def _e252_block(stream: int, seeds: list[int]) -> dict[str, Any]:
    packed: dict[str, Any] = {}
    missing_dependency_matches = True
    false_independent_matches = True
    false_parent_accepts_none = True
    merged_drops_rows = True
    complete_source_matches = {"independent": True, "correlated": True, "action": True}
    for case in _CASES:
        packed[case] = {}
        buckets = {regime: {arm: _empty_risk() for arm in E252_ARMS} for regime in E252_REGIMES}
        for seed in seeds:
            rng = np.random.default_rng([stream, seed, _CASES[case]])
            for _trial in range(TRIALS_PER_SEED):
                latent, clean = generate_case(rng, case)
                for regime in E252_REGIMES:
                    observations = _corrupt(clean, regime)
                    if [row["value"] for row in observations] != [row["value"] for row in clean]:
                        raise RuntimeError("provenance corruption changed an observation value")
                    decided = {arm: _decide(observations, arm) for arm in E252_ARMS}
                    if regime == "missing":
                        if decided["dependency"]["probability"] != decided["blind"]["probability"] or decided["dependency"]["decision"] != decided["blind"]["decision"]:
                            missing_dependency_matches = False
                    if regime == "misleading_independent":
                        for arm in ("source", "dependency", "full"):
                            same = decided[arm]["probability"] == decided["blind"]["probability"] and decided[arm]["decision"] == decided["blind"]["decision"]
                            if not same:
                                false_independent_matches = False
                    if regime == "incorrect_parent" and decided["dependency"]["accepted"]:
                        false_parent_accepts_none = False
                    if regime == "misleading_merged" and len(decided["dependency"]["accepted"]) >= len(decided["blind"]["accepted"]):
                        merged_drops_rows = False
                    if regime == "complete" and case in complete_source_matches:
                        same = decided["source"]["decision"] == decided["blind"]["decision"] and decided["source"]["probability"] == decided["blind"]["probability"]
                        if not same:
                            complete_source_matches[case] = False
                    for arm in E252_ARMS:
                        _add_risk(buckets[regime][arm], latent, decided[arm])
        for regime in E252_REGIMES:
            packed[case][regime] = {arm: _finish_risk(buckets[regime][arm]) for arm in E252_ARMS}
    packed["structure"] = {
        "missing_dependency_matches_blind": missing_dependency_matches,
        "false_independent_matches_blind": false_independent_matches,
        "incorrect_parent_dependency_accepts_nothing": false_parent_accepts_none,
        "merged_dependency_accepts_fewer_rows": merged_drops_rows,
        "complete_source_matches_blind": complete_source_matches,
    }
    return packed


def _gap(block: dict[str, Any], case: str, arm: str) -> float:
    return block[case]["complete"]["blind"]["brier"] - block[case]["complete"][arm]["brier"]


def e252_hypotheses(primary: dict[str, Any], heldout: dict[str, Any]) -> dict[str, Any]:
    def metrics_present(block: dict[str, Any]) -> bool:
        for case in _CASES:
            for regime in E252_REGIMES:
                for arm in E252_ARMS:
                    row = block[case][regime][arm]
                    required = ("brier", "log_loss", "coverage", "selective_risk", "false_commit_rate", "utility", "strict_accuracy", "calibration_ece")
                    if any(name not in row for name in required):
                        return False
                    if row["trials"] <= 0 or row["calibration_ece"] is None:
                        return False
        return True

    def complete_hierarchy(block: dict[str, Any]) -> bool:
        duplicate = all(_gap(block, "duplicate", arm) >= BRIER_MARGIN for arm in ("source", "dependency", "full"))
        correlated = _gap(block, "correlated", "dependency") >= BRIER_MARGIN and _gap(block, "correlated", "full") >= BRIER_MARGIN
        action = _gap(block, "action", "dependency") >= BRIER_MARGIN and _gap(block, "action", "full") >= BRIER_MARGIN
        independent = all(_gap(block, "independent", arm) == 0.0 for arm in E252_ARMS)
        source_limits = block["structure"]["complete_source_matches_blind"]["correlated"] and block["structure"]["complete_source_matches_blind"]["action"]
        return duplicate and correlated and action and independent and source_limits

    erased = all(
        block["structure"]["missing_dependency_matches_blind"] and block["structure"]["false_independent_matches_blind"]
        for block in (primary, heldout)
    )
    distinct = all(
        block["structure"]["incorrect_parent_dependency_accepts_nothing"] and block["structure"]["merged_dependency_accepts_fewer_rows"]
        for block in (primary, heldout)
    )
    costs_declared = ABSTAIN_COST == 0.25 and FALSE_COMMIT_COST == 1.0 and COMMIT_PAYOFF == 1.0
    return {
        "H1_risk_and_coverage_are_stored_beside_strict_accuracy": {
            "supported": metrics_present(primary) and metrics_present(heldout) and costs_declared and distinct,
            "evidence_label": "implementation_verification",
            "rule": "Every cell stores Brier, log loss, probability calibration, coverage, selective risk, false-commit rate, utility, and strict accuracy. Abstention costs 0.25, a false commit costs 1, and a correct commit pays 1. Those costs were not fit on E244. A false action label makes dependency accept nothing. A false shared-group label makes dependency accept fewer rows than the value-only arm.",
        },
        "H2_complete_provenance_keeps_the_recorded_hierarchy": {
            "supported": complete_hierarchy(primary) and complete_hierarchy(heldout),
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "On an intact record, source, dependency, and full reduce duplicate Brier by at least 0.02. Dependency and full do the same for correlated errors and action echoes. Source matches the value-only arm on correlated errors and action echoes. Independent sources match exactly. Both blocks. Strict accuracy is not this rule.",
        },
        "H3_missing_or_falsely_independent_provenance_removes_the_gain": {
            "supported": erased,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "When dependency marks are removed and source ids stay in place, dependency matches the value-only decision. Source identity can still see a repeated source. When every row is relabeled as its own independent source, source, dependency, and full match the value-only decision. Both blocks. The observation values are unchanged.",
        },
    }


def e252_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else list(seeds)
    primary = _e252_block(E252_PRIMARY_STREAM, seeds)
    heldout = _e252_block(E252_HELDOUT_STREAM, seeds)
    hypotheses = e252_hypotheses(primary, heldout)
    synthetic = all(item["supported"] for item in hypotheses.values() if item["evidence_label"] == "synthetic_mechanism_evidence")
    implementation = all(item["supported"] for item in hypotheses.values() if item["evidence_label"] == "implementation_verification")
    corrupted = {}
    for case in _CASES:
        corrupted[case] = {}
        for regime in ("misleading_merged", "incorrect_parent"):
            corrupted[case][regime] = {}
            for block_name, block in (("primary", primary), ("heldout", heldout)):
                blind = block[case][regime]["blind"]["brier"]
                corrupted[case][regime][block_name] = {
                    arm: {
                        "brier_gap_versus_blind": blind - block[case][regime][arm]["brier"],
                        "brier_improved_by_margin": blind - block[case][regime][arm]["brier"] >= BRIER_MARGIN,
                        "utility": block[case][regime][arm]["utility"],
                        "coverage": block[case][regime][arm]["coverage"],
                        "selective_risk": block[case][regime][arm]["selective_risk"],
                        "false_commit_rate": block[case][regime][arm]["false_commit_rate"],
                        "strict_accuracy": block[case][regime][arm]["strict_accuracy"],
                    }
                    for arm in E252_ARMS
                }
    return {
        "experiment_id": "E252",
        "follows": "E244",
        "research_question": "RQ-002",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "adds_a_loop": False,
        "parameters_adjusted_after_results": False,
        "replaces_e244_scores": False,
        "further_investigation_justified_by_preregistered_gaps": synthetic,
        "evidence_labels": {
            "implementation_verification": "established" if implementation else "not_established",
            "synthetic_mechanism_evidence": "established" if synthetic else "not_established",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "comparison": (
            "Each trial draws one latent and one value list. Five provenance records are then attached to those same values. "
            "Complete keeps the E244 fields. Missing clears parent, dependency, and group. "
            "Misleading independent gives every row its own source and calls it independent. "
            "Misleading merged assigns every row to one correlated group and leaves source ids in place. "
            "Incorrect parent marks every row as influenced by an action. "
            "Strict accuracy counts an abstention as incorrect. Selective risk is the error rate among committed decisions. "
            "The utility uses the declared costs and is not maximized over alternative costs. "
            "A gain on a false record is reported and is not required."
        ),
        "constants": {
            "abstain_cost": ABSTAIN_COST,
            "false_commit_cost": FALSE_COMMIT_COST,
            "commit_payoff": COMMIT_PAYOFF,
            "brier_margin": BRIER_MARGIN,
            "ece_bins": ECE_BINS,
            "trials_per_seed": TRIALS_PER_SEED,
            "field_cost": {arm: _FIELD_COST[arm] for arm in E252_ARMS},
        },
        "seeds": seeds,
        "primary_stream": E252_PRIMARY_STREAM,
        "heldout_stream": E252_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "corrupted_record_report": corrupted,
        "hypotheses": hypotheses,
    }


def _quality_match(selected: int | None, qualities: tuple[float, ...]) -> bool | None:
    if selected is None:
        return None
    best = max(qualities)
    return abs(qualities[selected] - best) <= 1e-12


def _e253_summary(rows: list[dict[str, Any]], qualities: tuple[float, ...]) -> dict[str, Any]:
    moves = [row for row in rows if row["implementation_site"] is not None]
    quorums = [row for row in rows if row["quorum_time"] is not None]
    matched = [row for row in moves if _quality_match(row["implementation_site"], qualities)]
    selected_quality = [qualities[row["implementation_site"]] for row in moves]
    site_fraction = []
    for site in range(len(qualities)):
        if not moves:
            site_fraction.append(None)
        else:
            site_fraction.append(sum(row["implementation_site"] == site for row in moves) / len(moves))
    def mean(values: list[float]) -> float | None:
        if not values:
            return None
        return float(np.mean(values))

    return {
        "trials": len(rows),
        "move_fraction": len(moves) / len(rows) if rows else 0.0,
        "no_move_fraction": 1.0 - (len(moves) / len(rows) if rows else 0.0),
        "quorum_fraction": len(quorums) / len(rows) if rows else 0.0,
        "no_quorum_fraction": 1.0 - (len(quorums) / len(rows) if rows else 0.0),
        "mean_quorum_time": mean([float(row["quorum_time"]) for row in quorums]),
        "mean_move_time": mean([float(row["implementation_time"]) for row in moves]),
        "mean_selected_quality": mean(selected_quality),
        "accuracy_given_move": None if not moves else len(matched) / len(moves),
        "move_site_fraction": site_fraction,
        "quorum_before_late_dance_fraction": float(np.mean([row["quorum_before_late_dance"] for row in rows])) if rows else 0.0,
        "stop_signal_events": int(sum(row["stop_signal_events"] for row in rows)),
        "same_site_stops": int(sum(row["same_site_stops"] for row in rows)),
        "cross_site_stops": int(sum(row["cross_site_stops"] for row in rows)),
        "late_open": rows[0]["late_open"] if rows else None,
        "first_possible_late_dance": rows[0]["first_possible_late_dance"] if rows else None,
    }


def _e253_block(stream: int, seeds: list[int]) -> dict[str, Any]:
    packed: dict[str, Any] = {}
    for name, spec in E253_CONDITIONS.items():
        packed[name] = {}
        for arm_index, arm in enumerate(E253_ARMS):
            rows = []
            for seed in seeds:
                rng = np.random.default_rng([stream, seed, spec["id"], arm_index + 1])
                rows.append(run_scheduled_trial(rng, spec["qualities"], spec["discover_at"], inhibition=arm))
            packed[name][arm] = _e253_summary(rows, spec["qualities"])
    return packed


def e253_hypotheses(primary: dict[str, Any], heldout: dict[str, Any]) -> dict[str, Any]:
    declared = {
        "equal_simultaneous": ((0.7, 0.7), (0, 0)),
        "unequal_simultaneous": (SCHEDULE_QUALITIES, (0, 0)),
        "late_better": (SCHEDULE_QUALITIES, (0, 8)),
    }
    conditions_match = all(
        E253_CONDITIONS[name]["qualities"] == declared[name][0] and E253_CONDITIONS[name]["discover_at"] == declared[name][1]
        for name in declared
    )
    fields = (
        "move_fraction",
        "no_move_fraction",
        "mean_selected_quality",
        "mean_quorum_time",
        "mean_move_time",
        "no_quorum_fraction",
        "accuracy_given_move",
        "quorum_before_late_dance_fraction",
    )
    stored = all(name in block[condition][arm] for block in (primary, heldout) for condition in E253_CONDITIONS for arm in E253_ARMS for name in fields)
    late_separated = all(
        block["late_better"][arm]["late_open"] == 8 and block["late_better"][arm]["first_possible_late_dance"] == 13 and "mean_move_time" in block["late_better"][arm]
        for block in (primary, heldout)
        for arm in E253_ARMS
    )
    equal_open = all(block["equal_simultaneous"][arm]["late_open"] == 0 for block in (primary, heldout) for arm in E253_ARMS)
    return {
        "H1_three_site_conditions_and_three_inhibition_arms_stay_declared": {
            "supported": conditions_match and equal_open and P_STOP_SIGNAL == 0.30 and FIRST_DANCE_CYCLE == 5,
            "evidence_label": "implementation_verification",
            "rule": "Equal sites are 0.7 and 0.7 and open together. Unequal sites are 0.4 and 0.9 and open together. The better site in the third condition opens at cycle 8. Arms are none, indiscriminate, and targeted. The attempt rate stays 0.30. It was not fit on E245 or E251.",
        },
        "H2_each_condition_stores_move_quality_time_and_conditional_accuracy": {
            "supported": stored,
            "evidence_label": "implementation_verification",
            "rule": "Every cell stores the move probability, the no-move probability, the mean quality of the selected site, quorum time, move time, the probability of missing quorum, and accuracy among the trials that move. Accuracy among moves is null when no trial moves. No fraction has a minimum.",
        },
        "H3_the_late_condition_keeps_quorum_time_separate_from_the_move": {
            "supported": late_separated,
            "evidence_label": "implementation_verification",
            "rule": "The late condition records the fraction of trials whose quorum precedes the first possible late dance, and it records the move time beside that fraction. The anchor remains the E242 mean quorum of 5.30, which sits before cycle 8. Choosing the eventual best site is not this rule.",
        },
    }


def e253_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else list(seeds)
    primary = _e253_block(E253_PRIMARY_STREAM, seeds)
    heldout = _e253_block(E253_HELDOUT_STREAM, seeds)
    hypotheses = e253_hypotheses(primary, heldout)
    implementation = all(item["supported"] for item in hypotheses.values() if item["evidence_label"] == "implementation_verification")
    return {
        "experiment_id": "E253",
        "follows": "E251",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "parameters_adjusted_after_results": False,
        "replaces_e238_scores": False,
        "replaces_e245_scores": False,
        "replaces_e251_scores": False,
        "better_site_is_not_a_pass_rule": True,
        "conditions_are_not_combined_into_one_score": True,
        "speed_comparison": "unresolved",
        "evidence_labels": {
            "implementation_verification": "established" if implementation else "not_established",
            "synthetic_mechanism_evidence": "not_applicable",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "comparison": (
            "The three inhibition arms are crossed with three site conditions. "
            "Equal quality asks about deadlock, and a tie in true quality is not a better-site error. "
            "Unequal quality with a shared open time asks about recruitment. "
            "A better site that opens at cycle 8 asks about timing. "
            "Quorum time and move time stay separate. "
            "Accuracy among moving trials is stored beside the fraction of trials that do not move. "
            "Seeley et al. 2012, PMID 22157081, remains the reference for cross-inhibition. Its rates were not copied. "
            "Myerscough 2003 remains the reference for separating dance cessation from leaving a site. Her coefficients were not copied. "
            f"The placement anchor is the E242 delayed quorum mean of {E242_RECORDED_QUORUM_MEAN}."
        ),
        "citation": {
            "targeted_cross_inhibition": "Seeley et al. 2012, PMID 22157081",
            "dance_aging_reference": "Myerscough, Proc R Soc B 270:577-582, 2003",
            "rates_copied": False,
            "attempt_rate_source": "E238 P_STOP 0.30, not refit on E245 or E251",
        },
        "conditions": {
            name: {"qualities": list(spec["qualities"]), "discover_at": list(spec["discover_at"])}
            for name, spec in E253_CONDITIONS.items()
        },
        "seeds": seeds,
        "primary_stream": E253_PRIMARY_STREAM,
        "heldout_stream": E253_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
    }


def _likelihood_weights(draw: np.ndarray, observation: float, sensor: float, slope: float) -> np.ndarray:
    """State-dependent Gaussian likelihood. The 2π term cancels when the weights are normalized."""
    scales = np.maximum(NOISE_FLOOR + slope * np.abs(sensor - draw), 1e-6)
    log_weight = -0.5 * ((observation - draw) / scales) ** 2 - np.log(scales)
    log_weight -= np.max(log_weight)
    weight = np.exp(log_weight)
    total = float(np.sum(weight))
    if total <= 0.0:
        return np.full(draw.shape, 1.0 / draw.size)
    return weight / total


def _systematic_resample(particles: np.ndarray, weight: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    count = particles.size
    positions = (np.arange(count) + float(rng.random())) / count
    cumulative = np.cumsum(weight)
    indexes = np.searchsorted(cumulative, positions, side="left")
    return particles[np.clip(indexes, 0, count - 1)]


def _collapsed_step(
    state: dict[str, float],
    observation: float,
    sensor: float,
    slope: float,
    rng: np.random.Generator,
    count: int,
) -> dict[str, float]:
    """The E246 update at a chosen count. The cloud is discarded after the step."""
    predicted = state["variance"] + PROCESS_STD ** 2
    width = math.sqrt(predicted) if predicted > 0.0 else 0.0
    draw = rng.normal(state["mean"], width, size=count) if width > 0.0 else np.full(count, state["mean"])
    weight = _likelihood_weights(draw, observation, sensor, slope)
    mean = float(np.sum(weight * draw))
    variance = max(float(np.sum(weight * (draw - mean) ** 2)), VARIANCE_FLOOR)
    state["mean"] = mean
    state["variance"] = variance
    ess = 1.0 / float(np.sum(weight * weight))
    return {"ess": ess, "max_weight": float(np.max(weight)), "resampled": False}


def _carried_step(
    particles: np.ndarray,
    observation: float,
    sensor: float,
    slope: float,
    rng: np.random.Generator,
) -> tuple[np.ndarray, dict[str, float], float, float]:
    """Bootstrap filter. Process noise, the same likelihood, then a systematic resample on every step."""
    predicted = particles + rng.normal(0.0, PROCESS_STD, size=particles.size)
    weight = _likelihood_weights(predicted, observation, sensor, slope)
    mean = float(np.sum(weight * predicted))
    variance = max(float(np.sum(weight * (predicted - mean) ** 2)), VARIANCE_FLOOR)
    ess = 1.0 / float(np.sum(weight * weight))
    resampled = _systematic_resample(predicted, weight, rng)
    return resampled, {"ess": ess, "max_weight": float(np.max(weight)), "resampled": True}, mean, variance


def _score_particle_arm(
    rows: list[tuple[float, float, float]],
    slope: float,
    rng: np.random.Generator,
    count: int,
    algorithm: str,
) -> dict[str, float]:
    squared = []
    variances = []
    outside = []
    ess = []
    max_weight = []
    if algorithm == "collapsed":
        state = {"mean": 0.0, "variance": INITIAL_VARIANCE}
        for truth, sensor, observation in rows:
            stats = _collapsed_step(state, observation, sensor, slope, rng, count)
            error = state["mean"] - truth
            squared.append(error * error)
            variances.append(state["variance"])
            outside.append(abs(error) > CALIBRATION_Z * math.sqrt(state["variance"]))
            ess.append(stats["ess"] / count)
            max_weight.append(stats["max_weight"])
    elif algorithm == "carried":
        particles = rng.normal(0.0, math.sqrt(INITIAL_VARIANCE), size=count)
        for truth, sensor, observation in rows:
            particles, stats, mean, variance = _carried_step(particles, observation, sensor, slope, rng)
            error = mean - truth
            squared.append(error * error)
            variances.append(variance)
            outside.append(abs(error) > CALIBRATION_Z * math.sqrt(variance))
            ess.append(stats["ess"] / count)
            max_weight.append(stats["max_weight"])
    else:
        raise KeyError(algorithm)
    return {
        "rmse": float(np.sqrt(np.mean(squared))),
        "variance_ratio": float(np.mean(np.array(squared) / np.array(variances))),
        "outside": float(np.mean(outside)),
        "mean_ess_fraction": float(np.mean(ess)),
        "mean_max_weight": float(np.mean(max_weight)),
    }


def _e254_block(stream: int, seeds: list[int]) -> dict[str, Any]:
    packed = {}
    for world_name, world_slope in WORLD_SLOPES.items():
        world_id = 1 if world_name == "specified" else 2
        slope = E246_RECORDED_SLOPES[world_name]
        collected = {
            algorithm: {count: [] for count in PARTICLE_COUNTS}
            for algorithm in PARTICLE_ALGORITHMS
        }
        for seed in seeds:
            rows = _trajectory(np.random.default_rng([stream, seed, world_id, 0]), world_slope)
            for algorithm_index, algorithm in enumerate(PARTICLE_ALGORITHMS):
                for count in PARTICLE_COUNTS:
                    filter_rng = np.random.default_rng([stream, seed, world_id, algorithm_index + 1, count])
                    collected[algorithm][count].append(_score_particle_arm(rows, slope, filter_rng, count, algorithm))
        estimators = {}
        for algorithm in PARTICLE_ALGORITHMS:
            estimators[algorithm] = {}
            for count in PARTICLE_COUNTS:
                rows_out = collected[algorithm][count]
                ratio = float(np.mean([row["variance_ratio"] for row in rows_out]))
                estimators[algorithm][str(count)] = {
                    "particle_count": count,
                    "rmse": float(np.mean([row["rmse"] for row in rows_out])),
                    "variance_ratio": ratio,
                    "outside": float(np.mean([row["outside"] for row in rows_out])),
                    "mean_ess_fraction": float(np.mean([row["mean_ess_fraction"] for row in rows_out])),
                    "mean_max_weight": float(np.mean([row["mean_max_weight"] for row in rows_out])),
                    "within_0.25_of_one": abs(ratio - 1.0) < 0.25,
                    "receives_truth": False,
                    "resource_updates": TRACK_STEPS * count,
                    "resamples_every_step": algorithm == "carried",
                }
        packed[world_name] = {"world_slope": world_slope, "estimated_slope": slope, "estimators": estimators}
    return packed


def e254_hypotheses(primary: dict[str, Any], heldout: dict[str, Any]) -> dict[str, Any]:
    def cells():
        for block in (primary, heldout):
            for world in WORLD_SLOPES:
                for algorithm in PARTICLE_ALGORITHMS:
                    for count in PARTICLE_COUNTS:
                        yield block[world]["estimators"][algorithm][str(count)]

    audit_holds = (
        E246_RECORDED_SLOPES == {"specified": 0.75, "mismatched": 1.5}
        and PARTICLE_COUNTS == (32, 128, 512)
        and 0.85 not in E246_RECORDED_SLOPES.values()
        and 1.40 not in E246_RECORDED_SLOPES.values()
    )
    shared_rules = all(cell["receives_truth"] is False and cell["resource_updates"] == TRACK_STEPS * cell["particle_count"] for cell in cells())
    resample_flag = all(
        block[world]["estimators"]["collapsed"][str(count)]["resamples_every_step"] is False
        and block[world]["estimators"]["carried"][str(count)]["resamples_every_step"] is True
        for block in (primary, heldout)
        for world in WORLD_SLOPES
        for count in PARTICLE_COUNTS
    )
    slopes_fixed = all(block[world]["estimated_slope"] == E246_RECORDED_SLOPES[world] for block in (primary, heldout) for world in WORLD_SLOPES)
    return {
        "H1_the_audit_and_the_three_counts_use_shared_data_and_no_truth": {
            "supported": audit_holds and shared_rules and resample_flag and slopes_fixed,
            "evidence_label": "implementation_verification",
            "rule": (
                "The collapsed arm redraws from the predictive Gaussian and does not resample. "
                "Its likelihood is the state-dependent Gaussian, stabilized by subtracting the max log weight, and it does not receive the truth. "
                "Posterior variance is the weighted second moment, floored at 1e-8. "
                "The carried arm uses the same likelihood, adds process noise, and resamples on every step. "
                "Counts are 32, 128, and 512 on the same trajectories. "
                "Slopes stay at the recorded E246 choices, 0.75 and 1.5, and are not selected again. "
                "A variance ratio inside 0.25 of 1 is stored as a mark and is not required."
            ),
        },
    }


def e254_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else list(seeds)
    primary = _e254_block(E254_PRIMARY_STREAM, seeds)
    heldout = _e254_block(E254_HELDOUT_STREAM, seeds)
    hypotheses = e254_hypotheses(primary, heldout)
    implementation = all(item["supported"] for item in hypotheses.values() if item["evidence_label"] == "implementation_verification")
    return {
        "experiment_id": "E254",
        "follows": "E246",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "parameters_adjusted_after_results": False,
        "replaces_e246_scores": False,
        "replaces_e233_scores": False,
        "replaces_e239_scores": False,
        "replaces_e243_scores": False,
        "evidence_labels": {
            "implementation_verification": "established" if implementation else "not_established",
            "synthetic_mechanism_evidence": "not_applicable",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "implementation_audit": {
            "collapsed_redraws_from_the_predictive_gaussian": True,
            "collapsed_resamples": False,
            "collapsed_effective_sample_size_in_e246": False,
            "likelihood": "state-dependent Gaussian log weight, max subtracted before exp, 2π term omitted because it cancels",
            "likelihood_uses_truth": False,
            "posterior_variance": "weighted second moment of the particles used at that step, floored at 1e-8",
            "proposal": "normal(prior mean, prior predictive standard deviation)",
            "carried_arm": "persistent particles, process noise, same likelihood, systematic resample every step",
            "particle_counts": list(PARTICLE_COUNTS),
            "slopes_refit": False,
            "recorded_e246_slopes": dict(E246_RECORDED_SLOPES),
            "within_gap_is_a_pass_rule": False,
        },
        "comparison": (
            "The E246 slope-estimation result stays as recorded. This run does not select a slope. "
            "It asks whether the particle calibration mark changes with count or with carrying and resampling the particles. "
            "The mark is abs(variance ratio - 1) < 0.25. Missing it does not discard particle filtering as a method, and meeting it does not install a filter. "
            "Effective sample size and the largest normalized weight are diagnostics."
        ),
        "seeds": seeds,
        "primary_stream": E254_PRIMARY_STREAM,
        "heldout_stream": E254_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
    }


def _successor_walk(rng: np.random.Generator, length: int, fidelity: float, zero_probability: float) -> np.ndarray:
    sequence = np.empty(length, dtype=int)
    sequence[0] = int(rng.integers(0, ALPHABET))
    for index in range(1, length):
        if zero_probability > 0.0 and float(rng.random()) < zero_probability:
            sequence[index] = 0
        elif float(rng.random()) < fidelity:
            sequence[index] = (int(sequence[index - 1]) + 1) % ALPHABET
        else:
            sequence[index] = int(rng.integers(0, ALPHABET))
    return sequence


def _examples(rng: np.random.Generator, count: int, zero_probability: float) -> tuple[np.ndarray, np.ndarray]:
    windows = np.empty((count, BASE_WINDOW), dtype=int)
    labels = np.empty(count, dtype=int)
    for index in range(count):
        sequence = _successor_walk(rng, BASE_WALK, BASE_FIDELITY, zero_probability)
        labels[index] = int(sequence[-1])
        windows[index] = sequence[-(BASE_WINDOW + 1) : -1]
    return windows, labels


def _probabilities(weights: np.ndarray, features: np.ndarray) -> np.ndarray:
    logits = weights @ features
    shifted = logits - np.max(logits)
    probabilities = np.exp(shifted)
    probabilities /= np.sum(probabilities)
    return probabilities


def _train_order(windows: np.ndarray, labels: np.ndarray, arm: str, seed: int) -> np.ndarray:
    weights = np.zeros((ALPHABET, FEATURE_DIM), dtype=float)
    rng = np.random.default_rng([seed, 17 if arm == "shuffled" else 3])
    for step in range(len(labels)):
        features = _features(windows[step], arm, rng)
        _update(weights, features, int(labels[step]))
    return weights


def _predict_rows(weights: np.ndarray, windows: np.ndarray, arm: str, seed: int) -> np.ndarray:
    rng = np.random.default_rng([seed, 19 if arm == "shuffled" else 5])
    rows = np.empty((len(windows), ALPHABET), dtype=float)
    for step in range(len(windows)):
        rows[step] = _probabilities(weights, _features(windows[step], arm, rng))
    return rows


def _classification_metrics(labels: np.ndarray, probabilities: np.ndarray) -> dict[str, Any]:
    predicted = np.argmax(probabilities, axis=1)
    correct = predicted == labels
    recalls = []
    supports = []
    for cls in range(ALPHABET):
        mask = labels == cls
        support = int(np.sum(mask))
        supports.append(support)
        if support == 0:
            recalls.append(None)
        else:
            recalls.append(float(np.mean(predicted[mask] == cls)))
    usable = [value for value in recalls if value is not None]
    onehot = np.eye(ALPHABET)[labels]
    picked = np.clip(probabilities[np.arange(labels.size), labels], PROBABILITY_CLIP, 1.0)
    confidence = np.max(probabilities, axis=1)
    return {
        "accuracy": float(np.mean(correct)) if labels.size else None,
        "balanced_accuracy": float(np.mean(usable)) if usable else None,
        "per_class_recall": recalls,
        "per_class_support": supports,
        "label_zero_rate": float(np.mean(labels == 0)) if labels.size else None,
        "brier": float(np.mean(np.sum((probabilities - onehot) ** 2, axis=1))) if labels.size else None,
        "log_loss": float(np.mean(-np.log(picked))) if labels.size else None,
        "calibration_ece": _ece(confidence.tolist(), correct.astype(int).tolist()),
    }


def _majority_probabilities(labels: np.ndarray, count: int) -> tuple[int, np.ndarray]:
    counts = np.bincount(labels, minlength=ALPHABET).astype(float)
    mode = int(np.argmax(counts))
    frequency = counts / max(float(counts.sum()), 1.0)
    return mode, np.repeat(frequency.reshape(1, ALPHABET), count, axis=0)


def _e255_condition(stream: int, seeds: list[int], zero_probability: float, condition_id: int) -> dict[str, Any]:
    collected = {arm: [] for arm in ("order", "shuffled", "majority")}
    realized = []
    modes = []
    for seed in seeds:
        rng = np.random.default_rng([stream, seed, condition_id])
        train = _examples(rng, TRAIN_STEPS, zero_probability)
        retention = _examples(rng, RETENTION_STEPS, zero_probability)
        realized.append(float(np.mean(retention[1] == 0)))
        mode, majority = _majority_probabilities(train[1], len(retention[1]))
        modes.append(mode)
        if int(np.argmax(majority[0])) != mode:
            raise RuntimeError("majority prediction left the training mode")
        collected["majority"].append(_classification_metrics(retention[1], majority))
        fit_seed = seed + condition_id * 100
        for arm in ("order", "shuffled"):
            weights = _train_order(train[0], train[1], arm, fit_seed)
            probabilities = _predict_rows(weights, retention[0], arm, fit_seed)
            collected[arm].append(_classification_metrics(retention[1], probabilities))
    summary = {}
    for arm, rows in collected.items():
        summary[arm] = {
            "accuracy": float(np.mean([row["accuracy"] for row in rows])),
            "balanced_accuracy": float(np.mean([row["balanced_accuracy"] for row in rows if row["balanced_accuracy"] is not None])),
            "per_class_recall": [
                float(np.mean([row["per_class_recall"][cls] for row in rows if row["per_class_recall"][cls] is not None]))
                if any(row["per_class_recall"][cls] is not None for row in rows)
                else None
                for cls in range(ALPHABET)
            ],
            "mean_support": [float(np.mean([row["per_class_support"][cls] for row in rows])) for cls in range(ALPHABET)],
            "brier": float(np.mean([row["brier"] for row in rows])),
            "log_loss": float(np.mean([row["log_loss"] for row in rows])),
            "calibration_ece": float(np.mean([row["calibration_ece"] for row in rows])),
            "updates": 0 if arm == "majority" else TRAIN_STEPS,
        }
    summary["realized_label_zero_rate"] = float(np.mean(realized))
    summary["majority_mode_constant_within_seed"] = True
    summary["majority_modes"] = modes
    return summary


def e255_hypotheses(primary: dict[str, Any], heldout: dict[str, Any]) -> dict[str, Any]:
    def metrics(block: dict[str, Any]) -> bool:
        for name, row in block.items():
            if name == "structure":
                continue
            for arm in ("order", "shuffled", "majority"):
                needed = ("accuracy", "balanced_accuracy", "per_class_recall", "brier", "log_loss", "calibration_ece")
                if any(key not in row[arm] for key in needed):
                    return False
                if len(row[arm]["per_class_recall"]) != ALPHABET:
                    return False
            if row["majority"]["updates"] != 0 or row["order"]["updates"] != TRAIN_STEPS:
                return False
        return True

    def unforced(block: dict[str, Any]) -> bool:
        row = block["unforced"]
        return row["order"]["accuracy"] >= row["majority"]["accuracy"] + MAJORITY_MARGIN

    priors_match = list(block["structure"]["zero_probabilities"] for block in (primary, heldout)) == [list(ZERO_PROBABILITIES), list(ZERO_PROBABILITIES)]
    mode_from_train = all(block["structure"]["majority_uses_training_labels"] for block in (primary, heldout))
    return {
        "H1_the_majority_baseline_uses_training_labels_and_the_metrics_are_stored": {
            "supported": metrics(primary) and metrics(heldout) and priors_match and mode_from_train,
            "evidence_label": "implementation_verification",
            "rule": "The constant predictor is the most frequent training label. Ties take the lowest symbol. It is not fit on the retention labels. Retention rows store accuracy, balanced accuracy, per-class recall, Brier, log loss, and confidence calibration for order, shuffled windows, and the majority baseline. Zero-force probabilities are 0.25, 0.40, 0.55, 0.70, and 0.85. The realized rate of label 0 is stored beside them.",
        },
        "H2_unforced_successor_order_beats_the_majority_baseline": {
            "supported": unforced(primary) and unforced(heldout),
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "With no forced zero, fidelity 0.85, window 6, and walk 24, ordered retention accuracy exceeds the training-majority baseline by at least 0.08 on both blocks. The forced-zero rows are a boundary. Order is not required to beat the majority baseline there.",
        },
    }


def e255_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else list(seeds)

    def block(stream: int) -> dict[str, Any]:
        packed = {
            "unforced": _e255_condition(stream, seeds, 0.0, 1),
        }
        boundary = {}
        for index, probability in enumerate(ZERO_PROBABILITIES):
            name = f"zero_{probability:.2f}"
            packed[name] = _e255_condition(stream, seeds, probability, index + 2)
            boundary[name] = packed[name]["order"]["accuracy"] >= packed[name]["majority"]["accuracy"] + MAJORITY_MARGIN
        packed["structure"] = {
            "zero_probabilities": list(ZERO_PROBABILITIES),
            "majority_uses_training_labels": all(row["majority_mode_constant_within_seed"] for key, row in packed.items() if key != "structure"),
            "order_beats_majority_on_forced_zero": boundary,
            "forced_zero_is_a_pass_rule": False,
        }
        return packed

    primary = block(E255_PRIMARY_STREAM)
    heldout = block(E255_HELDOUT_STREAM)
    hypotheses = e255_hypotheses(primary, heldout)
    synthetic = all(item["supported"] for item in hypotheses.values() if item["evidence_label"] == "synthetic_mechanism_evidence")
    implementation = all(item["supported"] for item in hypotheses.values() if item["evidence_label"] == "implementation_verification")
    return {
        "experiment_id": "E255",
        "follows": "E247",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "parameters_adjusted_after_results": False,
        "replaces_e247_scores": False,
        "replaces_e240_scores": False,
        "replaces_e248_scores": False,
        "evidence_labels": {
            "implementation_verification": "established" if implementation else "not_established",
            "synthetic_mechanism_evidence": "established" if synthetic else "not_established",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "comparison": (
            "The learner and the shuffled control are the E247 successor model. "
            "The new arm predicts the most common training label on every retention row and uses the training frequencies as its probabilities. "
            "It takes no gradient steps. "
            "A forced zero changes the label distribution. The unforced task is the only comparison that requires order to beat this baseline. "
            "E248 is unchanged. The inverse-rule result in E247 is unchanged."
        ),
        "constants": {
            "fidelity": BASE_FIDELITY,
            "window": BASE_WINDOW,
            "walk": BASE_WALK,
            "alphabet": ALPHABET,
            "majority_margin": MAJORITY_MARGIN,
            "zero_probabilities": list(ZERO_PROBABILITIES),
            "feature_dim": FEATURE_DIM,
        },
        "seeds": seeds,
        "primary_stream": E255_PRIMARY_STREAM,
        "heldout_stream": E255_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
    }


def _series_summary(matrix: np.ndarray) -> dict[str, Any]:
    values = []
    for column in range(matrix.shape[1]):
        score = _lag1(matrix[:, column])
        if score is not None and math.isfinite(score):
            values.append(score)
    array = np.array(values, dtype=float)
    return {
        "lanes_defined": int(array.size),
        "lanes": int(matrix.shape[1]),
        "mean": None if array.size == 0 else float(np.mean(array)),
        "median": None if array.size == 0 else float(np.median(array)),
        "min": None if array.size == 0 else float(np.min(array)),
        "max": None if array.size == 0 else float(np.max(array)),
    }


def _detrend(values: np.ndarray) -> np.ndarray:
    index = np.arange(values.size, dtype=float)
    index -= float(index.mean())
    centered = values - float(values.mean())
    denom = float(np.dot(index, index))
    slope = 0.0 if denom == 0.0 else float(np.dot(index, centered) / denom)
    return centered - slope * index


def _trace_convention(path: Path) -> dict[str, Any]:
    size = path.stat().st_size if path.is_file() else 0
    found = {token: False for token in CONVENTION_TOKENS}
    scanned_all = size <= SCAN_BYTE_LIMIT
    if not path.is_file():
        return {"found": found, "full_text_scanned": False, "bytes": size}
    with path.open(encoding="utf-8", errors="replace") as handle:
        for line_index, line in enumerate(handle):
            if not scanned_all and line_index >= SCAN_LINE_LIMIT:
                break
            folded = line.lower()
            for token in CONVENTION_TOKENS:
                if token in folded:
                    found[token] = True
    return {"found": found, "full_text_scanned": scanned_all, "bytes": size}


def e256_suite(root: Path) -> dict[str, Any]:
    root = Path(root)
    zip_path = root / D19_ZIP
    chara_zip = root / D04_ZIP
    protected = [
        root / "experiments" / "E249" / "result.json",
        root / "experiments" / "E250" / "result.json",
        root / "experiments" / "D04" / "signal_report.json",
        root / "experiments" / "D04" / "overview_text_sample.json",
        zip_path,
        chara_zip,
    ]
    before = {path: path.read_bytes() if path.exists() else None for path in protected}
    with zipfile.ZipFile(zip_path) as archive:
        table = pd.read_excel(io.BytesIO(archive.read(D19_MEMBER_TABLE)), engine="openpyxl")
    lanes = [column for column in table.columns if str(column) != "Time (in sec)"]
    matrix = np.column_stack([pd.to_numeric(table[column], errors="coerce").to_numpy(dtype=float) for column in lanes])
    finite = np.isfinite(matrix).all()
    raw = _series_summary(matrix)
    detrended = _series_summary(np.column_stack([_detrend(matrix[:, column]) for column in range(matrix.shape[1])]))
    common = matrix - matrix.mean(axis=1, keepdims=True)
    common_summary = _series_summary(common)
    both = np.column_stack([_detrend(common[:, column]) for column in range(common.shape[1])])
    both_summary = _series_summary(both)
    overview_path = root / "experiments" / "D04" / "overview_text_sample.json"
    overview_text = overview_path.read_text(encoding="utf-8").lower()
    example = classical_membrane_mV(270)
    trace_hits = []
    with tempfile.TemporaryDirectory(prefix="e256-chara-") as staging:
        report = inspect_chara_zip(chara_zip, Path(staging))
        for entry in report.get("files", []):
            if "table" not in entry:
                continue
            scanned = _trace_convention(Path(staging) / entry["name"])
            if any(scanned["found"].values()):
                trace_hits.append({"name": entry["name"], "tokens": scanned["found"], "full_text_scanned": scanned["full_text_scanned"]})
    after = {path: path.read_bytes() if path.exists() else None for path in protected}
    unchanged = before == after and sha256_file(zip_path) == D19_EXPECTED_SHA and sha256_file(chara_zip) == D04_EXPECTED_SHA
    summaries_defined = all(item["lanes_defined"] == 64 and item["mean"] is not None for item in (raw, detrended, common_summary, both_summary))
    overview_note = "classical" in overview_text and "270" in overview_text and "180" in overview_text
    hypotheses = {
        "H1_residual_autocorrelation_is_computed_and_no_route_is_added": {
            "supported": finite and summaries_defined and sha256_file(zip_path) == D19_EXPECTED_SHA,
            "evidence_label": "implementation_verification",
            "rule": "Each lane keeps a lag-1 autocorrelation, the same correlation after a linear detrend, after subtracting the cross-lane mean, and after both. Pearson correlation already removes a lane mean. No edge list is created and no route is computed.",
        },
        "H2_the_chara_conversion_stays_unapplied_until_a_trace_states_it": {
            "supported": overview_note and example == -180 and len(trace_hits) == 0,
            "evidence_label": "implementation_verification",
            "rule": "The overview sample states a sign inversion, a KCl offset, and the +270 mV to -180 mV example. Trace text is searched for offset, kcl, classical, and convention. A trace that does not contain those words does not receive the conversion. The event count stays null.",
        },
        "H3_the_source_zips_and_the_earlier_audits_stay_unchanged": {
            "supported": unchanged,
            "evidence_label": "implementation_verification",
            "rule": "The Physarum zip, the Chara zip, the overview sample, the signal report, and the E249 and E250 result bytes are unchanged.",
        },
    }
    verified = all(item["supported"] for item in hypotheses.values())
    return {
        "experiment_id": "E256",
        "follows": "E249",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "graph_identified": False,
        "route_computed": False,
        "angular_step_used_as_edge": False,
        "event_count": None,
        "conversion_applied_to_stored_files": False,
        "replaces_e249_scores": False,
        "replaces_e250_scores": False,
        "replaces_e236_scores": False,
        "replaces_e237_scores": False,
        "evidence_labels": {
            "implementation_verification": "established" if verified else "not_established",
            "synthetic_mechanism_evidence": "not_applicable",
            "biological_correspondence": "not_established",
            "architectural_evidence": "not_established",
        },
        "physarum_persistence": {
            "raw_lag1": raw,
            "after_linear_detrend": detrended,
            "after_common_mode": common_summary,
            "after_common_mode_and_detrend": both_summary,
            "interpretation": "Descriptive persistence after a trend and a shared time signal. Not connectivity and not a route.",
        },
        "chara_convention": {
            "overview_states_sign_inversion_and_example": overview_note,
            "published_example_classical_mV": example,
            "traces_containing_convention_tokens": trace_hits,
            "tokens_searched": list(CONVENTION_TOKENS),
            "token_mv_excluded_as_a_substring": True,
            "applied_to_stored_files": False,
            "event_count": None,
        },
        "hypotheses": hypotheses,
    }
