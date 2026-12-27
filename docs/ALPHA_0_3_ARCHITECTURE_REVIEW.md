# Architecture Alpha 0.3 — Post-Integration Architecture Assessment

Date: 2026-12-26.

This document reviews the implementation that exists after the seven Alpha 0.3 stages. It does not change that implementation, accept an architecture, register an experiment, or authorize Alpha 0.4 code.

Pinned state:

- Stage 7 commit: `0279c5156908bb7bbc5a4d4db8e44bfedc59ad12`, message “Run the fixed Alpha 0.3 integration fixture.”
- Specification: `docs/ALPHA_0_3_SPEC.md`, SHA-256 `65f83180c5da5e75f4d396b1c92293e87b91df740f2155d33bff3d55bf9eb238`, 84835 bytes. This review does not edit that file.
- Working tree at the start of the review: clean, on that commit.
- Full suite at that commit: 239 passed in 8.40s.

The 239 passing tests show that the defined suite matches the implementation. They are not 239 successful task executions, and they are not a performance figure.

## 1. What the fixture actually counted

`run_fixed_fixture` invoked a retained function 8 times. The selection ledger records those 8 executions separately from abstentions, refusals, unavailable decisions, plan invalidations, and the development ledger.

The fixture scorer, which lives in the test and is not a controller input, marked 5 completed rows among the executions it chose to score. The other invocations were deliberate adverse cases or were later withdrawn. Completion requires an execute decision, the required procedure, a numeric match within `1e-8`, and the matching dimension. A later review can withdraw credit even when the number and the dimension were right.

| Invocation | Procedure | Output | How the scorer treated it |
|---|---|---|---|
| Ordered inventory | count | 3.0 object | Completed |
| Ordered material | sum | 1.0 kilogram | Completed |
| Material view of the inventory measurements | sum | 2.5 kilogram | Completed |
| Inventory coincidence, scored as if the required procedure were the sum | count | 1.0 object | Not completed |
| Material coincidence, same masses | sum | 1.0 kilogram | Executed so the dimensions can be compared. Not given a second coincidence credit |
| Explicit execution after a still-supported review | count | 3.0 object | Completed |
| Count executed, then a stale follow-up | count | 3.0 object | Number kept on the record. Credit withdrawn. Counted as an incorrect execution because it is an execution that is not a completed task |
| Reuse after `session_break`, different object identities | count | 1.0 object | Completed |

The inventory coincidence is one execution and three true diagnostic flags at once:

- `numerical_coincidence`, because the hidden required procedure is the one `prescribe` did not choose, collision is true, and the scalars match within `1e-8`.
- `dimensional_mismatch`, because the count result is `object` and the hidden required dimension is `kilogram`.
- `incorrect_execution`, because the decision is `execute` and `completed_task` is false.

Those flags describe different failure characteristics of the same row. They are not mutually exclusive, and they are not three separate events. E274 already recorded the same overlap: a numerical coincidence is also a dimensional mismatch and an incorrect execution, and those classes are not three successes. The Alpha 0.3 fixture repeats that rule on one hand-written row. It does not rescore E274.

The scorer totals attached to the fixture are therefore 5 completed rows, 1 numerical coincidence, 1 dimensional mismatch, and 2 incorrect executions. The second incorrect execution is the count that a stale follow-up made ineligible. Abstentions, refusals, and the unavailable preflight are handled decisions or refusals. They are not among the 8 executions and they are not completed tasks.

No quotient of completed rows over executions, and no quotient of tests over anything, is a result of this review.

## 2. Current architecture map

Two code lines exist, and they do not call each other.

The research runtime is `src/aia_research/runtime.py`. `CognitiveRuntime` stores observations, episodic payloads, predictions, proposals, grants, outcomes, and learning candidates in SQLite. Its working state is an in-memory list with a capacity of 32. Learning requires a separate approver through `approve_learning`. A search of `src/` finds no import of `architecture_alpha_0_3`. The three-loop description in `docs/PROJECT_OBJECTIVE.md` remains a conceptual scaffold. Alpha 0.3 does not add a fourth loop and does not sit inside those methods.

Architecture Alpha is `prototypes/architecture_alpha/`. E266 through E274 are frozen there, with their writers, generators, and result files. Alpha 0.3 imports a small set of those symbols. It does not edit them.

Alpha 0.3 is `prototypes/architecture_alpha_0_3/`. It is an integration prototype. Its public surface is the auditor, the retention adapter, single-procedure execution, ordered planning and invalidation, the empty-evidence check, and one fixture. A `Candidate` still carries episodic memory, parameter memory, and `develop`, because those objects are constructed with the candidate. The 0.3 package never calls them.

```text
hand-written view
    -> audit_controller_view
    -> select_one
         -> frozen prescribe
    -> plan_views
    -> validate_plan
         -> audit and prescribe again
         -> Registry.get
         -> Evaluator.approve
    -> execute_plan
         -> execute_retained
         -> stored function
    -> consider_later_view
         -> select_one
         -> no procedure call
    -> check_empty_evidence
         -> propose_fresh(())
         -> no retain
```

The fixture authors the view order, the object records, and the accommodation triples. `prescribe` applies the frozen map. Nothing in this path derives that map.

## 3. Component inventory

### Environmental observations

- Location: view dictionaries built in `fixture.py`. There is no environment module.
- Interface: `environmental_view` and the named observation builders. A view contains `objects`, an optional `downstream` record, and a prose `statement`.
- Objects have `identity`, `mass_kg`, `in_batch`, and `epoch`. Downstream has `epoch` and a list of balances. Each balance is `quantity`, `unit`, `transition`.
- Dependencies: the two frozen triples `INVENTORY` and `MATERIAL` from `operation_selection.py`.
- Status: hand-authored fixture records. Each experiment from E267 through E274 also built its own records. There is no shared store of entities that outlives a view.
- Predefined: which objects exist, which masses are in batch, which triple is attached, and the order of views.

### Information auditing

- Location: `audit.py`.
- Interface: `audit_controller_view(view) -> None`. `normalize_field_name`. `ControllerViewError`. `VIEW_FORBIDDEN`.
- Behavior: walks dicts, lists, and tuples. Rejects a field whose normalized spelling is in the denylist. Rejects a string value that is or contains `threshold:count:gt:0` or `threshold:sum:gt:0`. Ordinary prose that contains “request” or “scorer” passes. The field name `request` does not.
- Dependencies: frozen `FORBIDDEN_KEYS`, plus the 0.3 additions `request`, `nonauthoritative_text`, `scorer`, `secret_labels`, `nominal_operation`, `expected_decision`, and both procedure names.
- Limit: the auditor sees only the object it is given. It does not inspect caller variables, closures, or a side channel. `ExpectedOperation` is not a forbidden spelling. Passing the audit is not a proof of information-flow security.
- The frozen specification still says exact membership and no tuple walk. The implementation is stricter. The specification file was not edited to match.

### Capability selection

- Location: `planning.select_one`. The decision rule is frozen `prescribe` in `operation_selection.py`. `planning.py` is the only 0.3 module allowed to import `prescribe`.
- Interface: `select_one(view) -> dict`. The record has `decision`, `capability_key`, `reason`, `keys_read`, `masses`, `input_dimension`, `output_dimension`, `eligible`, and `status`. `capability_key` is copied from `prescribe`'s `operation` only when the decision is `execute`.
- Map: `("storage_position", "position", "one_position_each")` selects the count. `("material_load", "kilogram", "add_mass_each")` selects the sum. Any other shape abstains or refuses in the frozen order: incomplete measurement, identity conflict, missing downstream, stale evidence, contradictory records, conflicting units.
- Output dimension is copied from the frozen `DIMENSION` map, `object` or `kilogram`. It is not inferred from the number. Input dimension is the unit inside the triple that the map associates with the selected name.
- The controller does not receive the required procedure, the expected number, or the scorer.

### Procedural memory and retention

- Location: frozen `Registry` in `system.py`, adapted by `registry.py`.
- Interfaces: `retain_approved`, `retain_frozen_procedures`.
- A new key is stored only when `Evaluator.approve` returns an `Approval` whose token matches the evaluator, and only through `Registry.retain`. The same function on an occupied key is `already_retained`. A different function is `conflict` and does not replace the stored function. A missing token raises `PermissionError_` before the registry writes.
- After setup the snapshot is procedures 5, episodes 0, slots 0, design rows 0, fits 0, constructor trials 0, `range` absent, `self_approve` false. The five procedures are the candidate's `min`, `max`, and `sub`, plus the retained count and sum.
- Origin on the stored procedure remains `"constructed"`. The 0.3 ledger records `source = "frozen_existing"` so that origin is not read as a claim that 0.3 synthesized the sum.
- `session_break` clears parameter slots only when `persistent_parameters` is false. The registry is unaffected. The fixture's functions are the same objects after the break.

### Ordered planning and validation

- Location: `planning.py`.
- Interfaces: `plan_views(views)`, `validate_plan(system, plan, evaluator)`, `execute_plan(system, plan, evaluator)`.
- `plan_views` requires a tuple, calls `select_one` in author order, and stops at the first decision that is not `execute`. It assigns `position` and a deep copy of the view. `executable` is true only when every included step says `execute`.
- `validate_plan` checks shape, invalidation, positions, executability, `self_approve`, structure, a fresh `select_one` of each stored observation, registry presence, origin, name, and `Evaluator.approve` on the matching contract. Approval rows are read only after the structural checks. A failing check returns before `execute_retained`.
- If any step fails, no step is invoked. The earlier valid step is not partially executed. A non-executable plan is not rewritten as `unavailable`.
- The evaluator argument is the approval authority required by `execute_retained`. It is not a scorer.

### Execution

- Location: `execute.py`.
- Interface: `execute_retained(system, capability, masses, dimension, evaluator, procedure=None)`.
- Order: unknown name, dimension mismatch, invalid input, `self_approve`, missing key, origin other than `constructed`, caller function different from the stored function, then `Evaluator.approve`, then `stored.predict`.
- Input must be a tuple of finite ints or floats. Booleans and numeric strings are rejected.
- Outcomes include `unknown`, `dimension_mismatch`, `invalid_input`, `refused`, `unavailable`, `unapproved`, `conflict`, `procedure_error`, and `executed`. There is no fall-through to the other procedure and no `completed_task` field.
- A plan step's masses are the in-batch masses of that step's own view. The count output is not passed into the sum.

### Plan invalidation

- Location: `consider_later_view` in `planning.py`.
- Interface: `(system, executed, later_view)`.
- The later view is audited and prescribed. The review calls no procedure.
- A later non-execute decision invalidates the plan and keeps the later reason.
- A later execute decision with a different key invalidates the plan with `later_operation_changed` and does not call the new key.
- The same key returns `plan_still_supported` and does not invoke again. A later explicit `execute_plan` can still run the original plan. Eligibility is not completion.
- Invalidation sets `validity` to `invalid` on the execution record and, when present, on the plan. It does not rewrite steps, outputs, or the prescribed key. `plan_revised` stays false.
- The anchor is the last invoked capability, or the last prescribed execute capability if nothing has run.

### Development and admission

- Location: `development.py`.
- Interfaces: `check_empty_evidence(system)`, `retain_without_approval(...)`.
- The check calls frozen `propose_fresh(())` and nothing else. On an empty tuple the proposer returns before schema selection, covariance, pivots, and synthesis. Programs are empty. Held-out rows read are 0. The proposer does not receive the candidate and does not call `note_trial`.
- The check records that return. It does not approve it, retain it, or rename it to `no_candidate`, `validation_failure`, `budget_exhausted`, or `budget_exhaustion`.
- A patched nonempty proposal is recorded and stays ephemeral.
- `retain_without_approval` calls `Registry.retain` with no `Approval`. The registry raises `PermissionError_` before it stores a procedure.
- The development candidate in the fixture is separate. Its counters are not added to the selection ledger. A second call on the selection candidate leaves the count and sum identities unchanged.
- `Candidate.develop` is not called. `propose_fresh(SUM_APPROVAL)` is not called.

### Fixture

- Location: `fixture.py`, tests in `tests/test_architecture_alpha_0_3_fixture.py`.
- `run_fixed_fixture()` takes no scorer argument. It composes the interfaces above and returns their records, two separate ledgers, and the candidate.
- It writes no file under `experiments/` or `logs/`. It imports no writer and no `generate_case`.

### Frozen mechanisms exercised only outside this package

These exist and have experiment records. They are not called by Alpha 0.3, so they are not part of the integrated path:

- `Candidate.develop` and `range_proposals`
- `EpisodicMemory.add` and `nearest`
- `ParameterMemory.fit` and `predict`
- `grammar.closed_grammar` and `extension_catalog`
- `anti_unify`
- `generate_case` and the E274 writer
- `evidence_gate`, `objective_relevance`, `capability_selection`, `setpoint_transfer`, `threshold_sum`, `integrated`, `transfer`
- `CognitiveRuntime`

Describing one of those as part of the Alpha 0.3 architecture would overstate what the fixture runs.

## 4. Information-flow analysis

### A. Environmental observation

What crosses: identities, masses, batch membership, a downstream epoch, and one or more accommodation triples. The fixture also attaches a prose statement.

What is retained: a deep copy on the plan step.

What is discarded: out-of-batch masses, by the mass filter. The prose statement is not read by `prescribe`.

Assumed true: the author has already decided which objects belong together and which requirement applies.

Independent check: the auditor can reject a forbidden field. It cannot check that the masses are the right masses.

Missing or contradictory: a null mass abstains before the downstream record is read. Duplicate identities abstain. A missing downstream record abstains. An epoch other than `current` refuses. Two known triples, or a known triple mixed with an unknown one, abstain as `contradictory_records`. Only unknown triples abstain as `conflicting_units`. The sequence path does not repair a contradictory record.

### B. Controller-view construction and auditing

What crosses: the view object alone.

What is retained: nothing inside the auditor. Hits are raised and discarded with the exception.

What is discarded: the exception is not an abstention and not a refusal.

Assumed true: every channel that could carry an answer is a field or a string inside this object.

Independent check: tests plant a procedure name as a value, an `expected_output` field, and a `scorer` field. All three raise. Legitimate observations pass.

Hidden dependency: normalization collapses case, camel case, underscores, hyphens, and spaces. It does not apply synonyms. A future field that means “expected output” under another name would pass.

### C. Interpretation and selection

What crosses: objects and downstream. `prescribe` returns a decision, an internal operation name or null, a reason, and the keys it read.

What is retained: the mapped record. The raw `prescribe` dict is not returned.

What is discarded: the operation name, unless the decision is `execute`. Masses are omitted unless the decision is `execute`.

Assumed true: the frozen two-entry map is the correct relationship for this environment.

Independent check: the test compares the selected key with `RULE` after the call. The view itself does not contain the procedure name.

Missing or contradictory: see the order in section A. The 0.3 code does not reimplement that order.

### D. Episodic and procedural memory

What crosses into procedural memory: an approved count closure and an approved sum closure, during setup.

What is retained: the function objects, under their names, for the life of the candidate.

What is discarded: an unapproved proposal, a second function for an occupied key, and every development return.

Episodic memory receives nothing on this path. Parameter memory receives nothing. The execution number lives on the plan record in the caller. It is not written back as an episode, a parameter, or a new procedure.

Assumed true: the two procedures remain applicable to later batches that use the same triples. The fixture's reuse case checks identity, not a new kind of problem.

Independent check: function identity before and after `session_break`, the empty-evidence check, and the patched proposal. Snapshot counters. `range` remains absent.

### E. Plan construction and validation

What crosses: an ordered tuple of views. No goal object and no dependency list.

What is retained: steps in that order, each with its own masses.

What is discarded: views after the first non-execute decision. They are not selected.

Assumed true: the author's order is the plan. A step does not depend on an earlier step's output.

Independent check: `validate_plan` runs `select_one` again. A mutated observation, a swapped key, a wrong dimension, or a non-tuple mass fails the whole plan before any call.

Missing or contradictory: the whole plan is rejected. The failure names the affected step when the validator has a position. No alternative procedure is substituted.

### F. Retrieval and execution

What crosses: capability name, that step's mass tuple, the prescribed output dimension, the candidate, and the evaluator.

What is retained: the numeric output, the dimension, the trace `retrieve`, `approve`, `invoke`, and the function-identity flag.

What is discarded: the approval token. It is not stored on the result. The other procedure is not consulted.

Assumed true: a procedure that passes the frozen approval rows is the procedure that should run on this batch. Re-approval uses those fixed rows, not the current observation.

Independent check: the test recomputes the strict count and the strict sum from the masses. Equal scalars with different dimensions stay different results.

### G. Result handling and invalidation

What crosses: the execution record and one later view.

What is retained: the original steps and, if a step already ran, its output. Both capability names are recorded. The invalidation reason and the affected step are recorded.

What is discarded: eligibility, when the later view disagrees. The replacement procedure is not started. No new plan is stored.

Assumed true: disagreement with the anchor capability means the old plan must not be treated as finished. Agreement means the old plan may still be executed later, by a separate call.

Independent check: a monkeypatch that raises inside `execute_retained` stays silent during `consider_later_view` and during `execute_plan` on an invalidated plan.

### H. Development and admission

What crosses: an empty tuple, or, in the patched test, a proposal the check did not ask to synthesize.

What is retained: the proposal record in the return value.

What is discarded: any program inside that proposal. No registry write. No episode. No slot. No trial.

Assumed true: absence of training rows is sufficient reason to admit nothing. The check does not try to decide whether the grammar is too small.

Independent check: registry snapshots and function identities before and after. `Registry.retain(None)` raises.

### Hardcoded relationships

- The two accommodation triples and `RULE`.
- `DIMENSION` and the input-unit table.
- The approval rows `COUNT_APPROVAL` and `SUM_APPROVAL`.
- The strict comparison `value > 0` inside the frozen closures.
- The author order of views.
- The decision to stop the plan at the first non-execute view.
- The whole-plan rule that a bad later step prevents an earlier good step from running.
- The development rule that the only proposer call is `propose_fresh(())`.
- Class caps 64, 8, 4, 32, and 4. Alpha 0.3 reads them and does not assign new ones.

## 5. Kinds of intelligence

These are separate. A pass on one row is not the next row.

| Capability | Status | What it actually depends on |
|---|---|---|
| Perception and environmental representation | Demonstrated in a fixed fixture | Hand-authored view dictionaries. No shared world |
| Recognition of entities and relationships | Demonstrated in a separate experiment, and exercised by the fixture | E274 and `prescribe`. The relationship is the predefined map |
| Episodic retrieval | Demonstrated in a separate experiment | E267 checkpoint recall. Zero episodes in the 0.3 fixture |
| Structured memory | Not implemented | Triples exist only as fields on a view |
| Procedural retrieval | Implemented, integrated, tested, and demonstrated in the fixture and in E273–E274 | Name lookup in `Registry` |
| Procedure construction | Demonstrated in separate experiments | E265–E273. The 0.3 path calls the proposer on an empty tuple and keeps nothing |
| Capability composition | Demonstrated in a separate experiment | E267 `compose_affine`. A 0.3 step does not feed its output to the next step |
| Objective interpretation | Demonstrated in separate experiments | E270–E274. Each rule was written in advance |
| Planning | Implemented for prescribed views. Tested. Demonstrated in the fixture | Author order. Stop at the first non-execute view |
| Execution | Implemented, integrated, tested, demonstrated | `execute_retained` after re-approval |
| Error detection | Implemented for the frozen failure reasons and for plan invalidation | `prescribe`, validation, and the test scorer |
| Plan revision | Not implemented | Invalidation records the disagreement and stops |
| Learning and consolidation | Proposed only for anything beyond admission control | The 0.3 development path is a refusal |
| Resource allocation | Proposed only | Caps exist. Nothing schedules work or turns a component off |

Fixed rules or hand-authored representations carry selection, plan order, dimensions, approval, and the decision to admit nothing. The integrated path shows that those pieces can be called in one order. It does not show that the system derived them.

## 6. Memory assessment

| Form | What exists | Used by the 0.3 path |
|---|---|---|
| Active working state | The plan dict, the execution dict, and `CognitiveRuntime.WorkingState` | The plan dict only. The runtime working state is a different program |
| Episodic memory | `EpisodicMemory`: a list of `(family, Example)` numeric rows. `nearest` is squared Euclidean distance among rows of equal length | Not called. Fixture episodes stay 0 |
| Procedural memory | `Registry`: a dict from name to one function. Occupied names are not replaced. The registry survives `session_break` | Yes. Count and sum |
| Structured relationships | The frozen `RULE` dict of two triples | Read by `prescribe`. Not stored as memory |
| Parameter memory | `ParameterMemory.fit`: one affine intercept and weight on the first input, at most 4 slots | Not called. E272's nonzero threshold is a closed-over pivot, not a slot |
| Persistent storage | In-process objects. The research runtime has SQLite. Alpha does not write the fixture there | Process lifetime only |
| Retrieval and reactivation | `Registry.get` by exact name. Episodic nearest-neighbor is unused here | Exact name only |
| Consolidation | No operation moves an execution into a procedure, an episode, or a chunk | Absent |
| Reconstructive retrieval | No operation rebuilds a view from stored episodes | Absent |
| Learned chunk formation | No mechanism | Absent |

Information does not move between these stores on the Alpha 0.3 path. Setup writes procedures. Execution writes a local result dict. Development writes nothing. An episode cannot change which procedure is legal. A procedure result cannot become an episode. A parameter slot cannot become a threshold. The most important missing memory interaction is a write from an observation into a structure that a later, different decision can read without the author building a new view. That interaction is also the precondition for consolidation. Nothing in the current stores provides it.

This comparison does not claim that a human memory system has been reproduced. The project objective treats biology as a source of ideas, not as a blueprint.

## 7. Learning and capability development

`propose_fresh` can construct at most four programs. With rows present, the schema is `count` when every label is an integer between 0 and the input length, and `sum` otherwise. One covariance against a count of values above the pooled median chooses `gt` or `lt`. Pivots are 0 plus pooled training values, nearest to 0 first, padded with 1 and -1 only to fill four entries. The closure adds one or the value itself for each input on the chosen side of the pivot. Held-out rows are not read by the proposer.

With no rows, it constructs nothing and searches nothing.

The closed grammar can name `min`, `max`, `sub`, `range`, `inverted_range`, three constants, and arithmetic wrappers of those bases. The fold catalog can name six predicates (`gt0`, `lt0`, `eq0`, `ne0`, `gt1`, `lt1`) and four updates (`inc`, `add`, `keep`, `replace`). E266 recorded `search_space_insufficiency` for an open interval. A single threshold cannot state that conjunction. E273's sum was a schema the proposer already contained. The draw did not invent a reduction.

What is learned from examples, in the experiments that actually train: which of the two schemas fits the label shape, which direction one covariance supports, and which of up to four pivots passes `Evaluator.approve` at mean absolute error `1e-8`. What is predefined: the templates, the strict comparison, the trial cap, the alphabets, and the approval rows.

What is independently validated: `Evaluator.approve` on rows the proposer does not receive. Alpha 0.3 uses that check when it retains the frozen count and sum, and again before each execution. The empty-evidence path does not call it, because there is nothing to approve.

What can persist: a retained function, until the process ends. E273's persistent arm and fresh arm completed the same 120 sums in the same 80 trials, so persistence did not outperform building the procedure again. What can transfer: E273 held out longer rows and one off-alphabet value inside the same sum family. E268's descriptor retrieval moved stored counts across its retrieval tasks. E266's accepted abstraction did not supply a new pivot, an interval, or a sum. None of those transfer paths are in the 0.3 package.

Composition: the registry can hold two procedures, and the fixture can call them in author order. Neither call's output is an input to the other. There is no combiner.

Vocabulary insufficiency: E266 has an explicit insufficiency outcome for the interval. Alpha 0.3 has no such outcome. An empty proposal is an empty proposal. It is not a detection that the grammar is too small, and it is not a request to enlarge it.

Procedure reuse, parameter adaptation, compositional learning, and a new operation are four different claims.

- Reuse is what the fixture and E274 demonstrate.
- Parameter adaptation, in E272, is a temporary closure around an observed number. `ParameterMemory` is not that mechanism, and 0.3 does not call it.
- Compositional learning is what E267 scored as an affine image of a stored count. It is not the 0.3 plan.
- A new operation is what E273, E266, and the empty-evidence check did not produce.

Proposal generation is not successful learning. The patched proposer in the fixture test returns a program. The check records it and leaves the registry unchanged.

## 8. Planning and adaptation

Plans are prescribed. `plan_views` does not search. The conditions it can recognize are the conditions `prescribe` already returns, and those conditions were written before E274 ran. The fixture does not infer them.

A plan is a tuple of steps. There are no dependency edges. Intermediate outputs do not affect later steps. Two steps share a plan and do not share a mass tuple.

The system can reconsider a previous decision only in the weak sense that a later view can mark the plan invalid. It cannot identify which earlier assumption is still valid, and it cannot keep a finished step while replacing an unfinished one. Before execution, preflight throws away the whole plan, including a valid earlier step. After execution, invalidation keeps the number on the record and removes completion credit. Neither behavior builds a replacement.

Failure changes a flag. It does not change the next planning rule. The next call, if someone writes one, would be another hand-authored view list.

The minimum architectural change that would move this toward evidence-responsive planning has two parts, and the first is not a planner.

1. A current environmental record must exist apart from the plan, so a change has somewhere to be written.
2. After invalidation, a new plan object may be built by reading that record and the registry. The old plan stays as history. The review still must not execute the replacement while it is deciding.

Calling `prescribe` on the later view and executing the new key would reuse today's map and would name the result replanning. That change is not evidence-responsive planning. This assessment does not implement either part.

## 9. Resource efficiency

The project objective asks for a computationally efficient architecture, and D-004 places the work on a live CPU. The Alpha experiments that reported cost used no GPU. The 0.3 path is a short Python walk over small tuples, with NumPy available to the frozen proposer and to parameter memory. The fixture does not call either of those numeric paths except for the empty proposer, which returns immediately.

What is collected on the fixture: `wall_time_ns` and `process_time_ns` around the whole run, plus counters for selections, executions, retrievals, memory reads, and memory writes. Selections include the second `select_one` inside validation, so the selection count is larger than the number of authored views. That double walk is real overhead, and it is currently invisible except as a larger counter.

What is not collected:

- Per-boundary time. Auditing, prescribing, approval, and the call are one interval.
- Resident set size and allocation deltas. E266–E274 recorded a process RSS. The fixture does not.
- Bytes retained against bytes discarded.
- Cost of `Registry.get` as the registry grows. The fixture registry has five procedures.
- Cost of episodic nearest-neighbor search. It is not on this path. Its cost is unmeasured here and would be linear in the episode list.
- Planner overhead separated from execution.
- Whether a component did no work. The proposer is inactive during selection only because the fixture does not call it then. Nothing schedules that inactivity.
- Concurrency. There is none.
- GPU time. There is no GPU work to time. Absence of a GPU call is not a measurement of CPU efficiency.
- A service-level objective. The specification sets none, and this review does not add one.

E273 and E274 each published a quotient of whole-run process time over one arm's completed tasks. Both decision records say the quotient is not an exclusive cost. Alpha 0.3 correctly refuses to compute it. Small fixture runtime does not demonstrate scalability. The caps bound a candidate. They do not show that the architecture remains cheap when entities, episodes, or plan length grow.

Measurements worth collecting on a later design, still without turning them into an accuracy score: per-boundary wall and process time, peak resident memory, registry size, episode count, plan length, validation rewalks, and bytes stored after a session. Those numbers belong beside correctness counters, not inside them.

## 10. Experimental evidence synthesis

E266 through E274 were each run once. Their scores are not additive. A higher count in one experiment is not a term in the next. `architecture_improvement_claimed` is false in every one of these readings. Alpha 0.3 assigns no experiment id and does not rescore them.

| Record | What the draw supports | What it does not support |
|---|---|---|
| E266 | One-step anti-unification of two zero-pivot counts. The accepted abstraction tied exact retrieval and did not beat fresh synthesis. The interval is outside the vocabulary | A cheaper route to a new threshold, an interval, or a sum |
| E267 | On that bench, keeping procedures and episodes across breaks solved more of the authored problems than fresh, retrieval-only, or session construction. Full solved 160 of 160 scored problems. Retrieval solved 40. Session construction solved 60. Fresh solved 20 | Adaptive coordination. The arms did not include a fixed schedule. Equal constructor trials were not equal work. An accepted architecture |
| E268 | Descriptor retrieval transferred stored counts on 120 of 120 retrieval tasks. Exact-key retrieval transferred 20 of 120 | Contextual construction. It applied the lying request on 20 of 20 |
| E269 | An evidence check that does not see the request accepted 20 supporting records, refused 20 stale records, and abstained on 20 missing and 20 conflicting records | A hidden label that names the other count. That label was still accepted |
| E270 | A predefined side-of-zero check accepted, refused, or abstained with the reference | Performing the other count by refusing the stored one. General objective reasoning |
| E271 | Independent facts selected 20 above-counts and 20 below-counts. Construction completed 40 missing-count tasks when rows were present and executed 0 when they were empty | General semantic understanding. A setpoint other than the two prepared counts |
| E272 | A temporary closure bound the existing strict count to one observed nonzero setpoint | A generic parameter slot. The pivot is closed over. The frozen E271 selector was not changed |
| E273 | Training rows selected the existing strict sum above 0. Validation rejected 20 alphabet aliases. The approved callable completed 120 held-out sums and was reused after the break. Fresh construction matched the 120 sums and the 80 trials. Empty training executed 0. The count control's 38 numeric matches were not sums | A new reduction. An advantage for persistence. Operation selection |
| E274 | The predefined map selected the stored count or the stored sum. The selector completed 160 tasks, 80 and 80, with 0 incorrect executions, 100 abstentions, and 20 refusals. Fixed and shuffled arms produced the coincidences and mismatches. No scored task constructed a procedure | Discovery of the map. General semantic understanding. A new reduction. An accepted architecture |
| Alpha 0.3 fixture | The retained procedures, the auditor, the map, ordered execution, whole-plan refusal, invalidation, and empty-evidence admission can run in one process | A discovered relationship. A revised plan. A new procedure. A performance result |

Repeated constraints:

- A numeric match is not the other operation.
- Abstention and a correct refusal are not completed tasks.
- Approval is required before a procedure is stored. `self_approve` stays false.
- Empty training does not yield a program.
- The grammar that was searched does not express an interval, and compressing two counts did not create a new operation.
- Where persistence and fresh construction were compared on the same sum family, they tied.
- Comparison flags do not accept an architecture.

Architectural hypotheses with no implementation in this path: a world that outlives a task, a plan derived from that world, revision of a plan, transfer of an execution into memory, and discovery of an operation the grammar cannot already name. RQ-002 and RQ-003 remain open and are not implemented here.

Evidence labels, kept separate: the 239 tests and the fixture are implementation verification. E266–E274 are synthetic mechanism evidence for the narrow claim each decision record states. Biological correspondence is not established. Architectural evidence for the project objective is not established.

## 11. Unresolved architectural problems

Ordered by how strongly they block the next step:

1. There is no environmental record independent of a task. Selection, planning, execution, and invalidation all consume a view the author assembled for that decision. This is the structural bottleneck.
2. The accommodation relationship is a fixed map. The system applies it. It has not derived it.
3. Plan order is the view order. Steps do not depend on each other. Invalidation does not build an alternative.
4. Memory forms do not exchange information. Procedural reuse works. Observation does not become memory that a later decision can use.
5. The development path can refuse a proposal. It cannot notice that the grammar is insufficient, and the experiments say the current grammar does not become a new operation by being searched again.
6. The auditor is a denylist over one object. It is the right gate for planted fields. It is not a model of what the controller knows.
7. Resource behavior under growth is unmeasured. The caps are small on purpose. That is not a scalability result.
8. The research runtime and Architecture Alpha remain different approval systems. Joining them would make a prototype look like the runtime. That join is not justified.

Alpha 0.3 orchestrates predefined relationships. It does not independently discover those relationships. It can tell that a later view prescribes a different stored procedure. It cannot construct a better plan in response.

## 12. Alpha 0.4 options

Both options reuse the 0.3 package as a frozen integration reference. Neither adds a fourth loop, a universal controller, or a renamed copy of `prescribe`. Neither is a request to start coding from this document. A later design would have to be accepted before implementation, in the same way Alpha 0.3 was specified before it was built.

### Option A — A task-independent environmental record

Central change: entities, properties, relationships, observations, and requirement records live in one store. A controller view is a projection of the current store, not a dictionary written for one call.

Problem addressed: bottleneck 1, and the memory gap that keeps later decisions from seeing an earlier change.

Reused: the auditor, `select_one`, `validate_plan`, `execute_plan`, `consider_later_view`, the registry, and the empty-evidence check. `prescribe` stays the frozen map during the first slice, so a projection test is not secretly a new selector.

Must change: the fixture's role. It would load and update the store. It would stop being the place that invents a fresh view for every branch. No frozen Alpha file needs to change for a projection that calls the existing functions.

New mechanism: an explicit store with identity, properties, time or epoch, and requirement records. The projection function is the only new seam. It must be able to omit a mass, duplicate an identity, drop a requirement, or attach two requirements, because those are the cases the current safeguards already know.

Observable capability: one store supports an inventory requirement and a material requirement, then a change to a mass or an epoch, and the existing safeguards still abstain, refuse, invalidate, or execute with the right dimension. The author does not hand a new view to `plan_views` for each of those moments.

Smallest implementation: the store, the projection, and a fixture that performs two requirements and one edit. No replanner. No new procedure. No grammar edit.

Tests: projection outputs pass the auditor. Planted scorer fields never enter the store's controller projection. Hidden expected values stay in the test. Whole-plan refusal and invalidation still call nothing when they should. Episode and slot counters stay at the values the projection claims. No writer and no seed stream.

Resources: the store is the first structure whose size can grow with entities rather than with a fixed five-procedure registry. The first tests should record store size, projection time, and resident memory beside the existing counters. They should not divide those times by completed tasks.

Failure modes: the store becomes a second copy of the view, filled by the test with the correct triple at the moment of the call. The projection leaks a procedure name or an expected number. A property edit is visible in the store and invisible to the projection.

Success: a later decision reads a change that an earlier decision wrote, and the existing count or sum runs only when the projected record is one the frozen map can execute.

Falsification: every competent behavior still requires the author to place the correct accommodation triple into the record at decision time, or the projection cannot represent a missing, stale, or contradictory record without a special case outside the store.

### Option B — A replacement plan after invalidation

Central change: `consider_later_view` may build a new plan object from the later observation and the registry. The old plan remains stored and is not executed.

Problem addressed: bottleneck 3, in isolation.

Reused: invalidation records, `plan_views`, `execute_plan`, and the rule that the review itself does not call a procedure.

Must change: the invalidation contract. Today `plan_revised` is false and no replacement exists. A new plan would be a different object, not a mutated old one.

New mechanism: a function that returns the old plan, the invalidation record, and an optional next plan. Executing the next plan would be a separate call.

Observable capability: after a later view prescribes the sum, the count plan is invalid, a new one-step sum plan exists, and the sum has not run until an explicit execute.

Smallest implementation: that function, on the current hand-written views.

Tests: the replacement is not invoked during the review. A missing replacement procedure yields `unavailable` for the new plan and does not fall through. The old output stays on the old record and is not marked `completed_task` by the controller.

Resources: one extra `select_one` and one extra validation. Small, and not informative about scale.

Failure modes: the “new plan” is the later view executed immediately. The old plan is overwritten. A contradictory record is repaired by splitting it into two steps. The frozen map is described as if the system had derived a strategy.

Success: the system can hold an invalidated plan and a candidate successor at the same time, and only an explicit, validated execute runs the successor.

Falsification: the successor is correct only because the test authored the later view as the answer, which is the situation Alpha 0.3 already has. In that case the new function has renamed `select_one`.

### Comparison

Option B is smaller, and it is the wrong first cut. On today's inputs the successor plan is whatever view the author wrote next. Shipping it would add a second plan object without giving the system anything new to think about. It would also be easy to describe, incorrectly, as adaptive replanning.

Option A is larger and is the constraint the other work sits on. Plan revision needs a place where a change is recorded. Capability discovery needs a place where experience accumulates. Selection needs a record it did not receive pre-labeled for one call. The environmental store is that place. Keeping `prescribe` frozen during the first slice makes the test about representation rather than about a quiet rewrite of the map.

A third direction, another stored procedure or a larger grammar, is deferred. E273 did not invent the sum. E266 did not get a new operation from compression. The project objective is not served by accumulating one more procedure on the same hand-written script.

## 13. Recommendation

The next design should be Option A. Alpha 0.4, when it is specified, should give the controller an environmental record that outlives a single view, and should project that record into the controller view Alpha 0.3 already knows how to audit, select, execute, and invalidate.

Proposed sequence, none of it started by this review:

1. Write an Alpha 0.4 specification for the store and the projection only. Keep Alpha 0.3 and `docs/ALPHA_0_3_SPEC.md` unchanged. Do not register E275.
2. Implement the store and the projection in a new package or a clearly separated module. Do not modify frozen Alpha, `CognitiveRuntime`, or the 0.3 modules to make the projection pass.
3. Test two requirements and one edit against the existing safeguards. Scores stay in the test. No result JSON.
4. Review that fixture before any replanner. Option B belongs after the store can show a change without a new hand-written plan.
5. Leave grammar expansion, parameter slots, and a new reduction for a later question. They are real limits. They are not the bottleneck that makes the current integration unable to grow.

What would count as progress is a system that can hold a changing situation, decide from the capabilities it already has, and withdraw a plan when the situation changes. What Alpha 0.3 has done is show that the second and third of those, in miniature and with the situation written by hand, can share one process without corrupting the registry. That is the milestone. The situation itself is the open problem.
