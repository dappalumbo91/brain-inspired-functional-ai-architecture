"""E265 writer guards. The official suite is not called here."""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest

from aia_research.adaptive_round import write_adaptive_result
from aia_research.hashing import sha256_file
from architecture_alpha.e265 import OFFICIAL_STREAM, generation_preflight, propose_from_training
from architecture_alpha.system import Budget, Example, training_mean_absolute_error

PROJECT = Path(__file__).resolve().parents[1]
E264_SHA = "0a9c51031c778d72ae9a5b565ef013334d9ea0978469c09490f77d9df9c2ab38"
E265_SHA = "4e5625e3eea79f24deb043ab644b5794e629ab1fde259b33f2cfa7679334fa95"


def test_preflight_refuses_scored_streams() -> None:
    with pytest.raises(RuntimeError, match="official"):
        generation_preflight(OFFICIAL_STREAM)
    with pytest.raises(RuntimeError, match="official"):
        generation_preflight(264)


def test_generation_does_not_take_heldout_rows() -> None:
    assert "heldout" not in inspect.signature(propose_from_training).parameters
    rows = (
        Example((1.0, -1.0), 1.0),
        Example((0.5, 0.0, -2.0), 1.0),
        Example((-1.0, -0.5), 0.0),
        Example((2.0, 1.0, -1.0), 2.0),
    )
    proposal = propose_from_training(rows)
    assert proposal["heldout_rows_read"] == 0
    assert proposal["schema"] == "count"
    assert len(proposal["programs"]) <= 4
    assert any(training_mean_absolute_error(program, rows) <= 1e-8 for program in proposal["programs"])
    assert Budget.max_constructor_trials == 4


def test_writer_refuses_a_second_call_and_leaves_e264(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E264" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e264")
    archive = tmp_path / "packaging" / "out" / "Brain_Inspired_Research_Record_v0.5.zip"
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b"frozen-v05")

    def fake(root):
        del root
        return {
            "experiment_id": "E265",
            "accepted_as_architecture": False,
            "installed_in_runtime": False,
            "architecture_improvement_claimed": False,
            "biological_refit": False,
            "mechanism_interpretation_allowed": False,
            "architecture_decision_follows": False,
        }

    monkeypatch.setattr("aia_research.adaptive_round.e265_suite", fake)
    written = write_adaptive_result(tmp_path)
    assert frozen.read_bytes() == b"frozen-e264"
    assert archive.read_bytes() == b"frozen-v05"
    stored = json.loads((tmp_path / written["E265"]).read_text(encoding="utf-8"))
    assert stored["architecture_improvement_claimed"] is False
    assert stored["architecture_decision_follows"] is False
    assert stored["preserved_benchmarks"]["E264"] == sha256_file(frozen)
    with pytest.raises(RuntimeError, match="E265"):
        write_adaptive_result(tmp_path)


def test_e265_records_the_strategy_comparison_and_does_not_accept_the_architecture() -> None:
    path = PROJECT / "experiments" / "E265" / "result.json"
    assert sha256_file(path) == E265_SHA
    assert sha256_file(PROJECT / "experiments" / "E264" / "result.json") == E264_SHA
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["identifiable_replicates"] == 20
    assert stored["budget_enlarged"] is False
    assert stored["constructor_trial_budget"] == 4
    assert stored["incremental_trial_cap"] == 4
    assert stored["historical_trials_excluded_from_incremental_cap"] is True
    assert stored["heldout_visible_to_search"] is False
    assert stored["solution_selected_by_capability_name"] is False
    assert stored["self_approval_used"] is False
    assert stored["abstraction_installed"] is False
    assert stored["best_strategy_by_heldout_count"] == "example_driven"
    counts = stored["arm_counts"]
    assert counts["original_allocation"]["count_heldout"] == 1
    assert counts["targeted_fold"]["count_heldout"] == 2
    assert counts["example_driven"]["count_heldout"] == 20
    assert counts["example_driven"]["count_transfer"] == 11
    assert counts["original_allocation"]["range_acquired"] == 20
    assert counts["targeted_fold"]["min_after_extension"] == 20
    assert counts["example_driven"]["line_interference_after_extension"] == 20
    assert stored["reusable_abstraction"]["installed"] is False
    assert stored["reusable_abstraction"]["composition_of_prior_procedures_demonstrated"] is False
    assert stored["accepted_as_architecture"] is False
    assert stored["installed_in_runtime"] is False
    assert stored["general_intelligence_claimed"] is False
    assert stored["architecture_improvement_claimed"] is False
    assert stored["biological_refit"] is False
    assert stored["mechanism_interpretation_allowed"] is False
    assert stored["architecture_decision_follows"] is False
    assert stored["evidence"]["synthetic_mechanism_evidence"] == "not_established"
    assert stored["evidence"]["architectural_evidence"] == "not_established"
    assert stored["preserved_benchmarks"]["E264"] == E264_SHA
    assert stored["preserved_archives"]["Brain_Inspired_Research_Record_v0.5.zip"] == "09d7ac7a99ff4c912154e10eb19af6248f50ab72e1e1d1c4f31ae5c3c227dba6"
