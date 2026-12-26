"""E260. Schedules and the stop rate are fixed before any seed.

The trial is the existing scheduled scout update. This module does not edit
that update, does not change the stop rate, and does not install inhibition.
Equal-site accuracy is stored and does not rank the arms. The late site is a
timing result. Quorum time and move time stay separate.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from aia_research.condition_experiments import (
    E242_RECORDED_QUORUM_MEAN,
    FIRST_DANCE_CYCLE,
    P_STOP_SIGNAL,
    PRIMARY_SEEDS,
    SCHEDULE_QUALITIES,
    run_scheduled_trial,
)

E260_PRIMARY_STREAM = 260
E260_HELDOUT_STREAM = 2600
E260_ARMS = ("none", "indiscriminate", "targeted")
# 0.7 is the E253 equal-site quality. 0.9 is the better quality in SCHEDULE_QUALITIES.
# The pair is those two frozen constants. It was not searched.
COMPARABLE_QUALITIES = (0.7, 0.9)
DEADLOCK_QUALITIES = (0.7, 0.7)
LATE_OPEN = 8
E260_CONDITIONS = {
    "competing_recruitment": {
        "id": 1,
        "qualities": SCHEDULE_QUALITIES,
        "discover_at": (0, 0),
        "role": "commitment_and_conditional_quality",
        "timing_result_only": False,
    },
    "comparable_alternatives": {
        "id": 2,
        "qualities": COMPARABLE_QUALITIES,
        "discover_at": (0, 0),
        "role": "commitment_and_conditional_quality",
        "timing_result_only": False,
    },
    "deadlock": {
        "id": 3,
        "qualities": DEADLOCK_QUALITIES,
        "discover_at": (0, 0),
        "role": "deadlock_resolution",
        "timing_result_only": False,
    },
    "late_site": {
        "id": 4,
        "qualities": SCHEDULE_QUALITIES,
        "discover_at": (0, LATE_OPEN),
        "role": "timing",
        "timing_result_only": True,
    },
}


def _mean(values: list[float]) -> float | None:
    if not values:
        return None
    return float(np.mean(values))


def _quality_match(selected: int | None, qualities: tuple[float, ...]) -> bool | None:
    if selected is None:
        return None
    best = max(qualities)
    return abs(qualities[selected] - best) <= 1e-12


def _summary(rows: list[dict[str, Any]], spec: dict[str, Any]) -> dict[str, Any]:
    qualities = spec["qualities"]
    moves = [row for row in rows if row["implementation_site"] is not None]
    quorums = [row for row in rows if row["quorum_time"] is not None]
    both = [row for row in rows if row["quorum_time"] is not None and row["implementation_time"] is not None]
    matched = [row for row in moves if _quality_match(row["implementation_site"], qualities)]
    site_fraction: list[float | None] = []
    for site in range(len(qualities)):
        if not moves:
            site_fraction.append(None)
        else:
            site_fraction.append(sum(row["implementation_site"] == site for row in moves) / len(moves))
    return {
        "trials": len(rows),
        "n_moves": len(moves),
        "n_quorums": len(quorums),
        "n_trials_with_quorum_and_move": len(both),
        "move_fraction": len(moves) / len(rows) if rows else 0.0,
        "no_move_fraction": 1.0 - (len(moves) / len(rows) if rows else 0.0),
        "quorum_fraction": len(quorums) / len(rows) if rows else 0.0,
        "no_quorum_fraction": 1.0 - (len(quorums) / len(rows) if rows else 0.0),
        "mean_quorum_time": _mean([float(row["quorum_time"]) for row in quorums]),
        "mean_move_time": _mean([float(row["implementation_time"]) for row in moves]),
        "move_after_quorum_fraction": _mean([float(row["implementation_time"] > row["quorum_time"]) for row in both]),
        "mean_selected_quality": _mean([qualities[row["implementation_site"]] for row in moves]),
        "accuracy_given_move": None if not moves else len(matched) / len(moves),
        "accuracy_given_move_ranks_arms": False,
        "move_site_fraction": site_fraction,
        "leader_changed_before_move_fraction": _mean([float(row["leader_changed_before_move"]) for row in rows]) if rows else None,
        "quorum_before_late_dance_fraction": float(np.mean([row["quorum_before_late_dance"] for row in rows])) if rows else 0.0,
        "stop_signal_events": int(sum(row["stop_signal_events"] for row in rows)),
        "same_site_stops": int(sum(row["same_site_stops"] for row in rows)),
        "cross_site_stops": int(sum(row["cross_site_stops"] for row in rows)),
        "role": spec["role"],
        "timing_result_only": spec["timing_result_only"],
        "late_open": rows[0]["late_open"] if rows else None,
        "first_possible_late_dance": rows[0]["first_possible_late_dance"] if rows else None,
        "attempt_rate": P_STOP_SIGNAL,
    }


def _block(stream: int, seeds: list[int]) -> dict[str, Any]:
    packed: dict[str, Any] = {}
    for name, spec in E260_CONDITIONS.items():
        packed[name] = {}
        for arm_index, arm in enumerate(E260_ARMS):
            rows = []
            for seed in seeds:
                rng = np.random.default_rng([stream, seed, spec["id"], arm_index + 1])
                rows.append(run_scheduled_trial(rng, spec["qualities"], spec["discover_at"], inhibition=arm))
            packed[name][arm] = _summary(rows, spec)
    return packed


def _deadlock_accuracy_matches_the_shared_quality(cell: dict[str, Any]) -> bool:
    if cell["n_moves"] == 0:
        return cell["accuracy_given_move"] is None
    return cell["accuracy_given_move"] == 1.0


def e260_hypotheses(primary: dict[str, Any], heldout: dict[str, Any], seeds: list[int]) -> dict[str, Any]:
    declared = {
        "competing_recruitment": (SCHEDULE_QUALITIES, (0, 0), "commitment_and_conditional_quality", False),
        "comparable_alternatives": (COMPARABLE_QUALITIES, (0, 0), "commitment_and_conditional_quality", False),
        "deadlock": (DEADLOCK_QUALITIES, (0, 0), "deadlock_resolution", False),
        "late_site": (SCHEDULE_QUALITIES, (0, LATE_OPEN), "timing", True),
    }
    conditions_match = all(
        E260_CONDITIONS[name]["qualities"] == declared[name][0]
        and E260_CONDITIONS[name]["discover_at"] == declared[name][1]
        and E260_CONDITIONS[name]["role"] == declared[name][2]
        and E260_CONDITIONS[name]["timing_result_only"] is declared[name][3]
        for name in declared
    )
    fields = (
        "move_fraction",
        "no_move_fraction",
        "mean_selected_quality",
        "mean_quorum_time",
        "mean_move_time",
        "accuracy_given_move",
        "move_site_fraction",
    )
    stored = all(
        name in block[condition][arm] and block[condition][arm]["accuracy_given_move_ranks_arms"] is False
        for block in (primary, heldout)
        for condition in E260_CONDITIONS
        for arm in E260_ARMS
        for name in fields
    )
    late_is_timing = all(
        block["late_site"][arm]["timing_result_only"] is True
        and block["late_site"][arm]["role"] == "timing"
        and block["late_site"][arm]["late_open"] == LATE_OPEN
        and block["late_site"][arm]["first_possible_late_dance"] == LATE_OPEN + FIRST_DANCE_CYCLE
        and "mean_quorum_time" in block["late_site"][arm]
        and "mean_move_time" in block["late_site"][arm]
        for block in (primary, heldout)
        for arm in E260_ARMS
    )
    deadlock_excluded = all(
        _deadlock_accuracy_matches_the_shared_quality(block["deadlock"][arm]) and block["deadlock"][arm]["accuracy_given_move_ranks_arms"] is False
        for block in (primary, heldout)
        for arm in E260_ARMS
    )
    none_silent = all(block[condition]["none"]["stop_signal_events"] == 0 for block in (primary, heldout) for condition in E260_CONDITIONS)
    targeted_cross_only = all(
        block[condition]["targeted"]["same_site_stops"] == 0 and block[condition]["targeted"]["cross_site_stops"] > 0
        for block in (primary, heldout)
        for condition in E260_CONDITIONS
    )
    indiscriminate_both = all(
        block[condition]["indiscriminate"]["same_site_stops"] > 0 and block[condition]["indiscriminate"]["cross_site_stops"] > 0
        for block in (primary, heldout)
        for condition in E260_CONDITIONS
    )
    return {
        "H1_four_conditions_three_arms_and_the_stop_rate_stay_declared": {
            "supported": conditions_match and list(seeds) == list(range(20)) and P_STOP_SIGNAL == 0.30 and E260_ARMS == ("none", "indiscriminate", "targeted"),
            "evidence_label": "implementation_verification",
            "rule": "Competing recruitment uses qualities 0.4 and 0.9 and opens both sites at cycle 0. Comparable alternatives use 0.7 and 0.9, the frozen equal-site quality and the frozen better-site quality, and open together. Deadlock uses 0.7 and 0.7 and opens together. The late site uses 0.4 and 0.9 and opens at cycle 8. Arms are none, indiscriminate, and targeted. The attempt rate stays 0.30. Seeds are 0 through 19. No schedule was fit on E251 or E253.",
        },
        "H2_commitment_deadlock_conditional_quality_and_timing_stay_separate": {
            "supported": stored and late_is_timing and deadlock_excluded,
            "evidence_label": "implementation_verification",
            "rule": "Every cell stores the move probability, the no-move probability, the mean quality among moves, quorum time, move time, the site split, and accuracy among moves. Accuracy among moves does not rank any arm. On deadlock that accuracy is 1 when a move is recorded, because both sites share the quality, and it is null when no trial moves. The late cell is a timing result. Its open cycle is 8 and its first possible dance is 13. Quorum time and move time are both stored. Choosing the eventual site is not this rule.",
        },
        "H3_the_three_arms_keep_their_stop_identities": {
            "supported": none_silent and targeted_cross_only and indiscriminate_both,
            "evidence_label": "implementation_verification",
            "rule": "The none arm records zero stop signals. Targeted inhibition records zero same-site stops and at least one cross-site stop on every condition. Indiscriminate inhibition records both same-site and cross-site stops. A better site is not this rule.",
        },
    }


def e260_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else list(seeds)
    primary = _block(E260_PRIMARY_STREAM, seeds)
    heldout = _block(E260_HELDOUT_STREAM, seeds)
    hypotheses = e260_hypotheses(primary, heldout, seeds)
    implementation = [
        item for item in hypotheses.values() if item["evidence_label"] == "implementation_verification"
    ]
    synthetic = [
        item for item in hypotheses.values() if item["evidence_label"] == "synthetic_mechanism_evidence"
    ]
    return {
        "experiment_id": "E260",
        "follows": "D-030",
        "continues": "E253",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "adds_a_loop": False,
        "inhibition_promoted": False,
        "stop_rate_retuned": False,
        "parameters_adjusted_after_results": False,
        "equal_site_accuracy_ranks_arms": False,
        "conditional_quality_is_a_pass_rule": False,
        "commitment_is_a_pass_rule": False,
        "timing_is_a_pass_rule": False,
        "late_site_eventual_match_ranks_arms": False,
        "arms_are_not_ranked": True,
        "replaces_e238_scores": False,
        "replaces_e242_scores": False,
        "replaces_e245_scores": False,
        "replaces_e251_scores": False,
        "replaces_e253_scores": False,
        "replaces_e259_scores": False,
        "e259_was_not_rerun": True,
        "ess_gated_resampling_is_this_experiment": False,
        "cpu_time_measured": False,
        "evidence_labels": {
            "implementation_verification": "established" if implementation and all(item["supported"] for item in implementation) else "not_established",
            "synthetic_mechanism_evidence": "not_applicable" if not synthetic else "established",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "comparison": (
            "Four questions stay separate. Commitment is the fraction of trials that move. "
            "Deadlock resolution is that fraction and the split between sites when both sites share one quality. "
            "Decision quality conditional on a move is the mean selected quality among trials that move. "
            "Timing is quorum time beside move time. "
            "The late site is a timing result and is not ranked by the eventual site. "
            "Equal-site accuracy among moves is stored and does not rank the arms. "
            "No arm is required to win. "
            "The stop rule uses the dancer's site identity. It does not receive an index of the better site. "
            "Seeley et al. 2012, PMID 22157081, remains the cross-inhibition reference. Its rates were not copied. "
            f"The late open cycle is {LATE_OPEN}, after the E242 delayed quorum mean of {E242_RECORDED_QUORUM_MEAN}. "
            "The attempt rate is the E238 stop probability, 0.30, and it was not fit on E245, E251, or E253."
        ),
        "citation": {
            "targeted_cross_inhibition": "Seeley et al. 2012, PMID 22157081",
            "rates_copied": False,
            "attempt_rate_source": "E238 P_STOP 0.30, not refit",
        },
        "constants": {
            "attempt_rate": P_STOP_SIGNAL,
            "first_dance_cycle": FIRST_DANCE_CYCLE,
            "late_open": LATE_OPEN,
            "e242_recorded_quorum_mean": E242_RECORDED_QUORUM_MEAN,
            "comparable_qualities": list(COMPARABLE_QUALITIES),
            "deadlock_qualities": list(DEADLOCK_QUALITIES),
            "schedule_qualities": list(SCHEDULE_QUALITIES),
            "arms": list(E260_ARMS),
            "cpu_time_measured": False,
            "resource_note": "One trial per seed. CPU time was not measured. A process-time tick of 0.015625 seconds is too coarse to rank a short run.",
        },
        "conditions": {
            name: {
                "qualities": list(spec["qualities"]),
                "discover_at": list(spec["discover_at"]),
                "role": spec["role"],
                "timing_result_only": spec["timing_result_only"],
            }
            for name, spec in E260_CONDITIONS.items()
        },
        "seeds": seeds,
        "primary_stream": E260_PRIMARY_STREAM,
        "heldout_stream": E260_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
    }
