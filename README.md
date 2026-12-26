# Brain-inspired architecture — local milestone

This folder is the implementation workspace for the v1.8 / Phase 16 research handoff. The research zips next to it are unchanged.

The package acquires a small set of real files, checks hashes and licenses, runs experiments E225–E231, and keeps a small runtime scaffold. It does not claim a general intelligence result.

## License

Original project-owned software is under the Apache License, Version 2.0. The text is [`LICENSE`](LICENSE). The scope, the third-party exclusions, and the treatment of releases v0.1 through v1.0 are in [`LICENSING.md`](LICENSING.md).

Original manuscript text and original explanatory research prose are under CC BY 4.0. That notice is in [`paper/LICENSE`](paper/LICENSE). It does not license the software, and the software license does not by itself license the manuscript.

Apache-2.0 allows commercial use by the owner and by others. It does not grant royalties or an exclusive right to sell the software. Third-party datasets and papers keep their own licenses.

## Environment

Use the project virtual environment (CPython 3.11):

From the project directory:

```powershell
.\.venv\Scripts\python.exe -m aia_research version
.\.venv\Scripts\python.exe -m pytest -q
```

Create that environment again on another machine:

```powershell
uv venv --python 3.11 .venv
uv pip install --python .\.venv\Scripts\python.exe -e .
uv pip install --python .\.venv\Scripts\python.exe pytest
```

`requirements.lock.txt` is the freeze of the environment that produced the recorded run.

## Commands

```powershell
.\.venv\Scripts\python.exe -m aia_research inventory
.\.venv\Scripts\python.exe -m aia_research validate-manifest
.\.venv\Scripts\python.exe -m aia_research acquire
.\.venv\Scripts\python.exe -m aia_research run
.\.venv\Scripts\python.exe -m aia_research followups
.\.venv\Scripts\python.exe -m aia_research proposed
.\.venv\Scripts\python.exe -m aia_research audit
.\.venv\Scripts\python.exe -m aia_research discover
.\.venv\Scripts\python.exe -m aia_research reference-models
.\.venv\Scripts\python.exe -m aia_research capability-sequence
.\.venv\Scripts\python.exe -m aia_research extend-experiments
.\.venv\Scripts\python.exe -m aia_research condition-round
.\.venv\Scripts\python.exe -m aia_research inhibition-round
.\.venv\Scripts\python.exe -m aia_research baseline-round
.\.venv\Scripts\python.exe -m aia_research integrity-round
.\.venv\Scripts\python.exe -m aia_research combination-round
.\.venv\Scripts\python.exe -m aia_research estimator-round
.\.venv\Scripts\python.exe -m aia_research commitment-round
.\.venv\Scripts\python.exe -m aia_research dependence-round
.\.venv\Scripts\python.exe -m aia_research field-round
.\.venv\Scripts\python.exe -m aia_research diagnostic-round
.\.venv\Scripts\python.exe -m aia_research alpha-milestone
.\.venv\Scripts\python.exe -m aia_research constructive-round
.\.venv\Scripts\python.exe -m aia_research adaptive-round
.\.venv\Scripts\python.exe -m aia_research abstraction-round
.\.venv\Scripts\python.exe -m aia_research integrated-round
.\.venv\Scripts\python.exe -m aia_research transfer-round
.\.venv\Scripts\python.exe -m aia_research evidence-round
.\.venv\Scripts\python.exe -m aia_research objective-round
.\.venv\Scripts\python.exe -m aia_research capability-round
.\.venv\Scripts\python.exe -m aia_research setpoint-round
.\.venv\Scripts\python.exe -m aia_research sum-round
.\.venv\Scripts\python.exe -m aia_research selection-round
.\.venv\Scripts\python.exe -m aia_research telemetry
```

`acquire` reads `configs/resolved_sources.json` and `configs/safety.json`. The download budget is 1 GB. Raw files land in `data/raw/<id>/`. A finished batch is logged in `logs/acquisition_results.json`.

`run` reads that log and writes `experiments/E225` through `experiments/E231`.

`followups` writes the E227 and E228 diagnostics beside those scores. It does not edit `result.json`. `proposed` writes E232 and E233, which are executed comparisons and not accepted rules. `audit` compares a second writing of those equations with the scored modules and writes `implementation_audit.json` beside each result. `discover` maintains the local research registry and does not download. `reference-models` writes E238 and E239 and stops if the E227, E228, E232, or E233 result files change. `capability-sequence` writes the E238 lifecycle trace, the E239 oracle inspection, and the E234 and E235 results. It leaves the earlier result files unchanged. `extend-experiments` writes E236, E237, and E240 through E243 and stops if those earlier result files change. `condition-round` writes E244 through E250 once and stops if any of those files already exist. `inhibition-round` writes E251 once. E245 does not add stop signals. E251 compares them on the same schedules and does not install them. `baseline-round` writes E252 through E256 once and stops if any of those files already exist. E252 does not install a provenance coordinator. E253 does not retune inhibition. E254 does not replace the E246 slope estimate. E255 does not replace the class prior. E256 does not invent a route or rewrite stored voltages. `integrity-round` writes E257 once and stops if that file already exists. It does not install a detector. `combination-round` writes E258 once and stops if that file already exists. It does not install a combiner. `estimator-round` writes E259 once and stops if that file already exists. It does not install a filter. `commitment-round` writes E260 once and stops if that file already exists. It does not install inhibition, and it does not change the stop rate of 0.30. `dependence-round` writes E261 once and stops if that file already exists. It does not infer a route from a correlation. `field-round` writes E262 once and stops if that file already exists. The synthetic gate did not pass, so the biological scores are not a mechanism claim, and no shared field is installed. `diagnostic-round` writes E263 once and stops if that file already exists. It does not refit the biological series and it does not revise E262. `alpha-milestone` prints the Architecture Alpha comparison and does not write an experiment result or install a runtime component. `constructive-round` writes E264 once and stops if that file already exists. It does not revise E262 or E263, and it does not install Architecture Alpha. `adaptive-round` writes E265 once and stops if that file already exists. It does not revise E264, and a higher acquisition count does not install Architecture Alpha. `abstraction-round` writes E266 once and stops if that file already exists. It does not revise E265, and a compact procedure library does not install Architecture Alpha. `integrated-round` writes E267 once and stops if that file already exists. It does not revise E266, does not install the abstraction, and a higher count on this bench does not install Architecture Alpha. `transfer-round` writes E268 once and stops if that file already exists. It does not revise E267, does not reopen E266, and a higher transfer count does not install Architecture Alpha. `evidence-round` writes E269 once and stops if that file already exists. It does not revise E268, does not reopen E266, and a withheld execution does not install Architecture Alpha. `objective-round` writes E270 once and stops if that file already exists. It does not revise E269. The objective check is a separate component, and a comparison on that bench does not install Architecture Alpha. `capability-round` writes E271 once and stops if that file already exists. It does not revise E270. Selection and construction are scored separately, and neither comparison installs Architecture Alpha. `setpoint-round` writes E272 once and stops if that file already exists. It does not revise E271. Variable-setpoint selection and construction are scored separately, and neither comparison installs Architecture Alpha. `sum-round` writes E273 once and stops if that file already exists. It does not revise E272. Acquiring a thresholded sum is scored apart from choosing between a count and a sum, and neither outcome installs Architecture Alpha. `selection-round` writes E274 once and stops if that file already exists. It does not revise E273. Selecting between the stored count and the stored thresholded sum does not install Architecture Alpha. The capability rule, including the revision that ethics governs goals and means, is `docs/CAPABILITY_EXPANSION.md`. The verification rule is `docs/VERIFICATION_REQUIREMENT.md`. E232–E262 are listed in `docs/PROPOSED_EXPERIMENTS.md`. They are executed and not accepted. E257 through E262 have been run. None of E257–E262 is installed as architecture.

## What is intentionally absent

- Foundation-model weights.
- The 609.6 GB DANDI 000727 archive (E230 is deferred).
- WESAD, because the license conflict in the dossier is unresolved.
- Third-party raw bytes inside the transfer zip. Re-run `acquire`.

## Layout

- `src/aia_research/` — manifest, download, NWB adapter, studies, runtime, telemetry.
- `data/manifests/` — copy of acquisition manifest v0.2.
- `docs/` — baseline, reconciliation, decisions, and the reports from the run.
- `experiments/` — one directory per experiment, with `result.json`.

## Recovery

If a download stops, run `acquire` again. Completed files whose hash matches are left in place. A `.part` file is the resume point for an unfinished file. If a publisher checksum does not match, the result status is `checksum_mismatch` and that file is not treated as verified.
