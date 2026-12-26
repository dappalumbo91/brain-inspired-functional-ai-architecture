"""E244, E245, and E246. Rules fixed before the suites are interpreted.

E244 is the RQ-002 comparison. Every arm sees the same observation values.
Arms differ only in which relationship fields they are allowed to use.
A gain is a reason to keep investigating the question. It is not an
architectural rule, and it does not add a loop.

E245 places the late site before, near, and after the quorum time recorded
by E242. It does not add stop signals and it does not retune E242.
Choice quality is scored against sites already visited and against the best
site the trial eventually offers. Neither score is a pass rule.

E251 is a later ablation on those same schedules. The default trial still
applies no stop signal. The other two arms are indiscriminate inhibition
and targeted cross-inhibition. Neither arm is required to select the better
site.

E246 estimates an unknown noise slope from innovations on calibration seeds.
Evaluation seeds are separate. The truth is a score and an oracle input, not
an input to the operational estimators. E233 and E239 are not rescored.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from aia_research.followup_models import (
    CALIBRATION_Z,
    DECAY,
    FIRST_DANCE_CYCLE,
    HOLD,
    INITIAL_CIRCUITS,
    INITIAL_VARIANCE,
    N_CYCLES,
    N_SCOUTS,
    NOISE_FLOOR,
    P_DISCOVER,
    P_LEAVE,
    P_REVISIT,
    PARTICLE_COUNT,
    PHASE_COMMIT,
    PHASE_DANCE,
    PHASE_IN,
    PHASE_INSPECT,
    PHASE_OUT,
    PHASE_SILENT,
    PHASE_UNASSOC,
    PROCESS_STD,
    QUALITY_NOISE,
    QUORUM,
    RECRUIT_ALPHA,
    TRAVEL,
    expected_measurement_variance,
    open_loop_sensor,
    oracle_measurement_variance,
    point_measurement_variance,
)

PRIMARY_SEEDS = list(range(20))

# E244
EPSILON = 0.25
TRIALS_PER_SEED = 200
CONFIDENT = 0.80
BRIER_MARGIN = 0.02
CONFIDENCE_GAP = 0.10
SHARED_FAIL = 0.45
ACTION_ECHO = 0.90
E244_PRIMARY_STREAM = 244
E244_HELDOUT_STREAM = 2440
_CASES = {"independent": 1, "duplicate": 2, "correlated": 3, "action": 4}
_ARMS = ("blind", "bookkeeping", "source", "lineage", "dependency", "full")
_ARM_IDS = {name: index + 1 for index, name in enumerate(_ARMS)}
_LOG_HIT = math.log((1.0 - EPSILON) / EPSILON)
_LOG_MISS = math.log(EPSILON / (1.0 - EPSILON))
_FIELD_COST = {
    "blind": 1,
    "bookkeeping": 6,
    "source": 2,
    "lineage": 3,
    "dependency": 3,
    "full": 6,
}

# E245. Placement uses the frozen E242 delayed time-resolved mean quorum, 5.30.
# Near opens on cycle 5. After opens on cycle 8. These integers are not refit.
E242_RECORDED_QUORUM_MEAN = 5.30
SCHEDULES = {
    "before": {"id": 1, "discover_at": (0, 0)},
    "near": {"id": 2, "discover_at": (0, 5)},
    "after": {"id": 3, "discover_at": (0, 8)},
}
SCHEDULE_QUALITIES = (0.4, 0.9)
E245_PRIMARY_STREAM = 245
E245_HELDOUT_STREAM = 2450
P_STOP_SIGNAL = 0.30
E251_PRIMARY_STREAM = 251
E251_HELDOUT_STREAM = 2510
_INHIBITION = {"none": 1, "indiscriminate": 2, "targeted": 3}

# E246
TRACK_STEPS = 40
SLOPE_GRID = (0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75)
ASSUMED_WRONG = 0.25
ASSUMED_CORRECT_ON_FIRST = 0.85
WORLD_SLOPES = {"specified": 0.85, "mismatched": 1.40}
PARTICLE_RATIO_GAP = 0.25
E246_PRIMARY_STREAM = 246
E246_HELDOUT_STREAM = 2460
E246_CALIBRATION_STREAM = 2461
_NOISE_ARMS = (
    "point_wrong",
    "predictive_wrong",
    "predictive_fixed_085",
    "fixed_floor",
    "estimated_predictive",
    "estimated_particle",
    "oracle",
)


def _flip(rng: np.random.Generator, value: int, probability: float) -> int:
    if float(rng.random()) < probability:
        return 1 - value
    return value


def _observation(
    value: int,
    source_id: int,
    time: int,
    parent_id: int | None,
    dependency: str,
    group_id: int,
) -> dict[str, Any]:
    return {
        "value": int(value),
        "source_id": int(source_id),
        "time": int(time),
        "parent_id": parent_id,
        "dependency": dependency,
        "group_id": int(group_id),
    }


def generate_case(rng: np.random.Generator, case: str) -> tuple[int, list[dict[str, Any]]]:
    """One latent bit and the observation list. Relationship fields are always stored."""
    if case not in _CASES:
        raise KeyError(case)
    latent = int(rng.integers(0, 2))
    if case == "independent":
        observations = [
            _observation(_flip(rng, latent, EPSILON), 100 + index, 0, None, "independent", 100 + index)
            for index in range(4)
        ]
        return latent, observations
    if case == "duplicate":
        first = _flip(rng, latent, EPSILON)
        copied = _flip(rng, latent, EPSILON)
        observations = [
            _observation(first, 10, 0, None, "independent", 10),
            _observation(copied, 11, 0, None, "independent", 11),
        ]
        for index in range(3):
            observations.append(_observation(copied, 11, 0, 1, "duplicate", 11))
        return latent, observations
    if case == "correlated":
        observations = [_observation(_flip(rng, latent, EPSILON), 30, 0, None, "independent", 30)]
        shared = latent if float(rng.random()) >= SHARED_FAIL else 1 - latent
        for index in range(4):
            observations.append(_observation(shared, 40 + index, 0, None, "correlated", 7))
        return latent, observations
    action_source = _flip(rng, latent, EPSILON)
    other = _flip(rng, latent, EPSILON)
    observations = [
        _observation(action_source, 50, 0, None, "independent", 50),
        _observation(other, 51, 0, None, "independent", 51),
    ]
    for index in range(2):
        echoed = action_source if float(rng.random()) < ACTION_ECHO else 1 - action_source
        observations.append(_observation(echoed, 60 + index, 1, -1, "action_influenced", 60 + index))
    return latent, observations


def _accept(observations: list[dict[str, Any]], arm: str) -> list[int]:
    if arm in ("blind", "bookkeeping"):
        return list(range(len(observations)))
    if arm == "source":
        seen: set[int] = set()
        chosen = []
        for index, obs in enumerate(observations):
            if obs["source_id"] in seen:
                continue
            seen.add(obs["source_id"])
            chosen.append(index)
        return chosen
    if arm == "lineage":
        return [index for index, obs in enumerate(observations) if obs["parent_id"] is None]
    if arm == "dependency":
        seen_groups: set[int] = set()
        chosen = []
        for index, obs in enumerate(observations):
            kind = obs["dependency"]
            if kind in ("duplicate", "action_influenced"):
                continue
            if kind == "correlated":
                if obs["group_id"] in seen_groups:
                    continue
                seen_groups.add(obs["group_id"])
            chosen.append(index)
        return chosen
    if arm == "full":
        blocked = set(_accept(observations, "blind")) - set(_accept(observations, "source"))
        blocked.update(set(range(len(observations))) - set(_accept(observations, "lineage")))
        blocked.update(set(range(len(observations))) - set(_accept(observations, "dependency")))
        return [index for index in range(len(observations)) if index not in blocked]
    raise KeyError(arm)


def _decide(observations: list[dict[str, Any]], arm: str) -> dict[str, Any]:
    accepted = _accept(observations, arm)
    llr = 0.0
    for index in accepted:
        llr += _LOG_HIT if observations[index]["value"] == 1 else _LOG_MISS
    if llr > 0.0:
        decision: int | None = 1
    elif llr < 0.0:
        decision = 0
    else:
        decision = None
    probability = 1.0 / (1.0 + math.exp(-llr))
    confidence = max(probability, 1.0 - probability)
    return {
        "decision": decision,
        "probability": probability,
        "confidence": confidence,
        "accepted": accepted,
        "fields_read": _FIELD_COST[arm] * len(observations),
    }


def _empty_bucket() -> dict[str, float]:
    return {
        "n": 0.0,
        "correct": 0.0,
        "abstain": 0.0,
        "brier": 0.0,
        "confident_error": 0.0,
        "confidence": 0.0,
        "fields": 0.0,
        "accepted": 0.0,
    }


def _add_bucket(bucket: dict[str, float], latent: int, decision: dict[str, Any]) -> None:
    bucket["n"] += 1.0
    bucket["correct"] += float(decision["decision"] == latent)
    bucket["abstain"] += float(decision["decision"] is None)
    bucket["brier"] += (decision["probability"] - latent) ** 2
    wrong = decision["decision"] is not None and decision["decision"] != latent
    bucket["confident_error"] += float(wrong and decision["confidence"] >= CONFIDENT)
    bucket["confidence"] += decision["confidence"]
    bucket["fields"] += decision["fields_read"]
    bucket["accepted"] += len(decision["accepted"])


def _finish_bucket(bucket: dict[str, float]) -> dict[str, float]:
    count = max(bucket["n"], 1.0)
    return {
        "trials": int(bucket["n"]),
        "accuracy": bucket["correct"] / count,
        "abstention": bucket["abstain"] / count,
        "brier": bucket["brier"] / count,
        "confident_error_rate": bucket["confident_error"] / count,
        "mean_confidence": bucket["confidence"] / count,
        "mean_fields_read": bucket["fields"] / count,
        "mean_accepted": bucket["accepted"] / count,
    }


def _e244_block(stream: int, seeds: list[int]) -> dict[str, Any]:
    packed: dict[str, Any] = {}
    identical = {"full_blind": True, "book_blind": True, "source_blind_correlated": True, "lineage_blind_correlated": True, "source_blind_action": True}
    for case in _CASES:
        buckets = {arm: _empty_bucket() for arm in _ARMS}
        wrong_copy = {arm: _empty_bucket() for arm in _ARMS}
        for seed in seeds:
            rng = np.random.default_rng([stream, seed, _CASES[case]])
            for _trial in range(TRIALS_PER_SEED):
                latent, observations = generate_case(rng, case)
                decided = {arm: _decide(observations, arm) for arm in _ARMS}
                if decided["full"]["accepted"] != decided["blind"]["accepted"] and case == "independent":
                    identical["full_blind"] = False
                if decided["full"]["decision"] != decided["blind"]["decision"] and case == "independent":
                    identical["full_blind"] = False
                if decided["full"]["probability"] != decided["blind"]["probability"] and case == "independent":
                    identical["full_blind"] = False
                if decided["bookkeeping"]["decision"] != decided["blind"]["decision"] or decided["bookkeeping"]["probability"] != decided["blind"]["probability"]:
                    identical["book_blind"] = False
                if case == "correlated":
                    if decided["source"]["accepted"] != decided["blind"]["accepted"]:
                        identical["source_blind_correlated"] = False
                    if decided["lineage"]["accepted"] != decided["blind"]["accepted"]:
                        identical["lineage_blind_correlated"] = False
                if case == "action" and decided["source"]["accepted"] != decided["blind"]["accepted"]:
                    identical["source_blind_action"] = False
                for arm in _ARMS:
                    _add_bucket(buckets[arm], latent, decided[arm])
                if case == "duplicate" and observations[1]["value"] != latent:
                    for arm in _ARMS:
                        _add_bucket(wrong_copy[arm], latent, decided[arm])
        packed[case] = {arm: _finish_bucket(buckets[arm]) for arm in _ARMS}
        if case == "duplicate":
            packed["misleading_wrong_copy"] = {arm: _finish_bucket(wrong_copy[arm]) for arm in _ARMS}
    packed["structure"] = identical
    return packed


def _brier_gap(block: dict[str, Any], case: str, arm: str) -> float:
    return block[case]["blind"]["brier"] - block[case][arm]["brier"]


def e244_hypotheses(primary: dict[str, Any], heldout: dict[str, Any]) -> dict[str, Any]:
    def both_structure(key: str) -> bool:
        return bool(primary["structure"][key] and heldout["structure"][key])

    def gap(case: str, arm: str) -> bool:
        return all(_brier_gap(block, case, arm) >= BRIER_MARGIN for block in (primary, heldout))

    duplicate_users = all(gap("duplicate", arm) for arm in ("full", "source", "lineage", "dependency"))
    correlated_users = gap("correlated", "full") and gap("correlated", "dependency")
    action_users = all(gap("action", arm) for arm in ("full", "lineage", "dependency"))
    misleading = all(
        block["misleading_wrong_copy"]["blind"]["mean_confidence"] - block["misleading_wrong_copy"]["full"]["mean_confidence"] >= CONFIDENCE_GAP
        and block["misleading_wrong_copy"]["full"]["trials"] > 0
        for block in (primary, heldout)
    )
    cost = all(
        block["independent"]["full"]["mean_fields_read"] > block["independent"]["blind"]["mean_fields_read"]
        and block["independent"]["bookkeeping"]["mean_fields_read"] > block["independent"]["blind"]["mean_fields_read"]
        for block in (primary, heldout)
    )
    return {
        "H1_independent_sources_do_not_change_the_decision": {
            "supported": both_structure("full_blind"),
            "evidence_label": "implementation_verification",
            "rule": "On independent sources the full record and the value-only arm accept the same observations and return the same probability. Both blocks. Relationship fields are redundant in this case.",
        },
        "H2_unread_relationship_fields_do_not_change_the_decision": {
            "supported": both_structure("book_blind") and cost,
            "evidence_label": "implementation_verification",
            "rule": "The bookkeeping arm receives every relationship field, ignores them, and matches the value-only decisions. Its field count is higher. Both blocks.",
        },
        "H3_duplicate_downweighting_improves_brier": {
            "supported": duplicate_users,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "On duplicated evidence, full, source, lineage, and dependency each reduce Brier by at least 0.02 relative to the value-only arm. Both blocks. Accuracy is not this rule.",
        },
        "H4_correlated_errors_require_the_dependency_record": {
            "supported": correlated_users and both_structure("source_blind_correlated") and both_structure("lineage_blind_correlated"),
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "On a shared error, full and dependency reduce Brier by at least 0.02. Source identity and lineage accept the same observations as the value-only arm, because those fields do not name the shared error. Both blocks.",
        },
        "H5_action_influence_requires_lineage_or_dependency": {
            "supported": action_users and both_structure("source_blind_action"),
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "When later observations echo an earlier action, full, lineage, and dependency reduce Brier by at least 0.02. Source identity alone accepts every observation. Both blocks.",
        },
        "H6_misleading_agreement_is_less_confident_when_copies_are_visible": {
            "supported": misleading,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "On duplicate trials whose copied value is wrong, the full arm's mean confidence is at least 0.10 below the value-only arm. Detection is this confidence gap. The value-only arm is not handed a flag. Both blocks.",
        },
    }


def e244_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else list(seeds)
    primary = _e244_block(E244_PRIMARY_STREAM, seeds)
    heldout = _e244_block(E244_HELDOUT_STREAM, seeds)
    hypotheses = e244_hypotheses(primary, heldout)
    synthetic = all(item["supported"] for item in hypotheses.values() if item["evidence_label"] == "synthetic_mechanism_evidence")
    implementation = all(item["supported"] for item in hypotheses.values() if item["evidence_label"] == "implementation_verification")
    return {
        "experiment_id": "E244",
        "research_question": "RQ-002",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "adds_a_loop": False,
        "parameters_adjusted_after_results": False,
        "further_investigation_justified_by_preregistered_gaps": synthetic,
        "evidence_labels": {
            "implementation_verification": "established" if implementation else "not_established",
            "synthetic_mechanism_evidence": "established" if synthetic else "not_established",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "comparison": (
            "The latent bit and the observation values are generated once per trial. "
            "Blind uses values only. Bookkeeping receives source, time, parent, dependency, and group, and does not use them. "
            "Source collapses repeated source ids. Lineage drops a row whose parent id is set, including an action parent of -1. "
            "Dependency drops duplicates and action-influenced rows and keeps one row from a correlated group. "
            "Full applies every exclusion. "
            "A supported gap means this declared use of the fields changed the score. It does not install a provenance module."
        ),
        "constants": {
            "epsilon": EPSILON,
            "trials_per_seed": TRIALS_PER_SEED,
            "brier_margin": BRIER_MARGIN,
            "confidence_gap": CONFIDENCE_GAP,
            "confident_threshold": CONFIDENT,
            "shared_fail": SHARED_FAIL,
            "action_echo": ACTION_ECHO,
            "field_cost": _FIELD_COST,
        },
        "seeds": seeds,
        "primary_stream": E244_PRIMARY_STREAM,
        "heldout_stream": E244_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
    }


def run_scheduled_trial(
    rng: np.random.Generator,
    qualities: tuple[float, ...],
    discover_at: tuple[int, ...],
    inhibition: str = "none",
) -> dict[str, Any]:
    """E242's time-resolved cycle, plus snapshots at quorum and at the move.

    The default inhibition is none. That path does not draw stop-signal
    random numbers, so the same seed reproduces run_time_resolved_trial for
    the time_resolved condition. The other modes draw only after the silent
    revisit and leave step. Snapshots do not draw random numbers.
    """
    n_sites = len(qualities)
    quality = np.asarray(qualities, dtype=float)
    site = np.full(N_SCOUTS, -1, dtype=int)
    phase = np.zeros(N_SCOUTS, dtype=int)
    timer = np.zeros(N_SCOUTS, dtype=int)
    dance = np.zeros(N_SCOUTS, dtype=float)
    visits = np.zeros((N_SCOUTS, n_sites), dtype=int)
    revisit_events = 0
    quorum_time: int | None = None
    quorum_site: int | None = None
    implementation_time: int | None = None
    implementation_site: int | None = None
    eligible = max(discover_at) + FIRST_DANCE_CYCLE
    hold = 0
    pending: int | None = None
    visits_at_quorum: np.ndarray | None = None
    visits_at_move: np.ndarray | None = None
    leader_changed = False
    stop_signal_events = 0
    same_site_stops = 0
    cross_site_stops = 0
    if inhibition not in _INHIBITION:
        raise KeyError(inhibition)

    def start_outbound(scout: int, chosen: int) -> None:
        site[scout] = chosen
        phase[scout] = PHASE_OUT
        timer[scout] = TRAVEL
        dance[scout] = 0.0

    def best_visited(snapshot: np.ndarray | None) -> int | None:
        if snapshot is None:
            return None
        known = [index for index in range(n_sites) if int(snapshot[:, index].sum()) > 0]
        if not known:
            return None
        return max(known, key=lambda index: (float(quality[index]), -index))

    for cycle in range(N_CYCLES):
        phase_at_start = phase.copy()
        timer_at_start = timer.copy()
        dance_at_start = dance.copy()
        for scout in range(N_SCOUTS):
            if phase_at_start[scout] in (PHASE_OUT, PHASE_IN) and timer_at_start[scout] > 0:
                timer[scout] = int(timer_at_start[scout] - 1)
                if timer[scout] == 0 and phase_at_start[scout] == PHASE_OUT:
                    phase[scout] = PHASE_INSPECT
                elif timer[scout] == 0 and phase_at_start[scout] == PHASE_IN:
                    estimate = float(np.clip(quality[site[scout]] + rng.normal(0.0, QUALITY_NOISE), 0.0, 1.0))
                    dance[scout] = INITIAL_CIRCUITS * estimate
                    phase[scout] = PHASE_DANCE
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
                    phase[scout] = PHASE_SILENT
        for scout in range(N_SCOUTS):
            if phase_at_start[scout] != PHASE_SILENT:
                continue
            draw = float(rng.random())
            if draw < P_REVISIT:
                phase[scout] = PHASE_OUT
                timer[scout] = TRAVEL
                revisit_events += 1
            elif draw < P_REVISIT + P_LEAVE:
                site[scout] = -1
                phase[scout] = PHASE_UNASSOC
                timer[scout] = 0
                dance[scout] = 0.0
        if inhibition != "none":
            for scout in range(N_SCOUTS):
                if phase[scout] not in (PHASE_DANCE, PHASE_SILENT) or site[scout] < 0:
                    continue
                if float(rng.random()) >= P_STOP_SIGNAL:
                    continue
                candidates = []
                for other in range(N_SCOUTS):
                    if phase[other] != PHASE_DANCE or dance[other] <= 0.0:
                        continue
                    if inhibition == "targeted" and int(site[other]) == int(site[scout]):
                        continue
                    candidates.append(other)
                if not candidates:
                    continue
                target = candidates[int(rng.integers(0, len(candidates)))]
                same_site = int(site[target]) == int(site[scout])
                dance[target] = 0.0
                phase[target] = PHASE_SILENT
                stop_signal_events += 1
                if same_site:
                    same_site_stops += 1
                else:
                    cross_site_stops += 1
        open_sites = [index for index in range(n_sites) if discover_at[index] <= cycle]
        for scout in range(N_SCOUTS):
            if phase[scout] != PHASE_UNASSOC or not open_sites:
                continue
            if float(rng.random()) < P_DISCOVER:
                chosen = open_sites[int(rng.integers(0, len(open_sites)))]
                start_outbound(scout, chosen)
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
            visits_at_quorum = visits.copy()
        if quorum_time is not None and implementation_time is None and cycle > quorum_time and len(leaders) == 1 and leaders[0] != quorum_site:
            leader_changed = True
        if cycle >= eligible and len(leaders) == 1:
            if leaders[0] == pending:
                hold += 1
            else:
                pending = leaders[0]
                hold = 1
            if hold >= HOLD and implementation_time is None:
                implementation_time = cycle
                implementation_site = leaders[0]
                visits_at_move = visits.copy()
        elif cycle >= eligible:
            pending = None
            hold = 0

    eventual_known = [index for index in range(n_sites) if discover_at[index] < N_CYCLES]
    best_eventual = max(eventual_known, key=lambda index: (float(quality[index]), -index))
    best_at_quorum = best_visited(visits_at_quorum)
    best_at_move = best_visited(visits_at_move)
    late_open = int(discover_at[1]) if n_sites > 1 else 0
    late_visits_at_quorum = 0 if visits_at_quorum is None else int(visits_at_quorum[:, 1].sum())
    return {
        "quorum_time": quorum_time,
        "quorum_site": quorum_site,
        "implementation_time": implementation_time,
        "implementation_site": implementation_site,
        "revisit_events": int(revisit_events),
        "stop_signal_events": stop_signal_events,
        "same_site_stops": same_site_stops,
        "cross_site_stops": cross_site_stops,
        "best_known_at_quorum": best_at_quorum,
        "best_known_at_move": best_at_move,
        "best_available_in_trial": int(best_eventual),
        "site_selected": implementation_site,
        "quorum_reached": quorum_time is not None,
        "reversible_at_quorum": bool(quorum_time is not None and (implementation_time is None or implementation_time > quorum_time)),
        "move_can_be_reversed": False,
        "leader_changed_before_move": bool(leader_changed),
        "quorum_before_late_open": bool(quorum_time is not None and quorum_time < late_open),
        "quorum_before_late_dance": bool(quorum_time is not None and quorum_time < late_open + FIRST_DANCE_CYCLE),
        "late_visits_at_quorum": late_visits_at_quorum,
        "move_matches_known": None if implementation_site is None or best_at_move is None else implementation_site == best_at_move,
        "move_matches_eventual": None if implementation_site is None else implementation_site == best_eventual,
        "quorum_matches_known": None if quorum_site is None or best_at_quorum is None else quorum_site == best_at_quorum,
        "quorum_matches_eventual": None if quorum_site is None else quorum_site == best_eventual,
        "known_quality": None if best_at_quorum is None else float(quality[best_at_quorum]),
        "eventual_quality": float(quality[best_eventual]),
        "eligible_cycle": int(eligible),
        "late_open": late_open,
        "first_possible_late_dance": late_open + FIRST_DANCE_CYCLE,
    }


def _mean(values: list[float]) -> float | None:
    if not values:
        return None
    return float(np.mean(values))


def _fraction(flags: list[bool]) -> float:
    if not flags:
        return 0.0
    return float(np.mean(flags))


def _summarize_schedule(rows: list[dict[str, Any]]) -> dict[str, Any]:
    both = [row for row in rows if row["quorum_time"] is not None and row["implementation_time"] is not None]
    separated = [row["implementation_time"] > row["quorum_time"] for row in both]
    known_ok = []
    for row in rows:
        if row["best_known_at_quorum"] is None:
            continue
        known_ok.append(row["known_quality"] <= row["eventual_quality"] + 1e-12)
        if row["late_visits_at_quorum"] == 0 and row["best_known_at_quorum"] == 1:
            known_ok.append(False)
    return {
        "trials": len(rows),
        "stop_signal_events": int(sum(row["stop_signal_events"] for row in rows)),
        "quorum_fraction": _fraction([row["quorum_reached"] for row in rows]),
        "move_fraction": _fraction([row["implementation_time"] is not None for row in rows]),
        "mean_quorum_time": _mean([row["quorum_time"] for row in rows if row["quorum_time"] is not None]),
        "mean_move_time": _mean([row["implementation_time"] for row in rows if row["implementation_time"] is not None]),
        "separation_holds": bool(both) and all(separated),
        "pairs_with_both_times": len(both),
        "reversible_at_quorum_fraction": _fraction([row["reversible_at_quorum"] for row in rows if row["quorum_reached"]]),
        "leader_changed_before_move_fraction": _fraction([row["leader_changed_before_move"] for row in rows]),
        "quorum_before_late_open_fraction": _fraction([row["quorum_before_late_open"] for row in rows]),
        "quorum_before_late_dance_fraction": _fraction([row["quorum_before_late_dance"] for row in rows]),
        "move_matches_known_fraction": _mean([float(row["move_matches_known"]) for row in rows if row["move_matches_known"] is not None]),
        "move_matches_eventual_fraction": _mean([float(row["move_matches_eventual"]) for row in rows if row["move_matches_eventual"] is not None]),
        "quorum_matches_known_fraction": _mean([float(row["quorum_matches_known"]) for row in rows if row["quorum_matches_known"] is not None]),
        "quorum_matches_eventual_fraction": _mean([float(row["quorum_matches_eventual"]) for row in rows if row["quorum_matches_eventual"] is not None]),
        "information_invariant_holds": bool(known_ok) and all(known_ok),
        "mean_revisit_events": _mean([float(row["revisit_events"]) for row in rows]),
        "late_open": rows[0]["late_open"],
        "first_possible_late_dance": rows[0]["first_possible_late_dance"],
        "move_can_be_reversed": False,
    }


def _e245_block(stream: int, seeds: list[int]) -> dict[str, Any]:
    packed = {}
    for name, spec in SCHEDULES.items():
        rows = []
        for seed in seeds:
            rng = np.random.default_rng([stream, seed, spec["id"]])
            rows.append(run_scheduled_trial(rng, SCHEDULE_QUALITIES, spec["discover_at"]))
        packed[name] = _summarize_schedule(rows)
    return packed


def e245_hypotheses(primary: dict[str, Any], heldout: dict[str, Any]) -> dict[str, Any]:
    opens = [SCHEDULES[name]["discover_at"][1] for name in ("before", "near", "after")]
    placement = opens == [0, 5, 8] and opens[0] < E242_RECORDED_QUORUM_MEAN < opens[2]
    near_is_integer_cycle = SCHEDULES["near"]["discover_at"][1] == 5
    silence = all(block[name]["stop_signal_events"] == 0 for block in (primary, heldout) for name in SCHEDULES)
    separated = all(
        block[name]["separation_holds"] and block[name]["pairs_with_both_times"] > 0
        for block in (primary, heldout)
        for name in SCHEDULES
    )
    invariant = all(block[name]["information_invariant_holds"] for block in (primary, heldout) for name in SCHEDULES)
    recorded = all(
        "move_matches_known_fraction" in block[name] and "move_matches_eventual_fraction" in block[name]
        for block in (primary, heldout)
        for name in SCHEDULES
    )
    return {
        "H1_schedules_are_the_declared_open_times_and_inhibition_is_absent": {
            "supported": placement and near_is_integer_cycle and silence and FIRST_DANCE_CYCLE == 5,
            "evidence_label": "implementation_verification",
            "rule": "The late site opens at cycles 0, 5, and 8. Cycle 5 is the integer at the recorded E242 mean quorum of 5.30. Cycle 8 is after that mean. Stop-signal events are 0. First dance remains five cycles after discovery. No open time was changed after the run.",
        },
        "H2_quorum_and_the_move_stay_separate_on_every_schedule": {
            "supported": separated,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "Where both a quorum and a move are recorded, the move cycle is later. Each schedule on each block records at least one such pair. The better site winning is not this rule.",
        },
        "H3_known_site_and_eventual_site_are_scored_separately": {
            "supported": invariant and recorded,
            "evidence_label": "implementation_verification",
            "rule": "The best visited site at quorum is never better than the best site the trial makes available. A late site with no visits by quorum is not the known site. Move-versus-known and move-versus-eventual are both stored. Neither fraction has a minimum.",
        },
    }


def e245_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else list(seeds)
    primary = _e245_block(E245_PRIMARY_STREAM, seeds)
    heldout = _e245_block(E245_HELDOUT_STREAM, seeds)
    hypotheses = e245_hypotheses(primary, heldout)
    synthetic = all(item["supported"] for item in hypotheses.values() if item["evidence_label"] == "synthetic_mechanism_evidence")
    implementation = all(item["supported"] for item in hypotheses.values() if item["evidence_label"] == "implementation_verification")
    return {
        "experiment_id": "E245",
        "follows": "E242",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "stop_signals": "not_implemented",
        "replaces_e242_scores": False,
        "replaces_e238_scores": False,
        "parameters_adjusted_after_results": False,
        "choice_quality_is_descriptive_only": True,
        "speed_comparison": "unresolved",
        "evidence_labels": {
            "implementation_verification": "established" if implementation else "not_established",
            "synthetic_mechanism_evidence": "established" if synthetic else "not_established",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "comparison": (
            "Scout parameters match E242 except the late site's open cycle. "
            "Qualities stay 0.4 and 0.9. The time-resolved rule is the only condition. "
            "Before, near, and after mean the late site opens at cycles 0, 5, and 8. "
            "Cycle 5 is the recorded E242 delayed quorum mean of 5.30, not a value fit on these trials. "
            "A scout who finds the late site on its open cycle cannot dance until five cycles later. "
            "The selected site is compared with the best site already visited and with the best site offered in the trial. "
            "Targeted inhibition is not in this run."
        ),
        "placement_anchor": {
            "e242_delayed_time_resolved_mean_quorum": E242_RECORDED_QUORUM_MEAN,
            "schedules": {name: list(spec["discover_at"]) for name, spec in SCHEDULES.items()},
            "qualities": list(SCHEDULE_QUALITIES),
        },
        "copied_constants": {
            "scouts": N_SCOUTS,
            "cycles": N_CYCLES,
            "quorum": QUORUM,
            "hold": HOLD,
            "travel": TRAVEL,
            "decay": DECAY,
            "initial_circuits": INITIAL_CIRCUITS,
            "discover": P_DISCOVER,
            "revisit": P_REVISIT,
            "leave": P_LEAVE,
            "recruit_alpha": RECRUIT_ALPHA,
            "quality_noise": QUALITY_NOISE,
            "first_dance_cycle": FIRST_DANCE_CYCLE,
        },
        "seeds": seeds,
        "primary_stream": E245_PRIMARY_STREAM,
        "heldout_stream": E245_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
    }


def _e251_cell(rows: list[dict[str, Any]], inhibition: str) -> dict[str, Any]:
    summary = _summarize_schedule(rows)
    summary["inhibition"] = inhibition
    summary["same_site_stops"] = int(sum(row["same_site_stops"] for row in rows))
    summary["cross_site_stops"] = int(sum(row["cross_site_stops"] for row in rows))
    return summary


def _e251_block(stream: int, seeds: list[int]) -> dict[str, Any]:
    packed: dict[str, Any] = {}
    for arm, arm_id in _INHIBITION.items():
        packed[arm] = {}
        for name, spec in SCHEDULES.items():
            rows = []
            for seed in seeds:
                rng = np.random.default_rng([stream, seed, int(spec["id"]), arm_id])
                rows.append(
                    run_scheduled_trial(
                        rng,
                        SCHEDULE_QUALITIES,
                        spec["discover_at"],
                        inhibition=arm,
                    )
                )
            packed[arm][name] = _e251_cell(rows, arm)
    return packed


def e251_hypotheses(primary: dict[str, Any], heldout: dict[str, Any]) -> dict[str, Any]:
    """Structural checks only. No arm is required to select the eventual best site."""
    schedules = tuple(SCHEDULES)
    blocks = (primary, heldout)
    declared = {"before": 0, "near": 5, "after": 8}
    none_silent = all(
        block["none"][name]["stop_signal_events"] == 0
        and block["none"][name]["same_site_stops"] == 0
        and block["none"][name]["cross_site_stops"] == 0
        for block in blocks
        for name in schedules
    )
    opens_hold = all(
        block[arm][name]["late_open"] == declared[name]
        and block[arm][name]["first_possible_late_dance"] == declared[name] + FIRST_DANCE_CYCLE
        for block in blocks
        for arm in _INHIBITION
        for name in schedules
    )
    separated = all(
        block["none"][name]["separation_holds"] and block["none"][name]["pairs_with_both_times"] > 0
        for block in blocks
        for name in schedules
    )
    indiscriminate_hits_both = all(
        block["indiscriminate"][name]["same_site_stops"] > 0
        and block["indiscriminate"][name]["cross_site_stops"] > 0
        for block in blocks
        for name in schedules
    )
    targeted_is_cross_only = all(
        block["targeted"][name]["same_site_stops"] == 0
        and block["targeted"][name]["cross_site_stops"] > 0
        for block in blocks
        for name in schedules
    )
    recorded = all(
        "move_matches_known_fraction" in block[arm][name]
        and "move_matches_eventual_fraction" in block[arm][name]
        for block in blocks
        for arm in _INHIBITION
        for name in schedules
    )
    return {
        "H1_none_records_no_stops_and_the_open_times_stay_declared": {
            "supported": none_silent and opens_hold and separated and FIRST_DANCE_CYCLE == 5 and P_STOP_SIGNAL == 0.30,
            "evidence_label": "implementation_verification",
            "rule": (
                "The none arm records zero stop events on every schedule and both blocks. "
                "Quorum and the move stay separate on that arm. Late-site opens stay at cycles 0, 5, and 8, "
                "and the first dance is still five cycles later. The attempt rate stays 0.30. It was not fit on E245."
            ),
        },
        "H2_indiscriminate_inhibition_stops_both_same_site_and_cross_site_dancers": {
            "supported": indiscriminate_hits_both,
            "evidence_label": "implementation_verification",
            "rule": (
                "On every schedule and both blocks, indiscriminate inhibition records at least one same-site stop "
                "and at least one cross-site stop. A better site being selected is not this rule."
            ),
        },
        "H3_targeted_inhibition_stops_only_a_different_site": {
            "supported": targeted_is_cross_only,
            "evidence_label": "implementation_verification",
            "rule": (
                "On every schedule and both blocks, targeted inhibition records zero same-site stops and at least one "
                "cross-site stop. Seeley et al. 2012, PMID 22157081, is the reference for the targeting distinction. "
                "That paper's rates were not copied."
            ),
        },
        "H4_choice_quality_is_stored_against_known_and_eventual_sites": {
            "supported": recorded and opens_hold,
            "evidence_label": "implementation_verification",
            "rule": (
                "Every arm stores the fraction of moves that match the best site already visited and the fraction "
                "that match the best site offered in the trial. No fraction has a minimum. Open times do not differ across arms."
            ),
        },
    }


def e251_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else list(seeds)
    primary = _e251_block(E251_PRIMARY_STREAM, seeds)
    heldout = _e251_block(E251_HELDOUT_STREAM, seeds)
    hypotheses = e251_hypotheses(primary, heldout)
    implementation = all(
        item["supported"] for item in hypotheses.values() if item["evidence_label"] == "implementation_verification"
    )
    return {
        "experiment_id": "E251",
        "follows": "E245",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "stop_signals": "compared_not_installed",
        "replaces_e245_scores": False,
        "replaces_e242_scores": False,
        "replaces_e238_scores": False,
        "parameters_adjusted_after_results": False,
        "choice_quality_is_descriptive_only": True,
        "better_site_is_not_a_pass_rule": True,
        "speed_comparison": "unresolved",
        "evidence_labels": {
            "implementation_verification": "established" if implementation else "not_established",
            "synthetic_mechanism_evidence": "not_applicable",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "comparison": (
            "The three E245 schedules and the E242 scout parameters stay fixed. "
            "Qualities stay 0.4 and 0.9. Arms are none, indiscriminate, and targeted. "
            "The attempt rate is 0.30, the stop probability declared for E238, reused here and not refit on E245. "
            "A targeted sender skips dancers of its own site. An indiscriminate sender may stop either site. "
            "The none arm draws no stop-signal numbers. "
            "Seeley et al. 2012, PMID 22157081, names the cross-inhibition distinction. Its measured rates are not copied. "
            "Dance decay is still not commitment. "
            "Move-versus-known and move-versus-eventual are stored. Neither fraction has a minimum."
        ),
        "citation": {
            "targeted_cross_inhibition": "Seeley et al. 2012, PMID 22157081",
            "rates_copied": False,
            "attempt_rate_source": "E238 P_STOP 0.30, not refit",
        },
        "placement_anchor": {
            "e242_delayed_time_resolved_mean_quorum": E242_RECORDED_QUORUM_MEAN,
            "schedules": {name: list(spec["discover_at"]) for name, spec in SCHEDULES.items()},
            "qualities": list(SCHEDULE_QUALITIES),
            "attempt_rate": P_STOP_SIGNAL,
        },
        "copied_constants": {
            "scouts": N_SCOUTS,
            "cycles": N_CYCLES,
            "quorum": QUORUM,
            "hold": HOLD,
            "travel": TRAVEL,
            "decay": DECAY,
            "initial_circuits": INITIAL_CIRCUITS,
            "discover": P_DISCOVER,
            "revisit": P_REVISIT,
            "leave": P_LEAVE,
            "recruit_alpha": RECRUIT_ALPHA,
            "quality_noise": QUALITY_NOISE,
            "first_dance_cycle": FIRST_DANCE_CYCLE,
            "stop_attempt_rate": P_STOP_SIGNAL,
        },
        "seeds": seeds,
        "primary_stream": E251_PRIMARY_STREAM,
        "heldout_stream": E251_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
    }


def _kalman(state: dict[str, float], observation: float, measurement_var: float) -> tuple[float, float]:
    predicted = state["variance"] + PROCESS_STD ** 2
    gain = predicted / (predicted + measurement_var)
    innovation = observation - state["mean"]
    nis = (innovation ** 2) / (predicted + measurement_var)
    state["mean"] = state["mean"] + gain * innovation
    state["variance"] = (1.0 - gain) * predicted
    return innovation, nis


def _trajectory(rng: np.random.Generator, world_slope: float) -> list[tuple[float, float, float]]:
    truth = 0.0
    rows = []
    for step in range(TRACK_STEPS):
        truth = truth + float(rng.normal(0.0, PROCESS_STD))
        sensor = open_loop_sensor(step)
        scale = NOISE_FLOOR + world_slope * abs(sensor - truth)
        observation = truth + float(rng.normal(0.0, scale))
        rows.append((truth, sensor, observation))
    return rows


def _measurement_var(arm: str, sensor: float, mean: float, predicted: float, slope: float, rng: np.random.Generator) -> float:
    if arm == "point_wrong":
        return point_measurement_variance(sensor, mean, ASSUMED_WRONG)
    if arm == "predictive_wrong":
        return expected_measurement_variance(sensor, mean, predicted, ASSUMED_WRONG)
    if arm == "predictive_fixed_085":
        return expected_measurement_variance(sensor, mean, predicted, ASSUMED_CORRECT_ON_FIRST)
    if arm == "fixed_floor":
        return NOISE_FLOOR ** 2
    if arm in ("estimated_predictive", "calibration"):
        return expected_measurement_variance(sensor, mean, predicted, slope)
    raise KeyError(arm)


def _run_filter_arm(
    rows: list[tuple[float, float, float]],
    arm: str,
    slope: float,
    rng: np.random.Generator,
    world_slope: float,
) -> dict[str, float]:
    """Score one arm. Truth enters the oracle measurement and the score, not the other updates."""
    state = {"mean": 0.0, "variance": INITIAL_VARIANCE}
    squared = []
    variances = []
    outside = []
    for truth, sensor, observation in rows:
        predicted = state["variance"] + PROCESS_STD ** 2
        if arm == "estimated_particle":
            _particle_update(state, observation, sensor, slope, rng)
        else:
            if arm == "oracle":
                measurement = oracle_measurement_variance(sensor, truth, world_slope)
            else:
                measurement = _measurement_var(arm, sensor, state["mean"], predicted, slope, rng)
            _kalman(state, observation, measurement)
        error = state["mean"] - truth
        variance = max(state["variance"], 1e-12)
        squared.append(error * error)
        variances.append(variance)
        outside.append(abs(error) > CALIBRATION_Z * math.sqrt(variance))
    return {
        "rmse": float(np.sqrt(np.mean(squared))),
        "variance_ratio": float(np.mean(np.array(squared) / np.array(variances))),
        "outside": float(np.mean(outside)),
    }


def _particle_update(state: dict[str, float], observation: float, sensor: float, slope: float, rng: np.random.Generator) -> None:
    predicted = state["variance"] + PROCESS_STD ** 2
    width = math.sqrt(predicted) if predicted > 0.0 else 0.0
    draw = rng.normal(state["mean"], width, size=PARTICLE_COUNT) if width > 0.0 else np.full(PARTICLE_COUNT, state["mean"])
    scales = np.maximum(NOISE_FLOOR + slope * np.abs(sensor - draw), 1e-6)
    log_weight = -0.5 * ((observation - draw) / scales) ** 2 - np.log(scales)
    log_weight -= np.max(log_weight)
    weight = np.exp(log_weight)
    weight /= np.sum(weight)
    mean = float(np.sum(weight * draw))
    variance = float(np.sum(weight * (draw - mean) ** 2))
    state["mean"] = mean
    state["variance"] = max(variance, 1e-8)


def _nis_for_slope(rows: list[tuple[float, float, float]], slope: float) -> float:
    """Mean normalized innovation squared. Observations and the filter only. No truth."""
    state = {"mean": 0.0, "variance": INITIAL_VARIANCE}
    values = []
    for _truth, sensor, observation in rows:
        predicted = state["variance"] + PROCESS_STD ** 2
        measurement = expected_measurement_variance(sensor, state["mean"], predicted, slope)
        _, step_nis = _kalman(state, observation, measurement)
        values.append(step_nis)
    return float(np.mean(values))


def select_slope(stream: int, seeds: list[int], world_slope: float) -> dict[str, Any]:
    """Pick a grid slope by calibration innovations. world_slope builds the data only.

    Every candidate slope is scored on the same calibration trajectories.
    """
    trajectories = []
    for seed in seeds:
        rng = np.random.default_rng([stream, seed, 1])
        trajectories.append(_trajectory(rng, world_slope))
    scores = []
    for slope in SLOPE_GRID:
        nis_values = [_nis_for_slope(rows, slope) for rows in trajectories]
        score = abs(float(np.mean(nis_values)) - 1.0)
        scores.append({"slope": slope, "mean_nis": float(np.mean(nis_values)), "distance": score})
    chosen = min(scores, key=lambda item: (item["distance"], item["slope"]))
    return {
        "chosen_slope": chosen["slope"],
        "grid": scores,
        "uses_truth": False,
        "criterion": "absolute distance of mean normalized innovation squared from 1",
        "calibration_updates": len(SLOPE_GRID) * len(seeds) * TRACK_STEPS,
    }


def _e246_block(stream: int, seeds: list[int], slopes: dict[str, float]) -> dict[str, Any]:
    packed = {}
    for world_name, world_slope in WORLD_SLOPES.items():
        world_id = 1 if world_name == "specified" else 2
        chosen = slopes[world_name]
        arm_rows = {arm: [] for arm in _NOISE_ARMS}
        for seed in seeds:
            data_rng = np.random.default_rng([stream, seed, world_id, 0])
            rows = _trajectory(data_rng, world_slope)
            for arm_index, arm in enumerate(_NOISE_ARMS):
                filter_rng = np.random.default_rng([stream, seed, world_id, arm_index + 3])
                slope = chosen if arm.startswith("estimated") else ASSUMED_WRONG
                arm_rows[arm].append(_run_filter_arm(rows, arm, slope, filter_rng, world_slope))
        estimators = {}
        for arm in _NOISE_ARMS:
            estimators[arm] = {
                "rmse": float(np.mean([row["rmse"] for row in arm_rows[arm]])),
                "variance_ratio": float(np.mean([row["variance_ratio"] for row in arm_rows[arm]])),
                "outside": float(np.mean([row["outside"] for row in arm_rows[arm]])),
                "receives_truth": arm == "oracle",
                "resource_updates": TRACK_STEPS * (PARTICLE_COUNT if arm == "estimated_particle" else 1),
            }
        packed[world_name] = {
            "world_slope": world_slope,
            "estimated_slope": chosen,
            "estimators": estimators,
        }
    return packed


def _closer(block: dict[str, Any], world: str, left: str, right: str) -> bool:
    left_gap = abs(block[world]["estimators"][left]["variance_ratio"] - 1.0)
    right_gap = abs(block[world]["estimators"][right]["variance_ratio"] - 1.0)
    return left_gap < right_gap


def e246_hypotheses(primary: dict[str, Any], heldout: dict[str, Any], calibration: dict[str, Any]) -> dict[str, Any]:
    truth_flags = all(
        block[world]["estimators"][arm]["receives_truth"] is (arm == "oracle")
        for block in (primary, heldout)
        for world in WORLD_SLOPES
        for arm in _NOISE_ARMS
    )
    specified = all(
        _closer(block, "specified", "estimated_predictive", "point_wrong")
        and _closer(block, "specified", "estimated_predictive", "fixed_floor")
        for block in (primary, heldout)
    )
    mismatched = all(
        _closer(block, "mismatched", "estimated_predictive", "point_wrong")
        and _closer(block, "mismatched", "estimated_predictive", "predictive_wrong")
        and _closer(block, "mismatched", "estimated_predictive", "predictive_fixed_085")
        and _closer(block, "mismatched", "estimated_predictive", "fixed_floor")
        for block in (primary, heldout)
    )
    particle = all(
        abs(
            block[world]["estimators"]["estimated_particle"]["variance_ratio"]
            - block[world]["estimators"]["estimated_predictive"]["variance_ratio"]
        )
        < PARTICLE_RATIO_GAP
        and block[world]["estimators"]["estimated_particle"]["receives_truth"] is False
        for block in (primary, heldout)
        for world in WORLD_SLOPES
    )
    split = (
        calibration["specified"]["uses_truth"] is False
        and calibration["mismatched"]["uses_truth"] is False
        and E246_CALIBRATION_STREAM not in (E246_PRIMARY_STREAM, E246_HELDOUT_STREAM)
        and 0.85 not in SLOPE_GRID
        and 1.40 not in SLOPE_GRID
    )
    return {
        "H1_calibration_does_not_read_the_hidden_state": {
            "supported": truth_flags and split,
            "evidence_label": "implementation_verification",
            "rule": "Slope selection minimizes the distance of the mean normalized innovation squared from 1. That innovation is observation minus the filter mean. Oracle is the only arm with receives_truth true. The slope grid does not contain 0.85 or 1.40. Calibration stream 2461 is not an evaluation stream.",
        },
        "H2_estimated_slope_beats_the_wrong_point_and_the_floor_when_the_law_is_0.85": {
            "supported": specified,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "World slope 0.85. The predictive filter that uses the calibration slope is closer to a variance ratio of 1 than point substitution at slope 0.25 and closer than the fixed floor. Both evaluation blocks. RMSE is not this rule.",
        },
        "H3_estimated_slope_beats_both_fixed_slopes_when_neither_matches": {
            "supported": mismatched,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "World slope 1.40. The same estimator is closer to 1 than point slope 0.25, predictive slope 0.25, predictive slope 0.85, and the fixed floor. Both evaluation blocks. A miss means this innovation rule did not adapt.",
        },
        "H4_belief_integration_uses_the_estimated_slope_and_not_the_truth": {
            "supported": particle,
            "evidence_label": "implementation_verification",
            "rule": "Particles reweight the state-dependent Gaussian likelihood under the estimated slope. Their variance ratio stays within 0.25 of the Kalman arm that uses that same slope. Neither receives the truth. Both worlds and both blocks.",
        },
    }


def e246_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = PRIMARY_SEEDS if seeds is None else list(seeds)
    calibration = {name: select_slope(E246_CALIBRATION_STREAM, seeds, slope) for name, slope in WORLD_SLOPES.items()}
    chosen = {name: calibration[name]["chosen_slope"] for name in WORLD_SLOPES}
    primary = _e246_block(E246_PRIMARY_STREAM, seeds, chosen)
    heldout = _e246_block(E246_HELDOUT_STREAM, seeds, chosen)
    hypotheses = e246_hypotheses(primary, heldout, calibration)
    synthetic = all(item["supported"] for item in hypotheses.values() if item["evidence_label"] == "synthetic_mechanism_evidence")
    implementation = all(item["supported"] for item in hypotheses.values() if item["evidence_label"] == "implementation_verification")
    return {
        "experiment_id": "E246",
        "follows": "E243",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "replaces_e233_scores": False,
        "replaces_e239_scores": False,
        "replaces_e243_scores": False,
        "parameters_adjusted_after_results": False,
        "evidence_labels": {
            "implementation_verification": "established" if implementation else "not_established",
            "synthetic_mechanism_evidence": "established" if synthetic else "not_established",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
        "comparison": (
            "The sensor is the E243 open-loop sinusoid. "
            "Point substitution at slope 0.25 plays the role of the E233 point defect and is not a rescore of E233. "
            "Predictive variance at a fixed slope plays the role of the E243 belief estimator and is not a rescore of E239 or E243. "
            "The fixed floor uses the noise floor squared. "
            "The estimated arms freeze one grid slope per world, chosen on calibration stream 2461, and then evaluate on streams 246 and 2460. "
            "Particles integrate the state-dependent likelihood. The oracle uses the truth and is diagnostic only."
        ),
        "constants": {
            "track_steps": TRACK_STEPS,
            "slope_grid": list(SLOPE_GRID),
            "assumed_wrong": ASSUMED_WRONG,
            "assumed_fixed": ASSUMED_CORRECT_ON_FIRST,
            "world_slopes": WORLD_SLOPES,
            "process_std": PROCESS_STD,
            "noise_floor": NOISE_FLOOR,
            "particle_count": PARTICLE_COUNT,
            "particle_ratio_gap": PARTICLE_RATIO_GAP,
            "calibration_z": CALIBRATION_Z,
        },
        "calibration": calibration,
        "seeds": seeds,
        "primary_stream": E246_PRIMARY_STREAM,
        "heldout_stream": E246_HELDOUT_STREAM,
        "calibration_stream": E246_CALIBRATION_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
    }
