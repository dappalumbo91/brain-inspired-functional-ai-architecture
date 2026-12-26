import inspect
import math
from pathlib import Path

import numpy as np
import pytest

from aia_research import reference_models
from aia_research.hashing import sha256_file
from aia_research.reference_models import (
    DANCE_DECAY_PER_VISIT,
    GAMMA_ATTENUATED,
    GAMMA_ENHANCED,
    GAMMA_ILLUSTRATED,
    QUORUM,
    _speed_difference,
    expected_absolute_normal,
    ideal_amplitude,
    information_curve,
    point_measurement_variance,
    predictive_measurement_variance,
    run_scout_trial,
    write_reference_results,
)

E232_SHA = "c560c40da01ad86057d2836eb4924ca9ec866907bb3bb8086ac9bc664beb4053"
E233_SHA = "a1ae923266dbc2baa37f06d8e3865b9885d3cf580f13fbb93c21ea0c9981c711"
PROJECT = Path(__file__).resolve().parents[1]


def test_reference_module_does_not_import_scored_experiments() -> None:
    source = inspect.getsource(reference_models)
    assert "aia_research.proposed" not in source
    assert "aia_research.studies" not in source


def test_published_scales_stay_at_the_cited_values() -> None:
    assert DANCE_DECAY_PER_VISIT == 15
    assert QUORUM == 15
    assert GAMMA_ENHANCED == -1.0
    assert GAMMA_ILLUSTRATED == 0.22
    assert GAMMA_ATTENUATED == 0.5


def test_slip_equilibrium_spans_the_fourfold_beta_range() -> None:
    enhanced = ideal_amplitude(GAMMA_ENHANCED)
    illustrated = ideal_amplitude(GAMMA_ILLUSTRATED)
    attenuated = ideal_amplitude(GAMMA_ATTENUATED)
    assert enhanced == pytest.approx(0.5)
    assert attenuated == pytest.approx(2.0)
    assert enhanced < illustrated < attenuated
    assert enhanced / attenuated == pytest.approx(0.25)


def test_predictive_variance_uses_the_belief_and_matches_the_point_at_zero_variance() -> None:
    assert expected_absolute_normal(0.0, 1.0) == pytest.approx(math.sqrt(2.0 / math.pi))
    assert predictive_measurement_variance(1.2, 1.2, 0.0) == pytest.approx(point_measurement_variance(1.2, 1.2))
    assert predictive_measurement_variance(0.0, 0.0, 1.0) > point_measurement_variance(0.0, 0.0)
    assert "truth" not in inspect.signature(predictive_measurement_variance).parameters
    assert "truth" in inspect.signature(reference_models.oracle_measurement_variance).parameters


def test_information_curve_peaks_at_the_declared_distance() -> None:
    assert information_curve(0.8) > information_curve(1.6)
    assert information_curve(0.8) > information_curve(0.2)


def test_targeted_inhibition_does_not_stop_a_dancer_for_its_own_site() -> None:
    trial = run_scout_trial(np.random.default_rng([238, 0, 0, 3]), "targeted_inhibition", (1.0, 1.0), (0, 0))
    assert trial["stop_same"] == 0


def test_speed_comparison_is_inconclusive_without_five_decisions() -> None:
    block = {
        "single_cavity": {"full_quorum": {"n_single": 4, "mean_decision_time": 3.0}},
        "split_cavities": {"full_quorum": {"n_single": 10, "mean_decision_time": 8.0}},
    }
    gap, status = _speed_difference(block)
    assert gap is None
    assert status == "inconclusive"


def test_scored_e232_and_e233_hashes_are_unchanged() -> None:
    assert sha256_file(PROJECT / "experiments" / "E232" / "result.json") == E232_SHA
    assert sha256_file(PROJECT / "experiments" / "E233" / "result.json") == E233_SHA


def test_reference_writer_leaves_protected_scores_and_records_both_blocks(tmp_path) -> None:
    for name in ("E232", "E233", "E227", "E228"):
        directory = tmp_path / "experiments" / name
        directory.mkdir(parents=True)
        (directory / "result.json").write_text('{"scored": true}\n', encoding="utf-8")
    before = (tmp_path / "experiments" / "E232" / "result.json").read_bytes()
    written = write_reference_results(tmp_path)
    assert (tmp_path / "experiments" / "E232" / "result.json").read_bytes() == before
    payload = __import__("json").loads((tmp_path / written["e238"]).read_text(encoding="utf-8"))
    assert payload["replaces_e232_scores"] is False
    assert payload["parameters_adjusted_after_results"] is False
    assert payload["empirical_honeybee_workbook_used"] is False
    assert set(payload["hypotheses"]) 
    fish = __import__("json").loads((tmp_path / written["e239"]).read_text(encoding="utf-8"))
    assert fish["replaces_e233_scores"] is False
    assert fish["parameters_adjusted_after_results"] is False
    assert fish["accepted_as_architecture"] is False
