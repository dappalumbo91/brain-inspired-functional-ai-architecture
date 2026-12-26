import inspect
import json
from pathlib import Path

import numpy as np

from aia_research.baseline_experiments import ZERO_PROBABILITIES
from aia_research.hashing import sha256_file
from aia_research.combination_experiments import (
    ARMS,
    CONDITIONS,
    PRIOR_SHIFT_LEVEL,
    PRIOR_WEIGHTS,
    _mix,
    _sequence,
    select_weight,
)
from aia_research.combination_round import write_combination_result
from aia_research.followup_extensions import ALPHABET

PROJECT = Path(__file__).resolve().parents[1]
E257_SHA = "5a97ee04922db83aec93d3773fb2383ea466a8651774d0063bf6ae4986a513ca"
E258_SHA = "0c45311d4db378f339b7df63744555f58b2a4955b5e17f3af1564dd44dc15b90"


def test_mixture_endpoints_are_the_two_sources() -> None:
    temporal = np.eye(ALPHABET)
    prior = np.full((ALPHABET, ALPHABET), 0.25)
    assert np.allclose(_mix(temporal, prior, 0.0), temporal)
    assert np.allclose(_mix(temporal, prior, 1.0), prior)


def test_weight_is_training_brier_and_ties_keep_the_smaller_prior_weight() -> None:
    labels = np.array([0, 1, 2, 3])
    perfect = np.eye(ALPHABET)
    weight, _score = select_weight(perfect, perfect, labels)
    assert weight == PRIOR_WEIGHTS[0]
    wrong = np.tile(np.array([0.0, 1.0, 0.0, 0.0]), (4, 1))
    right = np.tile(np.array([1.0, 0.0, 0.0, 0.0]), (4, 1))
    chosen, _score = select_weight(wrong, right, np.array([0, 0, 0, 0]))
    assert chosen == 1.0
    assert "evaluation" not in inspect.signature(select_weight).parameters


def test_inverse_step_is_not_the_forward_successor() -> None:
    forward = _sequence(np.random.default_rng([258, 0, 9, 0]), 8, 1.0, 0.0, 1)
    backward = _sequence(np.random.default_rng([258, 0, 9, 0]), 8, 1.0, 0.0, -1)
    assert list(forward) != list(backward)
    assert all((int(forward[index]) + 1) % ALPHABET == int(forward[index + 1]) for index in range(7))
    assert all((int(backward[index]) - 1) % ALPHABET == int(backward[index + 1]) for index in range(7))


def test_both_shift_directions_are_declared() -> None:
    kinds = {row["kind"] for row in CONDITIONS}
    assert {"matched", "prior_shift", "temporal_shift"} <= kinds
    assert any(row["train_zero"] != row["eval_zero"] and row["train_step"] == row["eval_step"] for row in CONDITIONS)
    assert any(row["train_step"] != row["eval_step"] and row["train_zero"] == row["eval_zero"] for row in CONDITIONS)
    assert PRIOR_SHIFT_LEVEL in ZERO_PROBABILITIES
    assert {"prior", "temporal", "shuffled", "combined"} <= set(ARMS)


def test_combination_writer_refuses_a_second_result(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E257" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e257")
    side = tmp_path / "experiments" / "D04" / "signal_report.json"
    side.parent.mkdir(parents=True)
    side.write_bytes(b"frozen-signal")

    def fake(seeds=None):
        return {"experiment_id": "E258", "accepted_as_architecture": False, "installed_in_runtime": False, "runtime_combiner": False}

    monkeypatch.setattr("aia_research.combination_round.e258_suite", fake)
    written = write_combination_result(tmp_path, seeds=[0])
    assert frozen.read_bytes() == b"frozen-e257"
    assert side.read_bytes() == b"frozen-signal"
    stored = json.loads((tmp_path / written["E258"]).read_text(encoding="utf-8"))
    assert stored["accepted_as_architecture"] is False
    assert stored["runtime_combiner"] is False
    try:
        write_combination_result(tmp_path, seeds=[0])
    except RuntimeError as exc:
        assert "E258" in str(exc)
    else:
        raise AssertionError("second combination write should refuse")


def test_e258_result_hash_remains_and_e257_is_unchanged() -> None:
    assert sha256_file(PROJECT / "experiments" / "E258" / "result.json") == E258_SHA
    assert sha256_file(PROJECT / "experiments" / "E257" / "result.json") == E257_SHA
    stored = json.loads((PROJECT / "experiments" / "E258" / "result.json").read_text(encoding="utf-8"))
    assert stored["accepted_as_architecture"] is False
    assert stored["runtime_combiner"] is False
    assert stored["replaces_e257_scores"] is False
    assert stored["preserved_benchmarks"]["E257"] == E257_SHA
