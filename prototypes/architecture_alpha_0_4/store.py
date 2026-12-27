"""Typed in-memory append-only environmental store.

Records are immutable after admission. A correction is a new record.
The admitted log is the authoritative history. Identity indexes and the
current-state cache are derived from that log and can be rebuilt from it.
``derive_current`` reads a log tuple and does not rewrite it. This module
does not build a controller view, open a file, or import the research
runtime.

The store retains at most one derived current state, for the latest
admitted version. A successful append drops that cache. A rejected append
leaves the log, the indexes, and the cache version unchanged. Historical
prefixes are derived from the records passed in and are not stored in the
current-state cache.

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
_KIND_ORDER = (OBSERVATION, ENTITY, PROPERTY, REQUIREMENT, RELATIONSHIP)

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

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "_by_identity",
            {item.identity: item for item in self.identities},
        )

    def identity(self, name: str) -> IdentityCurrent | None:
        return self._by_identity.get(name)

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
    """Append-only log of environmental records. Process exit drops the log.

    Indexes remember record ids, entity identities, and the records that
    belong to each entity. They are not a second copy of the facts. A
    property or relationship for a known entity is admitted from that
    memory instead of scanning the log.
    """

    def __init__(self) -> None:
        self._records: list[EnvironmentalRecord] = []
        self._index: dict[str, EnvironmentalRecord] = {}
        self._next_order = 1
        self._admitted = 0
        self._log_cache: tuple[EnvironmentalRecord, ...] | None = None
        self._state_cache: CurrentState | None = None
        self._state_version = -1
        self._entity_identities: set[str] = set()
        self._entity_identity_order: list[str] = []
        self._requirement_ids: set[str] = set()
        self._by_kind: dict[str, list[EnvironmentalRecord]] = {kind: [] for kind in _KIND_ORDER}
        self._by_entity: dict[str, list[EnvironmentalRecord]] = {}
        self._supersession: list[tuple[str, str]] = []
        self._support: list[tuple[str, str]] = []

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
            if draft.entity_identity not in self._entity_identities:
                _reject("property entity_identity is not an entity in the log")
        if draft.record_kind == RELATIONSHIP:
            for support_id in draft.support_ids:
                if support_id not in self._index:
                    _reject("support_ids names a record that is not in the log")
            for endpoint in draft.endpoints:
                if endpoint not in self._entity_identities and endpoint not in self._requirement_ids:
                    _reject("relationship endpoint is not an entity identity or a requirement record")
        record = _freeze(draft, self._next_order)
        self._commit_record(record)
        return record

    def _commit_record(self, record: EnvironmentalRecord) -> None:
        """Index one record that has already passed admission checks."""

        self._records.append(record)
        self._index[record.record_id] = record
        self._by_kind[record.record_kind].append(record)
        for superseded_id in record.supersedes:
            self._supersession.append((record.record_id, superseded_id))
        for support_id in record.support_ids:
            self._support.append((record.record_id, support_id))
        if record.record_kind == ENTITY and isinstance(record.identity, str):
            if record.identity not in self._entity_identities:
                self._entity_identities.add(record.identity)
                self._entity_identity_order.append(record.identity)
                self._by_entity[record.identity] = []
            self._by_entity[record.identity].append(record)
        elif record.record_kind == PROPERTY and isinstance(record.entity_identity, str):
            self._by_entity[record.entity_identity].append(record)
        elif record.record_kind == REQUIREMENT:
            self._requirement_ids.add(record.record_id)
        elif record.record_kind == RELATIONSHIP:
            for endpoint in record.endpoints:
                bucket = self._by_entity.get(endpoint)
                if bucket is not None:
                    bucket.append(record)
        self._next_order += 1
        self._admitted += 1
        self._log_cache = None
        self._state_cache = None

    def get(self, record_id: str) -> EnvironmentalRecord:
        """Return the admitted record, including a superseded record."""

        try:
            return self._index[record_id]
        except KeyError:
            _reject("record_id is not in the log")

    def log(self) -> tuple[EnvironmentalRecord, ...]:
        """Admitted records in append order, including superseded records."""

        if self._log_cache is None:
            self._log_cache = tuple(self._records)
        return self._log_cache

    def current_state(self) -> CurrentState:
        """Derived state for the current log version.

        A second call at the same version returns the same object. An
        accepted append makes the next call derive again. The returned
        object stays immutable after that append.
        """

        if self._state_cache is not None and self._state_version == self._admitted:
            return self._state_cache
        state = derive_current(self.log())
        self._state_cache = state
        self._state_version = self._admitted
        return state

    def verify_indexes(self) -> None:
        """Rebuild the indexes from the log and require an exact match.

        A derived-state cache, when present, must belong to this admitted
        version and must equal a fresh derivation of the same log.
        """

        if self._index_tuples() != _index_tuples_from_log(tuple(self._records)):
            _reject("maintained indexes do not match the canonical log")
        if self._admitted != len(self._records) or self._next_order != len(self._records) + 1:
            _reject("log version does not match the canonical log")
        if len(self._index) != len(self._records):
            _reject("record index does not match the canonical log")
        known = {id(record) for record in self._records}
        if len(known) != len(self._records):
            _reject("record index does not match the canonical log")
        for record in self._records:
            if self._index.get(record.record_id) is not record:
                _reject("record index does not point at the admitted record")
        for kind in _KIND_ORDER:
            for record in self._by_kind[kind]:
                if id(record) not in known:
                    _reject("an index entry references a missing record")
        for rows in self._by_entity.values():
            for record in rows:
                if id(record) not in known:
                    _reject("an index entry references a missing record")
        if self._state_cache is not None:
            if self._state_version != self._admitted:
                _reject("derived-state cache version does not match the log")
            if self._state_cache != derive_current(tuple(self._records)):
                _reject("derived-state cache does not match the log")

    def _index_tuples(self) -> tuple[object, ...]:
        return (
            tuple(record.record_id for record in self._records),
            tuple(self._entity_identity_order),
            tuple(record.record_id for record in self._by_kind[REQUIREMENT]),
            tuple(
                (name, tuple(record.record_id for record in self._by_entity[name]))
                for name in self._entity_identity_order
            ),
            tuple(
                (kind, tuple(record.record_id for record in self._by_kind[kind]))
                for kind in _KIND_ORDER
            ),
            tuple(self._supersession),
            tuple(self._support),
        )


def _index_tuples_from_log(records: tuple[EnvironmentalRecord, ...]) -> tuple[object, ...]:
    """Indexes a canonical log would maintain. Does not read a live store."""

    seen_ids: set[str] = set()
    entity_seen: set[str] = set()
    entity_order: list[str] = []
    requirement_ids: set[str] = set()
    by_entity: dict[str, list[str]] = {}
    by_kind: dict[str, list[str]] = {kind: [] for kind in _KIND_ORDER}
    supersession: list[tuple[str, str]] = []
    support: list[tuple[str, str]] = []
    for record in records:
        if record.record_id in seen_ids:
            _reject("record_id is already in the log")
        for superseded_id in record.supersedes:
            if superseded_id not in seen_ids:
                _reject("supersedes names a record that is not in the log")
            supersession.append((record.record_id, superseded_id))
        for support_id in record.support_ids:
            if support_id not in seen_ids:
                _reject("support_ids names a record that is not in the log")
            support.append((record.record_id, support_id))
        seen_ids.add(record.record_id)
        by_kind[record.record_kind].append(record.record_id)
        if record.record_kind == ENTITY and isinstance(record.identity, str):
            if record.identity not in entity_seen:
                entity_seen.add(record.identity)
                entity_order.append(record.identity)
                by_entity[record.identity] = []
            by_entity[record.identity].append(record.record_id)
        elif record.record_kind == PROPERTY:
            if not isinstance(record.entity_identity, str) or record.entity_identity not in entity_seen:
                _reject("property entity_identity is not an entity in the log")
            by_entity[record.entity_identity].append(record.record_id)
        elif record.record_kind == REQUIREMENT:
            requirement_ids.add(record.record_id)
        elif record.record_kind == RELATIONSHIP:
            for endpoint in record.endpoints:
                if endpoint in entity_seen:
                    by_entity[endpoint].append(record.record_id)
                elif endpoint not in requirement_ids:
                    _reject("relationship endpoint is not an entity identity or a requirement record")
    return (
        tuple(record.record_id for record in records),
        tuple(entity_order),
        tuple(by_kind[REQUIREMENT]),
        tuple((name, tuple(by_entity[name])) for name in entity_order),
        tuple((kind, tuple(by_kind[kind])) for kind in _KIND_ORDER),
        tuple(supersession),
        tuple(support),
    )


def derive_current(records: tuple[EnvironmentalRecord, ...]) -> CurrentState:
    """Pure function of an append-only log. Does not modify the records.

    Carriers are grouped in one pass. Each identity is not a separate scan
    of the whole log. The result matches the scan that visited every
    current record once per identity.
    """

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
    current_list = [record for record in records if record.record_id not in seen]
    current_records = tuple(current_list)
    carriers = [
        record for record in current_list if record.record_kind in {ENTITY, PROPERTY}
    ]
    carriers.sort(key=lambda record: record.observation_order)
    entity_rows: dict[str, list[EnvironmentalRecord]] = {}
    mass_rows_by_name: dict[str, list[EnvironmentalRecord]] = {}
    batch_rows_by_name: dict[str, list[EnvironmentalRecord]] = {}
    names: list[str] = []
    seen_names: set[str] = set()
    for record in carriers:
        name = record.identity if record.record_kind == ENTITY else record.entity_identity
        if not isinstance(name, str):
            continue
        if name not in seen_names:
            seen_names.add(name)
            names.append(name)
            entity_rows[name] = []
            mass_rows_by_name[name] = []
            batch_rows_by_name[name] = []
        if record.record_kind == ENTITY:
            entity_rows[name].append(record)
        elif record.key == MASS_KEY:
            mass_rows_by_name[name].append(record)
        elif record.key == IN_BATCH_KEY:
            batch_rows_by_name[name].append(record)
    identities: list[IdentityCurrent] = []
    for name in names:
        entity_records = tuple(entity_rows[name])
        mass_rows = tuple(mass_rows_by_name[name])
        in_batch_rows = tuple(batch_rows_by_name[name])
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
    state = CurrentState(
        current_records=current_records,
        superseded_ids=superseded_ids,
        identities=tuple(identities),
    )
    object.__setattr__(
        state,
        "_current_relationships",
        tuple(record for record in current_list if record.record_kind == RELATIONSHIP),
    )
    return state
