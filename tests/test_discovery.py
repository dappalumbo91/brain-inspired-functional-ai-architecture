import json

import pytest

from aia_research.discovery import SEED_ENTRIES, acquisition_allowed, add_entry, ensure_seed, load_registry, validate_entry


def test_seed_entries_validate() -> None:
    for entry in SEED_ENTRIES:
        assert validate_entry(entry) == []
        allowed, reason = acquisition_allowed(entry)
        assert allowed is False
        assert reason


def test_ensure_seed_is_idempotent(tmp_path) -> None:
    first = ensure_seed(tmp_path)
    second = ensure_seed(tmp_path)
    assert [row["id"] for row in SEED_ENTRIES] == first
    assert second == []
    assert [row["id"] for row in load_registry(tmp_path)] == [row["id"] for row in SEED_ENTRIES]


def test_notes_cannot_carry_a_token(tmp_path) -> None:
    entry = dict(SEED_ENTRIES[0])
    entry["id"] = "RD-TEST"
    entry["discovered"] = "status text ghp_exampletokenvalue should not survive"
    saved = add_entry(tmp_path, entry)
    blob = json.dumps(saved)
    assert "ghp_" not in blob
    assert "[redacted]" in blob


def test_download_without_a_justification_is_rejected(tmp_path) -> None:
    entry = dict(SEED_ENTRIES[0])
    entry["id"] = "RD-DOWNLOAD"
    entry["downloaded"] = True
    entry["bytes"] = 10
    entry["sha256"] = "abc"
    with pytest.raises(ValueError, match="resource_justification"):
        add_entry(tmp_path, entry)


def test_duplicate_registry_id_is_rejected(tmp_path) -> None:
    ensure_seed(tmp_path)
    with pytest.raises(ValueError, match="already exists"):
        add_entry(tmp_path, dict(SEED_ENTRIES[0]))
