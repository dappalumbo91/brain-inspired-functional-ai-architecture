"""Architecture Alpha milestone. Thresholds are the D-038 evaluation plan."""

from __future__ import annotations

import pytest

from architecture_alpha.milestone import run_comparison
from architecture_alpha.system import (
    Approval,
    Budget,
    Evaluator,
    PermissionError_,
    Procedure,
    Registry,
    primitive_range,
)


def test_registry_rejects_an_unapproved_procedure() -> None:
    registry = Registry(Budget())
    evaluator = Evaluator()
    procedure = Procedure("range", primitive_range, "proposal")
    with pytest.raises(PermissionError_):
        registry.retain("range", procedure, Approval(object()), evaluator)


def test_candidate_beats_the_matched_baselines_on_the_preregistered_tasks() -> None:
    report = run_comparison()
    assert report["accepted_as_architecture"] is False
    assert report["installed_in_runtime"] is False
    assert report["general_intelligence_claimed"] is False
    assert report["biological_data_used"] is False
    assert report["gpu_used"] is False
    candidate = report["arms"]["candidate"]
    assert candidate["line_acquisition_passed"] is True
    assert candidate["line_retention_passed"] is True
    assert candidate["line_transfer_passed"] is True
    assert candidate["line_interference_passed"] is True
    assert candidate["range_acquired"] is True
    assert candidate["range_transferred"] is True
    assert candidate["range_development"]["origin"] == "constructed"
    assert candidate["range_development"]["name"] == "range"
    assert candidate["range_development"]["trials"] == 2
    assert candidate["min_origin"] == "found"
    assert candidate["min_prediction"] == pytest.approx(1.0)
    assert candidate["budget"]["constructor_trials"] == 2
    assert candidate["budget"]["episodes"] <= 64
    assert candidate["budget"]["procedures"] <= 8
    assert candidate["budget"]["slots"] <= 4

    amnesic = report["arms"]["learning_without_persistent_memory"]
    assert amnesic["line_acquisition_passed"] is True
    assert amnesic["line_retention_passed"] is False
    retrieval = report["arms"]["retrieval_only"]
    assert retrieval["line_transfer_passed"] is False
    assert retrieval["range_acquired"] is False
    assert report["arms"]["static_zero"]["range_acquired"] is False
    assert report["arms"]["ablation_no_constructor"]["range_acquired"] is False
    assert report["arms"]["ablation_no_persistent_parameters"]["line_retention_passed"] is False
    assert report["arms"]["ablation_self_approval"]["range_development"]["name"] == "max"
    assert report["arms"]["ablation_self_approval"]["range_acquired"] is False
    assert report["arms"]["ablation_single_slot"]["line_interference_passed"] is False

    claims = {(item["metric"], item["baseline"]) for item in report["advantage_claims"]}
    assert ("line_retention", "learning_without_persistent_memory") in claims
    assert ("line_transfer", "retrieval_only") in claims
    assert ("range_acquisition", "static_zero") in claims
    assert ("range_acquisition", "ablation_self_approval") in claims
    assert ("line_interference", "ablation_single_slot") in claims
