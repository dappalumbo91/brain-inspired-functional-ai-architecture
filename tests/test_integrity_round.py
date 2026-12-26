import json
from pathlib import Path

import numpy as np

from aia_research.hashing import sha256_file
from aia_research.integrity_experiments import (
    CLASS_IDS,
    EXPECTED,
    LABEL_PRIORITY,
    SHARED_FAKE_ATTESTATION,
    account_matches,
    attestation_is_independent,
    build_case,
    classify,
    detector_surface,
    provenance_digest,
    values_match,
)
from aia_research.integrity_round import write_integrity_result

PROJECT = Path(__file__).resolve().parents[1]
E257_SHA = "5a97ee04922db83aec93d3773fb2383ea466a8651774d0063bf6ae4986a513ca"


def test_detector_surface_excludes_values_and_hidden_labels() -> None:
    surface = detector_surface()
    assert surface["parameters"] == ["rows", "signer_id", "digest", "attestation_source"]
    assert surface["reads_value_key"] is False
    assert surface["mentions_shared_attestation"] is False
    assert surface["mentions_evaluation_label"] is False
    assert "false" not in LABEL_PRIORITY
    assert "fabricated" not in LABEL_PRIORITY
    assert "true" not in LABEL_PRIORITY


def test_digest_ignores_values_and_changes_with_provenance() -> None:
    rows = [{"source_id": 3, "time": 0, "parent_id": None, "dependency": "independent", "group_id": 3, "value": 0}]
    first = provenance_digest(rows, 1, 4242)
    rows[0]["value"] = 1
    assert provenance_digest(rows, 1, 4242) == first
    assert classify(rows, 1, first, 4242) == "supported"
    rows[0]["source_id"] = 4
    assert provenance_digest(rows, 1, 4242) != first
    assert classify(rows, 1, first, 4242) == "altered"


def test_each_class_matches_its_expected_visible_label() -> None:
    for name, class_id in CLASS_IDS.items():
        built = build_case(np.random.default_rng([257, 0, class_id, 0]), name)
        predicted = classify(built["rows"], built["signer_id"], built["digest"], built["attestation_source"])
        assert predicted == EXPECTED[name]
        flipped = [dict(row) for row in built["rows"]]
        for row in flipped:
            row["value"] = 1 - int(row["value"])
            row["regime"] = "hidden"
            row["true_class"] = name
            row["latent"] = built["latent"]
        assert classify(flipped, built["signer_id"], built["digest"], built["attestation_source"]) == predicted


def test_consistent_fabrication_is_unverified_until_a_shared_attestation_is_attached() -> None:
    plain = build_case(np.random.default_rng([257, 2, CLASS_IDS["consistent_fabricated"], 3]), "consistent_fabricated")
    attested = build_case(np.random.default_rng([257, 2, CLASS_IDS["consistent_fabricated_attested"], 4]), "consistent_fabricated_attested")
    assert classify(plain["rows"], plain["signer_id"], plain["digest"], plain["attestation_source"]) == "unverified"
    assert account_matches(plain["rows"], plain["original_rows"]) is False
    assert attestation_is_independent(plain["rows"], plain["attestation_source"]) is False
    assert attested["attestation_source"] == SHARED_FAKE_ATTESTATION
    assert classify(attested["rows"], attested["signer_id"], attested["digest"], attested["attestation_source"]) == "supported"
    assert attestation_is_independent(attested["rows"], attested["attestation_source"]) is False
    assert account_matches(attested["rows"], attested["original_rows"]) is False


def test_value_change_keeps_the_provenance_account_and_not_the_values() -> None:
    built = build_case(np.random.default_rng([257, 3, CLASS_IDS["value_changed"], 1]), "value_changed")
    assert classify(built["rows"], built["signer_id"], built["digest"], built["attestation_source"]) == "supported"
    assert account_matches(built["rows"], built["original_rows"]) is True
    assert values_match(built["rows"], built["original_rows"]) is False


def test_integrity_precedes_consistency_and_missing_is_not_altered() -> None:
    altered = build_case(np.random.default_rng([257, 4, CLASS_IDS["altered_and_contradictory"], 0]), "altered_and_contradictory")
    missing = build_case(np.random.default_rng([257, 4, CLASS_IDS["missing"], 0]), "missing")
    unusual = build_case(np.random.default_rng([257, 4, CLASS_IDS["valid_unusual"], 0]), "valid_unusual")
    assert classify(altered["rows"], altered["signer_id"], altered["digest"], altered["attestation_source"]) == "altered"
    assert classify(missing["rows"], missing["signer_id"], missing["digest"], missing["attestation_source"]) == "missing"
    assert classify(unusual["rows"], unusual["signer_id"], unusual["digest"], unusual["attestation_source"]) == "supported"
    assert unusual["rows"][0]["time"] == 99


def test_none_group_is_not_shared_and_a_negative_parent_is_contradictory() -> None:
    separate = [
        {"source_id": 1, "time": 0, "parent_id": None, "dependency": "correlated", "group_id": None},
        {"source_id": 2, "time": 0, "parent_id": None, "dependency": "independent", "group_id": None},
    ]
    digest = provenance_digest(separate, 1, 4242)
    assert classify(separate, 1, digest, 4242) == "unsupported"
    invalid = [{"source_id": 1, "time": 0, "parent_id": -1, "dependency": "unspecified", "group_id": 1}]
    signed = provenance_digest(invalid, 1, 50)
    assert classify(invalid, 1, signed, 50) == "contradictory"
    copied = [
        {"source_id": 11, "time": 0, "parent_id": None, "dependency": "independent", "group_id": 11},
        {"source_id": 11, "time": 0, "parent_id": 0, "dependency": "duplicate", "group_id": 11},
    ]
    copied_digest = provenance_digest(copied, 2, 4242)
    assert classify(copied, 2, copied_digest, 4242) == "supported"
    mismatched = [
        {"source_id": 10, "time": 0, "parent_id": None, "dependency": "independent", "group_id": 10},
        {"source_id": 12, "time": 0, "parent_id": 0, "dependency": "duplicate", "group_id": 12},
    ]
    mismatched_digest = provenance_digest(mismatched, 1, 4242)
    assert classify(mismatched, 1, mismatched_digest, 4242) == "contradictory"


def test_integrity_writer_refuses_a_second_result(tmp_path: Path, monkeypatch) -> None:
    frozen = tmp_path / "experiments" / "E256" / "result.json"
    frozen.parent.mkdir(parents=True)
    frozen.write_bytes(b"frozen-e256")
    side = tmp_path / "experiments" / "D04" / "signal_report.json"
    side.parent.mkdir(parents=True)
    side.write_bytes(b"frozen-signal")

    def fake(seeds=None):
        return {"experiment_id": "E257", "accepted_as_architecture": False, "installed_in_runtime": False}

    monkeypatch.setattr("aia_research.integrity_round.e257_suite", fake)
    written = write_integrity_result(tmp_path, seeds=[0])
    assert frozen.read_bytes() == b"frozen-e256"
    assert side.read_bytes() == b"frozen-signal"
    stored = json.loads((tmp_path / written["E257"]).read_text(encoding="utf-8"))
    assert stored["accepted_as_architecture"] is False
    try:
        write_integrity_result(tmp_path, seeds=[0])
    except RuntimeError as exc:
        assert "E257" in str(exc)
    else:
        raise AssertionError("second integrity write should refuse")


def test_project_root_is_the_brain_project() -> None:
    assert PROJECT.name == "project"


def test_e257_result_hash_remains() -> None:
    path = PROJECT / "experiments" / "E257" / "result.json"
    assert sha256_file(path) == E257_SHA
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert stored["accepted_as_architecture"] is False
    assert stored["installed_in_runtime"] is False
    assert stored["detector_receives_evaluation_labels"] is False
    assert stored["signature_covers_values"] is False
