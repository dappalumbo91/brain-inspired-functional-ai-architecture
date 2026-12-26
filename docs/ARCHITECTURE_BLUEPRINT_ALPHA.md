# Architecture blueprint — Alpha

Date: 2026-12-26. This is a candidate design for Track A. It is not an accepted architecture, and it is not installed in the research runtime.

## Objective

Test whether a small system with separate representations, persistent state, and an independent check can learn a relationship, keep it, reuse it, and acquire a procedure it did not start with. The comparison is `docs/ARCHITECTURE_EVALUATION_PLAN.md`. The hypotheses are `docs/ARCHITECTURE_HYPOTHESES.md`.

## Information flow

```text
task
  -> episodic record of training examples
  -> affine fit into a family slot, or procedure lookup
  -> constructor proposals only when lookup misses
  -> evaluator on held-out examples
  -> registry retains an approved procedure
  -> later task reads the slot or the procedure
```

State ownership:

| State | Owner | Lifetime | Used for |
|---|---|---|---|
| Training examples | Episodic memory | Until the budget is full | Audit and the retrieval baseline |
| Intercept and weight | Parameter memory | Across the session break, unless ablated | Later affine prediction |
| Procedures | Registry | Across tasks | `min` immediately, `range` only after approval |
| Held-out examples | Evaluator | The approval call | Acceptance only |
| Counters | Budget | The run | Stop on excess, and report cost |

## Learning

Affine learning is ordinary least squares on an intercept and one input. There is no pretrained model and no token embedding. Procedure learning is search over three preregistered compositions, not a general program synthesizer.

## Coordination

The first milestone coordinates by a direct interface. A later design can replace that interface with messages, a shared state, or sparse links. Those alternatives are listed in `docs/ARCHITECTURE_ALTERNATIVES.md` and are not implemented here. E262 and E263 remain the place where shared-field and dense-coupling predictions are compared. Their outcome does not silently become this blueprint.

## Resource requirement

The declared budget fits the milestone: 19 training examples, two parameter slots, four procedures after `range` is added to three primitives, and two constructor trials. The limits are larger than those counts so a bug that loops is visible as `BudgetError` rather than as a silent success. The development machine's CPU, 32 GB of RAM, and 12 GB GPU are the eventual execution target. This milestone uses the CPU only.

## Execution entry

`python -m aia_research alpha-milestone` prints one comparison report and does not write an experiment result. Tests call `run_comparison` directly.

## Open questions the blueprint does not settle

- When a shared dynamical state helps more than local parameters.
- How episodic rows should be consolidated into generalized knowledge.
- How a capability gap should be detected when the task does not name the missing procedure.
- How the candidate should behave when two procedures conflict.
- Whether any of these mechanisms still help under a matched neural baseline.

Those questions are reasons for later Track A experiments and for targeted Track B work. They are not reasons to add another biological study before this candidate has a measured comparison.
