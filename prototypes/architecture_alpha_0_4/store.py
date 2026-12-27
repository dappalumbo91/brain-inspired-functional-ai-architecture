"""Typed in-memory append-only environmental store.

Records are immutable after admission. A correction is a new record.
``derive_current`` reads the log and does not rewrite it. This module
does not build a controller view, open a file, or import the research
runtime.

Record integrity is not proof that an admitted assertion is true.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, NoReturn

OBSERVATION = "observation"
ENTITY = "entity"
PROPERTY = "property"
REQUIREMENT = "requirement"
RELATIONSHIP = "relationship"
RECORD_KINDS = frozenset({OBSERVATION, ENTITY, PROPERTY, REQUIREMENT, RELATIONSHIP})

MASS_KEY = "mass"
IN_BATCH_KEY = "in_batch"
PROPERTY_KEYS = frozenset({MASS_KEY, IN_BATCH_KEY})

_PROCEDURE_IDENTIFIERS = (
    "threshold:count:gt:0",
    "threshold:sum:gt:0",
)


class StoreIntegrityError(ValueError):
    """Raised when a draft is not admitted or a record id is unknown.

    This is not an abstention and not a refusal. No controller is called.
    """


@dataclass(frozen=True)
class RecordDraft:
    """Caller-supplied record. It has no observation order."""

    record_id: str
    record_kind: str
    source_id: str
    validity: str
    supersedes: tuple[str, ...] = ()
    observation_label: str | None = None
    unit: str | None = None
    identity: str | None = None
    observation_id: str | None = None
    entity_identity: str | None = None
    key: str | None = None
    absence: bool | None = None
    value: Any = None
    quantity: str | None = None
    transition: str | None = None
    relationship_type: str | None = None
    endpoints: tuple[str, ...] = ()
    support_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class EnvironmentalRecord:
    """One admitted record. ``observation_order`` was assigned by append."""

    record_id: str
    record_kind: str
    source_id: str
    observation_order: int
    validity: str
    supersedes: tuple[str, ...]
    observation_label: str | None
    unit: str | None
    identity: str | None
    observation_id: str | None
    entity_identity: str | None
    key: str | None
    absence: bool | None
    value: Any
    quantity: str | None
    transition: str | None
    relationship_type: str | None
    endpoints: tuple[str, ...]
    support_ids: tuple[str, ...]


@dataclass(frozen=True)
class IdentityCurrent:
    """Current assertions for one environmental identity string.

    Rows stay in ascending observation order. Identical mass payloads do
    not become a second current value. The rows that carried them remain.
    """

    identity: str
    entity_records: tuple[EnvironmentalRecord, ...]
    mass_rows: tuple[EnvironmentalRecord, ...]
    in_batch_rows: tuple[EnvironmentalRecord, ...]
    mass_payloads: tuple[tuple[bool, float | None, str | None], ...]
    in_batch_values: tuple[bool, ...]
    contradictory: bool
    missing_mass: bool
    missing_in_batch: bool
    missing_entity: bool


@dataclass(frozen=True)
class CurrentState:
    """Current assertions derived from one log. Not a second writable store."""

    current_records: tuple[EnvironmentalRecord, ...]
    superseded_ids: tuple[str, ...]
    identities: tuple[IdentityCurrent, ...]

    def identity(self, name: str) -> IdentityCurrent | None:
        for item in self.identities:
            if item.identity == name:
                return item
        return None

    def is_stale(self, record: EnvironmentalRecord) -> bool:
        """A validity other than ``current``, or a record named by ``supersedes``."""

        return record.validity != "current" or record.record_id in self.superseded_ids


def _reject(text: str) -> NoReturn:
    raise StoreIntegrityError(text)


def _nonempty_str(value: object, field: str) -> str:
    if not isinstance(value, str) or value == "":
        _reject(f"{field} must be a non-empty string")
    return value


def _optional_str(value: object, field: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        _reject(f"{field} must be a string or None")
    return value


def _string_tuple(value: object, field: str) -> tuple[str, ...]:
    if not isinstance(value, tuple):
        _reject(f"{field} must be a tuple of strings")
    checked: list[str] = []
    for item in value:
        if not isinstance(item, str) or item == "":
            _reject(f"{field} must be a tuple of non-empty strings")
        checked.append(item)
    return tuple(checked)


def _finite_float(value: object) -> float:
    if isinstance(value, bool) or type(value) is not float:
        _reject("a mass measurement must be a finite float")
    if not math.isfinite(value):
        _reject("a mass measurement must be a finite float")
    return value


def _caller_strings(draft: RecordDraft) -> tuple[str, ...]:
    values: list[object] = [
        draft.record_id,
        draft.record_kind,
        draft.source_id,
        draft.validity,
        draft.observation_label,
        draft.unit,
        draft.identity,
        draft.observation_id,
        draft.entity_identity,
        draft.key,
        draft.quantity,
        draft.transition,
        draft.relationship_type,
        *draft.supersedes,
        *draft.endpoints,
        *draft.support_ids,
    ]
    if isinstance(draft.value, str):
        values.append(draft.value)
    return tuple(item for item in values if isinstance(item, str))


def _contains_procedure_identifier(text: str) -> bool:
    folded = text.casefold()
    return any(name.casefold() in folded for name in _PROCEDURE_IDENTIFIERS)


def _unused_payload(draft: RecordDraft, *, fields: tuple[str, ...]) -> None:
    for field in fields:
        if getattr(draft, field) is not None:
            _reject(f"{draft.record_kind} records do not carry {field}")


def _validate_shape(draft: RecordDraft) -> None:
    _nonempty_str(draft.record_id, "record_id")
    _nonempty_str(draft.source_id, "source_id")
    if not isinstance(draft.validity, str):
        _reject("validity must be a string")
    if draft.record_kind not in RECORD_KINDS:
        _reject("record_kind is not an environmental record kind")
    _optional_str(draft.observation_label, "observation_label")
    _string_tuple(draft.supersedes, "supersedes")
    if draft.record_id in draft.supersedes:
        _reject("a record cannot supersede itself")
    if draft.record_kind == OBSERVATION:
        if draft.unit is not None:
            _reject("an observation has no unit")
        _unused_payload(
            draft,
            fields=(
                "identity",
                "observation_id",
                "entity_identity",
                "key",
                "absence",
                "value",
                "quantity",
                "transition",
                "relationship_type",
            ),
        )
        if draft.endpoints or draft.support_ids:
            _reject("an observation has no endpoints or support ids")
        return
    if draft.record_kind == ENTITY:
        _nonempty_str(draft.identity, "identity")
        if draft.unit is not None:
            _reject("an entity record has no unit")
        _unused_payload(
            draft,
            fields=(
                "observation_id",
                "entity_identity",
                "key",
                "absence",
                "value",
                "quantity",
                "transition",
                "relationship_type",
            ),
        )
        if draft.endpoints or draft.support_ids:
            _reject("an entity record has no endpoints or support ids")
        return
    _nonempty_str(draft.observation_id, "observation_id")
    if draft.record_kind == PROPERTY:
        _nonempty_str(draft.entity_identity, "entity_identity")
        key = _nonempty_str(draft.key, "key")
        if key not in PROPERTY_KEYS:
            _reject("property key must be mass or in_batch")
        if not isinstance(draft.absence, bool):
            _reject("absence must be a bool")
        if key == IN_BATCH_KEY:
            if draft.absence is not False:
                _reject("an in_batch property is not an absence")
            if type(draft.value) is not bool:
                _reject("in_batch value must be a bool")
            if draft.unit is not None:
                _reject("an in_batch property has no unit")
        elif draft.absence:
            if draft.value is not None or draft.unit is not None:
                _reject("an absent mass has no value and no unit")
        else:
            _finite_float(draft.value)
            _nonempty_str(draft.unit, "unit")
        _unused_payload(draft, fields=("identity", "quantity", "transition", "relationship_type"))
        if draft.endpoints or draft.support_ids:
            _reject("a property has no endpoints or support ids")
        return
    if draft.record_kind == REQUIREMENT:
        _nonempty_str(draft.quantity, "quantity")
        _nonempty_str(draft.transition, "transition")
        _nonempty_str(draft.unit, "unit")
        _unused_payload(
            draft,
            fields=("identity", "entity_identity", "key", "absence", "value", "relationship_type"),
        )
        if draft.endpoints or draft.support_ids:
            _reject("a requirement has no endpoints or support ids")
        return
    _nonempty_str(draft.relationship_type, "relationship_type")
    if draft.unit is not None:
        _reject("a relationship record has no unit")
    endpoints = _string_tuple(draft.endpoints, "endpoints")
    _string_tuple(draft.support_ids, "support_ids")
    if not endpoints:
        _reject("a relationship needs at least one endpoint")
    _unused_payload(
        draft,
        fields=("identity", "entity_identity", "key", "absence", "value", "quantity", "transition"),
    )


def _freeze(draft: RecordDraft, observation_order: int) -> EnvironmentalRecord:
    return EnvironmentalRecord(
        record_id=draft.record_id,
        record_kind=draft.record_kind,
        source_id=draft.source_id,
        observation_order=observation_order,
        validity=draft.validity,
        supersedes=draft.supersedes,
        observation_label=draft.observation_label,
        unit=draft.unit,
        identity=draft.identity,
        observation_id=draft.observation_id,
        entity_identity=draft.entity_identity,
        key=draft.key,
        absence=draft.absence,
        value=draft.value,
        quantity=draft.quantity,
        transition=draft.transition,
        relationship_type=draft.relationship_type,
        endpoints=draft.endpoints,
        support_ids=draft.support_ids,
    )


def _payload(row: EnvironmentalRecord) -> tuple[bool, float | None, str | None]:
    absence = row.absence is True
    value = None if absence else row.value
    return (absence, value, row.unit)


class EnvironmentStore:
    """Append-only log of environmental records. Process exit drops the log."""

    def __init__(self) -> None:
        self._records: list[EnvironmentalRecord] = []
        self._index: dict[str, EnvironmentalRecord] = {}
        self._next_order = 1

    def append(self, draft: RecordDraft) -> EnvironmentalRecord:
        """Admit one record. A rejected draft does not advance the order."""

        if not isinstance(draft, RecordDraft):
            _reject("append accepts a record draft")
        _validate_shape(draft)
        for text in _caller_strings(draft):
            if _contains_procedure_identifier(text):
                _reject("a record string contains a procedure identifier")
        if draft.record_id in self._index:
            _reject("record_id is already in the log")
        for record_id in draft.supersedes:
            if record_id not in self._index:
                _reject("supersedes names a record that is not in the log")
        if draft.record_kind in {PROPERTY, REQUIREMENT, RELATIONSHIP}:
            cited = self._index.get(draft.observation_id or "")
            if cited is None or cited.record_kind != OBSERVATION:
                _reject("observation_id is not an observation record in the log")
        if draft.record_kind == PROPERTY:
            if not any(
                record.record_kind == ENTITY and record.identity == draft.entity_identity
                for record in self._records
            ):
                _reject("property entity_identity is not an entity in the log")
        if draft.record_kind == RELATIONSHIP:
            for support_id in draft.support_ids:
                if support_id not in self._index:
                    _reject("support_ids names a record that is not in the log")
            identities = {
                record.identity
                for record in self._records
                if record.record_kind == ENTITY and record.identity is not None
            }
            requirements = {
                record.record_id for record in self._records if record.record_kind == REQUIREMENT
            }
            for endpoint in draft.endpoints:
                if endpoint not in identities and endpoint not in requirements:
                    _reject("relationship endpoint is not an entity identity or a requirement record")
        record = _freeze(draft, self._next_order)
        self._records.append(record)
        self._index[record.record_id] = record
        self._next_order += 1
        return record

    def get(self, record_id: str) -> EnvironmentalRecord:
        """Return the admitted record, including a superseded record."""

        try:
            return self._index[record_id]
        except KeyError:
            _reject("record_id is not in the log")

    def log(self) -> tuple[EnvironmentalRecord, ...]:
        """Admitted records in append order, including superseded records."""

        return tuple(self._records)


def derive_current(records: tuple[EnvironmentalRecord, ...]) -> CurrentState:
    """Pure function of an append-only log. Does not modify the records."""

    if not isinstance(records, tuple):
        raise TypeError("records must be a tuple")
    for record in records:
        if not isinstance(record, EnvironmentalRecord):
            raise TypeError("records must contain environmental records")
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
    identities: list[IdentityCurrent] = []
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
                    and record.key == IN_BATCH_KEY
                ),
                key=lambda record: record.observation_order,
            )
        )
        payloads: list[tuple[bool, float | None, str | None]] = []
        for row in mass_rows:
            payload = _payload(row)
            if payload not in payloads:
                payloads.append(payload)
        batch_values: list[bool] = []
        for row in in_batch_rows:
            if isinstance(row.value, bool) and row.value not in batch_values:
                batch_values.append(row.value)
        mass_payloads = tuple(payloads)
        identities.append(
            IdentityCurrent(
                identity=name,
                entity_records=entity_records,
                mass_rows=mass_rows,
                in_batch_rows=in_batch_rows,
                mass_payloads=mass_payloads,
                in_batch_values=tuple(batch_values),
                contradictory=(
                    len(entity_records) > 1 or len(mass_payloads) > 1 or len(batch_values) > 1
                ),
                missing_mass=len(mass_rows) == 0 or any(payload[0] for payload in mass_payloads),
                missing_in_batch=len(in_batch_rows) == 0,
                missing_entity=len(entity_records) == 0 and (len(mass_rows) > 0 or len(in_batch_rows) > 0),
            )
        )
    return CurrentState(
        current_records=current_records,
        superseded_ids=superseded_ids,
        identities=tuple(identities),
    )
