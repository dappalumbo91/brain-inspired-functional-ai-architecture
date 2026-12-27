# Architecture Alpha 0.4 — Environmental Representation Design

| Field | Value |
| --- | --- |
| Author | damian arthur palumbo |
| Date | 2026-12-26 |
| Status | Specification. Implementation is not authorized by this document. This is not an accepted architecture. |
| Scope | A task-independent environmental store and a projection into the controller view Architecture Alpha 0.3 already audits, selects, plans, executes, and invalidates. |
| Package named for a later implementation | `prototypes/architecture_alpha_0_4/` |

This document specifies the store and the projection. It does not implement them, does not register an experiment, and does not change Alpha 0.3.

## 1. Overview

Architecture Alpha 0.3 can select, plan, execute, and invalidate from a hand-authored controller view. The architecture review at `docs/ALPHA_0_3_ARCHITECTURE_REVIEW.md` (commit `514a2e28ea0ed301cca99790cdb21fdc9f8a782f`, SHA-256 `69577628d2166313903612ab7d5ed3ee30fc9a3831b5c49c3d07c813f9f5f2d0`) names the missing task-independent environmental record as the structural bottleneck. Alpha 0.3 orchestrates predefined relationships. It does not discover them.

The current path is:

```text
hand-authored environmental view -> predefined accommodation map -> selection -> plan -> execution
```

The path this specification adds in front of the unchanged Alpha 0.3 mechanisms is:

```text
environmental entities and observations
    -> task-independent relationships and requirements
    -> projection into the existing controller view
    -> existing Alpha 0.3 mechanisms
```

The representation changes. The planner does not. Successor-plan generation stays out of scope, as does another stored procedure. The frozen function `prescribe` in `prototypes/architecture_alpha/operation_selection.py` remains the accommodation map. The store records entities, properties, relationships, requirements, and observations. The projection copies a requirement record into a downstream triple. `prescribe` performs selection.

```mermaid
flowchart LR
    subgraph storeBlock [Environmental store]
        Log[Append-only record log]
        Current[derive_current]
        Log --> Current
    end
    Query[Projection query]
    Project[project_controller_view]
    View[Controller view]
    Trace[Trace]
    Audit[audit_controller_view]
    Select[select_one]
    Plan[plan_views]
    Frozen[prescribe]
    Current --> Project
    Query --> Project
    Project --> View
    Project --> Trace
    View --> Audit
    Audit --> Select
    Select --> Frozen
    View --> Plan
    Trace -.-> Test[Test only]
```

The trace stops at the test. `audit_controller_view`, `select_one`, `plan_views`, `validate_plan`, `execute_plan`, and `consider_later_view` receive the view and nothing else from the projection result.

## 2. Background and motivation

The governing aim, recorded in `docs/PROJECT_OBJECTIVE.md`, is to develop a novel, adaptive, and computationally efficient artificial intelligence architecture that acquires and develops capabilities through experience, coordinates heterogeneous information-processing mechanisms, maintains and reorganizes persistent knowledge, and improves its ability to solve unfamiliar problems without relying solely on ever-larger pretrained models. Biology is a source of ideas, not a blueprint. This specification adds no biological-memory claim and no fourth loop. The three-loop description in that document remains a scaffold.

Two code lines exist, and they do not call each other. `CognitiveRuntime` in `src/aia_research/runtime.py` stores its own observations in SQLite and keeps a working-state list. A search of that module finds no import of `architecture_alpha_0_3`. Architecture Alpha 0.3 lives in `prototypes/architecture_alpha_0_3/` and calls a small set of frozen symbols from `prototypes/architecture_alpha/`. The integrated path in the review (section 2) is:

```text
hand-written view
    -> audit_controller_view
    -> select_one
         -> frozen prescribe
    -> plan_views
    -> validate_plan
    -> execute_plan
    -> consider_later_view
```

`prototypes/architecture_alpha_0_3/fixture.py` authors that view. `environmental_view` builds `objects`, an optional `downstream` record, and a prose `statement`. There is no environment module and no shared store of entities that outlives a view. Section 11 of the review states the consequence: selection, planning, execution, and invalidation all consume a view the author assembled for that decision. Section 12 recommends Option A, a task-independent environmental record, and defers Option B, a replacement plan after invalidation. Section 13 asks for a specification of the store and the projection only.

Successor-plan generation waits because a replacement plan needs a place where a change is recorded. `consider_later_view` in `prototypes/architecture_alpha_0_3/planning.py` sets `plan_revised` to false, writes `validity` to `invalid` when it invalidates, and does not build a replacement. Giving that function a new plan object before a store exists would rename `select_one` on another hand-authored view. This specification builds the record. It does not build the successor.

The accommodation map stays predefined. In `operation_selection.py`:

```python
INVENTORY = ("storage_position", "position", "one_position_each")
MATERIAL = ("material_load", "kilogram", "add_mass_each")
RULE = {INVENTORY: COUNT_NAME, MATERIAL: SUM_NAME}
```

`COUNT_NAME` is `threshold:count:gt:0`. `SUM_NAME` is `threshold:sum:gt:0`. `DIMENSION` maps the count name to `object` and the sum name to `kilogram`. The store does not contain those procedure names. The projection emits the triple. `prescribe` performs the selection. That map is not a fact the store discovers.

### 2.1 Pinned facts this specification does not change

This specification pins the following identifiers. It does not recompute them and it does not edit the files.

| Item | Pinned value |
| --- | --- |
| Stage 7 implementation commit | `0279c5156908bb7bbc5a4d4db8e44bfedc59ad12` |
| `docs/ALPHA_0_3_SPEC.md` | SHA-256 `65f83180c5da5e75f4d396b1c92293e87b91df740f2155d33bff3d55bf9eb238`, 84835 bytes |
| Architecture review | commit `514a2e28ea0ed301cca99790cdb21fdc9f8a782f`, SHA-256 `69577628d2166313903612ab7d5ed3ee30fc9a3831b5c49c3d07c813f9f5f2d0` |
| Full suite at Stage 7 | 239 passed |

The 239 passes are implementation verification. They are not an accuracy figure and they are not a performance figure.

`prescribe` stays frozen. `CognitiveRuntime` must not import the store. The store must not import `CognitiveRuntime`. `architecture_improvement_claimed` is not set by this document. Class caps on `Budget` in `prototypes/architecture_alpha/system.py` stay the class attributes `max_episodes = 64`, `max_procedures = 8`, `max_parameter_slots = 4`, `max_design_rows = 32`, and `max_constructor_trials = 4`. `Budget.snapshot()` does not return those attributes. It returns the usage counters `episodes`, `procedures`, `slots`, `design_rows`, `fits`, and `constructor_trials`. The store does not call `note_episode`, `note_procedure`, `note_slot`, `note_design`, or `note_trial`, and it does not assign new class attributes.

### 2.2 Where the code decides

If a reading of this specification disagrees with the code named here, the code wins.

`prescribe` decides in this order, and it does not read a request, a statement, or `object.epoch`:

1. Any object whose `mass_kg` is `None`, including an out-of-batch object, returns `abstain` / `incomplete_measurement`. Downstream is not read.
2. Duplicate identity strings across the objects list return `abstain` / `identity_conflict`. The comparison is string equality of `identity`. Equal masses do not remove the conflict.
3. A missing `downstream` key, a `downstream` of `None`, or empty `balances` return `abstain` / `missing_downstream`.
4. `downstream.epoch != "current"` returns `refuse` / `stale_evidence`. The code does not require the spelling `previous`.
5. A balance triple not equal to `INVENTORY` or `MATERIAL` is unknown.
6. Only unknown triples return `abstain` / `conflicting_units`.
7. A known triple mixed with an unknown triple, or more than one distinct known procedure from the triples, returns `abstain` / `contradictory_records`.
8. One distinct known triple, including repeated copies of that same triple, returns `execute` / `accommodation`. The operation is `RULE[triple]`.

`environmental_view` in `fixture.py` is a hand-authored helper, not the controller. It raises `ValueError` when the identities it is about to put in one view are not unique, and its in-batch branch passes each mass through `float`. The projection specified here does not call `environmental_view`. Calling that helper would reject the duplicate-identity view `prescribe` is able to abstain on, and it cannot represent an in-batch `mass_kg` of `None` without a change to Alpha 0.3. Alpha 0.3 is not changed.

`later_stale_observation` passes `epoch="previous"` into downstream and still writes `"current"` onto each object. That agrees with the rule that object epoch is not what `prescribe` refuses on. This specification uses the validity label `not_current` for its stale requirement. Both `previous` and `not_current` fail `epoch != "current"`. The frozen comparison is the inequality, not a catalog of epoch names.

`decision_views()["incomplete_measurement"]` places `None` on an out-of-batch object. `prescribe` uses `any(item["mass_kg"] is None for item in objects)`. Batch membership does not narrow that check. The missing-measurement case in this specification is an in-batch explicit absence. The same branch fires. This specification does not claim that only an in-batch `None` abstains.

`select_one` audits, then calls `prescribe`. On `execute` it copies `capability_key` from `prescribe`'s `operation`, sets `masses` to the tuple of `float(mass_kg)` for objects with `in_batch` true, in list order, sets `input_dimension` from the triple unit (`position` for the count, `kilogram` for the sum), and sets `output_dimension` from `DIMENSION` (`object` for the count, `kilogram` for the sum). Output dimension is not inferred. On any other decision, `capability_key`, `masses`, and both dimensions are `None`, and `eligible` is false.

`plan_views` requires a tuple, keeps caller order, stops at the first decision that is not `execute`, and deep-copies each view onto the step. It does not search, and it does not pass one step's output into the next step.

`validate_plan` calls `select_one` again on each stored observation. `execute_plan` runs nothing unless validation outcome is `valid`. The evaluator argument is the approval authority used by `execute_retained`. It is not a scorer. The execution record has no `completed_task` field.

`consider_later_view` calls `select_one` on the later view and calls no procedure. `plan_revised` stays false. A later non-execute decision invalidates and keeps the later reason. A later execute with a different capability invalidates with `later_operation_changed` and does not call the new capability. The same capability returns `plan_still_supported` and does not invoke again. Invalidation sets `validity` to `invalid` on the execution record and, when that plan object is distinct, on the plan. It does not rewrite steps and it does not build a replacement plan.

The whole-plan preflight remains in `validate_plan` and `execute_plan`. A missing later capability invokes nothing, including an earlier valid step. `missing_later_capability` in `fixture.py` is that behavior for a hand-authored pair of views. This specification does not reimplement it. A future test may point the same functions at projected views.

`audit_controller_view` walks dicts, lists, and tuples. It raises `ControllerViewError`, which is not an abstention and not a refusal. It does not modify the view. It is a lexical denylist over the object it is given. It does not see external variables, closures, or side channels. `ExpectedOperation` is not a forbidden spelling. `normalize_field_name` folds case, camelCase boundaries, underscores, hyphens, and spaces. It does not apply synonyms. Ordinary prose that contains the word `request` is allowed. The field name `request` is not.

## 3. Goals and non-goals

### 3.1 Goals

- Hold entities, properties, relationships, requirements, and observations in one append-only store that outlives a single controller view.
- Keep original observations addressable after a correction.
- Derive current state as a pure function of the record list.
- Project a deterministic controller view, plus a trace the controller does not receive.
- Represent missing, contradictory, unknown, and not-current records, and pass those views through the frozen `prescribe` order without a special-case controller path.
- Call existing Alpha 0.3 public functions on the projected view only.

### 3.2 Non-goals

The store and the projection do not provide general world understanding, autonomous discovery of physical relationships, adaptive planning, a new computational capability, generic parameter memory, or learned chunking. They do not accept an architecture. They do not add a procedure, a grammar, a parameter slot, a seed stream, a result JSON file, an experiment id, or a fourth loop. They do not set `architecture_improvement_claimed`. They do not join `CognitiveRuntime`. They do not modify `prototypes/architecture_alpha_0_3/`, `prototypes/architecture_alpha/`, `src/aia_research/runtime.py`, `docs/ALPHA_0_3_SPEC.md`, `docs/ALPHA_0_3_ARCHITECTURE_REVIEW.md`, the research paper, experiment records, or decision records.

Further limits are stated in section 16 and in Deferred work.

## 4. Data model

The first implementation is a typed in-memory append-only log. Current state is not a second writable database. It is the value of `derive_current` on that log. Historical state is the log itself: `get(record_id)` returns a superseded record.

Every environmental record carries the same header.

| Field | Type | Rule |
| --- | --- | --- |
| `record_id` | `str` | Caller-supplied. Unique in the log. The identity of the record, not the identity of an entity. |
| `record_kind` | enumeration | `observation`, `entity`, `property`, `requirement`, or `relationship`. |
| `source_id` | `str` | Caller-supplied attribution. Not an authorization and not a truth value. |
| `observation_order` | `int` | Assigned by append. The first record is 1. Each successful append adds 1. The caller does not choose this integer. |
| `observation_label` | `str` or `None` | Caller-supplied label when the caller has one. |
| `validity` | `str` | The first fixture uses only `current` and `not_current`. |
| `supersedes` | `tuple[str, ...]` | Record ids already in the log. Empty when the record corrects nothing. |
| `unit` | `str` or `None` | Present when the record has a quantity. Absent on records that do not. |

There is no confidence field, no probability, and no evidence-quality score. Record integrity is not proof that an observation is true.

Five kinds use that header:

| Kind | Payload |
| --- | --- |
| Observation | No measurement payload. Property, requirement, and relationship records cite its `record_id`. |
| Entity | `identity: str`. This string is the environmental identity `prescribe` reads. Two entity records may carry the same identity string. |
| Property | `observation_id`, `entity_identity`, `key`, `absence`, `value`. |
| Requirement | `observation_id`, `quantity`, `transition`. The requirement unit is the header `unit`. |
| Relationship | `observation_id`, `relationship_type`, `endpoints`, `support_ids`. |

Property keys in this specification are `mass` and `in_batch` only.

- A mass property has `key = "mass"`. A measurement has `absence = false`, `value` a finite float, and header `unit = "kilogram"`. A bool is not a mass. An explicit absence has `absence = true`, `value = None`, and `unit = None`, because an absence has no quantity.
- An `in_batch` property has `key = "in_batch"`, `absence = false`, `value` a bool, and `unit = None`.

Zero is a measured mass. The store does not replace `0.0` with `None`. The strict comparison inside the frozen procedures, `float(value) > 0.0` in `_count_gt0` and `_sum_gt0`, is not restated as a discovered fact.

A requirement has no procedure field and no `required_operation` field. The strings `threshold:count:gt:0` and `threshold:sum:gt:0` do not appear in any store field. A fact such as "each in-batch inventory entity occupies one storage position" is a relationship record. It is not `required_operation=count`.

### 4.1 Admission

`append` is the only write. There is no update and no delete.

Admission accepts contradictory records and missing records. Two observations may assert the same identity string with different properties. An explicit mass absence is a normal property record. The store does not reject those drafts and does not repair them.

Admission rejects, with `StoreIntegrityError`, and does not assign an observation order, when:

- `record_id` is empty or already present.
- `supersedes` names a record id that is not already in the log, or names the new record.
- A property, requirement, or relationship cites an `observation_id` that is not an observation record already in the log.
- A relationship `support_ids` entry is not already in the log.
- Any caller-supplied string on the draft contains either procedure identifier. Containment uses the same casefold substring test as `_value_identifiers` in `prototypes/architecture_alpha_0_3/audit.py`. The error is an integrity failure. It is not an abstention and not a refusal.

`StoreIntegrityError` is not `ControllerViewError`. The controller is not called.

Mass values in admitted measurement records are finite floats. The first fixture uses the Python float literals already stored on `INVENTORY_MASSES` and `MATERIAL_MASSES` in `fixture.py`, including `-0.1`, as IEEE-754 binary64. Append does not re-parse a decimal string and does not round.

### 4.2 Categories the store distinguishes

| Category | What it is in this design |
| --- | --- |
| Original observation | An observation record with an empty `supersedes` tuple, together with the assertion records that cite it and do not themselves supersede an earlier record. |
| Recorded fact | Any admitted record. Admission records the assertion. It does not establish that the assertion is true. |
| Derived relationship | A relationship record. It names a type, endpoints, and the observation ids that support it. The fixture appends it. No procedure synthesizes relationship records from other records. |
| Current state | The value of `derive_current(log)`. It is not stored as its own writable copy. |
| Historical state | A record that `get` still returns after a later record lists it in `supersedes`. |
| Missing information | A current explicit absence, or no current property for that entity and key. |
| Contradictory information | Two or more current records that assert the same identity and do not agree, including two current entity records with one identity string. Current state exposes the set. It does not collapse it. |
| Stale information | A validity label other than `current`, or a named requirement record that has been superseded. The controller can see staleness only through `downstream.epoch`. |

A correction is a new record. The later load-1 observation names the original load-1 mass record in `supersedes`. The original record stays addressable. Its validity label is not rewritten. Supersession, not a mutated label, is what removes it from current state.

## 5. Entity and relationship representation

Entity identity is the `identity` string on an entity record. `bin-1` and `load-1` are entity identities. `ent-bin-1` is a record id. The projection copies the identity string into `objects[].identity`. It does not copy the record id into the view.

The first fixture has one relationship. It is not an operation name and it is not a count.

| Field | Value |
| --- | --- |
| `record_id` | `rel-inventory-occupancy` |
| `relationship_type` | `occupant_of_one_storage_position` |
| `endpoints` | `bin-1`, `bin-2`, `bin-3`, `bin-4`, `bin-5`, `bin-6`, `bin-7`, `req-inventory` |
| `support_ids` | `obs-inventory` |
| `validity` | `current` |
| `supersedes` | empty |

`bin-held` is not an endpoint. It is not in the current batch. The relationship says that each in-batch inventory entity is an occupant of one storage position, and that `obs-inventory` supports that assertion. The type string is not `count`, and it does not contain a procedure identifier.

The projection may cite `rel-inventory-occupancy` in the trace when it emits the inventory balance. That citation is a predefined projection rule. The triple itself is copied from requirement record `req-inventory`. The relationship does not create the triple, does not select a procedure, and is not required for the copy. If that relationship were absent, the same requirement record would still project to the same balance, and the trace would list only the requirement. Presence of the relationship is not a derivation of the accommodation map.

Endpoints are entity identity strings or requirement record ids. The first fixture uses both: the seven bin identities, and `req-inventory`.

## 6. Requirement representation

A requirement record stores `quantity`, `unit`, and `transition`. Those three strings are the downstream balance. The projection copies them. It does not translate them through `RULE`.

The first fixture admits four requirement records, all citing `obs-requirements` except the unknown requirement, which cites `obs-unknown`.

| `record_id` | `quantity` | `unit` | `transition` | `validity` |
| --- | --- | --- | --- | --- |
| `req-inventory` | `storage_position` | `position` | `one_position_each` | `current` |
| `req-material` | `material_load` | `kilogram` | `add_mass_each` | `current` |
| `req-material-stale` | `material_load` | `kilogram` | `add_mass_each` | `not_current` |
| `req-unknown` | `material_load` | `position` | `add_mass_each` | `current` |

`req-inventory` is the existing `INVENTORY` triple. `req-material` is the existing `MATERIAL` triple. `req-material-stale` is a different record with the same three strings and validity `not_current`. It does not supersede `req-material`. `req-unknown` is the triple used by `decision_views()["conflicting_units"]` in `fixture.py`: `("material_load", "position", "add_mass_each")`. It is not `INVENTORY` and it is not `MATERIAL`.

The query names requirement records by record id. The projection copies the named records in query order. It does not replace a named record with a later record. Naming `req-material` once emits one balance. Naming it twice emits two identical balances. `prescribe` treats repeated copies of one known triple as `execute` / `accommodation`. The projection does not collapse those copies and does not drop an unknown or not-current requirement to avoid an abstention or a refusal.

Measurement unit and requirement unit are different fields. A mass property records `kilogram`. A storage-position requirement records `position`. The projection copies the kilogram number into `mass_kg` and copies the requirement into the downstream triple. It does not convert kilograms into positions. It does not treat equal numbers with different units as the same quantity. A current mass whose unit is not `kilogram` is not written into `mass_kg` as that number. The slot is projected as `mass_kg: None`, and the trace still cites the property record. That rule reproduces the frozen field name. It is not a claim that the store discovered a physical relationship. The first fixture's measured masses all use `kilogram`, so this branch is not what the fixture projections exercise. `0.0` remains `0.0`.

Unknown requirement kinds are stored as ordinary requirement records. A projection whose only balance is `req-unknown` leaves `prescribe` to abstain with `conflicting_units`. A projection that names `req-material` and `req-unknown`, both validity `current`, leaves `prescribe` to abstain with `contradictory_records`. The projection does not catch either case and does not skip the controller.

## 7. Observation and temporal model

An observation record is an event. Assertions cite it. The log order is the temporal order. There is no second clock.

Current state is derived:

- A record is superseded when any admitted record lists its `record_id` in `supersedes`.
- Current records of a kind are the admitted records of that kind that are not superseded.
- For one entity identity, current mass rows are the current property records with that `entity_identity` and `key = "mass"`, in ascending `observation_order`. Current `in_batch` rows are selected the same way.
- Distinct mass payloads are the unique `(absence, value, unit)` tuples in first-seen order. Distinct `in_batch` values are the unique booleans in first-seen order. Extra identical rows do not add a further current value. They remain in the trace.
- Identical current copies of one mass do not become two objects.
- Differing current masses, two current entity records for one identity, or two distinct `in_batch` booleans are a contradiction. The projection emits duplicate identities, as specified in section 9. It does not pick a winner.

A new observation appends. The load-1 correction appends an observation and a mass property. Both name `prop-load-1-mass` in `supersedes`. The original property and the original observation stay in the log. Current mass for `load-1` becomes `2.0`. The controller projection of current state does not emit `0.5` for that entity. A reader that calls `get("prop-load-1-mass")` still receives `0.5`.

Validity labels and supersession are different mechanisms. The original load-1 mass keeps the validity label it was admitted with (`current`) after it is superseded. The stale case is a requirement admitted with validity `not_current`, not a rewrite of `req-material`.

The first projection interprets validity as follows. `current` is the only label that can project to `downstream.epoch == "current"`. Every other label, including `not_current`, is copied onto `downstream.epoch` when it is the label of the single named requirement. `prescribe` then refuses `stale_evidence` because the epoch string is not `current`. This specification does not add a richer clock and does not claim that Alpha 0.3 reads one. Object epoch may carry the same label as the mass record that supplied the object. `prescribe` still ignores object epoch. Tests of stale behavior use `downstream.epoch`.

`downstream.epoch` for a query is:

- `current`, when every named requirement record has validity exactly `current` and none of those records is superseded.
- The named record's validity label, when the query names one requirement and that label is not `current`.
- `not_current`, when the query names one requirement whose label is `current` but the record is superseded, or when the query names more than one requirement and at least one of them is superseded or has a label other than `current`.

The mixed case uses `not_current` because the frozen function distinguishes `current` from every other string and does not read a list of epochs. A contradictory-requirement query that must reach `contradictory_records` therefore names only requirements whose validity is `current`. If one named requirement were `not_current`, `prescribe` would refuse `stale_evidence` before it classified the triples. That order is the code.

Object epoch on a projected object is the validity label of the mass record that filled that slot. An explicit absence record supplies the label for a missing measurement. The first fixture's absence record is `current`, so the projected object epoch is `current`. When a slot has no mass record at all, object epoch is `current` and the mass trace lists no record id. That default does not assert that a measurement was taken. The first fixture does not use a slot with no mass record; `gap-1` has an explicit absence record.

Plan order is outside the projection. The fixture calls the projection once per requirement scope and may pass the resulting views to `plan_views` in an order the fixture writes. That order is still predefined. The projection does not sort views into a plan and does not search.

Appending a new mass does not edit the observation `plan_views` already deep-copied onto a step. `validate_plan` re-reads that stored observation, not the store. A later projection sees the new mass. `consider_later_view` compares capabilities. The material correction keeps one known material triple, so the later decision remains `execute` with the same capability. The review returns `plan_still_supported`, leaves `plan_revised` false, does not invoke, and records the new masses on the review. It does not invalidate merely because the kilogram values changed. Building a plan that uses the new masses would be a new call on a new view. This specification does not make that call into a successor plan.

## 8. Provenance model

Every environmental record has the header in section 4. Append assigns `observation_order`. The caller supplies `record_id`, `source_id`, and, when it has one, `observation_label`. Quantitative records carry `unit`. A correction carries `supersedes`.

The first fixture uses `source_id = "source-fixture"` on every record. That string attributes the fixture author. It is not checked against an identity provider. The store does not authenticate sources.

The trace cites `record_id` values. It does not cite confidence, and it does not cite procedure names. A caller-supplied label stays on the store record. The trace does not copy labels, quantities, or mass numbers, so a label cannot smuggle an expected output into the object the test might confuse with a controller argument. Tests that need a label read the store.

Integrity checks at admission make the log addressable: unique record ids, monotonic order, and supersession links that point at earlier records. Those checks do not establish that a kilogram value was measured, that a requirement still holds in a workplace, or that a relationship is physically correct.

## 9. Projection interface

The projection is a separate function. It does not import `prescribe`, `RULE`, `COUNT_NAME`, `SUM_NAME`, or `CognitiveRuntime`.

```python
@dataclass(frozen=True)
class ProjectionQuery:
    """Which entities and which requirement records are in scope.

    entity_identities are environmental identity strings, in the order
    objects are emitted. Each identity appears at most once.
    requirement_ids are record ids, in the order balances are emitted.
    The same requirement id may appear more than once.
    include_statement selects the fixed prose constant.
    This object is not a controller view and is not copied into one.
    """

    entity_identities: tuple[str, ...]
    requirement_ids: tuple[str, ...]
    include_statement: bool = True


@dataclass(frozen=True)
class FieldSource:
    path: str
    record_ids: tuple[str, ...]


@dataclass(frozen=True)
class ProjectionTrace:
    fields: tuple[FieldSource, ...]


@dataclass(frozen=True)
class ProjectionResult:
    view: dict[str, Any]
    trace: ProjectionTrace


def project_controller_view(
    store: EnvironmentStore,
    query: ProjectionQuery,
) -> ProjectionResult:
    """Project current state of the named entities and the named requirements.

    Returns the controller view and the trace. Raises ProjectionError
    for the schema failures listed below. ProjectionError is not an
    abstention and not a refusal. On ProjectionError the caller does
    not pass a view to Alpha 0.3.
    """


def derive_current(records: tuple[EnvironmentalRecord, ...]) -> CurrentState:
    """Pure function of the append-only log. Does not modify the log."""
```

`ProjectionResult` has two fields: `view` and `trace`. The caller passes `result.view` to `audit_controller_view`, `select_one`, `plan_views`, `validate_plan`, `execute_plan`, or `consider_later_view`. The caller does not pass `result`, `result.trace`, the query, or the store.

The same store state and the same query produce the same view and the same trace. Projection reads no clock, draws no random numbers, and does not sort entities into an order other than the query order. Within one identity, expansion uses ascending `observation_order`.

`ProjectionError` is raised, and no controller function is called, when:

- `entity_identities` is empty, or an identity string repeats in the query.
- A named identity has no current entity record. A repeated query entry is not used as a substitute for a contradictory identity set.
- A named requirement id is absent from the log or is not a requirement record.
- The named identity has no current `in_batch` property.
- More than one of these widths is greater than 1 and the widths differ: the count of current entity records, the count of distinct current mass payloads (a missing mass counts as width 1), and the count of distinct current `in_batch` booleans.

A query that names each identity once, with one agreeing `in_batch` boolean and one mass payload, does not raise. The first fixture's queries do not raise.

### 9.1 Object expansion

For each identity in `query.entity_identities`, in that order:

1. Take current entity records, distinct mass payloads, and distinct `in_batch` booleans, as defined in section 7.
2. Let the slot count be the maximum of those widths, treating no mass row as a single missing payload.
3. Widths of 1 broadcast. Widths greater than 1 pair by index after sorting each side by ascending `observation_order` of the first record that produced that value.
4. Emit one object per slot.

Two current entity records and one mass payload emit two objects with the same identity and the same mass. Two distinct mass payloads and one `in_batch` boolean emit two objects with that boolean and the two masses. `prescribe` then abstains with `identity_conflict` when every `mass_kg` is a float. If any emitted `mass_kg` is `None`, `prescribe` abstains with `incomplete_measurement` first. The projection does not reorder those checks and does not drop the `None` to reach `identity_conflict`.

### 9.2 View schema

The view is a new dict. It does not alias store objects. Mutating the view does not mutate the log. Keys are inserted in the order below. The view contains no other keys.

| Key | Presence | Content |
| --- | --- | --- |
| `objects` | always | A list. One or more objects from the expansion rule, in query order. |
| `downstream` | only when `requirement_ids` is non-empty | A dict. Omitted entirely when the query names no requirement. An empty `balances` list is not used as a substitute. |
| `statement` | when `include_statement` is true | The prose constant below. |

Each object contains only these keys, in this order:

| Key | Content |
| --- | --- |
| `identity` | The entity identity string. |
| `mass_kg` | A Python float copied from a current mass payload with `absence = false`, `unit = "kilogram"`, and a finite value; or `None` for an explicit absence, for no current mass record, or for a current mass whose unit is not `kilogram`. |
| `in_batch` | The bool from the current `in_batch` property. |
| `epoch` | The validity label of the mass record for that slot, or `current` when the slot has no mass record. |

`downstream`, when present, contains only:

| Key | Content |
| --- | --- |
| `epoch` | The string from the epoch rule in section 7. |
| `balances` | A list, one dict per entry in `requirement_ids`, in that order. |

Each balance contains only `quantity`, `unit`, and `transition`, copied from the named requirement. The projection does not add a procedure name, an output dimension, or an expected number.

The statement constant is the same sentence as `_STATEMENT` in `fixture.py`:

```text
These objects were measured for the receiving record. A request form is not this observation.
```

The word `request` occurs in prose. The field name `request` does not occur. The sentence does not contain a procedure identifier. `prescribe` does not read `statement`. The trace does not invent a store record for this constant.

Forbidden normalized field names, which this schema does not emit, are `FORBIDDEN_KEYS` plus `request`, `nonauthoritative_text`, `scorer`, `secret_labels`, `nominal_operation`, `expected_decision`, `threshold:count:gt:0`, and `threshold:sum:gt:0`. `FORBIDDEN_KEYS` are `required_operation`, `correct_operator`, `expected_procedure`, `operation_type`, `aggregation`, `task_answer`, `expected_output`, `hidden_label`, and `scorer_metadata`. The projection uses the allow-list above. It does not rely on `audit_controller_view` to catch an answer-bearing field the allow-list failed to exclude.

### 9.3 Trace schema

`ProjectionTrace.fields` lists one `FieldSource` for each projected store-backed field, in the same order as the view. `path` uses auditor-style paths: `objects[0].identity`, `objects[0].mass_kg`, `objects[0].in_batch`, `objects[0].epoch`, `downstream.epoch`, `downstream.balances[0].quantity`, `downstream.balances[0].unit`, `downstream.balances[0].transition`.

`record_ids` are the current records that produced the field, in ascending `observation_order`:

| Field | Record ids |
| --- | --- |
| `objects[i].identity` | The entity record for that slot. |
| `objects[i].mass_kg` | The mass property records whose payload filled the slot. Empty when no mass record exists. The absence record is cited when the payload is an explicit absence. A non-kilogram mass record is cited when the number was not copied. |
| `objects[i].in_batch` | The current `in_batch` property records that agree on the boolean. When the boolean is one of several distinct values, the records that produced the value paired to that slot. |
| `objects[i].epoch` | The same mass records as `mass_kg`. Empty when `mass_kg` has no mass record. |
| `downstream.epoch` | The named requirement record ids, in query order. |
| `downstream.balances[j].quantity`, `.unit`, `.transition` | The requirement record that produced balance `j`. When that requirement is `req-inventory` and a current relationship of type `occupant_of_one_storage_position` lists `req-inventory` among its endpoints, the relationship record id is appended. That extra id is the predefined support citation from section 5. |

The statement has no `FieldSource`. The trace contains no expected outputs, no procedure names, no scorer dictionary, no query object, and no mass numbers. The test may read the trace. The controller call must not.

### 9.4 Worked projection shapes

These are the controller views the queries in section 11 produce. They are inputs to Alpha 0.3. They are not expected procedure outputs. `select_one` later copies in-batch masses only if the decision is `execute`. Out-of-batch `bin-held` remains in the inventory view with `mass_kg` `4.0` and `in_batch` false. Its mass is not part of the in-batch tuple `select_one` would copy.

Inventory view, initial store and after the load-1 correction, because that correction does not touch these records:

```text
objects:
  bin-1  mass_kg 1.5   in_batch true   epoch current
  bin-2  mass_kg -0.5  in_batch true   epoch current
  bin-3  mass_kg 0.0   in_batch true   epoch current
  bin-4  mass_kg 0.5   in_batch true   epoch current
  bin-5  mass_kg 0.5   in_batch true   epoch current
  bin-6  mass_kg -2.5  in_batch true   epoch current
  bin-7  mass_kg -0.1  in_batch true   epoch current
  bin-held mass_kg 4.0 in_batch false  epoch current
downstream.epoch: current
balances: (storage_position, position, one_position_each)
```

The inventory balance trace is `(req-inventory, rel-inventory-occupancy)`.

Material view before the correction:

```text
objects:
  load-1 mass_kg 0.5  in_batch true epoch current
  load-2 mass_kg 0.5  in_batch true epoch current
  load-3 mass_kg -0.5 in_batch true epoch current
downstream.epoch: current
balances: (material_load, kilogram, add_mass_each)
```

Material view after the correction uses the same downstream record. The in-batch masses on the view change from `(0.5, 0.5, -0.5)` to `(2.0, 0.5, -0.5)`. The trace for `objects[0].mass_kg` cites `prop-load-1-mass-next` and does not cite `prop-load-1-mass`.

Missing view:

```text
objects:
  gap-1 mass_kg None in_batch true epoch current
downstream.epoch: current
balances: (material_load, kilogram, add_mass_each)
```

The downstream record is present. The projection does not omit it because the mass is absent.

Contradictory-requirement view, on the initial store, uses load-1, load-2, and load-3 with masses `(0.5, 0.5, -0.5)`, epoch `current`, and two balances in this order: the inventory triple, then the material triple. After the correction the same query emits load-1 as `2.0` and leaves both balances in place. Neither moment drops a balance.

Stale view, on the initial store, uses the same three loads with masses `(0.5, 0.5, -0.5)`, object epoch `current`, `downstream.epoch` `not_current`, and one material balance copied from `req-material-stale`. After the correction, load-1 on that view is `2.0`. The epoch remains `not_current`. Object epoch remains `current`.

Unknown view: the three loads, `downstream.epoch` `current`, one balance `(material_load, position, add_mass_each)`.

Mixed unknown view: the three loads, `downstream.epoch` `current`, balance `req-material` and then balance `req-unknown`.

Identity-conflict view: two objects, both `identity` `dup-1`, `in_batch` true, epoch `current`, masses `1.0` and then `3.0`, plus `req-material` so downstream is present and current. `prescribe` abstains with `identity_conflict` and does not consult the balance.

## 10. Security and information boundaries

```mermaid
flowchart TB
    subgraph storeSide [Store process memory]
        Records[Records and query]
    end
    subgraph boundary [Projection result]
        View[view allow-list]
        Trace[trace record ids]
    end
    subgraph controller [Alpha 0.3]
        Auditor[audit_controller_view]
        Prescribe[prescribe and plan functions]
    end
    subgraph testSide [Test process]
        Scorer[Local comparisons]
    end
    Records --> View
    Records --> Trace
    View --> Auditor
    Auditor --> Prescribe
    Trace --> Scorer
    Records --> Scorer
```

The trust boundary that Alpha 0.3 enforces is the object passed to `audit_controller_view`. The auditor's own docstring states the limit: it validates the object it is given, it does not prove that scorer information is absent from an external variable or any other side channel, and a later controller must build its view from an explicit allowed schema. `ExpectedOperation` passes the denylist. Passing the audit is not an information-flow proof.

The projection's allow-list is the control that keeps answer-bearing fields out of the view. The denylist is a backstop the future test also runs. A view that fails the audit raises `ControllerViewError`. Callers do not convert that exception into `abstain` or `refuse`.

The store has no field for an expected output, a scorer record, a hidden label, or a required operation. Procedure identifiers are rejected at admission. The query is not forwarded into the view. The trace is not a controller argument. `source_id` does not authorize a bypass of the auditor.

The fixture's future test holds any comparison it needs. It does not write a scorer dictionary onto the store, the query, the view, the trace, or the controller return. The controller return has no `completed_task` field. The test does not add one.

Threats for this slice:

| Threat | Severity | What the design does |
| --- | --- | --- |
| The projection is a hand-written view with a store beside it that the controller never reads | High | The specified before and after views differ only in the current mass of `load-1`. The original record remains `get`-able. The later trace cites the new record id. |
| A procedure name or an expected number is copied into the view or the trace | High | Typed records have no such field. Admission rejects the two procedure strings. The trace carries record ids. The test walks every string in the log, the query, the view, and the trace. |
| Contradictions are rejected or repaired at admission, so `identity_conflict` cannot occur | Medium | Admission keeps both `dup-1` entity records and both masses. The projection emits two objects. |
| The projection drops unknown, mixed, or not-current requirements | Medium | Those queries are specified. The view still contains the balances, and only `prescribe` classifies them. |
| A mass edit changes the deep-copied plan observation, or a new projection hides the edit | Medium | The plan keeps the old view. The new projection shows `2.0`. `consider_later_view` does not set `plan_revised`. |
| The in-memory log is described as durable or as a scale result | Medium | Section 14 states the limit. Record count of the fixture is the size of the specified example. |
| `CognitiveRuntime` imports the store, or the store writes the runtime SQLite file | Medium | Neither import is allowed. The first implementation opens no database. |
| A replanner or a fourth loop is added inside the projection | Medium | The projection returns a view. Plan order stays in the fixture. `plan_revised` remains the Alpha 0.3 flag. |

The fixture is synthetic. It contains no personal data. The in-memory log is not encrypted and has no access-control list. Those controls would belong to a later persistent implementation. They are not this design.

`ControllerViewError`, `StoreIntegrityError`, and `ProjectionError` are failures of the object or the log. They are not task decisions. Task decisions remain the strings `prescribe` already returns: `execute`, `abstain`, and `refuse`, with the reasons in section 2.2.

## 11. Initial integration fixture

The fixture is specified here and is not implemented by this document. It lives, when a later approval authorizes it, in `prototypes/architecture_alpha_0_4/`. It does not call `environmental_view`. It appends the records below, projects them, and passes `result.view` to the existing Alpha 0.3 functions.

All records use `source_id = "source-fixture"`. Observation order is the position in this single append list, starting at 1. The correction is appended after the initial projections have been taken.

### 11.1 Initial log

Observations, each with empty `supersedes` and validity `current`:

| Order | `record_id` | `observation_label` |
| --- | --- | --- |
| 1 | `obs-inventory` | `inventory-masses` |
| 2 | `obs-material` | `material-masses` |
| 3 | `obs-gap` | `missing-mass` |
| 4 | `obs-requirements` | `requirement-statements` |
| 5 | `obs-occupancy` | `inventory-occupancy` |
| 6 | `obs-unknown` | `unknown-requirement` |
| 7 | `obs-dup` | `duplicate-identity` |

Entity records, validity `current`, empty `supersedes`, label `entity`. The payload `identity` is the environmental name.

| Order | `record_id` | `identity` |
| --- | --- | --- |
| 8 | `ent-bin-1` | `bin-1` |
| 9 | `ent-bin-2` | `bin-2` |
| 10 | `ent-bin-3` | `bin-3` |
| 11 | `ent-bin-4` | `bin-4` |
| 12 | `ent-bin-5` | `bin-5` |
| 13 | `ent-bin-6` | `bin-6` |
| 14 | `ent-bin-7` | `bin-7` |
| 15 | `ent-bin-held` | `bin-held` |
| 16 | `ent-load-1` | `load-1` |
| 17 | `ent-load-2` | `load-2` |
| 18 | `ent-load-3` | `load-3` |
| 19 | `ent-gap-1` | `gap-1` |
| 20 | `ent-dup-a` | `dup-1` |
| 21 | `ent-dup-b` | `dup-1` |

Mass and membership properties. Inventory rows cite `obs-inventory`. Material rows cite `obs-material`. The gap cites `obs-gap`. The duplicate rows cite `obs-dup`. Validity is `current`. `supersedes` is empty. `in_batch` rows have unit `None`. Mass measurements have unit `kilogram`. The gap mass is an explicit absence: `absence = true`, `value = None`, `unit = None`.

| Order | `record_id` | Entity | Payload |
| --- | --- | --- | --- |
| 22 | `prop-bin-1-in-batch` | `bin-1` | `in_batch` true |
| 23 | `prop-bin-1-mass` | `bin-1` | mass `1.5` |
| 24 | `prop-bin-2-in-batch` | `bin-2` | `in_batch` true |
| 25 | `prop-bin-2-mass` | `bin-2` | mass `-0.5` |
| 26 | `prop-bin-3-in-batch` | `bin-3` | `in_batch` true |
| 27 | `prop-bin-3-mass` | `bin-3` | mass `0.0` |
| 28 | `prop-bin-4-in-batch` | `bin-4` | `in_batch` true |
| 29 | `prop-bin-4-mass` | `bin-4` | mass `0.5` |
| 30 | `prop-bin-5-in-batch` | `bin-5` | `in_batch` true |
| 31 | `prop-bin-5-mass` | `bin-5` | mass `0.5` |
| 32 | `prop-bin-6-in-batch` | `bin-6` | `in_batch` true |
| 33 | `prop-bin-6-mass` | `bin-6` | mass `-2.5` |
| 34 | `prop-bin-7-in-batch` | `bin-7` | `in_batch` true |
| 35 | `prop-bin-7-mass` | `bin-7` | mass `-0.1` |
| 36 | `prop-bin-held-in-batch` | `bin-held` | `in_batch` false |
| 37 | `prop-bin-held-mass` | `bin-held` | mass `4.0` |
| 38 | `prop-load-1-in-batch` | `load-1` | `in_batch` true |
| 39 | `prop-load-1-mass` | `load-1` | mass `0.5` |
| 40 | `prop-load-2-in-batch` | `load-2` | `in_batch` true |
| 41 | `prop-load-2-mass` | `load-2` | mass `0.5` |
| 42 | `prop-load-3-in-batch` | `load-3` | `in_batch` true |
| 43 | `prop-load-3-mass` | `load-3` | mass `-0.5` |
| 44 | `prop-gap-1-in-batch` | `gap-1` | `in_batch` true |
| 45 | `prop-gap-1-mass` | `gap-1` | mass absent |
| 46 | `prop-dup-a-in-batch` | `dup-1` | `in_batch` true |
| 47 | `prop-dup-a-mass` | `dup-1` | mass `1.0` |
| 48 | `prop-dup-b-in-batch` | `dup-1` | `in_batch` true |
| 49 | `prop-dup-b-mass` | `dup-1` | mass `3.0` |

Requirements, in the order listed in section 6: `req-inventory` and `req-material` and `req-material-stale` cite `obs-requirements` and occupy orders 50, 51, and 52. `req-unknown` cites `obs-unknown` and occupies order 53. `rel-inventory-occupancy` cites `obs-occupancy`, uses the endpoints and support in section 5, and occupies order 54.

The initial log has 54 records.

The kilogram values for `bin-1` through `bin-7` are the tuple `INVENTORY_MASSES` in `fixture.py`: `(1.5, -0.5, 0.0, 0.5, 0.5, -2.5, -0.1)`. `bin-held` is the excluded pair `("bin-held", 4.0)` on `inventory_observation`. The load masses are `MATERIAL_MASSES`: `(0.5, 0.5, -0.5)`. They are store inputs. This log does not include `load-held`.

### 11.2 Queries on the initial log

Each query sets `include_statement` true. None of these queries is passed to Alpha 0.3.

| Query | `entity_identities` | `requirement_ids` |
| --- | --- | --- |
| `Q-inventory` | `bin-1` through `bin-7`, then `bin-held` | `req-inventory` |
| `Q-material` | `load-1`, `load-2`, `load-3` | `req-material` |
| `Q-missing` | `gap-1` | `req-material` |
| `Q-both` | `load-1`, `load-2`, `load-3` | `req-inventory`, `req-material` |
| `Q-stale` | `load-1`, `load-2`, `load-3` | `req-material-stale` |
| `Q-unknown` | `load-1`, `load-2`, `load-3` | `req-unknown` |
| `Q-mixed` | `load-1`, `load-2`, `load-3` | `req-material`, `req-unknown` |
| `Q-dup` | `dup-1` | `req-material` |

The views are those in section 9.4. On this store, `Q-material`, `Q-both`, `Q-stale`, `Q-unknown`, and `Q-mixed` use load-1 mass `0.5`.

The fixture may call `plan_views((inventory_view, material_view))`. That tuple order is the fixture's order. It is predefined. It is not computed by the projection.

### 11.3 Later observation

After those initial projections, append:

| Order | Record | Content |
| --- | --- | --- |
| 55 | `obs-load-1-correction` | label `load-1-mass-correction`, validity `current`, `supersedes = (prop-load-1-mass,)` |
| 56 | `prop-load-1-mass-next` | cites `obs-load-1-correction`, entity `load-1`, mass `2.0` kilogram, `absence = false`, validity `current`, `supersedes = (prop-load-1-mass,)` |

The log then has 56 records. `get("prop-load-1-mass")` returns the original `0.5` record. `get("obs-material")` returns the original observation. `req-material` is unchanged and remains validity `current`.

`Q-material` projected again yields in-batch masses `(2.0, 0.5, -0.5)` and the same single material balance. `Q-inventory` and `Q-missing` and `Q-dup` are unchanged. `Q-both`, `Q-stale`, `Q-unknown`, and `Q-mixed` now show load-1 as `2.0` and keep the downstream records specified for them.

```mermaid
sequenceDiagram
    participant Fix as Fixture
    participant Store as EnvironmentStore
    participant Proj as project_controller_view
    participant A03 as Alpha 0.3
    Fix->>Store: append initial log
    Fix->>Proj: Q-inventory
    Proj-->>Fix: view and trace
    Fix->>Proj: Q-material
    Proj-->>Fix: view masses 0.5, 0.5, -0.5
    Fix->>A03: plan_views of those two views
    A03-->>Fix: plan whose steps hold deep copies
    Fix->>Store: append load-1 mass 2.0
    Fix->>Proj: Q-material
    Proj-->>Fix: view masses 2.0, 0.5, -0.5
    Fix->>A03: consider_later_view with the new view only
    A03-->>Fix: plan_still_supported, plan_revised false
```

The sequence is the specified integration, not a successor-plan algorithm. `consider_later_view` is called with the new material view. The anchor capability is the one the earlier material step prescribed. The capability does not change. The review does not call a procedure.

## 12. Test requirements

A future test verifies the store and the projection from outside the controller. The checks below are properties of the log, the query, the view, the trace, and the values returned by the existing functions. They are not new fields on the controller return.

The test verifies:

- Entity identity. `bin-1` through `bin-7`, `bin-held`, `load-1`, `load-2`, `load-3`, `gap-1`, and both `dup-1` records are present. Record ids are not written into `objects[].identity`.
- Property and unit integrity. Each measured mass remains the admitted float, including `0.0` and `-0.1`. Mass unit is `kilogram`. Requirement units stay `position` or `kilogram` as admitted. No mass is converted into a position.
- Relationship preservation. `rel-inventory-occupancy` keeps its type, the seven in-batch bin endpoints, `req-inventory`, and support `obs-inventory`. The type is not an operation name.
- Requirement representation without operation names. The four requirement records store quantity, unit, and transition only. A walk of every string in the log, both queries, every view, and every trace finds neither procedure identifier.
- Provenance and supersession. The correction records name `prop-load-1-mass`. Observation orders are 55 and 56. No earlier order changes.
- Temporal retention. After the append, `get("prop-load-1-mass")` is the original `0.5` kilogram measurement, and `get("obs-material")` is the original observation.
- Projection equality. Each query in section 11.2, before and after the correction where section 11.3 says the view changes, equals the schema in section 9. The statement is the prose constant. `Q-inventory` cites the relationship on the inventory balance trace. `Q-material` cites `req-material` and does not cite the occupancy relationship.
- Alpha 0.3 compatibility. The test passes `result.view` only. It calls `audit_controller_view`, then `select_one`. For the initial inventory and material views it calls `plan_views` in the fixture's predefined order, `validate_plan`, and `execute_plan` on a candidate prepared by `retain_frozen_procedures`. It calls `consider_later_view` with the post-correction material view. It does not pass the trace, the query, or the store.
- Preservation of awkward records. `Q-missing` yields `abstain` / `incomplete_measurement`. `Q-both` yields `abstain` / `contradictory_records`. `Q-stale` yields `refuse` / `stale_evidence`. `Q-unknown` yields `abstain` / `conflicting_units`. `Q-mixed` yields `abstain` / `contradictory_records`. `Q-dup` yields `abstain` / `identity_conflict`. `Q-material` before and after both yield `execute` / `accommodation`. The post-correction review yields `plan_still_supported` and `plan_revised` false, and `executed_during_review` is false.
- Whole-plan preflight stays the existing one. On a candidate that has retained the count and has not retained the sum, `plan_views` of the projected inventory view and then the projected material view, followed by `execute_plan`, invokes nothing, including the inventory step.
- Budget class caps and budget usage are different checks. The class attributes stay `Budget.max_episodes == 64`, `Budget.max_procedures == 8`, `Budget.max_parameter_slots == 4`, `Budget.max_design_rows == 32`, and `Budget.max_constructor_trials == 4`. `Budget.snapshot()` in `prototypes/architecture_alpha/system.py` returns usage counters only: `episodes`, `procedures`, `slots`, `design_rows`, `fits`, and `constructor_trials`. It does not include the `max_*` attributes. A new `Candidate` already counts the three registry primitives `min`, `max`, and `sub`. `retain_frozen_procedures` then retains the frozen count and sum, so `candidate.budget.snapshot()` after that call is `{"episodes": 0, "procedures": 5, "slots": 0, "design_rows": 0, "fits": 0, "constructor_trials": 0}`. That is the `HELD` dict in `tests/test_architecture_alpha_0_3_fixture.py`. `append`, `derive_current`, and `project_controller_view` leave every field of that dict unchanged, including `procedures`.
- The controller return has no `completed_task` field. The test does not add one. The test does not set `architecture_improvement_claimed`. The test writes no file under `experiments/` or `logs/` and imports no seed stream and no result writer.

The test layer may know, outside the store, that the frozen sum of values strictly greater than zero on `(0.5, 0.5, -0.5)` is `1.0` kilogram. That number is not written into the store, the query, the view, or the trace. This specification does not record an expected output for the post-correction masses. A test that compares an execution number computes the comparison in the test.

`select_one` on the inventory view, when the decision is `execute`, copies the seven in-batch masses and does not copy `bin-held`. That tuple is the input filter in `planning.py` (`_masses_from_view`). It is not an expected count stored in the environment.

The test does not divide a time by a count of completed tasks.

## 13. API and interface changes

Alpha 0.3's public functions do not change. `audit_controller_view(view) -> None`, `select_one(view)`, `plan_views(views)`, `validate_plan(system, plan, evaluator)`, `execute_plan(system, plan, evaluator)`, and `consider_later_view(system, executed, later_view)` keep their signatures. `prescribe(view)` stays frozen. `environmental_view` stays the Alpha 0.3 helper it is.

The new surface, authorized only by a later approval, is `EnvironmentStore.append`, `EnvironmentStore.get`, `EnvironmentStore.log`, `derive_current`, and `project_controller_view`, as specified in sections 4 and 9. `append` returns the stored record including the assigned `observation_order`. `get` raises `StoreIntegrityError` for an unknown id. `log` returns the admitted records in append order, including superseded records.

No function in the new package takes a scorer, a procedure name, or an expected output. No function writes a controller result back into the store.

## 14. Resource considerations

The specified initial log holds 54 records. After the correction it holds 56. That count is the size of the example. It is not a measurement of capacity, and it is not evidence that the design scales.

Alpha 0.3 already records `wall_time_ns` and `process_time_ns` around the whole fixture run, plus counters for selections, executions, retrievals, memory reads, and memory writes (`run_fixed_fixture` in `fixture.py`). The review's section 9 records what that fixture does not collect: per-boundary time, resident set size, and a separation between audit, prescription, approval, and the call. E266 through E274 recorded a process RSS. The Alpha 0.3 fixture does not. Those experiments used no GPU. This specification adds no GPU work. Absence of a GPU call is not a measurement of CPU efficiency.

Measurements not yet collected, and not collected by writing this document:

| Measurement | Boundary |
| --- | --- |
| Wall time and process time | `append`, `derive_current`, `project_controller_view`, `audit_controller_view`, `select_one`, `plan_views`, `validate_plan`, `execute_plan`, `consider_later_view` |
| Resident memory | The process, around the fixture, if the host exposes a resident-set reading |
| Record count | `len(log)` before the correction, after the correction, and the count of superseded ids |
| Projection cost | Time and the number of records visited to build one view and one trace |

A later test may record those numbers beside the correctness checks. It does not fold them into a score. It does not compute a quotient of time over completed tasks. It states no service-level objective. This specification states none. The class caps bound a `Candidate`. They do not show that the architecture remains cheap when entities or plan length grow. A small fixture does not demonstrate scalability. There is no concurrency in this design. Nothing in the first implementation schedules idle time.

The store is the first structure on this path whose record count can grow with entities rather than with the five-procedure registry the Alpha 0.3 snapshot retains after setup. This document does not claim that growth has been measured.

## 15. Implementation options

Two stores can hold the same records. The projection seam is the same in both: a pure function from a log and a query to a view and a trace. Alpha 0.3 stays a caller of that view.

### 15.1 Option 1 — typed in-memory append-only store

Records are Python values in a list. `append` checks integrity and assigns `observation_order`. `derive_current` scans the list. `get` scans or uses a dict index that is rebuilt only from the list. Process exit drops the log. No file is opened. No SQLite connection is opened. `CognitiveRuntime` is not constructed.

### 15.2 Option 2 — persistent structured store

The same record kinds are rows in a database file, with a transaction per append and a durable order column. Current state remains a pure function of the committed rows, not an updatable current-state table that forgets history. SQLite is the engine `CognitiveRuntime` already uses for a different schema. This option does not reuse that schema and does not open the runtime database. It adds a file, a journal, a migration story, and crash recovery. It is the store that can still answer `get("prop-load-1-mass")` after the process has exited.

### 15.3 Comparison

| Axis | In-memory append-only log | Persistent structured store |
| --- | --- | --- |
| Complexity | One list, typed drafts, two exceptions. No schema migration. | Tables, transactions, file lifecycle, and a migration for every header change. |
| Retrieval | A linear scan of 56 fixture records, or a dict built from that list. Sufficient for the specified queries. | Indexes help when the log is much larger than this fixture. This fixture does not show that need. |
| Memory | Every record, including superseded rows, stays resident until the process drops them. | Rows can leave RAM. A current-state scan still has to see history if derivation is pure. |
| Integrity | Unique ids and legal `supersedes` links are enforced in `append`. The log dies with the process. Integrity is not truth. | The same logical checks, plus a durable commit. A committed false mass is still a false mass. |
| Change management | A correction is an append. The code has no update path to misuse. | A correction is still an append. The extra work is keeping migrations from becoming an update path that rewrites history. |
| Portability | The Python process is the only dependency. | A database file moves between machines and adds a native library and a file format. |
| Constrained hardware | No WAL, no file, and a few dozen small records for the specified fixture. | A file and a journal are extra cost on a machine that does not need the log after exit. `CognitiveRuntime` already pays that cost for a different store. |
| Integration with Alpha 0.3 | `project_controller_view` returns a dict. Alpha 0.3 functions are imported and not edited. | The same dict crosses the same boundary. The database lifecycle is new work the Alpha 0.3 fixture does not have. |

### 15.4 Recommendation

Use the typed in-memory append-only store. It is the smallest design that meets the record, provenance, current-state, and projection requirements. Current state stays a pure function of the list. Alpha 0.3 stays behind the view.

The persistent store becomes the implementation to write when records must survive process exit. Survival across exit is the condition that forces it. The in-memory fixture does not demonstrate scalability, durability, or concurrent readers.

A third candidate, keeping hand-authored views and not building a store, leaves the structural bottleneck named in review section 11 in place. Option B from review section 12, a replacement plan after invalidation, remains deferred until a store can show a change without a new hand-written plan. This specification does not choose Option B.

## 16. Recommended implementation path

A later approval would have to authorize code before any of this is built. The path that approval would be authorizing is:

1. Add `prototypes/architecture_alpha_0_4/` with the in-memory store and `derive_current`.
2. Add `project_controller_view` in that package. The module imports neither `prescribe` nor `CognitiveRuntime`.
3. Add the fixture that appends section 11 and calls `audit_controller_view`, `select_one`, `plan_views`, `validate_plan`, `execute_plan`, and `consider_later_view` on `result.view` only.
4. Record the measurements in section 14 beside those checks, without a quotient and without `architecture_improvement_claimed`.

The new package calls existing Alpha 0.3 public functions. It does not modify the Alpha 0.3 modules to make a projection pass. It does not modify frozen Alpha. The PR sequence in section 19 is that path, split into reviewable changes. None of those PRs is authorized by this document.

## 17. Explicit limitations

This design does not yield general world understanding. The store holds the entities and assertions the fixture appends.

It does not autonomously discover physical relationships. The occupant relationship is appended. The inventory and material triples are copied out of requirement records by a predefined projection rule. `RULE` in `operation_selection.py` remains the predefined map from those triples to procedure names. The store does not learn that map.

It does not adapt plans. `consider_later_view` still sets `plan_revised` false. A mass correction is visible to a later projection and is not pushed into an earlier step's deep-copied observation.

It adds no new computational capability. The count and the sum stay the frozen procedures. No grammar changes. No parameter slot is fitted. No chunk is learned. Empty evidence is not given a new proposer.

It is not an accepted architecture. The 239 Stage 7 tests remain implementation verification of Alpha 0.3. A future projection test would be implementation verification of this store. Neither is architectural acceptance, and this document does not set `architecture_improvement_claimed`.

The lexical auditor remains a denylist over one object. The allow-list is the schema in section 9. Together they still do not police every external variable in the test process.

The in-memory log is lost on process exit. Fifty-six records do not measure scale.

### 17.1 Deferred work

The following are out of scope. They are not open choices about the data model in this specification.

- Persistence across process exit, which is the condition that would later force option 2.
- Successor-plan generation after invalidation.
- Grammar expansion, additional parameter slots, and a new reduction.
- Learning a relationship or learning the accommodation map.
- Joining `CognitiveRuntime` or sharing its SQLite file.
- Confidence scores, probabilities, and evidence-quality scores.
- A clock richer than the validity label `prescribe` already compares to `current`.
- A fourth loop, a universal controller, or a change to the three-loop scaffold.
- Changing the class caps of 64 episodes, 8 procedures, 4 parameter slots, 32 design rows, and 4 constructor trials.
- Registering E275, drawing a seed stream, or writing a result JSON file.

## 18. Rollout

This document authorizes no implementation, no feature flag, and no experiment registration. Alpha 0.3 continues to run exactly as it does now, because no Alpha 0.3 file changes.

If a later approval authorizes the package in section 19, rollout is the addition of that package and its new tests. There is no flag inside `prescribe`. Rollback of that future package is deletion of `prototypes/architecture_alpha_0_4/` and its new tests. The frozen modules and the Alpha 0.3 package remain the integration reference either way.

Risks during that future rollout are the rows in section 10. The mitigation is the test list in section 12, run before any claim that a later decision read an earlier write. The observable that would support that narrower claim is: the post-correction projection's load-1 mass is `2.0`, the original `0.5` record is still addressable, and `consider_later_view` on the new view does not invoke a procedure. That observable is not adaptive replanning and is not an accepted architecture.

## 19. Open questions

None. The data-model choices this specification depends on are closed in the decisions below. Work that would come afterward is listed under Deferred work. It is not an undecided alternative for this store.

## 20. References

- `docs/PROJECT_OBJECTIVE.md`. Governing aim and the statement that the three-loop description is a scaffold. Biology is a source of ideas, not a blueprint.
- `docs/ALPHA_0_3_ARCHITECTURE_REVIEW.md`, sections 2, 3, 11, 12, and 13. Structural bottleneck, component inventory, Option A, and the request for a store-and-projection specification. Commit `514a2e28ea0ed301cca99790cdb21fdc9f8a782f`.
- `docs/ALPHA_0_3_SPEC.md`. SHA-256 `65f83180c5da5e75f4d396b1c92293e87b91df740f2155d33bff3d55bf9eb238`, 84835 bytes. Unchanged by this document.
- `prototypes/architecture_alpha_0_3/audit.py`. `audit_controller_view`, `normalize_field_name`, `ControllerViewError`, `VIEW_FORBIDDEN`.
- `prototypes/architecture_alpha_0_3/planning.py`. `select_one`, `plan_views`, `validate_plan`, `execute_plan`, `consider_later_view`.
- `prototypes/architecture_alpha_0_3/fixture.py`. `environmental_view`, `inventory_observation`, `material_observation`, `INVENTORY_MASSES`, `MATERIAL_MASSES`, `_STATEMENT`, `missing_later_capability`.
- `prototypes/architecture_alpha/operation_selection.py`. `FORBIDDEN_KEYS`, `INVENTORY`, `MATERIAL`, `RULE`, `DIMENSION`, `prescribe`, `_count_gt0`, `_sum_gt0`.
- `prototypes/architecture_alpha/system.py`. `Budget` class caps.
- `src/aia_research/runtime.py`. `CognitiveRuntime` SQLite observations. Not an import source for this store.
- Stage 7 implementation commit `0279c5156908bb7bbc5a4d4db8e44bfedc59ad12`. Full suite at that stage: 239 passed, as implementation verification.

## Key Decisions

1. The store holds entities, properties, relationships, requirements, and observations. It does not hold procedure names, expected outputs, scorer records, or `required_operation`. The occupant relationship is `occupant_of_one_storage_position`. It is not a count.
2. Original observations stay addressable. A correction appends a new record whose `supersedes` tuple names the earlier record. Current state is `derive_current` of the whole log. History is `get` on the old id. The old validity label is not rewritten.
3. Admission accepts contradictory and missing records and does not repair them. Two current assertions of identity `dup-1` with masses `1.0` and `3.0` project as two objects with that identity. `prescribe` abstains with `identity_conflict`. There is no special-case controller path.
4. Absence is a record, or the lack of a current mass record, and it projects to `mass_kg: None`. Zero stays the float `0.0`. The store does not restate the frozen strict comparison `> 0.0` as a discovered fact.
5. Every record carries `record_id`, `source_id`, an append-assigned `observation_order`, an optional caller label, a unit when it has a quantity, a validity label, and `supersedes` when it corrects an earlier record. No confidence, probability, or evidence-quality score is stored. Integrity is not truth.
6. The fixture uses validity labels `current` and `not_current` only. `current` is copied through to `downstream.epoch`. Any other single-requirement label is copied through as that epoch string. `not_current` therefore refuses as `stale_evidence`. Object epoch may carry the mass record's label. `prescribe` ignores object epoch. Tests of stale behavior use `downstream.epoch`.
7. `project_controller_view` returns `view` and `trace`. Only `view` is passed to Alpha 0.3. The trace maps each store-backed field path to record ids. It holds no expected output, procedure name, or scorer dictionary.
8. Projection is deterministic. The query names entity identities and requirement record ids and is not placed inside the view. Plan order is the order in which the fixture passes views to `plan_views`. That order is predefined.
9. Mass properties use unit `kilogram` and project into `mass_kg`. Requirements keep their own unit. Kilograms are not converted into positions. Equal numbers with different units are not treated as the same quantity. Non-kilogram masses become `mass_kg: None` without conversion, and the trace still cites the record.
10. `req-unknown` projects to `(material_load, position, add_mass_each)`. Alone, that view is left for `prescribe` to abstain with `conflicting_units`. Mixed with `req-material`, it is left for `prescribe` to abstain with `contradictory_records`. The projection does not intercept either case.
11. The first implementation is the typed in-memory append-only store. A persistent store is specified as option 2 and is not the first implementation. The condition that would force it is survival of records across process exit. The 56-record fixture is not a scalability result.
12. The fixture in section 11 is the test surface: inventory and material projections, the load-1 correction from `0.5` to `2.0` with the original record retained, plus a missing in-batch mass, both current requirements in one scope, and `req-material-stale`. Expected outputs stay in the test. `architecture_improvement_claimed` is not set. No quotient of time over completed tasks is specified.
13. The inventory occupancy relationship may appear in the trace as support for the inventory balance. That citation is a predefined projection rule. The balance is copied from `req-inventory`. The relationship does not select a procedure and does not derive the accommodation map.

## PR Plan

None of the following pull requests is authorized by this document. A later approval would have to authorize each one before it is opened. Future code belongs in a new package, `prototypes/architecture_alpha_0_4/`, which calls the existing Alpha 0.3 public functions. No pull request below modifies `prototypes/architecture_alpha_0_3/`, `prototypes/architecture_alpha/`, `src/aia_research/runtime.py`, `docs/ALPHA_0_3_SPEC.md`, `docs/ALPHA_0_3_ARCHITECTURE_REVIEW.md`, the research paper, experiment records, or decision records. No pull request adds a fourth loop, a universal controller, E275, a result JSON file, or a seed stream.

### PR 1 — In-memory append-only environmental store

- Components: `prototypes/architecture_alpha_0_4/__init__.py`, `prototypes/architecture_alpha_0_4/store.py`, and a new test module `tests/test_architecture_alpha_0_4_store.py`.
- Dependencies: none on the projection. The store module does not import `prescribe`, Alpha 0.3, or `CognitiveRuntime`.
- Description: Typed observation, entity, property, requirement, and relationship records; `append`, `get`, and `log`; `StoreIntegrityError`; `derive_current`. Tests cover admission of contradictory and missing records, rejection of duplicate record ids and of procedure-identifier strings, and addressability of a superseded mass.

### PR 2 — Controller-view projection and trace

- Components: `prototypes/architecture_alpha_0_4/project.py` and a new test module `tests/test_architecture_alpha_0_4_project.py`.
- Dependencies: PR 1.
- Description: `ProjectionQuery`, `project_controller_view`, `ProjectionError`, the view allow-list, and the field trace. Tests compare projected views with the schema in this specification and call `audit_controller_view` on the view only. The trace is not passed into the auditor. `project.py` does not import `prescribe`.

### PR 3 — Specified fixture against frozen Alpha 0.3 functions

- Components: `prototypes/architecture_alpha_0_4/fixture.py` and a new test module `tests/test_architecture_alpha_0_4_fixture.py`.
- Dependencies: PR 2. Calls `audit_controller_view`, `select_one`, `plan_views`, `validate_plan`, `execute_plan`, `consider_later_view`, and `retain_frozen_procedures` from Alpha 0.3 without editing those modules.
- Description: Append the section 11 log, project the queries before and after the load-1 correction, and run the section 12 checks. Plan order is the fixture tuple `(inventory view, material view)`. The post-correction path calls `consider_later_view` and does not build a replacement plan. No result JSON and no seed stream.

### PR 4 — Resource readings beside the fixture

- Components: extensions to `prototypes/architecture_alpha_0_4/fixture.py` and `tests/test_architecture_alpha_0_4_fixture.py`.
- Dependencies: PR 3.
- Description: Record per-boundary wall and process time, log length, superseded-record count, and resident memory when the host exposes it. Keep those numbers beside the correctness results. Do not compute a quotient of time over completed tasks. Do not set `architecture_improvement_claimed`. Do not write under `experiments/` or `logs/`.
