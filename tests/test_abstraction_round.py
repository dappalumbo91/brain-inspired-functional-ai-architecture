"""E266 writer guards and the frozen abstraction rule. The official suite is not called here."""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest

from aia_research.abstraction_round import write_abstraction_result
from aia_research.hashing import sha256_file
from architecture_alpha.e266 import (
    OFFICIAL_STREAM,
    ThresholdTree,
    anti_unify,
    generation_preflight,
    propose_fresh,
)
from architecture_alpha.system import Budget, Example, training_mean_absolute_error

PROJECT = Path(__file__).resolve().parents[1]
E264_SHA = "0a9c51031c778d72ae9a5b565ef013334d9ea0978469c09490f77d9df9c2ab38"
E265_SHA = "4e5625e3eea79f24deb043ab644b5794e629ab1fde259b33f2cfa7679334fa95"


def test_preflight_refuses_scored_streams() -> None:
    for stream in (OFFICIAL_STREAM, 264, 265):
        with pytest.raises(RuntimeError, match="official"):
            generation_preflight(stream)


def test_fresh_proposal_does_not_take_heldout_rows_or_name_the_task() -> None:
    assert "heldout" not in inspect.signature(propose_fresh).parameters
    forbidden = ("count_gt_0", "count_lt_0", "count_gt_025", "count_between", "sum_gt_025", "count_gt_0_repeat", 0.25, -0.1)
    assert not any(item in propose_fresh.__code__.co_consts for item in forbidden)
    rows = (
        Example((1.0, -1.0), 1.0),
        Example((0.5, 0.0, -2.0), 1.0),
        Example((-1.0, -0.5), 0.0),
        Example((2.0, 1.0, -1.0), 2.0),
    )
    proposal = propose_fresh(rows)
    assert proposal["heldout_rows_read"] == 0
    assert proposal["schema"] == "count"
    assert len(proposal["programs"]) <= 4
    assert any(training_mean_absolute_error(program, rows) <= 1e-8 for program in proposal["programs"])
    assert Budget.max_constructor_trials == 4


def test_anti_unification_reuses_only_source_values() -> None:
    assert "rows" not in inspect.signature(anti_unify).parameters
    positive = ThresholdTree("count", "gt", 0.0)
    negative = ThresholdTree("count", "lt", 0.0)
    record = anti_unify((positive, negative))
    assert record["accepted"] is True
    assert record["holes"] == ["direction"]
    assert record["n_fixed"] == 3
    assert record["savings"] == 2
    assert record["instantiation_names"] == ["threshold:count:gt:0", "threshold:count:lt:0"]
    assert record["installed"] is False
    assert record["approved_by_evaluator"] is False
    assert record["later_labels_read"] == 0
    identical = anti_unify((positive, positive))
    assert identical["accepted"] is False
    assert identical["n_holes"] == 0
    assert anti_unify((positive,))["accepted"] is False


def test_writer_refuses_a_second_call_and_leaves_e265(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E265" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e265")
    archive = tmp_path / "packaging" / "out" / "Brain_Inspired_Research_Record_v0.6.zip"
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b"frozen-v06")

    def fake(root):
        del root
        return {
            "experiment_id": "E266",
            "accepted_as_architecture": False,
            "installed_in_runtime": False,
            "architecture_improvement_claimed": False,
            "abstraction_installed": False,
            "biological_refit": False,
            "mechanism_interpretation_allowed": False,
            "architecture_decision_follows": False,
        }

    monkeypatch.setattr("aia_research.abstraction_round.e266_suite", fake)
    written = write_abstraction_result(tmp_path)
    assert frozen.read_bytes() == b"frozen-e265"
    assert archive.read_bytes() == b"frozen-v06"
    stored = json.loads((tmp_path / written["E266"]).read_text(encoding="utf-8"))
    assert stored["architecture_improvement_claimed"] is False
    assert stored["abstraction_installed"] is False
    assert stored["preserved_benchmarks"]["E265"] == sha256_file(frozen)
    with pytest.raises(RuntimeError, match="E266"):
        write_abstraction_result(tmp_path)


E266_SHA = "68ad4fc7b631806a4c8fcbbc5f313f49615b2d61f298c6eaeff91be30a39d675"


def test_e266_records_the_abstraction_comparison_and_does_not_accept_the_architecture() -> None:
    path = PROJECT / "experiments" / "E266" / "result.json"
    assert sha256_file(path) == E266_SHA
    assert sha256_file(PROJECT / "experiments" / "E265" / "result.json") == E265_SHA
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["identifiable_replicates"] == 20
    assert stored["budget_enlarged"] is False
    assert stored["constructor_trial_budget"] == 4
    assert stored["trials_per_task"] == 4
    assert stored["declared_maximum_incremental_executions"] == 24
    assert stored["trial_counter_reset_per_task"] is True
    assert stored["heldout_visible_to_search"] is False
    assert stored["heldout_visible_to_abstraction"] is False
    assert stored["self_approval_used"] is False
    assert stored["abstraction_installed"] is False
    assert stored["learned_abstraction_improves_on_fresh_synthesis"] is False
    assert stored["learned_abstraction_versus_fresh_synthesis"] == "not_improved"
    assert stored["learned_abstraction_improves_on_exact_retrieval"] is True
    assert stored["learned_abstraction_versus_exact_retrieval"] == "more_successes"
    counts = stored["arm_counts"]
    assert counts["fresh_synthesis"]["later_acquired"] == 42
    assert counts["exact_retrieval"]["later_acquired"] == 19
    assert counts["learned_abstraction"]["later_acquired"] == 24
    assert counts["no_expansion"]["later_acquired"] == 0
    assert counts["learned_abstraction"]["abstractions_accepted"] == 18
    assert counts["fresh_synthesis"]["tasks"]["count_between"]["acquired"] == 0
    assert counts["fresh_synthesis"]["tasks"]["count_gt_0_repeat"]["approved_but_not_retained"] == 17
    assert counts["fresh_synthesis"]["range_after_tasks"] == 20
    assert counts["no_expansion"]["min_after_tasks"] == 20
    assert counts["learned_abstraction"]["line_interference_after_tasks"] == 20
    assert stored["accepted_as_architecture"] is False
    assert stored["installed_in_runtime"] is False
    assert stored["general_intelligence_claimed"] is False
    assert stored["architecture_improvement_claimed"] is False
    assert stored["biological_refit"] is False
    assert stored["mechanism_interpretation_allowed"] is False
    assert stored["architecture_decision_follows"] is False
    assert stored["evidence"]["synthetic_mechanism_evidence"] == "not_established"
    assert stored["evidence"]["architectural_evidence"] == "not_established"
    assert stored["preserved_benchmarks"]["E265"] == E265_SHA
    assert stored["preserved_archives"]["Brain_Inspired_Research_Record_v0.6.zip"] == "242f7ed53e61bfce83744842bc55b642b0cbaacd1b9f4fe49506d9c3c5a7fe73"


def test_registered_results_are_unchanged() -> None:
    assert sha256_file(PROJECT / "experiments" / "E265" / "result.json") == E265_SHA
    assert sha256_file(PROJECT / "experiments" / "E264" / "result.json") == E264_SHA
