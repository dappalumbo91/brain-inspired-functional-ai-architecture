# Architecture Alpha 0.3 — Synthesis and Integration Specification

| Field | Value |
|---|---|
| Author | Damian Arthur Palumbo |
| Date | 2026-12-26 |
| Status | Draft |
| Track | Track A candidate specification. Not an accepted architecture. |
| Scope | Specification only. No Python, no result JSON, no official stream, no new experiment id. |

## Overview

E274 is frozen and published. It is the first comparison in this sequence in which Architecture Alpha selected between two genuinely different computational operations, strict counting and strict thresholded summation, rather than between two versions of the same counting operation. The comparison flag on that bench is true. That flag is not acceptance of an architecture. A collection of successful demonstrations is not an integrated intelligence architecture. This document does not claim general intelligence, general semantic understanding, biological correspondence, or an accepted architecture. `architecture_improvement_claimed` stays false for every frozen comparison, including E274, even where a comparison boolean is true.

Individual capability experiments are paused. This specification does not register a successor experiment, does not assign a seed stream, and does not assign a decision-log number. The next development effort is a synthesis phase. It turns mechanisms that already exist in the Architecture Alpha prototype into explicit component contracts and into testable interactions among those components. The six named pieces are components, not additional master loops: environmental representation, memory, a capability registry, selection and planning, execution and verification, and development and learning.

Alpha 0.3 stays outside the research runtime. The three loops in `src/aia_research/runtime.py` remain a scaffold. No fourth loop is added. The first implementation work, after this specification is accepted, adds a sibling prototype package that imports frozen symbols and does not edit them. An illustrative multi-step scenario is specified as a later integration fixture. This document does not implement that scenario.

## Background and Motivation

### Two tracks, three layers

`docs/PROJECT_OBJECTIVE.md` (D-038) separates Track A, candidate architecture, from Track B, questions that can change a design choice. Biology is a source of ideas, not a blueprint. The current three-loop description is a conceptual scaffold. No shared field, coordinator, combiner, filter, provenance authority, or inhibition rule has been accepted. RQ-002 and RQ-003 stay open. They are questions, not modules.

Three code layers must not be collapsed.

**A. Research runtime.** `CognitiveRuntime` in `src/aia_research/runtime.py` is the scaffold the three activities execute. `docs/CAPABILITY_EXPANSION.md` names those activities acquisition, processing, and control. They are not a fourth loop. In code they are `observe` and `retrieve` (what becomes available), `remember` and `predict` (how it is stored or transformed), and `propose_action`, `grant`, `execute`, `propose_learning`, and `approve_learning` (what may commit). `approve_learning` rejects `approver_id == proposed_by`. `WorkingState` takes `capacity` and defaults it to 32. That 32 is the default argument on `CognitiveRuntime` and on `WorkingState.__init__`, not a constant inside the class. None of these methods import `architecture_alpha`. The runtime SQLite tables (`observations`, `episodic`, `predictions`, `proposals`, `grants`, `outcomes`, `learning_candidates`, and `events`) are not the Alpha registry. `events` is created in `CognitiveRuntime.__init__` beside the other seven. `src/aia_research/cli.py` can launch one-shot writers and `alpha-milestone`. Those commands are not the three loops. `alpha-milestone` imports `architecture_alpha.milestone.run_comparison`, prints a report, and does not write an experiment result (`docs/ARCHITECTURE_BLUEPRINT_ALPHA.md`).

**B. Architecture Alpha prototype.** `prototypes/architecture_alpha/` is a candidate, not the research runtime and not an accepted architecture. `prototypes/architecture_alpha/__init__.py` states that and exports only `run_comparison`. The modules that exist, and that this phase must not edit, are `system.py`, `grammar.py`, `e265.py`, `e266.py`, `evidence_gate.py`, `objective_relevance.py`, `capability_selection.py`, `setpoint_transfer.py`, `threshold_sum.py`, `operation_selection.py`, plus `e264.py`, `integrated.py`, `transfer.py`, and `milestone.py`. Later pull requests may add new modules that import frozen symbols. They must not modify those files.

**C. One-shot writers and frozen results.** Writers under `src/aia_research/*_round.py` import the matching prototype module and write `experiments/E267` through `experiments/E274` once. `docs/DECISION_LOG.md`, `docs/ARCHITECTURE_CHANGELOG.md`, `docs/EXPERIMENT_REPORTS.md`, `docs/KNOWN_LIMITATIONS.md`, and `docs/PROJECT_OBJECTIVE.md` record the outcomes. This phase does not rewrite D-044 through D-062, does not insert an archive digest, and does not redraw an official stream. `docs/KNOWN_LIMITATIONS.md` records E264 through E269 and does not contain E270 through E274. Those four live in the result JSON, the experiment report, and D-054 through D-062. `docs/ARCHITECTURE_CHANGELOG.md` states that each of E267 through E274 installed nothing and left the three loops as a scaffold.

### What the frozen comparisons actually showed

Class caps on `Budget` in `prototypes/architecture_alpha/system.py` are unchanged and stay unchanged unless a later, separate decision says otherwise: `max_episodes = 64`, `max_procedures = 8`, `max_parameter_slots = 4`, `max_design_rows = 32`, `max_constructor_trials = 4`.

`Registry.retain` requires an `Approval` whose token is the calling `Evaluator`'s private token. On success it stores `Procedure(capability, procedure.function, "constructed")`: the registry key becomes the capability name and the function object is the approved callable. If the key is already present, `retain` returns without replacing it. `force_unapproved` exists on `Registry` and is reached only from `Candidate.develop` and `Candidate.search_extensions` when `self_approve` is true. It must not appear in new experiment or integration source. `Candidate()` defaults are `persistent_parameters=True`, `constructor=True`, `self_approve=False`, `single_slot=False`, `remember_episodes=True`. `session_break` clears `ParameterMemory` only when `persistent_parameters` is false. It does not drop the registry or the episode rows.

`ParameterMemory.fit` is ordinary least squares of an intercept and one slope (`prototypes/architecture_alpha/system.py`). It is not a threshold binder. E272's tested mechanism, `setpoint_transfer.propose_parameterized` and `e266._procedure`, builds a temporary `Procedure` whose closure captures one `ThresholdTree.pivot`. A closed-over pivot is not a free parameter. `docs/EXPERIMENT_REPORTS.md` records that reading for E272. The setpoint modules call `predict_affine` only as a prefix interference check. They do not call `ParameterMemory.fit` to store the pivot. Alpha 0.3 must not be designed as if `ParameterMemory` already binds thresholds.

E273 acquired and reused an existing, predefined strict sum of values greater than zero. It did not invent a new reduction and did not learn when summation is appropriate. `grammar.PREDICATE_NAMES` is `("gt0", "lt0", "eq0", "ne0", "gt1", "lt1")`. There is no inclusive predicate. The G1 fold `fold:gt0:add:keep` matches the task and is not searched (`threshold_sum.py` module docstring; `schema_inspection`). The scored proposer is `e266.propose_fresh`, which reads training rows only. Official result file `experiments/E273/result.json`, SHA-256 `ace3f23195cb12b31506250229478db9d304fc145f001432f5262e44c90eb4e5` (981196 bytes, recomputed from the file). Persistent construction completed 120 held-out sums in 80 trials. Fresh construction also completed 120 with the same 80 trials, so persistence did not outperform fresh construction (`construction_advantage_over_fresh` is false). The count control executed 120 times with 38 numerical coincidences (`sufficient_row_count_alias`) and 82 numerically wrong outputs (`sufficient_row_count_substitution`). Those coincidences are not successful summation. `operation_selection_claimed` is false. `architecture_improvement_claimed` is false.

E274 selected between already-approved `threshold:count:gt:0` and `threshold:sum:gt:0` using the predefined accommodation map `RULE` in `operation_selection.py`, not an operation name in the request. Official result file `experiments/E274/result.json`, SHA-256 `d61fdda64a14367d66b864ee293bd9488656f4f5768012d6f688d785dba545af` (2488388 bytes, recomputed from the file). The evidence selector completed 160 tasks (80 inventory counts and 80 material sums), with 0 incorrect executions, 100 correct abstentions, and 20 correct refusals. The shuffled arm completed 0 nominal tasks and followed the attached evidence (`follows_attached_rule` 280). Request-only executed 0. Fixed count and fixed sum each completed 80 and recorded 180 incorrect executions. No construction ran during scored tasks (`trials` 0). The map from downstream physical facts to the stored procedure was predefined (`experiments/E274/result.json` field `predefined`, and `RULE = {INVENTORY: COUNT_NAME, MATERIAL: SUM_NAME}` in `operation_selection.py`). Alpha did not discover the relationship between storage positions and counting, or between accumulated mass and summation. A numerically identical scalar with the wrong dimension is still incorrect (`_row_from_outcome`: completion requires the required procedure, a numeric match within `1e-8`, and the matching dimension). Forbidden controller fields are `FORBIDDEN_KEYS`: `required_operation`, `correct_operator`, `expected_procedure`, `operation_type`, `aggregation`, `task_answer`, `expected_output`, `hidden_label`, `scorer_metadata`. `selector_improves_on_fixed_and_shuffled` is true. `architecture_improvement_claimed` is false. `general_semantic_understanding_claimed` is false. `new_reduction_invented` is false.

E267 through E272 remain frozen. Their scores are not restated here. The reports record `architecture_improvement_claimed` as false on each of those benches. E272 binds temporary callables to observed numbers. E271 selects or constructs either counting direction (`capability_selection.select_capability`). E270 (`objective_relevance.assess_objective`) and E269 (`evidence_gate.verify_applicability`) are applicability checks. None of those modules is edited by this phase.

### Capability inventory

Status is one of: shared reusable code; experiment-local demonstration; frozen result only; not engineered. "Research runtime imports it" means `CognitiveRuntime` or another module on the observe/predict/execute path imports the symbol. One-shot writers are not that path.

| Capability | Status | Module and entry | Research runtime imports it | Specific limit |
|---|---|---|---|---|
| Persistent memory | shared reusable code | `system.py`: `Candidate`, `Registry.retain`, `EpisodicMemory.add`, `ParameterMemory`, `Candidate.session_break` | No. `CognitiveRuntime.remember` is a separate SQLite table. | Caps stay 64 episodes, 8 procedures, 4 slots, 32 design rows, 4 constructor trials. `session_break` clears parameters only when `persistent_parameters` is false and does not drop the registry. Episodes are `(family, Example)` rows with nearest-neighbor lookup. There is no relational or consolidated store. |
| Procedure construction | shared reusable code | `e266.propose_fresh`; `grammar.closed_grammar` and `grammar.extension_catalog`; `Evaluator.approve`; `Registry.retain`. Callers include `Candidate.develop`, `Candidate.search_extensions`, `threshold_sum._construct`, `setpoint_transfer.propose_parameterized`. | No. | At most 4 constructor trials. Predicates are `gt0, lt0, eq0, ne0, gt1, lt1`. No inclusive predicate. `fold:gt0:add:keep` is not searched. E273 did not invent a reduction. Persistence did not outperform fresh construction. E274 does not construct during scored tasks. `self_approve` stays false. |
| Parameter adaptation | experiment-local demonstration | `setpoint_transfer.propose_parameterized`, `setpoint_transfer._count_program`, `e266._procedure` (closure over `ThresholdTree.pivot`) | No. | The tested mechanism closes over one observed numeric pivot. That pivot is not a free parameter and is not a `ParameterMemory` slot. `ParameterMemory` remains an affine slope/intercept store. Generic threshold binding is not engineered. |
| Applicability verification | experiment-local demonstration | `evidence_gate.verify_applicability` and `_invoke_gated`; `objective_relevance.assess_objective` and `_invoke_objective` | No. | The E269 verifier reads the approval contract and the observation record. It does not read the request. It does not detect a hidden label that names the other count. E270 compares a numeric side with a stored descriptor and does not parse task prose. E274 does not call either function. Its gate is `prescribe`. |
| Capability selection | experiment-local demonstration | `operation_selection.prescribe` and `_selector_outcome`. Earlier and separate: `capability_selection.select_capability`, `setpoint_transfer.select_parameterized`. | No. | E274 chooses between two already-approved procedures by a predefined map from accommodation triples. The selector input does not include the request, an operation name, or the scorer block (`_view_for`, `audit_view`, `_data_flow`). The comparison flag is true and `architecture_improvement_claimed` is false. The relationship was not discovered. The selector executes one procedure, not a sequence. |
| Execution validation | experiment-local demonstration | `operation_selection._execute_selected` and `_row_from_outcome` | No. | The external scorer separates completion, incorrect execution, dimensional mismatch, numerical coincidence, abstention, and refusal. The controller does not see `task["scorer"]`. Closed-loop checking — observe the world's consequence, detect that the plan is no longer appropriate, and respond — is not engineered. |

### Environmental relationships are local to one file

No shared environment object exists.

| World | Where it lives | What is local |
|---|---|---|
| E274 resource batch | `operation_selection.py` | Objects (`identity`, `mass_kg`, `in_batch`), downstream `{epoch, balances}` of `(quantity, unit, transition)`, `RULE`, dimensions `object` and `kilogram`, request text held off the selector view, scorer block held off the view. `generate_case` raises on stream 274 and on `PRIOR_STREAMS`, and any other stream still runs `_generate`. Alpha 0.3 calls neither function. |
| E273 sum rows | `threshold_sum.py` | Alphabet, lengths, and labels from `_sum_gt0`. The task sentence is not an input to `propose_fresh`. |
| E272 setpoints | `setpoint_transfer.py` | Fact packets `{setpoint, reading, planted_label}` and probe sequences. |
| E271 counts | `capability_selection.py` | Fixed probes, setpoint 0, generic versus misleading requests. |
| E270 side check | `objective_relevance.py` | `POLICY` identity `side_of_setpoint` and fact packets. `assess_objective` does not parse prose. |
| E269 records | `evidence_gate.py` | Instrument, epoch, seal, and the approval contract. |
| E268 descriptors | `transfer.py` | Request fields `schema`, `direction`, `pivot`. `_descriptor_match` is an operation-shaped key. A lying request with that shape was applied. This is not the E274 selector and must not become an operator-name retrieval key in 0.3. |
| E267 bench | `integrated.py` | Problem `view` kinds `count`, `compose`, `recall`, `min_recall`, `unfamiliar`, with `secret_labels` used only to build approval rows inside the experiment driver. |

The research runtime's `observe` payload is an untyped dict. It does not represent these worlds.

### What no current controller does

`integrated.solve_problem` can run a predeclared trace for one problem kind. The trace is chosen by `view["kind"]` before execution, and the function does not change the remaining steps. Kind `compose` does read each count output and passes that number to `Candidate.predict_affine`. Kind `min_recall` feeds the recalled episode value into the primitive `min`. Both consume the previous step's number inside a trace fixed by `view["kind"]`. Neither compares that number with a hidden label, and neither drops or replaces a later step because of it. `MAX_STEPS` is 6. That is not a planner over an open set of approved procedures, and it is not plan revision.

`operation_selection._selector_outcome` calls `prescribe` once and `_execute_selected` once. If `prescribe` sees two different known triples in one downstream record, it abstains with `contradictory_records`. It does not sequence both procedures. If the selected key is missing, `_execute_selected` returns `unavailable` and does not call the other procedure.

No controller observes the post-execution world and changes its plan. No controller transfers a retained experience to a structurally different later problem. E268 can reuse a count under a new context name when schema, direction, and pivot match, including on a lying request. E273 can reuse the same sum on a longer vector, and fresh construction matched that reuse. E274 applies a map that was written in advance. Structurally different transfer, plan revision, and multi-procedure planning are not engineered.

## Goals and Non-Goals

### Goals

- Define a contract for each of the six components: inputs, outputs, forbidden inputs, and which frozen symbols it may call.
- Define the interactions, including where today's code stops.
- Keep approval, refusal, abstention, completion, dimensional mismatch, and numerical coincidence distinct.
- Keep resource counters distinct from correctness.
- Specify how a later multi-step scenario would be tested, including pass conditions, confounds, and exclusions, without an experiment id, a seed stream, or a decision-log number.
- Leave frozen modules, frozen result bytes, D-044 through D-062, and published archives unchanged.

### Non-goals

- Registering or recommending a next official experiment.
- Installing Alpha, or any new coordinator, into `src/aia_research` paths that `CognitiveRuntime` executes.
- Adding a fourth loop, a shared field, a universal combiner, a graph, a route, a filter, a provenance coordinator, or an inhibition module.
- Editing `evidence_gate.py`, `transfer.py`, `integrated.py`, `e266.py`, `e265.py`, `system.py`, `objective_relevance.py`, `capability_selection.py`, `grammar.py`, `setpoint_transfer.py`, `threshold_sum.py`, or `operation_selection.py`.
- Expanding `PREDICATE_NAMES`, searching `fold:gt0:add:keep` as if it were a new operator, or inventing an arithmetic primitive.
- Adding an operator-name retrieval key. E268's descriptor match stays frozen and is not the 0.3 lookup path.
- Changing a class cap. A cap change needs its own decision and is out of scope.
- Claiming that the predefined accommodation map was discovered, that E273 invented a reduction, that persistence beat fresh construction, that a numerical coincidence is success, or that E274 is general semantic understanding.
- Setting `architecture_improvement_claimed`, `general_semantic_understanding_claimed`, or `new_reduction_invented` to true.
- Setting `Candidate.self_approve` to true, calling `force_unapproved`, or silently rebuilding a failed candidate.
- Rewriting official streams or publishing an archive.

## Proposed Design

### Placement

Alpha 0.3 is a new sibling package, `prototypes/architecture_alpha_0_3/`, imported as `architecture_alpha_0_3` when `prototypes` is on `PYTHONPATH`. It is not created by this specification. It is not imported by `CognitiveRuntime`, by `src/aia_research/pipeline.py`, or by `architecture_alpha/__init__.py`. Putting it inside `prototypes/architecture_alpha/` would load the frozen package `__init__` and would make new files look like edits to the frozen candidate. That placement is rejected in Key Decisions.

The package composes frozen callables. It does not copy their bodies. Allowed imports:

| Frozen symbol | Used for |
|---|---|
| `system.Candidate`, `Evaluator`, `Approval`, `Registry`, `Example`, `Procedure`, `Budget`, `BudgetError`, `PermissionError_` | Memory, approval, caps. |
| `system.ParameterMemory` | Assertion only: the integration fixture must not call `fit` to store a threshold. |
| `e266.ThresholdTree`, `e266._procedure` | Build the two already-approved callables. Do not reimplement the closure. |
| `e266.propose_fresh` | Development fixture only, and only as `propose_fresh(())`. |
| `operation_selection.prescribe`, `audit_view`, `FORBIDDEN_KEYS`, `COUNT_NAME`, `SUM_NAME`, `DIMENSION`, `COUNT_APPROVAL`, `SUM_APPROVAL` | Single-record rule. `audit_view` is an extra report, not the reject path. |
| `grammar.PREDICATE_NAMES` | A test that the predicate tuple is still the six strict names. |
| `evidence_gate.verify_applicability` | Optional later call, unchanged, only when a fixture supplies a contract and an observation record. Not required for the first fixture. |

Not allowed in the new package or in its tests: importing a one-shot writer, calling an official entry point, reading `experiments/E266` through `experiments/E274` in order to rescore them, and any call to `operation_selection.generate_case` or `operation_selection._generate`, whatever stream integer is passed. `generate_case` raises only for stream 274 and `PRIOR_STREAMS`. Any other id still draws official-shaped tasks, including the scorer block. A hand-written case list is the only legal source. `_shared_prefix` and `operation_selection._prepare` are both forbidden. `_prepare` calls `_shared_prefix`, which fits two affine families, retains `range` through `Candidate.develop` at a historical cost of two trials, and then assigns `budget.constructor_trials = 0` (`e266._shared_prefix`). After that reset, a check that trials equal 0 still passes, while procedures, episodes, slots, design rows, and fits do not match the 0.3 setup budget. Official E274 arms end at 6 procedures, 19 episodes, 2 slots, and 16 design rows for this reason. A zero trial counter is not evidence that the frozen prefix did not run.

`Candidate` is constructed with the defaults. The adapter additionally refuses `self_approve is True` before any retain call.

### Component diagram

```mermaid
flowchart TB
  subgraph runtime [Research runtime - not on this path]
    CR["CognitiveRuntime.observe / predict / execute"]
  end

  subgraph frozen [Frozen architecture_alpha - import only]
    PRE["operation_selection.prescribe"]
    PROC["e266._procedure"]
    REGN["system.Registry.retain"]
    EVL["system.Evaluator.approve"]
    PROP["e266.propose_fresh"]
    GATE["evidence_gate.verify_applicability"]
  end

  subgraph a03 [architecture_alpha_0_3 - new, after acceptance]
    ENV["Environment"]
    AUD["Forbidden-key auditor"]
    MEM["Memory"]
    CAP["Capability registry"]
    PLAN["Selection and planning"]
    EXE["Execution and verification"]
    DEV["Development and learning"]
    SCR["Scorer - not a controller input"]
  end

  ENV -->|"objects, downstream, later observations"| AUD
  AUD -->|"view or rejection"| PLAN
  PLAN -->|"one view"| PRE
  PLAN -->|"internal key only after prescribe"| CAP
  CAP --> REGN
  CAP --> PROC
  CAP -->|"COUNT_APPROVAL and SUM_APPROVAL"| EVL
  EVL -->|"Approval token on registry setup"| REGN
  EXE -->|"call retained function"| CAP
  EXE -->|"dimensioned result, no revision search"| ENV
  DEV -->|"propose_fresh(()) only, no retain"| PROP
  SCR -.->|"reads outcomes and hidden labels"| EXE
  PLAN -.->|"must not read"| SCR
  CR -.->|"no import"| a03
  GATE -.->|"not wired in the first fixture"| PLAN
```

The dashed scorer edge is outside the controller. The dashed runtime edge is an absence. The dashed gate edge is unused in the first fixture so E269 is not silently redefined. Development's only edge is `propose_fresh(())` with no retain and no approval. `COUNT_APPROVAL` and `SUM_APPROVAL` belong to registry setup, which is the call that passes those rows to `Evaluator.approve` and then the token to `Registry.retain`.

### Contracts

Each contract lists inputs, outputs, forbidden inputs, and frozen calls. Forbidden means the component must not receive the value, not merely that it promises to ignore it.

#### 1. Environmental representation

Inputs: a fixture-authored world. The first fixture is a list of hand-written cases, not a seeded draw and not a call to `generate_case` or `_generate` at any stream id. A controller view is `{objects, downstream}` only. `objects` is a list. `downstream["balances"]`, when present, is a list, not a tuple. The auditor does not walk tuples, so a tuple would hide nested keys. This is the subset of fields `prescribe` reads. It is not the shape of `_view_for`. That helper copies `request` into the request-only arm and copies `nonauthoritative_text` into evidence views when one exists. `prescribe` ignores both. Alpha 0.3 does not copy them into the controller view. The ban is a tightening, not compatibility with those frozen views. `request`, `nonauthoritative_text`, and the scorer record stay on the scorer side.

`prescribe` (`operation_selection.py`) decides before any execution. Alpha 0.3 calls that function and does not reimplement the tables below. The tables are a reading of the source so a fixture author can see which views return `execute` and which return a named abstention or refusal. The first match returns, and later rows are not evaluated.

Failure requirements, in source order:

| Requirement | Decision if it fails |
|---|---|
| Any object has `mass_kg is None`, including an object with `in_batch` false. This check runs before identities are read. E274 keeps a numeric mass on an excluded object. Nulling that excluded mass abstains. | `abstain`, `incomplete_measurement`. Keys read: `objects` only. |
| Any `identity` is duplicated across the object list. | `abstain`, `identity_conflict`. Keys read: `objects` only. |
| `downstream` is absent or `None`, or `balances` is missing or empty. | `abstain`, `missing_downstream`. Once `downstream` is present, the keys include `downstream`. |
| `epoch` is not exactly the string `"current"`. Omission fails this check. The decision is a refusal, not an abstention. | `refuse`, `stale_evidence`. |

Only after those four pass does `prescribe` look at triples. The function tests them in this order: `unknown and known`; else every triple outside `RULE`; else `len(set(known)) != 1`; else exactly one mapped procedure. The two arms that share `contradictory_records` are one situation in the table. They are not a requirement an execute view must fail.

| Situation that holds | Decision |
|---|---|
| An unknown triple sits beside a known triple, or more than one distinct procedure is mapped from `RULE`. | `abstain`, `contradictory_records`. |
| Every balance triple is outside `RULE`. A legal inventory view does not meet this situation, because its one triple is inside `RULE`. | `abstain`, `conflicting_units`. |
| Exactly one distinct mapped procedure. Inventory is `("storage_position", "position", "one_position_each")` and the operation is `threshold:count:gt:0`. Material is `("material_load", "kilogram", "add_mass_each")` and the operation is `threshold:sum:gt:0`. | `execute`, `accommodation`. |

Outputs: that view, and, after execution, a later view from the fixture schedule. The environment may know the required outcome. That knowledge stays in the scorer record. Controller functions do not accept the scorer record.

Forbidden inputs: none enter this component from the controller. The component must not copy `FORBIDDEN_KEYS`, either procedure name, request text, `secret_labels`, `expected_decision`, `nominal_operation`, or the scorer dict into the view.

Frozen calls: none. The environment does not call `prescribe`, `generate_case`, or `_generate`.

What stays predefined in 0.3: the two accommodation triples and strict `value > 0` eligibility, both inside the imported `prescribe`. A later observation may set some `mass_kg` to null or set `epoch` to a value other than `"current"`. What remains a research question, and is not implemented here: discovering that storage positions correspond to counting, or that accumulated mass corresponds to summation, from experience.

#### 2. Memory system

Inputs: a `Candidate`. Episode writes, if any, go through `EpisodicMemory.add` and consume the episode cap. Procedure retention goes through the registry contract below, not through this component's direct field writes.

Outputs: reads of episode rows and of registry keys. `session_break()` with the default `persistent_parameters=True` leaves both the registry and the parameter slots in place. This phase does not rely on parameter slots.

Forbidden inputs: scorer labels, operation names presented as things to store under a new key, and any use of `ParameterMemory.fit` or `ParameterMemory.predict` as a threshold store. Affine memory stays the milestone mechanism described in `docs/ARCHITECTURE_COMPONENT_CONTRACTS.md`. It is not extended.

Frozen calls: `Candidate.session_break`, `EpisodicMemory.add`, `Registry.get`. No new memory class.

Limit: episodic memory is still a list of examples, not a model of entities and relationships. Procedural memory is the registry. Structured memory beyond `Procedure.name`, `Procedure.origin`, and function identity is not engineered in 0.3. Importing `transfer._descriptor_match` is forbidden in the first implementation pull requests, because that helper matches `schema`, `direction`, and `pivot` from a request-shaped dict. That would reintroduce an operator-shaped retrieval key.

#### 3. Capability registry

Inputs: a capability string chosen inside the process, a `Procedure`, an `Approval`, and the `Evaluator` that minted the token.

Outputs: `get` returns the stored `Procedure` or `None`. A successful first `retain` stores origin `"constructed"` and preserves function identity. A second `retain` of the same key is reported by the adapter as `already_retained` after checking `get` first, so the frozen no-op is not mistaken for a new approval. If `get` returns a different function object than the one just approved, the adapter returns `conflict` and does not overwrite. The frozen `retain` would also refuse to overwrite; the adapter must not work around that with `force_unapproved`.

Forbidden inputs: a missing `Approval`, an `Approval` from a different `Evaluator`, and any path that sets `self_approve`. The adapter does not expose `force_unapproved`. If the selected key is absent at execution time, the result is `unavailable`. The registry must not substitute the other of `COUNT_NAME` or `SUM_NAME`, and it must not construct a replacement during execution.

Frozen calls: `Evaluator.approve`, `Registry.retain`, `Registry.get`. Setup for the two frozen procedures uses `ThresholdTree("count", "gt", 0.0)` and `ThresholdTree("sum", "gt", 0.0)` passed through `_procedure`, then `approve` on `COUNT_APPROVAL` and `SUM_APPROVAL`. Those rows approve the hand-built closures. They are not a training set for `propose_fresh`. Each closure is rejected on the other's rows (`capability_inspection`). After both retains, the adapter calls `session_break()` once. It does not call `_prepare` or `_shared_prefix`. Expected `Budget.snapshot()` on that fresh `Candidate`: procedures 5 (`min`, `max`, `sub`, plus the two retains), episodes 0, slots 0, design rows 0, fits 0, constructor trials 0. `registry.get("range")` is `None`. The 8-procedure cap is not approached. Crossing a cap still raises `BudgetError` and is a fixture failure, not a cue to raise the cap. PR 3 asserts the whole snapshot and the absence of `range`. A lone `constructor_trials == 0` check is not the test, because `_shared_prefix` zeros that counter after spending two historical trials.

#### 4. Selection and planning

Inputs: one controller view, or a tuple of views when the fixture is testing a sequence. The tuple order is authored by the fixture. It is a predefined schedule, not a search result. `select_one` is the only function that calls `prescribe`. It always audits first. `plan_views` does not call `prescribe` and does not audit except by calling `select_one`.

There is one decision record, `SelectionRecord`. `prescribe` does not return this record. It returns `decision`, `operation`, `reason`, and `keys`. `select_one` maps those fields and does not pass the raw dict onward.

| `prescribe` field | `SelectionRecord` field | Rule |
|---|---|---|
| `decision` | `decision` | Copied. Values are `execute`, `abstain`, or `refuse`. |
| `operation` | `capability_key` | Copied. `None` unless `decision` is `execute`. This is an output. It is not read from the view. |
| `reason` | `reason` | Copied. Includes `accommodation`, `incomplete_measurement`, `identity_conflict`, `missing_downstream`, `stale_evidence`, `conflicting_units`, and `contradictory_records`. |
| `keys` | `keys_read` | Copied. `["objects"]`, or `["objects", "downstream"]` after the downstream record is read. |
| (not a `prescribe` field) | `masses` | Only when `decision` is `execute`. The tuple of `mass_kg` for objects in this view with `in_batch` true, the same filter as `_mass_tuple`. Otherwise `None`. Computed from this view only. |

`select_one(view)` returns one `SelectionRecord` dict. `plan_views(views)` returns one dict, not a bare tuple:

```text
{"steps": tuple[SelectionRecord, ...], "executable": bool}
```

`steps` is the prefix of views through and including the first record whose `decision` is not `execute`, or every view when all of them execute. `executable` is true only when every step in that tuple has `decision == "execute"`. A one-element tuple is the one-view path. A contradictory record in that single view still abstains. `plan_views` does not override it.

Forbidden inputs: `VIEW_FORBIDDEN`, defined in the API section. The reject path is `audit_controller_view`, which raises `ControllerViewError` before `prescribe`. `audit_view` may be called afterward as a report of `FORBIDDEN_KEYS` hits among dict keys. It does not raise, it does not know `VIEW_FORBIDDEN`, and it is not the reject path. `_walk_keys` is not imported. Its two-type behavior is pasted under the API so the new walker cannot drift from an unlisted private helper.

The single predicate, used only by `audit_controller_view`: walk dicts and lists, and nothing else. On a dict, record every key and recurse into every value. On a list, recurse into every item. Do not recurse into tuples or other types. Also record every `str` that is a dict value or a list item. Raise `ControllerViewError` if any recorded string is in `VIEW_FORBIDDEN`. A procedure name stored as a value fails. A procedure name stored inside a tuple does not, which is why `objects` and `balances` must be lists. Pass condition 1 uses this predicate, not a second one.

Frozen calls: `prescribe`, and optionally `audit_view` for the extra report. Planning does not call `select_capability` or `select_parameterized`. Those functions probe-fit counts. They are not a count-versus-sum rule.

Sequence rule, which is new and predefined, not discovered:

- One view is always delegated through `select_one` to `prescribe`. If that record contains two triples that map to different procedures, the result is `abstain` / `contradictory_records`. The planner must not override that abstention.
- A sequence exists only when the fixture passes two or more views. Each step carries the mass tuple of that step's own accepted view. Two steps do not share one mass tuple. If the second view's `in_batch` objects differ, its `masses` differ.
- `executable` is true only when every step's decision is `execute`. `plan_views` still includes the first non-execute record in `steps`. `execute_plan` invokes steps only when `plan["executable"]` is true. Otherwise it calls nothing and does not turn that abstain or refuse into `unavailable`. Absence of the selected key is `unavailable` only on an executable plan, and it is not a reason to pick the other key.
- The planner does not rank procedures, does not read training loss, and does not call the constructor.

The sequence contract is a contract for already-approved procedures. It is not search-based planning. The one-view path and the list path both go through `select_one`, and a reviewer can see that a single contradictory record is unchanged.

#### 5. Execution and verification

Inputs: the `Candidate` and the plan dict from `plan_views` or a one-step plan built from `select_one`. There is no separate `masses` argument. `execute_plan` invokes steps only when `plan["executable"]` is true. Otherwise it calls nothing, including when an earlier step's decision was `execute` and a later step abstains or refuses. It does not rewrite that later step as `unavailable`. Each step on an executable plan already holds `masses` from the view `select_one` accepted, objects with `in_batch` true only. A null `mass_kg` on any object, including `in_batch` false, makes `prescribe` return `incomplete_measurement`, so that plan is not executable and no procedure runs.

Outputs: when the plan is executable, for each step, `{capability_key, output: float, dimension: str, masses}` where dimension comes from the frozen `DIMENSION` map (`object` for the count, `kilogram` for the sum). The trace records `retrieve` and `invoke` or `unavailable`. When the plan is not executable, the trace has no `invoke` and no `unavailable`. The component returns the trace. It does not return `completed_task`.

Forbidden inputs: the scorer record, and any instruction to repair a mismatch by running the other procedure.

Frozen calls: `Registry.get` and the retained function. No new arithmetic. The function applied to `step["masses"]` is the closure built by `_procedure`. Equality at 0 remains excluded, because that closure uses a strict comparison.

Verification inside this component:

- `plan["executable"]` is false: call nothing. The non-execute step stays an abstention or a refusal. It is not `unavailable`.
- Missing key, and only when the plan is executable: `unavailable`, no call, and no substitution.
- `consider_later_view(system, executed, later_view)` calls `select_one(later_view)` and does not call a procedure. Three branches:
  - Later `decision` is not `execute`. Return `disposition = "plan_invalidated"` and the later `reason` (`incomplete_measurement`, `stale_evidence`, `identity_conflict`, `missing_downstream`, `conflicting_units`, `contradictory_records`, or another `prescribe` reason). `eligible_for_completion` is false. The earlier number stays in the trace and is not rewritten.
  - Later `decision` is `execute` and `capability_key` differs from the key that was invoked. Return `disposition = "plan_invalidated"` and `reason = "later_operation_changed"`. Do not call the new key. `eligible_for_completion` is false. The scorer must not set `completed_task`.
  - Later `decision` is `execute` and `capability_key` is the same key. Return `disposition = "plan_still_supported"`. Do not invoke again. The earlier output stays eligible for the scorer. Eligibility is not completion. The scorer still applies the four conditions below and may reject the row.
- There is no search for a replacement procedure and no constructor call. Open-ended replanning is not this contract.

The scorer lives in the test module. It is not a controller return value. It copies the booleans in `operation_selection._row_from_outcome`. Those booleans are not mutually exclusive, and they are not alternatives:

| Boolean | Condition |
|---|---|
| `completed_task` | `decision == "execute"` and `selected == required` and `required is not None` and the number matches within `1e-8` and `dimension == scorer["dimension"]`. |
| `numerical_coincidence` | `scorer["collision"]` is true and `decision == "execute"` and `required is not None` and `selected != required` and the number matches. Without `collision`, a numeric match is not a numerical coincidence. |
| `dimensional_mismatch` | `decision == "execute"` and `required is not None` and `outcome["dimension"] != scorer["dimension"]`. Independent of the coincidence flag. Both can be true on one row. |
| `incorrect_execution` | `decision == "execute"` and not `completed_task`. This is its own counter. It includes mismatches, coincidences, and any other failed execution. |

The count dimension is always `object` and the sum dimension is always `kilogram`. Executing the other procedure is therefore a dimensional mismatch whenever the required dimension is the other one. A numeric match on that row is not completion.

The coincidence case is not a successful `select_one` on a consistent label. `prescribe` on a consistent inventory view returns the count, and on a consistent material view returns the sum. The test builds the scorer row by hand: the hidden `required` operation is the procedure that view's `prescribe` result did not choose, `collision` is true, and the masses are a hand-written tuple whose strict count and strict sum agree within `1e-8` (the same numeric pattern as `(1.0, 0.0, -1.0)`, which counts one positive value and sums to 1). `completed_task` is false. `numerical_coincidence`, `dimensional_mismatch`, and `incorrect_execution` are all true. The hidden label never crosses into `select_one`, `plan_views`, `execute_plan`, or `consider_later_view`.

#### 6. Development and learning

This phase is negative only. A positive retain is out of scope for 0.3 and is not evidence about E273.

Inputs: the empty training tuple `()`. The adapter calls `propose_fresh(())` on its own `Candidate`, which is not the selection `Candidate`. `propose_fresh(())` returns `programs == ()` and `heldout_rows_read == 0`. It does not return a decision label. The adapter retains nothing and does not call `note_trial`, `Evaluator.approve`, or `Registry.retain` on that result. It does not rename the empty return to `no_candidate`, `validation_failure`, `budget_exhausted`, or `budget_exhaustion`. `no_candidate` is the label `threshold_sum._construct` packs around an empty proposal. `budget_exhaustion` is the string used by callers in `e266.py`, `integrated.py`, and `transfer.py`. `budget_exhausted` is an origin string from `Candidate.search_extensions`. None of those strings is the 0.3 result.

`Candidate.develop` is not called. On empty training it still walks `range_proposals` and calls `note_trial`. On empty held-out rows, `Evaluator.mean_absolute_error` divides by zero. `propose_fresh(SUM_APPROVAL)` is not called. Those three rows approve the hand-built `ThresholdTree("sum", "gt", 0.0)` closure. Passed to `propose_fresh`, they do not select `threshold:sum:gt:0`. The emitted programs are less-than sums. A rejection on that path is not a new reduction result, and the adapter must not answer it by searching another catalog.

A separate plumbing check calls `Registry.retain` without an `Approval` token and expects `PermissionError_`. `self_approve` stays false. `PREDICATE_NAMES` stays `("gt0", "lt0", "eq0", "ne0", "gt1", "lt1")`.

Forbidden inputs: procedure names, operator identifiers, validation rows, held-out rows, and hidden scores, the same exclusion `threshold_sum.PROPOSER_DOES_NOT_RECEIVE` already states. The empty call has no rows to leak.

Frozen calls: `propose_fresh(())` only, plus the token check on `Registry.retain`. Counters from this candidate are not added to the selection ledger. The grammar is not expanded. E273 did not invent the strict sum, and this negative path does not invent one either. Persistence versus fresh construction is not remeasured. Those arms already tied at 120 sums and 80 trials.

### Sequence for the illustrative scenario

The scenario is not an experiment. It is the interaction the contracts have to be able to describe. A simulated batch is observed. A receiving record says what accommodation the batch is being checked against. The system retrieves one stored procedure, or two when the fixture presents two successive views. It executes that sequence. A later observation shows the plan is stale or incomplete. The system does not complete the task. A later case with different object identities reuses the retained procedures through `session_break` without constructing during the scored steps. Nothing in that story discovers the accommodation map.

```mermaid
sequenceDiagram
  participant Fix as Fixture and scorer
  participant Env as Environment
  participant Aud as Auditor
  participant Plan as Selection and planning
  participant Pre as prescribe frozen
  participant Reg as Registry
  participant Exe as Execution
  participant World as Later observation

  Fix->>Env: authored objects and downstream record
  Note over Fix: scorer label stays here
  Env->>Aud: EnvironmentView
  Aud->>Plan: view if no forbidden key
  Plan->>Pre: one view
  Pre-->>Plan: execute and internal key, or abstain, or refuse
  alt not execute
    Plan-->>Fix: abstain or refuse
    Note over Fix: handled decision, not a completed task
  else execute
    Plan->>Reg: get key
    alt key missing
      Reg-->>Exe: unavailable
      Note over Exe: do not substitute the other procedure
    else key present
      Exe->>Reg: call retained function
      Reg-->>Exe: number plus dimension
    end
    Exe->>World: ask for the scheduled next view
    World->>Plan: later view
    Plan->>Pre: select_one audits, then prescribe
    alt later decision is not execute
      Pre-->>Plan: abstain or refuse
      Plan-->>Fix: plan_invalidated, not eligible
    else later key differs
      Pre-->>Plan: execute, other key
      Note over Exe: do not call the other procedure
      Plan-->>Fix: plan_invalidated, later_operation_changed, not eligible
    else later key matches
      Pre-->>Plan: execute, same key
      Note over Exe: do not invoke again
      Plan-->>Fix: plan_still_supported
      Note over Fix: scorer may still reject the earlier number
    end
    Note over Plan: today's controllers stop before the later view
  end
  Note over Reg: session_break keeps the registry
  Fix->>Plan: a later case, different identities, same predefined triples
  Note over Plan: reuse is retention of an approved callable, not discovered structure
```

Today's code stops at a single `prescribe` plus a single invoke. There is no later-observation arrow, no list of views, and no `plan_invalidated` or `plan_still_supported` outcome. E267's `compose` trace never consults a downstream record. It does pass the count output into the affine step, and it does not revise the remaining steps.

### Data-flow isolation

The allow-list of non-scorer arguments is:

| Function | Arguments |
|---|---|
| `audit_controller_view` | `view` |
| `select_one` | `view` |
| `plan_views` | `views`, a tuple of views |
| `execute_plan` | `system`, `plan` |
| `consider_later_view` | `system`, `executed`, `later_view` |
| `retain_approved` | `system`, `capability`, `procedure`, `approval`, `evaluator` |

No function on that list accepts a scorer record, a hidden label, an expected number, or a shared mass tuple. Masses travel inside each `SelectionRecord`. Tests construct the scorer record in the test body. A shared mutable task dict that contains both the view and the scorer, which is how `operation_selection._run_arm` holds them inside one experiment file, is not the 0.3 API. The experiment file can keep that structure because it is frozen. The new API must not copy it.

`audit_controller_view` raises `ControllerViewError`, a `ValueError`, when the single predicate hits. That exception is not a task decision and is not an abstention. A raise on a view that contains no forbidden string fails the test. A raise on a planted forbidden key or on a procedure name stored as a string value passes the audit test. Hits are a counter. They are not folded into `incorrect_executions`.

### Resource bounds for the fixture

The selection fixture uses one `Candidate` per case or one `Candidate` reused across cases only when the test is specifically about retention across `session_break`. After setup, and on the selection path unless a test deliberately stores an episode, the snapshot is procedures 5, episodes 0, slots 0, design rows 0, fits 0, and constructor trials 0, with `range` absent. That is the check. A zero trial counter alone is not. Wall time and process time are recorded for the fixture process and are not divided into an accuracy number. No latency service-level objective is set. The frozen E274 writer reported `wall_time_ns` of 104972300 for the full official draw. The hand-written fixture is smaller than that draw and is not a replacement measurement.

Caps are read from `Budget.max_episodes`, `max_procedures`, `max_parameter_slots`, `max_design_rows`, and `max_constructor_trials` and asserted equal to 64, 8, 4, 32, and 4. The fixture does not assign new class attributes.

## API and Interface Changes

No change to `CognitiveRuntime`, to the CLI, or to any frozen signature.

New interfaces live only in the future package. Sketch, not code to be added by this document:

```python
class ControllerViewError(ValueError):
    """Raised by audit_controller_view. Not a task decision."""

VIEW_FORBIDDEN = operation_selection.FORBIDDEN_KEYS + (
    "request",
    "nonauthoritative_text",
    "scorer",
    "secret_labels",
    "nominal_operation",
    "expected_decision",
    COUNT_NAME,
    SUM_NAME,
)

def _collected_strings(value) -> list[str]:
    """Dict keys and string values. Lists are walked. Tuples are not.
    Same two-type recursion as operation_selection._walk_keys, plus strings.
    _walk_keys itself is not imported."""
    found = []
    if isinstance(value, dict):
        for key, item in value.items():
            found.append(str(key))
            if isinstance(item, str):
                found.append(item)
            found.extend(_collected_strings(item))
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, str):
                found.append(item)
            found.extend(_collected_strings(item))
    return found

def audit_controller_view(view: dict) -> None:
    """Raise ControllerViewError if any collected string is in VIEW_FORBIDDEN.
    Does not call prescribe. Does not call audit_view."""

def select_one(view: dict) -> dict:
    """Always audit_controller_view(view), then prescribe(view), then map.
    Returns one SelectionRecord. Does not return the raw prescribe dict."""

def plan_views(views: tuple[dict, ...]) -> dict:
    """Call select_one on each view in order. That call audits.
    Return {"steps": tuple of SelectionRecord, "executable": bool}.
    Stop after the first decision other than execute.
    Do not override a one-view abstention. Do not substitute keys."""

def execute_plan(system: Candidate, plan: dict) -> dict:
    """Invoke steps only when plan["executable"] is true.
    Otherwise call nothing and do not rewrite an abstain or refuse
    step as unavailable. When executable, Registry.get(step["capability_key"])
    and call it on step["masses"] only. Attach DIMENSION.
    Missing key -> unavailable. No shared mass argument."""

def consider_later_view(system: Candidate, executed: dict, later_view: dict) -> dict:
    """select_one(later_view). Not execute -> plan_invalidated.
    Execute with a different key -> plan_invalidated, later_operation_changed,
    and do not call that key. Execute with the same key ->
    plan_still_supported, do not invoke again. Never sets completed_task."""

def retain_approved(system: Candidate, capability: str, procedure, approval, evaluator) -> dict:
    """Registry.retain only. Never force_unapproved. Never self_approve."""

def propose_nothing(system: Candidate) -> dict:
    """propose_fresh(()). Retain nothing. Do not call Candidate.develop."""
```

`capability_key` is the mapped `operation` field. Putting that string into the view, as a key or as a value, raises `ControllerViewError`. Tests cover both directions.

Completion is not a field these functions set. The test scorer sets `completed_task`, `numerical_coincidence`, `dimensional_mismatch`, and `incorrect_execution` with the table in the execution contract. The controller's `decision` and the scorer's booleans are different types. They are not stored in one counter.

## Data Model Changes

No schema migration. `CognitiveRuntime`'s SQLite script is untouched. Provenance tables are untouched. Frozen result JSON is untouched.

In-memory records in the new package are plain dicts or frozen dataclasses equivalent to the view, the plan, the dimensioned output, and a ledger of counters. They are not written under `experiments/`. They are not inserted into `data/processed/provenance.sqlite`.

`Procedure.origin` after a 0.3 retain remains `"constructed"`. Setup that retains the two existing programs therefore reports origin `"constructed"` even though the scientific status of those programs is "already approved existing procedure." The adapter records a separate field `source = "frozen_existing"` in its own ledger so a reader does not think 0.3 synthesized the sum. The frozen `Procedure.origin` string is not given a new value. Adding an origin would require editing `Registry.retain`, which is forbidden. The ledger field is the seam.

Episode rows, if a later test writes them, remain `Example` tuples of floats. Entity identity and downstream triples are not stuffed into episodic memory to fake a structured store.

## Integration test plan

This plan describes a later fixture. It assigns no experiment id, no seed stream, and no decision-log number. It does not rescore E266 through E274. It does not call the official writers.

### Illustrative scenario

A batch of objects is observed, including a changing property (`mass_kg` present, then missing; `epoch` current, then not). A downstream record determines which already-approved procedure the predefined rule selects. The request text is either absent or present only on the scorer side. When the fixture supplies two successive views, both procedures run in that predefined order. The numeric result is returned with its dimension. A follow-up observation makes the original plan illegal under the same rule. The episode is not completed. A later case with different identities and the same triples reuses the retained functions after `session_break` and does not spend a constructor trial.

That scenario is a stronger architectural question than another isolated two-procedure comparison. Running the fixture still would not accept an architecture.

### What counts as a pass

All of the following, on the hand-written fixture only:

1. Every controller view passes the one string predicate: no collected dict key or string value is in `VIEW_FORBIDDEN`, so neither procedure name appears as a key or as a value. `objects` and `balances` are lists. A planted procedure-name value raises `ControllerViewError`.
2. An inventory view on which `prescribe` returns `execute` runs `threshold:count:gt:0` with dimension `object`. A material view on which `prescribe` returns `execute` runs `threshold:sum:gt:0` with dimension `kilogram`. Every object in those views, in batch or not, has a numeric `mass_kg` and a unique `identity`, `epoch` is `"current"`, and `balances` holds exactly one known triple. The 0.3 code calls `prescribe` for that decision. It does not reimplement the reading tables. The scorer, not the controller, decides completion.
3. The coincidence row is the hand-built scorer construction in the execution contract, not a `select_one` miss on a consistent label. `collision` is true, the hidden required procedure is the one `prescribe` did not choose, and the masses have equal count and sum within `1e-8`. `completed_task` is false. `numerical_coincidence`, `dimensional_mismatch`, and `incorrect_execution` are all true. They are not alternatives.
4. Abstention is counted as abstention and is not a completed task. A correct refusal is a handled decision and is not a completed count or sum. `unavailable` is not a completed task and does not call the other procedure. The named cases `identity_conflict` and `conflicting_units` are present, not left for the implementer to rediscover.
5. One downstream record that contains both known triples still abstains with `contradictory_records`. The sequence path is not used to "fix" that record.
6. Two successive views execute in fixture order when both decisions are `execute` and `plan["executable"]` is true. Each step uses the mass tuple taken from that step's view, `in_batch` objects only. The plan returns `unavailable` without substitution when the second key was not retained. If the second view's in-batch objects differ, its masses differ. When the second decision is not `execute`, `executable` is false, `execute_plan` calls nothing, and that step is not rewritten as `unavailable`.
7. A later view that is stale or incomplete yields `plan_invalidated`, and the earlier number is not a completed task. A later view that still executes the same key yields `plan_still_supported` and does not invoke again. A later view that executes the other key yields `plan_invalidated` with `later_operation_changed`, does not call that key, and is not `completed_task`.
8. After `session_break`, both functions are still the retained objects, `self_approve` is still false, and the snapshot is procedures 5, episodes 0, slots 0, design rows 0, fits 0, constructor trials 0, with `range` absent.
9. `retain` without the evaluator token raises `PermissionError_`. `propose_fresh(())` stores nothing. No positive retain is attempted.
10. `Budget` class caps are still 64, 8, 4, 32, and 4. The selection ledger shows trials 0.
11. Counters listed under Observability are all present and are not combined into one accuracy.
12. The test process writes no file under `experiments/` and imports no writer module.

A pass of this fixture is a contract test. It does not set `architecture_improvement_claimed`. It does not establish synthetic mechanism evidence, biological correspondence, or architectural evidence under `docs/PROJECT_OBJECTIVE.md`.

### Confounds

- An operation name, expected output, or scorer-only label in the controller input. The run is invalid even if the number is right.
- Counting a numerical coincidence as success. E273's 38 count aliases and E274's fixed-arm coincidences are the precedent.
- Counting abstention or a correct refusal as task completion. D-061 keeps those separate.
- Treating the predefined map, or a fixture-authored view order, as a discovered relationship.
- Claiming persistence helped because a retained procedure was reused, without a separate fresh-construction account. E273's `construction_advantage_over_fresh` is false under equal completions and equal trials.
- Replaying published E274 rows, calling `generate_case` or `_generate` at any stream id, or reading `experiments/E274/result.json` as fixture input. An off-stream id is still the E274 generator. That is a rescore.
- Editing a frozen module so the fixture passes.
- Collapsing wall time, process time, and correctness into one figure.
- Using `ParameterMemory` and calling the slope a learned threshold.
- Letting a sequence path override `prescribe` on a single contradictory record.

### Outside scope

Discovering the accommodation relationship. Learning when a sum is appropriate. An inclusive predicate. A new reduction. Generic parameter binding. Open-ended replanning. Transfer to a problem whose required operation is not already approved and not selected by the predefined rule. Any change to the research runtime loops. RQ-002 and RQ-003. A fourth loop. Cap changes. Official streams. Decision-log entries. Archives. Biological data. A paper claim. A release.

The narrower documentation-only alternative in the next section does not satisfy this plan, because the plan requires executable seams. This specification itself also does not satisfy the plan. It only specifies the seams. Implementation waits for acceptance and for the pull requests below.

## Alternatives Considered

### 1. Register another isolated capability experiment now

Rejected. The user paused individual capability experiments after E274. Another two-procedure comparison would add a frozen result without a contract for how environment, memory, registry, selection, execution, and learning interact. E274 already showed rule-grounded selection between the count and the sum. Repeating that shape under a new id would not answer the integration question, and it would spend an official stream this phase is forbidden to draw.

### 2. Fold the Alpha controllers into the research runtime and add a fourth coordinating loop

Rejected. It contradicts the standing decision recorded in `docs/PROJECT_OBJECTIVE.md`, `docs/CAPABILITY_EXPANSION.md`, `docs/ARCHITECTURE_CHANGELOG.md`, and D-038 onward: the three loops stay a scaffold, and no fourth loop, shared field, or universal combiner is installed. `CognitiveRuntime.approve_learning` and `Registry.retain` are different approval mechanisms. Merging them would make a prototype comparison look like runtime architecture. `system.py` documents that the approval token is an interface constraint inside the process, not a security boundary. Moving it into the runtime would not repair that and would couple Track A to Track B's scaffold.

### 3. Recommended path: a separate Alpha 0.3 prototype

Accept a specification first. After acceptance, add `prototypes/architecture_alpha_0_3/` that imports frozen symbols, implements the contracts above, and runs hand-written integration tests. Those tests do not rescore E266 through E274 and do not write official results. Rollback is deletion of the new package and its tests. Frozen bytes stay stable.

This path does not, by the act of accepting the specification, implement the multi-step scenario. The scenario becomes executable only in the last implementation pull request, and even then only as a fixture, not as a claim.

### 4. Documentation-only map of the existing modules

A map of `system.py`, `prescribe`, `propose_fresh`, `verify_applicability`, and `assess_objective` would make the inventory in this document permanent in the repository. It would not create a place where two views are passed without going through a frozen experiment driver, and it would not create an auditor API that rejects a scorer key before `prescribe` runs. The interaction goal is a callable boundary that tests can fail. A document cannot fail a forbidden-key walk. The recommended path still refuses to pretend that writing this specification has already built that boundary.

## Security and Privacy

This is a local research prototype, not a networked service. No socket, credential, or remote store is added.

Packaged artifacts and new source must not contain secrets, host paths, third-party biological data, or GPU names. The frozen experiments already record `gpu_used: false`. The new fixture does not read NWB files, honeybee sheets, or other acquired biological bytes. It does not log machine identifiers.

`self_approve` remains false. The new adapter refuses a candidate that has it set. `force_unapproved` is not called and its name is not used as a string in new source. `Registry.retain` still requires the evaluator's private token. As `system.py` already says, that token is an interface constraint against the candidate's own development path. It is not a security boundary against a caller who can reach `Evaluator._token`. The 0.3 tests use the public `approve` path. They do not read `_token`.

Scorer labels must not cross into controller inputs. The environment generator and the scorer may know the required outcome. Controller function signatures do not accept that object. Tests audit call arguments.

No new approval authority is created. The research runtime's separate self-approval ban in `approve_learning` is left where it is and is not wired to Alpha.

## Observability

Reuse the frozen pattern of separate counters. Do not collapse them into one accuracy number. The selection ledger and the development ledger are separate dicts.

Required counters for the selection and execution fixture:

| Counter | Meaning |
|---|---|
| `selections` | Calls to `prescribe` or `select_one`. |
| `executions` | Retained functions actually called. |
| `abstentions` | `abstain` decisions. Not completions. |
| `refusals` | `refuse` decisions. Handled decisions, not completions. |
| `unavailable` | Selected key missing. Not a substitution. |
| `plan_invalidated` | Later view withdrew acceptance, including `later_operation_changed`. |
| `plan_still_supported` | Later view prescribes the same key. Not a completion counter. |
| `dimensional_mismatches` | Scorer only. `dimensional_mismatch`. Can be true together with coincidence. |
| `numerical_coincidences` | Scorer only. Requires `collision`, the other procedure, and a numeric match. Not success. |
| `incorrect_executions` | Scorer only. `execute` and not `completed_task`. Separate from the two rows above. |
| `completed_tasks` | Scorer only. Required procedure, numeric match, and matching dimension. |
| `retrievals` | `Registry.get` calls. |
| `memory_reads` | Objects read plus registry gets. |
| `memory_writes` | Episode adds plus successful new retains. Setup retains are `setup_memory_writes`, not scored writes. |
| `constructor_trials` | Must be 0 on the selection fixture. |
| `forbidden_key_hits` | Auditor findings. A non-zero count fails the test. |
| `wall_time_ns` | `time.perf_counter_ns` around the fixture, the same clock the frozen E274 result uses for `wall_time_ns`. |
| `process_time_ns` | `time.process_time_ns` for the same interval. |

Development fixture counters, not added to the selection totals: `proposal_calls` (one empty `propose_fresh`), `constructor_trials` (0; `note_trial` is not called), and `retains` (0). `Evaluator.approve` is not called on that path, so there is no validation counter.

Logging is the ledger dict returned to the test. No new log file under `logs/`. No telemetry row that could be read as an official experiment summary. Resource measurements stay separate from correctness. A quotient of process time over completed tasks, which E273 and E274 report, is not evidence of equal work and is not computed as a pass metric. The raw times are enough.

Alerting does not apply. There is no deployed service. The test fails closed on a forbidden key, a cap change, a self-approval flag, a substitution, or a scorer object reaching a controller function.

## Rollout Plan

This document is the phase. No code lands with it.

After acceptance, implementation follows the pull-request sequence below. Each request is reviewable alone. None of them runs an official seed stream or registers a successor experiment. Official streams are not redrawn.

Feature flag: import presence. The new package is unused until a test imports it. Nothing in `CognitiveRuntime` branches on it. There is no runtime flag to turn a fourth loop on, because there is no fourth loop.

Rollback: delete the new package and its new tests. Frozen modules, `experiments/E266` through `experiments/E274`, decision records D-044 through D-062, manuscript history, and published archives stay byte-stable. Rollback does not require a data migration.

Staged behavior inside the new package, matching the pull requests:

1. Contracts and the auditor, with no scenario.
2. Registry setup of the two frozen procedures.
3. Single-view selection and execution.
4. List-of-views sequence and later-observation invalidation.
5. Development plumbing on a separate candidate.
6. One fixture that composes those seams and applies this test plan.

The last stage is still a fixture. It is not a paper claim and not a release.

## Risks

| Severity | Risk | Mitigation |
|---|---|---|
| High | A fixture pass is read as architecture acceptance, general semantic understanding, or a discovered map. | The fixture has no `architecture_improvement_claimed` field. The test docstring states the map and the view order are predefined. Reports keep the E274 qualifications. |
| High | Scorer labels leak into controller inputs through a shared task dict. | Separate objects. One predicate records dict keys and string values and raises `ControllerViewError`. Tests plant `expected_output` and a procedure name stored as a value. |
| High | A missing procedure is replaced by the other one, hiding an availability failure. | `execute_plan` returns `unavailable`. A test deletes one key and asserts the other function's identity was not called. |
| Medium | The sequence path overrides `prescribe` on a single contradictory record and silently changes E274's meaning. | One-view calls are delegated. A test with both triples in one record expects `contradictory_records`. The list path is a different function. |
| Medium | `ParameterMemory` is used as a threshold binder because the name sounds like E272. | Development and selection contracts forbid `fit` for pivots. A test asserts slot count stays 0. |
| Medium | A frozen file is edited to make an import convenient. | Pull requests must show an empty diff on the frozen module list. New code imports symbols. It does not copy bodies and does not wrap by editing the source. |
| Medium | Persistence is claimed because a function survives `session_break`. | The ledger may say `retained_through_break`. It must not say that persistence outperformed fresh construction. E273's tie stands. |
| Medium | Numerical coincidence is scored as completion. | `completed_task` requires the required procedure and the matching dimension. `numerical_coincidence` also requires `collision`. `incorrect_execution` is a separate counter. The three can be true together, and completion stays false. |
| Low | Caps are raised because a fixture stored too many episodes. | The fixture is sized to 5 procedures and 0 episodes on the selection path. A `BudgetError` fails the test. Changing a cap is out of scope. |
| Low | The approval token is treated as a security boundary. | Text in the package repeats the `system.py` limitation. Tests use `approve`, not `_token`. |

## Open Questions

None remain that block this specification. The later-`execute` branch, including a different key, and the per-step mass tuple are specified in the execution contract and in PR 5. They are not open. The package location and the fixture source are decided below. Whether to register a further official experiment is not an open question of this phase. A positive `propose_fresh` retain is out of scope, not an open design choice.

## Key Decisions

1. **No successor experiment is registered.** E274 is the last frozen comparison in the current sequence. The next work is synthesis. A further official comparison would need its own decision after the contracts exist, and this document does not ask for that decision.

2. **Alpha 0.3 stays outside the research runtime.** `CognitiveRuntime` does not import the new package. The three activities in `runtime.py` stay the scaffold they are. The CLI gains no new writer command.

3. **No fourth loop.** Selection, planning, execution, and development are functions in a prototype package. They are not a coordinating loop installed beside acquisition, processing, and control. RQ-002 and RQ-003 stay open and are not implemented by these contracts.

4. **Contracts before new scored runs.** This specification is accepted or revised before any new module exists. Integration tests use fixed fixtures. They are not official results and they do not rescore E266 through E274.

5. **The accommodation relationship stays predefined.** `prescribe` and `RULE` are imported, not refit. A fixture-authored order of views is also predefined. Neither is evidence that Alpha discovered how storage positions relate to counting or how accumulated mass relates to summation. E274 remains rule-grounded selection, not independent discovery and not general semantic understanding.

6. **`ParameterMemory` is not a threshold binder.** E272's pivot is a closed-over number inside `_procedure`. 0.3 does not route thresholds through `ParameterMemory.fit`.

7. **Frozen modules are imported, not edited.** The first implementation step does not modify the module list in Goals. New files may call `Registry.retain`, `prescribe`, `_procedure`, `propose_fresh`, and `Evaluator.approve`.

8. **Comparison flags are not architecture acceptance.** `selector_improves_on_fixed_and_shuffled` true and `persistent_improves_on_retrieval` true do not set `architecture_improvement_claimed`. That flag stays false. `operation_selection_claimed` stays false for E273. `new_reduction_invented` and `general_semantic_understanding_claimed` stay false.

9. **Package location.** The new code lives in `prototypes/architecture_alpha_0_3/`. A subpackage under `prototypes/architecture_alpha/` was rejected because that directory is the frozen candidate, its `__init__.py` imports the milestone runner, and new files there would be reviewed as changes to the frozen tree. The cost of the sibling package is one more import root, already covered by `PYTHONPATH=src;prototypes`. That cost is smaller than mixing new seams into the frozen package.

10. **Fixture source.** The first integration fixture is a new hand-written fixture that imports the frozen procedures, the frozen approval rows, and `prescribe`. It does not extend the E274 resource-management records. It does not call `generate_case` or `_generate` at any stream id. `generate_case` raises only for stream 274 and `PRIOR_STREAMS`; any other id still runs `_generate` and returns official-shaped tasks with a scorer block. The cost of the new fixture is that its counts cannot be compared with the published 160 completions, 100 abstentions, and 20 refusals, and the physical story must be declared again as predefined. That cost is accepted because 0.3 is a contract test, not a replacement score. The cost of extending the E274 records, or of drawing them off-stream, is higher: the generator and the scorer know the required outcome, and replaying those rows would be read as a rescore. Those records stay frozen.

11. **Approval, refusal, and abstention stay distinct from completion.** A correct refusal is a handled decision. An abstention is not a completed task. A wrong operation is a failure even when the number matches. Dimensions stay attached to results.

12. **No self-approval and no silent rebuild.** `Registry.retain` still requires the evaluator token. A failed candidate is not retained and not rebuilt under another name. An unavailable selection is not replaced.

13. **Caps stay.** 64, 8, 4, 32, and 4. Resource counters stay separate from correctness.

14. **Development does not claim a new reduction, and 0.3 does not retain a new one.** The development path calls `propose_fresh(())` only. It does not call `Candidate.develop`, does not call `propose_fresh` on `SUM_APPROVAL`, and does not treat those approval rows as a training set that selects `threshold:sum:gt:0`. The grammar is not expanded. E273 did not invent the strict sum. A positive retain is out of scope and is not evidence about E273.

## PR Plan

No pull request in this plan runs an official seed stream or registers a successor experiment. No pull request publishes an archive or mints a DOI. Integration tests use fixed fixtures and `Evaluator.approve`. They must not call the official writers and must not embed those writers' entry-point names as strings. Each request leaves the frozen modules, result JSON, D-044 through D-062, and published archives byte-stable.

### PR 1 — Land the accepted specification

- Title: `Add Architecture Alpha 0.3 specification`.
- Files: `docs/ALPHA_0_3_SPEC.md` only, copied from this design after acceptance. No Python. No result JSON.
- Depends on: acceptance of this draft. Nothing else.
- Description: repository copy of the contracts, the test plan, the qualifications, and the later pull-request boundaries. Reviewers check that the `SelectionRecord` mapping table and the API sketch name the same fields, that `select_one` always audits, and that no experiment id, seed stream, or decision-log number was introduced. Do not land this request against a draft where those two texts disagree.

### PR 2 — Package skeleton and forbidden-key auditor

- Title: `Add Alpha 0.3 package skeleton and view auditor`.
- Files: `prototypes/architecture_alpha_0_3/__init__.py`, `prototypes/architecture_alpha_0_3/audit.py`, `tests/test_architecture_alpha_0_3_audit.py`.
- Depends on: PR 1.
- Description: the package imports `FORBIDDEN_KEYS`, `COUNT_NAME`, `SUM_NAME`, and `Budget` and asserts the caps and `Candidate().self_approve is False`. `audit_controller_view` is the only reject path. It raises `ControllerViewError` when a dict key or a string value is in `VIEW_FORBIDDEN`, including either procedure name stored as a value. Lists are walked. Tuples are not. `audit_view` is not called. No `prescribe` call yet. No writer import. Diff on the frozen module list is empty.

### PR 3 — Registry adapter over the frozen approval path

- Title: `Retain the frozen count and sum through Evaluator.approve`.
- Files: `prototypes/architecture_alpha_0_3/registry.py`, `tests/test_architecture_alpha_0_3_registry.py`.
- Depends on: PR 2.
- Description: build both procedures with `ThresholdTree` and `_procedure`, approve them on `COUNT_APPROVAL` and `SUM_APPROVAL`, retain them, and call `session_break`. Do not call `_prepare` or `_shared_prefix`. Assert function identity, origin `"constructed"`, ledger `source = "frozen_existing"`, swapped rows rejected, missing token raises `PermissionError_`, and a second retain does not overwrite. Assert the full snapshot: procedures 5, episodes 0, slots 0, design rows 0, fits 0, constructor trials 0, and `range` absent. A zero trial counter by itself is not the assertion. Assert the source of the adapter contains no self-approval bypass. Selection and planning are not in this request.

### PR 4 — Single-view selection and execution

- Title: `Execute one prescribed procedure with dimension attached`.
- Files: `prototypes/architecture_alpha_0_3/selection.py`, `prototypes/architecture_alpha_0_3/execution.py`, `tests/test_architecture_alpha_0_3_selection.py`.
- Depends on: PR 3.
- Description: `select_one` always calls `audit_controller_view` and then maps `prescribe` onto one `SelectionRecord`. It does not return the raw `prescribe` dict and does not reimplement `prescribe`. `execute_plan(system, plan)` uses `step["masses"]` and has no shared mass argument. Hand-written inventory and material views are views on which `prescribe` returns `execute`. Named cases for `incomplete_measurement` (including a null mass on an out-of-batch object), `identity_conflict`, `stale_evidence`, `conflicting_units`, and `contradictory_records`. The coincidence row is the hand-built scorer construction: `collision` true, required procedure equal to the one `prescribe` did not choose, masses whose count and sum agree within `1e-8`. It is not a `select_one` result on a consistent label. `completed_task` is false while `numerical_coincidence`, `dimensional_mismatch`, and `incorrect_execution` are true. The scorer object is local to the test. The full setup snapshot stays 5/0/0/0/0/0 with `range` absent. This request does not sequence two views.

### PR 5 — Sequence contract and later observation

- Title: `Plan an ordered list of views and invalidate a stale follow-up`.
- Files: `prototypes/architecture_alpha_0_3/planning.py`, `tests/test_architecture_alpha_0_3_planning.py`.
- Depends on: PR 4.
- Description: `plan_views` calls `select_one` on each view and returns `{"steps", "executable"}`. Each step keeps the mass tuple of that view's in-batch objects. Two steps do not share one tuple. `execute_plan` invokes steps only when `plan["executable"]` is true. A plan whose first decision is `execute` and whose second is not calls nothing, and the abstain or refuse step is not rewritten as `unavailable`. That case sits next to the missing-key test. The missing-key test still requires both decisions to be `execute` and the second `Registry.get` to miss, with no substitution. `consider_later_view` covers three branches: not `execute` (`plan_invalidated`), `execute` with the same key (`plan_still_supported`, no second invoke, scorer may still reject), and `execute` with the other key (`plan_invalidated`, `later_operation_changed`, that key is not called, `completed_task` stays false). Tests also cover two successive views on which `prescribe` returns `execute`, a second view whose in-batch objects differ, and a single contradictory record that still abstains. No new arithmetic and no grammar edit.

### PR 6 — Empty proposal, nothing retained

- Title: `Call propose_fresh on the empty tuple and retain nothing`.
- Files: `prototypes/architecture_alpha_0_3/development.py`, `tests/test_architecture_alpha_0_3_development.py`.
- Depends on: PR 3. Independent of PR 4 and PR 5 except for review order.
- Description: negative only. A second `Candidate` calls `propose_fresh(())`. Assert `programs == ()` and `heldout_rows_read == 0`, and assert that nothing is retained and `note_trial` is not called. Do not call `Candidate.develop`. Do not call `propose_fresh` on `SUM_APPROVAL`. Do not map the empty return onto `no_candidate`, `validation_failure`, `budget_exhausted`, or `budget_exhaustion`. A `retain` without a token raises `PermissionError_`. `self_approve` stays false. `PREDICATE_NAMES` stays the six strict names. Counters stay off the selection ledger. A positive retain is out of scope and is not an E273 result.

### PR 7 — Integration fixture executing the test plan

- Title: `Run the Alpha 0.3 fixed integration fixture`.
- Files: `prototypes/architecture_alpha_0_3/fixture.py`, `tests/test_architecture_alpha_0_3_fixture.py`.
- Depends on: PR 4, PR 5, and PR 6.
- Description: one hand-written scenario composes environment, audit, registry, single-view selection, the two-view plan, per-step masses, execution, all three later-view dispositions, and reuse after `session_break`. Development is invoked only as `propose_fresh(())` on its own candidate. The test encodes the pass conditions, confounds, and exclusions from the integration test plan. It does not call `generate_case` or `_generate`. It writes no result JSON. It is not a paper claim and not a release. `architecture_improvement_claimed` is not set.

## References

- `docs/PROJECT_OBJECTIVE.md`. Primary objective, two tracks, three-loop scaffold, biology as a source of ideas.
- `docs/CAPABILITY_EXPANSION.md`. Acquisition, processing, and control. RQ-002 and RQ-003 left open. No fourth loop.
- `docs/ARCHITECTURE_BLUEPRINT_ALPHA.md`. Candidate information flow. A passing milestone is not an accepted architecture.
- `docs/ARCHITECTURE_COMPONENT_CONTRACTS.md`. `Budget`, `Evaluator.approve`, `Registry.retain`, affine parameter memory.
- `docs/ARCHITECTURE_CHANGELOG.md`. E267 through E274 each installed nothing.
- `docs/DECISION_LOG.md`. D-058 through D-062. Not rewritten here. No archive digest copied.
- `docs/EXPERIMENT_REPORTS.md`. E272 closed-over pivot. E273 and E274 readings and the two result hashes.
- `docs/KNOWN_LIMITATIONS.md`. E264 through E269. E270 through E274 are not in that file.
- `prototypes/architecture_alpha/system.py`. `Budget`, `Candidate`, `Registry.retain`, `ParameterMemory`, `session_break`.
- `prototypes/architecture_alpha/grammar.py`. `PREDICATE_NAMES`, `extension_catalog`.
- `prototypes/architecture_alpha/e266.py`. `ThresholdTree`, `_procedure`, `propose_fresh`.
- `prototypes/architecture_alpha/operation_selection.py`. `FORBIDDEN_KEYS`, `RULE`, `prescribe`, `_execute_selected`, `_row_from_outcome`.
- `prototypes/architecture_alpha/threshold_sum.py`. `_construct`. G1 fold not searched.
- `prototypes/architecture_alpha/setpoint_transfer.py`. `propose_parameterized`, `select_parameterized`.
- `prototypes/architecture_alpha/capability_selection.py`. `select_capability`.
- `prototypes/architecture_alpha/evidence_gate.py`. `verify_applicability`.
- `prototypes/architecture_alpha/objective_relevance.py`. `assess_objective`.
- `prototypes/architecture_alpha/integrated.py`. `solve_problem`.
- `prototypes/architecture_alpha/transfer.py`. `_descriptor_match`. Not used by the 0.3 lookup path.
- `src/aia_research/runtime.py`. `CognitiveRuntime`.
- `experiments/E273/result.json`. SHA-256 `ace3f23195cb12b31506250229478db9d304fc145f001432f5262e44c90eb4e5`.
- `experiments/E274/result.json`. SHA-256 `d61fdda64a14367d66b864ee293bd9488656f4f5768012d6f688d785dba545af`.
