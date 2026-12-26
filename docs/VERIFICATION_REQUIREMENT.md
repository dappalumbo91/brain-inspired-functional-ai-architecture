# Biological fidelity and independent implementation verification

Standing requirement for this project. A failed run is a reason to locate the failure. It is not, by itself, a reason to retire the underlying idea.

Before an architectural hypothesis is rejected, replaced, or written in as a permanent rule, the record has to separate these possibilities:

1. The biological reference was read incompletely or incorrectly.
2. The mathematical model leaves out the mechanism it was meant to represent.
3. The code does not execute that model.
4. The assumed connections, feedback, or information flow are wrong.
5. The metric or the measurement procedure is wrong.
6. The design, the controls, or the data are the problem.
7. The mechanism, implemented and measured as specified, fails in the conditions it was built for.

## Four layers

Every later experiment passes through these layers before its result is allowed to move an architectural decision.

| Layer | Question |
|---|---|
| Biological fidelity | What does the organism do? Which parts were observed, and which parts are a hypothesis or an engineering analogy? |
| Mathematical fidelity | Do the equations, assumptions, state transitions, and causal links represent the mechanism under study? |
| Implementation correctness | Does the code execute those equations, including indexing, timing, units, numerics, configuration, and state? |
| Experimental validity | Are the baselines, metrics, seeds, denominators, sample sizes, and controls the ones that were declared? |

An approach can fail one layer and remain worth rebuilding at another. A missing capability stays a research and engineering problem.

Nature supplies evidence and mechanisms. The work is to learn why a mechanism works, which of its properties are useful here, and whether a computational version can do the job better for a legitimate goal. Copying a behavior without that account is not the requirement.

## Biological comparison

For a biologically inspired experiment:

- Name the organism and the mechanism.
- Cite primary experimental research, and name any dataset that was actually used.
- Record the observed parts, their connections, signals, feedback, timing, and functional interactions.
- Keep direct observation, mathematical interpretation, and engineering analogy in separate sentences.
- Map each simulated variable and transition to the biological counterpart it is supposed to stand for, or mark the counterpart absent.
- List mechanisms the simulation leaves out.
- A broad analogy is labeled as an analogy.

Existing datasets are not asked to support variables they did not measure. The Zenodo honeybee workbook is audience and waggle material. It is not a nest-site stop-signal record. The synthetic tracker is not an electric-fish recording.

The collective-decision comparison is scout exploration, waggle encoding of direction, distance, and quality, recruitment, dance decay, targeted stop signals, cross-inhibition, and quorum-dependent commitment. The map is `docs/BIOLOGICAL_REFERENCE_E232_E233.md`.

The active-sensing comparison is the sensorimotor relationship documented for weakly electric fish: movement, sensory geometry, reafferent feedback, and separate control of sensing and position. The same note holds that map.

## Implementation verification

E232 and E233 keep their original `result.json` files. Audits and later reruns are separate files.

Checks used for those two:

- Deterministic reruns from the declared seeds.
- Event order and state transitions.
- Indexing, timing, and units.
- Metric definitions and denominators.
- Whether the estimator's measurement variance receives the hidden truth.
- Separation of estimates, observations, predictions, and simulated truth.
- For E233: predict and update order, covariance, measurement noise, process-noise scale, sensor movement, and the difference between variance and standard deviation.
- For E232: the group-flip model, source identity, tie handling, decision thresholds, and the distance between that tally and biological cross-inhibition.

A second writing of the essential equations lives in `src/aia_research/audit_impl.py`. It does not import the scored decision or filter functions. `src/aia_research/audits.py` compares the two writings and writes `experiments/E232/implementation_audit.json` and `experiments/E233/implementation_audit.json`.

## Separate records

These stay in different files:

- Original preregistered results.
- Bug investigations and reproduction checks.
- Corrected implementations, if a defect is demonstrated.
- Biologically revised models.
- New experimental comparisons.

Original scores are not overwritten. Preregistered success criteria are not edited after the run. A defect, if one is found, is shown with a test, and the original and corrected versions both remain. A revised model is compared with the original under matched conditions and new seeds. A correct implementation of a thin analogy is not relabeled as a faithful biological model.

## Failure classes

More than one class can apply to the same experiment.

| Class | Meaning |
|---|---|
| Biological mismatch | The reading of the natural system is incomplete or wrong relative to the observations. |
| Mathematical mismatch | The equations do not capture the mechanism they were supposed to capture. |
| Implementation defect | The code does not execute its specification. |
| Measurement defect | The metric or the measurement procedure is wrong. |
| Experimental defect | The comparison, the controls, or the sample are inadequate for the claim. |
| Resource constraint | The intended experiment cannot be run with the resources at hand. |
| Conceptual limitation | The approach, implemented and measured as specified, fails in conditions it was built to handle. |

The class list is what keeps a bug from retiring a promising design, and what keeps a passing test from protecting a design that does not represent the mechanism.

## Architectural decisions

One simplified simulation does not accept or reject an architectural principle. The note that accompanies a recommendation names the evidence, the competing explanations, the implementation checks, the biological correspondence, and the remaining uncertainty.

## Distinctions the audits made into requirements

These are recorded requirements for later designs. They are not installed modules, and the evidence coordinator is not an accepted component.

Communication topology, information provenance, evidence dependency, and decision authority are separate facts. Agreement among components is not a substitute for the evidence behind the agreement. Source labels are not the same thing as independent errors. Abstention is a real outcome. Abstention does not by itself remove a shared error.

Estimated state, predictive uncertainty, and observation reliability are separate facts. They interact. One does not stand in for another. Actions that changed the conditions of an observation stay in the record.

Evidence dependency and action-conditioned observation history are a shared concern of the epistemic loop and the action loop. Two agreeing predictions are not equivalent corroboration when one was derived from the other. An observation taken after the system moved the sensor on the basis of its own estimate is a different kind of evidence from an observation taken by a sensor that was placed independently.

## RQ-001 — Self-influence awareness

Research question, registered and not implemented.

Can the system recognize when its own actions have influenced the information it receives afterward?

The question covers sensors, and also which sources are retrieved, which questions are asked, which experiments are run, which specialists are consulted, which information is prioritized, and how the environment is changed before the observation. The record keeps independent observations, action-conditioned observations, and simulated outcomes distinct.

## Evidence labels

Every experiment reported after this note carries one or more of these labels. A result can carry more than one. A pass on an earlier label does not establish a later one.

| Label | Claim that has to be earned |
|---|---|
| Implementation verification | The code performs the operation specified for it. |
| Synthetic mechanism evidence | In a controlled simulation, the mechanism produces the behavior declared for that simulation. |
| Biological correspondence | The model reproduces observations from the named natural system. |
| Architectural evidence | The mechanism improves this system against a declared baseline. |

E238's zero same-site stops are implementation verification. Its decision-quality comparisons did not produce stable synthetic evidence. E239's predictive variance is synthetic mechanism evidence for the declared noise law. The slip controller is implementation verification of the identity used to build it. Neither result is biological correspondence or architectural evidence. E234 and E235 store their labels in `result.json`.

A score of 1 against a declared label measures agreement with that label. E257's sensitivity and specificity of 1 agree with the expected visible detector labels. The reused-attestation trials are among the supported positives, so those scores leave the truth of a supported account unestablished. A perfect score against a label definition does not establish that the definition captures the property the report is about. Later verification reports keep the label and the property in separate sentences. E258's synthetic label is the ordered window beating the shuffled window on the matched unforced cell. The mixture is outside that claim. E259 keeps approximation and model accuracy in separate sentences. Agreement with a Kalman filter that uses the same observation law is agreement with the posterior that law specifies. When that law is not the law that generated the observations, the agreement leaves accuracy against the generating process unestablished. Coverage near 1 on an interval that is too wide is the width of the interval. It is not calibration.

## RQ-002 — Relationships between information-producing processes

Research question, run as E244, and not installed.

Is performance improved when a system represents the relationships between the processes that produce its information, rather than treating each input as an isolated fact?

The relationships already on the record are shared sources (E232), belief-dependent observation noise (E233), recruitment and commitment across time (E238), and movement-dependent sensory feedback (E239). Memory, learning, perception, and coordination are places the question has to stay visible. It does not ask for a module per dependency. It asks the record to keep enough context to say how an input was generated and which other process influenced it. E234 and E235 do not answer it.

The question extends provenance. It does not add a module in this tree.

E244 is the numbered run. Both systems received the same observation values. One could use source provenance, temporal lineage, and dependency history. The other received those observations without using that relationship information. A bookkeeping arm received extra fields and ignored them. Independent sources produced the same Brier, accuracy, and confidence in every arm. On duplicated evidence, source identity, lineage, dependency, and the full record lowered Brier by more than the preregistered margin of 0.02, and they lowered confidence on copies whose value was wrong. On correlated errors, source identity and lineage matched the blind arm, while dependency and the full record lowered Brier. On observations influenced by an earlier action, lineage, dependency, and the full record lowered Brier, and source identity matched the blind arm. Strict accuracy fell on the duplicate, correlated, and action cases because a tie abstains and an abstention counts as incorrect. Field count is the resource cost. H1 through H6 hold. Those preregistered gaps justify further investigation of RQ-002. They do not establish architectural evidence, and they do not install a rule. E240 through E243 still do not answer the question by themselves. Their roles remain: order in a window, a record of whether a procedure was found or constructed, separation of scout processes in time, and separation of an estimate from the noise model.

E252 is the risk-versus-coverage follow-up. The observation values stay fixed while the provenance record is complete, missing, relabeled independent, falsely merged, or marked with a false action parent. Brier, log loss, calibration, coverage, selective risk, false-commit rate, and a utility with abstention cost 0.25 are stored separately from strict accuracy. On an intact record the E244 hierarchy holds, and strict accuracy falls where the record abstains. Under that declared cost, utility rises on correlated errors and falls on duplicates and action echoes. A wiped dependency mark makes the dependency arm match the value-only arm. A false independence label removes the gain from source, dependency, and full. A false shared group worsens independent observations. A false action label makes dependency and full abstain. Architectural evidence remains not established. E252 does not install a coordinator.

## Three achievements

A later experiment names which of these it is claiming. A pass on one does not establish the next.

| Achievement | What has to be shown |
|---|---|
| Measurement | An estimate, a score, or a reported uncertainty moves in the direction declared for that run. |
| Decision | Commitment, abstention, error among commitments, or utility changes under costs that were declared before the run. |
| Capability | The system uses what it learned on a task other than the task used to claim the mechanism. |

E252 is a measurement gain on intact dependency records. Under the declared abstention cost it is not a uniform decision gain. E254 is a diagnostic about particle count. E255 is a measurement comparison that reverses on raw accuracy when the class prior is strong. E253 separates commitment from selection accuracy. E256 describes persistence. None of those runs is a capability result, and none is architectural evidence.

A capability acquired on one task is not yet an improvement of the system. A claim of improvement names which concern changed, the conditions under which it changed, and the added cost. The concerns are information content, information relationships, temporal structure, decision value, and capability development. D-030 records that discipline.

## Provenance is evidence about evidence

Provenance is not an authority. Its accuracy and completeness have to be evaluated before a dependency label is allowed to discard an observation.

The record keeps four facts distinct:

- What the observation says about the world.
- Where the observation came from.
- How the observation was generated.
- How reliable that account of its origin is.

A false shared-group label and a false action label in E252 changed the decision. That is why a later provenance experiment has to include missing, corrupted, contradictory, and adversarially consistent metadata. Field count remains a cost. E257 is that experiment. It has been run once and is not installed. No coordinator is installed.

D-030 sharpens E257 before any run. A source, a lineage, and a dependency history can all be fabricated and still agree. From the record alone, that history is unverified. The proposal separates detectable corruption, contradictory metadata, missing information, unsupported assertions, and consistent histories that have no independent check. Classifying the last class as unverified is the intended outcome. Detecting every fabricated history is not the claim.

E257 keeps integrity separate from truth. A matching digest shows that the signed provenance account was not altered. It does not show that the account is true, and it does not cover observation values. A history rewritten into consistent independent rows is unverified when nothing independent attests it. The same history is labeled supported when one attestation id is reused on every trial. The scorer, not the detector, records that the attestation is not an independent measurement. Sensitivity against the visible label is not detection of a false account. D-031 records the measured rates. The detector is not a runtime component.

E257 leaves three questions separate. The digest speaks to whether the hashed provenance account was altered. The reused-attestation result shows that the tested support policy can attach an attestation that does not independently establish this observation and this provenance. Account integrity and an attestation leave the accuracy of the observation unestablished. Binding an attestation to a canonical envelope of payload digest, observation identity, provenance, timestamps, and scope, and testing replay onto another observation or context, is a later protocol question. It is not implemented. An envelope would still leave truth to independent evidence: a source can sign an incorrect measurement.

Later provenance reports keep probability quality, coverage, risk among committed decisions, false commitments, abstention, and cost as separate measurements. E257 repeats the E252 split: a false account that blocks the duplicate collapse worsens Brier and raises utility under the frozen abstention costs. That rise does not make the false account preferable. E252 already records the cell where a false action label makes dependency and full abstain on every trial, coverage 0, utility −0.250. That cell stays visible as total abstention.

## RQ-003 — Combining relationships without letting one overpower the others

Research question, registered and not implemented.

Can temporal relationships, evidence provenance, and environmental statistics be used together without one representation overpowering the others?

The question sits inside the epistemic, action, and developmental loops. It does not add a loop, a memory module, or a combiner. E257 has been run and does not answer it. E258 has been run once and does not answer it either. On that run a convex mixture of a training class prior and an ordered temporal model, with the weight chosen on training rows only, never raised accuracy above both sources. Under a prior shift the training weight carried the prior into the new label distribution. Under an inverse successor the mixture followed the temporal collapse. Brier, calibration, accuracy, and balanced accuracy moved in different directions. E259 has been run and does not answer RQ-003 either. It asks whether the particle update matches the posterior of its own model, separately from whether that model matches the generating process. D-033 records the scores. D-034 records that coverage near 1 on an over-wide interval is not calibration. E260 has been run and does not answer RQ-003. It asks whether targeted inhibition changes commitment, deadlock resolution, conditional quality, or timing, with the stop rate left at 0.30. D-034 records those scores. E261 has been run and does not answer RQ-003 either. It asks whether lane series show cross-lane dependence beyond their own persistence and a shared instantaneous mean. D-035 records those scores. The dependence is not a path and is not a combiner. E262 has been run once under D-037 and does not answer RQ-003. Its synthetic gate did not separate a shared field from pairwise coupling. That comparison is not a combiner. D-029 records the registration. D-032 records the E258 scores.

RQ-002 asks whether an account of how information was produced improves its evaluation. RQ-003 asks whether that account can sit with temporal structure and environmental statistics without one of them dominating. The extension does not assume the combination helps, and it does not give the three representations equal weight on every task. A temporal relation can be what predicts the next event. Source dependency can be what shows whether several observations are independent support. A class prior can show that the event is common either way. The system can represent all three. Their influence is a task question. Choosing the representation for a task is not a universal combiner, and D-030 does not install one. E257, E258, E259, E260, and E261 have been run. The capability comparison on a working system has not been started. E261 does not supply it. E262 has been run and does not supply it either. Its failed gate is not a capability on another task.
