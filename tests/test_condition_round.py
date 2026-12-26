import json
from pathlib import Path

import numpy as np

from aia_research.hashing import sha256_file

from aia_research.condition_experiments import (
    ASSUMED_WRONG,
    SCHEDULES,
    SLOPE_GRID,
    _decide,
    generate_case,
    run_scheduled_trial,
)
from aia_research.condition_round import write_condition_results, write_inhibition_result
from aia_research.followup_extensions import (
    BUDGET,
    FEATURE_DIM,
    FIXED_TRAIN,
    _features,
    _order_features,
    _target,
    evaluate_program,
    iter_programs,
    language_contains,
)
from aia_research.followup_models import LATE_OPEN, run_time_resolved_trial

PROJECT = Path(__file__).resolve().parents[1]

E244_SHA = "d718b083e6629ba0a9f0b6cfb374eb9571032f3c1d8be8ca226a7034997aa0d1"
E245_SHA = "f22676ef2fa5dc6a2dbffe58ef9982ec984b2f8e6239db8057e8e7551195a318"
E246_SHA = "57db393addd180b88a2ec5861aed245f59ab1d787af13384c2c967f1a5017f49"
E247_SHA = "82636cb6c5df20e00eb4db17fc3526fc7a9705ec68dc40904f446902362c5de5"
E248_SHA = "198d71ab1c135162fc2fc9369cf590d6566633ae22f0f98785898aea7e638549"
E249_SHA = "4c82a0898698611a944627402e2372ce9bf8632ce39aa91ee03b424b256a92f5"
E250_SHA = "6d059afc9837a1afd79025cb8776f3e738e17d552b47f86087a1df315fcf7785"
E251_SHA = "395af8027bdc34d165122aaa3979f703e7d5fe99520c14cac6c8eeac94ed5f26"
E242_SHA = "60de814ef565cec73a523bde29da1c85ffe0f8cf2fb973bc8bc003d49d4206fd"
E243_SHA = "4bb269b642ba59984d4be896d9e84995533d904bf8c89816d38066d556b1de8f"


def test_independent_observations_are_shared_and_duplicates_collapse() -> None:
    _latent, observations = generate_case(np.random.default_rng([244, 0, 1]), "independent")
    full = _decide(observations, "full")
    blind = _decide(observations, "blind")
    assert full["accepted"] == blind["accepted"]
    assert full["probability"] == blind["probability"]
    _latent, copies = generate_case(np.random.default_rng([244, 0, 2]), "duplicate")
    source = _decide(copies, "source")
    assert source["accepted"] == [0, 1]
    assert _decide(copies, "blind")["accepted"] == list(range(len(copies)))
    book = _decide(copies, "bookkeeping")
    blind_copies = _decide(copies, "blind")
    assert book["probability"] == blind_copies["probability"]
    assert book["fields_read"] > blind_copies["fields_read"]


def test_action_parent_is_invisible_to_source_identity() -> None:
    _latent, observations = generate_case(np.random.default_rng([244, 0, 4]), "action")
    assert _decide(observations, "source")["accepted"] == _decide(observations, "blind")["accepted"]
    assert all(index < 2 for index in _decide(observations, "lineage")["accepted"])
    assert all(index < 2 for index in _decide(observations, "dependency")["accepted"])


def test_scheduled_trial_matches_the_frozen_time_resolved_model() -> None:
    original_rng = np.random.default_rng([7, 1])
    scheduled_rng = np.random.default_rng([7, 1])
    original = run_time_resolved_trial(original_rng, "time_resolved", (0.4, 0.9), (0, LATE_OPEN))
    scheduled = run_scheduled_trial(scheduled_rng, (0.4, 0.9), (0, LATE_OPEN))
    assert scheduled["quorum_time"] == original["quorum_time"]
    assert scheduled["implementation_time"] == original["implementation_time"]
    assert scheduled["implementation_site"] == original["implementation_site"]
    assert scheduled["revisit_events"] == original["revisit_events"]
    assert scheduled["stop_signal_events"] == 0
    assert scheduled["same_site_stops"] == 0
    assert scheduled["cross_site_stops"] == 0
    assert [SCHEDULES[name]["discover_at"][1] for name in ("before", "near", "after")] == [0, 5, 8]
    targeted = run_scheduled_trial(np.random.default_rng([251, 0, 1, 3]), (0.4, 0.9), (0, 0), inhibition="targeted")
    assert targeted["same_site_stops"] == 0
    assert targeted["stop_signal_events"] == targeted["cross_site_stops"]


def test_noise_grid_excludes_the_world_slopes() -> None:
    assert 0.85 not in SLOPE_GRID
    assert 1.40 not in SLOPE_GRID
    assert ASSUMED_WRONG == 0.25


def test_arms_share_the_temporal_feature_width() -> None:
    window = np.array([0, 1, 2, 3, 0, 1])
    rng = np.random.default_rng(1)
    widths = {_features(window, arm, rng).shape for arm in ("order", "symbol_count", "transition", "shuffled")}
    assert widths == {(FEATURE_DIM,)}
    short = _order_features(np.array([1, 2]))
    long = _order_features(np.array([0, 0, 0, 0, 0, 0, 1, 2]))
    assert np.array_equal(short[-8:], long[-8:])


def test_composition_budget_reaches_abs_and_not_product() -> None:
    programs = list(iter_programs())
    assert len(programs) > BUDGET
    abs_target = _target("abs2")
    add_target = _target("add2")
    product = _target("product3")
    assert all(evaluate_program(programs[0], *row) == abs_target(*row) for row in FIXED_TRAIN)
    assert all(evaluate_program(programs[12], *row) == add_target(*row) for row in FIXED_TRAIN)
    assert not any(
        all(evaluate_program(program, *row) == product(*row) for row in FIXED_TRAIN) for program in programs[:BUDGET]
    )
    assert language_contains("product3", programs) is True
    assert language_contains("range3", programs) is False
    assert language_contains("modulo3", programs) is False


def test_condition_writer_refuses_to_replace_a_new_result_and_keeps_old_bytes(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E243" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e243")
    payload = {"experiment_id": "E244", "accepted_as_architecture": False}

    def fake_suite(seeds=None):
        return dict(payload)

    def fake_root(root):
        return {"experiment_id": "E249", "accepted_as_architecture": False, "event_count": None}

    monkeypatch.setattr("aia_research.condition_round.e244_suite", fake_suite)
    monkeypatch.setattr("aia_research.condition_round.e245_suite", lambda seeds=None: {"experiment_id": "E245", "accepted_as_architecture": False})
    monkeypatch.setattr("aia_research.condition_round.e246_suite", lambda seeds=None: {"experiment_id": "E246", "accepted_as_architecture": False})
    monkeypatch.setattr("aia_research.condition_round.e247_suite", lambda seeds=None: {"experiment_id": "E247", "accepted_as_architecture": False})
    monkeypatch.setattr("aia_research.condition_round.e248_suite", lambda seeds=None: {"experiment_id": "E248", "accepted_as_architecture": False})
    monkeypatch.setattr("aia_research.condition_round.e249_suite", fake_root)
    monkeypatch.setattr("aia_research.condition_round.e250_suite", lambda root: {"experiment_id": "E250", "accepted_as_architecture": False, "event_count": None})
    written = write_condition_results(tmp_path, seeds=[0])
    assert frozen.read_bytes() == b"frozen-e243"
    stored = json.loads((tmp_path / written["E244"]).read_text(encoding="utf-8"))
    assert stored["accepted_as_architecture"] is False
    try:
        write_condition_results(tmp_path, seeds=[0])
    except RuntimeError as exc:
        assert "E244" in str(exc)
    else:
        raise AssertionError("second write should refuse")


def test_inhibition_writer_refuses_a_second_e251_and_keeps_e245_bytes(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E245" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e245")

    def fake_suite(seeds=None):
        return {"experiment_id": "E251", "accepted_as_architecture": False, "installed_in_runtime": False}

    monkeypatch.setattr("aia_research.condition_round.e251_suite", fake_suite)
    written = write_inhibition_result(tmp_path, seeds=[0])
    assert frozen.read_bytes() == b"frozen-e245"
    stored = json.loads((tmp_path / written["E251"]).read_text(encoding="utf-8"))
    assert stored["accepted_as_architecture"] is False
    assert stored["installed_in_runtime"] is False
    try:
        write_inhibition_result(tmp_path, seeds=[0])
    except RuntimeError as exc:
        assert "E251" in str(exc)
    else:
        raise AssertionError("second inhibition write should refuse")


def test_condition_result_hashes_remain() -> None:
    expected = {
        "E244": E244_SHA,
        "E245": E245_SHA,
        "E246": E246_SHA,
        "E247": E247_SHA,
        "E248": E248_SHA,
        "E249": E249_SHA,
        "E250": E250_SHA,
        "E251": E251_SHA,
        "E242": E242_SHA,
        "E243": E243_SHA,
    }
    for name, digest in expected.items():
        assert sha256_file(PROJECT / "experiments" / name / "result.json") == digest
