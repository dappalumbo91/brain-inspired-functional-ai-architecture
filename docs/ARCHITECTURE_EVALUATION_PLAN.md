# Architecture Alpha evaluation plan

Date: 2026-12-26. Fixed before the milestone measurements. Thresholds are not revised after a score.

## Tasks

Affine family `affine_a`: target `2x + 1`. Training inputs `0` through `7`. Held-out inputs `10` through `15`. Transfer inputs `30` through `33`.

Affine family `affine_b`: target `-x + 4`. Training inputs `0` through `7`. This task exists to test interference with `affine_a`.

Procedure `range`: training vectors `(0, 1, 2)`, `(0, 3)`, and `(0, 4, 1)`, each with target `max - min`. Every training vector contains a zero, so `max` matches the training targets. Held-out vectors `(2, 5, 3)` and `(1, 1, 4)`. Transfer vectors `(5, 5, 9, 7)` and `(-2, 2)`.

Probe `min` on `(3, 1, 2)`. The primitive is already registered. The origin must be `found`.

## Order

1. Fit `affine_a` and score its held-out rows. This is acquisition.
2. Break the session.
3. Score the same held-out rows without refitting. This is retention.
4. Score the transfer inputs without refitting.
5. Fit `affine_b`, then score `affine_a` held-out rows without refitting them. This is interference.
6. Develop `range` and score its held-out rows, then its transfer rows.
7. Resolve `min` and record the origin.

Held-out rows are never training rows.

## Arms

| Arm | Persistent parameters | Constructor | Approval | Slots |
|---|---|---|---|---|
| `static_zero` | no | no | no | none |
| `retrieval_only` | no | no | no | nearest training example |
| `learning_without_persistent_memory` | cleared at the session break | no | no | one |
| `candidate` | yes | yes | held-out evaluator | one per family |
| `ablation_no_persistent_parameters` | cleared at the session break | yes | held-out evaluator | one per family until the break |
| `ablation_no_constructor` | yes | no | held-out evaluator | one per family |
| `ablation_self_approval` | yes | yes | training error | one per family |
| `ablation_single_slot` | yes | yes | held-out evaluator | one shared slot |

## Pass rule

Affine success is mean absolute error at most 1e-6. Procedure success is mean absolute error at most 1e-8. No prediction is a failure. A capability counts as acquired only on held-out inputs.

An advantage claim is one metric where the candidate passes and one named baseline or ablation fails. The metrics are acquisition, retention, transfer, interference, range acquisition, and range transfer.

## Resources

Record fits, design rows, episodes, procedures, constructor trials, and wall time. Record process resident memory when the process table is readable, and label it as the whole interpreter process. The prototype does not allocate GPU memory. Do not treat a CPU-only run as a hardware victory over a model that was not loaded.

## Labels

The run is synthetic. It is not biological correspondence. It is not architectural evidence that the candidate is better in general. `accepted_as_architecture` and `installed_in_runtime` stay false. A single task family does not establish general intelligence.
