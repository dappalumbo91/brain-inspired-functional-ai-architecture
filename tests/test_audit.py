import inspect
import json

import numpy as np

from aia_research import audit_impl, proposed
from aia_research.audits import compare_e232, compare_e233, write_audit_artifacts
from aia_research.hashing import sha256_file


def test_second_writing_does_not_import_the_scored_module() -> None:
    source = inspect.getsource(audit_impl)
    assert "aia_research.proposed" not in source


def test_frozen_constants_still_match_the_specification() -> None:
    assert proposed.PROCESS_STD == audit_impl.PROCESS_STD
    assert proposed.NOISE_FLOOR == audit_impl.NOISE_FLOOR
    assert proposed.NOISE_SLOPE == audit_impl.NOISE_SLOPE
    assert proposed.SENSOR_GAIN == audit_impl.SENSOR_GAIN
    assert proposed.INITIAL_VARIANCE == audit_impl.INITIAL_VARIANCE
    assert proposed.PRIMARY_TAU == audit_impl.PRIMARY_TAU
    assert list(proposed.E232_SEEDS) == audit_impl.E232_SEEDS
    assert [row["name"] for row in proposed.CELLS] == [row["name"] for row in audit_impl.CELLS]


def test_tie_abstains_in_the_second_writing() -> None:
    bits = [1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0]
    assert audit_impl.majority_choice(bits, "lead", 1) is None
    assert audit_impl.majority_choice(bits, "tie_wrong") == 0
    assert audit_impl.corroboration_choice([1] * 12, [0] * 12) is None


def test_certain_private_votes_follow_the_bits() -> None:
    sources = audit_impl.assign_sources("private", 12, 3)
    certain = audit_impl.draw_bits(np.random.default_rng(5), sources, 1.0, 0.0)
    assert certain == [1] * 12
    assert audit_impl.majority_choice(certain, "lead", 4) == 1
    none_correct = audit_impl.draw_bits(np.random.default_rng(5), sources, 0.0, 0.0)
    assert none_correct == [0] * 12
    assert audit_impl.policy_choice("broadcast", none_correct, sources, 3) == 0


def test_rates_use_the_seed_denominator() -> None:
    counted = audit_impl.rates([1, 0, None, 1])
    assert counted["false_n"] + counted["correct_n"] + counted["abstain_n"] == 4
    assert counted["false_commit"] == 0.25
    assert counted["conditional_false_given_commitment"] == 1 / 3


def test_e232_second_writing_matches_every_scored_rate() -> None:
    report = compare_e232()
    assert report["mismatches"] == []
    assert report["implementation_matches"] is True
    assert report["denominator_check_passed"] is True
    assert report["hypotheses"]["H1_corroboration_beats_majority_on_shared_bloc"] is False
    assert report["hypotheses"]["H2_majority_beats_broadcast_when_errors_are_independent"] is True
    assert report["hypotheses"]["H3_delivery_ack_adds_no_evidence"] is True
    assert report["hypotheses"]["H4_coding_a_tie_as_wrong_raises_false_commits"] is True


def test_e232_grid_is_deterministic() -> None:
    first = audit_impl.e232_grid([0, 1, 2])
    second = audit_impl.e232_grid([0, 1, 2])
    assert first["hypotheses"] == second["hypotheses"]
    assert first["cells"][0]["choices"] == second["cells"][0]["choices"]


def test_filter_functions_do_not_accept_the_hidden_truth() -> None:
    for function in (audit_impl.measurement_variance, audit_impl.acquisition_decision, audit_impl.apply_update, audit_impl.move_sensor):
        assert "truth" not in inspect.signature(function).parameters


def test_measurement_variance_follows_the_estimate_gap() -> None:
    near = audit_impl.measurement_variance(sensor=1.0, estimate=1.0)
    far = audit_impl.measurement_variance(sensor=1.0, estimate=3.0)
    world = audit_impl.world_noise_std(sensor=1.0, truth=3.0) ** 2
    assert near == audit_impl.NOISE_FLOOR ** 2
    assert far == world
    assert near != world


def test_gate_compares_a_standard_deviation() -> None:
    quiet, _, quiet_std = audit_impl.acquisition_decision("std_gate", 0, 0.01, 0.0, 0.0, 0.45, None)
    loud, _, loud_std = audit_impl.acquisition_decision("std_gate", 0, 1.0, 0.0, 0.0, 0.45, None)
    assert quiet_std == np.sqrt(0.01)
    assert quiet is False
    assert loud_std == 1.0
    assert loud is True


def test_skip_predicts_then_moves_without_an_update() -> None:
    row = audit_impl.kalman_episode(3, "first_k", steps=1, budget=0)
    assert row["observations"] == 0.0
    assert row["operation_prefix"] == ["predict", "decide", "skip", "no_update", "move_sensor"]
    assert row["r_matches_estimate_steps"] == 1


def test_one_step_matches_hand_arithmetic_and_the_scored_filter() -> None:
    hand = audit_impl.hand_first_step(0)
    episode = audit_impl.kalman_episode(0, "always", steps=1)
    scored = proposed._kalman_episode(0, "always", steps=1)
    assert episode["rmse"] == scored["rmse"]
    assert episode["observations"] == scored["observations"]
    assert episode["rmse"] == abs(hand["estimate"] - hand["truth"])
    assert episode["variance_ratio_mean"] == (hand["estimate"] - hand["truth"]) ** 2 / hand["variance"]
    assert hand["r_var"] == audit_impl.measurement_variance(0.0, 0.0)


def test_e233_second_writing_matches_every_scored_arm() -> None:
    report = compare_e233()
    assert report["mismatches"] == []
    assert report["implementation_matches"] is True
    assert report["scored_primary_supported"] is False
    geometry = report["primary_geometry"]
    assert geometry["r_matches_estimate_steps"] == geometry["steps_total"]
    assert geometry["steps_where_geometry_differs_and_r_ignores_truth"] > 0


def test_audit_writer_leaves_scored_results_byte_for_byte(tmp_path) -> None:
    for name in ("E232", "E233"):
        directory = tmp_path / "experiments" / name
        directory.mkdir(parents=True)
        (directory / "result.json").write_text('{"scored": true}\n', encoding="utf-8")
    before = {
        path: sha256_file(path)
        for path in (tmp_path / "experiments" / "E232" / "result.json", tmp_path / "experiments" / "E233" / "result.json")
    }
    written = write_audit_artifacts(tmp_path)
    after = {
        path: sha256_file(path)
        for path in (tmp_path / "experiments" / "E232" / "result.json", tmp_path / "experiments" / "E233" / "result.json")
    }
    assert before == after
    payload = json.loads((tmp_path / written["e232"]).read_text(encoding="utf-8"))
    assert payload["replaces_scores"] is False
    assert payload["implementation_matches"] is True
    applied = [row["class"] for row in payload["classifications"] if row["applies"]]
    assert applied == ["biological_mismatch", "conceptual_limitation"]
    e233 = json.loads((tmp_path / written["e233"]).read_text(encoding="utf-8"))
    applied_233 = [row["class"] for row in e233["classifications"] if row["applies"]]
    assert applied_233 == ["biological_mismatch", "mathematical_mismatch", "conceptual_limitation"]
