import inspect
import json
from pathlib import Path

import numpy as np
import pytest

from aia_research.field_coupling import (
    CLASSIFICATION_RULE,
    COUPLING_OFFSETS,
    INNOVATION_SD,
    LAG,
    MODEL_NAMES,
    N_HELD,
    N_INNER_FIT,
    N_INNER_SELECT,
    N_LANES,
    N_ROWS,
    N_TRAIN,
    PENALTY_EXPONENTS,
    RECOVERY_MINIMUM,
    REPLICATES,
    RESIDUAL_TARGET_START,
    SEED_STREAM,
    TRUE_TO_FAMILY,
    classify_mse,
    coupling_step,
    evaluate_series,
    fit_ar2,
    fit_shared,
    gate_from_records,
    generate_mechanism,
    lag_design,
    linear_detrend_from_training,
    mean_squared_error,
    predict_ar2,
    predict_ridge,
    predict_shared,
    ridge_fit,
    spectral_radius,
    _field_wave,
    _residual_from_shared,
)
from aia_research.field_coupling_round import write_field_result
from aia_research.hashing import sha256_file

PROJECT = Path(__file__).resolve().parents[1]
E261_SHA = "e22ee3fc2aa47fdc58a3c1ce81b3ccb9e70b091a3917e8e28bbe1f6c28eca9d8"


def test_registered_split_and_grid_are_fixed() -> None:
    assert N_ROWS == 1978
    assert N_LANES == 64
    assert N_TRAIN == 1384
    assert N_HELD == 594
    assert N_INNER_FIT == 968
    assert N_INNER_SELECT == 416
    assert N_TRAIN + N_HELD == N_ROWS
    assert N_INNER_FIT + N_INNER_SELECT == N_TRAIN
    assert PENALTY_EXPONENTS == (-4, -3, -2, -1, 0, 1, 2, 3)
    assert REPLICATES == 20
    assert RECOVERY_MINIMUM == 16
    assert SEED_STREAM == 262
    assert INNOVATION_SD == 0.30
    assert COUPLING_OFFSETS == (3, 11)
    assert RESIDUAL_TARGET_START == 4
    assert "shared-field" in CLASSIFICATION_RULE
    assert "median" in CLASSIFICATION_RULE
    source = inspect.getsource(evaluate_series)
    assert "select_on_training(train)" in source
    assert "networkx" not in inspect.getsource(inspect.getmodule(evaluate_series))
    assert "add_edge" not in inspect.getsource(inspect.getmodule(evaluate_series))


def test_detrend_uses_training_rows_and_continues_the_time_index() -> None:
    generator = np.random.default_rng(11)
    series = generator.normal(size=(N_ROWS, N_LANES))
    _, intercept, slope = linear_detrend_from_training(series, N_TRAIN)
    changed = series.copy()
    changed[N_TRAIN:] += 50.0
    _, intercept_again, slope_again = linear_detrend_from_training(changed, N_TRAIN)
    assert np.allclose(intercept, intercept_again)
    assert np.allclose(slope, slope_again)
    detrended, _, _ = linear_detrend_from_training(series, N_TRAIN)
    time = np.arange(N_ROWS, dtype=float)
    reconstructed = detrended + intercept + slope * time[:, None]
    assert np.allclose(reconstructed, series)


def test_lag_design_uses_only_the_two_preceding_rows() -> None:
    series = np.arange(40, dtype=float).reshape(10, 4)
    design = lag_design(series, 4, 6)
    assert design.shape == (2, 1 + 8)
    assert np.allclose(design[0, 0], 1.0)
    assert np.allclose(design[0, 1:5], series[3])
    assert np.allclose(design[0, 5:], series[2])
    poisoned = series.copy()
    poisoned[4] = 999.0
    assert np.allclose(lag_design(poisoned, 4, 5), design[:1])


def test_prediction_at_t_does_not_read_observation_t() -> None:
    generator = np.random.default_rng(5)
    series = generator.normal(size=(N_ROWS, N_LANES))
    detrended, _, _ = linear_detrend_from_training(series, N_TRAIN)
    train = detrended[:N_TRAIN]
    coefficients = fit_ar2(train, N_TRAIN)
    loadings, shared = fit_shared(train, N_TRAIN, 2)
    ridge = ridge_fit(train, N_TRAIN, 0.1, LAG)
    residual = _residual_from_shared(detrended, loadings, shared, N_ROWS)
    hybrid = ridge_fit(residual[:N_TRAIN], N_TRAIN, 0.1, RESIDUAL_TARGET_START)
    target = N_TRAIN
    original = {
        "independent": predict_ar2(detrended, coefficients, target, target + 1),
        "shared": predict_shared(detrended, loadings, shared, target, target + 1),
        "pairwise": predict_ridge(detrended, ridge, target, target + 1),
        "hybrid": predict_shared(detrended, loadings, shared, target, target + 1)
        + predict_ridge(residual, hybrid, target, target + 1),
    }
    poisoned = detrended.copy()
    poisoned[target] = 10_000.0
    poisoned_residual = _residual_from_shared(poisoned, loadings, shared, N_ROWS)
    revised = {
        "independent": predict_ar2(poisoned, coefficients, target, target + 1),
        "shared": predict_shared(poisoned, loadings, shared, target, target + 1),
        "pairwise": predict_ridge(poisoned, ridge, target, target + 1),
        "hybrid": predict_shared(poisoned, loadings, shared, target, target + 1)
        + predict_ridge(poisoned_residual, hybrid, target, target + 1),
    }
    for name in original:
        assert np.allclose(original[name], revised[name])


def test_selection_and_trend_ignore_the_held_out_suffix() -> None:
    generator = np.random.default_rng(9)
    series = generator.normal(size=(N_ROWS, 4))
    # The registered evaluator requires 64 lanes. Build a full-width series.
    wide = generator.normal(size=(N_ROWS, N_LANES))
    first = evaluate_series(wide)
    changed = wide.copy()
    changed[N_TRAIN:] *= -2.5
    changed[N_TRAIN:] += 7.0
    second = evaluate_series(changed)
    assert first["selection"]["selected_rank"] == second["selection"]["selected_rank"]
    assert first["selection"]["selected_pairwise_exponent"] == second["selection"]["selected_pairwise_exponent"]
    assert first["selection"]["selected_hybrid_exponent"] == second["selection"]["selected_hybrid_exponent"]
    assert first["selection"]["rank_inner_mse"] == second["selection"]["rank_inner_mse"]
    assert first["selection"]["pairwise_inner_mse"] == second["selection"]["pairwise_inner_mse"]
    assert first["selection"]["hybrid_inner_mse"] == second["selection"]["hybrid_inner_mse"]
    assert first["trend_coefficient_sha256"] == second["trend_coefficient_sha256"]
    assert first["selection"]["held_out_rows_supplied_to_selection"] == 0
    assert series.shape[1] == 4


def test_mean_squared_error_matches_a_known_value() -> None:
    predicted = np.array([[1.0, 3.0]])
    actual = np.array([[0.0, 1.0]])
    assert mean_squared_error(predicted, actual) == pytest.approx(2.5)


def test_classification_rule_and_confusion_gate() -> None:
    assert classify_mse(
        {"independent": 2.0, "shared_field": 1.0, "pairwise": 1.5, "hybrid": 1.2}
    ) == "shared_field"
    assert classify_mse(
        {"independent": 2.0, "shared_field": 1.5, "pairwise": 1.0, "hybrid": 1.2}
    ) == "pairwise"
    assert classify_mse(
        {"independent": 3.0, "shared_field": 2.0, "pairwise": 1.5, "hybrid": 1.0}
    ) == "hybrid"
    assert classify_mse(
        {"independent": 2.0, "shared_field": 1.0, "pairwise": 1.0, "hybrid": 1.0}
    ) == "other"
    assert classify_mse(
        {"independent": 2.0, "shared_field": 1.0, "pairwise": 1.4, "hybrid": 0.9}
    ) == "hybrid"
    assert classify_mse(
        {"independent": 2.0, "shared_field": 1.0, "pairwise": 2.5, "hybrid": 0.9}
    ) == "other"

    def record(generator: str, predicted: str, mse: dict[str, float], failed: bool = False) -> dict:
        return {
            "generator": generator,
            "predicted_class": predicted,
            "numerical_failure": failed,
            "held_out_mse": mse,
            "selection": {
                "selected_rank": 1,
                "selected_pairwise_exponent": -2,
                "selected_hybrid_exponent": 0,
            },
            "lag1_before_detrend": 0.5,
            "sample_innovation_sd": {"field_innovation_sd": 0.3},
        }

    good = []
    for generator, family, mse in (
        ("field", "shared_field", {"independent": 3, "shared_field": 1, "pairwise": 2, "hybrid": 1.5}),
        ("coupling", "pairwise", {"independent": 3, "shared_field": 2, "pairwise": 1, "hybrid": 1.5}),
        ("hybrid", "hybrid", {"independent": 4, "shared_field": 2, "pairwise": 1.5, "hybrid": 1}),
    ):
        good.extend(record(generator, family, mse) for _ in range(20))
    passed = gate_from_records(good)
    assert passed["gate_passes"] is True
    assert passed["recovery_counts"] == {"field": 20, "coupling": 20, "hybrid": 20}
    assert sum(sum(row) for row in passed["confusion_matrix"]["counts"]) == 60

    short = good[:59]
    assert gate_from_records(short)["gate_passes"] is False
    missed = [record("field", "other", {"independent": 1, "shared_field": 2, "pairwise": 3, "hybrid": 4}) for _ in range(5)]
    missed.extend(record("field", "shared_field", {"independent": 3, "shared_field": 1, "pairwise": 2, "hybrid": 1.5}) for _ in range(15))
    missed.extend(item for item in good if item["generator"] != "field")
    missed_gate = gate_from_records(missed)
    assert missed_gate["recovery_counts"]["field"] == 15
    assert missed_gate["gate_passes"] is False

    tied = []
    for generator, family in TRUE_TO_FAMILY.items():
        mse = {"independent": 1.0, "shared_field": 1.0, "pairwise": 1.0, "hybrid": 1.0}
        mse[family] = 0.5
        if generator == "hybrid":
            mse = {"independent": 2.0, "shared_field": 1.0, "pairwise": 1.0, "hybrid": 0.5}
        tied.extend(record(generator, family, mse) for _ in range(20))
    # Field median: shared 0.5, pairwise 1.0. The class is recovered, but the median
    # condition is evaluated separately below with an inverted error.
    assert gate_from_records(tied)["median_condition_passes"]["field"] is True
    inverted = [
        record(
            "field",
            "shared_field",
            {"independent": 0.1, "shared_field": 1.0, "pairwise": 0.2, "hybrid": 0.3},
        )
        for _ in range(20)
    ]
    inverted.extend(item for item in tied if item["generator"] != "field")
    # These field rows are labeled shared_field even though the MSE rule would say other.
    # The median of the true model is worse, so the median condition fails.
    assert gate_from_records(inverted)["median_condition_passes"]["field"] is False
    assert gate_from_records(inverted)["gate_passes"] is False


def test_generators_keep_the_registered_mechanisms_and_seeds() -> None:
    radius = spectral_radius()
    assert radius == pytest.approx(0.9)
    assert radius < 0.98
    wave = _field_wave(5, N_LANES)
    assert wave[0, 0] == pytest.approx(1.0)
    assert wave[0, 32] == pytest.approx(-1.0)
    previous = np.zeros(N_LANES)
    previous[0] = 1.0
    step = coupling_step(previous, np.zeros(N_LANES))
    assert step[0] == pytest.approx(0.60)
    assert step[61] == pytest.approx(0.15)
    assert step[53] == pytest.approx(0.15)
    assert step[1] == pytest.approx(0.0)
    first = generate_mechanism(0, "field")
    second = generate_mechanism(0, "field")
    assert np.allclose(first["series"], second["series"])
    coupling = generate_mechanism(3, "coupling")
    both = generate_mechanism(3, "hybrid")
    assert first["series"].shape == (N_ROWS, N_LANES)
    assert coupling["series"].shape == (N_ROWS, N_LANES)
    assert both["series"].shape == (N_ROWS, N_LANES)
    assert first["seed"] == [SEED_STREAM, 0, 0]
    assert coupling["seed"] == [SEED_STREAM, 3, 1]
    assert both["seed"] == [SEED_STREAM, 3, 2]
    assert np.isfinite(both["series"]).all()
    assert not np.allclose(both["series"], coupling["series"])


def test_writer_refuses_a_second_call_and_leaves_protected_files(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E261" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e261")
    archive = tmp_path / "packaging" / "out" / "Brain_Inspired_Research_Record_v0.2.zip"
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b"frozen-v02")

    def fake(root):
        return {
            "experiment_id": "E262",
            "accepted_as_architecture": False,
            "installed_in_runtime": False,
            "shared_field_installed": False,
            "graph_identified": False,
            "route_computed": False,
            "adjacency_matrix_stored": False,
            "coefficients_are_physical_edges": False,
            "mechanism_established": False,
        }

    monkeypatch.setattr("aia_research.field_coupling_round.e262_suite", lambda root: fake(root))
    written = write_field_result(tmp_path)
    assert frozen.read_bytes() == b"frozen-e261"
    assert archive.read_bytes() == b"frozen-v02"
    stored = json.loads((tmp_path / written["E262"]).read_text(encoding="utf-8"))
    assert stored["accepted_as_architecture"] is False
    assert stored["shared_field_installed"] is False
    assert stored["graph_identified"] is False
    assert stored["route_computed"] is False
    assert stored["adjacency_matrix_stored"] is False
    assert stored["coefficients_are_physical_edges"] is False
    assert stored["mechanism_established"] is False
    assert stored["preserved_benchmarks"]["E261"] == sha256_file(frozen)
    with pytest.raises(RuntimeError, match="E262"):
        write_field_result(tmp_path)


def test_e261_hash_is_unchanged_before_e262_scores() -> None:
    assert sha256_file(PROJECT / "experiments" / "E261" / "result.json") == E261_SHA


E262_SHA = "789ad550ba6e474128abedc8673da4d4b31697a975f23fc3740ccbc848a0a55b"


def test_e262_result_keeps_the_failed_gate_and_does_not_install_a_field() -> None:
    path = PROJECT / "experiments" / "E262" / "result.json"
    assert sha256_file(path) == E262_SHA
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["parameters_adjusted_after_results"] is False
    assert stored["mechanism_interpretation_allowed"] is False
    assert stored["mechanism_established"] is False
    assert stored["accepted_as_architecture"] is False
    assert stored["installed_in_runtime"] is False
    assert stored["shared_field_installed"] is False
    assert stored["graph_identified"] is False
    assert stored["route_computed"] is False
    assert stored["adjacency_matrix_stored"] is False
    assert stored["coefficients_are_physical_edges"] is False
    assert stored["prediction_is_causation"] is False
    assert stored["replaces_e261_scores"] is False
    assert stored["evidence_labels"]["synthetic_mechanism_evidence"] == "not_established"
    assert stored["evidence_labels"]["biological_correspondence"] == "not_established"
    assert stored["evidence_labels"]["architectural_evidence"] == "not_established"
    assert stored["synthetic_gate"]["gate_passes"] is False
    assert stored["synthetic_gate"]["recovery_counts"] == {"field": 0, "coupling": 1, "hybrid": 0}
    assert stored["synthetic_gate"]["confusion_matrix"]["counts"] == [
        [0, 20, 0, 0, 0],
        [0, 1, 0, 19, 0],
        [0, 20, 0, 0, 0],
    ]
    assert stored["preserved_benchmarks"]["E261"] == E261_SHA
    assert stored["biological"]["selection"]["held_out_rows_supplied_to_selection"] == 0
    assert "C:/Users" not in path.read_text(encoding="utf-8")
    assert "C:\\Users" not in path.read_text(encoding="utf-8")
