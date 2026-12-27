"""Project current environmental records into one controller view.

The view uses the field allow-list the controller already accepts. The
trace cites record ids. It does not copy measurements, units, labels, or
procedure names. A caller who needs a unit reads the cited record.

This module does not select a procedure and does not call a controller.
The occupancy citation below is the specified support link for
``req-inventory``. It is not a discovered relationship.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from architecture_alpha_0_4.store import (
    MASS_KEY,
    RELATIONSHIP,
    REQUIREMENT,
    CurrentState,
    EnvironmentalRecord,
    EnvironmentStore,
    IdentityCurrent,
    derive_current,
)

STATEMENT = (
    "These objects were measured for the receiving record. "
    "A request form is not this observation."
)
KILOGRAM = "kilogram"
INVENTORY_REQUIREMENT_ID = "req-inventory"
OCCUPANT_RELATIONSHIP = "occupant_of_one_storage_position"
CURRENT = "current"


class ProjectionError(ValueError):
    """Raised when a query cannot be projected.

    This is not an abstention and not a refusal. The caller does not
    pass a view onward after this exception.
    """


@dataclass(frozen=True)
class ProjectionQuery:
    """Entities and requirement records in scope. Not a controller view."""

    entity_identities: tuple[str, ...]
    requirement_ids: tuple[str, ...]
    include_statement: bool = True


@dataclass(frozen=True)
class FieldSource:
    """One projected field and the record ids that produced it."""

    path: str
    record_ids: tuple[str, ...]


@dataclass(frozen=True)
class ProjectionTrace:
    """Store-backed fields in view order. The statement has no entry."""

    fields: tuple[FieldSource, ...]


@dataclass(frozen=True)
class ProjectionResult:
    """A new controller view and the trace. The trace is not a view."""

    view: dict[str, Any]
    trace: ProjectionTrace


def project_controller_view(store: EnvironmentStore, query: ProjectionQuery) -> ProjectionResult:
    """Project the store's current log.

    Several calls at one log version share that version's derived state.
    The call does not append a record. A historical prefix is projected
    with ``_project_log`` and derives that prefix on its own.
    """

    if not isinstance(store, EnvironmentStore):
        raise TypeError("store must be an EnvironmentStore")
    if not isinstance(query, ProjectionQuery):
        raise TypeError("query must be a ProjectionQuery")
    return _project_log(store.log(), query, state=store.current_state())


def _project_log(
    records: tuple[EnvironmentalRecord, ...],
    query: ProjectionQuery,
    state: CurrentState | None = None,
) -> ProjectionResult:
    """Project one log tuple. A prefix tuple is an earlier log, not a rewrite."""

    _check_query(query)
    if state is None:
        state = derive_current(records)
    by_id = {record.record_id: record for record in records}
    requirements = _requirements(by_id, query.requirement_ids)
    objects: list[dict[str, Any]] = []
    fields: list[FieldSource] = []
    for identity in query.entity_identities:
        for slot in _slots(state, identity):
            index = len(objects)
            objects.append(
                {
                    "identity": identity,
                    "mass_kg": slot.mass_kg,
                    "in_batch": slot.in_batch,
                    "epoch": slot.epoch,
                }
            )
            fields.append(FieldSource(f"objects[{index}].identity", (slot.entity_id,)))
            fields.append(FieldSource(f"objects[{index}].mass_kg", slot.mass_ids))
            fields.append(FieldSource(f"objects[{index}].in_batch", slot.batch_ids))
            fields.append(FieldSource(f"objects[{index}].epoch", slot.mass_ids))
    view: dict[str, Any] = {"objects": objects}
    if requirements:
        view["downstream"] = {
            "epoch": _downstream_epoch(requirements, state.superseded_ids),
            "balances": [
                {
                    "quantity": record.quantity,
                    "unit": record.unit,
                    "transition": record.transition,
                }
                for record in requirements
            ],
        }
        fields.append(
            FieldSource("downstream.epoch", tuple(record.record_id for record in requirements))
        )
        for index, record in enumerate(requirements):
            sources = _balance_sources(state, record)
            fields.append(FieldSource(f"downstream.balances[{index}].quantity", sources))
            fields.append(FieldSource(f"downstream.balances[{index}].unit", sources))
            fields.append(FieldSource(f"downstream.balances[{index}].transition", sources))
    if query.include_statement:
        view["statement"] = STATEMENT
    return ProjectionResult(view, ProjectionTrace(tuple(fields)))


@dataclass(frozen=True)
class _Slot:
    entity_id: str
    mass_kg: float | None
    mass_ids: tuple[str, ...]
    in_batch: bool
    batch_ids: tuple[str, ...]
    epoch: str


def _check_query(query: ProjectionQuery) -> None:
    identities = _string_tuple(query.entity_identities, "entity_identities")
    _string_tuple(query.requirement_ids, "requirement_ids")
    if not isinstance(query.include_statement, bool):
        raise ProjectionError("include_statement must be a bool")
    if not identities:
        raise ProjectionError("entity_identities must name at least one identity")
    if len(identities) != len(set(identities)):
        raise ProjectionError("entity_identities repeats an identity")


def _string_tuple(value: object, field: str) -> tuple[str, ...]:
    if not isinstance(value, tuple) or any(not isinstance(item, str) or item == "" for item in value):
        raise ProjectionError(f"{field} must be a tuple of non-empty strings")
    return value


def _requirements(
    by_id: dict[str, EnvironmentalRecord],
    requirement_ids: tuple[str, ...],
) -> tuple[EnvironmentalRecord, ...]:
    found: list[EnvironmentalRecord] = []
    for requirement_id in requirement_ids:
        record = by_id.get(requirement_id)
        if record is None or record.record_kind != REQUIREMENT:
            raise ProjectionError(f"{requirement_id} is not a requirement record in the log")
        found.append(record)
    return tuple(found)


def _slots(state: Any, identity: str) -> tuple[_Slot, ...]:
    current = state.identity(identity)
    if not isinstance(current, IdentityCurrent) or not current.entity_records:
        raise ProjectionError(f"{identity} has no current entity record")
    if not current.in_batch_rows:
        raise ProjectionError(f"{identity} has no current in_batch property")
    entities = tuple(sorted(current.entity_records, key=lambda record: record.observation_order))
    mass_groups = _groups(current.mass_rows, _mass_key)
    batch_groups = _groups(current.in_batch_rows, lambda record: record.value)
    mass_width = 1 if not current.mass_rows else len(mass_groups)
    entity_width = len(entities)
    batch_width = len(batch_groups)
    wide = [width for width in (entity_width, mass_width, batch_width) if width > 1]
    if len(wide) > 1 and len(set(wide)) > 1:
        raise ProjectionError(f"{identity} has current widths that do not pair")
    slots: list[_Slot] = []
    for index in range(max(entity_width, mass_width, batch_width)):
        entity = entities[0] if entity_width == 1 else entities[index]
        if not current.mass_rows:
            mass_ids: tuple[str, ...] = ()
            mass_kg = None
            epoch = CURRENT
        else:
            key, mass_rows = mass_groups[0] if mass_width == 1 else mass_groups[index]
            mass_ids = tuple(record.record_id for record in mass_rows)
            mass_kg = _mass_kg(key)
            epoch = mass_rows[0].validity
        batch_value, batch_rows = batch_groups[0] if batch_width == 1 else batch_groups[index]
        if type(batch_value) is not bool:
            raise ProjectionError(f"{identity} in_batch value is not a bool")
        slots.append(
            _Slot(
                entity_id=entity.record_id,
                mass_kg=mass_kg,
                mass_ids=mass_ids,
                in_batch=batch_value,
                batch_ids=tuple(record.record_id for record in batch_rows),
                epoch=epoch,
            )
        )
    return tuple(slots)


def _mass_key(record: EnvironmentalRecord) -> tuple[bool, float | None, str | None]:
    absence = record.absence is True
    value = None if absence else record.value
    if record.key != MASS_KEY:
        raise ProjectionError("a mass row does not use the mass key")
    return (absence, value, record.unit)


def _groups(rows: tuple[EnvironmentalRecord, ...], key_of: Any) -> tuple[tuple[Any, tuple[EnvironmentalRecord, ...]], ...]:
    ordered = sorted(rows, key=lambda record: record.observation_order)
    grouped: list[tuple[Any, list[EnvironmentalRecord]]] = []
    positions: dict[Any, int] = {}
    for record in ordered:
        key = key_of(record)
        position = positions.get(key)
        if position is None:
            positions[key] = len(grouped)
            grouped.append((key, [record]))
        else:
            grouped[position][1].append(record)
    return tuple((key, tuple(members)) for key, members in grouped)


def _mass_kg(key: tuple[bool, float | None, str | None]) -> float | None:
    absence, value, unit = key
    if absence or unit != KILOGRAM or type(value) is not float or not math.isfinite(value):
        return None
    return value


def _downstream_epoch(requirements: tuple[EnvironmentalRecord, ...], superseded_ids: tuple[str, ...]) -> str:
    superseded = set(superseded_ids)
    if len(requirements) == 1 and requirements[0].validity != CURRENT:
        return requirements[0].validity
    if any(record.validity != CURRENT or record.record_id in superseded for record in requirements):
        return "not_current"
    return CURRENT


def _balance_sources(state: Any, requirement: EnvironmentalRecord) -> tuple[str, ...]:
    sources = [requirement.record_id]
    if requirement.record_id != INVENTORY_REQUIREMENT_ID:
        return tuple(sources)
    pool = getattr(state, "_current_relationships", None)
    if pool is None:
        pool = state.current_records
    matches = [
        record
        for record in pool
        if record.record_kind == RELATIONSHIP
        and record.relationship_type == OCCUPANT_RELATIONSHIP
        and INVENTORY_REQUIREMENT_ID in record.endpoints
    ]
    matches.sort(key=lambda record: record.observation_order)
    sources.extend(record.record_id for record in matches)
    return tuple(sources)
