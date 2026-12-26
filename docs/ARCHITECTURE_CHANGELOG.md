# Architecture changelog

No research hypothesis was accepted as an architecture rule.

## Kept from the dossier

- Three loops remain a hypothesis: epistemic, action, and developmental/resource.
- Modular monolith. SQLite holds records and provenance. Raw arrays stay in files.
- Action proposals do not authorize themselves. Grants expire, match the argument digest, and do not retry an unknown outcome.
- Predictions are not relabeled as observations.
- Learning candidates do not approve or activate themselves.
- Working state is a bounded list. Episodic rows keep provenance.

## What the runs changed in the implementation, not in the theory

- Acquisition logs store URLs without presigned query strings.
- The Chara reader understands a `Time ( s )` / `Voltage ( V )` header and decimal commas. It still refuses a sample rate when the header does not name seconds.
- E228's synthetic quorum is allowed to lose. The code records that loss instead of retuning the bias.
- E229 history is allowed to miss a new shortcut. The video arm records equal costs instead of calling that a win.

## Research requirement added after the first runs

`docs/CAPABILITY_EXPANSION.md` records the Capability Expansion Principle and Developmental Exploration. A measured limit locates the current state and opens a search. D-017 revises the ethics sentence: constraints govern goals and means. A legitimate goal stays ambitious inside permissible methods. A harmful outcome is redirected. No Capability Gap Manager, no self-grant, and no self-promotion was added to the runtime.

Operating intelligence and developing intelligence are named as a conceptual split. Communication is split into delivery, comprehension, corroboration, and commitment, with abstention as a real outcome. Active sensing is split into prediction, uncertainty, acquisition, and cost. Those splits are requirements for later experiments. E232 and E233 test slices of them and are not accepted design decisions.

E227 and E228 diagnostics sit beside the scored results. They do not replace those scores and they do not change the tracker or the quorum.

## Research requirement added with the E232 and E233 audits

`docs/VERIFICATION_REQUIREMENT.md` requires four checks before an architectural conclusion: biological fidelity, mathematical fidelity, implementation correctness, and experimental validity. Failure classes are recorded separately so a bug is not mistaken for a refuted idea, and a passing test is not mistaken for a faithful model.

The E232 and E233 audits matched the scored implementations and did not change them. The biological reference is `docs/BIOLOGICAL_REFERENCE_E232_E233.md`. Source inspection through the local GitHub, Hugging Face, and Kaggle CLIs is described in `docs/SOURCE_DISCOVERY.md`. The discovery registry does not download, upload, or approve an experiment. No new controller was added.

## Reference models E238 and E239

`src/aia_research/reference_models.py` adds two simulations. They do not import the E232 or E233 functions. `python -m aia_research reference-models` writes their result files and stops if the E227, E228, E232, or E233 result bytes change. Information acquisition, processing, and control are named as responsibilities inside the existing three loops. No fourth loop, no weight, and no scored policy was added. D-024 records the one frozen run. Neither result is an accepted architecture.

## Evidence labels and the capability sequence

Reported results now carry implementation verification, synthetic mechanism evidence, biological correspondence, and architectural evidence as separate labels. RQ-002 asks whether representing relationships between information-producing processes improves performance. It is not a module. E234 and E235 are synthetic comparisons written by `capability-sequence`. They do not replace E226, and they do not grant a learning candidate the right to approve itself.

## Generalization and follow-ups, not installed

`extend-experiments` writes E236, E237, and E240 through E243. It stops if the E226, E227, E228, E229, E232, E233, E234, E235, E238, or E239 result bytes change. E240 does not replace the runtime memory. E241 does not let a learning candidate approve itself. E242 does not edit the E238 scout model. E243 does not edit the E233 or E239 filters. No fourth loop and no master loop were added. RQ-002 remains a question. D-026 records the one frozen run.

## Condition round E244–E251

`condition-round` writes E244 through E250 and refuses if any of those result files already exist. `inhibition-round` writes E251 and refuses a second write. Both writers snapshot the earlier result bytes. E244 runs the RQ-002 comparison and does not add a loop. E245 does not add stop signals. E251 compares none, indiscriminate, and targeted inhibition on the E245 schedules and does not install any of them. E246 does not edit the E233 or E239 filters. E247 does not replace the runtime memory. E248 does not let a search approve itself. E249 does not invent lane edges. E250 does not count events or rewrite stored voltages. No fourth loop and no master loop were added. Nothing from this round is accepted as architecture. D-027 records the measured outcomes.

## Baseline round E252–E256

`baseline-round` writes E252 through E256 and refuses if any of those result files already exist. It snapshots E226 through E251. E252 repeats the RQ-002 comparison with abstention-aware metrics and with missing and misleading provenance. It does not add a loop and does not install a coordinator. E253 crosses the existing inhibition arms with separate site conditions and does not retune them. E254 audits the collapsed particle update and compares particle counts. It does not edit the E246 slope estimate. E255 adds a training-label baseline and does not replace the runtime memory. E256 reports residual autocorrelation and does not invent lane edges or rewrite stored voltages. No fourth loop and no master loop were added. Nothing from this round is accepted as architecture. D-028 records the measured outcomes.

## Requirements after E252–E256

D-029 adds no module and no command. It records three achievements: a better measurement, a better decision under costs declared in advance, and a capability used on another task. Provenance is evidence about evidence. Five concerns — information content, information relationships, temporal structure, decision value, and capability development — are named inside the existing three loops. RQ-003 is registered and not implemented. E257 through E261 are proposed follow-ups and have no result files. No fourth loop was added. No coordinator, filter, memory, or inhibition parameter was installed or retuned.

D-030 does not add a command or a result. It refines the unrun proposals. A consistent fabricated provenance history is classified as unverified. More particles approximate the posterior they were given and do not repair a wrong observation model. Equal-site accuracy among moves is excluded from the E260 ranking. Lane dependence is tested against a surrogate and is not an edge. A claim of improvement names the concern, the conditions, and the cost. No universal combiner is added.

`integrity-round` writes E257 once and refuses a second write. It snapshots E226 through E256. E257 compares a signed provenance account with injected faults. The detector is not wired into the runtime. A supported label is not treated as truth, and a consistent fabricated history without an independent check stays unverified. No coordinator, combiner, filter, memory, or stop-rate change is installed. D-031 records the run.

`combination-round` writes E258 once and refuses a second write. It snapshots E226 through E257. E258 scores a training-only mixture of a class prior and an ordered temporal model against prior-only, temporal-only, and shuffled controls, including a class-prior shift and a temporal-rule shift. The mixture is not wired into the runtime. D-032 records the run. At that decision, E259 through E261 had no result files. The architecture was unchanged.

`estimator-round` writes E259 once and refuses a second write. It snapshots E226 through E258. E259 scores the existing collapsed and carried updates at 32, 128, and 512 particles against the existing scalar Kalman update. The matched cell is linear-Gaussian, and on that cell the Kalman posterior is the generating-process posterior. The shared wrong-noise cell runs both estimators at observation standard deviation 0.50 while the data are generated at 0.12. Agreement with that Kalman filter is approximation quality. The collapsed update redraws each step and does not resample. The carried update is a bootstrap filter with systematic resampling on every step. Neither update receives the hidden state. The filter is not installed. D-033 records the run. At that decision, E260 and E261 had no result files. The architecture was unchanged.

`commitment-round` writes E260 once and refuses a second write. It snapshots E226 through E259. E260 calls the existing scheduled scout trial at stop rate 0.30. It scores commitment, deadlock resolution, quality conditional on a move, and timing on four declared site conditions. Equal-site accuracy does not rank the arms. The late site is a timing result. The stop rule does not receive an index of the better site. Inhibition is not installed. D-034 records the run. At that decision, E261 had no result file. A later effective-sample-size-gated resampling comparison is not part of this command. The architecture is unchanged.

`dependence-round` writes E261 once and refuses a second write. It snapshots E226 through E260 and the D19 zip. E261 measures within-lane persistence, contemporaneous and lagged cross-lane correlation, and the same dependence after the E256 adjustment, against circular-shift and permutation controls declared before the pairwise scores. Benjamini-Hochberg at q=0.05 is the correction. The summary means exceed the circular-shift null. The pairwise map does not reject at the declared draw resolution. Angle stays a label. No edge and no route are written. The shared-driver limitation is stored. Nothing is installed. D-035 records the run. The architecture is unchanged.

D-036 adds no command and no result. It registers E262, a comparison among an independent lane model, a shared field of rank 1 or 2, a ridge pairwise model, and a hybrid of the field and residual coupling. A shared dynamic representation is named as a research idea and is not added to the runtime. No graph, route, filter, combiner, inhibition, or fourth loop is installed.

`field-round` writes E262 once and refuses a second write. It snapshots E226 through E261, the D19 zip, and the closed v0.1 and v0.2 archives. The synthetic gate does not separate the registered generators. Biological scores are stored as descriptive prediction results and are not a mechanism claim. Nothing is installed. D-037 records the run. The architecture is unchanged.

D-038 keeps that result and states the governing objective. Research and architecture are parallel tracks. The three loops remain a scaffold. `diagnostic-round` writes E263 once. E263 does not load the biological series and does not install a field. `prototypes/architecture_alpha/` is a separate candidate. Its milestone is a synthetic comparison among local parameters, retrieval, session-local learning, and declared ablations. A passing comparison is not an accepted architecture and is not installed in the runtime. D-039 records the E263 run.

`constructive-round` writes E264 once. The candidate searches a finite fold class with training rows only, inside the same 4-trial budget. The count family is outside the closed grammar. The search did not acquire it. Nothing is installed. D-041 records the run. The three loops remain a scaffold.

`adaptive-round` writes E265 once. Three strategies share the same setup and then receive four incremental trials. Historical trials stay in the ledger and do not raise the declared cap. Example-driven synthesis acquires the count more often than the original allocation or a four-program fold draw. The threshold grammar is not installed. D-043 records the run. The three loops remain a scaffold.

`abstraction-round` writes E266 once. Four arms share the setup. Each later task has its own four trials, declared in advance as at most 24 incremental executions. One anti-unification step may propose an abstraction from retained source programs. On the replicates where that proposal was accepted, it tied exact retrieval and did not make a new threshold, an interval, or a sum easier to acquire. The abstraction is not installed. D-045 records the run. The three loops remain a scaffold.

`integrated-round` writes E267 once. One controller coordinates a task state, a checkpoint episode, gate-keyed procedure retrieval, the existing constructor, held-out approval, and a six-step trace. Four arms differ by persistence scope, whether construction stays available, and whether episodes are stored. On this bench the full arm completed every scored problem and the ablations did not. Nothing is installed. D-047 records the run. The three loops remain a scaffold.

`transfer-round` writes E268 once. A descriptor records the schema, direction, and pivot of an approved program. Exact-key retrieval still reads the context name. Contextual retrieval matches the descriptor. Construction still reads training rows only. On stream 268 the descriptor match transferred the stored counts, and the same match applied a lying request. That incorrect application keeps the largest scored count from counting as an improvement over fresh. A separate block compares the frozen E267 controller with a fixed count schedule and is not part of the retrieval score. Nothing is installed. D-049 records the run. The three loops remain a scaffold.

`evidence-round` writes E269 once. Retrieval stays the E268 descriptor match. A separate check reads the approval contract and the observation record and does not read the request. Invocation accepts, refuses, or abstains, and only an acceptance executes. On stream 269 the check withheld a stale, missing, or conflicting record and still executed the stored count when the record supported the contract. It did not detect a hidden label that names the other count. Nothing is installed. D-051 records the run. The three loops remain a scaffold. The evidence check is not a fourth loop.

`objective-round` writes E270 once. Retrieval and the E269 check stay as they were. A further separate function compares a reference with a setpoint and does not read the task text. On stream 270, with applicability held supporting, that function accepted the stored above-count when the reference was above zero, refused it when the reference was below zero, and abstained when the reference was missing or split. A stale applicability record was still a refusal. Nothing is installed. D-054 records the run. The three loops remain a scaffold. The side check is not a fourth loop.

`capability-round` writes E271 once. It does not revise E270. Part A selects between two stored counts by probe fit and does not read the request. Part B may construct a missing count from separate training rows. The scores are not combined. Nothing is installed. D-056 records the run. The three loops remain a scaffold. Probe fit is not a fourth loop.

`setpoint-round` writes E272 once. It does not revise E271. Generic parameter binding was not already present. The experimental prototype instantiates the existing strict count at an observed nonzero setpoint and, separately, can construct that count when training rows identify one direction. The scores are not combined. The closed grammar is not expanded. Nothing is installed. D-058 records the run. The three loops remain a scaffold. Setpoint binding is not a fourth loop.

`sum-round` writes E273 once. It does not revise E272. The existing proposer can already emit a strict sum above a baked-in pivot. The experimental path asks that proposer for a sum above 0, approves one candidate on validation rows, and can retain it. A stored count is not scored as that sum. Fresh construction is reported separately. The closed grammar is not expanded. Nothing is installed. D-060 records the run. The three loops remain a scaffold. Acquiring this sum is not a fourth loop.

`selection-round` writes E274 once. It does not revise E273. The existing count and the existing thresholded sum are approved before scoring. A frozen map from a physical accommodation record to one stored name selects which procedure runs. The request does not name the operation. No scored task constructs a procedure. The closed grammar is not expanded. Nothing is installed. D-062 records the run. The three loops remain a scaffold. Selecting between these two procedures is not a fourth loop.

## Not changed

- Interface schema files.
- The dossier in the v1.8 zip.
- Model choice. Still none.
- The scored policies in `studies.py`.
