# Research record v1.4

This archive is the local research record through E272 and D-058. It is a transfer package. It is not a claim of general intelligence, general semantic understanding, a biological mechanism, truth verification, or an accepted architecture.

v1.3 remains the earlier archive and is not rebuilt. Its GitHub release is `v1.3` on commit `dcbcf0ec6e20205abbaece92c06edd7c3b94c3af`. Its digest is `f814e80f62f8747044078507d309b043a0d83519d47da01fca402637e2b82d68`. This archive adds the E272 comparison and the manuscript update. It does not change E271.

## What this version adds

- E272 compares variable-setpoint selection with construction of a missing count at that setpoint. The two parts are scored apart.
- Generic parameter binding was not supported. The experimental path instantiates the existing strict count at an observed setpoint. The closed grammar is not expanded.
- On 600 primary cases, parameter binding completed 240 strict counts, 160 of them on held-out setpoints, with 0 incorrect executions. The frozen zero-pivot arm completed 0 and executed 20 counts at the wrong threshold. Exact-parameter retrieval completed 80, all on stored pivots. The shuffled arm followed the attached facts on 600 of 600 and completed 0 nominal tasks.
- Part B retrieval-only completed 0 missing tasks. Parameterized construction completed 240 missing tasks when training rows identified one direction and executed 0 when training was empty. Fresh construction is reported separately and is not part of that comparison.
- A correct abstention is not a completed count. E271's selection result and construction result stay separate. E271 was not rewritten.
- The registered relations are `more_heldout_tasks_without_more_incorrect_executions` and `more_heldout_missing_tasks`. Both flags are true. `architecture_improvement_claimed` is false.
- The setpoint list and the probes were written in advance. The controller is not installed.

## What this version does not do

- It does not rerun E271 or change E271's bytes.
- It does not reopen E266 or change E266's bytes.
- It does not rewrite D-056, D-057, or the v1.3 notes. The v1.3 archive digest is recorded in `docs/RELEASE_INDEX.md`.
- It does not upload the Physarum workbook, human neural recordings, or other restricted files.
- It does not connect Zenodo or claim a DOI.
