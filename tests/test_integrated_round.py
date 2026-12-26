"""E267 guards. The official suite is not called here."""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest

from aia_research.hashing import sha256_file
from aia_research.integrated_round import write_integrated_result
from architecture_alpha.integrated import (
    OFFICIAL_STREAM,
    generate_replicate,
    generation_preflight,
    solve_problem,
    _run_arm,
)
from architecture_alpha.system import Budget

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "prototypes" / "architecture_alpha" / "integrated.py"


def test_preflight_refuses_scored_streams() -> None:
    for stream in (OFFICIAL_STREAM, 264, 265, 266):
        with pytest.raises(RuntimeError, match="official"):
            generation_preflight(stream)


def test_controller_does_not_receive_query_labels_or_copy_the_old_abstraction() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    assert "anti_unify" not in text
    assert "force_unapproved" not in text
    assert "secret_labels" not in inspect.signature(solve_problem).parameters
    assert Budget.max_constructor_trials == 4
    assert Budget.max_procedures == 8
    assert Budget.max_episodes == 64


def test_preflight_replicate_separates_persistence_from_construction() -> None:
    case = generate_replicate(2679, 0)
    assert case["identifiable"] is True
    fresh = _run_arm("fresh", case)
    retrieval = _run_arm("retrieval", case)
    session = _run_arm("session_construction", case)
    full = _run_arm("full", case)
    assert fresh["scored_acquired"] == 1
    assert retrieval["scored_acquired"] == 2
    assert session["scored_acquired"] == 3
    assert full["scored_acquired"] == 8
    assert retrieval["incremental_constructor_executions"] == 0
    assert fresh["library_gates"] == []
    assert full["library_gates"] == ["above", "below"]
    assert full["tasks"]["count_below_train"]["selected_name"] == "threshold:count:lt:0"
    assert full["tasks"]["count_below_train"]["other_gates_skipped"] == 1
    assert full["tasks"]["count_below_train"]["heldout_rows_read"] == 3
    assert full["tasks"]["count_above_reuse"]["heldout_rows_read"] == 0
    compose = full["tasks"]["compose_persist"]["trace"]
    assert compose.index("apply_affine") > compose.index("apply_count")
    assert full["tasks"]["recall_checkpoint"]["acquired"] is True
    assert fresh["tasks"]["recall_checkpoint"]["acquired"] is False
    assert full["historical_constructor_trials"] == 2
    assert full["line_interference_after_tasks"] is True
    assert full["range_after_tasks"] is True
    assert full["min_after_tasks"] is True
    assert full["final_budget"]["procedures"] <= 8
    assert full["final_budget"]["episodes"] <= 64


def test_writer_refuses_a_second_call_and_leaves_e266(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E266" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e266")
    archive = tmp_path / "packaging" / "out" / "Brain_Inspired_Research_Record_v0.7.zip"
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b"frozen-v07")

    def fake(root):
        del root
        return {
            "experiment_id": "E267",
            "accepted_as_architecture": False,
            "installed_in_runtime": False,
            "architecture_improvement_claimed": False,
            "abstraction_installed": False,
            "biological_refit": False,
            "mechanism_interpretation_allowed": False,
            "architecture_decision_follows": False,
        }

    monkeypatch.setattr("aia_research.integrated_round.e267_suite", fake)
    written = write_integrated_result(tmp_path)
    assert frozen.read_bytes() == b"frozen-e266"
    assert archive.read_bytes() == b"frozen-v07"
    stored = json.loads((tmp_path / written["E267"]).read_text(encoding="utf-8"))
    assert stored["architecture_improvement_claimed"] is False
    assert stored["preserved_benchmarks"]["E266"] == sha256_file(frozen)
    with pytest.raises(RuntimeError, match="E267"):
        write_integrated_result(tmp_path)


E267_SHA = "1dfc08ca488f6f94a158ba6e889370e439bf7580d18f04d9dc332bfec4a602e8"
E266_SHA = "68ad4fc7b631806a4c8fcbbc5f313f49615b2d61f298c6eaeff91be30a39d675"


def test_e267_records_the_integrated_comparison_and_does_not_accept_the_architecture() -> None:
    path = PROJECT / "experiments" / "E267" / "result.json"
    assert sha256_file(path) == E267_SHA
    assert sha256_file(PROJECT / "experiments" / "E266" / "result.json") == E266_SHA
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["identifiable_replicates"] == 20
    assert stored["budget_enlarged"] is False
    assert stored["trials_per_problem"] == 4
    assert stored["declared_maximum_incremental_executions"] == 40
    assert stored["e266_anti_unification_used"] is False
    assert stored["abstraction_installed"] is False
    assert stored["fourth_loop_added"] is False
    assert stored["full_improves_on_fresh"] is True
    assert stored["full_versus_fresh"] == "more_successes"
    assert stored["full_improves_on_retrieval"] is True
    assert stored["full_improves_on_session_construction"] is True
    counts = stored["arm_counts"]
    assert counts["fresh"]["scored_acquired"] == 20
    assert counts["retrieval"]["scored_acquired"] == 40
    assert counts["session_construction"]["scored_acquired"] == 60
    assert counts["full"]["scored_acquired"] == 160
    assert counts["retrieval"]["scored_trials"] == 0
    assert counts["full"]["scored_trials"] == counts["fresh"]["scored_trials"]
    assert counts["full"]["tasks"]["unfamiliar_longer"]["acquired"] == 20
    assert counts["fresh"]["tasks"]["recall_checkpoint"]["acquired"] == 0
    assert counts["retrieval"]["tasks"]["recall_checkpoint"]["acquired"] == 20
    assert counts["session_construction"]["tasks"]["compose_persist"]["acquired"] == 0
    assert counts["full"]["line_interference_after_tasks"] == 20
    assert counts["full"]["range_after_tasks"] == 20
    assert counts["full"]["min_after_tasks"] == 20
    assert stored["accepted_as_architecture"] is False
    assert stored["installed_in_runtime"] is False
    assert stored["architecture_improvement_claimed"] is False
    assert stored["gpu_used"] is False
    assert stored["vram_before_mib"] == stored["vram_after_mib"]
    assert stored["evidence"]["architectural_evidence"] == "not_established"
    assert stored["preserved_benchmarks"]["E266"] == E266_SHA
    assert stored["preserved_archives"]["Brain_Inspired_Research_Record_v0.7.zip"] == "c297424d0c5bf9770d63d2e4e7c5dd7d29ada52aac1594243d9e9afc11f801aa"
