# Alpha 0.4 resource characterization

This directory is an engineering profile of the Alpha 0.4 store, the Alpha 0.4 projection, and the existing controller path. It is not an official experiment. It does not register an E-number, draw a seed stream, or write an experiment result JSON file.

`profile_alpha_0_4.py` builds deterministic records with the real store implementation, projects them with the real projection implementation, and runs the real controller functions. It writes:

- `hardware.csv` — one row per observed hardware or software fact.
- `measurements.csv` — one row per measured operation.

Column meanings for `measurements.csv`:

- `series` — `unrelated_history` keeps the controller query fixed and appends other valid records. `correction_history` appends further corrections of one material property.
- `target_records` — the size the run was trying to reach.
- `actual_records` — the log length at the measurement.
- `operation` — the measured call or the construction window.
- `samples` and `warmup` — repeated timed calls after discarded warm-up calls. Construction and append rows use the admissions themselves as samples and have no separate warm-up.
- `median_wall_ns`, `p95_wall_ns`, `min_wall_ns`, `max_wall_ns` — wall time from `time.perf_counter_ns`. p95 is blank when fewer than 10 samples exist. The rank is `ceil(0.95 * n) - 1` on the sorted samples.
- `median_cpu_ns` and `p95_cpu_ns` — `time.process_time_ns` for the same calls. A zero means the call was below the process-time resolution on this machine.
- `tracemalloc_current_bytes` and `tracemalloc_peak_bytes` — Python allocations traced for that operation or build window, when tracing was enabled. Blank when tracing was not used.
- `rss_bytes` — process resident set after the operation's setup, from `psutil` when it is installed.
- `rss_delta_from_baseline_bytes` — resident set minus the resident set taken after imports and controller setup, before the first store. This is not memory owned only by the store.
- `aux_value` and `aux_unit` — a count or other measured attribute, such as a trace length. Not a time.
- `note` — what the row includes, or why a larger size was not run.

A 56-record row is a measurement of the fixture. It is not a scalability result. Rows marked as estimates in `note` were not measured.

`profile_alpha_0_4_pr4.py` measures the indexed store and a paired run of the published v1.8 store. It writes `hardware_pr4.csv` and `measurements_pr4.csv`. It does not modify `hardware.csv` or `measurements.csv`. The `implementation` column is `optimized` or `v1.8_paired`. A paired row was measured again on this machine. It is not a copy of the v1.8 table.
