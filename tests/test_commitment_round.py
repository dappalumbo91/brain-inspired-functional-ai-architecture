import inspect
import json
from pathlib import Path

import numpy as np

from aia_research.commitment_experiments import (
    COMPARABLE_QUALITIES,
    DEADLOCK_QUALITIES,
    E260_ARMS,
    E260_CONDITIONS,
    LATE_OPEN,
    e260_suite,
)
from aia_research.commitment_round import write_commitment_result
from aia_research.condition_experiments import P_STOP_SIGNAL, SCHEDULE_QUALITIES, run_scheduled_trial
from aia_research.hashing import sha256_file

PROJECT = Path(__file__).resolve().parents[1]
E259_SHA = "a5bf4853410fbf31db215149007412f19ea529b36532d8ef8bee5b43b2693319"
E253_SHA = "672f2edebb5f7be3c204fce65dbc46441a0f9303e529bdb666aebd74ba20c5d4"


def test_schedules_and_stop_rate_stay_at_the_declared_values() -> None:
    assert P_STOP_SIGNAL == 0.30
    assert E260_ARMS == ("none", "indiscriminate", "targeted")
    assert E260_CONDITIONS["competing_recruitment"]["qualities"] == SCHEDULE_QUALITIES
    assert E260_CONDITIONS["competing_recruitment"]["discover_at"] == (0, 0)
    assert E260_CONDITIONS["comparable_alternatives"]["qualities"] == COMPARABLE_QUALITIES == (0.7, 0.9)
    assert E260_CONDITIONS["deadlock"]["qualities"] == DEADLOCK_QUALITIES == (0.7, 0.7)
    assert E260_CONDITIONS["late_site"]["discover_at"] == (0, LATE_OPEN) == (0, 8)
    assert E260_CONDITIONS["late_site"]["timing_result_only"] is True
    assert E260_CONDITIONS["deadlock"]["role"] == "deadlock_resolution"
    source = inspect.getsource(run_scheduled_trial)
    assert "inhibition == \"targeted\" and int(site[other]) == int(site[scout])" in source
    assert "truth" not in inspect.signature(run_scheduled_trial).parameters
    assert "best_site" not in inspect.signature(run_scheduled_trial).parameters


def test_one_trial_does_not_rank_equal_sites_or_feed_a_better_site_index() -> None:
    none = run_scheduled_trial(np.random.default_rng([260, 0, 3, 1]), (0.7, 0.7), (0, 0), inhibition="none")
    targeted = run_scheduled_trial(np.random.default_rng([260, 0, 3, 3]), (0.7, 0.7), (0, 0), inhibition="targeted")
    assert none["stop_signal_events"] == 0
    assert targeted["same_site_stops"] == 0
    payload = e260_suite(seeds=[0])
    assert payload["equal_site_accuracy_ranks_arms"] is False
    assert payload["inhibition_promoted"] is False
    assert payload["late_site_eventual_match_ranks_arms"] is False
    assert payload["hypotheses"]["H1_four_conditions_three_arms_and_the_stop_rate_stay_declared"]["supported"] is False
    assert payload["evidence_labels"]["synthetic_mechanism_evidence"] == "not_applicable"
    assert payload["evidence_labels"]["architectural_evidence"] == "not_established"
    late = payload["primary"]["late_site"]["targeted"]
    assert late["timing_result_only"] is True
    assert late["accuracy_given_move_ranks_arms"] is False
    deadlock = payload["primary"]["deadlock"]["none"]
    if deadlock["n_moves"] == 0:
        assert deadlock["accuracy_given_move"] is None
    else:
        assert deadlock["accuracy_given_move"] == 1.0


def test_commitment_writer_refuses_a_second_result(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E259" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e259")
    side = tmp_path / "experiments" / "D04" / "signal_report.json"
    side.parent.mkdir(parents=True)
    side.write_bytes(b"frozen-signal")

    def fake(seeds=None):
        return {
            "experiment_id": "E260",
            "accepted_as_architecture": False,
            "installed_in_runtime": False,
            "inhibition_promoted": False,
            "equal_site_accuracy_ranks_arms": False,
        }

    monkeypatch.setattr("aia_research.commitment_round.e260_suite", fake)
    written = write_commitment_result(tmp_path, seeds=[0])
    assert frozen.read_bytes() == b"frozen-e259"
    assert side.read_bytes() == b"frozen-signal"
    stored = json.loads((tmp_path / written["E260"]).read_text(encoding="utf-8"))
    assert stored["accepted_as_architecture"] is False
    assert stored["inhibition_promoted"] is False
    assert stored["equal_site_accuracy_ranks_arms"] is False
    try:
        write_commitment_result(tmp_path, seeds=[0])
    except RuntimeError as exc:
        assert "E260" in str(exc)
    else:
        raise AssertionError("second commitment write should refuse")


E260_SHA = "f85469c274449faed3c14b711716b0894d3b9d782c3eeac0148d69c7ceb2f2d3"


def test_e260_result_hash_remains_and_earlier_results_are_unchanged() -> None:
    assert sha256_file(PROJECT / "experiments" / "E260" / "result.json") == E260_SHA
    assert sha256_file(PROJECT / "experiments" / "E259" / "result.json") == E259_SHA
    assert sha256_file(PROJECT / "experiments" / "E253" / "result.json") == E253_SHA
    stored = json.loads((PROJECT / "experiments" / "E260" / "result.json").read_text(encoding="utf-8"))
    assert stored["accepted_as_architecture"] is False
    assert stored["inhibition_promoted"] is False
    assert stored["equal_site_accuracy_ranks_arms"] is False
    assert stored["stop_rate_retuned"] is False
    assert stored["replaces_e253_scores"] is False
    assert stored["replaces_e259_scores"] is False
    assert stored["preserved_benchmarks"]["E259"] == E259_SHA
    assert stored["preserved_benchmarks"]["E253"] == E253_SHA
    assert stored["evidence_labels"]["synthetic_mechanism_evidence"] == "not_applicable"
    assert stored["evidence_labels"]["architectural_evidence"] == "not_established"
