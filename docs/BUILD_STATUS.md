# Build status

Date: 2026-12-26. Package `aia_research` 0.1.0.

Labels mean what they say. Implemented is not the same as passed, and passed is not an accepted architecture rule.

| Gate | State | Evidence |
|---|---|---|
| A. Baseline and inventory | Passed | `docs/RESEARCH_BASELINE.md`, `docs/FILE_RECONCILIATION.md`, `docs/ENVIRONMENT.md`, original zips unchanged |
| 1. Environment | Passed | `.venv` Python 3.11.15, `pytest` 170 passed |
| 2. Data integrity | Passed | Seven files hashed under `data/raw`. D04 and the overview PDF match publisher SHA-256. D21 matches publisher MD5. D20 failed with HTTP 401 |
| 3. Typed NWB | Passed with a warning | E225 real session loaded. Failure cases passed. Electrode `unit` column is absent and was not filled in |
| 4. Initial experiments | Partial | E226, E228, E229, E231 executed. E227 synthetic only. E230 deferred. E232–E267 executed and not accepted. E262 gate failed. E263 did not assign one cause and recorded an identifiability limit. E264 did not acquire the count within the frozen trial budget. E265 compared three construction strategies and did not install one. E266 compared abstraction with fresh synthesis and did not install one. E267 compared persistence, retrieval, construction, and coordination and did not install one. E268 compared exact-key retrieval with descriptor retrieval and did not install one. E236, E249, E256, and E261 found no graph. E237, E250, and E256 counted no events |
| 5. Scaffold | Tested | `tests/test_runtime.py` passed: self-approval blocked, idempotent execute, unknown outcome not retried, prediction not relabeled, learning candidate not self-activated |
| 6. Benchmark report | Written | `docs/EXPERIMENT_REPORTS.md`. Experiment hypotheses were not promoted. Capability expansion is recorded in `docs/CAPABILITY_EXPANSION.md` as a research requirement |

## What ran

- `python -m pytest` — 170 passed in 9.11s after the E268 hash pin. The suite after the E267 pin, 165 passed in 11.70s, remains that checkpoint. The suite after the E266 pin, 160 passed in 11.09s, remains that checkpoint. The suite after the E265 pin, 154 passed in 10.28s, remains that checkpoint. The suite after the E264 pin, 150 passed in 10.11s, remains that checkpoint. The suite after the E263 pin, 142 passed in 11.53s, remains that checkpoint. The suite after the E262 pin, 135 passed in 10.66s, remains that checkpoint. The suite after the E261 pin, 124 passed in 8.77s, remains that checkpoint. The suite after the E260 pin, 119 passed in 8.46s, remains that checkpoint. The suite after the E259 pin, 115 passed in 8.09s, remains that checkpoint. The suite after the E258 pin, 109 passed in 8.14s, remains that checkpoint. The suite after the E257 pin, 103 passed in 10.88s, remains that checkpoint. The suite after the E252–E256 pins, 93 passed in 17.95s, remains that checkpoint. The earlier suite, 86 passed in 9.61s, remains the D-027 checkpoint. The D-026 suite, 77 passed in 7.87s, remains that checkpoint.
- `python -m aia_research constructive-round` — one run of E264. A second call refuses. E262 and E263 bytes unchanged. The count was not acquired. Architecture Alpha is not installed.
- `python -m aia_research adaptive-round` — one run of E265. A second call refuses. E264 bytes unchanged. Example-driven synthesis acquired the count on 20 of 20 held-out replicates. The grammar is not installed.
- `python -m aia_research abstraction-round` — one run of E266. A second call refuses. E265 bytes unchanged. The accepted abstraction did not make later tasks cheaper than fresh synthesis. It is not installed.
- `python -m aia_research integrated-round` — one run of E267. A second call refuses. E266 bytes unchanged. The full controller completed the scored bench and the ablations did not. It is not installed.
- `python -m aia_research transfer-round` — one run of E268. A second call refuses. E267 bytes unchanged. Descriptor retrieval transferred the stored counts. The lying request was applied, so the largest scored count is not an improvement over fresh. It is not installed.
- `python -m aia_research diagnostic-round` — one run of E263. A second call refuses. E262 bytes unchanged. The biological series was not loaded. No mechanism and no architecture were accepted.
- `python -m aia_research alpha-milestone` — prints the Architecture Alpha comparison. It does not write an experiment result and it does not install a runtime component.
- `python -m aia_research field-round` — one run of E262. A second call refuses. E226–E261 result bytes unchanged. The synthetic gate did not pass. No shared field is installed.
- `python -m aia_research dependence-round` — one run of E261. A second call refuses. E226–E260 result bytes unchanged. No route is installed.
- `python -m aia_research commitment-round` — one run of E260. A second call refuses. E226–E259 result bytes unchanged. Inhibition is not installed.
- `python -m aia_research estimator-round` — one run of E259. A second call refuses. E226–E258 result bytes unchanged. The filter is not installed.
- `python -m aia_research combination-round` — one run of E258. A second call refuses. E226–E257 result bytes unchanged. The mixture is not installed.
- `python -m aia_research integrity-round` — one run of E257. A second call refuses. E226–E256 result bytes unchanged. The detector is not installed.
- `python -m aia_research baseline-round` — one run of E252–E256. E226–E251 result bytes unchanged. No mechanism installed.
- `python -m aia_research inhibition-round` — one run of E251. E226–E250 result bytes unchanged. Stop signals compared and not installed.
- `python -m aia_research condition-round` — one run of E244–E250. E226–E243 result bytes unchanged. No mechanism installed.
- `python -m aia_research extend-experiments` — one run of E236, E237, and E240–E243. E234, E235, E238, and E239 bytes unchanged.
- `python -m aia_research capability-sequence` — lifecycle trace, oracle inspection, and one run of E234 and E235. Prior result bytes unchanged.
- `python -m aia_research reference-models` — one frozen run. E238 and E239 result files written. E227, E228, E232, and E233 bytes unchanged.
- `python -m aia_research followups` — colony map, false-commit diagnosis, and value-of-information probes. Scored `result.json` files unchanged.
- `python -m aia_research proposed` — E232 and E233. New result files. E227 and E228 scores unchanged.
- `python -m aia_research audit` — second writing compared with the scored modules. Result hashes unchanged.
- `python -m aia_research discover` — local registry only. No download.
- `python -m aia_research acquire` — exit 0, with D20 recorded as failed.
- `python -m aia_research run` — exit 0.
- `python -m aia_research telemetry` — smoke summary written.
- `python -m aia_research inventory` — `reports/host_inventory.json`.

## Support, in one place

- E225: typed ingest worked on the selected file and refused broken files.
- E226: fidelity advantage is real for the fields the flattened record drops, and it is not a decoding result.
- E227: synthetic feedback lowered RMSE; value-of-information missed the error band; three frozen probes also missed it; fish data absent.
- E228: synthetic receiver policies increased false commits; the workbook is described at colony grain, with no confirmatory test.
- E232: delivery acknowledgement matches broadcast; independent majority beats broadcast; tie-as-wrong raises false commits; source corroboration did not beat majority on the shared bloc. The audit matches the code and classifies a biological mismatch plus a conceptual limitation of that corroboration rule.
- E233: the preregistered Kalman gate missed the E227 band and was overconfident. The audit matches the code. Filter variance follows the estimate gap, and the world noise follows the truth gap. Feedback remains the stronger scored controller. The Kalman baseline stays.
- E238: targeted stops do not hit the dancer's own site. Decay does not free scouts for a site that appears later. Equal-site resolution reverses between the primary and held-out blocks. Decision time is cycle 0 whenever a unique quorum exists. No architectural rule is accepted.
- E239: the slip controller changes amplitude with reafferent gain and holds slip. The predictive measurement variance, computed without the hidden truth, sits near a variance ratio of 1. The point-estimate variance remains several times too small. The learning curve is a separate unimodal scenario. No architectural rule is accepted.
- E234: an ordered window learns and retains a successor rule better than a position-shuffled window with the same learner and budget. An independent label does not show that gap. This is synthetic evidence about the representation. E226 is unchanged.
- E235: a closed search can record finding `range3`, constructing it from a declared list, refusing an absent product, and failing when expansion is disabled. The search cannot approve itself. This is not open-ended research and not an accepted architecture.
- E240: the ordered window keeps a gap above 0.10 on seven temporal tasks. The gap shrinks on a length-6 chain, where shuffle and counts are no longer near chance. An unrelated label outside the window is not retained. Successor weights do not solve a new context label until they are trained on it.
- E241: four closed-list tasks succeed on held-out, retention, and transfer. Evaluation counts follow a random index from 1 to 8. The product target is outside the list and is not treated as a refuted idea.
- E236: the lane scripts name a solution partition and do not supply edges. No route was computed.
- E237: the KCl example converts +270 mV to −180 mV. Fourteen files stay without a sample rate. No event count.
- E242: travel, silence, and the move can be separated. The better site is still almost never the one that moves. E238 is unchanged.
- E243: a belief-based variance is closer to calibrated than a point variance when the slope is right. Under the wrong slope, an innovation residual is less wrong and is still far from a ratio of 1. E233 and E239 are unchanged.
- E244: provenance lowers Brier on duplicate, correlated, and action-influenced cases and lowers confidence on wrong copies. Strict accuracy falls where the record abstains. Independent sources are unchanged. This justifies further investigation of RQ-002 and does not install a rule.
- E245: on the near and after schedules, quorum precedes the late site's dance and matches the best site already visited. The later move still follows that earlier commitment. Stop signals were absent.
- E246: an innovation match can select a neighboring grid slope. The 32-particle check missed the declared gap. The oracle stays diagnostic.
- E247: ordered windows beat counts, transitions, and shuffled windows on the base successor task. The gap fails when the next symbol is biased toward 0. A longer window helps a lag-5 label and does not help a label that is already the last symbol.
- E248: construction builds absolute value, which the catalog does not contain. Product is in the language and past the budget of 64. Range and modulo are outside the generator. The search does not approve itself.
- E249: the Physarum source is a 64-lane time series. Lag-1 autocorrelation is descriptive. No route.
- E250: 14 traces still have no time unit. Offset and measurement convention are missing on every trace. No events were counted.
- E251: targeted inhibition records cross-site stops and zero same-site stops. On the near and after schedules, quorum still precedes the late dance in every arm. Stop signals are not installed.
- E252: an intact provenance record keeps the E244 Brier hierarchy. The gain disappears when the dependency marks are erased or every row is called independent. Under abstention cost 0.25, utility falls on duplicates and action echoes and rises on correlated errors. The coordinator is not installed.
- E253: equal sites, unequal sites, and a late better site are scored separately. On the late condition, quorum near cycle 5 precedes the move near cycle 17, and every arm selects the early site. Accuracy among equal-site moves is uninformative because both sites share the maximum quality.
- E254: the collapsed particle update was audited, then run at 32, 128, and 512 particles. The 32-particle mark misses 0.25 of 1 on seven of eight cells. The 128- and 512-particle cells sit inside that mark. The mark is not a pass rule. The E246 slope estimate stays separate.
- E255: ordered retention beats a training-majority baseline on the unforced successor. At a realized label-zero rate near 0.72, both the ordered and shuffled arms sit below that baseline on raw accuracy.
- E256: mean lag-1 autocorrelation falls from 0.966 to 0.871 after a trend and a common mode. That residual is not a route. No Chara trace stated the conversion. The event count stays null.
- E257: a signed provenance account can be intact, authenticated, and consistent while the account is still false. A fabricated history with no independent check is unverified. The same history with one reused attestation is labeled supported. A changed observation value stays supported because the digest does not cover values. Visible-label sensitivity is agreement with the label. Not installed.
- E258: a training-only mixture of a class prior and temporal order. Accuracy did not exceed both sources on any scored cell. A prior shift can carry the training weight into the new label distribution. An inverse successor leaves the mixture with the temporal collapse. Brier and calibration can move differently from accuracy and balanced accuracy. Not installed.
- E259: the existing collapsed and carried updates at 32, 128, and 512 particles, scored against the existing Kalman update. On the matched linear-Gaussian cell, 512 particles are closer to the Kalman mean than 32. On the shared wrong-noise cell both move toward a Kalman filter that uses observation standard deviation 0.50 while the data were generated at 0.12. The truth-side variance ratio stays near 0.35 to 0.40 at 512 particles. The 0.25 band stays diagnostic. The collapsed update does not resample. The carried update resamples every step. Not installed.
- E260: the existing scout trial at stop rate 0.30, on competing recruitment, comparable alternatives, deadlock, and a late site. Targeted inhibition raises commitment on the shared-quality cell and lowers conditional quality when the qualities differ. Indiscriminate inhibition lowers commitment on every cell. The late site stays a timing result. Equal-site accuracy does not rank the arms. Not installed.
- E261: cross-lane and lagged dependence on the 64 lane series, against a circular-shift null and a within-lane permutation. The summary means exceed the shift null after Benjamini-Hochberg correction. The pairwise map rejects nothing at the declared draw resolution. Correlation is not a route. Not installed. No coordinator, filter, memory, stop rate, combiner, or edge was added.
- E262: shared field, pairwise ridge coupling, and a hybrid, scored against an independent AR(2). The synthetic gate recovered 0, 1, and 0 of 20 replicates. Mechanism identification is not permitted. The biological held-out scores stay descriptive. Not installed. No coordinator, filter, memory, stop rate, combiner, edge, or shared field was added.
- E263: the unchanged estimator on new controls. The priority rule names no single cause. The traveling-field generator is still labeled pairwise on 20 of 20 replicates, and that identifiability limit is recorded. Biology was not refit. Not installed.
- Architecture Alpha: a separate prototype learns, retains, transfers, and constructs a held-out-approved procedure in one synthetic comparison. It is not an accepted architecture.
- E264: the same prototype, on a count that the closed grammar cannot express. Held-out acquisition is 0 of 20. The target fold was not among the programs the 4-trial budget could examine. Not installed.
- E265: three construction strategies under the same four incremental trials. Held-out acquisition is 1, 2, and 20 of 20. The related count is 0, 0, and 11 of 20. Not installed. A higher count is not an accepted architecture.
- E266: four arms under four trials per task. The accepted abstraction tied exact retrieval on the repeated count and acquired none of the new threshold, the interval, or the sum. Fresh synthesis acquired the new single-threshold tasks. Not installed. A compact library is not an accepted architecture.
- E267: four arms under four trials per problem. Scored successes were 20, 40, 60, and 160 of 160. Scored trials were 52, 0, 52, and 52. The below-count was not applied to an above gate. The arms did not include a fixed schedule. Equal constructor trials were not equal coordinator steps. Not installed. A higher count on this bench is not an accepted architecture.
- E268: four retrieval arms under four trials per problem. Retrieval successes were 20, 120, 120, and 0 of 120. Scored successes were 40, 140, 180, and 20 of 180. Scored trials were 0, 0, 45, and 45. Incorrect applications were 60, 20, 20, and 0. Contextual construction is not an improvement over fresh under the preregistered rule. Not installed. A higher count on this bench is not an accepted architecture.
- E229: synthetic recompute survived a cut; the Physarum clip did not show a routing gain.
- E230: not run.
- E231: leakage detector works; no confirmatory biological split is claimed.

## Publication

The local research-record archives through v0.3 are built and not published. v0.2 remains SHA-256 `066eb51b5d10aacd8101f78f51447944232a063c0d739ebebbcfa53dc7ea717a`, 610682 bytes. v0.3 remains SHA-256 `b16bcb13351e88cda3310c81e9eef88f0044bbb2063e155a01c373a19d568a6d`, 677477 bytes. v0.4 remains the closed archive described in `docs/RELEASE_MANIFEST_v0.4.md`. v0.5's contents are in `docs/RELEASE_MANIFEST_v0.5.md`. Each archive digest is written beside its zip and is not a member of that zip. The public repository is https://github.com/dappalumbo91/brain-inspired-functional-ai-architecture. The first reviewed commit is `d62281e62b7b1578d1f8b05953b702be48676685` on `main`. The repository-local author is damian arthur palumbo. The repository-local email is the GitHub noreply address for account 212762660. Global git identity was not changed. Release `v0.5` is the unchanged archive, SHA-256 `09d7ac7a99ff4c912154e10eb19af6248f50ab72e1e1d1c4f31ae5c3c227dba6`. There is no license file. Public visibility does not grant reuse. Apache-2.0 and CC BY 4.0 remain recommendations. v0.6 remains the E265 archive. Its digest is the sibling sidecar and is not a member of that zip. v0.7 remains the published E266 archive. Its digest is in `docs/RELEASE_INDEX.md` and is not inserted here. v0.8 remains SHA-256 `db9cb13fba5cefa1048747decd00a2288851475267385a840149ac90d4feb880`, 964007 bytes, 222 zip entries. Its digest is in `docs/RELEASE_INDEX.md` and is not inserted into D-047 or the v0.8 manifest. v0.9 is built by `packaging/make_research_record_v09.py` after this file. Its digest is the sibling sidecar and is not inserted here. Two frozen records still contain escaped Windows paths. The public-export copies redact those strings and leave the originals unchanged. Hugging Face and Kaggle have no new upload.
