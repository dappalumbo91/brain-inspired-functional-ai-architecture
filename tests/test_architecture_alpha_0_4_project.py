"""Projection tests for the Alpha 0.4 environmental store.

These checks compare a projected controller view and its trace with the
schema in the environmental-store specification. They call the auditor on
the view only. They do not call the selector, planner, executor, or
invalidation functions, and they do not record an expected procedure output.
"""

from __future__ import annotations

import ast
import dataclasses
import importlib.util
import inspect
from pathlib import Path

import pytest

from architecture_alpha_0_3.audit import VIEW_FORBIDDEN, audit_controller_view, normalize_field_name
from architecture_alpha_0_4 import (
    IN_BATCH_KEY,
    MASS_KEY,
    REQUIREMENT,
    RELATIONSHIP,
    EnvironmentStore,
    FieldSource,
    ProjectionError,
    ProjectionQuery,
    RecordDraft,
    derive_current,
    project_controller_view,
)
from architecture_alpha_0_4.project import STATEMENT, _project_log

_STORE_TEST = Path(__file__).with_name("test_architecture_alpha_0_4_store.py")
_SPEC = importlib.util.spec_from_file_location("alpha04_store_builders", _STORE_TEST)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError("store builders are unavailable")
_BUILDERS = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_BUILDERS)

_append_initial = _BUILDERS._append_initial
_append_correction = _BUILDERS._append_correction
_entity = _BUILDERS._entity
_in_batch = _BUILDERS._in_batch
_mass = _BUILDERS._mass
_observation = _BUILDERS._observation
_requirement = _BUILDERS._requirement
SOURCE = _BUILDERS.SOURCE

BINS = tuple(f"bin-{index}" for index in range(1, 8)) + ("bin-held",)
LOADS = ("load-1", "load-2", "load-3")
INVENTORY_MASSES = (1.5, -0.5, 0.0, 0.5, 0.5, -2.5, -0.1, 4.0)
MATERIAL_BEFORE = (0.5, 0.5, -0.5)
MATERIAL_AFTER = (2.0, 0.5, -0.5)
INVENTORY_TRIPLE = ("storage_position", "position", "one_position_each")
MATERIAL_TRIPLE = ("material_load", "kilogram", "add_mass_each")
UNKNOWN_TRIPLE = ("material_load", "position", "add_mass_each")
PROCEDURE_NAMES = ("threshold:count:gt:0", "threshold:sum:gt:0")
FORBIDDEN_NORM = {normalize_field_name(name) for name in VIEW_FORBIDDEN}
TRACE_NEEDLES = PROCEDURE_NAMES + (
    "kilogram",
    "position",
    "storage_position",
    "material_load",
    "one_position_each",
    "add_mass_each",
    "request",
    "current",
    "not_current",
    "scorer",
    "completed_task",
    "0.5",
    "2.0",
    "1.5",
    "4.0",
    "-0.1",
    "-0.5",
    "-2.5",
)

Q_INVENTORY = ProjectionQuery(BINS, ("req-inventory",))
Q_MATERIAL = ProjectionQuery(LOADS, ("req-material",))
Q_MISSING = ProjectionQuery(("gap-1",), ("req-material",))
Q_BOTH = ProjectionQuery(LOADS, ("req-inventory", "req-material"))
Q_STALE = ProjectionQuery(LOADS, ("req-material-stale",))
Q_UNKNOWN = ProjectionQuery(LOADS, ("req-unknown",))
Q_MIXED = ProjectionQuery(LOADS, ("req-material", "req-unknown"))
Q_DUP = ProjectionQuery(("dup-1",), ("req-material",))
FIXTURE_QUERIES = (
    Q_INVENTORY,
    Q_MATERIAL,
    Q_MISSING,
    Q_BOTH,
    Q_STALE,
    Q_UNKNOWN,
    Q_MIXED,
    Q_DUP,
)


def _initial() -> EnvironmentStore:
    store = EnvironmentStore()
    _append_initial(store)
    return store


def _corrected() -> EnvironmentStore:
    store = _initial()
    _append_correction(store)
    return store


def _masses(view: dict) -> tuple:
    return tuple(obj["mass_kg"] for obj in view["objects"])


def _identities(view: dict) -> tuple[str, ...]:
    return tuple(obj["identity"] for obj in view["objects"])


def _triples(view: dict) -> tuple[tuple[str, str, str], ...]:
    return tuple(
        (item["quantity"], item["unit"], item["transition"])
        for item in view["downstream"]["balances"]
    )


def _field(result, path: str) -> tuple[str, ...]:
    matches = [field.record_ids for field in result.trace.fields if field.path == path]
    assert matches == [matches[0]]
    return matches[0]


def _expected_paths(view: dict) -> list[str]:
    paths = [
        f"objects[{index}].{name}"
        for index in range(len(view["objects"]))
        for name in ("identity", "mass_kg", "in_batch", "epoch")
    ]
    if "downstream" in view:
        paths.append("downstream.epoch")
        for index in range(len(view["downstream"]["balances"])):
            for name in ("quantity", "unit", "transition"):
                paths.append(f"downstream.balances[{index}].{name}")
    return paths


def _strings(value: object):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _strings(key)
            yield from _strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _strings(item)


def _keys(value: object):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from _keys(item)
    elif isinstance(value, list):
        for item in value:
            yield from _keys(item)


def _assert_log_unchanged(store: EnvironmentStore, before: tuple) -> None:
    after = store.log()
    assert after == before
    assert all(left is right for left, right in zip(after, before, strict=True))


def _assert_projected(store: EnvironmentStore, result) -> None:
    audit_controller_view(result.view)
    view = result.view
    keys = ["objects"]
    if "downstream" in view:
        keys.append("downstream")
    if "statement" in view:
        keys.append("statement")
    assert list(view) == keys
    assert isinstance(view["objects"], list) and view["objects"]
    for obj in view["objects"]:
        assert list(obj) == ["identity", "mass_kg", "in_batch", "epoch"]
        assert isinstance(obj["identity"], str)
        assert obj["mass_kg"] is None or type(obj["mass_kg"]) is float
        assert type(obj["in_batch"]) is bool
        assert isinstance(obj["epoch"], str)
    if "statement" in view:
        assert view["statement"] == STATEMENT
        assert "request" in view["statement"]
        assert "request" not in view
    if "downstream" in view:
        assert list(view["downstream"]) == ["epoch", "balances"]
        assert isinstance(view["downstream"]["epoch"], str)
        assert isinstance(view["downstream"]["balances"], list) and view["downstream"]["balances"]
        for balance in view["downstream"]["balances"]:
            assert list(balance) == ["quantity", "unit", "transition"]
    for text in _strings(view):
        folded = text.casefold()
        for name in PROCEDURE_NAMES:
            assert name not in folded
    for key in _keys(view):
        assert normalize_field_name(str(key)) not in FORBIDDEN_NORM
    assert [field.name for field in dataclasses.fields(result)] == ["view", "trace"]
    assert [field.name for field in dataclasses.fields(result.trace)] == ["fields"]
    assert [field.path for field in result.trace.fields] == _expected_paths(view)
    assert "statement" not in [field.path for field in result.trace.fields]
    log_ids = {record.record_id for record in store.log()}
    current_ids = {record.record_id for record in derive_current(store.log()).current_records}
    requirement_ids: list[str] = []
    for field in result.trace.fields:
        assert [item.name for item in dataclasses.fields(field)] == ["path", "record_ids"]
        assert type(field.record_ids) is tuple
        blob = "\n".join((field.path, *field.record_ids)).casefold()
        for needle in TRACE_NEEDLES:
            assert needle.casefold() not in blob
        for record_id in field.record_ids:
            assert record_id in log_ids
        if field.path.startswith("objects["):
            orders = [store.get(record_id).observation_order for record_id in field.record_ids]
            assert orders == sorted(orders)
    for index, obj in enumerate(view["objects"]):
        identity_ids = _field(result, f"objects[{index}].identity")
        assert len(identity_ids) == 1
        entity = store.get(identity_ids[0])
        assert entity.identity == obj["identity"]
        assert entity.record_id != obj["identity"]
        assert entity.record_id in current_ids
        mass_ids = _field(result, f"objects[{index}].mass_kg")
        assert _field(result, f"objects[{index}].epoch") == mass_ids
        if not mass_ids:
            assert obj["mass_kg"] is None
            assert obj["epoch"] == "current"
        else:
            rows = tuple(store.get(record_id) for record_id in mass_ids)
            assert all(row.key == MASS_KEY and row.record_id in current_ids for row in rows)
            payload = (rows[0].absence, rows[0].value, rows[0].unit)
            assert all((row.absence, row.value, row.unit) == payload for row in rows)
            assert obj["epoch"] == rows[0].validity
            if rows[0].absence is True or rows[0].unit != "kilogram" or type(rows[0].value) is not float:
                assert obj["mass_kg"] is None
            else:
                assert obj["mass_kg"] == rows[0].value
        batch_ids = _field(result, f"objects[{index}].in_batch")
        assert batch_ids
        batch_rows = tuple(store.get(record_id) for record_id in batch_ids)
        assert all(
            row.key == IN_BATCH_KEY and row.value is obj["in_batch"] and row.record_id in current_ids
            for row in batch_rows
        )
    if "downstream" in view:
        for index, balance in enumerate(view["downstream"]["balances"]):
            sources = _field(result, f"downstream.balances[{index}].quantity")
            assert sources == _field(result, f"downstream.balances[{index}].unit")
            assert sources == _field(result, f"downstream.balances[{index}].transition")
            requirement = store.get(sources[0])
            assert requirement.record_kind == REQUIREMENT
            assert balance["quantity"] == requirement.quantity
            assert balance["unit"] == requirement.unit
            assert balance["transition"] == requirement.transition
            requirement_ids.append(requirement.record_id)
            extras = tuple(store.get(record_id) for record_id in sources[1:])
            extra_orders = [record.observation_order for record in extras]
            assert extra_orders == sorted(extra_orders)
            for extra in extras:
                assert extra.record_kind == RELATIONSHIP
                assert extra.record_id in current_ids
                assert extra.relationship_type == "occupant_of_one_storage_position"
                assert requirement.record_id == "req-inventory"
                assert "req-inventory" in extra.endpoints
            if requirement.record_id != "req-inventory":
                assert sources == (requirement.record_id,)
        assert _field(result, "downstream.epoch") == tuple(requirement_ids)


def test_repeated_projection_matches_for_the_same_records() -> None:
    assert tuple(inspect.signature(project_controller_view).parameters) == ("store", "query")
    assert _BUILDERS.INVENTORY_MASSES + (4.0,) == INVENTORY_MASSES
    assert _BUILDERS.MATERIAL_MASSES == MATERIAL_BEFORE
    first = _corrected()
    second = _corrected()
    before = first.log()
    left = project_controller_view(first, Q_MATERIAL)
    right = project_controller_view(second, Q_MATERIAL)
    again = project_controller_view(first, Q_MATERIAL)
    assert left == right == again
    assert left.view == right.view
    assert left.trace == right.trace
    assert left.view is not again.view
    assert left.view["objects"] is not again.view["objects"]
    assert left.view["objects"][0] is not again.view["objects"][0]
    _assert_log_unchanged(first, before)
    _assert_projected(first, left)
    for query in FIXTURE_QUERIES:
        assert project_controller_view(first, query) == project_controller_view(second, query)


def test_inventory_view_keeps_entities_units_and_the_occupancy_citation() -> None:
    store = _initial()
    result = project_controller_view(store, Q_INVENTORY)
    _assert_projected(store, result)
    view = result.view
    assert _identities(view) == BINS
    assert _masses(view) == INVENTORY_MASSES
    assert type(view["objects"][2]["mass_kg"]) is float
    assert view["objects"][2]["mass_kg"] == 0.0
    assert view["objects"][6]["mass_kg"] == store.get("prop-bin-7-mass").value == -0.1
    assert view["objects"][7]["mass_kg"] == 4.0
    assert view["objects"][7]["in_batch"] is False
    assert all(obj["in_batch"] is True and obj["epoch"] == "current" for obj in view["objects"][:7])
    assert view["downstream"]["epoch"] == "current"
    assert _triples(view) == (INVENTORY_TRIPLE,)
    assert _field(result, "downstream.epoch") == ("req-inventory",)
    balance = ("req-inventory", "rel-inventory-occupancy")
    assert _field(result, "downstream.balances[0].quantity") == balance
    assert _field(result, "downstream.balances[0].unit") == balance
    assert _field(result, "downstream.balances[0].transition") == balance
    assert store.get("prop-bin-3-mass").unit == "kilogram"
    assert store.get("req-inventory").unit == "position"
    held = store.get("rel-inventory-occupancy")
    assert held.relationship_type == "occupant_of_one_storage_position"
    assert "req-inventory" in held.endpoints
    corrected = project_controller_view(_corrected(), Q_INVENTORY)
    assert corrected.view == result.view
    assert corrected.trace == result.trace


def test_material_correction_changes_the_current_view_and_keeps_the_original_record() -> None:
    store = _initial()
    before = project_controller_view(store, Q_MATERIAL)
    _assert_projected(store, before)
    assert _masses(before.view) == MATERIAL_BEFORE
    assert _triples(before.view) == (MATERIAL_TRIPLE,)
    assert before.view["downstream"]["epoch"] == "current"
    assert _field(before, "objects[0].mass_kg") == ("prop-load-1-mass",)
    assert _field(before, "objects[0].epoch") == ("prop-load-1-mass",)
    assert _field(before, "downstream.balances[0].quantity") == ("req-material",)
    assert "rel-inventory-occupancy" not in _field(before, "downstream.balances[0].unit")
    _append_correction(store)
    assert len(store.log()) == 56
    assert store.get("prop-load-1-mass").value == 0.5
    assert store.get("prop-load-1-mass").unit == "kilogram"
    assert store.get("prop-load-1-mass").validity == "current"
    assert store.get("prop-load-1-mass").observation_order == 39
    assert store.get("obs-load-1-correction").observation_order == 55
    assert store.get("prop-load-1-mass-next").value == 2.0
    assert store.get("prop-load-1-mass-next").observation_order == 56
    assert store.get("obs-material").observation_label == "material-masses"
    assert store.get("req-material").validity == "current"
    after = project_controller_view(store, Q_MATERIAL)
    _assert_projected(store, after)
    assert _masses(before.view) == MATERIAL_BEFORE
    assert _masses(after.view) == MATERIAL_AFTER
    assert before.view is not after.view
    assert _triples(after.view) == (MATERIAL_TRIPLE,)
    assert after.view["downstream"]["epoch"] == "current"
    assert all(obj["epoch"] == "current" and obj["in_batch"] is True for obj in after.view["objects"])
    assert _field(after, "objects[0].mass_kg") == ("prop-load-1-mass-next",)
    assert _field(after, "objects[0].identity") == ("ent-load-1",)
    assert _field(after, "objects[1].mass_kg") == ("prop-load-2-mass",)
    assert _field(after, "objects[2].mass_kg") == ("prop-load-3-mass",)
    assert _field(before, "objects[0].mass_kg") == ("prop-load-1-mass",)
    both = project_controller_view(store, Q_BOTH)
    _assert_projected(store, both)
    assert _masses(both.view) == MATERIAL_AFTER
    assert both.view["downstream"]["epoch"] == "current"
    assert _triples(both.view) == (INVENTORY_TRIPLE, MATERIAL_TRIPLE)
    assert _field(both, "downstream.balances[0].quantity") == ("req-inventory", "rel-inventory-occupancy")
    assert _field(both, "downstream.balances[1].quantity") == ("req-material",)
    assert _field(both, "downstream.epoch") == ("req-inventory", "req-material")
    stale = project_controller_view(store, Q_STALE)
    _assert_projected(store, stale)
    assert _masses(stale.view) == MATERIAL_AFTER
    assert all(obj["epoch"] == "current" for obj in stale.view["objects"])
    assert stale.view["downstream"]["epoch"] == "not_current"
    assert _triples(stale.view) == (MATERIAL_TRIPLE,)
    assert _field(stale, "downstream.epoch") == ("req-material-stale",)
    assert store.get("req-material-stale").validity == "not_current"
    unknown = project_controller_view(store, Q_UNKNOWN)
    mixed = project_controller_view(store, Q_MIXED)
    _assert_projected(store, unknown)
    _assert_projected(store, mixed)
    assert _masses(unknown.view) == MATERIAL_AFTER
    assert _masses(mixed.view) == MATERIAL_AFTER
    assert unknown.view["downstream"]["epoch"] == "current"
    assert mixed.view["downstream"]["epoch"] == "current"
    assert _triples(unknown.view) == (UNKNOWN_TRIPLE,)
    assert _triples(mixed.view) == (MATERIAL_TRIPLE, UNKNOWN_TRIPLE)
    assert project_controller_view(store, Q_MISSING).view == project_controller_view(_initial(), Q_MISSING).view
    assert project_controller_view(store, Q_DUP).view == project_controller_view(_initial(), Q_DUP).view


def test_a_log_prefix_projects_the_state_known_at_that_point() -> None:
    store = _initial()
    saved = project_controller_view(store, Q_MATERIAL)
    _append_correction(store)
    later = project_controller_view(store, Q_MATERIAL)
    prefix = tuple(record for record in store.log() if record.observation_order <= 54)
    historical = _project_log(prefix, Q_MATERIAL)
    assert historical.view == saved.view
    assert historical.trace == saved.trace
    assert _masses(saved.view) == MATERIAL_BEFORE
    assert _masses(later.view) == MATERIAL_AFTER
    assert saved.view["objects"][0]["mass_kg"] == 0.5
    gap = tuple(record for record in store.log() if record.observation_order <= 55)
    between = _project_log(gap, Q_MATERIAL)
    assert _masses(between.view) == (None, 0.5, -0.5)
    assert _field(between, "objects[0].mass_kg") == ()
    assert between.view["objects"][0]["epoch"] == "current"
    original = next(record for record in gap if record.record_id == "prop-load-1-mass")
    assert original.value == 0.5
    assert original.validity == "current"
    assert _masses(saved.view) == MATERIAL_BEFORE
    assert store.get("prop-load-1-mass").value == 0.5


def test_missing_measurement_remains_missing() -> None:
    store = _initial()
    result = project_controller_view(store, Q_MISSING)
    _assert_projected(store, result)
    obj = result.view["objects"][0]
    assert obj["identity"] == "gap-1"
    assert obj["mass_kg"] is None
    assert obj["in_batch"] is True
    assert obj["epoch"] == "current"
    assert result.view["downstream"]["epoch"] == "current"
    assert _triples(result.view) == (MATERIAL_TRIPLE,)
    assert _field(result, "objects[0].mass_kg") == ("prop-gap-1-mass",)
    absence = store.get("prop-gap-1-mass")
    assert absence.absence is True
    assert absence.value is None
    assert absence.unit is None
    bare = EnvironmentStore()
    bare.append(_observation("obs-1", "bare"))
    bare.append(_entity("ent-bare", "bare-1"))
    bare.append(_in_batch("prop-bare-batch", "obs-1", "bare-1", True))
    projected = project_controller_view(bare, ProjectionQuery(("bare-1",), ()))
    _assert_projected(bare, projected)
    assert projected.view["objects"][0]["mass_kg"] is None
    assert projected.view["objects"][0]["epoch"] == "current"
    assert _field(projected, "objects[0].mass_kg") == ()
    assert "downstream" not in projected.view


def test_contradictory_facts_are_not_reduced_to_one() -> None:
    store = _initial()
    early = project_controller_view(store, Q_BOTH)
    _assert_projected(store, early)
    assert _masses(early.view) == MATERIAL_BEFORE
    assert _triples(early.view) == (INVENTORY_TRIPLE, MATERIAL_TRIPLE)
    assert early.view["downstream"]["epoch"] == "current"
    conflict = EnvironmentStore()
    conflict.append(_observation("obs-1", "conflict"))
    conflict.append(_entity("ent-item", "item"))
    conflict.append(_in_batch("prop-batch", "obs-1", "item", True))
    conflict.append(_mass("prop-low", "obs-1", "item", 1.0))
    conflict.append(_mass("prop-high", "obs-1", "item", 9.0))
    projected = project_controller_view(conflict, ProjectionQuery(("item",), ()))
    _assert_projected(conflict, projected)
    assert _identities(projected.view) == ("item", "item")
    assert _masses(projected.view) == (1.0, 9.0)
    assert _field(projected, "objects[0].mass_kg") == ("prop-low",)
    assert _field(projected, "objects[1].mass_kg") == ("prop-high",)
    assert conflict.get("prop-low").value == 1.0
    assert conflict.get("prop-high").value == 9.0
    paired = EnvironmentStore()
    paired.append(_observation("obs-1", "paired"))
    paired.append(_entity("ent-a", "item"))
    paired.append(_entity("ent-b", "item"))
    paired.append(_in_batch("prop-batch", "obs-1", "item", True))
    paired.append(_mass("prop-only", "obs-1", "item", 1.25))
    expanded = project_controller_view(paired, ProjectionQuery(("item",), ()))
    _assert_projected(paired, expanded)
    assert _masses(expanded.view) == (1.25, 1.25)
    assert _field(expanded, "objects[0].identity") == ("ent-a",)
    assert _field(expanded, "objects[1].identity") == ("ent-b",)
    assert _field(expanded, "objects[0].mass_kg") == ("prop-only",)
    assert _field(expanded, "objects[1].mass_kg") == ("prop-only",)
    flags = EnvironmentStore()
    flags.append(_observation("obs-1", "flags"))
    flags.append(_entity("ent-item", "item"))
    flags.append(_in_batch("prop-yes", "obs-1", "item", True))
    flags.append(_in_batch("prop-no", "obs-1", "item", False))
    flags.append(_mass("prop-mass", "obs-1", "item", 1.5))
    flagged = project_controller_view(flags, ProjectionQuery(("item",), ()))
    _assert_projected(flags, flagged)
    assert [obj["in_batch"] for obj in flagged.view["objects"]] == [True, False]
    assert _masses(flagged.view) == (1.5, 1.5)
    assert _field(flagged, "objects[0].in_batch") == ("prop-yes",)
    assert _field(flagged, "objects[1].in_batch") == ("prop-no",)
    ordered = EnvironmentStore()
    ordered.append(_observation("obs-1", "ordered"))
    ordered.append(_entity("ent-a", "item"))
    ordered.append(_entity("ent-b", "item"))
    ordered.append(_in_batch("prop-batch", "obs-1", "item", True))
    ordered.append(_mass("prop-nine", "obs-1", "item", 9.0))
    ordered.append(_mass("prop-one", "obs-1", "item", 1.0))
    indexed = project_controller_view(ordered, ProjectionQuery(("item",), ()))
    _assert_projected(ordered, indexed)
    assert _field(indexed, "objects[0].identity") == ("ent-a",)
    assert _field(indexed, "objects[0].mass_kg") == ("prop-nine",)
    assert _field(indexed, "objects[1].identity") == ("ent-b",)
    assert _field(indexed, "objects[1].mass_kg") == ("prop-one",)
    assert _masses(indexed.view) == (9.0, 1.0)


def test_stale_requirements_remain_stale() -> None:
    store = _initial()
    result = project_controller_view(store, Q_STALE)
    _assert_projected(store, result)
    assert _masses(result.view) == MATERIAL_BEFORE
    assert all(obj["epoch"] == "current" for obj in result.view["objects"])
    assert result.view["downstream"]["epoch"] == "not_current"
    assert _triples(result.view) == (MATERIAL_TRIPLE,)
    assert _field(result, "downstream.epoch") == ("req-material-stale",)
    assert store.get("req-material").validity == "current"
    labeled = EnvironmentStore()
    labeled.append(_observation("obs-1", "labeled"))
    labeled.append(_entity("ent-item", "item"))
    labeled.append(_in_batch("prop-batch", "obs-1", "item", True))
    labeled.append(_mass("prop-mass", "obs-1", "item", 0.5))
    labeled.append(_requirement("req-old", "obs-1", "material_load", "kilogram", "add_mass_each", "previous"))
    previous = project_controller_view(labeled, ProjectionQuery(("item",), ("req-old",)))
    _assert_projected(labeled, previous)
    assert previous.view["downstream"]["epoch"] == "previous"
    assert previous.view["objects"][0]["mass_kg"] == 0.5
    labeled.append(_observation("obs-drop", "drop-requirement", ("req-old",)))
    labeled.append(_requirement("req-new", "obs-1", "material_load", "position", "add_mass_each", "current"))
    kept = project_controller_view(labeled, ProjectionQuery(("item",), ("req-old",)))
    _assert_projected(labeled, kept)
    assert kept.view["downstream"]["epoch"] == "previous"
    assert _triples(kept.view) == (MATERIAL_TRIPLE,)
    assert _field(kept, "downstream.balances[0].quantity") == ("req-old",)
    mixed = project_controller_view(labeled, ProjectionQuery(("item",), ("req-new", "req-old")))
    _assert_projected(labeled, mixed)
    assert mixed.view["downstream"]["epoch"] == "not_current"
    assert _triples(mixed.view) == (UNKNOWN_TRIPLE, MATERIAL_TRIPLE)
    assert _field(mixed, "downstream.epoch") == ("req-new", "req-old")
    aged = EnvironmentStore()
    aged.append(_observation("obs-1", "aged"))
    aged.append(_entity("ent-item", "item"))
    aged.append(_in_batch("prop-batch", "obs-1", "item", True))
    aged.append(_mass("prop-mass", "obs-1", "item", 0.5, validity="not_current"))
    aged.append(_requirement("req-now", "obs-1", "material_load", "kilogram", "add_mass_each", "current"))
    aged_view = project_controller_view(aged, ProjectionQuery(("item",), ("req-now",)))
    _assert_projected(aged, aged_view)
    assert aged_view.view["objects"][0]["epoch"] == "not_current"
    assert aged_view.view["objects"][0]["mass_kg"] == 0.5
    assert aged_view.view["downstream"]["epoch"] == "current"


def test_unknown_and_mixed_balances_are_copied() -> None:
    store = _initial()
    unknown = project_controller_view(store, Q_UNKNOWN)
    mixed = project_controller_view(store, Q_MIXED)
    _assert_projected(store, unknown)
    _assert_projected(store, mixed)
    assert _masses(unknown.view) == MATERIAL_BEFORE
    assert _triples(unknown.view) == (UNKNOWN_TRIPLE,)
    assert unknown.view["downstream"]["epoch"] == "current"
    assert _field(unknown, "downstream.balances[0].unit") == ("req-unknown",)
    assert _triples(mixed.view) == (MATERIAL_TRIPLE, UNKNOWN_TRIPLE)
    assert mixed.view["downstream"]["epoch"] == "current"
    assert _field(mixed, "downstream.epoch") == ("req-material", "req-unknown")
    assert unknown.view["objects"][0]["mass_kg"] == 0.5
    assert store.get("prop-load-1-mass").unit == "kilogram"
    assert store.get("req-unknown").unit == "position"


def test_duplicate_identity_emits_both_measurements() -> None:
    store = _initial()
    before = store.log()
    with pytest.raises(ProjectionError, match="repeats an identity"):
        project_controller_view(store, ProjectionQuery(("dup-1", "dup-1"), ("req-material",)))
    _assert_log_unchanged(store, before)
    result = project_controller_view(store, Q_DUP)
    _assert_projected(store, result)
    assert _identities(result.view) == ("dup-1", "dup-1")
    assert _masses(result.view) == (1.0, 3.0)
    assert all(obj["in_batch"] is True and obj["epoch"] == "current" for obj in result.view["objects"])
    assert result.view["downstream"]["epoch"] == "current"
    assert _triples(result.view) == (MATERIAL_TRIPLE,)
    batch = ("prop-dup-a-in-batch", "prop-dup-b-in-batch")
    assert _field(result, "objects[0].identity") == ("ent-dup-a",)
    assert _field(result, "objects[1].identity") == ("ent-dup-b",)
    assert _field(result, "objects[0].mass_kg") == ("prop-dup-a-mass",)
    assert _field(result, "objects[1].mass_kg") == ("prop-dup-b-mass",)
    assert _field(result, "objects[0].in_batch") == batch
    assert _field(result, "objects[1].in_batch") == batch
    corrected = project_controller_view(_corrected(), Q_DUP)
    assert corrected.view == result.view
    assert corrected.trace == result.trace


def test_non_kilogram_and_mixed_unit_payloads_are_not_collapsed() -> None:
    store = EnvironmentStore()
    store.append(_observation("obs-1", "units"))
    store.append(_entity("ent-item", "item"))
    store.append(_in_batch("prop-batch", "obs-1", "item", True))
    store.append(_mass("prop-gram", "obs-1", "item", 5.0, unit="gram"))
    store.append(_mass("prop-kilo", "obs-1", "item", 0.5, unit="kilogram"))
    result = project_controller_view(store, ProjectionQuery(("item",), ()))
    _assert_projected(store, result)
    assert _masses(result.view) == (None, 0.5)
    assert _field(result, "objects[0].mass_kg") == ("prop-gram",)
    assert _field(result, "objects[1].mass_kg") == ("prop-kilo",)
    assert store.get("prop-gram").value == 5.0
    assert store.get("prop-gram").unit == "gram"
    assert result.view["objects"][1]["mass_kg"] == 0.5
    titled = EnvironmentStore()
    titled.append(_observation("obs-1", "titled"))
    titled.append(_entity("ent-item", "item"))
    titled.append(_in_batch("prop-batch", "obs-1", "item", True))
    titled.append(_mass("prop-title", "obs-1", "item", 8.0, unit="Kilogram"))
    titled_view = project_controller_view(titled, ProjectionQuery(("item",), ()))
    _assert_projected(titled, titled_view)
    assert titled_view.view["objects"][0]["mass_kg"] is None
    assert _field(titled_view, "objects[0].mass_kg") == ("prop-title",)
    assert titled.get("prop-title").unit == "Kilogram"
    assert titled.get("prop-title").value == 8.0


def test_invalid_references_and_unpairable_widths_fail_closed() -> None:
    store = _initial()
    before = store.log()
    failures = (
        ProjectionQuery((), ()),
        ProjectionQuery(("bin-1", "bin-1"), ()),
        ProjectionQuery(("no-such",), ()),
        ProjectionQuery(("bin-1",), ("missing-req",)),
        ProjectionQuery(("bin-1",), ("ent-bin-1",)),
        ProjectionQuery(("bin-1",), ("",)),
    )
    for query in failures:
        with pytest.raises(ProjectionError):
            project_controller_view(store, query)
    with pytest.raises(ProjectionError):
        project_controller_view(store, ProjectionQuery(("bin-1",), (), include_statement=1))  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        project_controller_view(object(), Q_INVENTORY)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        project_controller_view(store, ("bin-1",))  # type: ignore[arg-type]
    dropped_entity = _initial()
    dropped_entity.append(_observation("obs-drop-bin", "drop-bin", ("ent-bin-1",)))
    with pytest.raises(ProjectionError, match="no current entity record"):
        project_controller_view(dropped_entity, ProjectionQuery(("bin-1",), ()))
    dropped_batch = _initial()
    dropped_batch.append(_observation("obs-drop-batch", "drop-batch", ("prop-bin-1-in-batch",)))
    with pytest.raises(ProjectionError, match="no current in_batch"):
        project_controller_view(dropped_batch, ProjectionQuery(("bin-1",), ()))
    wide = EnvironmentStore()
    wide.append(_observation("obs-1", "widths"))
    wide.append(_entity("ent-a", "item"))
    wide.append(_entity("ent-b", "item"))
    wide.append(_in_batch("prop-batch", "obs-1", "item", True))
    wide.append(_mass("prop-m1", "obs-1", "item", 1.0))
    wide.append(_mass("prop-m2", "obs-1", "item", 2.0))
    wide.append(_mass("prop-m3", "obs-1", "item", 3.0))
    wide_before = wide.log()
    with pytest.raises(ProjectionError, match="do not pair"):
        project_controller_view(wide, ProjectionQuery(("item",), ()))
    _assert_log_unchanged(wide, wide_before)
    assert wide.get("prop-m1").value == 1.0
    assert wide.get("prop-m2").value == 2.0
    assert wide.get("prop-m3").value == 3.0
    _assert_log_unchanged(store, before)


def test_projection_does_not_modify_the_store_or_an_earlier_result() -> None:
    store = _initial()
    before = store.log()
    first = project_controller_view(store, Q_MATERIAL)
    _assert_log_unchanged(store, before)
    first.view["objects"][0]["mass_kg"] = 99.0
    first.view["objects"].append({"identity": "extra"})
    first.view["downstream"]["balances"][0]["unit"] = "pound"
    second = project_controller_view(store, Q_MATERIAL)
    assert second.view["objects"][0]["mass_kg"] == 0.5
    assert _identities(second.view) == LOADS
    assert second.view["downstream"]["balances"][0]["unit"] == "kilogram"
    assert first.view["objects"][0]["mass_kg"] == 99.0
    assert store.get("prop-load-1-mass").value == 0.5
    assert store.get("req-material").unit == "kilogram"
    assert len(store.log()) == len(before)
    with pytest.raises(dataclasses.FrozenInstanceError):
        first.view = {}  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        first.trace.fields = ()  # type: ignore[misc]


def test_query_order_omitted_fields_and_repeated_requirements() -> None:
    store = _initial()
    ordered = project_controller_view(
        store,
        ProjectionQuery(("load-3", "load-1"), ("req-material", "req-inventory")),
    )
    _assert_projected(store, ordered)
    assert _identities(ordered.view) == ("load-3", "load-1")
    assert _masses(ordered.view) == (-0.5, 0.5)
    assert _triples(ordered.view) == (MATERIAL_TRIPLE, INVENTORY_TRIPLE)
    assert _field(ordered, "downstream.epoch") == ("req-material", "req-inventory")
    assert _field(ordered, "downstream.balances[0].quantity") == ("req-material",)
    assert _field(ordered, "downstream.balances[1].quantity") == (
        "req-inventory",
        "rel-inventory-occupancy",
    )
    repeated = project_controller_view(
        store,
        ProjectionQuery(("load-1",), ("req-material", "req-material")),
    )
    _assert_projected(store, repeated)
    assert _triples(repeated.view) == (MATERIAL_TRIPLE, MATERIAL_TRIPLE)
    assert _field(repeated, "downstream.epoch") == ("req-material", "req-material")
    quiet = project_controller_view(
        store,
        ProjectionQuery(("load-1",), (), include_statement=False),
    )
    _assert_projected(store, quiet)
    assert list(quiet.view) == ["objects"]
    prose = project_controller_view(store, ProjectionQuery(("load-1",), ()))
    _assert_projected(store, prose)
    assert list(prose.view) == ["objects", "statement"]
    assert prose.view["statement"] == STATEMENT
    fixture = Path(__file__).resolve().parents[1] / "prototypes" / "architecture_alpha_0_3" / "fixture.py"
    fixture_text = fixture.read_text(encoding="utf-8")
    assert "These objects were measured for the receiving record. " in fixture_text
    assert "A request form is not this observation." in fixture_text


def test_identical_copies_and_a_slot_with_no_mass_record() -> None:
    store = EnvironmentStore()
    store.append(_observation("obs-1", "copies"))
    store.append(_entity("ent-item", "item"))
    store.append(_in_batch("prop-batch", "obs-1", "item", True))
    store.append(_mass("prop-early", "obs-1", "item", 0.5, validity="previous"))
    store.append(_mass("prop-late", "obs-1", "item", 0.5, validity="current"))
    result = project_controller_view(store, ProjectionQuery(("item",), ()))
    _assert_projected(store, result)
    assert _masses(result.view) == (0.5,)
    assert result.view["objects"][0]["epoch"] == "previous"
    assert _field(result, "objects[0].mass_kg") == ("prop-early", "prop-late")
    assert _field(result, "objects[0].epoch") == ("prop-early", "prop-late")
    assert len(result.view["objects"]) == 1
    chain = EnvironmentStore()
    chain.append(_observation("obs-1", "chain"))
    chain.append(_entity("ent-item", "item"))
    chain.append(_in_batch("prop-batch", "obs-1", "item", True))
    chain.append(_mass("prop-a", "obs-1", "item", 1.0))
    first = project_controller_view(chain, ProjectionQuery(("item",), ()))
    chain.append(_mass("prop-b", "obs-1", "item", 2.0, supersedes=("prop-a",)))
    second = project_controller_view(chain, ProjectionQuery(("item",), ()))
    chain.append(_mass("prop-c", "obs-1", "item", 3.0, supersedes=("prop-b",)))
    third = project_controller_view(chain, ProjectionQuery(("item",), ()))
    assert first.view["objects"][0]["mass_kg"] == 1.0
    assert second.view["objects"][0]["mass_kg"] == 2.0
    assert third.view["objects"][0]["mass_kg"] == 3.0
    assert _field(first, "objects[0].mass_kg") == ("prop-a",)
    assert _field(second, "objects[0].mass_kg") == ("prop-b",)
    assert _field(third, "objects[0].mass_kg") == ("prop-c",)
    assert chain.get("prop-a").value == 1.0
    assert chain.get("prop-b").value == 2.0
    assert chain.get("prop-c").value == 3.0
    _assert_projected(chain, third)


def test_relationship_citation_follows_the_current_occupancy_link() -> None:
    store = _initial()
    store.append(
        RecordDraft(
            record_id="rel-bins-only",
            record_kind=RELATIONSHIP,
            source_id=SOURCE,
            validity="current",
            observation_id="obs-occupancy",
            relationship_type="occupant_of_one_storage_position",
            endpoints=BINS[:7],
            support_ids=("obs-inventory",),
        )
    )
    store.append(
        RecordDraft(
            record_id="rel-stored-near",
            record_kind=RELATIONSHIP,
            source_id=SOURCE,
            validity="current",
            observation_id="obs-occupancy",
            relationship_type="stored_near",
            endpoints=("bin-1", "req-inventory"),
            support_ids=("obs-inventory",),
        )
    )
    cited = project_controller_view(store, Q_INVENTORY)
    _assert_projected(store, cited)
    assert _field(cited, "downstream.balances[0].quantity") == (
        "req-inventory",
        "rel-inventory-occupancy",
    )
    store.append(
        RecordDraft(
            record_id="rel-inventory-occupancy-next",
            record_kind=RELATIONSHIP,
            source_id=SOURCE,
            validity="current",
            observation_id="obs-occupancy",
            relationship_type="occupant_of_one_storage_position",
            endpoints=("bin-1", "req-inventory"),
            support_ids=("obs-inventory",),
        )
    )
    both = project_controller_view(store, Q_INVENTORY)
    _assert_projected(store, both)
    assert _field(both, "downstream.balances[0].quantity") == (
        "req-inventory",
        "rel-inventory-occupancy",
        "rel-inventory-occupancy-next",
    )
    removed = _initial()
    removed.append(_observation("obs-drop-rel", "drop-occupancy", ("rel-inventory-occupancy",)))
    gone = project_controller_view(removed, Q_INVENTORY)
    _assert_projected(removed, gone)
    assert _triples(gone.view) == (INVENTORY_TRIPLE,)
    assert _field(gone, "downstream.balances[0].quantity") == ("req-inventory",)
    assert removed.get("rel-inventory-occupancy").relationship_type == "occupant_of_one_storage_position"
    bare = EnvironmentStore()
    bare.append(_observation("obs-1", "bare-inventory"))
    bare.append(_entity("ent-bin-1", "bin-1"))
    bare.append(_in_batch("prop-bin-1-in-batch", "obs-1", "bin-1", True))
    bare.append(_mass("prop-bin-1-mass", "obs-1", "bin-1", 1.5))
    bare.append(_requirement("req-inventory", "obs-1", *INVENTORY_TRIPLE, "current"))
    unavailable = project_controller_view(bare, ProjectionQuery(("bin-1",), ("req-inventory",)))
    _assert_projected(bare, unavailable)
    assert _triples(unavailable.view) == (INVENTORY_TRIPLE,)
    assert _field(unavailable, "downstream.balances[0].quantity") == ("req-inventory",)
    assert unavailable.view["objects"][0]["mass_kg"] == 1.5


def test_views_pass_audit_and_carry_no_scorer_or_procedure_fields() -> None:
    store = _corrected()
    for query in FIXTURE_QUERIES:
        result = project_controller_view(store, query)
        audit_controller_view(result.view)
        _assert_projected(store, result)
        assert "completed_task" not in result.view
        assert "architecture_improvement_claimed" not in result.view
        for field in result.trace.fields:
            assert isinstance(field, FieldSource)
            assert set(dataclasses.asdict(field)) == {"path", "record_ids"}


def test_projection_package_does_not_import_the_controller() -> None:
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
    package = Path(__file__).resolve().parents[1] / "prototypes" / "architecture_alpha_0_4"
    python_files = sorted(package.glob("*.py"))
    # The integration fixture may call the existing controller. The projection
    # module does not. The store does not import the controller.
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
