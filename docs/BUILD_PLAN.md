# Build plan

This file records the plan that the milestone code follows. Execution status is in `BUILD_STATUS.md`.

## Workspace

Implementation root: this repository.

Original research zips stay outside the repository and are not part of the public archive. The package is `aia_research` on Python 3.11, isolated in `.venv`. The machine default Python is not the project interpreter, because the NWB stack is installed for 3.11.

## Gates

1. Environment inventory, manifest validation, and unit tests.
2. At least one real dataset downloaded, hashed, and described.
3. E225 typed-versus-generic NWB comparison on the selected DANDI 000004 session, plus failure-case files.
4. E226 on the selected DANDI 000469 session, E228 workbook audit plus a separate synthetic communication task, E229 synthetic routing plus one Physarum clip, E231 leakage detector. E227 runs as a synthetic tracking task. E230 stays deferred.
5. Runtime scaffold: observation, working state, episodic store, retrieval, prediction, action proposal, independent grant, learning candidate, resource sample.
6. Reports that quote the saved JSON artifacts.

## First acquisition batch

Budget 1 GB. Resolved file URLs are in `configs/resolved_sources.json`.

| ID | File | API-reported size | License |
|---|---|---|---|
| D04 | `1_raw_data.zip` | 1,768,184 | CC BY 4.0 |
| D04-overview | `1_data_overview.pdf` | 13,537,149 | CC BY 4.0 |
| D21 | honeybee workbook | 109,830 | CC BY 4.0 |
| D23 | `sub-20_ses-2` NWB | 25,582,000 | CC BY 4.0 |
| D18 | `Id10 Physarum.mp4` | 4,485,308 | CC BY 4.0 |
| D22 | `sub-P11HMH_ses-20061101` NWB | 72,628,704 | CC BY 4.0 |
| D20 | Dryad `b6091` | 70,898,885 | CC0-1.0 |
| D19 | Physarum lane-state zip | 106,233,072 | CC BY 4.0 |

Raw files stay under `data/raw`. Derived extracts stay under `data/staging` or `data/processed`. The handoff zip excludes `data/raw`.

## Research requirements added after the first run

`docs/CAPABILITY_EXPANSION.md` is binding for how limits are read. Ethics governs goals and means (D-017). Operating and developing intelligence are named and not implemented.

E232 and E233 remain the executed follow-ups. Their implementation audits and the honeybee and electric-fish reconstruction are written. E238 and E239 are the later independent reference models. They have been run once, with parameters frozen beforehand, and they are not accepted architecture. E234 and E235 have each been run once and are not accepted architecture. E240 and E241 extend those two comparisons and are not accepted. E236 found no lane graph. E237 applied the Chara reading rules and did not count events. E242 and E243 are the scout-lifecycle and noise-estimator follow-ups. They do not replace E238 or E239. E244 through E251 are the condition round. E244 is the RQ-002 comparison and is not an architectural rule. E245 isolates site timing before any stop signal. E251 compares inhibition on those frozen schedules and does not install it. E246 estimates a noise slope and records a failed particle check. E247 and E248 extend the temporal and procedure comparisons and do not select an architecture. E249 and E250 continue the source audit: no graph, and unknown units stay unknown. E252 through E256 are the baseline follow-ups. E252 keeps RQ-002 as a question and adds missing and misleading provenance. E253 separates equal-site, unequal-site, and late-discovery conditions. E254 audits the particle update and compares particle counts. E255 adds a training-label baseline. E256 reports residual autocorrelation and leaves the Chara conversion unapplied. None of them is installed. D-029 registers E257 through E261 as proposed follow-ups and does not run them. D-030 sharpens those proposals and still does not run them. E257 has since been run once by `integrity-round` and is not installed. E258 has since been run once by `combination-round` and is not installed. E259 has since been run once by `estimator-round` and is not installed. A larger particle count moved the existing updates toward the posterior they were given, including the wrong noise law, and did not bring the wrong-noise variance ratio to 1. E260 has since been run once by `commitment-round` and is not installed. The stop rate stayed 0.30. Targeted inhibition changed commitment and conditional quality in opposite directions across the declared site conditions, and the late site stayed a timing result. E261 has since been run once by `dependence-round` and is not installed. Average cross-lane dependence exceeded the circular-shift null, individual pairs did not survive the declared correction, and no route was inferred. E262 has since been run once by `field-round` and is not installed. The synthetic gate did not separate the registered mechanisms, and no shared field was added to the runtime. A better measurement, a better decision, and a better capability stay separate claims. A consistent fabricated history is unverified. RQ-003 is registered, does not assume a combination helps, and is not implemented. The verification rule is `docs/VERIFICATION_REQUIREMENT.md`. Process-level GPU telemetry is still outstanding.

## Out of this milestone

Full DANDI collections, DANDI 000727, the 132.93 GB Physarum OME-Zarr corpus, Hydra, WESAD, a foundation-model download, TLC model checking, and a custom operating system.
