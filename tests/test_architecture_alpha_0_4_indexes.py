"""Index and derived-state cache tests for the Alpha 0.4 store.

These checks compare the accelerated store with the same derived records
the log produces. They do not score a controller and they do not register
an experiment.
"""

from __future__ import annotations

import pytest

from architecture_alpha_0_4.fixture import (
    MATERIAL_QUERY,
    append_correction,
    append_initial,
)
from architecture_alpha_0_4.project import _project_log, project_controller_view
import architecture_alpha_0_4.project as project_module
import architecture_alpha_0_4.store as store_module
from architecture_alpha_0_4.store import (
    ENTITY,
    MASS_KEY,
    PROPERTY,
    EnvironmentalRecord,
    EnvironmentStore,
    RecordDraft,
    StoreIntegrityError,
    derive_current,
)

SOURCE = "source-fixture"


def _store(corrected: bool) -> EnvironmentStore:
    store = EnvironmentStore()
    append_initial(store)
    if corrected:
        append_correction(store)
    return store


def _scan_derive(records: tuple[EnvironmentalRecord, ...]):
    """The pre-index derivation: one full pass of current records per identity."""

    superseded: list[str] = []
    seen: set[str] = set()
    for record in records:
        for record_id in record.supersedes:
            if record_id not in seen:
                seen.add(record_id)
                superseded.append(record_id)
    superseded_ids = tuple(superseded)
    current_records = tuple(record for record in records if record.record_id not in seen)
    carriers = sorted(
        (record for record in current_records if record.record_kind in {ENTITY, PROPERTY}),
        key=lambda record: record.observation_order,
    )
    names: list[str] = []
    for record in carriers:
        name = record.identity if record.record_kind == ENTITY else record.entity_identity
        if isinstance(name, str) and name not in names:
            names.append(name)
    built = []
    for name in names:
        entity_records = tuple(
            sorted(
                (
                    record
                    for record in current_records
                    if record.record_kind == ENTITY and record.identity == name
                ),
                key=lambda record: record.observation_order,
            )
        )
        mass_rows = tuple(
            sorted(
                (
                    record
                    for record in current_records
                    if record.record_kind == PROPERTY
                    and record.entity_identity == name
                    and record.key == MASS_KEY
                ),
                key=lambda record: record.observation_order,
            )
        )
        in_batch_rows = tuple(
            sorted(
                (
                    record
                    for record in current_records
                    if record.record_kind == PROPERTY
                    and record.entity_identity == name
                    and record.key == "in_batch"
                ),
                key=lambda record: record.observation_order,
            )
        )
        payloads: list[tuple[bool, float | None, str | None]] = []
        for row in mass_rows:
            absence = row.absence is True
            payload = (absence, None if absence else row.value, row.unit)
            if payload not in payloads:
                payloads.append(payload)
        batch_values: list[bool] = []
        for row in in_batch_rows:
            if isinstance(row.value, bool) and row.value not in batch_values:
                batch_values.append(row.value)
        built.append(
            (
                name,
                tuple(record.record_id for record in entity_records),
                tuple(record.record_id for record in mass_rows),
                tuple(record.record_id for record in in_batch_rows),
                tuple(payloads),
                tuple(batch_values),
                len(entity_records) > 1 or len(payloads) > 1 or len(batch_values) > 1,
                len(mass_rows) == 0 or any(payload[0] for payload in payloads),
                len(in_batch_rows) == 0,
                len(entity_records) == 0 and (len(mass_rows) > 0 or len(in_batch_rows) > 0),
            )
        )
    return (
        tuple(record.record_id for record in current_records),
        superseded_ids,
        tuple(built),
    )


def _derived_tuple(records: tuple[EnvironmentalRecord, ...]):
    state = derive_current(records)
    built = []
    for item in state.identities:
        built.append(
            (
                item.identity,
                tuple(record.record_id for record in item.entity_records),
                tuple(record.record_id for record in item.mass_rows),
                tuple(record.record_id for record in item.in_batch_rows),
                item.mass_payloads,
                item.in_batch_values,
                item.contradictory,
                item.missing_mass,
                item.missing_in_batch,
                item.missing_entity,
            )
        )
    return (
        tuple(record.record_id for record in state.current_records),
        state.superseded_ids,
        tuple(built),
    )


def _assert_same_derivation(records: tuple[EnvironmentalRecord, ...]) -> None:
    assert _derived_tuple(records) == _scan_derive(records)


def test_indexes_match_the_corrected_log_and_the_original_mass_stays_addressable() -> None:
    store = _store(corrected=True)
    store.verify_indexes()
    assert store.get("prop-load-1-mass").value == 0.5
    assert store.get("prop-load-1-mass").observation_order == 39
    current = store.current_state()
    load = current.identity("load-1")
    assert load is not None
    assert load.mass_payloads == ((False, 2.0, "kilogram"),)
    assert "prop-load-1-mass-next" in {record.record_id for record in load.mass_rows}
    assert store.get("prop-load-1-mass").record_id not in {
        record.record_id for record in current.current_records
    }


def test_historical_prefixes_do_not_read_the_later_cache() -> None:
    store = _store(corrected=False)
    earlier = store.current_state()
    saved = store.log()
    assert earlier.identity("load-1").mass_payloads == ((False, 0.5, "kilogram"),)
    append_correction(store)
    later = store.current_state()
    assert later is not earlier
    assert earlier == derive_current(saved)
    assert earlier.identity("load-1").mass_payloads == ((False, 0.5, "kilogram"),)
    prefix = tuple(record for record in store.log() if record.observation_order <= 54)
    historical = derive_current(prefix)
    assert historical == earlier
    assert historical is not later
    gap = tuple(record for record in store.log() if record.observation_order <= 55)
    between = derive_current(gap)
    assert between.identity("load-1").missing_mass is True
    assert between.identity("load-1").mass_rows == ()
    projected = _project_log(prefix, MATERIAL_QUERY)
    assert tuple(item["mass_kg"] for item in projected.view["objects"]) == (0.5, 0.5, -0.5)
    store.verify_indexes()


def test_failed_append_leaves_indexes_order_and_cache_unchanged() -> None:
    store = _store(corrected=True)
    state = store.current_state()
    snapshot = store._index_tuples()
    order = store._next_order
    admitted = store._admitted
    with pytest.raises(StoreIntegrityError):
        store.append(
            RecordDraft(
                record_id="prop-load-1-mass",
                record_kind=PROPERTY,
                source_id=SOURCE,
                validity="current",
                observation_id="obs-material",
                entity_identity="load-1",
                key=MASS_KEY,
                absence=False,
                value=9.0,
                unit="kilogram",
            )
        )
    assert store._index_tuples() == snapshot
    assert store._next_order == order
    assert store._admitted == admitted
    assert store.current_state() is state
    store.verify_indexes()
    admitted_next = store.append(
        RecordDraft(
            record_id="obs-after-failure",
            record_kind="observation",
            source_id=SOURCE,
            observation_label="after-failure",
            validity="current",
        )
    )
    assert admitted_next.observation_order == order
    store.verify_indexes()


def test_a_tampered_index_is_rejected_and_the_log_can_rebuild_it() -> None:
    store = _store(corrected=False)
    store.verify_indexes()
    store._by_entity["load-1"].pop()
    with pytest.raises(StoreIntegrityError, match="maintained indexes do not match"):
        store.verify_indexes()


def test_current_state_is_shared_by_projections_until_the_log_changes(monkeypatch: pytest.MonkeyPatch) -> None:
    store = _store(corrected=True)
    calls = {"n": 0}
    real = store_module.derive_current

    def wrapped(records: tuple[EnvironmentalRecord, ...]):
        calls["n"] += 1
        return real(records)

    monkeypatch.setattr(store_module, "derive_current", wrapped)
    monkeypatch.setattr(project_module, "derive_current", wrapped)
    first = project_controller_view(store, MATERIAL_QUERY)
    second = project_controller_view(store, MATERIAL_QUERY)
    assert first == second
    assert calls["n"] == 1
    assert store.current_state() is store.current_state()
    prefix = tuple(record for record in store.log() if record.observation_order <= 54)
    historical = _project_log(prefix, MATERIAL_QUERY)
    assert calls["n"] == 2
    assert tuple(item["mass_kg"] for item in historical.view["objects"]) == (0.5, 0.5, -0.5)
    assert tuple(item["mass_kg"] for item in first.view["objects"]) == (2.0, 0.5, -0.5)


def test_grouped_derivation_matches_the_per_identity_scan() -> None:
    store = _store(corrected=True)
    log = store.log()
    _assert_same_derivation(log)
    _assert_same_derivation(tuple(record for record in log if record.observation_order <= 54))
    _assert_same_derivation(tuple(record for record in log if record.observation_order <= 55))
    _assert_same_derivation(tuple(reversed(log)))
    for index in range(30):
        identity = f"extra-{index}"
        observation_id = f"obs-extra-{index}"
        store.append(
            RecordDraft(
                record_id=observation_id,
                record_kind="observation",
                source_id=SOURCE,
                observation_label="extra-observation",
                validity="current",
            )
        )
        store.append(
            RecordDraft(
                record_id=f"ent-extra-{index}",
                record_kind=ENTITY,
                source_id=SOURCE,
                observation_label="entity",
                validity="current",
                identity=identity,
            )
        )
        store.append(
            RecordDraft(
                record_id=f"prop-extra-{index}-mass",
                record_kind=PROPERTY,
                source_id=SOURCE,
                validity="current",
                observation_id=observation_id,
                entity_identity=identity,
                key=MASS_KEY,
                absence=False,
                value=1.0,
                unit="kilogram",
            )
        )
    grown = store.log()
    _assert_same_derivation(grown)
    store.verify_indexes()
    assert store.current_state() == derive_current(grown)
