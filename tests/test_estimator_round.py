import inspect
import json
from pathlib import Path

import numpy as np

from aia_research.baseline_experiments import PARTICLE_COUNTS, _carried_step, _collapsed_step
from aia_research.condition_experiments import _kalman
from aia_research.hashing import sha256_file
from aia_research.estimator_experiments import (
    CONDITIONS,
    DIAGNOSTIC_GAP,
    MISMATCHED_OBSERVATION_STD,
    TIMING_REPEATS,
    _carried_constant,
    _collapsed_constant,
    _run_particles,
)
from aia_research.estimator_round import write_estimator_result
from aia_research.followup_models import INITIAL_VARIANCE, NOISE_FLOOR, PROCESS_STD

PROJECT = Path(__file__).resolve().parents[1]
E254_SHA = "233cfeec42e4853e3b2979e089a79bdcabb2a185c56464e812d1ea425a15b020"
E258_SHA = "0c45311d4db378f339b7df63744555f58b2a4955b5e17f3af1564dd44dc15b90"
E259_SHA = "a5bf4853410fbf31db215149007412f19ea529b36532d8ef8bee5b43b2693319"


def test_slope_zero_matches_the_constant_noise_floor() -> None:
    left = {"mean": 0.2, "variance": INITIAL_VARIANCE}
    right = {"mean": 0.2, "variance": INITIAL_VARIANCE}
    _collapsed_step(left, 0.35, 1.7, 0.0, np.random.default_rng([259, 0]), PARTICLE_COUNTS[0])
    _collapsed_constant(right, 0.35, NOISE_FLOOR, np.random.default_rng([259, 0]), PARTICLE_COUNTS[0])
    assert left == right
    start = np.random.default_rng([259, 1]).normal(0.0, 1.0, size=PARTICLE_COUNTS[0])
    carried_left = _carried_step(start.copy(), -0.4, 3.0, 0.0, np.random.default_rng([259, 2]))
    carried_right = _carried_constant(start.copy(), -0.4, NOISE_FLOOR, np.random.default_rng([259, 2]))
    assert np.array_equal(carried_left[0], carried_right[0])
    assert carried_left[2] == carried_right[2]
    assert carried_left[3] == carried_right[3]
    assert carried_left[1]["resampled"] is True
    assert "truth" not in inspect.signature(_collapsed_step).parameters
    assert "truth" not in inspect.signature(_carried_step).parameters
    assert "truth" not in inspect.signature(_run_particles).parameters
    assert "truth" not in inspect.signature(_kalman).parameters


def test_collapsed_update_does_not_resample_and_carried_update_does() -> None:
    collapsed_source = inspect.getsource(_collapsed_step)
    carried_source = inspect.getsource(_carried_step)
    adapter_source = inspect.getsource(_collapsed_constant) + inspect.getsource(_carried_constant)
    assert "resampled" in collapsed_source and "False" in collapsed_source
    assert "_systematic_resample" in carried_source
    for source in (collapsed_source, carried_source, adapter_source):
        assert "if ess" not in source
        assert "ess <" not in source
        assert "ess >" not in source
    assert PARTICLE_COUNTS == (32, 128, 512)
    assert DIAGNOSTIC_GAP == 0.25
    assert TIMING_REPEATS == 100
    assert MISMATCHED_OBSERVATION_STD == 0.50
    assert MISMATCHED_OBSERVATION_STD != NOISE_FLOOR
    names = {row["name"] for row in CONDITIONS}
    assert names == {"matched_linear_gaussian", "shared_wrong_noise"}
    matched = next(row for row in CONDITIONS if row["name"] == "matched_linear_gaussian")
    mismatched = next(row for row in CONDITIONS if row["name"] == "shared_wrong_noise")
    assert matched["use_existing_slope_zero"] is True
    assert matched["kalman_is_the_generating_process_posterior"] is True
    assert mismatched["kalman_is_the_generating_process_posterior"] is False
    assert mismatched["assumed_std"] != mismatched["generating_std"]


def test_one_kalman_step_matches_the_scalar_update() -> None:
    state = {"mean": 0.0, "variance": INITIAL_VARIANCE}
    measurement_var = NOISE_FLOOR ** 2
    predicted = INITIAL_VARIANCE + PROCESS_STD ** 2
    gain = predicted / (predicted + measurement_var)
    _kalman(state, 1.0, measurement_var)
    assert state["mean"] == gain * 1.0
    assert state["variance"] == (1.0 - gain) * predicted


def test_same_observations_ignore_a_paired_truth() -> None:
    observations = [0.1, -0.2, 0.4, 0.0]
    first, _elapsed = _run_particles(observations, "collapsed", 32, NOISE_FLOOR, True, np.random.default_rng([259, 4]))
    second, _elapsed = _run_particles(list(observations), "collapsed", 32, NOISE_FLOOR, True, np.random.default_rng([259, 4]))
    assert [step["mean"] for step in first] == [step["mean"] for step in second]
    assert all(step["resampled"] is False for step in first)


def test_estimator_writer_refuses_a_second_result(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E258" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e258")
    side = tmp_path / "experiments" / "D04" / "signal_report.json"
    side.parent.mkdir(parents=True)
    side.write_bytes(b"frozen-signal")

    def fake(seeds=None):
        return {
            "experiment_id": "E259",
            "accepted_as_architecture": False,
            "installed_in_runtime": False,
            "filter_promoted": False,
        }

    monkeypatch.setattr("aia_research.estimator_round.e259_suite", fake)
    written = write_estimator_result(tmp_path, seeds=[0])
    assert frozen.read_bytes() == b"frozen-e258"
    assert side.read_bytes() == b"frozen-signal"
    stored = json.loads((tmp_path / written["E259"]).read_text(encoding="utf-8"))
    assert stored["accepted_as_architecture"] is False
    assert stored["filter_promoted"] is False
    try:
        write_estimator_result(tmp_path, seeds=[0])
    except RuntimeError as exc:
        assert "E259" in str(exc)
    else:
        raise AssertionError("second estimator write should refuse")


def test_e259_result_hash_remains_and_earlier_results_are_unchanged() -> None:
    assert sha256_file(PROJECT / "experiments" / "E259" / "result.json") == E259_SHA
    assert sha256_file(PROJECT / "experiments" / "E258" / "result.json") == E258_SHA
    assert sha256_file(PROJECT / "experiments" / "E254" / "result.json") == E254_SHA
    stored = json.loads((PROJECT / "experiments" / "E259" / "result.json").read_text(encoding="utf-8"))
    assert stored["accepted_as_architecture"] is False
    assert stored["filter_promoted"] is False
    assert stored["replaces_e254_scores"] is False
    assert stored["replaces_e258_scores"] is False
    assert stored["preserved_benchmarks"]["E258"] == E258_SHA
    assert stored["preserved_benchmarks"]["E254"] == E254_SHA
