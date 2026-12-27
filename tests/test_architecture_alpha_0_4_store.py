"""Record-integrity tests for the Alpha 0.4 environmental store.

The comparisons here are about admitted records and derived current state.
They are not controller inputs, and they do not name an expected procedure
output. Projection is not part of this module.
"""

from __future__ import annotations

import ast
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from architecture_alpha_0_4.store import (
    ENTITY,
    IN_BATCH_KEY,
    MASS_KEY,
    OBSERVATION,
    PROPERTY,
    RELATIONSHIP,
    REQUIREMENT,
    EnvironmentalRecord,
    EnvironmentStore,
    RecordDraft,
    StoreIntegrityError,
    derive_current,
)

SOURCE = "source-fixture"
COUNT_ID = "threshold:count:gt:0"
SUM_ID = "threshold:sum:gt:0"
INVENTORY_MASSES = (1.5, -0.5, 0.0, 0.5, 0.5, -2.5, -0.1)
MATERIAL_MASSES = (0.5, 0.5, -0.5)
PACKAGE = Path(__file__).resolve().parents[1] / "prototypes" / "architecture_alpha_0_4"


def _observation(
    record_id: str,
    label: str | None,
    supersedes: tuple[str, ...] = (),
) -> RecordDraft:
    return RecordDraft(
        record_id=record_id,
        record_kind=OBSERVATION,
        source_id=SOURCE,
        observation_label=label,
        validity="current",
        supersedes=supersedes,
    )


def _entity(record_id: str, identity: str) -> RecordDraft:
    return RecordDraft(
        record_id=record_id,
        record_kind=ENTITY,
        source_id=SOURCE,
        observation_label="entity",
        validity="current",
        identity=identity,
    )


def _in_batch(record_id: str, observation_id: str, identity: str, value: bool) -> RecordDraft:
    return RecordDraft(
        record_id=record_id,
        record_kind=PROPERTY,
        source_id=SOURCE,
        validity="current",
        observation_id=observation_id,
        entity_identity=identity,
        key=IN_BATCH_KEY,
        absence=False,
        value=value,
    )


def _mass(
    record_id: str,
    observation_id: str,
    identity: str,
    value: float,
    *,
    unit: str = "kilogram",
    supersedes: tuple[str, ...] = (),
    validity: str = "current",
) -> RecordDraft:
    return RecordDraft(
        record_id=record_id,
        record_kind=PROPERTY,
        source_id=SOURCE,
        validity=validity,
        supersedes=supersedes,
        observation_id=observation_id,
        entity_identity=identity,
        key=MASS_KEY,
        absence=False,
        value=value,
        unit=unit,
    )


def _absence(record_id: str, observation_id: str, identity: str) -> RecordDraft:
    return RecordDraft(
        record_id=record_id,
        record_kind=PROPERTY,
        source_id=SOURCE,
        validity="current",
        observation_id=observation_id,
        entity_identity=identity,
        key=MASS_KEY,
        absence=True,
    )


def _requirement(
    record_id: str,
    observation_id: str,
    quantity: str,
    unit: str,
    transition: str,
    validity: str,
) -> RecordDraft:
    return RecordDraft(
        record_id=record_id,
        record_kind=REQUIREMENT,
        source_id=SOURCE,
        validity=validity,
        observation_id=observation_id,
        quantity=quantity,
        unit=unit,
        transition=transition,
    )


def _strings(record: EnvironmentalRecord) -> tuple[str, ...]:
    values: list[object] = [
        record.record_id,
        record.record_kind,
        record.source_id,
        record.validity,
        record.observation_label,
        record.unit,
        record.identity,
        record.observation_id,
        record.entity_identity,
        record.key,
        record.quantity,
        record.transition,
        record.relationship_type,
        *record.supersedes,
        *record.endpoints,
        *record.support_ids,
    ]
    return tuple(item for item in values if isinstance(item, str))


def _append_initial(store: EnvironmentStore) -> None:
    observations = (
        ("obs-inventory", "inventory-masses"),
        ("obs-material", "material-masses"),
        ("obs-gap", "missing-mass"),
        ("obs-requirements", "requirement-statements"),
        ("obs-occupancy", "inventory-occupancy"),
        ("obs-unknown", "unknown-requirement"),
        ("obs-dup", "duplicate-identity"),
    )
    for record_id, label in observations:
        store.append(_observation(record_id, label))
    entities = (
        ("ent-bin-1", "bin-1"),
        ("ent-bin-2", "bin-2"),
        ("ent-bin-3", "bin-3"),
        ("ent-bin-4", "bin-4"),
        ("ent-bin-5", "bin-5"),
        ("ent-bin-6", "bin-6"),
        ("ent-bin-7", "bin-7"),
        ("ent-bin-held", "bin-held"),
        ("ent-load-1", "load-1"),
        ("ent-load-2", "load-2"),
        ("ent-load-3", "load-3"),
        ("ent-gap-1", "gap-1"),
        ("ent-dup-a", "dup-1"),
        ("ent-dup-b", "dup-1"),
    )
    for record_id, identity in entities:
        store.append(_entity(record_id, identity))
    bins = tuple(f"bin-{index}" for index in range(1, 8))
    for identity, mass in zip(bins, INVENTORY_MASSES, strict=True):
        store.append(_in_batch(f"prop-{identity}-in-batch", "obs-inventory", identity, True))
        store.append(_mass(f"prop-{identity}-mass", "obs-inventory", identity, mass))
    store.append(_in_batch("prop-bin-held-in-batch", "obs-inventory", "bin-held", False))
    store.append(_mass("prop-bin-held-mass", "obs-inventory", "bin-held", 4.0))
    for identity, mass in zip(("load-1", "load-2", "load-3"), MATERIAL_MASSES, strict=True):
        store.append(_in_batch(f"prop-{identity}-in-batch", "obs-material", identity, True))
        store.append(_mass(f"prop-{identity}-mass", "obs-material", identity, mass))
    store.append(_in_batch("prop-gap-1-in-batch", "obs-gap", "gap-1", True))
    store.append(_absence("prop-gap-1-mass", "obs-gap", "gap-1"))
    store.append(_in_batch("prop-dup-a-in-batch", "obs-dup", "dup-1", True))
    store.append(_mass("prop-dup-a-mass", "obs-dup", "dup-1", 1.0))
    store.append(_in_batch("prop-dup-b-in-batch", "obs-dup", "dup-1", True))
    store.append(_mass("prop-dup-b-mass", "obs-dup", "dup-1", 3.0))
    store.append(_requirement("req-inventory", "obs-requirements", "storage_position", "position", "one_position_each", "current"))
    store.append(_requirement("req-material", "obs-requirements", "material_load", "kilogram", "add_mass_each", "current"))
    store.append(
        _requirement("req-material-stale", "obs-requirements", "material_load", "kilogram", "add_mass_each", "not_current")
    )
    store.append(_requirement("req-unknown", "obs-unknown", "material_load", "position", "add_mass_each", "current"))
    store.append(
        RecordDraft(
            record_id="rel-inventory-occupancy",
            record_kind=RELATIONSHIP,
            source_id=SOURCE,
            validity="current",
            observation_id="obs-occupancy",
            relationship_type="occupant_of_one_storage_position",
            endpoints=("bin-1", "bin-2", "bin-3", "bin-4", "bin-5", "bin-6", "bin-7", "req-inventory"),
            support_ids=("obs-inventory",),
        )
    )


def _append_correction(store: EnvironmentStore) -> None:
    store.append(_observation("obs-load-1-correction", "load-1-mass-correction", ("prop-load-1-mass",)))
    store.append(
        _mass(
            "prop-load-1-mass-next",
            "obs-load-1-correction",
            "load-1",
            2.0,
            supersedes=("prop-load-1-mass",),
        )
    )


def _reject_leaves_log(store: EnvironmentStore, draft: RecordDraft) -> None:
    before = store.log()
    with pytest.raises(StoreIntegrityError):
        store.append(draft)
    assert store.log() == before


def test_entity_identity_is_stable_and_distinct_from_the_record_id() -> None:
    store = EnvironmentStore()
    store.append(_observation("obs-1", "entities"))
    admitted = store.append(_entity("ent-bin-1", "bin-1"))
    assert admitted.identity == "bin-1"
    assert admitted.record_id == "ent-bin-1"
    assert admitted.observation_order == 2
    assert store.get("ent-bin-1") is admitted
    assert store.get("ent-bin-1").identity == "bin-1"


def test_mass_units_and_types_stay_as_admitted() -> None:
    store = EnvironmentStore()
    store.append(_observation("obs-1", "masses"))
    store.append(_entity("ent-load-1", "load-1"))
    measured = store.append(_mass("prop-1", "obs-1", "load-1", -0.1))
    zero = store.append(_mass("prop-0", "obs-1", "load-1", 0.0))
    other = store.append(_mass("prop-g", "obs-1", "load-1", 2.0, unit="gram"))
    assert measured.value == -0.1
    assert measured.unit == "kilogram"
    assert type(measured.value) is float
    assert zero.value == 0.0
    assert zero.unit == "kilogram"
    assert other.value == 2.0
    assert other.unit == "gram"
    state = derive_current(store.log())
    assert state.identity("load-1") is not None
    assert state.identity("load-1").mass_payloads == (
        (False, -0.1, "kilogram"),
        (False, 0.0, "kilogram"),
        (False, 2.0, "gram"),
    )


def test_malformed_measurements_are_rejected() -> None:
    store = EnvironmentStore()
    store.append(_observation("obs-1", "masses"))
    store.append(_entity("ent-a", "item-a"))
    _reject_leaves_log(
        store,
        RecordDraft(
            record_id="prop-bool",
            record_kind=PROPERTY,
            source_id=SOURCE,
            validity="current",
            observation_id="obs-1",
            entity_identity="item-a",
            key=MASS_KEY,
            absence=False,
            value=True,
            unit="kilogram",
        ),
    )
    _reject_leaves_log(store, _mass("prop-int", "obs-1", "item-a", 1))  # type: ignore[arg-type]
    _reject_leaves_log(
        store,
        RecordDraft(
            record_id="prop-nan",
            record_kind=PROPERTY,
            source_id=SOURCE,
            validity="current",
            observation_id="obs-1",
            entity_identity="item-a",
            key=MASS_KEY,
            absence=False,
            value=float("nan"),
            unit="kilogram",
        ),
    )
    _reject_leaves_log(
        store,
        RecordDraft(
            record_id="prop-absent-value",
            record_kind=PROPERTY,
            source_id=SOURCE,
            validity="current",
            observation_id="obs-1",
            entity_identity="item-a",
            key=MASS_KEY,
            absence=True,
            value=0.0,
            unit="kilogram",
        ),
    )
    assert [record.record_id for record in store.log()] == ["obs-1", "ent-a"]


def test_duplicate_and_empty_record_ids_are_rejected() -> None:
    store = EnvironmentStore()
    first = store.append(_observation("obs-1", "first"))
    _reject_leaves_log(store, _observation("obs-1", "again"))
    _reject_leaves_log(store, _observation("", "empty"))
    second = store.append(_observation("obs-2", "second"))
    assert first.observation_order == 1
    assert second.observation_order == 2
    with pytest.raises(StoreIntegrityError):
        store.get("missing")


def test_procedure_identifier_strings_are_rejected() -> None:
    store = EnvironmentStore()
    store.append(_observation("obs-1", "clean"))
    drafts = (
        _observation("obs-bad", f"see {COUNT_ID}"),
        _observation("obs-fold", SUM_ID.swapcase()),
        _entity("ent-bad", COUNT_ID),
        RecordDraft(
            record_id="req-bad",
            record_kind=REQUIREMENT,
            source_id=SOURCE,
            validity="current",
            observation_id="obs-1",
            quantity=f"before {SUM_ID} after",
            unit="kilogram",
            transition="add_mass_each",
        ),
        RecordDraft(
            record_id="rel-bad",
            record_kind=RELATIONSHIP,
            source_id=SOURCE,
            validity="current",
            observation_id="obs-1",
            relationship_type=COUNT_ID,
            endpoints=("bin-1",),
            support_ids=("obs-1",),
        ),
    )
    for draft in drafts:
        _reject_leaves_log(store, draft)
    assert [record.record_id for record in store.log()] == ["obs-1"]


def test_invalid_references_and_self_supersession_are_rejected() -> None:
    store = EnvironmentStore()
    store.append(_observation("obs-1", "refs"))
    store.append(_entity("ent-bin-1", "bin-1"))
    _reject_leaves_log(store, _observation("obs-self", "self", ("obs-self",)))
    _reject_leaves_log(store, _observation("obs-missing", "missing", ("obs-absent",)))
    _reject_leaves_log(store, _mass("prop-early", "obs-1", "load-1", 0.5))
    _reject_leaves_log(store, _mass("prop-cite", "ent-bin-1", "bin-1", 0.5))
    store.append(_requirement("req-inventory", "obs-1", "storage_position", "position", "one_position_each", "current"))
    _reject_leaves_log(
        store,
        RecordDraft(
            record_id="rel-support",
            record_kind=RELATIONSHIP,
            source_id=SOURCE,
            validity="current",
            observation_id="obs-1",
            relationship_type="occupant_of_one_storage_position",
            endpoints=("bin-1",),
            support_ids=("obs-missing",),
        ),
    )
    _reject_leaves_log(
        store,
        RecordDraft(
            record_id="rel-record-id",
            record_kind=RELATIONSHIP,
            source_id=SOURCE,
            validity="current",
            observation_id="obs-1",
            relationship_type="occupant_of_one_storage_position",
            endpoints=("ent-bin-1",),
            support_ids=("obs-1",),
        ),
    )
    admitted = store.append(
        RecordDraft(
            record_id="rel-ok",
            record_kind=RELATIONSHIP,
            source_id=SOURCE,
            validity="current",
            observation_id="obs-1",
            relationship_type="occupant_of_one_storage_position",
            endpoints=("bin-1", "req-inventory"),
            support_ids=("obs-1",),
        )
    )
    assert admitted.endpoints == ("bin-1", "req-inventory")
    assert store.get("obs-1").observation_order == 1


def test_records_are_immutable_and_the_log_has_no_update_path() -> None:
    store = EnvironmentStore()
    record = store.append(_observation("obs-1", "held"))
    with pytest.raises(FrozenInstanceError):
        record.validity = "not_current"  # type: ignore[misc]
    assert not hasattr(store, "update")
    assert not hasattr(store, "delete")
    listed = store.log()
    assert isinstance(listed, tuple)
    assert store.get("obs-1") is record
    assert store.get("obs-1").validity == "current"


def test_failed_append_does_not_advance_observation_order() -> None:
    store = EnvironmentStore()
    store.append(_observation("obs-1", "first"))
    _reject_leaves_log(store, _observation("obs-1", "duplicate"))
    second = store.append(_observation("obs-2", "second"))
    assert second.observation_order == 2
    assert [record.observation_order for record in store.log()] == [1, 2]


def test_missing_conflicting_and_stale_records_stay_distinguishable() -> None:
    store = EnvironmentStore()
    _append_initial(store)
    state = derive_current(store.log())
    gap = state.identity("gap-1")
    duplicate = state.identity("dup-1")
    assert gap is not None and duplicate is not None
    assert gap.missing_mass is True
    assert gap.contradictory is False
    assert gap.mass_rows[0].value is None
    assert gap.mass_rows[0].unit is None
    assert gap.mass_rows[0].absence is True
    assert duplicate.contradictory is True
    assert len(duplicate.entity_records) == 2
    assert duplicate.mass_payloads == ((False, 1.0, "kilogram"), (False, 3.0, "kilogram"))
    assert duplicate.in_batch_values == (True,)
    stale = store.get("req-material-stale")
    assert stale in state.current_records
    assert stale.validity == "not_current"
    assert state.is_stale(stale) is True
    assert state.is_stale(store.get("req-material")) is False


def test_identical_mass_rows_do_not_add_a_second_current_value() -> None:
    store = EnvironmentStore()
    store.append(_observation("obs-1", "copies"))
    store.append(_entity("ent-a", "item-a"))
    store.append(_mass("prop-a", "obs-1", "item-a", 0.5))
    store.append(_mass("prop-b", "obs-1", "item-a", 0.5))
    state = derive_current(store.log())
    current = state.identity("item-a")
    assert current is not None
    assert len(current.mass_rows) == 2
    assert current.mass_payloads == ((False, 0.5, "kilogram"),)
    assert current.contradictory is False


def test_specified_log_preserves_identity_units_and_the_relationship() -> None:
    store = EnvironmentStore()
    _append_initial(store)
    log = store.log()
    assert len(log) == 54
    assert [record.observation_order for record in log] == list(range(1, 55))
    assert log[0].record_id == "obs-inventory"
    assert log[38].record_id == "prop-load-1-mass"
    assert log[53].record_id == "rel-inventory-occupancy"
    identities = [record.identity for record in log if record.record_kind == ENTITY]
    assert identities == [
        "bin-1",
        "bin-2",
        "bin-3",
        "bin-4",
        "bin-5",
        "bin-6",
        "bin-7",
        "bin-held",
        "load-1",
        "load-2",
        "load-3",
        "gap-1",
        "dup-1",
        "dup-1",
    ]
    masses = {
        record.record_id: record.value
        for record in log
        if record.key == MASS_KEY and record.absence is False
    }
    for identity, mass in zip((f"bin-{index}" for index in range(1, 8)), INVENTORY_MASSES, strict=True):
        assert masses[f"prop-{identity}-mass"] == mass
    assert masses["prop-bin-3-mass"] == 0.0
    assert masses["prop-bin-7-mass"] == -0.1
    assert masses["prop-bin-held-mass"] == 4.0
    assert [masses[f"prop-{identity}-mass"] for identity in ("load-1", "load-2", "load-3")] == [0.5, 0.5, -0.5]
    for record in log:
        if record.key == MASS_KEY and record.absence is False:
            assert record.unit == "kilogram"
            assert type(record.value) is float
    relationship = store.get("rel-inventory-occupancy")
    assert relationship.relationship_type == "occupant_of_one_storage_position"
    assert relationship.endpoints == ("bin-1", "bin-2", "bin-3", "bin-4", "bin-5", "bin-6", "bin-7", "req-inventory")
    assert relationship.support_ids == ("obs-inventory",)
    assert relationship.relationship_type != "count"
    requirements = [record for record in log if record.record_kind == REQUIREMENT]
    assert [(record.record_id, record.quantity, record.unit, record.transition) for record in requirements] == [
        ("req-inventory", "storage_position", "position", "one_position_each"),
        ("req-material", "material_load", "kilogram", "add_mass_each"),
        ("req-material-stale", "material_load", "kilogram", "add_mass_each"),
        ("req-unknown", "material_load", "position", "add_mass_each"),
    ]
    for record in log:
        for text in _strings(record):
            assert COUNT_ID.casefold() not in text.casefold()
            assert SUM_ID.casefold() not in text.casefold()


def test_material_correction_keeps_the_original_record_addressable() -> None:
    store = EnvironmentStore()
    _append_initial(store)
    original = store.get("prop-load-1-mass")
    material = store.get("obs-material")
    orders = {record.record_id: record.observation_order for record in store.log()}
    before = derive_current(store.log())
    assert before.identity("load-1") is not None
    assert before.identity("load-1").mass_payloads == ((False, 0.5, "kilogram"),)
    _append_correction(store)
    assert store.get("prop-load-1-mass") is original
    assert original.value == 0.5
    assert original.unit == "kilogram"
    assert original.validity == "current"
    assert original.observation_order == 39
    assert store.get("obs-material") is material
    assert len(store.log()) == 56
    correction = store.get("obs-load-1-correction")
    revised = store.get("prop-load-1-mass-next")
    assert correction.observation_order == 55
    assert correction.supersedes == ("prop-load-1-mass",)
    assert correction.observation_label == "load-1-mass-correction"
    assert revised.observation_order == 56
    assert revised.value == 2.0
    assert revised.unit == "kilogram"
    assert revised.supersedes == ("prop-load-1-mass",)
    assert revised.observation_id == "obs-load-1-correction"
    after = derive_current(store.log())
    assert after.identity("load-1") is not None
    assert after.identity("load-1").mass_payloads == ((False, 2.0, "kilogram"),)
    assert [row.record_id for row in after.identity("load-1").mass_rows] == ["prop-load-1-mass-next"]
    assert after.identity("load-2").mass_payloads == ((False, 0.5, "kilogram"),)
    assert after.identity("load-3").mass_payloads == ((False, -0.5, "kilogram"),)
    assert "prop-load-1-mass" in after.superseded_ids
    assert after.is_stale(original) is True
    assert original.validity == "current"
    for record_id, order in orders.items():
        assert store.get(record_id).observation_order == order
    assert [record.record_id for record in store.log()].index("prop-load-1-mass") == 38


def test_historical_prefix_reconstructs_the_earlier_state() -> None:
    store = EnvironmentStore()
    _append_initial(store)
    _append_correction(store)
    full = store.log()
    prefix = tuple(record for record in full if record.observation_order <= 54)
    earlier = derive_current(prefix)
    later = derive_current(full)
    assert earlier.identity("load-1").mass_payloads == ((False, 0.5, "kilogram"),)
    assert later.identity("load-1").mass_payloads == ((False, 2.0, "kilogram"),)
    assert store.get("prop-load-1-mass").value == 0.5
    assert len(full) == 56
    again = derive_current(full)
    assert again.identity("load-1") == later.identity("load-1")
    assert store.log() == full


def test_the_same_drafts_receive_the_same_orders() -> None:
    first = EnvironmentStore()
    second = EnvironmentStore()
    _append_initial(first)
    _append_correction(first)
    _append_initial(second)
    _append_correction(second)
    assert first.log() == second.log()
    assert [record.observation_order for record in first.log()] == list(range(1, 57))


def test_supersession_chains_keep_every_record() -> None:
    store = EnvironmentStore()
    store.append(_observation("obs-1", "chain"))
    store.append(_entity("ent-a", "item-a"))
    store.append(_mass("prop-a", "obs-1", "item-a", 1.0))
    store.append(_mass("prop-b", "obs-1", "item-a", 2.0, supersedes=("prop-a",)))
    store.append(_mass("prop-c", "obs-1", "item-a", 3.0, supersedes=("prop-b",)))
    state = derive_current(store.log())
    assert state.identity("item-a").mass_payloads == ((False, 3.0, "kilogram"),)
    assert store.get("prop-a").value == 1.0
    assert store.get("prop-b").value == 2.0
    assert state.superseded_ids == ("prop-a", "prop-b")


def test_package_does_not_import_the_controller_or_open_storage() -> None:
    banned_names = {
        "prescribe",
        "CognitiveRuntime",
        "open",
        "sqlite3",
        "execute_retained",
        "environmental_view",
    }
    direct_controller = {
        "architecture_alpha.operation_selection",
        "architecture_alpha_0_3.fixture",
        "architecture_alpha_0_3.execute",
    }
    python_files = sorted(PACKAGE.glob("*.py"))
    # fixture.py is the integration boundary. The store and projection
    # modules still do not import the controller, and store.py is unchanged.
    assert {path.name for path in python_files} == {"__init__.py", "fixture.py", "project.py", "store.py"}
    for path in python_files:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        text = path.read_text(encoding="utf-8")
        assert "sqlite" not in text.casefold()
        assert "CognitiveRuntime" not in text
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
                names: list[str] = []
            elif isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
                names = [alias.name for alias in node.names]
            else:
                continue
            assert banned_names.isdisjoint(names)
            for module in modules:
                root = module.split(".", 1)[0]
                if path.name == "fixture.py":
                    assert root not in {"aia_research", "sqlite3"}
                    assert module not in direct_controller
                else:
                    assert root not in {
                        "architecture_alpha",
                        "architecture_alpha_0_3",
                        "aia_research",
                        "sqlite3",
                    }
    assert not hasattr(EnvironmentStore, "project_controller_view")
