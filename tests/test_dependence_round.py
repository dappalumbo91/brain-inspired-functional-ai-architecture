import inspect
import json
from pathlib import Path

import numpy as np

from aia_research.followup_extensions import D19_ZIP
from aia_research.hashing import sha256_file
from aia_research.lane_dependence import (
    ADJUSTED,
    BASE_SUMMARIES,
    BONFERRONI_ALPHA,
    DISTANCE_SUMMARIES,
    FDR_Q,
    LAGS,
    N_LANES,
    SHUFFLE_DRAWS,
    SHUFFLE_STREAM,
    SURROGATE_DRAWS,
    SURROGATE_STREAM,
    benjamini_hochberg_reject,
    bonferroni_rejection_impossible,
    circular_distance,
    distance_pairs,
    lagged_correlation,
    mean_lag1,
    pairwise_family_size,
    permute_columns,
    shift_columns,
    summary_names,
)
from aia_research.lane_dependence_round import write_dependence_result

PROJECT = Path(__file__).resolve().parents[1]
E260_SHA = "f85469c274449faed3c14b711716b0894d3b9d782c3eeac0148d69c7ceb2f2d3"
E256_SHA = "0465fd641e2b78d4641b20466b2586e0759f04b962591d1f72791c70cfe91ef1"


def test_procedure_constants_are_the_declared_family() -> None:
    assert LAGS == (0, 1, 2)
    assert N_LANES == 64
    assert SURROGATE_DRAWS == 200
    assert SHUFFLE_DRAWS == 200
    assert SURROGATE_STREAM == 261
    assert SHUFFLE_STREAM == 2612
    assert FDR_Q == 0.05
    assert BONFERRONI_ALPHA == 0.05
    assert pairwise_family_size() == 10080
    assert pairwise_family_size(2, (0, 1)) == 3
    assert bonferroni_rejection_impossible(SURROGATE_DRAWS, 10080) is True
    assert summary_names(False) == BASE_SUMMARIES
    assert summary_names(True) == BASE_SUMMARIES + DISTANCE_SUMMARIES
    assert len(distance_pairs(1)) == 64
    assert (0, 63) in distance_pairs(1)
    assert len(distance_pairs(32)) == 32
    assert circular_distance(0, 63) == 1
    assert ADJUSTED == "common_mode_then_detrend"
    source = inspect.getsource(shift_columns)
    assert "_detrend" not in source
    suite = inspect.getsource(inspect.getmodule(shift_columns))
    assert "networkx" not in suite
    assert "add_edge" not in suite
    assert "D04" not in inspect.getsource(inspect.getmodule(write_dependence_result))


def test_benjamini_hochberg_uses_the_largest_passing_rank() -> None:
    sparse = benjamini_hochberg_reject(np.array([0.01, 0.04, 0.03, 0.20]), 0.05)
    assert sparse.tolist() == [True, False, False, False]
    step = benjamini_hochberg_reject(np.array([0.01, 0.04, 0.04, 0.04]), 0.05)
    assert step.tolist() == [True, True, True, True]
    assert benjamini_hochberg_reject(np.array([]), 0.05).size == 0


def test_circular_shift_preserves_autocovariance_and_breaks_alignment() -> None:
    generator = np.random.default_rng(261)
    base = generator.normal(size=400)
    matrix = np.column_stack([base, base.copy()])
    aligned = lagged_correlation(matrix, 0)[0, 1]
    assert aligned > 0.999
    centered = base - base.mean()
    circular = float(np.dot(centered, np.roll(centered, -1)) / centered.size)
    rolled = np.roll(base, 17)
    rolled_centered = rolled - rolled.mean()
    rolled_circular = float(np.dot(rolled_centered, np.roll(rolled_centered, -1)) / rolled_centered.size)
    assert abs(circular - rolled_circular) < 1e-10
    broken = shift_columns(matrix, np.array([1, 200]))
    assert abs(lagged_correlation(broken, 0)[0, 1]) < abs(aligned) - 0.5
    persistent = np.cumsum(generator.normal(size=800))
    persistent_matrix = persistent[:, None]
    assert mean_lag1(persistent_matrix) > 0.95
    permuted = permute_columns(persistent_matrix, np.random.default_rng(2612))
    assert abs(mean_lag1(permuted)) < 0.2


def test_dependence_writer_refuses_a_second_result(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E260" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e260")
    zip_path = tmp_path / D19_ZIP
    zip_path.parent.mkdir(parents=True)
    zip_path.write_bytes(b"frozen-zip")

    def fake():
        return {
            "experiment_id": "E261",
            "accepted_as_architecture": False,
            "installed_in_runtime": False,
            "graph_identified": False,
            "route_computed": False,
            "angular_step_used_as_edge": False,
            "correlation_is_a_pathway": False,
            "shared_driver_distinguished": False,
        }

    monkeypatch.setattr("aia_research.lane_dependence_round.e261_suite", lambda root: fake())
    written = write_dependence_result(tmp_path)
    assert frozen.read_bytes() == b"frozen-e260"
    assert zip_path.read_bytes() == b"frozen-zip"
    stored = json.loads((tmp_path / written["E261"]).read_text(encoding="utf-8"))
    assert stored["accepted_as_architecture"] is False
    assert stored["graph_identified"] is False
    assert stored["route_computed"] is False
    assert stored["correlation_is_a_pathway"] is False
    assert stored["shared_driver_distinguished"] is False
    try:
        write_dependence_result(tmp_path)
    except RuntimeError as exc:
        assert "E261" in str(exc)
    else:
        raise AssertionError("second dependence write should refuse")


E261_SHA = "e22ee3fc2aa47fdc58a3c1ce81b3ccb9e70b091a3917e8e28bbe1f6c28eca9d8"


def test_e261_result_hash_remains_and_earlier_results_are_unchanged() -> None:
    assert sha256_file(PROJECT / "experiments" / "E261" / "result.json") == E261_SHA
    assert sha256_file(PROJECT / "experiments" / "E260" / "result.json") == E260_SHA
    assert sha256_file(PROJECT / "experiments" / "E256" / "result.json") == E256_SHA
    stored = json.loads((PROJECT / "experiments" / "E261" / "result.json").read_text(encoding="utf-8"))
    assert stored["accepted_as_architecture"] is False
    assert stored["graph_identified"] is False
    assert stored["route_computed"] is False
    assert stored["angular_step_used_as_edge"] is False
    assert stored["correlation_is_a_pathway"] is False
    assert stored["shared_driver_distinguished"] is False
    assert stored["replaces_e256_scores"] is False
    assert stored["parameters_adjusted_after_results"] is False
    assert stored["evidence_labels"]["synthetic_mechanism_evidence"] == "not_applicable"
    assert stored["evidence_labels"]["biological_correspondence"] == "not_established"
    assert stored["evidence_labels"]["architectural_evidence"] == "not_established"
    assert stored["pairwise"]["benjamini_hochberg_rejections"] == 0
    assert stored["pairwise"]["family_size"] == 10080
    assert stored["preserved_benchmarks"]["E260"] == E260_SHA
    assert stored["preserved_benchmarks"]["E256"] == E256_SHA
    assert stored["procedure"]["named_before_pairwise_inspection"] is True
