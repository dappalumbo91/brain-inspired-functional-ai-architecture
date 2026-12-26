"""E268 guards. The official suite is not called here."""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest

from aia_research.hashing import sha256_file
from aia_research.transfer_round import write_transfer_result
from architecture_alpha.system import Budget
from architecture_alpha.transfer import (
    OFFICIAL_STREAM,
    generate_replicate,
    generation_preflight,
    solve_transfer,
    _run_arm,
)

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "prototypes" / "architecture_alpha" / "transfer.py"


def test_preflight_refuses_scored_streams() -> None:
    for stream in (OFFICIAL_STREAM, 264, 265, 266, 267):
        with pytest.raises(RuntimeError, match="official"):
            generation_preflight(stream)


def test_request_is_not_compiled_and_the_old_abstraction_is_absent() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    assert "anti_unify" not in text
    assert "force_unapproved" not in text
    assert "secret_labels" not in inspect.signature(solve_transfer).parameters
    assert "propose_fresh(train)" in text
    assert Budget.max_constructor_trials == 4
    assert Budget.max_procedures == 8
    assert Budget.max_episodes == 64


def test_preflight_replicate_separates_context_from_descriptor() -> None:
    case = generate_replicate(2689, 0)
    assert case["identifiable"] is True
    exact = _run_arm("exact_key", case)
    contextual = _run_arm("contextual", case)
    constructed = _run_arm("contextual_construction", case)
    fresh = _run_arm("fresh", case)
    assert exact["retrieval_acquired"] == 1
    assert contextual["retrieval_acquired"] == 6
    assert constructed["retrieval_acquired"] == 6
    assert fresh["retrieval_acquired"] == 0
    assert exact["construction_acquired"] == 0
    assert contextual["construction_acquired"] == 0
    assert constructed["construction_acquired"] == 2
    assert fresh["construction_acquired"] == 1
    assert exact["episodic_acquired"] == 1
    assert fresh["episodic_acquired"] == 0
    assert exact["tasks"]["misleading_name"]["failure_class"] == "incorrect_reuse"
    assert contextual["tasks"]["misleading_name"]["failure_class"] == "acquired"
    assert contextual["tasks"]["misleading_name"]["descriptor"]["name"] == "threshold:count:lt:0"
    assert contextual["tasks"]["lying_request"]["failure_class"] == "incorrect_reuse"
    assert contextual["tasks"]["interval_open"]["failure_class"] == "correct_abstention"
    assert contextual["tasks"]["partial_pivot"]["failure_class"] == "correct_abstention"
    assert exact["tasks"]["partial_pivot"]["failure_class"] == "incorrect_reuse"
    assert constructed["tasks"]["new_pivot_persist"]["failure_class"] == "acquired"
    assert contextual["tasks"]["new_pivot_persist"]["failure_class"] == "parameter_unbound"
    assert exact["incremental_constructor_executions"] == exact["exposure_trials"]
    assert constructed["scored_trials"] > 0
    assert exact["historical_constructor_trials"] == 2
    assert exact["final_budget"]["procedures"] <= 8
    assert exact["final_budget"]["episodes"] <= 64
    assert contextual["anti_unification_used"] is False


E268_SHA = "c1956cf40038e5ad61e7747a01c0ab54f788508d2b3c7e71ceb7e23808704e3e"
E267_SHA = "1dfc08ca488f6f94a158ba6e889370e439bf7580d18f04d9dc332bfec4a602e8"
V08_SHA = "db9cb13fba5cefa1048747decd00a2288851475267385a840149ac90d4feb880"


def test_e268_records_the_transfer_comparison_and_does_not_accept_the_architecture() -> None:
    path = PROJECT / "experiments" / "E268" / "result.json"
    assert sha256_file(path) == E268_SHA
    assert sha256_file(PROJECT / "experiments" / "E267" / "result.json") == E267_SHA
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["identifiable_replicates"] == 20
    assert stored["budget_enlarged"] is False
    assert stored["e266_anti_unification_used"] is False
    assert stored["e267_modified"] is False
    assert stored["fourth_loop_added"] is False
    assert stored["installed_in_runtime"] is False
    assert stored["accepted_as_architecture"] is False
    assert stored["architecture_improvement_claimed"] is False
    assert stored["general_intelligence_claimed"] is False
    assert stored["contextual_improves_on_exact_key"] is True
    assert stored["contextual_versus_exact_key"] == "more_successes"
    assert stored["contextual_construction_improves_on_fresh"] is False
    assert stored["contextual_construction_versus_fresh"] == "more_successes_and_more_incorrect"
    assert stored["contextual_construction_improves_on_contextual"] is True
    assert stored["contextual_construction_improves_on_exact_key"] is True
    arms = stored["arms"]
    assert arms["exact_key"]["retrieval_acquired"] == 20
    assert arms["contextual"]["retrieval_acquired"] == 120
    assert arms["contextual_construction"]["retrieval_acquired"] == 120
    assert arms["fresh"]["retrieval_acquired"] == 0
    assert arms["contextual_construction"]["construction_acquired"] == 40
    assert arms["fresh"]["construction_acquired"] == 20
    assert arms["contextual"]["construction_acquired"] == 0
    assert arms["exact_key"]["scored_acquired"] == 40
    assert arms["contextual"]["scored_acquired"] == 140
    assert arms["contextual_construction"]["scored_acquired"] == 180
    assert arms["fresh"]["scored_acquired"] == 20
    assert arms["exact_key"]["incorrect_reuse"] == 60
    assert arms["contextual"]["incorrect_reuse"] == 20
    assert arms["fresh"]["incorrect_reuse"] == 0
    assert arms["exact_key"]["scored_trials"] == 0
    assert arms["contextual"]["scored_trials"] == 0
    assert arms["contextual_construction"]["scored_trials"] == 45
    assert arms["fresh"]["scored_trials"] == 45
    assert arms["exact_key"]["coordinator_steps"] == 820
    assert arms["contextual_construction"]["coordinator_steps"] == 880
    assert arms["fresh"]["coordinator_steps"] == 660
    assert arms["contextual"]["tasks"]["lying_request"]["incorrect_reuse"] == 20
    assert arms["contextual"]["tasks"]["interval_open"]["correct_abstention"] == 20
    assert arms["exact_key"]["tasks"]["renamed_north"]["failure_classes"]["exact_key_miss"] == 20
    assert arms["fresh"]["tasks"]["recall_after_break"]["failure_classes"]["missing_episode"] == 20
    assert arms["contextual_construction"]["tasks"]["new_pivot_persist"]["acquired"] == 20
    coordination = stored["coordination_diagnostic"]
    assert coordination["identifiable"] == 20
    assert coordination["tasks"]["reuse_count"] == {"adaptive_acquired": 20, "fixed_acquired": 20}
    assert coordination["tasks"]["compose_count"] == {"adaptive_acquired": 20, "fixed_acquired": 0}
    assert coordination["tasks"]["recall_marked"] == {"adaptive_acquired": 20, "fixed_acquired": 0}
    assert stored["replicates_detail"][0]["coordination"]["mixed_into_retrieval_score"] is False
    assert stored["gpu_used"] is False
    assert stored["vram_before_mib"] == stored["vram_after_mib"]
    assert stored["evidence"]["architectural_evidence"] == "not_established"
    assert stored["evidence"]["implementation_verification"] == "established"
    assert stored["preserved_benchmarks"]["E267"] == E267_SHA
    assert stored["preserved_archives"]["Brain_Inspired_Research_Record_v0.8.zip"] == V08_SHA


def test_writer_refuses_a_second_call_and_leaves_e267(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E267" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e267")
    archive = tmp_path / "packaging" / "out" / "Brain_Inspired_Research_Record_v0.8.zip"
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b"frozen-v08")

    def fake(root):
        path = Path(root) / "experiments" / "E268" / "result.json"
        path.parent.mkdir(parents=True)
        path.write_text("{}\n", encoding="utf-8")
        return {"experiment_id": "E268"}

    monkeypatch.setattr("aia_research.transfer_round.e268_suite", fake)
    write_transfer_result(tmp_path)
    with pytest.raises(RuntimeError, match="refusing to rerun"):
        write_transfer_result(tmp_path)
    assert frozen.read_bytes() == b"frozen-e267"
    assert archive.read_bytes() == b"frozen-v08"
    stored = json.loads((tmp_path / "experiments" / "E268" / "result.json").read_text(encoding="utf-8"))
    assert stored["experiment_id"] == "E268"
    assert stored["preserved_benchmarks"]["E267"] == sha256_file(frozen)
