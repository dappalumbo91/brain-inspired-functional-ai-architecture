"""Environmental integration fixture for Architecture Alpha 0.4.

Records are appended to the in-memory store. Every controller view comes
from ``project_controller_view``. The existing controller functions receive
that view. This module does not build a replacement plan and does not
discover the accommodation relationship.
"""

from __future__ import annotations

from typing import Any

from architecture_alpha.system import Candidate, Evaluator
from architecture_alpha_0_3.audit import audit_controller_view
from architecture_alpha_0_3.planning import (
    consider_later_view,
    execute_plan,
    plan_views,
    select_one,
    validate_plan,
)
from architecture_alpha_0_3.registry import retain_frozen_procedures
from architecture_alpha_0_4.project import ProjectionQuery, project_controller_view
from architecture_alpha_0_4.store import (
    ENTITY,
    IN_BATCH_KEY,
    MASS_KEY,
    OBSERVATION,
    PROPERTY,
    RELATIONSHIP,
    REQUIREMENT,
    EnvironmentStore,
    RecordDraft,
)

SOURCE = "source-fixture"
INVENTORY_MASSES = (1.5, -0.5, 0.0, 0.5, 0.5, -2.5, -0.1)
MATERIAL_MASSES = (0.5, 0.5, -0.5)
BINS = tuple(f"bin-{index}" for index in range(1, 8)) + ("bin-held",)
LOADS = ("load-1", "load-2", "load-3")
INVENTORY_QUERY = ProjectionQuery(BINS, ("req-inventory",))
MATERIAL_QUERY = ProjectionQuery(LOADS, ("req-material",))
MISSING_QUERY = ProjectionQuery(("gap-1",), ("req-material",))
STALE_QUERY = ProjectionQuery(LOADS, ("req-material-stale",))
BOTH_QUERY = ProjectionQuery(LOADS, ("req-inventory", "req-material"))
UNKNOWN_QUERY = ProjectionQuery(LOADS, ("req-unknown",))
DUP_QUERY = ProjectionQuery(("dup-1",), ("req-material",))


def _observation(record_id: str, label: str, supersedes: tuple[str, ...] = ()) -> RecordDraft:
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
    supersedes: tuple[str, ...] = (),
) -> RecordDraft:
    return RecordDraft(
        record_id=record_id,
        record_kind=PROPERTY,
        source_id=SOURCE,
        validity="current",
        supersedes=supersedes,
        observation_id=observation_id,
        entity_identity=identity,
        key=MASS_KEY,
        absence=False,
        value=value,
        unit="kilogram",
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


def append_initial(store: EnvironmentStore) -> None:
    """Append the specified 54-record environment."""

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
    for identity, mass in zip(BINS[:7], INVENTORY_MASSES, strict=True):
        store.append(_in_batch(f"prop-{identity}-in-batch", "obs-inventory", identity, True))
        store.append(_mass(f"prop-{identity}-mass", "obs-inventory", identity, mass))
    store.append(_in_batch("prop-bin-held-in-batch", "obs-inventory", "bin-held", False))
    store.append(_mass("prop-bin-held-mass", "obs-inventory", "bin-held", 4.0))
    for identity, mass in zip(LOADS, MATERIAL_MASSES, strict=True):
        store.append(_in_batch(f"prop-{identity}-in-batch", "obs-material", identity, True))
        store.append(_mass(f"prop-{identity}-mass", "obs-material", identity, mass))
    store.append(_in_batch("prop-gap-1-in-batch", "obs-gap", "gap-1", True))
    store.append(_absence("prop-gap-1-mass", "obs-gap", "gap-1"))
    store.append(_in_batch("prop-dup-a-in-batch", "obs-dup", "dup-1", True))
    store.append(_mass("prop-dup-a-mass", "obs-dup", "dup-1", 1.0))
    store.append(_in_batch("prop-dup-b-in-batch", "obs-dup", "dup-1", True))
    store.append(_mass("prop-dup-b-mass", "obs-dup", "dup-1", 3.0))
    store.append(
        _requirement("req-inventory", "obs-requirements", "storage_position", "position", "one_position_each", "current")
    )
    store.append(
        _requirement("req-material", "obs-requirements", "material_load", "kilogram", "add_mass_each", "current")
    )
    store.append(
        _requirement(
            "req-material-stale",
            "obs-requirements",
            "material_load",
            "kilogram",
            "add_mass_each",
            "not_current",
        )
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


def append_correction(store: EnvironmentStore) -> None:
    """Append the load-1 correction. The original measurement stays in the log."""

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


def prepare_controller() -> tuple[Candidate, Evaluator, dict[str, Any]]:
    """Retain the frozen procedures on one candidate."""

    system = Candidate()
    evaluator = Evaluator()
    retained = retain_frozen_procedures(system, evaluator)
    if retained["outcome"] != "retained" or system.self_approve:
        raise RuntimeError("frozen procedures were not retained")
    return system, evaluator, retained


def execute_projected(
    system: Candidate,
    evaluator: Evaluator,
    views: tuple[dict[str, Any], ...],
) -> dict[str, Any]:
    """Audit, select, plan, validate, and execute one tuple of projected views.

    ``views`` is the predefined order. The caller supplies controller views.
    """

    if not isinstance(views, tuple) or not views:
        raise TypeError("views must be a non-empty tuple")
    for view in views:
        if not isinstance(view, dict):
            raise TypeError("a controller view must be a dict")
        audit_controller_view(view)
    choices = tuple(select_one(view) for view in views)
    plan = plan_views(views)
    validation = validate_plan(system, plan, evaluator)
    executed = execute_plan(system, plan, evaluator)
    return {"choices": choices, "plan": plan, "validation": validation, "executed": executed}


def select_projected(view: dict[str, Any]) -> dict[str, Any]:
    """Audit one projected view and return the existing selection record."""

    if not isinstance(view, dict):
        raise TypeError("a controller view must be a dict")
    audit_controller_view(view)
    return select_one(view)


def run_environment() -> dict[str, Any]:
    """Project the store, execute it, append the correction, and project again.

    The later review compares capabilities and does not execute. The corrected
    result comes from a new projection and a new call on that view.
    """

    system, evaluator, retained = prepare_controller()
    held_functions = tuple(
        (record["capability"], system.registry.get(record["capability"]).function)
        for record in retained["procedures"]
    )
    store = EnvironmentStore()
    append_initial(store)
    inventory = project_controller_view(store, INVENTORY_QUERY)
    material = project_controller_view(store, MATERIAL_QUERY)
    initial = execute_projected(system, evaluator, (inventory.view, material.view))
    append_correction(store)
    corrected_inventory = project_controller_view(store, INVENTORY_QUERY)
    corrected_material = project_controller_view(store, MATERIAL_QUERY)
    review = consider_later_view(system, initial["executed"], corrected_material.view)
    corrected = execute_projected(
        system,
        evaluator,
        (corrected_inventory.view, corrected_material.view),
    )
    replay = execute_projected(system, evaluator, (inventory.view, material.view))
    return {
        "store": store,
        "system": system,
        "evaluator": evaluator,
        "retained": retained,
        "held_functions": held_functions,
        "snapshot": system.budget.snapshot(),
        "inventory": inventory,
        "material": material,
        "initial": initial,
        "corrected_inventory": corrected_inventory,
        "corrected_material": corrected_material,
        "review": review,
        "corrected": corrected,
        "replay": replay,
    }
