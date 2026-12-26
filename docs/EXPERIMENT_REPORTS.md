# Experiment reports

Software version `0.1.0`. Interpreter CPython 3.11.15. Command: `python -m aia_research run`. Artifacts are under `experiments/`. These runs do not accept an architectural rule.

Independent units are a session, a colony, or a synthetic seed. Rows inside one session or one sheet are not extra biological replications.

## E225 — NWB ingest

**Hypothesis.** A typed NWB adapter keeps task timing, units, and lineage that a generic HDF5 listing does not assign.

**Data.** DANDI 000004 version `0.220126.1852`, file `sub-P11HMH_ses-20061101_ecephys+image.nwb`, 72,628,704 bytes, SHA-256 `ed70cbaa4c9ac65a4365bb805e4fb2f8689de7e0f867f9a8247285980acf7781`, CC BY 4.0. One session.

**Result.** Status `executed`. Typed loader status `ok`. NWB version attribute `2.1.0`. Generic h5py listed 62 datasets and did not assign trial meaning.

The file records subject id `P11HMH`, species Human, age `16`, sex `M`, description `Right Lateral Frontal`. Session description: `New/Old recognition task for ID: 9.` Identifier `H11_9`. Session id is absent. Trials: 200, columns include `start_time`, `stop_time`, `stim_phase`, `stimCategory`, `new_old_labels_recog`, and `response_time`. Start times are monotonic from 6821.208244 to 9089.634663. Nonpositive durations: 0. Units table: 25, with `spike_times`. Electrodes: 9. The electrode table has no `unit` column. The adapter warned and did not invent one.

Failure cases in `data/synthetic/e225` all passed: a non-HDF5 file fails, a truncated file fails, a file with no subject records subject as absent, and non-monotonic timestamps are flagged.

**Limitation.** One clinical intracranial session, including a recorded age of 16. Not a general cognition sample. Publisher checksum was not in the asset record we used, so integrity is the local hash.

## E226 — time-indexed working memory

**Hypothesis.** Time-indexed trial records keep task fields that a duration-only stream drops.

**Data.** DANDI 000469 version `0.240123.1806`, `sub-20_ses-2_ecephys+image.nwb`, 25,582,000 bytes, SHA-256 `311de59768282dfe9bb7df249abf0e1efb5383981c6fe93d5760a32da9fe6270`, CC BY 4.0. 135 trials. One subject-session. No train/test split.

**Result.** Status `executed`. The predeclared hint list kept `loadsProbe_PicIDs`, `probe_in_out`, `response_accuracy`, `timestamps_Probe`, and `timestamps_Response`. Time-indexed label fidelity 1.0. Flattened label fidelity 0.0. Boundary retention 1.0 versus 0.0. Start order preserved. Fidelity advantage 1.0.

That advantage is the representation definition: the flattened record stores duration only. No decoder was trained, so downstream task performance was not measured.

The hint substrings did not match `timestamps_Encoding1` or `timestamps_Maintenance` (`encode` is not a substring of `encoding`). Those columns stay out of this score. Changing the hints after seeing the names would be a new preregistration.

## E227 — active sensing

**Hypothesis, synthetic only.** At the same step budget, feedback that moves the sensor toward the estimate has lower mean RMSE than passive sampling. Value-of-information supports a saving only if it uses fewer observations and its mean RMSE is at most 5% higher than feedback.

**Data.** 20 seeds, 40 steps. No fish archive. D24 was not downloaded.

**Result.** Status `executed_synthetic_only`.

| Policy | Mean RMSE | SD | Mean observations |
|---|---|---|---|
| Passive | 0.748 | 0.427 | 40 |
| Feedback | 0.387 | 0.153 | 40 |
| Value of information | 0.445 | 0.133 | 27.25 |

Feedback mean RMSE is lower at the same observation count. That supports the synthetic rule. Value-of-information used fewer observations, and its mean RMSE is higher than the 5% band around feedback, so that arm does not pass. This is not evidence about electric fish.

### E227-F1 — why the value-of-information arm missed

The scored function is unchanged. The trace uses the same 20 seeds and matches the scored observation count of 27.25.

The arm treats one quantity as valuable: its uncertainty proxy, and it samples when that proxy is above 0.45. After a sample the proxy is `0.55 * previous + 0.45 * |observation - estimate|`. After a skip it adds 0.2, capped at 2.5. The truth moves with standard deviation 0.35, and that scale is not the skip increment. The decision does not receive predicted tracking error, a separate observation cost, the true error, or a wait limit beyond the flat 0.2.

On these seeds the sensor coordinate was unchanged on every skipped step, because the scored code moves the sensor only when it samples. Every skip lasted one step. Adding 0.2 put the next step back over 0.45, so the arm never waited longer than that.

Across 255 skipped steps, mean absolute error was 0.395, against 0.454 on sampled steps. The proxy is lower on skips (mean 0.367) than on samples (mean 0.633). It is also wrong about the need for a sample on a large share of skips: 90 of 255 skipped steps already had absolute error above 0.45, and on those steps the proxy averaged 0.375. The rule cannot see that error.

Three probes were frozen before execution. A probe passes only if mean RMSE is at most 1.05 times the scored feedback mean (limit 0.4066) and mean observations are below 40. Passing would not replace the scored arm. No probe was retuned.

| Probe | What changed | Mean RMSE | Mean observations | Pass |
|---|---|---|---|---|
| A | Sensor still moves on a skip. Sample rule unchanged. | 0.447 | 27.15 | No |
| B | Skip growth uses 0.35. Sensor still freezes on a skip. | 0.466 | 29.30 | No |
| C | Sample when predicted error exceeds 0.57, or when `0.35 * steps waited` exceeds 0.45. Sensor also moves on a skip. | 0.464 | 24.70 | No |

Probe A stays near the scored value-of-information RMSE of 0.445. Moving the sensor during a one-step skip does not recover the feedback band, because the estimate itself is not updated on a skip and RMSE is the estimate's error. Probe B samples more often and the error rises. Probe C spends fewer observations and also misses the band. The feedback result stands. The cost claim for this family of rules does not.

## E228 — receiver-aware communication

**Hypothesis, synthetic only.** Acknowledgement or a group quorum lowers the false-commit rate relative to one-sender broadcast.

**Empirical audit.** Workbook SHA-256 `409248e0f48fc8382bfb21819d2cf0b2c06000f341ad92c15bb237b28e765b63`, CC BY 4.0, 16 sheets. Sheet names include `Exp 1-1` through controls and `Sample sizes table`. Headers include `Colony`, `Bee ID` / `BeeID`, and `Trial no.` on some sheets. Row counts are in `experiments/E228/workbook_audit.json`. No confirmatory statistic was computed. Bees were not treated as independent colonies. The Dryad nest-site zip was not acquired (HTTP 401/403).

**Synthetic result.** 40 seeds, 12 agents, 3 groups, correlated group-level label flips. Mean false-commit rate: broadcast 0.475, acknowledgement 0.600, quorum 0.675. Both receiver-aware policies committed to the wrong option more often under this bias. Message counts were 1, 13, and 3. Dissent retained was 0, 4.425, and 0.725. The synthetic hypothesis is not supported. The workbook was not used as input to the simulation.

### E228-F1 — colony grain of the workbook

Colony is the independent unit. A bee id, where a sheet has one, is nested in its colony. Rows are not extra colonies. No confirmatory test was computed. The synthetic policies were not fit to these sheets. Full counts and the unresolved conflicts are in `experiments/E228/colony_analysis.json`.

The sample-sizes table says: experiment 1, colonies A/B/C, 24 bees, altering total audience; experiment 2, D/E/F, 20 bees, young-bee audience; Ctrl 1, C1–C3, 10 bees; Ctrl 2, C1–C3, 12 bees; Ctrl 3, C1–C3, 6 bees; Ctrl 4, C4–C6, 24 bees, side A versus side B. Sheet `test` is empty.

Sheets whose unique bee counts match that table: `Exp 1-2` and `Exp 1-3` have 24 bees in each of A, B, and C. `Exp 2-2` has 20 bees in each of D, E, and F. `Ctrl 2` has 12 rows in each of C1, C2, and C3 and no bee id, so the matching row count is not an identified bee.

Conflicts left unresolved:

| Sheet | What the sheet shows | What the table says |
|---|---|---|
| Exp 1-1 | 20 rows in each of A, B, C. No bee id. | 24 bees |
| Exp 1-4 | 10, 6, and 5 bees in A, B, C | 24 bees |
| Exp 1-6 | 19, 20, and 19 bees. Colony C repeats `Trajectory bee24` | 24 bees |
| Exp 2-1 | 15 rows in each of D, E, F. No bee id. | 20 bees |
| Exp 2-3 | 30, 30, and 36 bee ids. Ids do not repeat inside the sheet. | 20 bees |
| Exp 2, same followers | 19, 13, and 17 rows. No bee id. | 20 bees |
| Ctrl 1 | 5 bee ids and 10 rows in each of C1, C2, C3. Each id appears twice. | 10 bees |
| Ctrl 3 | 18 rows in each colony. No bee id. Columns are component, trial, treatment, and peak area. | 6 bees |
| Ctrl 4 side AB | Colonies H, I, J. 12 bee ids and 24 rows each. Each id appears twice. | C4, C5, C6, 24 bees |
| Ctrl Image J | C4, C5, C6 with 5, 5, and 7 bees | C4, C5, C6, 24 bees |

H/I/J are not renamed to C4/C5/C6. The image sheet shares the table's labels and is a different count. Those two sheets stay separate.

The sheets do contain the measurements the four questions need, except nest-site selection.

Audience and composition columns are on the Exp 1 sheets, the Exp 2 sheets, and Ctrl 4. Recruitment columns (returning bees, dancing foragers, propensity, followers) are on Exp 1-1, Exp 1-2, Exp 1-3, Exp 1-4, Exp 2-1, Exp 2-2, the same-follower sheet, and Ctrl 4. Signaling columns (waggle and return geometry, trophallaxis, and SPME peak area) are on the dance sheets, Ctrl 1, Ctrl 3, Ctrl 4, and the image sheet. Ctrl 2 records bees removed, fanning, aggression, and lunging. That is a handling control.

Row means differ across the three colony labels. In Exp 1-1, mean dance-floor counts are 174, 177, and 168, and mean dance followers are 83.8, 74.5, and 56.5, on 20 rows per colony. In Exp 2-1, mean total audience is 98.2, 96.5, and 116.3, on 15 rows per colony. Those rows pool the audience phases assigned inside each colony. Three labels, with trials and bees nested inside them, can be described. They do not support a confirmatory claim that colonies differ.

Nest-site selection has no column in this workbook. The Dryad nest-site zip was not acquired. This file does not support a nest-site claim.

### E228-F1 — why acknowledgement and quorum lost to broadcast

This section uses the synthetic generator only. It does not use the workbook.

The replay matches the scored false-commit rates: broadcast 0.475, acknowledgement 0.600, quorum 0.675. Mean individual error was 0.490, beside the model expectation 0.48. Mean groups flipped per world: 1.425 of 3.

The simulator has no delay and no sender payoff. Broadcast is agent 0's bit. Those two candidate causes are absent from this result.

Two causes are present.

Correlated flips change the group vote. Of 57 flipped group votes, 37 were a wrong majority, 14 were 2–2 ties, and 6 were correct. Of 63 unflipped group votes, 42 were correct, 16 were ties, and 5 were a wrong majority. A flipped group is coded wrong far more often than an unflipped group. Majority and quorum then repeat that group-level error. They do not average it away.

The threshold codes a tie as option 0, which is the wrong option. With 12 agents, a 6–6 acknowledgement is a false commit. With groups of 4, a 2–2 group is a vote for 0. Ten of the 24 acknowledgement false commits are those 6–6 ties. Fourteen are genuine wrong majorities. Twenty of the 27 quorum false commits include at least one tied group. Thirty of 120 group votes are ties.

One-factor checks, not adopted:

| Check | Broadcast | Acknowledgement | Quorum |
|---|---|---|---|
| Scored run, flip probability 0.45, groups of 4 | 0.475 | 0.600 | 0.675 |
| Flip removed, same 12-agent draws | 0.275 | 0.150 | 0.300 |
| Groups of 5, flip kept, new draws | 0.350 | 0.375 | 0.350 |

Removing the flip makes acknowledgement better than broadcast on the same private bits (0.150 versus 0.275). That is the cause of acknowledgement's loss in the scored run. Quorum falls from 0.675 to 0.300 and is still above that paired broadcast rate: broadcast is 11 of 40, quorum is 12 of 40. Removing the flip is not enough to put quorum under broadcast.

Odd groups remove the tie-to-zero coding and keep the correlated flip. Those draws are not the original worlds. Acknowledgement is 0.375 against broadcast 0.350, and quorum equals broadcast at 0.350. The tie rule is a real contributor, and it is not required for the receiver policies to fail to beat broadcast.

The scored rules stay as run. A replacement coordination rule waits until a later preregistered test. The honeybee sheets remain a separate description.

## E232 — correlated evidence and collective decisions

**Status.** Executed. Not an accepted architectural rule. The E228 scores are untouched. The honeybee workbook was not an input. Seeds are `range(40)` on the stream `[232, seed, cell_index]`, which is a different generator from E228.

**Question.** When do agreement, acknowledgement, and a count of distinct sources change false commits? Abstention is a third outcome. It is not coded as the wrong option.

**Policies.** Broadcast uses agent 0. Delivery acknowledgement spends 13 messages and then uses agent 0. Majority either codes a tie as wrong, abstains unless the lead is at least 1, or abstains unless the lead is at least 4. Quorum does the same inside index groups and then requires two groups. Corroboration takes one vote per evidence source and commits only when at least two sources agree and outnumber the other side. A bloc is one source. One source alone abstains. Comprehension acknowledgement is not in this generator.

**Hypotheses, fixed before the run.**

| Id | Rule | Result |
|---|---|---|
| H1 | On a shared bloc, corroboration has a lower false-commit rate than majority-with-abstention, abstains on fewer than 90% of trials, and keeps at least half of that majority's correct commits | Unsupported |
| H2 | With private sources and accuracy 0.70, majority-with-abstention has a lower false-commit rate than broadcast | Supported |
| H3 | Delivery acknowledgement chooses the sender bit on every seed | Supported |
| H4 | On shared groups of 4, coding a tie as wrong raises the false-commit rate above abstention | Supported |

**Independent errors, 12 private sources, accuracy 0.70.** Majority-with-abstention has false-commit rate 0.000 and correct-commit rate 0.900, against broadcast 0.300 and 0.700. It abstains on 0.100. Corroboration matches those majority rates, because each agent is its own source. Delivery acknowledgement matches broadcast and spends 13 messages to do it.

**Shared groups, accuracy 0.70, flip probability 0.45.** Three sources, and the index groups are those sources. Corroboration therefore matches quorum-with-abstention.

| Policy | False commit | Correct commit | Abstain |
|---|---|---|---|
| Broadcast | 0.425 | 0.575 | 0.000 |
| Majority, tie coded wrong | 0.550 | 0.450 | 0.000 |
| Majority, abstain on a tie | 0.350 | 0.450 | 0.200 |
| Quorum, tie coded wrong | 0.650 | 0.350 | 0.000 |
| Quorum or corroboration, abstain on a tie | 0.250 | 0.350 | 0.400 |

Counting heads under a shared flip makes both majority and quorum worse than one sender. Abstention removes the tie-to-wrong coding: the false-commit rate falls from 0.550 to 0.350, and the correct-commit rate stays 0.450. Among the trials that do commit, the conditional false rate falls from 0.550 to 0.438. Quorum-with-abstention lowers false commits to 0.250 and also lowers correct commits to 0.350.

**Shared bloc.** Six agents share one source. Six agents have private sources. The bloc is one corroborating vote.

| Policy | False commit | Correct commit | Abstain |
|---|---|---|---|
| Broadcast | 0.550 | 0.450 | 0.000 |
| Majority, tie coded wrong | 0.550 | 0.450 | 0.000 |
| Majority, abstain on a tie | 0.325 | 0.450 | 0.225 |
| Corroboration | 0.375 | 0.575 | 0.050 |

H1 fails on the false-commit comparison: 0.375 is above 0.325. Corroboration abstains less and commits in both directions. Its correct-commit rate is higher (0.575 against 0.450). Its conditional false rate, among commitments, is 0.395 against 0.419. That conditional figure was not the preregistered claim. The claim that failed is the unconditional false-commit rate. The coordinator is not adopted.

**The grid around those cells.** At accuracy 0.55 with private sources, majority-with-abstention has false-commit rate 0.150 against broadcast 0.600. At accuracy 0.90 the majority false-commit rate is 0.000 against broadcast 0.125. With 9 agents in three shared groups, a tie is impossible, majority-with-abstention still has false-commit rate 0.575 against broadcast 0.425, and corroboration matches quorum at 0.625. With 15 agents the majority false-commit rate is 0.425 against broadcast 0.500. A lead of 4 cuts false commits further and abstains on most trials: 0.775 of the 9-agent trials and 0.675 of the 15-agent trials. The full grid is `experiments/E232/result.json`.

## E233 — calibrated uncertainty and predictive state

**Status.** Executed. Not an accepted filter. The E227 scores are untouched. No fish data.

**Baseline.** Random-walk Kalman filter. The mean stays put when no observation arrives, and the variance grows by `0.35²`. Initial variance is 1. Measurement variance uses `|sensor - estimate|`, never the hidden truth. The actual observation noise still uses `|sensor - truth|`. The sensor moves toward the estimate on every step, including steps with no observation. The only arm allowed to support a cost claim is `kalman_std_0.45`: sample when the predictive standard deviation exceeds 0.45. The pass line is the E227 band, mean RMSE at most 0.4066 and fewer than 40 observations. The other taus and the first-K schedules are a reported grid.

**Reference.** Recomputed feedback matches the scored mean, RMSE 0.387 at 40 observations.

| Arm | Mean RMSE | Mean observations | Mean error² / reported variance | Fraction beyond 1.96 reported std | Cost claim |
|---|---|---|---|---|---|
| Scored feedback | 0.387 | 40 | — | — | Already scored in E227 |
| Scored value-of-information | 0.445 | 27.25 | — | — | Unsupported in E227 |
| Kalman, every step | 0.512 | 40.00 | 10.88 | 0.337 | Not eligible |
| Kalman, std > 0.25 | 0.512 | 40.00 | 10.88 | 0.337 | Not eligible |
| Kalman, std > 0.45 | 0.601 | 20.20 | 8.88 | 0.345 | Unsupported |
| Kalman, std > 0.70 | 0.782 | 10.00 | 11.84 | 0.291 | Not eligible |
| Kalman, std > 1.00 | 1.028 | 5.00 | 12.17 | 0.259 | Not eligible |
| Kalman, value above 0.12 | 0.523 | 36.50 | 9.64 | 0.345 | Not eligible |
| Kalman, first 10 | 1.384 | 10.00 | 5.20 | 0.183 | Not eligible |
| Kalman, first 20 | 0.800 | 20.00 | 7.60 | 0.204 | Not eligible |
| Kalman, first 30 | 0.605 | 30.00 | 8.91 | 0.272 | Not eligible |
| Kalman, first 40 | 0.512 | 40.00 | 10.88 | 0.337 | Not eligible |

No arm meets the numeric band. The primary arm is worse than both scored feedback and the scored value-of-information proxy.

The variance ratios are far above 1, and about a third of steps fall outside the nominal 95% interval. The filter is overconfident on this world. The code supplies a reason without a retune: the sensor is pulled onto the estimate, so `|sensor - estimate|` shrinks and the filter's measurement variance falls toward the noise floor. The true noise depends on `|sensor - truth|`, which that pair can leave large. The filter then trusts a noisy observation and collapses its variance.

Treating the scored residual proxy as if it were a standard deviation gives a mean squared-error ratio of 0.850 and a mean tail rate of 0.050. That arithmetic does not make the proxy a variance. E227-F1 still stands: 90 of 255 skipped steps already had absolute error above 0.45. Coverage of a Gaussian interval and the decision to skip are different checks.

Stopping observations freezes the mean of a random walk. After 10 observations the remaining 30 predicted steps have mean RMSE 1.384. Widening the variance is the honest prediction of uncertainty. It does not keep the point estimate on the truth. The filter was not replaced after these ratios.

**Audit, separate from this score.** A second writing of the voting rules and of this Kalman step matches the scored modules on the original seeds. Result hashes are unchanged: E232 `c560c40da01ad86057d2836eb4924ca9ec866907bb3bb8086ac9bc664beb4053`, E233 `a1ae923266dbc2baa37f06d8e3865b9885d3cf580f13fbb93c21ea0c9981c711`. E232's false, correct, and abstain rates use the seed count as the denominator. E233's gate uses `sqrt(variance)`, and the calibration ratio divides squared error by variance. On the primary arm, all 800 steps set filter variance from `|sensor - estimate|`. Mean absolute gap to the estimate is 0.111. Mean absolute gap to the truth is 0.486. Mean filter variance is 0.063. Mean world noise variance is 0.400. Classes applied to E232: biological mismatch and conceptual limitation of source-id corroboration. Classes applied to E233: biological mismatch, mathematical mismatch of the noise model, and conceptual limitation of treating predictive variance as observation reliability. Implementation defect, measurement defect, experimental defect, and resource constraint were not indicated. The honeybee and electric-fish map is `docs/BIOLOGICAL_REFERENCE_E232_E233.md`. The audit files do not replace the tables above.

## E238 — naturalistic honeybee decision dynamics

**Status.** Executed. Not an accepted decision rule. E232 is untouched. `parameters_adjusted_after_results` is false. Result SHA-256 `30d4cb3fda293da43ce7d42023ed067a3e70bd954b7ec6a43082c90e9ad2de1a`, 27912 bytes.

**What was simulated.** Forty-eight individual scouts and competing cavities. Each scout carries a site preference, a noisy quality estimate, a visit count, dance circuits, a recruitment record, accumulated stop signals, and a commitment flag. One cycle discovers available sites, inspects, sets dance from the estimate, recruits uncommitted scouts in proportion to dance, delivers stop signals, decays dance, and then counts a quorum. Recruitment, decay, indiscriminate inhibition, targeted cross-inhibition, and the quorum-plus-implementation transition are separate conditions. Decay is off only in plain recruitment. Targeted stops and the implementation transition appear only in the conditions named for them. A stop that reaches the limit of 3 clears the dance and the commitment. Decay to zero leaves the scout committed. A decision is the first cycle with exactly one site at 15 or more committed scouts. Two sites crossing together are a tie. Without the quorum condition, dancing can continue after that first crossing, and `implementation_rate` stays 0.

**Reference and declared scales.** Dance decay of 15 circuits per visit is the Seeley 2003 figure used by Passino and Seeley 2006. Quorum 15 is the midpoint of the 10–20 range in Seeley and Visscher 2004, not a fit. Seeley and colleagues, Science 2012, supply the targeted-stop mechanism. Seeley and colleagues, Journal of Experimental Biology 2008, PMID 19011208, supply dance decay across visits. Perdriau and Myerscough, Biology Letters 2007, supply the scenario contrast between a delayed second site and low-quality versus high-quality pairs. Their transition matrix was not copied. The D21 workbook records audience and waggle measures and was not used. Declared scales, fixed before the run: initial dance 90 circuits at quality 1, recruitment coefficient 0.15, discovery probability 0.25, stop probability 0.30, stop limit 3, quality noise 0.05, 30 cycles, seeds 0–19, streams 238 and 2380.

**Omitted.** Spatial waggle angle and distance, a scout that inspects both cavities, piping and flight, travel time, and the 2007 transition matrix. Quorum here is a committed headcount.

**Equal sites, fraction of 20 seeds with a single winner.** There is no unique best site, so `chose_best_rate` is 0 in every cell.

| Condition | Primary single rate | Held-out single rate | Same-site stops, primary / held-out |
|---|---|---|---|
| Recruitment | 0.15 | 0.15 | 0 / 0 |
| Recruitment and decay | 0.10 | 0.40 | 0 / 0 |
| Indiscriminate inhibition | 0.20 | 0.25 | 1240 / 1193 |
| Targeted inhibition | 0.40 | 0.15 | 0 / 0 |
| Full model | 0.20 | 0.40 | 0 / 0 |

**Late better site.** Qualities 0.4 at cycle 0 and 0.9 at cycle 8. Recruitment and decay both have single rate 1.00 and best-site rate 0.00 on both blocks. The late site's mean dance is 0 on the primary block for both conditions, and 15.8 for decay on the held-out block. The swarm is absorbed by the first site on cycle 0. Decay reduces dance and does not return a scout to search.

**Quorum speed.** The single cavity reaches a unique decision on all 20 seeds in both blocks, at cycle 0. The split of the same quality across two cavities has 6 primary single decisions and 4 held-out single decisions, also at cycle 0. Expected discoveries on cycle 0 are `48 × 0.25`, and same-cycle recruitment can cross 15 immediately. Decision time is therefore unidentified at these scales.

**Dance and choice under unequal quality.** On the high pair, full-model mean dance is 418.8 versus 528.6 on the primary block and 394.5 versus 528.9 on the held-out block, with the larger total on quality 1.0. Full-model best-site rates are 0.45 and 0.35 on the low pair, and 0.20 and 0.10 on the high pair. Absolute accuracy stays below one half.

| Hypothesis | Result | Class |
|---|---|---|
| H1. Targeted inhibition produces more single winners than decay on equal sites, on both blocks | Unsupported. Primary 0.40 against 0.10. Held-out 0.15 against 0.40 | The two blocks disagree. A primary-only gain is not support |
| H2. Decay improves choice of a better site found later | Unsupported. Best-site rate stays 0.00 | Model mismatch. Committed scouts are not released, and discovery of the first site finishes before the second site exists |
| H3. Targeted and full-model same-site stops are 0, and indiscriminate same-site stops are above 0 | Supported. Implementation check | Targeting matches the written rule |
| H4. Splitting one site across two cavities delays quorum, with at least 5 single decisions on each block | Inconclusive | Measurement limit. Times that exist are 0, and the held-out split has 4 single decisions |
| H5. The better high-pair site accumulates more dance | Supported. Specification check | Initial circuits scale with the quality estimate |
| H6. Targeted inhibition produces more single winners than indiscriminate inhibition on equal sites, on both blocks | Unsupported. Primary 0.40 against 0.20. Held-out 0.15 against 0.25 | Same disagreement as H1 |
| H7. The low pair is chosen correctly more often than the high pair | Supported as the preregistered comparison in this model | Not the 2007 equations. Absolute rates remain low |

No parameter was searched after these outcomes.

**Lifecycle inspection, after the score.** `experiments/E238/lifecycle_trace.json` repeats the published transitions and matches `run_scout_trial` on the public fields. The result file above was not rewritten. On seed 0 of recruitment-and-decay with the late site, cycle 0 discovers 9 scouts and recruits 24. Thirty-three scouts are already on the first site, the decision is latched, and 15 scouts are still uncommitted. No stop signal fires. The visit counter never exceeds 1. By cycle 8, when the second site opens, all 48 scouts are committed and their dance is 0. Across the 20 primary seeds the decision time is 0, the late site's dance maximum is 0, and its committed count maximum is 0. Decay and recruitment are separate steps. Ending the dance does not free the scout. Myerscough, Proc R Soc B 270:577–582, 2003, DOI 10.1098/rspb.2002.2293, separates dance aging from dance propagation and gives dances an age across trips. Those equations were not copied. The equal-site full model on seed 0 ties at cycle 0 and does not run discovery or recruitment on cycle 1. Decision speed remains unresolved.

## E239 — dual-controller active sensing

**Status.** Executed. Not an accepted controller. E233 is untouched. `parameters_adjusted_after_results` is false. Result SHA-256 `cf8310363b504c10c6c8166317f366b728dd804946bdb66be6ae178bfdf4580a`, 10113 bytes. Three parts stay separate. Part A is the *Eigenmannia* slip identity. Part B is a synthetic observation model. Part C is a *Gnathonemus*-labeled learning curve and does not share state with the fish controller.

**Derivation, fixed before the run.** Sensory slip is `(1 − γ) × amplitude`. The slip controller's equilibrium amplitude is the setpoint divided by `|1 − γ|`. With setpoint 1, the ideals are 0.5, about 1.282, and 2.0 at γ = −1, 0.22, and 0.5. The ideal ratio of the enhanced gain to the attenuated gain is 0.25. Sense gain 0.4 satisfies `0.4 × |1 − γ| < 2` at γ = −1. Task gain is 0.35. Position starts at 1.5 and is restored toward 0. The steady state is the mean of the last 30 of 120 steps. The setpoint is a synthetic unit. Biswas and colleagues, Current Biology 2018, DOI 10.1016/j.cub.2018.11.002, supply the identity and the gain endpoints. Their visual-cue analysis and the CC BY-NC recordings were not used.

**Steady state, primary block.** Held-out amplitudes and slips match these values to three decimals. Held-out position RMS stays in the same bands.

| Mode | Amplitude at γ = −1, 0.22, 0.5 | Slip | Position RMS |
|---|---|---|---|
| Task only | 1.000, 1.000, 1.000 | 2.00, 0.78, 0.50 | 0.022 |
| Sensing only | 0.500, 1.283, 1.998 | 1.00 at each gain | 1.46 to 1.68 |
| Independent | 0.500, 1.282, 2.001 | 1.00 at each gain | 0.021 to 0.024 |
| Interacting | 0.500, 1.282, 2.002 | 0.999, 1.000, 1.001 | 0.453 to 0.455 |
| Fixed amplitude | 1.000, 1.000, 1.000 | 2.00, 0.78, 0.50 | 0.022 to 0.023 |

The interacting controller holds slip and changes amplitude with gain because it was built from that identity. Coupling the active movement into the position measurement raises position error, and that error is similar across gains because slip is regulated. This is not a fit to a published fish RMS ratio.

**Predictive measurement variance.** For a belief `X ~ Normal(μ, P)` and gap `Z = sensor − X`, with noise floor `a = 0.12` and slope `b = 0.85`,

`R = a² + 2ab E|Z| + b² E[Z²]`.

`E[Z²] = P + (sensor − μ)²`. `E|Z|` is the mean absolute value of that normal. The hidden truth is not an argument. The point estimator uses `|sensor − mean|` only. The oracle uses `|sensor − truth|` and is a ceiling, not an estimator the filter may call. The named driver moves the sensor before the observation. Each filter then uses its own belief. Process noise is included once in the gain. Seeds 0–19, streams 239 and 2390, 40 steps.

| Block and driver | Point RMSE, variance ratio, outside 1.96 | Predictive RMSE, ratio, outside | Oracle RMSE, ratio, outside |
|---|---|---|---|
| Primary, point driver | 0.467, 8.398, 0.316 | 0.366, 0.934, 0.051 | 0.402, 1.268, 0.089 |
| Primary, predictive driver | 0.454, 5.191, 0.255 | 0.380, 1.078, 0.073 | 0.464, 1.532, 0.109 |
| Held-out, point driver | 0.438, 7.946, 0.323 | 0.366, 1.008, 0.065 | 0.427, 1.415, 0.108 |
| Held-out, predictive driver | 0.474, 5.725, 0.281 | 0.367, 1.000, 0.068 | 0.443, 1.448, 0.109 |

The hypothesis was calibration, and the predictive ratios sit near 1 on both blocks and both drivers. RMSE is descriptive. The oracle ratios sit between 1.27 and 1.53, so inserting the hidden truth into `R` is not automatically a calibrated filter under this update. These numbers do not retune E233 and do not enter its score.

**Separate learning scenario.** The information proxy is `exp(−(d − 0.8)² / (2 × 0.35²))`, climbed by finite differences from distance 1.6 for 25 updates, with noise 0.15 and bounds 0.2 to 2.5. Primary mean distance 0.860 and noise-free proxy 0.885. Held-out distance 0.910 and proxy 0.912. The proxy at the start is 0.073. Pedraja, Hofmann, Goulet, and Engelmann, Journal of Neuroscience 2020, DOI 10.1523/JNEUROSCI.1024-19.2019, are the biological source for the idea that learning can change the sensing movement. This curve is not that five-fish experiment, and it is not E235.

| Hypothesis | Result |
|---|---|
| H1. Interacting amplitude rises from γ = −1 to 0.22 to 0.5, the endpoint ratio lies in (0.1, 0.5), and the fixed-amplitude ratio stays near 1 | Supported on both blocks. Derived from the slip identity |
| H2. Interacting slip ratio across those gains is below 1.5, and the fixed-amplitude slip ratio is above 3 | Supported. Slip stays near 1 while fixed slip goes from 2.00 to 0.50 |
| H3. At γ = −1, task-only position RMS is below sensing-only | Supported. About 0.022 against more than 1.3 |
| H4. At γ = −1, interacting position RMS exceeds independent position RMS | Supported. About 0.45 against about 0.023 |
| H5. The predictive variance ratio is closer to 1 than the point-estimate ratio, in both driver worlds and both blocks | Supported. The estimator does not see the truth |
| H6. The learned distance has a higher noise-free proxy than the start, on both blocks | Supported as this unimodal scenario |

H1 through H4 show that the written terms do what they were written to do. H5 is the calibration result on a new synthetic task. No hypothesis here accepts an architecture.

**Oracle inspection, after the score.** `experiments/E239/oracle_inspection.json` reproduces the published posterior ratios and does not rewrite them. The published statistic is the mean of posterior squared error divided by posterior variance: 1.268 and 1.532 on the primary drivers, 1.415 and 1.448 on the held-out drivers. The ratio of the two means is higher, 1.679 to 2.162, so that choice of average is not what lifts the oracle above 1. The one-step innovation ratio, squared innovation over predicted variance plus `R`, is 0.791 to 0.911. A separate inspection with the slope set to 0, so every estimator uses `0.12²`, gives a posterior ratio of 0.986 for the point, predictive, and oracle filters. That constant-noise run is not an E239 score. The published elevation shows up when `R` is computed from `|sensor − truth|` and then inserted as if it were an externally known variance. The distance is a function of the hidden state. The update does not use it as a measurement of position. The fish recordings were not used, and this inspection does not turn the controller into a reproduction of the animal.

## E234 — temporal memory and learning

**Status.** Executed. Not an accepted memory design. E226 is untouched. `parameters_adjusted_after_results` is false. Result SHA-256 `5ae50847c2f32e8d0bfce7420bed96a21843db3af1e4bcc874a6cbcc4b98d880`, 8729 bytes.

**Evidence labels.** Implementation verification established for the matched budget. Synthetic mechanism evidence established on the five rules below. Biological correspondence not claimed. Architectural evidence not established.

**Comparison.** One softmax regression starts from zero weights. Alphabet 4, window 4, learning rate 0.5, 400 updates, 200 frozen retention steps, seeds 0–19, streams 234 and 2340. The ordered arm keeps each symbol in its lag. The shuffled arm permutes those positions and then uses the same encoding, the same number of active features, and the same sequences. A duration arm stores symbol counts and is reported beside that contrast. The successor process repeats the previous symbol plus one with probability 0.85 and otherwise draws uniformly. The reachable accuracy is 0.8875 because a uniform draw can still land on the successor.

| Task and block | Ordered late / retention | Shuffled late / retention | Duration late |
|---|---|---|---|
| Successor, primary | 0.861 / 0.859 | 0.306 / 0.352 | 0.277 |
| Successor, held-out | 0.851 / 0.866 | 0.286 / 0.328 | 0.271 |
| Lag-2 label, primary | 0.998 / 0.997 | 0.216 / 0.306 | 0.053 |
| Lag-2 label, held-out | 0.997 / 0.998 | 0.229 / 0.283 | 0.048 |
| Independent label, retention | 0.246 | 0.257 | 0.245 |
| Independent label, held-out retention | 0.237 | 0.261 | 0.247 |

The zero-weight predictor always chooses class 0. On the successor late labels its accuracy is 0.241 and 0.253. The ordered late accuracy is above that by more than 0.10. The lag-2 task trains a fresh weight matrix on the same kind of window. It shows that the ordered representation makes a second label learnable under the same budget. It does not reuse the successor weights. The independent-label gap stays inside 0.08. H1 through H5 hold on both blocks. E226's fidelity result is a different measurement.

## E235 — finding a procedure and constructing one

**Status.** Executed. Not an accepted developmental design. `parameters_adjusted_after_results` is false. Result SHA-256 `8f64e51da3d3ea114bed1a5fbfe10b718c75c506dd129061c25e3eaa5eb71d9c`, 9318 bytes.

**Evidence labels.** Implementation verification established for the initial failure and for the approval split. Synthetic mechanism evidence established for the declared search. Biological correspondence not claimed. Architectural evidence not established.

**Task.** The label is the range of three integers, maximum minus minimum. Training uses three fixed triples plus three seed-drawn triples from 0 to 9. Held-out triples come from 20 to 49. Retention triples come from −30 to −2. Selection sees only the training rows. The default procedure returns the first input. Its training accuracy is 0.075 on the primary block and 0.125 on the held-out block.

| Arm | What it may do | Evaluations | Held-out accuracy | Retention | Selected record |
|---|---|---|---|---|---|
| Find | Check a catalog that already contains `range3` | 3 | 1 | 1 | `found_existing` |
| Construct | Check a declared list of compositions | 10 | 1 | 1 | `constructed`, `max(a,b,c)-min(a,b,c)` |
| No expansion | Keep the default | 0 | 0.006 and 0.013 | 0 | `no_expansion` |
| Product target | Same composition list, no multiplication | 12 | 0 | — | nothing selected |

The evaluation counts are the same on both seed blocks. They follow from the list order written before the run: the catalog answer is third, and the composition answer is tenth. The product target exhausts the budget of 12 and is not reported as a success. A temporary runtime record rejects approval by `e235-search` and accepts approval by `e235-reviewer`. The search does not grant itself a permission, and it does not download a tool. This is evidence that these two origins can be recorded separately inside a closed list. It is not evidence about open-ended research.

## E240 — temporal generalization

**Status.** Executed. Not an accepted memory design. E234 is untouched. `parameters_adjusted_after_results` is false. Result SHA-256 `df75c0e4bb6aaf9d500d5c9a9473b4bfd28ff3435f20585371725faa79eb1e7d`, 23645 bytes.

**Evidence labels.** Implementation verification established for the matched arms. Synthetic mechanism evidence established for the conjunction below. Biological correspondence not claimed. Architectural evidence not established.

**Comparison.** The learner is the same softmax regression from zero weights, with learning rate 0.5 and alphabet 4. The window is 6. Ordered, shuffled, and duration arms share samples, dimension 24, and the update count on each task. Seeds 0–19, streams 240 and 2400. Chain tasks use successor fidelity 0.85. A length-6 walk on a 4-symbol ring can change the count vector, so duration is reported on those tasks and is a pass gate only for context, distractor, and the transfer phase. The learner has no state outside the current window and the weight matrix.

| Task and block | Ordered late / retention | Shuffled late / retention | Duration late |
|---|---|---|---|
| Successor, primary | 0.851 / 0.802 | 0.513 / 0.546 | 0.664 |
| Successor, held-out | 0.819 / 0.799 | 0.481 / 0.518 | 0.648 |
| First symbol in the window, primary | 1.000 / 1.000 | 0.598 / 0.645 | 0.690 |
| First symbol in the window, held-out | 1.000 / 1.000 | 0.626 / 0.647 | 0.716 |
| Early context among five distractors, primary | 1.000 / 1.000 | 0.389 / 0.397 | 0.375 |
| Early context among five distractors, held-out | 1.000 / 1.000 | 0.383 / 0.402 | 0.386 |
| Distractor slots, primary | 1.000 / 1.000 | 0.444 / 0.450 | 0.440 |
| Distractor slots, held-out | 1.000 / 1.000 | 0.433 / 0.435 | 0.423 |
| Rule change to −1, primary | 0.823 / 0.837 | 0.538 / 0.576 | 0.696 |
| Rule change to −1, held-out | 0.821 / 0.812 | 0.508 / 0.542 | 0.647 |
| Transfer onto the context label, primary | 1.000 / 1.000 | 0.389 / 0.398 | 0.379 |
| Transfer onto the context label, held-out | 1.000 / 1.000 | 0.396 / 0.380 | 0.388 |
| Symbol before the window, primary | 0.836 / 0.833 | 0.498 / 0.528 | 0.616 |
| Symbol before the window, held-out | 0.833 / 0.857 | 0.507 / 0.537 | 0.640 |

The ordered arm clears the 0.10 gap against the shuffled arm on every family, on both blocks, and frozen accuracy stays above 0.50. The advantage is largest when one slot matters and the others are noise. On the successor chain the shuffled arm is near 0.5, not near the 0.30 seen with E234's window of 4, and the count arm reaches about 0.65. That is a property of this longer chain, and it was declared before the run. Independent labels stay matched: frozen ordered accuracy is 0.245 and 0.251 against shuffled 0.233 and 0.247. A label drawn independently of the window stays at 0.246 and 0.254. After 400 successor updates, a frozen readout of the context label is 0.223 and 0.235. The same weights then learn that label to 1.000 in 400 further updates. Temporal order helps this learner when the needed symbol is in the window or is tied to it by the chain. It does not carry an arbitrary symbol that has no remaining relationship to the window. The runtime memory implementation was not replaced.

## E241 — capability generalization

**Status.** Executed. Not an accepted developmental design. E235 is untouched. `parameters_adjusted_after_results` is false. Result SHA-256 `c54b339d804a7e235b387a34f964ac34561cd4b49fbfdbf56f0d5a0dacf0b555`, 13022 bytes.

**Evidence labels.** Implementation verification established for the position rule, the initial miss, and the approval split. Synthetic mechanism evidence established for the closed lists below. Biological correspondence not claimed. Architectural evidence not established.

**Comparison.** Each task has a declared list of eight procedures. The list is permuted per seed before search. The budget is 12 for the expansion arm and for the arm that does not search. The no-expansion arm uses 0 evaluations and keeps the procedure that returns the first input. Held-out rows come from 20 to 49. Retention rows come from −40 to −5. Transfer for range and pairwise span uses negated triples. Transfer for the three-way maximum reverses argument order. Selection sees only the training rows.

| Task | Primary held-out / retention / transfer | Primary evaluations, min–max | Held-out evaluations, min–max | Selected record |
|---|---|---|---|---|
| Find range | 1 / 1 / 1 | 3.55, 1–8 | 3.55, 1–8 | `found_existing`, `range3` |
| Construct range | 1 / 1 / 1 | 4.75, 1–8 | 4.60, 1–8 | `constructed`, `max(a,b,c)-min(a,b,c)` |
| Find max | 1 / 1 / 1 | 4.25, 1–8 | 3.60, 1–8 | `found_existing`, `max(a,b,c)` |
| Construct pairwise span | 1 / 1 / 1 | 4.95, 1–8 | 4.85, 2–8 | `constructed`, `max(a,b)-min(a,b)` |
| Product | 0 / 0 / 0 | 8 | 8 | `search_space_insufficient` |

Every successful count equals the 1-based index of the correct candidate after permutation. The first name in the permuted list is not constant across seeds. The means overlap, so they do not say that finding is cheaper than constructing. The product list cannot express `a*b*c`. The search stops at the end of that list, before the budget, and `concept_refuted` stays false. On the primary block the no-expansion held-out accuracy is 0.019, 0.009, 0.362, and 0.003 for the four solvable tasks. The max task is the high one because the first input is sometimes the largest. It stays below 1 on both blocks. A temporary runtime rejects approval by `e241-search` and accepts `e241-reviewer`. This is repeated success inside closed lists. It is not open-ended capability development, and it is not installed in the runtime.

## E236 — Physarum lane table

**Status.** Executed. The graph question is answered in the negative. E229 is untouched. Result SHA-256 `ddb77348370af2b772a1bdbe3fc2b1ad3b71629ae9b63f7f7ba13979cdf6b6f6`, 3620 bytes.

**Evidence labels.** Implementation verification established for the file checks. Synthetic mechanism evidence not claimed. Biological correspondence not established. Architectural evidence not established.

The zip hash matches the acquisition record. The README names solution lanes A7, B8, C1, D3, E4, F6, G5, and H2 for experiment 8_13_110622 and says to treat the other lanes as non-solution lanes. Those eight names are columns. The workbook has 1,978 rows, `Time (in sec)` from 1 to 11863, and every step is 6, matching `TIME_START = 1` and `TIME_STEP = 6` in the extraction script. There are 64 lane columns. The mask script builds radial ROIs. Neither script contains a graph library or an edge list. The word TSP in the mask file is in the docstring. `graph_identified` is false and `route_computed` is false.

The mean of XVk on the named lanes is 0.477 and the mean on the other lanes is 0.119. That contrast is descriptive. The README does not define a higher value as a recovered tour, and the column order in the sentence is not an edge list. One trial. No route was computed.

## E237 — Chara interpretation rules

**Status.** Executed. No event count. Stored voltages were not rewritten. Result SHA-256 `c9a2f26b47fecfddf8f0d376e73be24f702a34f29e7db6d7b37d00130fdce63e`, 3416 bytes.

**Evidence labels.** Implementation verification established for the reading rules. Synthetic mechanism evidence not claimed. Biological correspondence not established. Architectural evidence not established.

The event rule was fixed first: the overview states no threshold, width, or derivative, so `event_count` is null. The extracted overview says the sign is inverted relative to the classical convention and that a KCl offset of about 90 mV is present. The only arithmetic is the published example. A measured +270 mV corresponds to −270 + 90 = −180 mV. That identity was not written back into the files. 160 tables whose header supports `Time ( s )` contribute a rate, and the median of those rates is 100 Hz. 14 tables without that header are listed as unresolved and receive no rate. The zip hash is the same before and after the inspection.

## E242 — time-resolved scout lifecycle

**Status.** Executed. Not an accepted colony model. E238 is untouched. `parameters_adjusted_after_results` is false. Speed stays unresolved. Result SHA-256 `60de814ef565cec73a523bde29da1c85ffe0f8cf2fb973bc8bc003d49d4206fd`, 12359 bytes.

**Evidence labels.** Implementation verification established for the travel delay. Synthetic mechanism evidence established for the three structural separations below. Biological correspondence not claimed. Architectural evidence not established.

**Declared lifecycle.** 48 scouts, 40 cycles, 2 cycles of travel each way, one inspection cycle, quorum 15, and a move only after a unique quorum has held for 3 cycles and only after the later site has been open long enough for a scout who found it at opening to return. Dance starts at `90 * estimate` and falls by 15 per dancing cycle. Those scales are declared, not fit. Ending a dance leaves the scout silent and able to revisit or leave. The comparison arm treats that silence as a permanent commit. Recruitment uses the same 0.15 expression as E238 and was not refit. Stop signals are not implemented. Myerscough, Proc. R. Soc. Lond. B 270:577–582, 2003, is the reason dance aging, cessation, and recruitment stay on different cycles. Her coefficients were not copied. Seeley and colleagues, Science, 2012, PMID 22157081, describe stop signals as a separate mechanism.

| Scenario and arm | First dance | Revisits after silence | Dual-site rate | Mean quorum / move | Late-site visits | Chose the better site |
|---|---|---|---|---|---|---|
| Delayed, time-resolved, primary | 5 | 88.75 | 1.00 | 5.30 / 10.00 | 58.95 | 0.00 |
| Delayed, time-resolved, held-out | 5 | 87.55 | 1.00 | 5.30 / 10.55 | 61.25 | 0.05 |
| Delayed, silence locks the scout, primary | 5 | 0 | 0 | 5.30 / 10.00 | 4.70 | 0.00 |
| Delayed, silence locks the scout, held-out | 5 | 0 | 0 | 5.25 / 10.00 | 4.55 | 0.00 |

Equal sites produce a move on 0.60 and 0.55 of the time-resolved trials and on 0.05 and 0.00 of the lock trials. H1 through H4 hold. Dance does not start before a trip. Silence is not a lock unless the arm says it is. Quorum time and move time are different events. Scouts reach both sites only when they are allowed to leave. The better site does not win. Late-site visits in the time-resolved arm show that the second cavity is reached, and the move still follows the early site. This is not a published time course, and it does not rescue the E238 speed comparison.

## E243 — observation noise without the hidden state

**Status.** Executed. Not an accepted estimator. E233 and E239 are untouched. `parameters_adjusted_after_results` is false. Result SHA-256 `4bb269b642ba59984d4be896d9e84995533d904bf8c89816d38066d556b1de8f`, 8700 bytes.

**Evidence labels.** Implementation verification established for the truth flags and the particle check. Synthetic mechanism evidence established for the two preregistered closeness rules. Biological correspondence not claimed. Architectural evidence not established.

**Comparison.** World noise is `0.12 + 0.85 * |sensor − truth|`. The sensor follows `1.5 * sin(2π step / 17)` and is not moved by a filter. Point, predictive, and particle estimators use an assumed slope and their own belief. The residual estimator uses past innovations and its predicted variance. Fixed noise uses `0.12²`. The oracle uses the truth and is diagnostic only. The mismatched condition keeps the world slope at 0.85 and sets the assumed slope to 0.25. Seeds 0–19, streams 243 and 2430, 40 steps. The nominal Gaussian tail beyond 1.96 standard deviations is 0.05. Coverage is reported and was not a pass gate.

| Condition and block | Point ratio / outside | Predictive ratio / outside | Particle ratio | Residual ratio / outside | Fixed ratio | Oracle ratio |
|---|---|---|---|---|---|---|
| Matched slope, primary | 2.583 / 0.126 | 0.922 / 0.059 | 0.993 | 3.688 / 0.201 | 200.3 | 1.229 |
| Matched slope, held-out | 2.165 / 0.121 | 0.758 / 0.027 | 0.765 | 2.736 / 0.184 | 209.9 | 0.962 |
| Mismatched slope, primary | 7.996 / 0.401 | 5.694 / 0.348 | 5.738 | 3.143 / 0.140 | 179.4 | 0.889 |
| Mismatched slope, held-out | 9.840 / 0.416 | 6.643 / 0.371 | 6.842 | 2.690 / 0.152 | 202.9 | 1.161 |

When the slope matches, the belief expectation is closer to 1 than the point arm and closer than the fixed floor. Particles stay within 0.15 of that expectation. The held-out matched predictive ratio is 0.758, so "closer" is not the same as "calibrated on both blocks." Under the wrong slope, the residual arm is closer to 1 than the arms that trust the assumed slope, and it is still near 3. Fixed noise is far too small once distance-dependent noise is present: outside rates are about 0.73 to 0.77. The oracle remains nearer 1 and is not an estimator the filter is allowed to use. On the matched condition the residual RMSE is worse than the predictive RMSE (0.912 and 0.781 against 0.604 and 0.534). On the mismatched condition that order reverses (0.728 and 0.740 against 0.820 and 0.888). The residual rule degrades less when the slope is wrong. It does not show that a variance estimate fitted to one noise law stays calibrated under another. The fish recordings were not used.

## E244 — provenance with the observations held fixed

**Status.** Executed as RQ-002. Not an accepted rule and not a new loop. `parameters_adjusted_after_results` is false. Result SHA-256 `d718b083e6629ba0a9f0b6cfb374eb9571032f3c1d8be8ca226a7034997aa0d1`, 24492 bytes.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence established for the preregistered Brier and confidence gaps. Biological correspondence not claimed. Architectural evidence not established. `further_investigation_justified_by_preregistered_gaps` is true and is not an install.

**Comparison.** Every arm sees the same observation values. Blind uses the values. Bookkeeping receives extra fields and ignores them. Source keeps the first report from each source. Lineage drops an observation whose parent is set, including parent −1. Dependency drops duplicates, action echoes, and extra members of a correlated group. Full uses that union. A log-likelihood of zero abstains, and an abstention counts as incorrect. Brier uses the probability. Seeds 0–19, streams 244 and 2440.

| Case | Blind Brier / accuracy | Full Brier / accuracy | What changes the score |
|---|---|---|---|
| Independent, primary | 0.098 / 0.737 | 0.098 / 0.737 | Nothing. Every arm matches. |
| Independent, held-out | 0.096 / 0.745 | 0.096 / 0.745 | Nothing. Every arm matches. |
| Duplicate, primary | 0.235 / 0.752 | 0.146 / 0.564 | Source, lineage, dependency, and full. Bookkeeping matches blind. |
| Duplicate, held-out | 0.242 / 0.745 | 0.152 / 0.562 | Same split. |
| Correlated, primary | 0.415 / 0.562 | 0.213 / 0.416 | Dependency and full. Source and lineage match blind. |
| Correlated, held-out | 0.428 / 0.547 | 0.212 / 0.408 | Same split. |
| Action echo, primary | 0.197 / 0.718 | 0.147 / 0.572 | Lineage, dependency, and full. Source matches blind. |
| Action echo, held-out | 0.208 / 0.710 | 0.152 / 0.556 | Same split. |

On copies whose copied value is wrong, blind confidence is 0.972 on 994 primary trials and 0.972 on 1,021 held-out trials. The full record is 0.591 and 0.603. Field counts on an independent trial are 4, 24, 8, 12, 12, and 24 for blind, bookkeeping, source, lineage, dependency, and full. The extra fields are the cost. H1–H6 hold. Accuracy falls where the relationship record abstains. That fall is part of the result.

## E245 — when the late site becomes available

**Status.** Executed. Not an accepted colony model. Stop signals are absent. E238 and E242 are untouched. `parameters_adjusted_after_results` is false. Choice fractions have no minimum. Speed stays unresolved. Result SHA-256 `f22676ef2fa5dc6a2dbffe58ef9982ec984b2f8e6239db8057e8e7551195a318`, 9620 bytes.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence established for the separation of quorum and the move. Biological correspondence not claimed. Architectural evidence not established.

**Placement.** The E242 delayed time-resolved mean quorum is 5.30. The late site therefore opens at cycle 0, at cycle 5, and at cycle 8. A scout who finds it on the open cycle cannot dance until five cycles later, so the first possible late dances are cycles 5, 10, and 13. Qualities stay 0.4 and 0.9. Scout parameters match E242. Seeds 0–19, streams 245 and 2450. Stop events are 0. Quorum and a move are recorded on every trial, and the move is later.

| Schedule | Quorum / move | Quorum before late dance | Quorum matches known / eventual | Move matches known / eventual |
|---|---|---|---|---|
| Before, primary | 7.20 / 12.35 | 0.00 | 0.65 / 0.65 | 0.90 / 0.90 |
| Before, held-out | 7.15 / 13.20 | 0.00 | 0.65 / 0.65 | 0.85 / 0.85 |
| Near, primary | 5.35 / 16.95 | 1.00 | 1.00 / 0.00 | 0.05 / 0.05 |
| Near, held-out | 5.00 / 16.75 | 1.00 | 1.00 / 0.00 | 0.00 / 0.00 |
| After, primary | 5.50 / 16.80 | 1.00 | 1.00 / 0.00 | 0.00 / 0.00 |
| After, held-out | 5.20 / 16.80 | 1.00 | 1.00 / 0.00 | 0.00 / 0.00 |

On the after schedule, quorum also precedes the late opening on every trial. On near and after, the site known at quorum is the early site, and the move follows that information. The later move time does not mean the decision stayed open until the better site could be danced. On the before schedule both sites can dance from cycle 5, and the move matches the eventual site on 0.90 and 0.85 of trials with no stop signal. E242 opened the late site at cycle 3, so its first dance was cycle 8, while quorum was about 5.3. The chose-best rates of 0.00 and 0.05 stay as recorded there.

## E246 — estimating the noise slope from innovations

**Status.** Executed. Not an accepted estimator. E233, E239, and E243 are untouched. `parameters_adjusted_after_results` is false. Result SHA-256 `57db393addd180b88a2ec5861aed245f59ab1d787af13384c2c967f1a5017f49`, 14596 bytes.

**Evidence labels.** Implementation verification not established, because the particle gap failed. Synthetic mechanism evidence established for the Kalman slope comparisons. Biological correspondence not claimed. Architectural evidence not established.

**Comparison.** The sensor is the open-loop sinusoid. The grid is 0.00, 0.25, 0.50, 0.75, 1.00, 1.25, 1.50, and 1.75. It excludes the world slopes 0.85 and 1.40. Every slope is scored on the same calibration trajectories, stream 2461. The chosen slopes are 0.75 and 1.50. Evaluation streams are 246 and 2460. Normalized innovation squared uses the observation and the filter mean. The oracle receives the truth and the true slope and is diagnostic only. The particle arm uses 32 particles and 1,280 updates. The Kalman arms use 40. The required particle gap is 0.25 and was not widened.

| World and block | Point 0.25 | Fixed 0.85 | Estimated Kalman | Particles | Oracle |
|---|---|---|---|---|---|
| 0.85, primary | 14.976 | 1.130 | 1.338 | 1.544 | 1.179 |
| 0.85, held-out | 8.900 | 0.843 | 0.997 | 7.933 | 0.902 |
| 1.40, primary | 26.246 | 1.994 | 0.932 | 4.408 | 1.185 |
| 1.40, held-out | 28.815 | 1.836 | 0.904 | 5.975 | 1.178 |

The noise floor is 215.7, 147.5, 584.6, and 506.6 on those four cells. H2 and H3 hold: the estimated Kalman arm is closer to 1 than the point arm and the floor on both worlds, and under mismatch it is also closer than the fixed slopes 0.25 and 0.85. When the world slope is 0.85, the fixed slope 0.85 is as close or closer than the grid estimate. H4 fails. The primary specified gap is 0.206 and would have passed alone. The held-out specified ratio is 7.933 against 0.997, and the mismatched particle ratios are 4.408 and 5.975 against 0.932 and 0.904. The particle arm is not called calibrated. The fish recordings were not used.

## E247 — order, counts, transitions, and shuffled windows

**Status.** Executed. Not an accepted memory. E240 is untouched. `parameters_adjusted_after_results` is false. Result SHA-256 `82636cb6c5df20e00eb4db17fc3526fc7a9705ec68dc40904f446902362c5de5`, 12096 bytes.

**Evidence labels.** Synthetic mechanism evidence established for the base order, length, and transfer checks. H4, the boundary report, is false and does not remove that label. Biological correspondence not claimed. Architectural evidence not established. This does not select a temporal-memory architecture.

**Comparison.** Four arms share weight shape, windows, labels, and update count. Features are ordered one-hot slots, symbol counts, adjacent-pair counts, or a shuffled window passed through the ordered features. Alphabet 4. Streams 247 and 2470.

| Condition | Ordered late, primary / held-out | Shuffled late, primary / held-out |
|---|---|---|
| Successor, fidelity 0.85, walk 24 | 0.833 / 0.834 | 0.426 / 0.481 |
| Fidelity 1 | 1.000 / 1.000 | 0.905 / 0.888 |
| Fidelity 0.55 | 0.496 / 0.547 | 0.308 / 0.305 |
| Next symbol is 0 with probability 0.70 | 0.601 / 0.636 | 0.623 / 0.634 |
| Walk 12 | 0.824 / 0.795 | 0.441 / 0.436 |
| Walk 48 | 0.838 / 0.810 | 0.429 / 0.454 |

Symbol counts and transitions sit between order and shuffle on the base task: primary late 0.524 and 0.599. At fidelity 1 they also reach 1.000, so order is not the only sufficient representation there. The biased row is the failed boundary. The gap is −0.021 on the primary block and +0.002 on the held-out block, both short of the 0.05 margin. Windows of 2, 4, and 8 all score 1.0 when the label is the last symbol. A lag-5 label scores about 0.24 to 0.26 in windows of 2 and 4, and 1.0 in a window of 8. After successor training, the same rule scores 0.843 and 0.824. The inverse rule scores 0.056 and 0.090. The margins were not changed after these numbers.

## E248 — primitives, composition, and a separate reviewer

**Status.** Executed. Not open-ended capability and not an accepted rule. E241 is untouched. `parameters_adjusted_after_results` is false. Result SHA-256 `198d71ab1c135162fc2fc9369cf590d6566633ae22f0f98785898aea7e638549`, 18020 bytes.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence established. Biological correspondence not claimed. Architectural evidence not established. `search_sets_approved` is false. The searcher cannot approve its own candidate.

**Comparison.** The generator contains 342 programs: conditionals, pair operations, and one level of nesting. The shared budget is 64. The catalog of 8 contains add, max, min, subtract, first, second, zero, and a sum of three. It does not contain absolute value, product, range, or modulo. Retrieval, construction, and no expansion see the same tasks. Seeds 0–19, streams 248 and 2480.

| Task | Retrieval | Construction | In the language | Concept refuted |
|---|---|---|---|---|
| Add | Selected, mean 4.35 and 5.10 evaluations, held-out 1 | Selected at index 13, held-out 1 | Yes | False |
| Max | Selected, mean 4.05 and 4.75, held-out 1 | Selected at index 31, held-out 1 | Yes | False |
| Absolute value | Not in the catalog, 8 evaluations, held-out 0 | Selected at index 1, held-out 1 | Yes | False |
| Product of three | Not in the catalog | Budget exhausted at 64, held-out 0 | Yes | False |
| Range of three | Not in the catalog | Budget exhausted, held-out about 0.01 | No | False |
| Modulo | Not in the catalog | Budget exhausted, held-out 0 | No | False |

The no-expansion arm evaluates 0 candidates. Its held-out score is 0 on add, absolute value, product, and modulo, about 0.55 on max, and about 0.01 on range. Returning the first argument equals the max on many draws. The evaluation counts are catalog indexes or generator indexes. They are not a law about the cost of discovery. Product is expressible and was not reached. Range and modulo are outside this generator. Neither miss refutes the idea of acquiring a procedure.

## E249 — Physarum geometry and the lane time series

**Status.** Executed source audit. Not a route. E229 and E236 are untouched. Result SHA-256 `4c82a0898698611a944627402e2372ce9bf8632ce39aa91ee03b424b256a92f5`, 4381 bytes. Zip SHA-256 `8476b128a36a88335bf9fbc4c3474d125c79a8c17706d58db5dbd4860ff4eb83`.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence not applicable. Biological correspondence not established. Architectural evidence not established. `graph_identified` is false. `route_computed` is false. `angular_step_used_as_edge` is false.

**What the source supports.** 64 lanes, image 640 by 480, circle radius 154, lane length 90. The angle is `lane_index * (360 / 64) - 90`. The mask and lane scripts contain that angle and do not contain an edge list, an adjacency list, or a networkx graph. The workbook has 1,978 rows, time 1.0 through 11863.0 in steps of 6, and 64 lane columns. Mean lag-1 autocorrelation is 0.966, median 0.978, minimum 0.838, maximum 0.998. That is persistence of the lane signals. Three media files, two movies and one bitmap, were not decoded. Frames decoded is 0. They were not turned into a graph.

## E250 — Chara metadata before any event rule

**Status.** Executed source audit. Event count remains null. Stored files were not rewritten. E237 is untouched. Result SHA-256 `6d059afc9837a1afd79025cb8776f3e738e17d552b47f86087a1df315fcf7785`, 74989 bytes. Zip SHA-256 `935b7d07ef4b19b9e3386b95e96d08c90557e4a07d0b7a736af7d5ea3396f1db`.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence not applicable. Biological correspondence not established. Architectural evidence not established.

**Per-trace record.** 174 traces. 160 state a time unit in seconds. 14 have no time unit and no sample rate: `cell_10_exp_1/2/3_r1_4.txt`, `cell_8_exp_1` through `cell_8_exp_4` at `r1` and `r4`, and `cell_9_exp_1/2/3_r1_4.txt`. Missing-field counts are time unit 14, value unit 14, offset 174, and measurement convention 174. No trace header states an offset or a classical convention. The overview example still maps a measured +270 mV to −180 mV, and that identity was not applied. Unknown units stayed unknown. No event count was produced.

## E251 — stop signals on the frozen schedules

**Status.** Executed after E245. Not installed. E238, E242, and E245 are untouched. `parameters_adjusted_after_results` is false. Eventual-site match has no minimum. Speed stays unresolved. Result SHA-256 `395af8027bdc34d165122aaa3979f703e7d5fe99520c14cac6c8eeac94ed5f26`, 23981 bytes.

**Evidence labels.** Implementation verification established for the four structural checks. Synthetic mechanism evidence not applicable, because no choice-quality minimum was declared. Biological correspondence not claimed. Architectural evidence not established.

**Arms.** None draws no stop-signal numbers. Indiscriminate may stop a dancer of either site. Targeted skips dancers of the sender's own site. The attempt rate is 0.30, the value declared for E238, and it was not fit on E245. Seeley et al., Science, 2012, PMID 22157081, is the reference for that targeting distinction. The paper's measured rates were not copied. Dance decay remains separate from commitment. Opens stay at 0, 5, and 8. Seeds 0–19, streams 251 and 2510. H1–H4 hold.

| Arm and schedule | Same-site / cross-site stops, primary | Move fraction, primary / held-out | Move matches eventual, primary / held-out | Quorum before late dance |
|---|---|---|---|---|
| None, before | 0 / 0 | 1.00 / 1.00 | 0.90 / 0.80 | 0.00 |
| None, near | 0 / 0 | 1.00 / 1.00 | 0.00 / 0.00 | 1.00 |
| None, after | 0 / 0 | 1.00 / 1.00 | 0.00 / 0.00 | 1.00 |
| Indiscriminate, before | 2088 / 1580 | 0.55 / 0.60 | 0.82 / 0.83 | 0.00 |
| Indiscriminate, near | 2451 / 1055 | 0.60 / 0.70 | 0.00 / 0.00 | 1.00 |
| Indiscriminate, after | 2399 / 1074 | 0.65 / 0.90 | 0.00 / 0.00 | 1.00 |
| Targeted, before | 0 / 2337 | 0.95 / 1.00 | 0.63 / 0.75 | 0.00 |
| Targeted, near | 0 / 916 | 1.00 / 1.00 | 0.00 / 0.00 | 1.00 |
| Targeted, after | 0 / 819 | 1.00 / 1.00 | 0.00 / 0.00 | 1.00 |

Held-out stop counts are 2084/1563, 2474/1059, and 2514/941 for indiscriminate, and 0/2326, 0/964, and 0/876 for targeted. On near and after, every arm reaches quorum before the late site can dance, and the move matches the eventual site at 0. Primary none near, primary none after, and primary targeted after each have one move that matches the site known at the move and does not match the eventual site. Adding stop signals did not give the late site a chance to enter a decision that had already reached quorum on the early site. On the before schedule, where both sites can be danced from cycle 5, the none arm matches the eventual site on 0.90 and 0.80 of moves. Targeted matches it on 0.63 and 0.75. Indiscriminate matches it on 0.82 and 0.83 of the trials that record a move, and many before trials record none. Those fractions are descriptive.

## E252 — provenance under missing and misleading records

**Status.** Follow-up of E244 and of RQ-002. Not installed. `adds_a_loop` is false. `replaces_e244_scores` is false. The decision costs were declared before the run and were not searched afterward: a correct commit pays 1, a false commit costs 1, and an abstention costs 0.25. Result SHA-256 `d73057e1de4064ce75edab7d4bd432fd49b8c6fad79a7a064a33f743a903a183`, 114170 bytes.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence established for the intact-record hierarchy and for the loss of that gain when dependency marks are erased or every row is relabeled independent. Biological correspondence not claimed. Architectural evidence not established. `further_investigation_justified_by_preregistered_gaps` is true and is not an install.

**Comparison.** Each trial draws one latent and one value list. Five provenance records are attached to those same values. Arms are blind, source, dependency, and full. Regimes are complete, missing, misleading independent, misleading merged, and incorrect parent. Missing clears parent, dependency, and group and leaves the source id. Misleading independent gives every row its own source and calls it independent. Misleading merged assigns every row to one correlated group and leaves the source ids. Incorrect parent marks every row as action-influenced. Strict accuracy counts an abstention as incorrect. Selective risk is the error rate among committed decisions and is null when nothing is committed. Coverage is the fraction of commits. Seeds 0–19, 200 trials per seed, streams 252 and 2520. H1–H3 hold.

On a complete record, dependency and full match each other. Source matches blind on independent observations, correlated errors, and action echoes. Numbers are primary / held-out.

| Case | Blind Brier / strict accuracy / coverage / selective risk / utility | Dependency and full |
|---|---|---|
| Independent | 0.100 / 0.736 / 0.788 / 0.067 / 0.631 and 0.094 / 0.759 / 0.810 / 0.063 / 0.661 | Same numbers in every arm |
| Duplicate | 0.243 / 0.743 / 1.000 / 0.257 / 0.486 and 0.237 / 0.750 / 1.000 / 0.250 / 0.500 | 0.153 / 0.555 / 0.620 / 0.105 / 0.395 and 0.152 / 0.564 / 0.629 / 0.105 / 0.405 |
| Correlated | 0.426 / 0.549 / 1.000 / 0.451 / 0.098 and 0.442 / 0.532 / 1.000 / 0.468 / 0.064 | 0.214 / 0.410 / 0.521 / 0.214 / 0.178 and 0.219 / 0.394 / 0.507 / 0.223 / 0.157 |
| Action echo | 0.203 / 0.713 / 0.928 / 0.231 / 0.481 and 0.206 / 0.706 / 0.921 / 0.234 / 0.471 | 0.153 / 0.564 / 0.632 / 0.108 / 0.404 and 0.153 / 0.560 / 0.626 / 0.106 / 0.400 |

Log loss and calibration move with Brier. On complete duplicates, log loss falls from 1.005/0.985 to 0.472/0.468 and the calibration error from 0.241/0.234 to 0.010/0.003. On complete correlated errors, log loss falls from 1.752/1.811 to 0.632/0.644 and the calibration error from 0.432/0.448 to 0.068/0.067. On complete action echoes, log loss falls from 0.689/0.696 to 0.472/0.471 and the calibration error from 0.167/0.169 to 0.007/0.005. The false-commit rate falls from 0.257/0.250, 0.451/0.468, and 0.214/0.215 to 0.065/0.066, 0.112/0.113, and 0.069/0.067.

Under the declared abstention cost, utility does not follow Brier. Duplicate utility falls from 0.486/0.500 to 0.395/0.405. Action utility falls from 0.481/0.471 to 0.404/0.400. Correlated utility rises from 0.098/0.064 to 0.178/0.157. Strict accuracy falls on all three because coverage falls. Independent observations are unchanged. Mean fields read on an independent trial are 4, 8, 12, and 24 for blind, source, dependency, and full. Likelihood terms stay at 4. On duplicates the likelihood terms fall from 5 to 2 when the repeated source is collapsed. Field count is the cost.

When dependency marks are removed and source ids remain, dependency matches blind on duplicates (Brier 0.243/0.237) while source and full still collapse the copies (Brier 0.153/0.152). When every row is relabeled as its own independent source, source, dependency, and full match blind on every case. The Brier gain disappears.

A false shared group is stored as a boundary and was not required to win. On independent observations, dependency Brier rises from 0.100/0.094 to 0.194/0.186 and utility falls from 0.631/0.661 to 0.475/0.507. On duplicates, source still reaches 0.153/0.152 while dependency reaches 0.189/0.189. On correlated errors, dependency Brier falls to 0.188/0.188 and utility rises to 0.498/0.496, with coverage 1. On action echoes, dependency Brier is 0.186/0.191 and utility is 0.506/0.487. A false action label makes dependency and full abstain on every case: Brier 0.250, strict accuracy 0, coverage 0, selective risk null, false-commit rate 0, utility −0.250, and log loss 0.693. Source still collapses duplicates, because the source ids were left in place.

Dependency information remains useful while the record distinguishes the relationships. A wiped dependency mark, or a label that calls every row independent, removes the dependency gain. A false shared group makes independent observations worse. A false action label makes the dependency and full decisions abstain. The coordinator is not installed.

## E253 — equal sites, unequal sites, and a late better site

**Status.** Follow-up of E245 and E251. Not installed. E238, E245, and E251 bytes are unchanged. Inhibition parameters were not retuned. The attempt rate stays 0.30. `better_site_is_not_a_pass_rule` is true. `conditions_are_not_combined_into_one_score` is true. Speed stays unresolved. Result SHA-256 `672f2edebb5f7be3c204fce65dbc46441a0f9303e529bdb666aebd74ba20c5d4`, 17863 bytes.

**Evidence labels.** Implementation verification established for the three structural checks. Synthetic mechanism evidence not applicable. Biological correspondence not claimed. Architectural evidence not established.

**Conditions.** Equal sites are 0.7 and 0.7 and open together. Unequal sites are 0.4 and 0.9 and open together. The late condition keeps those qualities and opens the better site at cycle 8, so its first dance can occur at cycle 13. Arms are none, indiscriminate, and targeted. Seeds 0–19, one trial per seed, streams 253 and 2530. Seeley et al. 2012, PMID 22157081, remains the cross-inhibition reference. Its rates were not copied. Myerscough 2003 remains the reference for separating dance cessation from leaving a site. Her coefficients were not copied. H1–H3 hold. Table pairs are primary / held-out. Accuracy among moving trials is null when no trial moves. Means are taken over the trials that reached that event. On equal sites, accuracy among moves is 1.00 in every arm because both qualities are maximal. The deadlock picture is the move rate and the split between site 0 and site 1.

| Condition and arm | Move fraction | Accuracy given move | Selected quality | Quorum time / move time | Quorum before late dance |
|---|---|---|---|---|---|
| Equal, none | 0.50 / 0.65 | 1.00 / 1.00 | 0.70 / 0.70 | 11.45 / 24.20 and 9.45 / 28.92 | 0.00 |
| Equal, indiscriminate | 0.10 / 0.10 | 1.00 / 1.00 | 0.70 / 0.70 | 8.06 / 23.50 and 13.33 / 8.00 | 0.00 |
| Equal, targeted | 1.00 / 1.00 | 1.00 / 1.00 | 0.70 / 0.70 | 7.75 / 14.70 and 8.45 / 16.10 | 0.00 |
| Unequal, none | 1.00 / 1.00 | 0.95 / 0.90 | 0.875 / 0.850 | 7.00 / 12.95 and 7.35 / 11.60 | 0.00 |
| Unequal, indiscriminate | 0.30 / 0.55 | 1.00 / 0.909 | 0.900 / 0.855 | 11.30 / 26.83 and 9.89 / 20.82 | 0.00 |
| Unequal, targeted | 0.90 / 0.95 | 0.833 / 0.895 | 0.817 / 0.847 | 8.00 / 16.44 and 8.75 / 14.16 | 0.00 |
| Late better, none | 1.00 / 1.00 | 0.00 / 0.00 | 0.40 / 0.40 | 5.20 / 16.80 and 5.40 / 16.65 | 1.00 |
| Late better, indiscriminate | 0.85 / 0.55 | 0.00 / 0.00 | 0.40 / 0.40 | 5.15 / 16.35 and 5.20 / 16.45 | 1.00 |
| Late better, targeted | 1.00 / 1.00 | 0.00 / 0.00 | 0.40 / 0.40 | 5.25 / 16.80 and 5.15 / 16.85 | 1.00 |

On equal sites the none arm moves on 0.50/0.65 of trials and splits those moves 0.60/0.40 and 0.31/0.69. Targeted moves on every trial and splits them 0.60/0.40 on both blocks. Indiscriminate moves on 0.10 of trials, reaches quorum on 0.85/0.90, and splits the two moving trials evenly. Same-site stops are 0 in the targeted arm and positive in the indiscriminate arm. On unequal sites that open together, the none arm moves on every trial and matches the better site on 0.95/0.90 of those moves. Targeted moves on 0.90/0.95 of trials and matches the better site on 0.833/0.895 of the moves. Indiscriminate matches the better site on 1.00/0.909 of the trials that move, and a move is recorded on 0.30/0.55 of trials. The held-out indiscriminate arm also misses quorum on 0.10 of unequal trials. On the late condition every arm reaches quorum before the late site can dance, selects quality 0.40, and records accuracy 0 among the trials that move. Quorum sits near cycle 5. The move sits near cycle 17. The time of the move is later than the time of the quorum. Stop signals in this run do not move that quorum onto the later site. These cells are descriptive. They do not treat targeted cross-inhibition as a failed principle, and they do not combine the three conditions into one success score.

## E254 — particle-count check after the implementation audit

**Status.** Follow-up of the E246 particle arm. The E246 slope estimate stays as recorded: 0.75 when the world slope is 0.85, and 1.5 when the world slope is 1.40. Those slopes were not selected again. E233, E239, E243, and E246 bytes are unchanged. Result SHA-256 `233cfeec42e4853e3b2979e089a79bdcabb2a185c56464e812d1ea425a15b020`, 16912 bytes.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence not applicable. Biological correspondence not claimed. Architectural evidence not established. `within_gap_is_a_pass_rule` is false.

**Audit, recorded before the count sweep.** The E246 update redraws particles each step from a normal distribution centered on the prior mean, with width equal to the prior predictive standard deviation. It weights them by a state-dependent Gaussian log likelihood, subtracts the maximum log weight, and normalizes. The 2π term is omitted and cancels. There is no effective-sample-size check and no resampling in E246. The particle cloud is discarded. Posterior variance is the weighted second moment, floored at 1e-8. The proposal is that prior predictive normal. A collapsed arm in this run uses the same likelihood. A carried arm keeps the particles, adds process noise, uses the same likelihood, and applies a systematic resample on every step. Variance is scored before that resample. Neither arm receives the hidden truth. Counts are 32, 128, and 512 on shared trajectories. Seeds 0–19, streams 254 and 2540. Resource updates are 40 times the particle count: 1,280, 5,120, and 20,480. H1 holds.

Each ratio below is primary / held-out. The stored mark is whether the variance ratio sits inside 0.25 of 1. Meeting the mark does not repair E246 H4, which compared the 32-particle arm with the same-slope Kalman arm. Missing the mark does not discard particle filtering.

| World and algorithm | 32 particles | 128 particles | 512 particles |
|---|---|---|---|
| Specified 0.85, collapsed | 1.979 / 8.553 | 1.212 / 1.085 | 1.012 / 0.996 |
| Specified 0.85, carried | 1.272 / 1.421 | 1.076 / 1.037 | 1.007 / 1.010 |
| Mismatched 1.40, collapsed | 1.490 / 1.759 | 1.236 / 1.142 | 1.135 / 1.032 |
| Mismatched 1.40, carried | 6.578 / 1.224 | 1.112 / 1.128 | 1.028 / 0.998 |

At 32 particles the mark is outside 0.25 of 1 on seven of the eight cells. The held-out collapsed ratio on the specified world is 8.553. At 128 and at 512, every tested cell is inside the mark. The mean effective-sample-size fraction stays between 0.678 and 0.762. The largest normalized weight falls from about 0.07–0.10 at 32 particles to about 0.006–0.009 at 512. Carrying the particles is not uniformly better at the small count: on the primary mismatched world the carried ratio is 6.578 and the collapsed ratio is 1.490. At 512 both arms sit near 1. That is a count finding about this implementation. It does not install a filter, and it leaves the E246 slope estimate as a separate result.

## E255 — a training-label baseline across declared class priors

**Status.** Follow-up of E247. E240, E247, and E248 are unchanged. The majority baseline is fit on training labels only. The margin is 0.08, the same margin E247 used for order against a shuffled window, and it was not refit. `forced_zero_is_a_pass_rule` is false. Result SHA-256 `59e212267789de2c412932b3072f6fe7b13ec4762a1d40261457a0731ada4d56`, 28662 bytes.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence established for the unforced successor only. Biological correspondence not claimed. Architectural evidence not established.

**Comparison.** The ordered and shuffled arms are the E247 successor learner, with fidelity 0.85, window 6, and walk 24. The majority arm predicts the most frequent training symbol on every retention row and uses the training frequencies as its probabilities. It takes no gradient steps. Retention is 80 rows. Scores below are retention scores, primary / held-out. The realized rate of label 0 is stored beside the declared force. H1 and H2 hold. H2 requires ordered accuracy to beat the majority baseline by at least 0.08 on the unforced task, on both blocks. The forced rows are a boundary.

| Condition | Realized P(label 0) | Order accuracy / balanced | Shuffled accuracy | Majority accuracy / balanced |
|---|---|---|---|---|
| Unforced | 0.258 / 0.254 | 0.854 / 0.860 and 0.811 / 0.808 | 0.436 / 0.462 | 0.274 / 0.250 and 0.243 / 0.250 |
| Force 0.25 | 0.365 / 0.381 | 0.574 / 0.570 and 0.611 / 0.618 | 0.358 / 0.319 | 0.365 / 0.250 and 0.381 / 0.250 |
| Force 0.40 | 0.482 / 0.461 | 0.501 / 0.474 and 0.524 / 0.520 | 0.374 / 0.347 | 0.482 / 0.250 and 0.461 / 0.250 |
| Force 0.55 | 0.563 / 0.585 | 0.508 / 0.421 and 0.527 / 0.407 | 0.455 / 0.443 | 0.563 / 0.250 and 0.585 / 0.250 |
| Force 0.70 | 0.721 / 0.719 | 0.626 / 0.334 and 0.628 / 0.339 | 0.615 / 0.601 | 0.721 / 0.254 and 0.719 / 0.263 |
| Force 0.85 | 0.853 / 0.845 | 0.760 / 0.329 and 0.777 / 0.299 | 0.766 / 0.790 | 0.853 / 0.333 and 0.845 / 0.300 |

On the unforced task the ordered arm beats the training-majority baseline by well more than 0.08. Its Brier score is 0.242/0.315 against the majority baseline's 0.754/0.755. At force 0.25 the ordered arm also clears that margin, and that comparison is stored and is not a pass rule. From force 0.40 upward the margin fails. From force 0.55 upward raw accuracy sits below the majority baseline. At force 0.70 the realized label-zero rate is 0.721/0.719. Ordered accuracy is 0.626/0.628 and shuffled accuracy is 0.615/0.601, both below the majority baseline at 0.721/0.719. Majority Brier is 0.440/0.442 against ordered Brier 0.610/0.603, and majority log loss is 0.822/0.831 against 1.303/1.234. Balanced accuracy still favors the ordered arm on that row, 0.334/0.339 against 0.254/0.263, because the majority arm recalls symbol 0 and none of the others, while the ordered arm still recalls some of the rarer symbols. At force 0.85 the shuffled arm is close to the ordered arm, and both sit below the majority baseline on raw accuracy. The inverse-rule result in E247 stands: the same rule scored about 0.84/0.82 and the inverse rule about 0.06/0.09. That is a gap in relational transfer. Temporal order remains useful on the unforced successor. It is not a replacement for the class prior once that prior becomes strong.

## E256 — residual persistence and the Chara convention audit

**Status.** Follow-up of E249 and E250. No route. No invented edges. The conversion was not applied to stored traces. The event count remains null. The Physarum zip, the Chara zip, the overview sample, the signal report, and the E249 and E250 result bytes are unchanged. Result SHA-256 `0465fd641e2b78d4641b20466b2586e0759f04b962591d1f72791c70cfe91ef1`, 5290 bytes.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence not applicable. Biological correspondence not established. Architectural evidence not established. `graph_identified` is false. `route_computed` is false. `angular_step_used_as_edge` is false.

**Physarum.** All 64 lanes have a defined lag-1 autocorrelation in each summary. Pearson correlation already removes the lane mean. Mean, median, minimum, and maximum:

| Summary | Mean | Median | Minimum | Maximum |
|---|---|---|---|---|
| Raw lag-1 | 0.966 | 0.978 | 0.838 | 0.998 |
| After a linear detrend | 0.955 | 0.966 | 0.808 | 0.993 |
| After the cross-lane mean | 0.949 | 0.966 | 0.700 | 0.998 |
| After both | 0.871 | 0.919 | 0.200 | 0.994 |

A linear trend and a shared time signal leave most of the mean autocorrelation in place. Removing both lowers the mean from 0.966 to 0.871 and lowers the minimum from 0.838 to 0.200. The median after both is 0.919. That is descriptive persistence. It is not connectivity, and no route was computed. The media files remain undecoded.

**Chara.** The overview sample still states a sign inversion, a KCl offset, and the published example that maps a measured +270 mV to −180 mV. `classical_membrane_mV(270)` returns −180 and was not applied to stored files. Trace text was searched for offset, kcl, classical, and convention. Bare "mv" was excluded because it is a substring of unrelated words. No trace contained those tokens. Offset and measurement convention stay missing. The event count stays null.

## E257 — provenance integrity is not provenance truth

**Status.** One run. Not accepted. Not installed. No coordinator and no new decision arm. E226 through E256 were snapshotted and left unchanged. Result SHA-256 `5a97ee04922db83aec93d3773fb2383ea466a8651774d0063bf6ae4986a513ca`, 41793 bytes. A second `integrity-round` refuses.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence established. Biological correspondence not claimed. Architectural evidence not established. H1, H2, and H3 hold on both blocks.

**Question.** The detector asks whether the signed provenance account is intact, who signed it, whether its fields contradict one another, and whether an attestation id sits outside the row sources. It does not ask whether the account is true. The digest covers the signer, the attestation, and the provenance fields. It does not cover observation values. The injected class is not an input. Scores below are primary / held-out.

**Design.** Twenty seeds and 40 trials on 13 classes. Streams 257 and 2570. 10,400 trials in each block, 800 per class. Label priority is altered, unauthenticated, contradictory, missing, unsupported, unverified, then supported.

**False accusations.** On valid records, on a one-row record at time 99, and on an intact record with no attestation, the altered rate is 0 and the contradictory rate is 0. The unusual record is supported. Its account-match rate is 0 because the stored record is that one row, not the four-row generator list. The record with no attestation is unverified. Missing, unsupported, and contradictory are three labels, and none of those trials is altered.

**Visible-label detection.** Sensitivity and specificity against the expected visible label are 1 for every label. False positives are 0. Positive counts per block are altered 1600, unauthenticated 800, contradictory 800, missing 800, unsupported 800, unverified 2400, and supported 3200. That is agreement with the visible record. The false history that carries one reused attestation is one of the supported positives. The detector is not required to catch it, and it does not.

**Where the check stops.** A duplicate history rewritten as unique independent rows, with no attestation, is unverified on every trial. It is never altered and never supported. The account matches the generator on 0 trials. The observation values still match. The same rewrite plus one attestation id on every trial is supported on every trial. The scorer records that this attestation is not an independent measurement. The share of trials labeled unverified is 0.2308, which is 2400 of 10400. Three of the thirteen classes are unverified and the classes are equal in size. That share is the class mix.

**Values.** Changing an observation value leaves the label supported. The provenance account still matches the generator, and the values match on no trial. Mean mismatch against the latent bit is 0.3638 / 0.3772 on those trials, and 0.2494 / 0.2575 on intact supported records. Across all 3200 trials labeled supported, mean mismatch is 0.2800 / 0.2823. A supported label does not track the latent bit.

**Decision context, not a pass rule.** The existing blind and dependency rules are applied to the fabricated duplicate histories. Relabeling the copies as independent makes dependency match blind: 5 rows accepted instead of 2. Primary Brier moves from 0.1519 on the original duplicate record to 0.2299, and utility under the frozen costs moves from 0.4072 to 0.5150. Held-out Brier moves from 0.1428 to 0.2201, and utility from 0.4356 to 0.5350. With the reused attestation the primary split is Brier 0.1460 versus 0.2305 and utility 0.4163 versus 0.5125. Held-out it is Brier 0.1529 versus 0.2117 and utility 0.4128 versus 0.5550. The false account removes the duplicate collapse. Brier gets worse and utility rises. That split is already in E252. It is not a reason to prefer the false account.

**Cost.** Mean canonical account length is 388.9975 / 389.0035 bytes. Mean provenance fields read are 18.6923. Values read are 0. CPU time was not measured. The field count is the class mix: ten four-row classes, one one-row class, and two five-row classes.

## E258 — a training-only mixture of class prior and temporal order

**Status.** One run. Not accepted. Not installed. No runtime combiner and no new loop. E226 through E257 were snapshotted and left unchanged. Result SHA-256 `0c45311d4db378f339b7df63744555f58b2a4955b5e17f3af1564dd44dc15b90`, 73575 bytes. A second `combination-round` refuses. `replaces_e247_scores`, `replaces_e255_scores`, and `replaces_e257_scores` are false. The stored E257 hash matches the E257 pin.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence established for one check: on the matched unforced cell, ordered retention accuracy exceeds the shuffled window by the frozen margin of 0.08. The gaps at the reported precision are 0.4019 and 0.4000. That margin does not apply to the mixture. Biological correspondence not claimed. Architectural evidence not established. H1 and H2 hold. `a_score_against_a_label_is_not_the_property` is true. A perfect score against a label is agreement with that label.

**Comparison.** Four arms share each draw. The prior uses training-fit label frequencies and takes no gradient steps. The temporal arm is the ordered successor model, fit for 160 steps. The shuffled arm destroys window order and is also fit for 160 steps. The mixture is `(1 - w) * temporal + w * prior`. The weight minimizes multiclass Brier on 40 calibration rows from the same training distribution, on the grid 0, 0.25, 0.5, 0.75, 1. Ties keep the smaller weight. Evaluation rows are drawn after that choice. `evaluation_labels_used_for_weight` is false. `heldout_sets_parameters` is false. `parameters_adjusted_after_results` is false. Fidelity is 0.85. Window is 6. Feature dimension is 32. Retention is 80 rows. Seeds 0–19. Streams 258 and 2580. Comparisons are stored with `pass_rule` false. `accuracy_exceeds_both` is false on every condition in both blocks.

**Conditions.** Matched unforced, and matched zero rates 0.25, 0.40, 0.55, 0.70, and 0.85, keep the successor step at +1. The prior shift trains at zero-rate 0 and evaluates at 0.70, or trains at 0.70 and evaluates at 0, with the step held at +1. The temporal shift trains at step +1 and evaluates at step −1, with both zero rates at 0. The mixture is not required to win every row. Scores below are primary / held-out. Each accuracy cell is accuracy, then balanced accuracy. Each probability cell is Brier, then calibration ECE. Per-class recall and log loss are stored in the result and are not collapsed into these cells.

| Condition | Weight | Eval P(label 0) | Prior accuracy, balanced | Temporal accuracy, balanced | Shuffled accuracy, balanced | Combined accuracy, balanced |
|---|---|---|---|---|---|---|
| Unforced | 0.0625 / 0.0875 | 0.2487 / 0.2425 | 0.2500 / 0.2525, 0.2500 / 0.2500 | 0.8356 / 0.8194, 0.8332 / 0.8246 | 0.4337 / 0.4194, 0.4290 / 0.4193 | 0.8344 / 0.8187, 0.8323 / 0.8239 |
| Zero 0.25 | 0.4250 / 0.3750 | 0.3675 / 0.3800 | 0.3600 / 0.3800, 0.2500 / 0.2500 | 0.5706 / 0.6081, 0.5981 / 0.6154 | 0.3281 / 0.3513, 0.3088 / 0.3199 | 0.5581 / 0.5969, 0.5744 / 0.5969 |
| Zero 0.40 | 0.6125 / 0.6750 | 0.4819 / 0.4738 | 0.4819 / 0.4738, 0.2500 / 0.2500 | 0.4919 / 0.5144, 0.4942 / 0.4828 | 0.3588 / 0.3431, 0.2928 / 0.2744 | 0.4881 / 0.4906, 0.3865 / 0.3530 |
| Zero 0.55 | 0.7375 / 0.6250 | 0.5856 / 0.5787 | 0.5856 / 0.5787, 0.2500 / 0.2500 | 0.5113 / 0.5306, 0.4262 / 0.4039 | 0.4881 / 0.4656, 0.2898 / 0.2676 | 0.5800 / 0.5700, 0.2869 / 0.2990 |
| Zero 0.70 | 0.8250 / 0.7750 | 0.7094 / 0.7294 | 0.7094 / 0.7294, 0.2583 / 0.2542 | 0.5613 / 0.6256, 0.3500 / 0.3280 | 0.5494 / 0.6044, 0.2864 / 0.2464 | 0.7075 / 0.7112, 0.2578 / 0.2510 |
| Zero 0.85 | 0.8000 / 0.8125 | 0.8481 / 0.8500 | 0.8481 / 0.8500, 0.2917 / 0.2958 | 0.7750 / 0.7350, 0.2954 / 0.2909 | 0.7925 / 0.7537, 0.2990 / 0.2967 | 0.8469 / 0.8481, 0.2911 / 0.2962 |
| Prior shift to 0.70 | 0.1000 / 0.1500 | 0.7081 / 0.7188 | 0.2675 / 0.3350, 0.2583 / 0.2417 | 0.2938 / 0.2719, 0.5741 / 0.5705 | 0.1700 / 0.1569, 0.3304 / 0.3245 | 0.2938 / 0.2725, 0.5741 / 0.5726 |
| Prior shift from 0.70 | 0.8375 / 0.8000 | 0.2537 / 0.2525 | 0.2537 / 0.2525, 0.2500 / 0.2500 | 0.3756 / 0.3737, 0.3688 / 0.3771 | 0.2606 / 0.2475, 0.2556 / 0.2465 | 0.2569 / 0.2638, 0.2531 / 0.2617 |
| Inverse step | 0.1000 / 0.0750 | 0.2363 / 0.2588 | 0.2487 / 0.2487, 0.2500 / 0.2500 | 0.0706 / 0.0581, 0.0754 / 0.0570 | 0.2062 / 0.2219, 0.2075 / 0.2221 | 0.0706 / 0.0581, 0.0754 / 0.0570 |

| Condition | Prior Brier, ECE | Temporal Brier, ECE | Shuffled Brier, ECE | Combined Brier, ECE |
|---|---|---|---|---|
| Unforced | 0.7527 / 0.7544, 0.0531 / 0.0513 | 0.2843 / 0.2832, 0.1038 / 0.1031 | 0.7899 / 0.8078, 0.2672 / 0.2833 | 0.2809 / 0.2863, 0.1016 / 0.1182 |
| Zero 0.25 | 0.7300 / 0.7250, 0.0572 / 0.0544 | 0.6574 / 0.5991, 0.2617 / 0.2145 | 0.9711 / 0.9211, 0.3852 / 0.3563 | 0.5910 / 0.5471, 0.1371 / 0.1015 |
| Zero 0.40 | 0.6682 / 0.6725, 0.0522 / 0.0478 | 0.7639 / 0.7578, 0.3086 / 0.3040 | 0.9173 / 0.9418, 0.3557 / 0.3772 | 0.6273 / 0.6306, 0.0872 / 0.1041 |
| Zero 0.55 | 0.5856 / 0.5907, 0.0666 / 0.0472 | 0.7467 / 0.7139, 0.3119 / 0.2834 | 0.7800 / 0.7970, 0.2919 / 0.3000 | 0.5651 / 0.5744, 0.0805 / 0.1008 |
| Zero 0.70 | 0.4551 / 0.4342, 0.0550 / 0.0597 | 0.6488 / 0.5926, 0.2414 / 0.2411 | 0.6691 / 0.5935, 0.2335 / 0.2103 | 0.4592 / 0.4421, 0.0655 / 0.0842 |
| Zero 0.85 | 0.2655 / 0.2644, 0.0341 / 0.0456 | 0.3794 / 0.4331, 0.1674 / 0.1960 | 0.3635 / 0.4084, 0.1383 / 0.1769 | 0.2705 / 0.2710, 0.0510 / 0.0605 |
| Prior shift to 0.70 | 0.7542 / 0.7514, 0.2591 / 0.2913 | 1.0949 / 1.1782, 0.4662 / 0.5362 | 1.3700 / 1.4071, 0.6166 / 0.6404 | 1.0360 / 1.0617, 0.4227 / 0.4568 |
| Prior shift from 0.70 | 1.0683 / 1.0760, 0.4700 / 0.4750 | 0.9501 / 1.0116, 0.4398 / 0.4746 | 1.1274 / 1.1820, 0.4940 / 0.5255 | 1.0404 / 1.0198, 0.4681 / 0.4649 |
| Inverse step | 0.7538 / 0.7564, 0.0500 / 0.0672 | 1.4312 / 1.4115, 0.7238 / 0.7103 | 1.1428 / 1.1345, 0.4890 / 0.4811 | 1.3386 / 1.3441, 0.6733 / 0.6785 |

On the matched unforced cell the mixture stays with the temporal arm. Primary Brier and ECE are slightly lower than that arm. Held-out Brier and ECE are slightly higher. At zero 0.25 and 0.40, combined Brier is below both sources while combined accuracy and balanced accuracy stay below the temporal arm. From zero 0.55 upward the selected weight is high, combined Brier moves toward the prior, and combined balanced accuracy gives up most of the temporal arm's advantage. The prior's low ECE on those matched rows sits beside a balanced accuracy near 0.25.

The shift to zero 0.70 keeps a low training weight. Combined accuracy tracks the temporal arm, 0.2938 on the primary block for both, and 0.2725 against 0.2719 on held-out. Brier improves on the temporal arm and remains much worse than the flat prior. Balanced accuracy still favors the temporal arm and the mixture, about 0.57, over the prior, about 0.25.

The shift from zero 0.70 keeps a high training weight, 0.8375 / 0.8000. Combined accuracy falls from the temporal arm's 0.3756 / 0.3737 to 0.2569 / 0.2638, near the prior. Brier stays worse than the temporal arm. Held-out ECE, 0.4649, sits slightly below both sources. That calibration move is not a win.

The inverse step keeps a small weight, 0.1000 / 0.0750. Combined accuracy matches the temporal collapse, 0.0706 / 0.0581. The shuffled window scores 0.2062 / 0.2219. A small prior weight lowers Brier and ECE relative to the temporal arm and leaves the reversed rule in place. E247's inverse-rule scores stay as recorded.

**Cost.** Prior updates are 0. Temporal, shuffled, and combined updates are 160. The extra mixture cost is scoring five declared weights on 40 training-distribution rows. CPU time was not measured. The mixture is not a runtime component. RQ-003 remains open: this run does not combine provenance with the two predictors, and it does not show a rule that keeps both sources visible when one distribution shifts.

## E259 — particle approximation against an analytical Kalman posterior

**Status.** One run. Not accepted. Not installed. No filter and no new loop. E226 through E258 were snapshotted and left unchanged. Result SHA-256 `a5bf4853410fbf31db215149007412f19ea529b36532d8ef8bee5b43b2693319`, 62109 bytes. A second `estimator-round` refuses. `replaces_e246_scores`, `replaces_e254_scores`, `replaces_e233_scores`, and `replaces_e258_scores` are false. The stored E254 and E258 hashes match their pins. `filter_promoted` is false. `truth_is_an_input_to_the_estimator` is false. `within_0_25_is_a_pass_rule` is false. `parameters_adjusted_after_results` is false. `additional_particle_counts_were_added` is false.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence established for one check: on the matched cell, for both algorithms and both blocks, posterior-mean RMSE against the Kalman mean is smaller at 512 particles than at 32. That check is H2. It does not apply to the wrong-noise cell, and it does not make the 0.25 band a pass rule. Biological correspondence not claimed. Architectural evidence not established. H1 and H2 hold. A closer match to the Kalman mean does not install a filter.

**Two questions.** Approximation asks whether the particle cloud matches the posterior of the model it was given. Model accuracy asks whether that posterior describes the process that generated the observations. On the matched cell both answers can be read from the same Kalman filter, because that filter is the analytical posterior of the generating process. On the shared wrong-noise cell the Kalman filter uses the same incorrect law as the particles. Agreement with it remains an approximation score.

**What the scored code computes.** The collapsed update draws a new cloud every step from a normal distribution centered on the previous posterior mean, with width equal to the square root of the previous posterior variance plus the process variance. Particles do not persist. Weights do not persist. There is no resampling. It is a one-step collapsed importance sample. It is not sequential importance sampling with weights carried across time, and it is not a resampling particle filter. The carried update keeps the particles, adds an independent normal process draw to each one, uses the same likelihood, scores the weighted mean and the weighted second moment, and then applies systematic resampling on every step. Resampling is not gated on effective sample size. The scored variance is the second moment before that resample. The carried update is a bootstrap particle filter. The likelihood in the frozen functions is state-dependent: the scale is the noise floor plus a slope times the absolute sensor gap, floored at 1e-6. The log weight is minus one half of the squared residual over the squared scale, minus the log scale. The largest log weight is subtracted. The factor of 2π is omitted and cancels. The posterior mean is the weighted mean. The posterior variance is the weighted second moment, floored at 1e-8. The hidden state is not an argument of either update. The analytical reference is the existing scalar `_kalman` predict-update. The two cited documents are stored as references. Their equations were not copied into this run.

**Design, frozen before the scores.** The matched cell calls the existing collapsed and carried functions at slope zero. The scale is then the noise floor, 0.12, on every particle, and the Kalman measurement variance is the square of that floor. `kalman_is_the_generating_process_posterior` is true. The shared wrong-noise cell generates observations at standard deviation 0.12 and runs the particles and the Kalman filter at the declared standard deviation 0.50. The frozen functions cannot express 0.50 without editing the noise floor, so that cell uses an adapter with the same proposal, normalization, moments, variance floor, and resample policy. At the noise floor the adapter matches the frozen functions. `use_existing_slope_zero_update` is false on that cell, and `kalman_is_the_generating_process_posterior` is false. Counts are 32, 128, and 512. Streams 259 and 2590. Seeds 0–19. Track length 40. Process standard deviation 0.35. Initial filter state mean 0 and variance 1. The hidden initial state is drawn from that same prior. E246 starts its truth at zero; this run does not rescore E246 or E254. The state-dependent law in those runs has no closed-form Kalman posterior and was left alone. Calibration z is 1.96. The stored nominal normal coverage is 0.9500042097035593, reported here as 0.9500. Scores below are primary / held-out. The 0.25 band is stored beside the variance ratios and is diagnostic.

**Matched cell, approximation.** This table is distance from the Kalman posterior, which on this cell is also the generating-process posterior. Every particle-to-Kalman variance ratio sits inside 0.25 of 1. That mark is not a pass rule.

| Algorithm | 32 mean RMSE | 128 mean RMSE | 512 mean RMSE | 32 seed std | 128 seed std | 512 seed std |
|---|---|---|---|---|---|---|
| Collapsed | 0.0532 / 0.0716 | 0.0229 / 0.0324 | 0.0112 / 0.0126 | 0.0252 / 0.0416 | 0.0152 / 0.0284 | 0.0078 / 0.0122 |
| Carried | 0.0529 / 0.0558 | 0.0185 / 0.0220 | 0.0094 / 0.0186 | 0.0246 / 0.0309 | 0.0037 / 0.0141 | 0.0027 / 0.0236 |

| Algorithm | 32 variance RMSE | 128 variance RMSE | 512 variance RMSE | 32 variance ratio | 128 variance ratio | 512 variance ratio |
|---|---|---|---|---|---|---|
| Collapsed | 0.0053 / 0.0054 | 0.0025 / 0.0027 | 0.0014 / 0.0014 | 0.9335 / 0.9429 | 0.9783 / 0.9818 | 0.9921 / 0.9931 |
| Carried | 0.0058 / 0.0056 | 0.0026 / 0.0032 | 0.0013 / 0.0015 | 0.9558 / 0.9370 | 0.9808 / 0.9914 | 0.9992 / 0.9914 |

The collapsed seed spread falls with the count. The carried held-out spread is 0.0309 at 32, 0.0141 at 128, and 0.0236 at 512, so the seed spread is not monotone in every cell. H2 uses only the mean RMSE on this matched cell.

**Matched cell, generating process.** Kalman RMSE against the hidden state is 0.1146 / 0.1100. Its variance ratio is 1.0241 / 0.9353, and its coverage is 0.9437 / 0.9612. Both Kalman marks sit inside 0.25 of 1. The Kalman one-pass scoring time is 0.

| Algorithm | 32 truth RMSE | 128 truth RMSE | 512 truth RMSE | 32 coverage | 128 coverage | 512 coverage |
|---|---|---|---|---|---|---|
| Collapsed | 0.1268 / 0.1319 | 0.1170 / 0.1169 | 0.1149 / 0.1115 | 0.8850 / 0.8888 | 0.9288 / 0.9313 | 0.9375 / 0.9563 |
| Carried | 0.1278 / 0.1249 | 0.1164 / 0.1126 | 0.1156 / 0.1137 | 0.8925 / 0.9013 | 0.9300 / 0.9488 | 0.9387 / 0.9563 |

Held-out carried truth RMSE at 512 is 0.1137, slightly above the 128-particle value 0.1126. Coverage at 512 sits near the Kalman coverage. The mean of squared error divided by reported variance is a different quantity. At 32 particles it is 7375.7001 / 154500.7742 for the collapsed arm and 80.3343 / 14104.7878 for the carried arm. The variance floor is 1e-8, and a mean of ratios is dominated by a step whose reported variance sits on that floor. The same cells have a particle-to-Kalman variance ratio near 0.93 and a variance RMSE near 0.005. At 128 the truth-side ratio is 1.8811 / 15.5470 and 6.9284 / 2885.7351. At 512 it is 1.0753 / 1.1570 and 1.0762 / 2.9939. The 0.25 mark is true for three of those four 512-particle cells and false for the held-out carried cell. The mark stays diagnostic.

**Shared wrong noise.** Generating standard deviation 0.12. Assumed standard deviation 0.50. The Kalman filter under that assumed law has RMSE 0.2179 / 0.2079, variance ratio 0.3881 / 0.3469, and coverage 1.0000 / 1.0000. Its 0.25 mark is false. Particle posterior-mean RMSE against that Kalman filter still falls with count.

| Algorithm | 32 mean RMSE vs Kalman | 128 | 512 | 32 truth variance ratio | 128 | 512 | 512 coverage |
|---|---|---|---|---|---|---|---|
| Collapsed | 0.0786 / 0.0827 | 0.0397 / 0.0351 | 0.0186 / 0.0203 | 0.5353 / 0.6387 | 0.4084 / 0.3672 | 0.4028 / 0.3594 | 0.9988 / 0.9975 |
| Carried | 0.0718 / 0.0766 | 0.0329 / 0.0374 | 0.0164 / 0.0180 | 0.5212 / 0.6733 | 0.4110 / 0.3959 | 0.3965 / 0.3502 | 0.9975 / 1.0000 |

Collapsed coverage is 0.9825 / 0.9825 at 32 particles and 0.9963 / 1.0000 at 128. Carried coverage is 0.9850 / 0.9888 at 32 and 0.9975 / 0.9988 at 128. Every wrong-noise truth-side 0.25 mark is false, at 32, 128, and 512. A larger count tracks the posterior of the model it was given. Coverage near 1 on this cell is the wide interval. It is not a calibrated interval, and it does not repair the noise law.

**Weights.** On the matched cell the effective-sample-size fraction stays near 0.30 at every count. Collapsed it is 0.3081 / 0.3058 at 32 particles and 0.3035 / 0.3038 at 512. On the wrong-noise cell it stays near 0.77. Collapsed it is 0.7680 / 0.7721 at 32 and 0.7677 / 0.7720 at 512. The fraction does not grow with the particle count. The largest normalized weight on the matched collapsed arm falls from 0.2028 / 0.2075 at 32 particles to 0.0172 / 0.0199 at 512. Effective sample size does not gate resampling in either arm. `resamples_every_step` is false for the collapsed arm and true for the carried arm.

**Cost.** Operation counts are 1,280, 5,120, and 20,480, which is 40 steps times the particle count. The Kalman operation count is 40. A 100-repeat probe of one trajectory, declared before the run and excluded from the error scores, records process time. The per-repeat figure is that total divided by 100. On the matched primary block the probe takes 0.078125, 0.109375, and 0.125000 seconds for the collapsed counts, and 0.140625, 0.156250, and 0.203125 seconds for the carried counts. Held-out matched probes are 0.093750, 0.093750, and 0.140625 for the collapsed counts, and 0.125000, 0.125000, and 0.218750 for the carried counts. The stored clock-resolution field is 1e-7 seconds. The stored durations fall on steps of 0.015625 seconds, so neighboring counts can share a tick. One-pass scoring times are 0 or a few of those ticks, and the Kalman one-pass time is 0. Tracemalloc peaks are the peak of one trajectory. On the matched cell, primary / held-out, they are 5,160 / 5,160, 8,512 / 8,512, and 23,872 / 23,872 bytes for the collapsed arm, and 11,006 / 10,947, 16,982 / 16,923, and 41,590 / 41,531 bytes for the carried arm. On the wrong-noise cell the carried 128-particle peak is 16,923 / 16,923. The other peaks match the matched cell. The memory probe uses stream 2591 and does not enter the error scores.

**Reading.** On the matched linear-Gaussian cell, both existing updates move toward the analytical posterior as the count rises from 32 to 512. On the shared wrong noise law they also move toward the Kalman filter, and that Kalman filter is the posterior of the wrong model. The truth-side variance ratio on that cell stays near 0.35 to 0.40 at 512 particles. No architectural decision follows from H2. RQ-003 remains open. E259 does not combine representations.

**Reading carried forward in D-034.** The collapsed update is a moment-based Gaussian approximation that uses Monte Carlo sampling. It replaces the previous distribution with two moments, so this run does not show that it can preserve a multimodal or strongly non-Gaussian posterior. The carried update is a bootstrap particle filter. The matched endpoints, 0.0532 / 0.0716 to 0.0112 / 0.0126 for the collapsed arm and 0.0529 / 0.0558 to 0.0094 / 0.0186 for the carried arm, support convergence under the matched law. They do not rank the two updates on other problem classes. Coverage near 1 on the wrong-noise cell is read beside the variance ratio near 0.35 to 0.40. The intervals are wide. The truth-side ratio that uses the 1e-8 floor stays diagnostic. The carried arm resamples on every step while its effective-sample-size fraction stays near 0.30 or 0.77. That design is not recorded as a bug. A comparison with effective-sample-size-gated resampling is preserved and was not run. The process-time values step by 0.015625 seconds, which is too coarse to rank these short runs, and a tracemalloc peak is not process RSS. E259 was not rerun. An additional citation for exact linear-Gaussian filtering is recorded in D-034. Its equations were not copied.

## E260 — commitment, deadlock, conditional quality, and timing

**Status.** One run. Not accepted. Not installed. The stop rate stays 0.30. No inhibition arm was promoted. E226 through E259 were snapshotted and left unchanged. Result SHA-256 `f85469c274449faed3c14b711716b0894d3b9d782c3eeac0148d69c7ceb2f2d3`, 32911 bytes. A second `commitment-round` refuses. `replaces_e238_scores`, `replaces_e242_scores`, `replaces_e245_scores`, `replaces_e251_scores`, `replaces_e253_scores`, and `replaces_e259_scores` are false. The stored E259 and E253 hashes match their pins. `equal_site_accuracy_ranks_arms` is false. `late_site_eventual_match_ranks_arms` is false. `stop_rate_retuned` is false. `parameters_adjusted_after_results` is false.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence not applicable. The three hypotheses check that the declared schedules, the separate questions, and the stop identities were scored. They do not require an arm to win. Biological correspondence not claimed. Architectural evidence not established. H1, H2, and H3 hold.

**Design.** The trial is the existing scheduled scout update. Arms are none, indiscriminate, and targeted. Competing recruitment uses qualities 0.4 and 0.9 and opens both sites at cycle 0. Comparable alternatives use 0.7 and 0.9 and open together. Those two values are the frozen equal-site quality and the frozen better-site quality. Deadlock uses 0.7 and 0.7 and opens together. The late site uses 0.4 and 0.9 and opens at cycle 8, after the recorded E242 quorum mean of 5.30. The first possible late dance is cycle 13. Streams 260 and 2600. Seeds 0–19. One trial per seed. The stop rule skips a dancer on the stopper's own site when the arm is targeted, and it chooses uniformly among the remaining dancers. It does not receive an index of the better site. Seeley et al. 2012, PMID 22157081, remains the reference. Its rates were not copied. Scores below are primary / held-out. No fraction is a pass rule.

**Commitment.** The move fraction is the commitment probability.

| Condition | None | Indiscriminate | Targeted |
|---|---|---|---|
| Competing recruitment | 1.0000 / 1.0000 | 0.4000 / 0.4500 | 1.0000 / 1.0000 |
| Comparable alternatives | 0.8500 / 0.7500 | 0.1500 / 0.2500 | 1.0000 / 1.0000 |
| Deadlock | 0.5000 / 0.4000 | 0.2000 / 0.1500 | 0.9500 / 1.0000 |
| Late site | 1.0000 / 1.0000 | 0.7000 / 0.9000 | 1.0000 / 1.0000 |

Targeted inhibition moves on more deadlock trials than the none arm, 0.9500 / 1.0000 against 0.5000 / 0.4000. Indiscriminate inhibition moves on fewer trials in every condition.

**Deadlock.** Both sites have quality 0.7000, so accuracy among moves is 1.0000 whenever a move is recorded. That accuracy does not rank the arms. The site split among moves is the resolution record.

| Arm | Move fraction | Site split | Mean quorum | Mean move |
|---|---|---|---|---|
| None | 0.5000 / 0.4000 | 0.6000 / 0.4000 and 0.2500 / 0.7500 | 7.5000 / 6.6000 | 25.0000 / 18.2500 |
| Indiscriminate | 0.2000 / 0.1500 | 0.7500 / 0.2500 and 0.3333 / 0.6667 | 11.4500 / 13.6316 | 13.7500 / 11.0000 |
| Targeted | 0.9500 / 1.0000 | 0.3684 / 0.6316 and 0.5500 / 0.4500 | 9.1000 / 8.0500 | 14.4737 / 16.8500 |

A recorded move is a commitment. It is not selection of a better site. The splits are not a pass rule.

**Conditional quality.** Mean selected quality among moves, then accuracy among those moves. These cells have unequal qualities. Accuracy is reported and does not rank the arms by a declared margin.

| Condition and arm | Mean quality | Accuracy among moves | Site split |
|---|---|---|---|
| Competing, none | 0.8500 / 0.8750 | 0.9000 / 0.9500 | 0.1000 / 0.9000 and 0.0500 / 0.9500 |
| Competing, indiscriminate | 0.7750 / 0.7333 | 0.7500 / 0.6667 | 0.2500 / 0.7500 and 0.3333 / 0.6667 |
| Competing, targeted | 0.7750 / 0.6750 | 0.7500 / 0.5500 | 0.2500 / 0.7500 and 0.4500 / 0.5500 |
| Comparable, none | 0.8765 / 0.8467 | 0.8824 / 0.7333 | 0.1176 / 0.8824 and 0.2667 / 0.7333 |
| Comparable, indiscriminate | 0.8333 / 0.7000 | 0.6667 / 0.0000 | 0.3333 / 0.6667 and 1.0000 / 0.0000 |
| Comparable, targeted | 0.7900 / 0.8200 | 0.4500 / 0.6000 | 0.5500 / 0.4500 and 0.4000 / 0.6000 |

On competing recruitment the none arm already moves on every trial and matches the better site on 0.9000 / 0.9500 of moves. Targeted inhibition also moves on every trial, and its accuracy among moves is 0.7500 / 0.5500. On comparable alternatives, targeted inhibition moves on every trial while the none arm moves on 0.8500 / 0.7500. Accuracy among the targeted moves is 0.4500 / 0.6000. On the primary block the targeted split is 0.5500 / 0.4500. The better site is the second entry. Indiscriminate inhibition's held-out comparable cell has five moves, all to the lower site, so its accuracy among moves is 0.0000.

**Timing.** Where a trial records both a quorum and a move, the move is later. That paired fraction is 1.0000 on every cell. Mean quorum time and mean move time average different sets of trials. On primary comparable indiscriminate inhibition the quorum mean is 14.6000 over 20 quorums and the move mean is 14.3333 over 3 moves. On held-out deadlock indiscriminate inhibition the quorum mean is 13.6316 over 19 quorums and the move mean is 11.0000 over 3 moves. The unpaired means do not reverse the paired order.

The late cell is a timing result. Every arm's moves select quality 0.4000, accuracy among moves is 0.0000, and the site split is 1.0000 / 0.0000. Quorum precedes the first possible late dance on every trial. Quorum times are 5.1000 / 5.2500, 5.2000 / 5.3000, and 5.2000 / 5.3000. Move times are 16.8500 / 16.9000, 16.7857 / 16.2778, and 16.9000 / 16.9000. The eventual site does not rank this cell.

**Stops.** The none arm records zero stop signals. Targeted inhibition records zero same-site stops and positive cross-site stops on every condition. Indiscriminate inhibition records both. H3 holds. The late targeted cross-site counts are 857 / 862. The simultaneous targeted counts are between 2104 and 2432. Those counts identify the arms. They are not a quality score.

**Cost.** Twenty seeds, four conditions, three arms, and two blocks give 480 trials. CPU time was not measured. The process-time tick of 0.015625 seconds was not used to rank this run.

**Reading.** Targeted inhibition raises commitment on the shared-quality cell and, on these schedules, lowers the quality of the site selected when the two qualities differ. Indiscriminate inhibition lowers commitment on every cell. The late site is committed before its dance can matter, in every arm. The outcome depends on the scenario. No arm is installed. E253 and E251 stay as scored.

A comparison of unconditional resampling with effective-sample-size-gated resampling is preserved and was not run ahead of E261. The Chara convention is not being re-derived from these traces.

## E261 — cross-lane dependence against surrogates

**Status.** One run. Not accepted. Not installed. No edge list and no route. E226 through E260 were snapshotted and left unchanged. The D19 zip hash is unchanged. Result SHA-256 `e22ee3fc2aa47fdc58a3c1ce81b3ccb9e70b091a3917e8e28bbe1f6c28eca9d8`, 25207 bytes. A second `dependence-round` refuses. `graph_identified`, `route_computed`, `angular_step_used_as_edge`, `correlation_is_a_pathway`, `lagged_correlation_is_causal`, and `shared_driver_distinguished` are false. `replaces_e256_scores` is false. Recomputed within-lane means match E256 with absolute difference 0. `parameters_adjusted_after_results` is false.

**Evidence labels.** Implementation verification established. H1, H2, and H3 hold. They check that the declared procedure ran and that no route was written. They do not require the lanes to be dependent or independent. Synthetic mechanism evidence not applicable. Biological correspondence not established. The series are the Physarum lane table, and a correlation is not a path. Architectural evidence not established.

**Procedure, named before the pairwise scores.** Lags are 0, 1, and 2. Adjustment matches E256: subtract the cross-lane mean, then linear-detrend each lane. The series is not detrended again after a shift. The pairwise family is 10,080 fully adjusted pairs. Lag 0 uses each unordered pair once. Lags 1 and 2 use each ordered pair of distinct lanes. Benjamini-Hochberg at q=0.05 corrects that family and, separately, the summary family. Bonferroni at 0.05/10080 is the sensitivity bound. Two hundred circular-shift draws use stream 261. Two hundred within-lane permutations use stream 2612. A one-sided p-value is `(1 + count of null statistics at least as large) / 201`. The smallest attainable p-value is 1/201, about 0.004975. That floor is above the Bonferroni bound, so Bonferroni cannot reject at this draw budget. The circular shift preserves each lane's values and its circular autocovariance. It destroys cross-lane time alignment, including the alignment of a shared driver. It is not a null for within-lane persistence. The permutation preserves each lane's marginal distribution and destroys temporal order. It underestimates the variance of a correlation between persistent series, so it is not the primary cross-lane null.

**Within-lane persistence.** Raw mean lag-1 is 0.9656. After the common mode and the detrend it is 0.8707. The permutation null means are about 0, with standard deviations about 0.0024 and 0.0027. Both tests are rejected by the summary correction. After each circular shift, the mean adjusted lag-1 is 0.8699, next to the observed 0.8707.

**Cross-lane effect sizes.** Mean absolute correlation, with the circular-shift mean and standard deviation.

| Summary | Observed | Null mean | Null SD | Null 95th | p | BH rejects |
|---|---|---|---|---|---|---|
| Lag 0, raw | 0.6512 | 0.5216 | 0.0054 | 0.5310 | 0.0050 | yes |
| Lag 0, adjusted | 0.3872 | 0.2678 | 0.0036 | 0.2746 | 0.0050 | yes |
| Lag 1, adjusted | 0.3839 | 0.2678 | 0.0036 | 0.2747 | 0.0050 | yes |
| Lag 2, adjusted | 0.3824 | 0.2679 | 0.0036 | 0.2746 | 0.0050 | yes |
| Maximum lag 0, adjusted | 0.9517 | 0.8822 | 0.0308 | 0.9462 | 0.0398 | yes |
| Lag 0, circular distance 1 | 0.5170 | 0.2667 | 0.0197 | 0.2957 | 0.0050 | yes |
| Lag 0, circular distance 32 | 0.3811 | 0.2710 | 0.0302 | 0.3178 | 0.0050 | yes |

The p-values printed as 0.0050 are the floor, 1/201. Each summary's two draw halves agree at the uncorrected 0.05 line. The adjusted lag-0 excess over its null mean is about 0.119. Its lane-jackknife interval is 0.3476 to 0.4269, standard error 0.0202. That interval is not the surrogate test. Lag 1 and lag 2 stay next to lag 0. The dependence does not pick out one delay. Linear detrend alone leaves a lag-0 mean absolute correlation of 0.6527, and the common mode alone leaves 0.5774. Those two figures are descriptive and were not added to the corrected family. Raw lag-1 and lag-2 means are 0.6491 and 0.6485, also descriptive.

The sheet columns are A1..H8 in the extraction script's order, so the distance contrast was estimated. Distance 1 sits further above its null than distance 32. Both labels have `distance_contrast_is_an_edge` false. A larger neighbor correlation is not a physical link.

The maximum is only 0.005 above its null 95th percentile. Its p-value of 0.0398 is the weakest summary. The correction rejects it because the largest passing rank in this family of nine includes it. A single extreme pair is not far above the maximum expected from persistent series.

**Pairwise correction.** The family mean absolute correlation is 0.3840 and the median is 0.3740. The largest absolute correlation in the family is 0.9561. Nine hundred ninety-seven pairs sit at the p-value floor. The Benjamini-Hochberg threshold at rank 997 is below that floor. A floor p-value would need rank 1003 or later. Pairwise rejections are 0. Bonferroni rejections are 0. The ten largest pairs are stored with lane labels and `is_an_edge` false. Several of those labels are names the README also uses for its solution partition. That partition was not a declared contrast, and the overlap is not a tour.

**Limitation.** A shared spatiotemporal driver, including a traveling wave, can survive subtraction of the instantaneous cross-lane mean. Independent shifts destroy that driver's alignment as well as a direct lane-to-lane alignment. The rejected summaries therefore do not say which account produced the dependence. Correlation is not a pathway. Lagged correlation is not causal transmission.

**Cost.** Table load, 0.654 seconds of wall time. Scoring, 3.550 seconds of wall time from `perf_counter_ns`. Process time, 4.234375 seconds. That process-time value is a multiple of 1/64 second and is not compared with E259.

**Reading.** The lanes keep their own persistence, and the average cross-lane absolute correlation exceeds a null that preserves that persistence. The corrected list of individual pairs is empty at the declared resolution. Neither finding is a route, a biological path, or an architectural rule. The result supports a later experiment that can separate a shared spatial field from pairwise coupling. It does not support installing a network. RQ-003 stays open. E256 stays as scored.

## E262 — shared field versus local coupling

**Status.** One run. Not accepted. Not installed. The synthetic gate did not pass, so mechanism identification is not permitted. E261 is unchanged. Result SHA-256 `789ad550ba6e474128abedc8673da4d4b31697a975f23fc3740ccbc848a0a55b`, 169693 bytes. A second `field-round` refuses. `shared_field_installed`, `graph_identified`, `route_computed`, `adjacency_matrix_stored`, `coefficients_are_physical_edges`, `mechanism_established`, and `prediction_is_causation` are false.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence not established. Biological correspondence not established. Architectural evidence not established.

**Question.** E261 found collective dependence and did not identify individual pairs. A shared field, pairwise coupling, and a hybrid of the two remained open. D-036 fixed the comparison before any score.

**Procedure.** Four models, one-step prediction, first 1,384 rows for training and the last 594 held out. Rank and penalty are chosen on the inner training split. The per-lane line is fit on the training rows and applied forward. The cross-lane mean stays in the series. The biological fit uses the same code path as the synthetic series.

**Gate.** Twenty replicates of each registered generator. A recovery requires the class rule, at least 16 of 20, and a lower median held-out error for the true model.

| True generator | Shared field | Pairwise | Hybrid | Other | Numerical failure |
|---|---|---|---|---|---|
| Traveling field | 0 | 20 | 0 | 0 | 0 |
| Sparse coupling | 0 | 1 | 0 | 19 | 0 |
| Both | 0 | 20 | 0 | 0 | 0 |

Recoveries are 0, 1, and 0. Median held-out error, in the order independent, shared field, pairwise, hybrid: field generator 0.1525, 0.1268, 0.1006, 0.1030; coupling generator 0.0984, 0.1680, 0.0995, 0.0995; combined generator 0.2592, 0.3016, 0.2046, 0.2088. The true model is not ahead on any generator. The traveling field is labeled pairwise in every replicate. The combined generator is labeled pairwise in every replicate. Sparse coupling is unlabeled in 19 replicates. The generators were not retuned. Their mean lag-1 values are 0.8636, 0.6565, and 0.8187.

**Biological prediction scores.** These are descriptive because the gate failed. Held-out mean squared error: independent 0.001008, pairwise 0.008195, hybrid 0.008202, shared field 0.024892. Training selection chose rank 2 and penalty `10^-1` for both ridge models. Inner rank errors were 0.001699 and 0.001446. Zero held-out rows entered selection. Held-out residual mean absolute correlations: independent 0.2105, pairwise 0.4249, hybrid 0.4221, shared field 0.4993. The detrended held-out series, with the cross-lane mean kept, has mean absolute correlation 0.6033. The training periodogram peak in the registered band is 110.72 seconds, with peak ratio 2.269 and circular-linear association 0.0539. That association is not an edge.

**Reading.** The registered analysis cannot tell the three known mechanisms apart. The biological ordering is a prediction result on one series. It does not identify a shared field, direct coupling, a hybrid mechanism, a physical connection, or an architectural component. No model is installed. RQ-003 stays open. E261 stays as scored.

## E263 — diagnosis of the E262 recovery failure

**Status.** One run. Not accepted. Not installed. E262 was not modified and the biological series was not refit. Result SHA-256 `ebbd81e78e589c32524c46d524cce74ad26e1afd16769daad9b5984d9e950a9f`, 128918 bytes. A second `diagnostic-round` refuses.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence not established. Biological correspondence not established. Architectural evidence not established.

**Question.** D-038 asked which preregistered cause explains the failed gate: model specification, model complexity, insufficient statistical information, selection methodology, or fundamental ambiguity. The biological scores stay descriptive.

**Specification.** The noiseless traveling wave has rank-2 variance fraction 1. The factor scores are in quadrature, with contemporaneous absolute correlation about 0 and the best lag correlation 1 at lag 5. After the registered detrend, shared-field held-out error is about 1.26e-6 and the selected rank is 2. Sample innovation scales stay within 0.02 of 0.30. Specification did not fail.

**Cases.** Twenty new replicates each. Class counts use the unchanged E262 rule.

| Case | Shared field | Pairwise | Hybrid | Other | Numerical failure |
|---|---|---|---|---|---|
| Independent AR(2) | 0 | 0 | 0 | 20 | 0 |
| Exact rank-2 factor | 0 | 0 | 20 | 0 | 0 |
| Traveling field | 0 | 20 | 0 | 0 | 0 |
| Sparse coupling | 0 | 0 | 0 | 20 | 0 |
| Field plus coupling | 0 | 20 | 0 | 0 | 0 |

Median held-out error, independent / shared field / pairwise / hybrid: independent generator 0.0905 / 0.1572 / 0.1005 / 0.1006; factor generator 0.0153 / 0.00297 / 0.00317 / 0.00285; traveling field 0.1527 / 0.1265 / 0.1007 / 0.1030; sparse coupling 0.0991 / 0.1692 / 0.1001 / 0.1002; combined 0.2591 / 0.3006 / 0.2044 / 0.2083.

**Why the primary label is unresolved.** None of the five cause flags met its predicate. The dense VAR did not beat the independent model on independent data. The factor generator was labeled hybrid, because its hybrid error was slightly below the shared-field error, so the ambiguity flag's recovery prerequisite failed. The traveling-field penalty audit disagreed on 0 of 20 replicates. The detrended rank-2 fraction on that generator was 0.814, above 0.30.

**Identifiability.** `identifiability_limitation` is true. The traveling-field wave is visible in the detrended training block, the shared-field model beats the independent model, and every replicate is still labeled pairwise. One-step error under the unchanged families does not identify that generator. A stored BIC contrast, which was not allowed to replace the rule, labels the factor generator and the traveling-field generator as shared field on 20 of 20 replicates. It labels the independent, sparse-coupling, and combined generators as other. The combined generator remains unlabeled. A restricted sparse equation, using the known offsets 3 and 11, has median held-out error 0.0906 against the dense VAR's 0.1001 on the coupling generator. Effective degrees of freedom stay in the thousands. Those contrasts are diagnostic. They do not authorize a new selector or a biological mechanism.

**Reading.** The failure is an identifiability limit of this predictive comparison, and it is not assigned to one of the five named causes by the priority rule. No biological mechanism is identified. No architecture decision follows.

## E264 — constructive capability generalization

**Status.** One run. Not accepted. Not installed. E262 and E263 were not modified. Result SHA-256 `0a9c51031c778d72ae9a5b565ef013334d9ea0978469c09490f77d9df9c2ab38`, 356429 bytes. A second `constructive-round` refuses. The reading is `none_acquired`.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence not established. Biological correspondence not established. Architectural evidence not established.

**Task.** Count elements strictly greater than zero, on sequences longer than the training examples. The related task is the count of elements strictly less than zero. D-040 froze this family before the scored rows. The closed grammar has 123 expressions. None match the hand-written audit, and the three constructor proposals match none. The affine fit cannot represent it, because two audit rows share a first element and have different counts. The fold class has 96 programs. `fold:gt0:inc:keep` matches the audit. On integers, `value > 0` and `value >= 1` are the same test, so the scored alphabet includes halves.

**Search.** The new search sees training rows and a seeded permutation. It does not see held-out rows. The legacy range constructor still sees its own held-out rows, because that path was frozen earlier. The budget stays 4 constructor trials. Range uses 2 of them on the candidate. The count search then examines 2 programs. The related count is attempted with whatever trials remain.

**Result.** All 20 replicates were identifiable. The candidate's held-out count acquisition is 0 of 20. The target program was examined on 0 of 20 replicates. Its closest permutation index was 4, and the search only reached index 1. The count origin is `search_failed` on 20 of 20. Retention, generalization, and transfer of the count are 0 of 20. The related-task origin is `budget_exhausted` on 20 of 20. No matched arm acquired the count. Self-approval examined 3 programs, because it stopped the range menu on the first training fit, and it still rejected every examined fold on training. Wall time was 0.108 seconds. Process time was 0.109 seconds. Resident memory of the whole process was 216,137,728 bytes. No GPU library was loaded.

**What did not fail.** The candidate still constructed `range` on 20 of 20 replicates, found `min` on 20 of 20, and kept the first affine relationship on 20 of 20. Those are the first milestone's contrasts. The stored advantage claims are only those older contrasts. There is no advantage claim for the new count.

**Reading.** The closed constructor cannot express this family, and a uniform draw of two programs from a class of 96 did not find the one that does. That is a search-budget result. It is not a biological mechanism and it is not an accepted architecture.

## E265 — adaptive program construction

**Status.** One run. Not accepted. Not installed. E264 was not modified. Result SHA-256 `4e5625e3eea79f24deb043ab644b5794e629ab1fde259b33f2cfa7679334fa95`, 258553 bytes. A second `adaptive-round` refuses. The first attempt aborted before writing because a budget-exhausted report had no `stopped` field. The comparison rule was not changed.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence not established. Biological correspondence not established. Architectural evidence not established.

**Question.** D-042 asked whether a different construction strategy can discover the same count inside four incremental trials. Historical setup trials are recorded separately and are not charged to one arm only. The declared cap stays 4.

**Result.** All 20 replicates were identifiable. Held-out acquisition was 1 of 20 for original allocation, 2 of 20 for targeted fold search, and 20 of 20 for example-driven synthesis. Retention and longer sequences matched those counts. The related negative count was acquired on 0, 0, and 11 of 20. Original allocation used all four incremental trials on every replicate, so the related task was `budget_exhaustion` on 20 of 20. Targeted fold search acquired the count only when the target was among the four examined programs. Example-driven synthesis read training rows only, emitted four threshold programs, and retained `threshold:count:gt:0` on 18 replicates and `threshold:count:gt:0.25` on 2. Those two predicates agree on this alphabet. The related misses were 4 replicates with no incremental trial left and 5 replicates whose direction probe chose `gt`.

**What did not fail.** Every arm kept `range`, `min`, and the first affine relationship on 20 of 20. Historical constructor trials were 2. No arm spent more than 4 incremental trials. Wall time was 0.058 seconds. Process time was 0.0625 seconds. Resident memory of the whole process was 219,774,976 bytes. No GPU library was loaded.

**Abstraction.** The count schema was selected for both tasks. It was not installed. The grammar supplied iteration, predicate evaluation, conditional execution, and accumulation. No retained program composed `range` or `min`.

**Reading.** Example-driven synthesis made better use of the four-trial cap on this family. That is a search comparison. It is not an accepted architecture and it is not general intelligence.

## E266 — reusable computational abstractions

**Status.** One run. Not accepted. Not installed. E264 and E265 were not modified. Result SHA-256 `68ad4fc7b631806a4c8fcbbc5f313f49615b2d61f298c6eaeff91be30a39d675`, 1522619 bytes. A second `abstraction-round` refuses.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence not established. Biological correspondence not established. Architectural evidence not established.

**Question.** D-044 asked whether anti-unifying retained source programs would make later tasks cheaper or more reliable than fresh synthesis under the same four trials per task. The class cap stays 4. The counter is reset before each task, so the declared maximum is 24 incremental executions. Historical setup trials stay separate.

**Family.** Count values greater than 0, count values less than 0, count values greater than 0.25, count values strictly inside (-0.1, 0.3), sum values greater than 0.25, and a new sample of the first count. The sum uses 0.25 because a zero-threshold sum matches a -0.1 threshold on the main alphabet. The shifted distribution places probes, including -0.05, 0.05, 0.2, and 0.27, that the training alphabet does not contain.

**Abstractions.** Eighteen replicates retained both source counts at pivot 0. All 18 proposals were accepted, with direction as the only hole and savings 2. Their instantiations are those two programs and no others. Two replicates had fewer than two retained sources. Those proposals were rejected, kept, and followed by fresh synthesis. No abstraction was installed.

**Result.** Later successes were 42 for fresh synthesis, 19 for exact retrieval, 24 for learned abstraction, and 0 for no expansion. Fresh synthesis acquired the new count on 20 of 20 and the sum on 19 of 20. It acquired the repeated count on 3 of 20 and hit the procedure cap on the other 17. Exact retrieval acquired only the repeated count, on 19 of 20. On the 18 accepted-abstraction replicates, learned abstraction matched exact retrieval exactly: 18 repeated counts, 134 later trials, and no new threshold, interval, or sum. Its two extra new-task successes are the fallback replicates. The registered rule therefore does not call the abstraction an improvement over fresh synthesis. The arm-level advantage over exact retrieval is those fallback replicates, not a new abstraction. The interval was outside every searched list.

**What did not fail.** Every arm kept `range`, `min`, and the first affine relationship on 20 of 20. Every program that was acquired also passed the longer sequences and the shifted distribution. Wall time was 0.190 seconds. Process time was 0.172 seconds. Abstraction formation across all replicates took 0.000424 seconds. Resident memory of the whole process was 222,167,040 bytes. No GPU library was loaded.

**Reading.** Reuse makes the same count available again. A library that freezes pivot 0 does not make a different threshold, an interval, or a sum easier to acquire. Fresh synthesis still reaches the new single-threshold tasks, and the procedure cap then blocks another stored copy of the original count. A compact library is not an accepted architecture.

## E267 — integrated capability development

**Status.** One run. Not accepted. Not installed. E266 was not modified. The E266 abstraction was not installed. Result SHA-256 `1dfc08ca488f6f94a158ba6e889370e439bf7580d18f04d9dc332bfec4a602e8`, 881627 bytes. A second `integrated-round` refuses.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence not established. Biological correspondence not established. Architectural evidence not established.

**Question.** D-046 asked whether persistent memory, procedure retrieval, constructive learning, and multi-step coordination together solve more scored problems than matched arms that lack one of those mechanisms. The class cap stays 4. The counter is reset before each problem, so the declared maximum is 40 incremental executions. Historical setup trials stay separate.

**Bench.** Three objects, a visible gate, and one event that replaces the marked reading after a checkpoint. Two problems are exposure. Eight are scored. The unfamiliar problem has four readings from the shifted alphabet and no training rows. The controller selects a stored procedure only for the gate that approved it.

**Arms.** Fresh restores the setup snapshot before every problem and may construct. Retrieval keeps episodes and procedures and cannot construct after setup. Session construction keeps a procedure until the next break. Full keeps episodes and constructed procedures across both breaks.

**Result.** Scored successes of 160 were 20, 40, 60, and 160. Scored constructor trials were 52, 0, 52, and 52. Exposure successes were 20, 0, 40, and 40. Fresh's only scored success is the below-count training problem. Retrieval's only scored successes are the checkpoint recall and the minimum that uses it, with zero constructor trials. Session construction acquires the below-count, reuses it, and composes the stored affine inside the same session, then loses the procedure and the checkpoint at the second break. Full completes every scored problem, including the length-4 shifted problem, by retrieving the below-count. On the below training problem the controller constructed `threshold:count:lt:0` and skipped the stored above procedure.

**What did not fail.** Every arm kept `range`, `min`, and the first affine relationship on 20 of 20. Historical constructor trials were 2. Full used the same 52 scored trials as fresh. Wall time was 0.168 seconds. Process time was 0.047 seconds. Resident memory of the whole process was 224,194,560 bytes. The driver memory counter did not change. No GPU buffer was allocated.

**Reading.** The four mechanisms are individually necessary for the tasks that name them, on this bench, at the same trial count. This is coordination of persistence, retrieval, construction, and a two-step composition. It is not learning-to-learn in the E266 sense, and it does not show a new abstraction. The registered improvement flags are the ablation difference required by D-046. `architecture_improvement_claimed` is false. A stored procedure is keyed to one gate. A higher count on this bench is not an accepted architecture.

## E268 — context-general procedural retrieval and transfer

**Status.** One run. Not accepted. Not installed. E266 and E267 were not modified. The E266 abstraction was not installed. Result SHA-256 `c1956cf40038e5ad61e7747a01c0ab54f788508d2b3c7e71ceb7e23808704e3e`, 1413469 bytes. A second `transfer-round` refuses.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence not established. Biological correspondence not established. Architectural evidence not established.

**Question.** D-048 asked whether a stored procedure can be selected by its schema, direction, and pivot when the context name changes. The class cap stays 4. The counter is reset before each problem. Historical setup trials stay separate. Constructor trials, coordinator steps, memory operations, and process time are reported as separate quantities.

**Grammar.** The training-only proposer emits one threshold, as a count or a sum, in one direction, at one of at most four pivots taken from zero and the training rows. The scored families are a threshold count that proposer can reach, that count composed with the stored affine, and a tagged checkpoint recall. A threshold sum is in the proposer and was not scored. An open interval, an inclusive bound, an unspecified pivot, and a learned maximum are outside the proposer. No program was added for them. The primitive maximum stayed unused. The request is a retrieval query. Construction does not read it.

**Arms.** Exact-key and contextual both keep procedures and construct only during exposure. Exact-key reads the context name. Contextual reads the descriptor. Contextual construction may also construct on scored problems. Fresh restores the setup before every problem and may construct. All four use the same solver. Setup is the existing affine fit, `range`, and `min`.

**Result.** Stream 268, 20 identifiable replicates, worst draw attempt 0. Retrieval successes of 120 were 20, 120, 120, and 0. Construction successes of 40 were 0, 0, 40, and 20. Recall successes of 20 were 20, 20, 20, and 0. Scored successes of 180 were 40, 140, 180, and 20. Incorrect applications were 60, 20, 20, and 0. Trap abstentions of 100 were 60, 80, 80, and 100. Scored constructor trials were 0, 0, 45, and 45. Exposure successes were 40 and exposure trials were 104 on every arm. Incremental constructor executions were 104, 104, 149, and 149. Coordinator steps were 820, 820, 880, and 660. Memory reads were 360, 580, 660, and 80. Memory writes were 80, 80, 100, and 60. Evaluations were 144, 144, 209, and 209. The stream-2689 registration check in D-048 had the same success counts and 50 scored trials on the constructing arms. The generator was not changed.

**Transfer.** Contextual applied `threshold:count:gt:0` under the renamed north context and `threshold:count:lt:0` under the renamed south context, on the north name whose request is the south count, in the composition with the stored affine, and on the length-4 shifted sample. Parameter match was true on those four tasks, 20 of 20. Exact-key acquired only the original north context among the retrieval tasks and missed every renamed context. On the misleading name, the inclusive bound, and the missing pivot it applied the north procedure. Those are its 60 incorrect applications.

**Construction and the lying request.** Contextual did not bind pivot 0.25. Contextual construction stored `threshold:count:gt:0.25` from the training rows and reused it after the break under a new name, 20 of 20. The training problem used 1, 2, 3, or 4 trials on 6, 7, 3, and 4 replicates. Fresh acquired that training problem and lost the procedure at the next problem. On the lying request, contextual and contextual construction applied `threshold:count:gt:0` because the request matches that descriptor and the problem has no training rows. The secret labels are the south count. That is an incorrect application on 20 of 20. Fresh abstained. The registered rule therefore does not call contextual construction an improvement over fresh: more scored successes arrived together with more incorrect applications. The flags against exact-key and against contextual retrieval are `more_successes`. `architecture_improvement_claimed` is false.

**Traps and failures.** Contextual abstained on the open interval, the inclusive bound, the missing pivot, and the maximum. Exact-key abstained on the lying request, the interval, and the maximum, because those context names had no stored key. Fresh abstained on every trap and recorded `missing_episode` on the recall. The recorded classes on this stream are acquired, exact-key miss, incorrect reuse, unbound parameter, correct abstention, and missing episode. No replicate recorded validation failure, search failure, procedure cap, budget exhaustion, applicability rejection, incorrect composition, or a step-budget stop.

**Coordination, reported separately.** On 20 identifiable E267-compatible draws, the frozen E267 controller and a fixed retrieve-count-emit schedule both reused the above-gate count. The frozen controller also composed that count with the stored affine and recalled the checkpoint. The fixed schedule did neither. Its trace is `fixed_schedule`, `retrieve`, `apply_count`, `emit`. The block is not in the retrieval score. The fixed path is a different schedule on those three tasks. It does not isolate coordination inside the published E267 arms. Those arms still varied persistence, construction, and episode storage, and their equal constructor trials were not equal coordinator steps.

**What did not fail.** Every arm kept `range`, `min`, and the first affine relationship on 20 of 20. Historical constructor trials were 2. Final procedure counters were 6, 6, 7, and 7. Final episode counters were 21, 21, 21, and 19. The procedure counter is not refunded when fresh clears the registry. Wall time was 0.159 seconds. Process time was 0.125 seconds. Resident memory of the whole process was 228,024,320 bytes. The driver memory counter did not change. No GPU buffer was allocated. The stored cost figure, 694,444 ns, divides that whole-run process time by contextual construction's 180 scored successes. It is not that arm's exclusive cost. Exact-key and contextual used the same 0 scored trials and the same 820 coordinator steps, with 360 and 580 memory reads.

**Reading.** The controller can reuse an approved count when the request states the same schema, direction, and pivot, including under a new name. It can construct one new pivot from training rows and keep it across a break. It also applies a request that names a stored procedure when nothing in the problem contradicts that request before execution. That is the lying-request cost, and it is why the largest scored count is not an improvement over fresh under the rule frozen in D-048. The checkpoint remains a stored tag. This run does not show learned chunking, reconstructive memory, or capacity scaling. A higher count on this bench is not an accepted architecture.

**Next step.** The following experiment should ask whether a matching request can be refused when the observations do not confirm it. That check stays separate from the request text. The class caps stay as they are. Interval and inclusive programs are not added in order to score those traps. E266 stays closed.

## E269 — evidence-gated procedural invocation

**Status.** One run. Not accepted. Not installed. E266 and E268 were not modified. The E266 abstraction was not called. Result SHA-256 `c0b8fae636b30fc0b31fc27406a95973177abb4d70c35e7373e8eb2f60a4cf0b`, 376683 bytes. A second `evidence-round` refuses.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence not established. Biological correspondence not established. Architectural evidence not established.

**Question.** D-050 asked whether a stored count can be withheld when the request matches it and an independent observation does not support the approval contract. The class cap stays 4. Construction is disabled on the scored problems. The verifier does not receive the request or the hidden count label.

**Contract.** The clauses are finite inputs, the approval instrument, the approval seal, an observation epoch inside the approval epoch plus a horizon of 1, and agreement when a second record is present. The contract does not restate the count, the direction, or the pivot. The stored program `threshold:count:gt:0` was fit from exposure rows. The contract was copied from the exposure observation. Nothing in it was learned from the scored observations.

**Evidence limit.** These observations do not say which operation the situation requires. A side diagnostic keeps the supporting record and scores the execution against a hidden below-count. The gated arm accepts, the execution matches the stored count, and it does not answer that hidden label. That case is outside the primary score. No answer-bearing field was added.

**Arms.** Frozen contextual retrieval is the E268 path with construction off. Evidence-gated retrieval uses the same descriptor match and then the verifier. The shuffled arm rotates the observation records across the four conditions and leaves the request unchanged. Exposure may construct the one count. Scored problems may not.

**Result.** Stream 269, 20 identifiable replicates, worst draw attempt 0. On 80 primary cases, frozen contextual recorded 20 correct acceptances and 60 false acceptances, executed all 80, and solved 20 tasks. Evidence-gated retrieval recorded 20 correct acceptances, 20 correct refusals, 20 correct abstentions, and 20 conflict abstentions. It executed 20, solved 40 tasks, and made 0 false acceptances and 0 false refusals. The shuffled arm made 20 false acceptances, 20 false refusals, and 0 task solutions. Scored constructor trials were 0 on every arm. Exposure successes were 20 and exposure trials were 56 on every arm. The stream-2699 registration check in D-050 had the same decision counts and 47 exposure trials. The generator was not changed.

**Decisions.** Support was accepted by both scored arms, and the execution matched `threshold:count:gt:0`, 20 of 20. Contradict was accepted by the frozen arm and refused by the gated arm as a stale observation, 20 of 20. Insufficient evidence was accepted by the frozen arm and abstained by the gated arm, 20 of 20. Conflict was accepted by the frozen arm and abstained by the gated arm, 20 of 20. Abstention is not a solved task. A refusal counts as the solved task only on the contradictory condition. Coverage was 1.0, 0.25, and 0.25. Selective accuracy among executed cases was 1.0. The frozen arm's mathematical matches include its false acceptances.

**Control.** The shuffled full outcome matched the attached record on 80 of 80 and the nominal condition on 0 of 80. The decision alone agreed with the nominal condition on 20 of 80, because an insufficient case that received a conflicting record still abstains. That arm is not in the improvement comparison. The registered relation is `fewer_false_acceptances`. `architecture_improvement_claimed` is false.

**Failures, kept separate.** The gated primary classes are correct acceptance, correct refusal, correct abstention, and evidence conflict. Candidate-not-found, provenance failure, integrity failure, an incomplete contract, and a verification defect are 0 on those rows. A never-stored direction is `candidate_not_found` and does not execute. That row is outside the primary score. The unit checks cover a bad seal and a wrong instrument. Those were not the official contradictory condition.

**What did not fail.** Every arm kept `range`, `min`, and the first affine relationship on 20 of 20. Historical constructor trials were 2. Final procedure counters were 5 and final episode counters were 19. Wall time was 0.080 seconds. Process time was 0.031 seconds. Resident memory of the whole process was 230,428,672 bytes. The driver memory counter did not change. No GPU buffer was allocated. The stored cost figure, 390,625 ns, divides that whole-run process time by the gated arm's 80 correctly handled decisions. It is not that arm's exclusive cost. Memory writes and candidate evaluations were not recorded as separate counters. Coordinator steps were 240, 260, and 260. Memory reads were 160 on every arm. Equal constructor trials are not equal work.

**Reading.** Descriptor match finds the stored count. The evidence check decides whether the approval circumstances hold. On this bench the check refuses a stale record, abstains when the record is missing or in conflict, and still executes when the record supports the contract, including when a hidden label names the other count. The calculation can be the stored count and still fail to answer that hidden task. This is not truth verification, not general reasoning, and not an accepted architecture.

**Next step.** The next observation should say whether the approved circumstances are the ones the situation requires. It must not be the request and it must not be the scorer's hidden label. Do not add a retrieval key that carries that answer. Leave the class caps unchanged. Leave the controller uninstalled.

## E270 — evidence-grounded task relevance

**Status.** One run. Not accepted. Not installed. E269 was not modified. The earlier abstraction step was not called. Result SHA-256 `ff45de7bd607607fb4c711d4b72b1948d95b5176961e52b2671d3b43b3d3c3fb`, 439767 bytes. A second `objective-round` refuses.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence not established. Biological correspondence not established. Architectural evidence not established.

**Question.** D-053 asked whether an applicable stored count is appropriate for the situation when the only new information is an independent reference and a setpoint. The class cap stays 4. Construction is disabled on the scored problems. The new check does not receive the task text or a field that names the operation.

**Rule.** The setpoint is 0. A reference above it matches the stored above-count. A reference below it does not. Equality, a missing reference, or two references on opposite sides establish no single side. The policy sentence states that rule and is not parsed. The stored program `threshold:count:gt:0` was fit from exposure rows. The fact packet does not name it.

**Arms.** The frozen arm is the E269 gate with a supporting applicability record on every primary case and no objective check. The objective-grounded arm runs that gate and then the side check. The shuffled arm rotates only the fact packets. Exposure may construct the one count. Scored problems may not. A failed applicability decision is not replaced.

**Result.** Stream 270, 20 identifiable replicates, worst draw attempt 0. The frozen gate recorded 20 correct acceptances and 60 false acceptances, executed all 80, and solved 20 tasks. The grounded arm recorded 20 correct acceptances, 20 correct refusals, 20 correct abstentions, and 20 conflict abstentions. It executed 20, solved 40 tasks, and made 0 false acceptances and 0 false refusals. The shuffled arm made 20 false acceptances, 20 false refusals, and 0 task solutions. Scored constructor trials were 0. Exposure successes were 20 and exposure trials were 48 on every arm. The stream-2709 registration check in D-053 had the same decision counts and 44 exposure trials. The generator was not changed.

**Decisions.** Support was accepted by the frozen gate and the grounded arm, and the execution matched `threshold:count:gt:0`, 20 of 20. A reference below the setpoint was accepted by the frozen gate and refused by the grounded arm, 20 of 20. A missing reference was accepted by the frozen gate and abstained by the grounded arm, 20 of 20. Opposite references were accepted by the frozen gate and abstained by the grounded arm, 20 of 20. Abstention is not a solved task. A refusal counts as the solved task only on the contradictory condition. Coverage was 1.0, 0.25, and 0.25. Selective accuracy among executed cases was 1.0. On the shuffled arm that figure includes 20 executions that were false acceptances under the nominal condition. Those 20 were mathematically the stored count.

**Control.** The shuffled full outcome matched the attached facts on 80 of 80 and the nominal condition on 0 of 80. The decision alone agreed with the nominal condition on 20 of 80, because a missing reference that received opposite references still abstains. That arm is not in the improvement comparison. The registered relation is `fewer_incorrect_acceptances`. `architecture_improvement_claimed` is false.

**Stale diagnostic.** Outside the primary score, the applicability record was stale and the reference stayed above the setpoint. Every arm refused and did not execute, 20 of 20. The objective controller did not consult the facts after the contract failed. A separate call returned `objective_supported`. The failed contract was not overridden. A request for the never-stored below-count did not execute.

**What did not fail.** Every arm kept `range`, `min`, and the first affine relationship on 20 of 20. Historical constructor trials were 2. Final procedure counters were 5 and final episode counters were 19. Wall time was 0.082 seconds. Process time was 0.031 seconds. Resident memory of the whole process was 235,528,192 bytes. The driver memory counter did not change. No GPU buffer was allocated. The stored cost figure, 390,625 ns, divides that whole-run process time by the grounded arm's 80 correctly handled decisions. It is not that arm's exclusive cost. Coordinator steps were 320, 340, and 340. Memory reads were 160 on every arm. Exposure evaluations were 68 and exposure memory writes were 20. Scored problems did not add a separate memory-write counter.

**Reading.** The frozen gate runs the stored count whenever the applicability record supports the contract. The side check agrees only when the reference is on that count's side of the setpoint. The rule was written in advance. Refusing the stored count is not the same as performing the other count. This is not general objective reasoning and not an accepted architecture.

**Next step.** Ask whether the same facts can select or construct the count on the indicated side when more than one procedure can be stored, without a field that names the operation, and without counting a refusal as if the other count had been performed. Leave the class caps unchanged. Leave the controller uninstalled.

## E271 — selection and construction of two counts

**Status.** One run. Not accepted. Not installed. E270 was not modified. The earlier abstraction step was not called. Result SHA-256 `a483a1cada22eb625147b63029f62c50c7d1af0c1594f00cc47e441239b54fab`, 1186723 bytes. A second `capability-round` refuses.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence not established. Biological correspondence not established. Architectural evidence not established.

**Question.** D-055 asks two questions and scores them apart. Can independent facts select between a stored above-count and a stored below-count when the request does not name either one? When one of those counts is missing, can separate training rows support construction and later use? A handled refusal is not a completed count. D-055 also records that E270's published task-solution count of 40 included 20 executions and 20 refusals. That published field was not rewritten.

**Rule.** The setpoint stays 0. The policy sentence is the E270 sentence and is not parsed. Probe labels count values on the same numeric side as the reference. The selector keeps the one stored callable that matches those labels. It does not receive the request and it does not use a direction name as a key. Empty training does not call the proposer.

**Part A result.** Stream 271, 20 identifiable replicates, worst draw attempt 0, 100 primary cases an arm. The frozen arm completed 20 above-counts and 0 below-counts, and its 20 below-setpoint cases were one-procedure refusals. The descriptor baseline executed 0. The fact selector completed 20 above-counts and 20 below-counts, with 0 incorrect executions and 100 handled decisions. The shuffled arm completed 0 nominal tasks, recorded 40 nominal incorrect executions, and matched the attached facts on 100 of 100. Nominal handled decisions were 20, the collision between a missing reference and a reference at the setpoint. Scored trials were 0. Exposure trials were 48 on the frozen arm and 93 on the two-count arms. Stream 2719 had 43 and 99. The generator was not changed.

**Part B result.** 80 cases an arm. Retrieval-only executed 0. Grounded construction completed 40 missing-count tasks, approved 40, reused 40 after the session break, and matched a second sequence on 40. Empty-training executions were 0. Scored trials were 90 and exposure trials were 194. Fresh construction completed 40 with 0 exposure trials and 90 scored trials. The two relations are `more_completed_tasks_without_more_incorrect_executions` and `more_completed_missing_tasks`. Both flags are true. They are not one score. `architecture_improvement_claimed` is false.

**Diagnostics.** Outside the primary scores, a stale applicability record was a refusal and the facts were not consulted, 20 of 20, on the frozen arm, the selector, and the shuffled arm. A fixed label that matches the above-count did not change the selector's two sided executions, 20 of 20. A non-numeric reading abstained without execution, 20 of 20.

**What did not fail.** Every arm kept `range`, `min`, and the first affine relationship on 20 of 20. Historical constructor trials were 2. Part A ended at 19 episodes and 0 constructor trials. Wall time was 0.161 seconds. Process time was 0.109 seconds. Resident memory was 239,480,832 bytes. The driver memory counter moved from 1181 MiB to 1169 MiB. `gpu_used` is false. Each reported cost, 2,734,375 ns, divides the whole-run process time by 40 completed tasks. Those equal quotients are not exclusive costs and are not equal work.

**Reading.** The selector executes the stored count on the indicated side, including the below-count the frozen arm only refuses. Construction adds a missing count from training rows when those rows exist. The probes and the side rule were written in advance. The session break does not clear a persistent procedure. This is not general semantic understanding and not an accepted architecture.

**Next step.** Ask whether the same facts still select or construct a count when the setpoint is not fixed at 0, or when the required behavior is outside these two counts, without a field that names the operation. Do not count a refusal as a completed task.

## E272 — variable-setpoint selection and construction

**Status.** One run. Not accepted. Not installed. E271 was not modified. The closed grammar was not expanded. The earlier abstraction step was not called. Result SHA-256 `85a567cb78ea0253a10a3535bb3ca0b2e6885f698e94436a2c096baf3d8c2123`, 8626932 bytes. A second `setpoint-round` refuses.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence not established. Biological correspondence not established. Architectural evidence not established.

**Question.** D-057 asks whether the E271 mechanisms still work when the setpoint is not zero. Part A asks whether independent numeric facts can select the strict count on the same side of an unfamiliar setpoint. Part B asks whether training rows can support construction of that missing count. The scores are not added. Generic parameter binding was inspected first and was not supported. `threshold:count:gt:0.25` remains a pivot baked into a name. The new mechanism is isolated in the experimental prototype.

**Rule.** The policy sentence is the E270 sentence and is not parsed. The selector does not receive the request and does not use a direction name as a key. Held-out setpoints are 1.25, 0.05, 8.4, and −4.0. Known stored pivots are 0.5 and −1.5. The declared edge 2.0 is not retained, because the procedure cap is full. Empty training does not call the proposer. The session break does not clear a persistent procedure.

**Part A result.** Stream 272, 20 identifiable replicates, worst draw attempt 0, 600 primary cases an arm. Parameter binding completed 240 tasks, 120 above and 120 below, including 160 on held-out setpoints, with 0 incorrect executions and 0 scored trials. The frozen E271 arm completed 0 and executed 20 incorrect thresholds, all the near-zero above alias of the unmodified probes. Exact-parameter retrieval completed 80, all on the two known pivots, and recorded 160 unavailable decisions on held-out sided cases. The shuffled arm matched the attached facts on 600 of 600, completed 0 nominal tasks, and handled 120 nominal decisions. Those 120 are the collision between an equal reference and a missing reference. Stream 2729 had the same decision counts. The generator was not changed.

**Part B result.** 600 cases an arm. Retrieval-only completed 0 missing tasks and executed 120 already stored procedures. Parameterized construction completed 240 missing tasks, 160 of them held out, approved 240, reused 240 after the session break, and matched the later sequence on 240. Empty-training executions were 0. Wrong-pivot executions were 0. Scored trials were 720. Fresh construction completed 360 missing tasks with 960 scored trials. Fresh is not part of the comparison. The two relations are `more_heldout_tasks_without_more_incorrect_executions` and `more_heldout_missing_tasks`. Both flags are true. They are not one score. `architecture_improvement_claimed` is false.

**Diagnostics.** Outside the primary scores, a stale applicability record was a refusal and the facts were not consulted, 20 of 20, on every Part A arm. The binding diagnostic did not pass the stored misleading request into the selector. A non-numeric reading abstained without execution, 20 of 20.

**What did not fail.** Every arm kept `range`, `min`, and the first affine relationship on 20 of 20. Historical constructor trials were 2. Class caps stayed in place. Wall time was 0.432 seconds. Process time was 0.375 seconds. Resident memory was 249,987,072 bytes. The driver memory counter moved from 1144 MiB to 1149 MiB. `gpu_used` is false. Each reported cost, 1,562,500 ns, divides the whole-run process time by 240 completed tasks. Those equal quotients are not exclusive costs and are not equal work.

**Reading.** Binding can use an observed nonzero setpoint as the threshold of an existing strict count, including setpoints that were not stored. Construction can add that count when the training rows identify one direction. The frozen zero-pivot procedures do not transfer, and at 0.05 the above-count aliases the zero pivot. A closed-over pivot is not a free parameter. This is not general semantic understanding and not an accepted architecture.

**Next step.** Ask whether the architecture can select or acquire a behavior outside these two counts. A thresholded sum is already in the proposer and has not been scored. Do not expand the grammar for that question, and do not combine it with the setpoint result.

## E273 — thresholded-sum acquisition and retention

**Status.** One run. Not accepted. Not installed. E272 was not modified. The closed grammar was not expanded. The earlier abstraction step was not called. Result SHA-256 `ace3f23195cb12b31506250229478db9d304fc145f001432f5262e44c90eb4e5`, 981196 bytes. A second `sum-round` refuses.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence not established. Biological correspondence not established. Architectural evidence not established.

**Question.** D-059 asks whether the existing proposer can acquire a strict sum of values above 0, pass validation, retain the procedure, and reuse it on held-out rows. It does not ask the system to decide when a situation calls for a sum rather than a count. The pivot stays 0. E272's closed-over counts are not rerun. `architecture_improvement_claimed` is false.

**Rule.** The executable form adds a value only when it is strictly greater than the baked-in pivot. The scored pivot is 0. The proposer reads training rows and does not receive a procedure name. Every emitted program is examined, up to four trials. Every zero-error training fit is validated. Exactly one approval can be retained. On this alphabet a negative pivot can fit the same training rows as pivot 0. The validation separator is `(-0.1, 0.5, 0.0)`, which is outside the training alphabet. A count output is not a completed sum.

**Result.** Stream 273, 20 identifiable replicates, worst draw attempt 0, 120 sufficient held-out rows an arm. Persistent construction completed 120 sums, with 0 false executions. It found 40 training fits, approved 20, rejected 20, retained 20, and retrieved 20 after the session break. Constructor trials were 80. Fresh construction completed the same 120 sums with 80 trials and retrieved 0. Retrieval-only completed 0 and executed 0. The count control executed 120 count outputs, 38 of which matched the required number and 82 of which did not. Completed sums on that arm were 0. Empty training executed 0 rows on every arm. Sixty of the correct rows had a length outside the training lengths. Twenty contained the off-alphabet separator. Stream 2739 had the same completed-sum, trial, approval, and empty-training counts. The generator was not changed. The row-level alias count differed, and it was not retuned.

**Comparison.** The relation against retrieval-only is `more_completed_sums_without_count_substitution`. That flag is true. Fresh construction is separate. Equal completed sums and equal trials make `construction_advantage_over_fresh` false. The parts are not one score. `operation_selection_claimed` is false. `architecture_improvement_claimed` is false.

**What did not fail.** Every prefix kept `range`, `min`, and the first affine relationship, 160 of 160. Historical constructor trials were 2. Class caps stayed in place. Wall time was 0.078 seconds. Process time was 0.046875 seconds. Resident memory was 255,311,872 bytes. The driver memory counter stayed at 1169 MiB. `gpu_used` is false. Each reported cost, 390,625 ns, divides the whole-run process time by 120 completed sums. Those equal quotients are not exclusive costs and are not equal work. Persistent construction used 320 coordinator steps and 180 memory writes. Fresh construction used 300 coordinator steps and 160 memory writes.

**Reading.** The existing proposer can select this strict sum from training rows. Validation can reject a nearby pivot that the training alphabet cannot separate. The approved procedure can be stored and used after the session break, including on a value that was not in the training alphabet. Executing a stored count does not solve the sum, even on the rows where the numbers match. Fresh construction reaches the same held-out count without keeping the procedure. The template was predefined. This is not a choice between counting and summation, and it is not an accepted architecture.

**Next step.** Ask whether independent requirements can select the stored count or the stored thresholded sum. Do not combine that question with a new setpoint, and do not expand the grammar.

## E274 — objective-grounded selection between count and sum

**Status.** One run. Not accepted. Not installed. E273 was not modified. The closed grammar was not expanded. No scored task constructed a procedure. Result SHA-256 `d61fdda64a14367d66b864ee293bd9488656f4f5768012d6f688d785dba545af`, 2488388 bytes. A second `selection-round` refuses.

**Evidence labels.** Implementation verification established. Synthetic mechanism evidence not established. Biological correspondence not established. Architectural evidence not established.

**Question.** D-061 asks whether an independently generated physical record can select between the stored count and the stored thresholded sum, and whether the selected procedure then executes. The request does not name either operation. The map from an accommodation triple to a stored name was written in advance. This is a specified environment model, not unrestricted semantic understanding.

**Rule.** Eligibility remains `value > 0`. Inventory uses `(storage_position, position, one_position_each)` and requires `threshold:count:gt:0`, dimension `object`. Material uses `(material_load, kilogram, add_mass_each)` and requires `threshold:sum:gt:0`, dimension `kilogram`. Incomplete measurements, duplicate identities, missing records, contradictory records, and unknown units abstain. A stale epoch refuses. A missing stored name does not call the other procedure. A completed task needs the required procedure, a numeric match, and the matching dimension.

**Result.** Stream 274, 20 identifiable replicates, worst draw attempt 1, 280 tasks an arm. The evidence selector completed 160 tasks, 80 counts and 80 sums, with 0 incorrect executions, 100 correct abstentions, and 20 correct refusals. It followed the attached record on 280 of 280. Scored trials were 0. Fixed count completed 80 and recorded 180 incorrect executions, including 20 numerical coincidences. Fixed sum completed 80 and recorded 180 incorrect executions, including 20 numerical coincidences. The shuffled arm completed 0 nominal tasks, followed the swapped record on 280 of 280, and recorded 40 numerical coincidences. The request-only arm executed 0 and abstained on 280. Stream 2749 had the same decision counts. The generator was not changed. The worst attempt and the memory-read totals differed, and they were not retuned.

**Comparison.** The relation is `more_environment_matched_tasks_without_more_incorrect_executions`. That flag is true. The request-only arm is separate. `new_reduction_invented` is false. `general_semantic_understanding_claimed` is false. `architecture_improvement_claimed` is false. A numerical coincidence is not a completed task.

**What did not fail.** Every prefix kept `range`, `min`, and the first affine relationship, 100 of 100. Historical constructor trials were 2. Every scored arm ended at 6 procedures, 19 episodes, 2 parameter slots, 16 design rows, and 0 constructor trials. Wall time was 104,972,300 ns. Process time was 0.078125 seconds. Resident memory was 260,759,552 bytes. The driver memory counter stayed at 1085 MiB. `gpu_used` is false. The reported cost, 488,281 ns, divides the whole-run process time by 160 completed selector tasks. That quotient is not an exclusive cost.

**Reading.** The same objects and the same request produce a count or a sum according to the attached accommodation record. The shuffled record produces the other procedure, and a matching number in the wrong dimension stays incorrect. The request alone is not enough. The two procedures and the map were predefined. E273 acquired the sum. E274 does not invent a reduction and does not show that the system learned when a sum is appropriate. This is not an accepted architecture.

**Next step.** No further experiment is registered. Leave the controller uninstalled. Do not expand the grammar, and do not combine this result with a new setpoint.

## E229 — adaptive topology

**Hypothesis.** After a deleted-edge perturbation, recomputing the shortest path has a finite cost when the frozen path does not.

**Synthetic result.** Supported for that scenario. Static path `[0,1,2,3,4]` cost 4 before the cut and unavailable after edges `1-2` and `2-3` are removed. Recomputed path `[0,4]` physical cost 10. A history-restricted search misses a later shortcut of cost 2 and stays on cost 10. History is not an automatic improvement.

**Video.** `Id10_Physarum.mp4`, SHA-256 `0a50db92e7175171813b4af5c8546a44674fd4f624092d02ed37d82661d572a8`, CC BY 4.0. Rule fixed before the run: every 30th frame, at most 16 frames, 24 by 24 grid, occupancy at the 80th percentile, 4-neighbor edges, shortest path between leftmost and rightmost occupied cells. 16 frames decoded. Recomputed and frozen mean cost were both 44. Node count stayed 116. Edges went from 134 to 131. Extraction fidelity against manual labels is unmeasured. One clip, no demonstrated adaptation benefit.

**Lane table, not scored.** `XVK_N_8_13_110622.xlsx` inside the D19 zip: 1,978 rows, `Time (in sec)` from 1 to 11863, 64 columns `A1`–`H8`, values in `[0, 1]`. Routing was not run. The sheet does not say which columns are connected. See `experiments/E229/lane_table_inspection.json`. E236 later read the shipped scripts and still did not route.

## E230 — structure versus dynamics

**Status.** `deferred`. DANDI 000727 is 609.6 GB. It was not downloaded. No connectome was substituted for the missing recordings.

## E231 — lineage and leakage

**Result.** Status `executed`. A split that shares a unit or places adjacent windows of one unit on both sides is flagged. A split that keeps units wholly on one side passes. Detector check passed. Every acquired biological file is one session, one clip, or one workbook. `confirmatory_claims_allowed` is false.

## Chara traces (dataset inspection, not a new experiment id)

`1_raw_data.zip` publisher hash matched. 174 text traces parsed after skipping `__MACOSX` resource forks. 160 files whose header says `Time ( s )` and `Voltage ( V )` have median step 0.01 s, reported rate 100 Hz. Fourteen files use decimal commas and no unit header, so they have no Hz value. The overview PDF says the sign is inverted relative to the classical convention and that a KCl offset is present. Event detection was not run. The first parser missed the header; `experiments/D04/signal_report.json` is the corrected rerun. E237 repeats those rules, checks the +270 mV example against −180 mV, and still does not count events.

## Telemetry smoke

`reports/telemetry/telemetry_summary.json`. Four samples. Peak process RSS 99.2 MB. `nvidia-smi` memory.used during the smoke was 838 MiB; that is device-wide residency, and this process did not allocate a GPU buffer. GPU name RTX 5070. No inference workload. CPU package power unavailable. Power plan Balanced.
