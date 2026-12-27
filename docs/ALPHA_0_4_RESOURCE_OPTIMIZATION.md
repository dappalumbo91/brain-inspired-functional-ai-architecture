# Alpha 0.4 resource optimization

This is an engineering optimization of the Alpha 0.4 environmental store and its projection. It is not an official experiment. It does not register E275, draw a seed stream, or write an experiment result file. It does not rewrite `docs/ALPHA_0_4_RESOURCE_REVIEW.md` or the v1.8 measurement tables.

The published characterization remains the historical baseline. Its raw rows are `benchmarks/alpha_0_4/measurements.csv` and `benchmarks/alpha_0_4/hardware.csv`. This optimization adds `benchmarks/alpha_0_4/profile_alpha_0_4_pr4.py`, `measurements_pr4.csv`, and `hardware_pr4.csv`. Those new files are a later run. They do not replace the v1.8 rows.

## Architectural changes

The admitted record log stays the authoritative history. Records stay immutable after admission. A correction is still a new record. Record identities, observation order, supersession, support, and the rejection of missing references are unchanged.

Two derived structures sit beside the log:

- Identity indexes, updated only after a draft has passed every admission check.
- One derived current state, kept for the latest admitted log version and shared by projections of that version.

Either structure can be rebuilt from the log. An index is not the only copy of an environmental fact. The cache is not the only copy of a historical state. `derive_current` remains a pure function of the record tuple it is given. It does not read the store cache. A historical prefix is that function applied to the prefix.

`project_controller_view` still returns a view and a trace. The trace is still built from record identities. It is not an authoritative store. Several calls at one log version receive the same derived state. A prefix is projected through `_project_log` with no cached state, so a later current-state cache cannot answer an earlier prefix.

The public store operations stay `append`, `get`, `log`, and `derive_current`, plus `current_state` and `verify_indexes`. The projection signature stays `(store, query)`. The store does not import the controller, CognitiveRuntime, or a database module. No file is opened. No network service is introduced. The accommodation map is unchanged.

## Index design

The indexes are process-local Python containers. They are not a database.

| Structure | Contents | Order |
| --- | --- | --- |
| Record-id map | One entry per admitted record, pointing at that record object | Lookup by id |
| Kind lists | Observation, entity, property, requirement, and relationship records | Append order |
| Entity identity set and first-seen list | Identity strings from entity records. A later supersession does not remove the identity | First appearance |
| Per-entity lists | Entity records for that identity, property records whose entity is that identity, and relationship records whose endpoint is an already-known entity identity | Append order |
| Requirement-id set | Requirement record ids, used when a relationship endpoint names a requirement | Admission order |
| Supersession pairs | `(successor id, superseded id)` for each id in each `supersedes` tuple | Log order, then tuple order |
| Support pairs | `(record id, support id)` in the same way | Log order, then tuple order |

Property admission checks the entity-identity set. Relationship admission checks that set and the requirement-id set. Both checks use the same rejection strings as the previous scan. A rejected draft returns before `_commit_record`, so it does not append a record, advance the observation order, change an index, or change the log version.

## Cache design

`_admitted` counts successful appends and is the log version. `current_state` derives the log when its cached version differs from `_admitted`, then keeps that object. A second call at the same version returns the same object. A successful append clears the log tuple cache and the derived-state cache, then increments the version. The object already returned stays a frozen dataclass. A later query builds a new one.

Retention is one current version. Historical prefixes are not inserted into that cache. Filling the cache during a projection does not append a record. There is no process-global cache and no generic caching framework.

At 13,999 identities the one cached state occupied 8,143,064 bytes of container memory, with the underlying record objects excluded. At 13 identities and 56,000 correction records the same measurement was 455,656 bytes. The cache grows with the current state, and the store keeps only the latest version.

## Integrity model

`verify_indexes` rebuilds the expected index tuples from `tuple(self._records)` and compares them with the live indexes. The reconstruction walks the log once. It rejects a duplicate id, a supersession or support target that has not yet been seen, a property whose entity has not yet been seen, and a relationship endpoint that is neither a seen entity identity nor a seen requirement id. The current record id is recorded after those checks, so a self-reference is not treated as already present.

The same method checks that the admitted count matches the log length, that every record-id entry is the admitted object, that every kind-list and entity-list entry is an object in the log, and that a present derived-state cache belongs to the current version and equals a fresh `derive_current` of that log.

The tests cover the corrected fixture, a tampered index, a failed append, a historical prefix that must ignore the later cache, shared projection at one version, and a grouped derivation compared with the previous per-identity scan. The scan comparison includes the corrected log, the prefix through observation order 54, the prefix that includes the supersession and stops before the replacement, a reversed log, and thirty added identities.

On the corrected fixture the original load-1 mass stays addressable at `0.5` kilogram. The current derived state carries the corrected `2.0` kilogram measurement. The prefix through the original state still projects `(0.5, 0.5, -0.5)`. The prefix that includes the supersession and ends before the replacement keeps the explicit missing state. Duplicate current measurements, contradictory records, stale requirements, and incompatible units stay visible. The existing projection and fixture tests still require those distinctions, the inventory count of 3, the original sum of 1.0 kilogram, and the corrected sum of 2.5 kilogram.

## Baseline comparison methodology

Two baselines are distinct.

The historical baseline is the published v1.8 table. On that run, one unrelated derivation of 56,000 records and 13,999 identities took 66.4 seconds, and derivation of 56,000 correction records at 13 identities took 31.0 milliseconds. The unrelated end-to-end sample was 155 seconds. The correction end-to-end sample was 76.7 milliseconds. Those rows were not remeasured as part of the paired probe below. A comparison that cites them is not a paired comparison.

The paired baseline is a fresh run of the unmodified store at commit `e0ed87e992ad822ec1e3fd991df660c2f337942f`. The harness checks out that commit in a detached worktree, puts that worktree's `prototypes` directory on `PYTHONPATH`, and aborts if the imported `EnvironmentStore` already has `current_state`. The probe uses the same workload shapes: 56, 560, 5,600, and 56,000 records, in an unrelated-identity series and a fixed-identity correction series. It measures construction, admission, and `derive_current`. It does not measure projection or the controller. Those published v1.8 projection and end-to-end figures stay historical.

Both the paired probe and the optimized measurements ran in one process start on this machine, Python 3.11.15. Wall time is `time.perf_counter_ns`. Process CPU time is `time.process_time_ns`. p95 uses nearest rank `ceil(0.95 * n) - 1` and is blank when fewer than 10 samples exist. Optimized derivation, projection, retrieval, and controller rows use one discarded warm-up and 10 samples, except record retrieval, which uses 30 samples. The paired unrelated derivation at 56,000 records is one sample with no warm-up. It has no p95. That single sample is not a percentile estimate. The optimized 56,000-record derivation has 10 samples and a p95.

Construction time is the window that grows the log from the previous size to the named size. The 56,000-record window is the 50,400 admissions after 5,600 records, not a build from an empty store. Admission medians are the admissions inside that same window.

The unrelated series checks, outside the timers, that the current material masses stay `(2.0, 0.5, -0.5)`, that `prop-load-1-mass` stays `0.5` kilogram, that the prefix through observation order 54 still carries that original payload, and that `verify_indexes` accepts the log.

## Hardware

`hardware_pr4.csv` records the machine for this run.

| Item | Observed value |
| --- | --- |
| CPU | AMD Ryzen 7 8700F, 16 logical processors |
| RAM | 33,923,244,032 bytes |
| GPU | NVIDIA GeForce RTX 5070 |
| GPU memory | 12,227 MiB reported by `nvidia-smi` |
| GPU memory in use at process start | 1,150 MiB |
| Operating system | Windows 11 Home, version 10.0.26300 |
| Python | 3.11.15, 64-bit |
| Paired source | `e0ed87e992ad822ec1e3fd991df660c2f337942f` |

Windows CIM reports `AdapterRAM` of 4,293,918,720 bytes for the same GPU. That field is not the discrete memory size. The profile imported no torch, cupy, or CUDA runtime. It allocated no GPU memory. numpy is installed in the environment and is unused by this path.

Interpreter RSS after imports and frozen-procedure retention, before the profiled stores, was 40,370,176 bytes.

## Before and after measurements

Times below are median wall times from `measurements_pr4.csv`. p95 is shown when the row has at least 10 samples.

### Current-state derivation

`derive_current` now groups carriers in one pass. Each identity is not a separate scan of the log. The paired column is the unmodified v1.8 store on this machine. The published column is the historical v1.8 table and is not paired.

| Series | Records | Identities | Published v1.8 | Paired v1.8 | Optimized median | Optimized p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Unrelated | 56 | 13 | 0.091 ms | 0.0968 ms | 0.0689 ms | 0.0760 ms |
| Unrelated | 560 | 139 | 5.24 ms | 5.591 ms | 0.387 ms | 0.422 ms |
| Unrelated | 5,600 | 1,399 | 541 ms | 529.0 ms | 4.737 ms | 9.463 ms |
| Unrelated | 56,000 | 13,999 | 66.4 s, one sample | 74.026 s, one sample, no p95 | 94.709 ms | 128.880 ms |
| Correction | 56 | 13 | 0.097 ms | 0.0948 ms | 0.0400 ms | 0.0487 ms |
| Correction | 560 | 13 | 0.317 ms | 0.319 ms | 0.115 ms | 0.141 ms |
| Correction | 5,600 | 13 | 2.73 ms | 2.651 ms | 0.870 ms | 1.434 ms |
| Correction | 56,000 | 13 | 31.0 ms | 36.207 ms | 13.017 ms | 17.272 ms |

The paired 74.026 second sample and the published 66.4 second sample are two separate single runs of the old scan. They are not averaged. The optimized 56,000-record unrelated row has 10 samples. Its process-CPU median was 93.750 ms, so that call remains CPU-bound. From 5,600 to 56,000 unrelated records the optimized median grew about 20 times while the record count and the identity count each grew 10 times. The old paired step across the same sizes was about 140 times, from 529 ms to 74.026 s. The cost now tracks one pass over the records plus the objects built for each identity. It does not track identities multiplied by records.

At 56,000 records the optimized 13,999-identity derivation is 94.709 ms and the 13-identity derivation is 13.017 ms. That remaining gap is about 7 times. It is the cost of more identity objects, not a nested scan. The old paired gap at the same record count was 74.026 s against 36.207 ms.

### Admission

Property admission for a newly added unrelated entity no longer scans the log. The 56,000-record rows cover the 25,200 property admissions that grow the log from 5,600 to 56,000 records.

| Admission, 56,000-record window | Samples | Paired median | Paired p95 | Optimized median | Optimized p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Unrelated property | 25,200 | 1.297 ms | 2.736 ms | 0.0067 ms | 0.0115 ms |
| Unrelated entity | 12,600 | 0.0065 ms | 0.0120 ms | 0.0074 ms | 0.0126 ms |
| Correction property for `load-1` | 25,200 | 0.0084 ms | 0.0136 ms | 0.0089 ms | 0.0143 ms |

Entity admission was already a direct append. Correction properties name `load-1`, which the old scan found near the front of the log, so that series was already short. The indexed store does not make that case faster. The unrelated property case is the one the review identified, and that median falls from 1.297 ms to 0.0067 ms inside the late window.

The small fixture pays for the indexes. The 56-record unrelated construction window was 2.200 ms on the indexed store and 0.556 ms on the paired store. The 560-record property window was 0.0285 ms indexed and 0.0183 ms paired. The late unrelated window is the other direction: 1.138 s indexed against 36.727 s paired. The published construction figures, 37.3 s unrelated and 3.18 s correction, are the historical table. The paired windows on this run were 36.727 s and 2.980 s. The indexed correction window was 1.831 s. A 56-record row remains a fixture measurement.

### Projection reuse

Projection and end-to-end times below are the optimized implementation. The published v1.8 projection and end-to-end numbers are cited as historical. The paired probe did not repeat them.

At 56,000 unrelated records, 10 samples:

| Operation | Median | p95 |
| --- | ---: | ---: |
| Material projection, cache empty | 102.961 ms | 128.823 ms |
| Material projection, same log version | 3.804 ms | 4.511 ms |
| Six material projections, one batch | 23.529 ms | 27.614 ms |
| End to end: cold inventory, warm material, controller | 108.640 ms | 125.546 ms |
| Controller on two already projected views | 1.289 ms | 1.486 ms |
| Record-id lookup of `prop-load-1-mass` | 0.0002 ms | 0.0003 ms |
| Second `current_state` at the same version | 0.00015 ms | 0.0011 ms |

Six warm projections take 23.529 ms. Six empty-cache projections at the cold median would be about 618 ms. The batch matches about six view constructions after one derivation. The published unrelated end-to-end figure of 155 seconds was one sample of two full derivations on the old scan. It is not paired with the 108.640 ms row.

At 56,000 correction records, 13 identities, 10 samples:

| Operation | Median | p95 |
| --- | ---: | ---: |
| Material projection, cache empty | 20.663 ms | 22.618 ms |
| Material projection, same log version | 5.586 ms | 8.368 ms |
| Six material projections, one batch | 31.963 ms | 35.304 ms |
| End to end | 27.200 ms | 29.066 ms |
| Controller on two already projected views | 1.298 ms | 1.874 ms |

The published correction end-to-end figure of 76.7 ms is the historical table. The controller path timed here is `execute_projected`: audit, selection, planning, validation, and execution of two views. The v1.8 review's sub-0.5 ms execution figure was a narrower already-projected execution. This wider path stays near 1.3 ms from 56 records through 56,000 and does not grow with the log.

A correction appended to the 56,000-record correction log, 10 samples, changes the version, so the next projection misses the cache:

| Step | Median | p95 |
| --- | ---: | ---: |
| Append the correction | 0.568 ms | 0.939 ms |
| Derive the new version | 13.495 ms | 14.593 ms |
| Project that version | 19.900 ms | 21.373 ms |
| Execute the projected views | 1.385 ms | 1.688 ms |

Later samples in that series see a slightly longer log. The derivation after the correction is one pass over the whole log. Sharing does not remove that pass.

### Historical reconstruction

The original 54-record prefix is sliced before the timer. Deriving it stays near 0.037 ms at every later log size. At the 56,000-record unrelated store the median was 0.0367 ms and the p95 was 0.0445 ms, over 10 samples. That call does not use the current-state cache.

Deriving the first half of the unrelated 56,000-record log, 28,000 records, took 55.793 ms median and 59.974 ms p95. The same half of the correction log took 5.614 ms median and 7.330 ms p95. A longer prefix costs a pass over that prefix. It does not read a later current-state cache, and it does not lose the earlier measurement.

## Memory overhead

These figures are separate. Python traced allocations are not process RSS. Process RSS is not index memory. Index memory is not the derived-state cache. None of them is GPU memory.

Container sizes use `sys.getsizeof` on the index containers and on the cached `CurrentState` graph. Record objects are excluded. String, integer, float, and bool objects are not counted. The measurement is the container structure, not the records it points at.

| Series | Records | Index containers | Derived-state cache | Process RSS | RSS delta from the 40,370,176-byte baseline |
| --- | ---: | ---: | ---: | ---: | ---: |
| Unrelated | 56 | 5,776 | 8,104 | 43,401,216 | 3,031,040 |
| Unrelated | 560 | 44,320 | 80,520 | 43,732,992 | 3,362,816 |
| Unrelated | 5,600 | 572,032 | 824,680 | 45,015,040 | 4,644,864 |
| Unrelated | 56,000 | 4,705,888 | 8,143,064 | 76,656,640 | 36,286,464 |
| Correction | 56,000 | 6,298,352 | 455,656 | 79,790,080 | 39,419,904 |

The unrelated series is the clean RSS series. From 5,600 to 56,000 records its RSS delta grew by 31,641,600 bytes over 50,400 added records, about 628 bytes of process RSS per added record. The published v1.8 review reported about 520 bytes per added record on its own run. Both figures include records, strings, allocator slack, and other live objects. They are not the size of one record. The indexed run is larger by the indexes and the one cached state. At 56,000 unrelated records those two container measurements are 4.71 MB and 8.14 MB, with records excluded, on a process RSS delta of 36.3 MB.

Traced Python allocations cover construction only at 56 and 560 records, so they include records and indexes. The 560-record unrelated window traced 259,640 current bytes and 306,288 peak bytes. Larger construction rows were not traced, so allocator instrumentation would not dominate those windows.

The correction series ran after the unrelated 56,000-record store in the same process. Its RSS delta is not a clean store size. The 56-record correction row already shows a delta of 51,671,040 bytes. That number is the process high-water mark, not a 56-record store.

The extra memory is the cost of the indexes and one shared current state. It does not replace the log, and it stays far below the machine's installed RAM on this workload. The time reduction at 56,000 unrelated records, from one 74.026 second paired derivation to a 94.709 ms median, is the reason the overhead is accepted for this implementation.

## Bottlenecks that remain

A new log version still derives by reading the whole current log once. At 56,000 records that pass is 94.709 ms when 13,999 identities are current, and 13.017 ms when 13 identities are current. Appending one correction drops the cache. The next projection pays that pass again. The propagation row shows the same shape: about 13.5 ms to derive and about 19.9 ms to project after one correction of a 56,000-record log.

Warm projection is view construction. At 56,000 unrelated records a warm material projection is 3.804 ms, and six of them are 23.529 ms. That cost is smaller than derivation and still grows with the view, not with a repeated scan.

Historical reconstruction of a long prefix is a full pass over that prefix. The 28,000-record unrelated half took 55.793 ms. The original 54-record prefix stays cheap because the prefix itself is small.

The store is still process-local. Process exit drops the log, the indexes, and the cache. That is the retention boundary already specified. It is not a persistence design.

Record-id lookup stays near 0.0002 ms. The controller path on an already projected view stays near 1.3 ms. Neither is the scaling limit.

## Recommended next engineering work

The next engineering milestone is a differential derivation: when one admitted record changes the log, update only the identities and relationships that record touches, and keep the previous version available for prefixes. A correction of `load-1` would then avoid reading the unrelated 56,000 records. The log would remain authoritative, and `verify_indexes` would still rebuild from it.

That work is not started here. Adaptive replanning, persistent storage, grammar expansion, and CognitiveRuntime integration stay deferred. The accommodation map stays predefined. No E-number is registered. These timings are measurements of this implementation on this machine. They are not a claim that the store is suitable for a larger deployment, and a 56-record row is not a scalability result.
