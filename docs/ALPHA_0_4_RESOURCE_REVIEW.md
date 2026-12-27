# Alpha 0.4 resource review

This is an engineering characterization of the Alpha 0.4 store, the Alpha 0.4 projection, and the existing controller path. It is not an official experiment. It does not register E275, draw a seed stream, or write an experiment result file.

The measurements come from one run of `benchmarks/alpha_0_4/profile_alpha_0_4.py`. Raw rows are in `benchmarks/alpha_0_4/measurements.csv`. The machine inventory from that run is in `benchmarks/alpha_0_4/hardware.csv`. A 56-record row describes the integration fixture. It is not a scalability result. Nothing in this review was optimized after the measurements started.

## Hardware

The profiled machine is in the class the project has been keeping in view: about 32 GB of RAM and an RTX 5070.

| Item | Observed value |
| --- | --- |
| CPU | AMD Ryzen 7 8700F, 8 cores, 16 logical processors |
| RAM | 33,923,244,032 bytes of installed physical memory |
| GPU | NVIDIA GeForce RTX 5070 |
| GPU memory | 12,227 MiB reported by `nvidia-smi` |
| GPU memory in use at process start | 1,210 MiB, before this profile allocated anything |
| Operating system | Microsoft Windows 11 Home, version 10.0.26300 |
| Python | 3.11.15, 64-bit |
| psutil | 7.2.2, used only to read process resident memory |
| pytest | 9.2.0, not used inside the timed calls |

Windows CIM reports `AdapterRAM` of 4,293,918,720 bytes for the same GPU. That field is not the discrete memory size. The VRAM figure above is the `nvidia-smi` report.

numpy 2.4.6 is installed in the same environment. The profiled path does not import it. The profile imported no torch, cupy, or CUDA runtime. It did not allocate GPU memory. The GPU was present and unused.

## Software under test

The timed calls are the existing implementations:

- `EnvironmentStore.append`, `EnvironmentStore.get`, `EnvironmentStore.log`, and `derive_current`
- `project_controller_view`
- `audit_controller_view`, `select_one`, `plan_views`, `validate_plan`, `execute_plan`, `consider_later_view`, and `execute_projected`

No alternative store was substituted. The harness does not import historical experiment generators, CognitiveRuntime, or a database module. The store remains process-local. Process exit drops it. No new persistent file was created by the run.

## Method

Wall time is `time.perf_counter_ns`. Process CPU time is `time.process_time_ns`. Python allocation, when traced, is `tracemalloc` current and peak for that call or build window. Resident memory is `psutil` process RSS. The baseline RSS is taken after imports and frozen-procedure retention, before the first store.

Warm-up calls are discarded. Repeated samples then produce the median. p95 uses nearest rank `ceil(0.95 * n) - 1` and is reported only when at least 10 samples exist. On this machine, non-zero process-CPU readings land on steps of about 15.625 ms. A CPU median of 0 means the call was below that resolution. It does not mean the call used no CPU.

Construction tracing with `tracemalloc` is enabled only for the 56-record and 560-record windows. Larger construction rows report wall time and RSS without a Python-allocation trace, so the allocator instrumentation does not dominate those builds.

Two series use the same size targets: 56, 560, 5,600, and 56,000 records.

`unrelated_history` starts from the 56-record corrected fixture. Added records are valid observations, entities, batch flags, and masses for identities that the controller queries do not name. The inventory and material queries stay fixed.

`correction_history` starts from the 54-record fixture and appends further corrections of `load-1`. Each correction is a new observation and a new mass. The original 0.5 kg record stays addressable. Identity count stays at 13.

At 56,000 unrelated records the pre-scan estimate exceeded 5 seconds, so each full-log scan was measured once. That row has no p95. The correction series at 56,000 used 5 samples, which is also below the p95 cutoff. Smaller sizes used 30, 20, or 10 samples.

Expected numeric outputs are checked outside the timed region. A failed check aborts the run. The timers do not score those outputs.

## Workloads that completed

Both series reached 56,000 records. No target was abandoned for time or memory. The highest completed size is 56,000.

| Series | Records | Identities in the derived state | Full-log scan samples |
| --- | ---: | ---: | ---: |
| unrelated | 56 | 13 | 30 |
| unrelated | 560 | 139 | 20 |
| unrelated | 5,600 | 1,399 | 10 |
| unrelated | 56,000 | 13,999 | 1 |
| correction | 56 | 13 | 30 |
| correction | 560 | 13 | 20 |
| correction | 5,600 | 13 | 10 |
| correction | 56,000 | 13 | 5 |

The material projection trace stayed at 16 fields and 16 cited record ids at every completed size. Unrelated records did not enter the controller view.

## Store

Median wall time:

| Operation | 56 | 560 | 5,600 | 56,000 |
| --- | ---: | ---: | ---: | ---: |
| Unrelated append | 0.025 ms | 0.028 ms | 0.029 ms | 0.222 ms |
| Unrelated construction window | 1.81 ms | 18.7 ms | 360 ms | 37.3 s |
| Correction append | 0.042 ms | 0.029 ms | 0.008 ms | 0.008 ms |
| Correction construction window | 3.40 ms | 17.7 ms | 75.0 ms | 3.18 s |
| Record retrieval by id | 0.0002 ms | 0.0001–0.0002 ms | 0.0002 ms | 0.0002 ms |
| Full log materialization | 0.0002 ms | 0.0008 ms | 0.008–0.011 ms | 0.090 ms |

Retrieval is one dictionary lookup. It stayed at a few hundred nanoseconds through 56,000 records. p95 at 56 records was 600 ns. The 56,000-record retrieval has 5 samples, so no p95 is reported.

`log()` builds a tuple of the existing record objects. At 56,000 records its traced peak was 448,040 bytes, which matches a pointer tuple rather than a deep copy. Current traced bytes after the call returned were 0 because that tuple was released.

Current-state derivation, median wall time, on a log tuple built outside the timer:

| Series | 56 | 560 | 5,600 | 56,000 |
| --- | ---: | ---: | ---: | ---: |
| Unrelated identities growing | 0.091 ms | 5.24 ms | 541 ms | 66.4 s |
| Correction, 13 identities | 0.097 ms | 0.317 ms | 2.73 ms | 31.0 ms |

At 5,600 unrelated records the p95 was 641 ms around a 541 ms median. The 66.4 s figure is one sample. Its process CPU time was 65.6 s, so that call was CPU-bound. The same record count with 13 identities took 31.0 ms. The expensive part is not the record count by itself. `derive_current` walks the current records once for every identity.

Historical prefix derivation on the cached `observation_order <= 54` tuple stayed between 0.089 ms and 0.183 ms at every size, including the single 56,000-record unrelated sample. Rebuilding that prefix from `store.log()` at 56,000 records took 1.54 ms in the unrelated series and 1.09 ms in the correction series. The added cost is copying and filtering the long log, not re-deriving the 54-record prefix.

Append cost depends on where the entity sits. Property admission scans from the front of the log until it finds the named entity. `load-1` is near the front, so a later correction stops quickly. A newly appended unrelated entity is at the end, so the following property walks almost the whole log. That is why the unrelated 56,000-record construction took 37.3 s and the correction construction took 3.18 s. The unrelated append p95 at that size was 2.41 ms. The correction append p95 was 0.014 ms. The correction median mixes those short scans with observation appends that do not scan for an entity.

## Projection

Projecting the fixed material query has the same shape as derivation, because each projection derives the whole log.

| Series | 56 | 560 | 5,600 | 56,000 |
| --- | ---: | ---: | ---: | ---: |
| Unrelated material projection | 0.113 ms | 5.20 ms | 535 ms | 65.1 s |
| Correction material projection | 0.121 ms | 0.368 ms | 2.95 ms | 37.2 ms |

Inventory, missing, stale, contradictory, and unknown projections land in the same band as the material projection at each size. They do not add a second cost class. Each one pays for a full derivation. At 56,000 unrelated records those single samples were 64.5 s to 80.1 s.

The projected material view did not grow. It still carried three objects, and the trace still cited 16 record ids. Missing mass stayed missing. The stale requirement stayed distinguishable. The two-requirement query stayed contradictory. The controller view is small. The search that builds it is not.

## Controller

These times use a view that was already projected. They do not include derivation.

| Operation | 56 unrelated | 5,600 unrelated | 56,000 unrelated | 56,000 correction |
| --- | ---: | ---: | ---: | ---: |
| Audit | 0.084 ms | 0.087 ms | 0.123 ms | 0.084 ms |
| Selection | 0.086 ms | 0.088 ms | 0.131 ms | 0.093 ms |
| Plan | 0.270 ms | 0.362 ms | 0.422 ms | 0.278 ms |
| Validation | 0.247 ms | 0.266 ms | 0.387 ms | 0.267 ms |
| Execution | 0.256 ms | 0.280 ms | 0.412 ms | 0.271 ms |
| Supported later-view review | 0.100 ms | 0.135 ms | 0.178 ms | 0.107 ms |
| Stale later-view review | 0.166 ms | 0.310 ms | 0.292 ms | 0.174 ms |

The 56,000-record controller rows have 5 samples and no p95. Execution stayed under half a millisecond while the unrelated projection beside it took about a minute. The supported review does not execute. The stale review invalidates a copy of the executed record and does not invoke a procedure. A one-view stale plan returned without invocation; that call stayed near 0.002–0.003 ms.

The controller cost follows the width of the view that was handed to it. It does not follow the length of the environmental history.

## End to end and correction propagation

End to end projects the inventory query, projects the material query, then audits, selects, plans, validates, and executes. It does not score the numeric output.

| Series | 56 | 560 | 5,600 | 56,000 |
| --- | ---: | ---: | ---: | ---: |
| Unrelated | 1.54 ms | 11.8 ms | 1.06 s | 155 s |
| Correction | 1.61 ms | 2.15 ms | 8.51 ms | 76.7 ms |

The 155 s figure is one sample. It is about two full derivations plus a sub-millisecond controller pass. Process CPU time for that sample was 152 s.

Correction propagation, measured after each correction-series size, appends one more correction, derives, projects the material query, and executes the cached inventory view with the new material view. Samples advance one log, so later samples are slightly longer. Medians:

| Step | At 56 records | At 5,600 | At 56,000 |
| --- | ---: | ---: | ---: |
| Append the correction | 0.033 ms | 0.035 ms | 0.048 ms |
| Derive the updated state | 0.111 ms | 2.60 ms | 31.6 ms |
| Project the new material view | 0.137 ms | 2.89 ms | 36.6 ms |
| Execute through the controller | 1.48 ms | 1.35 ms | 1.52 ms |

The execute step here includes audit, selection, planning, and validation as well as the procedure call. Derivation and projection dominate once the log is long. The procedure call does not.

## Memory

Interpreter baseline RSS, before any store, was 41,979,904 bytes.

Process RSS minus that baseline:

| Series | 56 records | 560 | 5,600 | 56,000 |
| --- | ---: | ---: | ---: | ---: |
| Unrelated | 32,768 | 856,064 | 3,846,144 | 29,224,960 |
| Correction | 13,299,712 | 13,701,120 | 14,675,968 | 33,587,200 |

The correction series ran after the unrelated series. Its RSS delta is not a clean measurement of that store alone. The process did not return to the original baseline after the first store was released. Incremental RSS inside the unrelated series, from 56 records to 56,000, was 29,192,192 bytes over 55,944 added records, about 520 bytes of process RSS per added record. Inside the correction series, from its 56-record RSS to its 56,000-record RSS, the increase was 20,287,488 bytes, about 360 bytes of process RSS per added record. Both figures include allocator slack and other live Python objects. They are not the size of one record object.

Traced Python bytes retained during construction:

| Window | Traced current | Per append in that window |
| --- | ---: | ---: |
| First 56 unrelated records | 19,834 | 354 |
| Next 504 unrelated records, to 560 | 210,584 | 418 |
| First 56 correction records | 19,418 | 346 |
| Next 494 correction records, to 560 | 204,719 | 414 |

No construction trace was taken at 5,600 or 56,000. Peak traced bytes for one 56,000-record unrelated derivation were 7,426,352. Peak for one material projection at that size was 10,164,032. Those peaks include the derived structure and short-lived tuples. They are not the resident size of the store.

No persistent storage was written. No GPU memory was allocated by this process.

## What the measurements support

Record-id retrieval stays cheap through 56,000 records. A cached historical prefix of the original 54 records also stays cheap. The controller, given a view of fixed width, stays under about half a millisecond for execution.

Current-state derivation and projection do not stay cheap when the number of identities grows. At 13 identities, 56,000 records derive in about 31 ms. At 13,999 identities, one derivation took 66.4 s and one material projection took 65.1 s. The end-to-end path pays that cost once per projected query. Two queries in one pass took 155 s.

The projected view itself did not grow with the unrelated history. The cost is the scan, not the size of the answer.

These rows do not show that Alpha is suitable for a larger deployment. They show how this in-memory implementation behaves on this machine through 56,000 synthetic records.

## Bottlenecks

The dominant cost is `derive_current`. For every identity it scans the current records for entity rows, mass rows, and batch rows. Projection calls that function on every query, so a second query repeats the scan. The 155 s end-to-end sample is that repetition.

The second cost appears while the log is being built. A property whose entity was just appended scans nearly the entire log before the entity match succeeds. Corrections of an early entity do not pay that full scan.

Copying the log into a tuple is not the dominant cost. At 56,000 records it was about 0.09 ms.

## Optimizations worth making later

These were not applied in this review.

An index from environmental identity to the records of that identity would remove the per-identity scan from derivation. The 66.4 s versus 31.0 ms comparison at the same record count is the reason to consider it. Record-id lookup is already indexed and does not need that change.

Remembering which entity identities have been admitted would remove the front-to-back scan from property admission. The 37.3 s versus 3.18 s construction comparison is the reason.

Deriving once per log version, and projecting several queries from that derived state, would avoid paying the full scan twice in the end-to-end path. That is a call-structure change, not a new controller.

None of these ideas changes the meaning of an admitted record, a current state, or a projection trace. They are not implemented here.

## Limits of this measurement

- One machine, one Python process, and one run.
- The 56,000-record unrelated scans are single samples. They have no p95.
- The 56,000-record correction scans have five samples. They also have no p95.
- Process CPU time below about 15 ms is reported as 0 because of the clock step on this operating system.
- RSS is process resident memory, not memory owned only by the store.
- Python allocation was not traced for the 5,600-record and 56,000-record builds.
- The added records are deterministic and valid. They are not a field environment.
- The accommodation map was not changed. The run does not show adaptive replanning, a persistent store, a larger grammar, or a CognitiveRuntime installation.
- GPU memory after the run was not sampled. The profile never requested a GPU allocation.

## Checks around the run

The full test suite after the profile was 279 passed. The store, projection, fixture, Alpha 0.3 modules, CognitiveRuntime, experiment records E266 through E274, and the living research paper were not edited for this characterization. No E275 directory was created.
