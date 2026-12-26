# Biological reference for the collective-decision and active-sensing experiments

This note is the reconstruction behind the E232 and E233 audits. It does not rescore those experiments. It does not install a new controller. E238 and E239, written afterward, are the independent models of these mechanisms. Their outcomes are in `docs/EXPERIMENT_REPORTS.md`. This note remains the audit reconstruction.

E232 answered a synthetic question: how broadcast, majority, delivery acknowledgement, quorum, source-id corroboration, and abstention behave when errors are private or shared. E233 answered a synthetic question: how a random-walk Kalman filter behaves on the E227 world, including the preregistered cost band. Both implementations match a second writing of their equations (`experiments/E232/implementation_audit.json`, `experiments/E233/implementation_audit.json`). The biological mechanisms below are the reference those equations do not yet implement.

## Honeybee nest-site selection

Organism: *Apis mellifera*, a swarm choosing a nest cavity.

Primary sources used for this reconstruction:

- Seeley, Visscher, Schlegel, Hogan, Franks, and Marshall, Science 335(6064):108–111, 2012. DOI 10.1126/science.1210361. PMID 22157081. Scout bees direct inhibitory stop signals at scouts dancing for other sites. The cross-inhibition raises reliability and helps break a deadlock between equal sites.
- Niven, Science 335:43–44, 2012. DOI 10.1126/science.1216563. Perspective on that experiment. Stop signals are head-butts delivered during the return phase of the dance. On Appledore Island, with two identical nest boxes, paint-marked scouts directed stop signals across the two sites during the decision. Once the swarm moved into implementation, stop signals came from scouts of either site.
- Seeley, Behavioral Ecology and Sociobiology 53:417–424, 2003. DOI 10.1007/s00265-003-0598-z. Scouts reduce waggle runs across consecutive returns to a site. The average decline is roughly linear. Scouts that had danced for a non-chosen site often stopped before they followed a dance for another site.
- Seeley and Visscher, Behavioral Ecology and Sociobiology 56:594–601, 2004. DOI 10.1007/s00265-004-0814-5. Dispersing scouts across five identical cavities delayed piping and takeoff relative to one cavity. Piping is associated with a buildup of scouts at the cavity. Consensus among dancers is not the signal that study identified.
- Seeley and colleagues, Journal of Experimental Biology, 2008, PMID 19011208. Dance circuits for a visited site decrease over sequential visits. Population differences in total dance circuits track site value even though individual coding is noisy.

Observed sequence, kept separate from any equation:

1. Scouts search and inspect cavities on their own.
2. The waggle dance encodes direction, distance, and, through the number of circuits, information about site quality.
3. Dances recruit other scouts to the advertised cavity. That is positive feedback.
4. Scouts that have inspected a competing cavity deliver stop signals preferentially to dancers advertising the competitor. That is targeted cross-inhibition, not a uniform penalty on all dancing.
5. Dance strength decays across a scout's own successive visits, which works against a premature lock-in.
6. A quorum of scouts at the chosen cavity is associated with the shift from choosing to implementing: piping, then liftoff.

The local Zenodo workbook (D21) records audience and waggle measures. It does not contain nest-site choices, stop signals, or quorum counts. It is not used as evidence for or against this mechanism. The Dryad nest-site archive was not downloaded.

### What E232 simulates

| Simulated object | Intended biological counterpart | What the code actually does |
|---|---|---|
| A bit, 1 or 0 | A scout's assessment of a cavity | One Bernoulli draw. No cavity is inspected. |
| Accuracy 0.55, 0.70, 0.90 | Private assessment noise | A fixed probability, not a measured honeybee error rate. |
| Source flip with probability 0.45 | A shared error | One coin flip inverts every agent that shares a source id. |
| Private sources | Independent scouts | Each agent is its own source id. Each id still consumes a flip draw. |
| Shared groups | Scouts that share information | Consecutive index blocks share one flip. |
| Shared bloc | A large shared source plus private scouts | The first half share source 0. Each remaining agent has a private id and its own flip draw. |
| Broadcast | One dance adopted by the swarm | The decision is agent 0's bit. |
| Delivery acknowledgement | Receipt of a message | The same bit as broadcast. Message count is higher. Comprehension is not simulated. |
| Majority, tie coded wrong | A vote count | Ties on an even committee become option 0. |
| Majority with a lead | Abstention when the margin is short | Lead 1 abstains on a tie. Lead 4 demands a wider margin. |
| Quorum of groups | A site quorum | Two of three index blocks. With three blocks, two votes for an option are a strict group majority. |
| Source corroboration | Independent evidence | One ballot per source id. Two agreeing ballots must outnumber the other side. One source abstains. |
| Abstention | No commitment yet | A null decision. It does not send a stop signal. |

Absent from the simulation: individual exploration, a spatial dance code, recruitment that creates new inspectors, decay of dance circuits, targeted stop signals, cross-inhibition between alternatives, a count of scouts at a cavity, and the separate transition into implementation.

The group flip is a stress test of correlated errors. The audit classifies E232 as a biological mismatch with house-hunting, and as a conceptual limitation of this source-id rule: on the shared bloc, corroboration's false-commit rate stayed above majority-with-abstention (0.375 against 0.325), so H1 remains unsupported. That result does not measure cross-inhibition. A second model, if it is built, has to reproduce recruitment, targeted inhibition, decay, and quorum, and it has to be scored against the published patterns on new seeds. It will not be written back into E232.

Two questions stay separate. One is whether a majority can fail when sources share an error. E232 and E228 address that synthetic question. The other is whether exploration, recruitment, inhibition, and quorum can produce a reliable collective decision. E238 and E242 have been run. E238 decides before the later site can matter. E242 separates travel, silence, and the move, and the better site still does not win. Stop signals are not in E242. A reliable nest-site choice has not been shown.

## Weakly electric fish

Two species, two apparatuses. Neither is the E227 line.

### *Eigenmannia virescens*

Biswas and colleagues, Current Biology 28(24):4029–4036.e4, 2018. DOI 10.1016/j.cub.2018.11.002. PMID 30503617.

The fish holds station in a moving refuge. The apparatus changes reafferent gain by driving the refuge from a real-time video of the fish, with a gain γ. Across a fourfold change in that gain, the fish increases or decreases its fore-aft active-sensing movements so that the magnitude of sensory slip stays roughly constant. Slip also depends on visual cues. The paper distinguishes a controller tied to the feedback from those sensing movements and a controller that holds position in the refuge.

The animal changes the conditions under which the sensory measurement is generated. The decision is not only whether to take another sample.

### *Gnathonemus petersii*

Pedraja, Hofmann, Goulet, and Engelmann, Journal of Neuroscience 40(5):1097–1109, 29 January 2020. DOI 10.1523/JNEUROSCI.1024-19.2019. PMID 31818975.

Five fish learned a reinforced object-detection task. Motor patterns changed together with performance. A model of the electrosensory input showed that those adjustments increased sensory information and extended the range beyond the static detection distance of medullary neurons. This is a different species and a different task from the *Eigenmannia* refuge experiment. It is cited because learning the task changed the movements that created the sensory input.

Dataset D24 was not acquired. Nothing in this note treats a file that is not on disk as a measurement.

### What E227 and E233 simulate

| Question | Audit finding |
|---|---|
| Does sensor movement change the information the filter uses? | Yes, and the channel is the estimate. The sensor moves every step by `0.7 * (estimate - sensor)`, including steps with no observation. On the primary arm, 20 seeds and 40 steps, mean `|sensor - estimate|` is 0.111 and mean `|sensor - truth|` is 0.486. |
| Does the state keep moving when a sample is skipped? | The hidden truth keeps its random walk. The filter mean stays put. The filter variance grows by `0.35²`. A one-step `first_k` episode with budget 0 takes no observation and still executes predict, decide, skip, no update, move sensor. |
| Is measurement noise a physical function of the observation? | The world draws noise with standard deviation `0.12 + 0.85 * |sensor - truth|`. The filter's variance is `(0.12 + 0.85 * |sensor - estimate|)²`. On all 800 primary steps the filter variance matched the estimate formula, and on all 800 the two distances differed, so the filter variance was not the world's noise variance. Mean filter variance 0.063. Mean world noise variance 0.400. |
| Are sensing movements and task movements separate controllers? | No. One gain moves the sensor toward the current estimate. |
| Does reported uncertainty match the error? | The gate and the nominal 95% interval use the standard deviation, `sqrt(variance)`. The calibration ratio divides squared error by the variance. The scored primary arm remains outside the cost band: mean RMSE 0.601 at 20.2 observations, mean squared-error ratio about 8.88, and about 0.345 of steps outside 1.96 reported standard deviations. |
| Are sampling and movement ordered? | The observation is drawn at the current sensor pose. The sensor moves after the optional update. Seed 0 of the primary arm begins predict, decide, observe, update, move sensor. The clock is one synthetic step. There is no conversion from seconds. |
| Does the estimator receive the hidden truth? | The measurement-variance, acquisition, and update functions take the sensor and the estimate. The world-noise function takes the truth. The second writing matches the scored filter on every arm. |

The natural papers do not say that this Kalman filter has to be discarded. They say a model of this behavior has to represent the physical link between movement, the sensory measurement, and feedback, including two jobs of control in the *Eigenmannia* experiment. The Kalman baseline stays because it made the misspecified measurement model and the overconfidence visible. Open-loop prediction after observations stop, mean RMSE 1.384 on the first-10 arm, is what a zero-drift random walk does. Growing variance states that uncertainty. It does not keep the point estimate on a target that continues to move.

E239 is the later experiment that couples sensing movement, the observation that movement produces, and a task controller. It does not rewrite E227 or E233. The measured outcome is in `docs/EXPERIMENT_REPORTS.md`. A later inspection of the oracle ratio is `experiments/E239/oracle_inspection.json`. It does not rescore E239, and it does not use the fish recordings.

## Reading both experiments together

E232 shows agreement that can be one shared error repeated. E233 shows confidence that can rise because the sensor was moved by the estimate that the observation is then asked to confirm. Both are instances of a prior question: how the evidence was generated, including who influenced it.

That is why provenance in later work has to carry dependencies and the actions that conditioned the observation. RQ-001 names the recognition problem. It is not a component.
