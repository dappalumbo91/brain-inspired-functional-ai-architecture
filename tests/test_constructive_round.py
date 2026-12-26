"""E264 writer guards. The official suite is not called here."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from aia_research.constructive_round import write_constructive_result
from aia_research.hashing import sha256_file
from architecture_alpha.e264 import OFFICIAL_STREAM, separation_preflight

PROJECT = Path(__file__).resolve().parents[1]
E262_SHA = "789ad550ba6e474128abedc8673da4d4b31697a975f23fc3740ccbc848a0a55b"
E263_SHA = "ebbd81e78e589c32524c46d524cce74ad26e1afd16769daad9b5984d9e950a9f"


def test_preflight_refuses_the_official_stream() -> None:
    with pytest.raises(RuntimeError, match="official"):
        separation_preflight(OFFICIAL_STREAM)


def test_writer_refuses_a_second_call_and_leaves_e263(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E263" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e263")
    archive = tmp_path / "packaging" / "out" / "Brain_Inspired_Research_Record_v0.4.zip"
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b"frozen-v04")

    def fake(root):
        del root
        return {
            "experiment_id": "E264",
            "accepted_as_architecture": False,
            "installed_in_runtime": False,
            "biological_refit": False,
            "mechanism_interpretation_allowed": False,
            "architecture_decision_follows": False,
        }

    monkeypatch.setattr("aia_research.constructive_round.e264_suite", fake)
    written = write_constructive_result(tmp_path)
    assert frozen.read_bytes() == b"frozen-e263"
    assert archive.read_bytes() == b"frozen-v04"
    stored = json.loads((tmp_path / written["E264"]).read_text(encoding="utf-8"))
    assert stored["biological_refit"] is False
    assert stored["architecture_decision_follows"] is False
    assert stored["preserved_benchmarks"]["E263"] == sha256_file(frozen)
    with pytest.raises(RuntimeError, match="E264"):
        write_constructive_result(tmp_path)


E264_SHA = "0a9c51031c778d72ae9a5b565ef013334d9ea0978469c09490f77d9df9c2ab38"


def test_e264_records_a_budget_miss_and_does_not_accept_the_architecture() -> None:
    path = PROJECT / "experiments" / "E264" / "result.json"
    assert sha256_file(path) == E264_SHA
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["reading_key"] == "none_acquired"
    assert stored["identifiable_replicates"] == 20
    assert stored["candidate_heldout_acquisitions"] == 0
    assert stored["arm_counts"]["candidate"]["search_failed"] == 20
    assert stored["arm_counts"]["candidate"]["count_transfer"] == 0
    assert stored["arm_counts"]["candidate"]["range_acquired"] == 20
    assert stored["grammar_audit"]["outside_closed_grammar"] is True
    assert stored["grammar_audit"]["g0_matches"] == []
    assert stored["gap_exceeds_trial_budget"] is True
    assert stored["budget_enlarged"] is False
    assert stored["heldout_visible_to_search"] is False
    assert stored["biological_refit"] is False
    assert stored["mechanism_interpretation_allowed"] is False
    assert stored["architecture_decision_follows"] is False
    assert stored["accepted_as_architecture"] is False
    assert stored["installed_in_runtime"] is False
    assert stored["general_intelligence_claimed"] is False
    assert stored["evidence"]["synthetic_mechanism_evidence"] == "not_established"
    assert stored["evidence"]["biological_correspondence"] == "not_established"
    assert stored["evidence"]["architectural_evidence"] == "not_established"
    assert stored["preserved_benchmarks"]["E262"] == E262_SHA
    assert stored["preserved_benchmarks"]["E263"] == E263_SHA
    text = path.read_text(encoding="utf-8")
    assert "C:/Users" not in text
    assert "C:\\Users" not in text


def test_e262_and_e263_are_unchanged_before_e264() -> None:
    assert sha256_file(PROJECT / "experiments" / "E262" / "result.json") == E262_SHA
    assert sha256_file(PROJECT / "experiments" / "E263" / "result.json") == E263_SHA
