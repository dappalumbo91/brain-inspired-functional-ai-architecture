import json
from pathlib import Path

import numpy as np

from aia_research.hashing import sha256_file

from aia_research.baseline_experiments import (
    ABSTAIN_COST,
    E253_CONDITIONS,
    PARTICLE_COUNTS,
    _corrupt,
    _majority_probabilities,
    _collapsed_step,
)
from aia_research.baseline_round import write_baseline_results
from aia_research.condition_experiments import _decide, _particle_update, generate_case

PROJECT = Path(__file__).resolve().parents[1]

E252_SHA = "d73057e1de4064ce75edab7d4bd432fd49b8c6fad79a7a064a33f743a903a183"
E253_SHA = "672f2edebb5f7be3c204fce65dbc46441a0f9303e529bdb666aebd74ba20c5d4"
E254_SHA = "233cfeec42e4853e3b2979e089a79bdcabb2a185c56464e812d1ea425a15b020"
E255_SHA = "59e212267789de2c412932b3072f6fe7b13ec4762a1d40261457a0731ada4d56"
E256_SHA = "0465fd641e2b78d4641b20466b2586e0759f04b962591d1f72791c70cfe91ef1"


def test_missing_provenance_keeps_values_and_clears_dependency_marks() -> None:
    _latent, clean = generate_case(np.random.default_rng([252, 0, 2]), "duplicate")
    missing = _corrupt(clean, "missing")
    assert [row["value"] for row in missing] == [row["value"] for row in clean]
    assert _decide(missing, "dependency")["accepted"] == _decide(missing, "blind")["accepted"]
    relabeled = _corrupt(clean, "misleading_independent")
    assert _decide(relabeled, "source")["accepted"] == _decide(relabeled, "blind")["accepted"]
    assert _decide(relabeled, "dependency")["probability"] == _decide(relabeled, "blind")["probability"]
    merged = _corrupt(clean, "misleading_merged")
    assert len(_decide(merged, "dependency")["accepted"]) < len(_decide(merged, "blind")["accepted"])
    marked = _corrupt(clean, "incorrect_parent")
    assert _decide(marked, "dependency")["accepted"] == []
    assert ABSTAIN_COST == 0.25


def test_collapsed_particle_step_matches_the_e246_update() -> None:
    left = {"mean": 0.2, "variance": 0.5}
    right = {"mean": 0.2, "variance": 0.5}
    _particle_update(left, 0.1, 0.3, 0.75, np.random.default_rng(5))
    _collapsed_step(right, 0.1, 0.3, 0.75, np.random.default_rng(5), 32)
    assert left["mean"] == right["mean"]
    assert left["variance"] == right["variance"]
    assert PARTICLE_COUNTS == (32, 128, 512)


def test_majority_mode_comes_from_the_training_labels() -> None:
    labels = np.array([0, 0, 0, 1, 2])
    mode, probabilities = _majority_probabilities(labels, 3)
    assert mode == 0
    assert np.allclose(probabilities[:, 0], 0.6)
    assert probabilities.shape == (3, 4)


def test_site_conditions_are_separate() -> None:
    assert E253_CONDITIONS["equal_simultaneous"]["qualities"] == (0.7, 0.7)
    assert E253_CONDITIONS["unequal_simultaneous"]["discover_at"] == (0, 0)
    assert E253_CONDITIONS["late_better"]["discover_at"] == (0, 8)
    assert E253_CONDITIONS["equal_simultaneous"]["qualities"][0] == E253_CONDITIONS["equal_simultaneous"]["qualities"][1]


def test_baseline_writer_refuses_a_second_result(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E251" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e251")

    def fake(seeds=None):
        return {"experiment_id": "E252", "accepted_as_architecture": False}

    def fake_root(root):
        return {"experiment_id": "E256", "accepted_as_architecture": False, "event_count": None, "route_computed": False}

    monkeypatch.setattr("aia_research.baseline_round.e252_suite", fake)
    monkeypatch.setattr("aia_research.baseline_round.e253_suite", lambda seeds=None: {"experiment_id": "E253", "accepted_as_architecture": False})
    monkeypatch.setattr("aia_research.baseline_round.e254_suite", lambda seeds=None: {"experiment_id": "E254", "accepted_as_architecture": False})
    monkeypatch.setattr("aia_research.baseline_round.e255_suite", lambda seeds=None: {"experiment_id": "E255", "accepted_as_architecture": False})
    monkeypatch.setattr("aia_research.baseline_round.e256_suite", fake_root)
    written = write_baseline_results(tmp_path, seeds=[0])
    assert frozen.read_bytes() == b"frozen-e251"
    stored = json.loads((tmp_path / written["E252"]).read_text(encoding="utf-8"))
    assert stored["accepted_as_architecture"] is False
    try:
        write_baseline_results(tmp_path, seeds=[0])
    except RuntimeError as exc:
        assert "E252" in str(exc)
    else:
        raise AssertionError("second baseline write should refuse")


def test_project_root_is_the_brain_project() -> None:
    assert PROJECT.name == "project"


def test_baseline_result_hashes_remain() -> None:
    expected = {
        "E252": E252_SHA,
        "E253": E253_SHA,
        "E254": E254_SHA,
        "E255": E255_SHA,
        "E256": E256_SHA,
    }
    for name, digest in expected.items():
        assert sha256_file(PROJECT / "experiments" / name / "result.json") == digest
