"""E263 criteria and writer protection. The stochastic diagnostic is not run here."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from aia_research.diagnostic_round import write_diagnostic_result
from aia_research.field_coupling import N_LANES, N_ROWS, N_TRAIN, _field_wave
from aia_research.hashing import sha256_file
from aia_research.mechanism_diagnosis import (
    SEED_STREAM,
    classify_diagnosis,
    quadrature,
    rank2_fraction,
)

PROJECT = Path(__file__).resolve().parents[1]
E262_SHA = "789ad550ba6e474128abedc8673da4d4b31697a975f23fc3740ccbc848a0a55b"


def _flags(**overrides: bool) -> dict[str, bool]:
    flags = {name: False for name in (
        "model_specification",
        "model_complexity",
        "fundamental_ambiguity",
        "selection_methodology",
        "insufficient_statistical_information",
    )}
    flags.update(overrides)
    return flags


def test_cause_order_is_fixed_before_any_score() -> None:
    assert classify_diagnosis(_flags())["primary_cause"] == "mixed_or_unresolved"
    assert classify_diagnosis(_flags(model_complexity=True, fundamental_ambiguity=True))["primary_cause"] == "model_complexity"
    specification = classify_diagnosis(_flags(model_specification=True, model_complexity=True))
    assert specification["primary_cause"] == "model_specification"
    assert specification["multiple_causes"] is True
    assert specification["mechanism_interpretation_allowed"] is False
    assert specification["architecture_decision_follows"] is False
    ambiguity = classify_diagnosis(_flags(fundamental_ambiguity=True, selection_methodology=True))
    assert ambiguity["contributing_causes"] == ["fundamental_ambiguity", "selection_methodology"]


def test_noiseless_wave_is_rank_2_and_in_quadrature() -> None:
    wave = _field_wave(N_ROWS, N_LANES)
    assert rank2_fraction(wave[:N_TRAIN]) >= 0.99
    time = np.arange(N_TRAIN)
    scores = np.column_stack([np.cos(2.0 * np.pi * time / 20.0), np.sin(2.0 * np.pi * time / 20.0)])
    phase = quadrature(scores)
    assert phase["contemporaneous_absolute_correlation"] <= 0.05
    assert phase["best_lag_absolute_correlation"] >= 0.99
    assert SEED_STREAM != 262


def test_writer_refuses_a_second_call_and_leaves_e262(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E262" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e262")
    archive = tmp_path / "packaging" / "out" / "Brain_Inspired_Research_Record_v0.3.zip"
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b"frozen-v03")

    def fake(root):
        del root
        return {
            "experiment_id": "E263",
            "accepted_as_architecture": False,
            "installed_in_runtime": False,
            "mechanism_interpretation_allowed": False,
            "biological_refit": False,
            "architecture_decision_follows": False,
        }

    monkeypatch.setattr("aia_research.diagnostic_round.e263_suite", fake)
    written = write_diagnostic_result(tmp_path)
    assert frozen.read_bytes() == b"frozen-e262"
    assert archive.read_bytes() == b"frozen-v03"
    stored = json.loads((tmp_path / written["E263"]).read_text(encoding="utf-8"))
    assert stored["biological_refit"] is False
    assert stored["architecture_decision_follows"] is False
    assert stored["preserved_benchmarks"]["E262"] == sha256_file(frozen)
    with pytest.raises(RuntimeError, match="E263"):
        write_diagnostic_result(tmp_path)


def test_e262_hash_is_unchanged_before_e263() -> None:
    assert sha256_file(PROJECT / "experiments" / "E262" / "result.json") == E262_SHA


E263_SHA = "ebbd81e78e589c32524c46d524cce74ad26e1afd16769daad9b5984d9e950a9f"


def test_e263_records_an_identifiability_limit_and_does_not_refit_biology() -> None:
    path = PROJECT / "experiments" / "E263" / "result.json"
    assert sha256_file(path) == E263_SHA
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["biological_refit"] is False
    assert stored["biological_series_loaded"] is False
    assert stored["e262_protocol_modified"] is False
    assert stored["parameters_adjusted_after_results"] is False
    assert stored["mechanism_interpretation_allowed"] is False
    assert stored["mechanism_established"] is False
    assert stored["accepted_as_architecture"] is False
    assert stored["installed_in_runtime"] is False
    assert stored["architecture_decision_follows"] is False
    assert stored["shared_field_installed"] is False
    assert stored["evidence_labels"]["synthetic_mechanism_evidence"] == "not_established"
    assert stored["evidence_labels"]["biological_correspondence"] == "not_established"
    assert stored["evidence_labels"]["architectural_evidence"] == "not_established"
    assert stored["diagnosis"]["primary_cause"] == "mixed_or_unresolved"
    assert stored["diagnosis"]["identifiability_limitation"] is True
    assert stored["diagnosis"]["contributing_causes"] == []
    assert stored["preserved_benchmarks"]["E262"] == E262_SHA
    assert "C:/Users" not in path.read_text(encoding="utf-8")
    assert "C:\\Users" not in path.read_text(encoding="utf-8")
