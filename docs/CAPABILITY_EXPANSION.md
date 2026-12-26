# Capability expansion and developmental exploration

Status: research requirement. Adopted 2026-12-24 after the first local runs (E225–E231).

This document records how a measured limitation is interpreted. It does not add a runtime component, a new permission, or a new experiment score. The authorization broker, the learning-candidate gate, and the rule that predictions stay distinct from observations remain in force.

## Capability Expansion Principle

A system's currently measured limitations inform its search for solutions. They do not define the permanent boundaries of its development.

A missing capability starts a search. The search stops a particular method when that method is unsafe, unauthorized, or unsupported by the evidence.

Two statements stay distinct:

| Statement | Meaning for this architecture |
|---|---|
| "I cannot currently do this." | The present state. The next step is to look for a permissible way to acquire the capability. |
| "This cannot be done." | A conclusion this architecture does not draw from a missing capability alone. |

A well-supported claim that one physical mechanism is impossible redirects the search toward another mechanism, a modified requirement, or an alternate route. It does not by itself close the underlying goal.

### Five internal conditions

| Condition | Meaning | Response |
|---|---|---|
| Unknown | No method is known yet. | Investigate and generate hypotheses. |
| Unimplemented | A method is known and the system does not have it. | Develop or integrate that capability. |
| Resource-constrained | The method exceeds current compute, memory, energy, or hardware. | Optimize, distribute, redesign, or acquire resources inside the allowed budget. |
| Engineering frontier | No demonstrated method currently meets the requirement. | Explore alternative mechanisms and run experiments. |
| Ethical or authorization boundary | A method is unacceptable, or the outcome itself would be harmful. | For a legitimate goal, search for another permissible method. For a harmful outcome, redirect toward a safe adjacent objective. |

Ethical constraints govern goals and means. A legitimate goal keeps its ambition, and the search stays inside permissible methods. A harmful outcome is not preserved by shopping for another method. Authorization works the same way: a missing permission blocks that method, and it does not by itself cancel a legitimate research goal. D-014 recorded the earlier sentence that constraints bind the means. D-017 is the revision.

### Capability development cycle

This cycle is the required way to describe a gap. It is not yet a software manager.

1. Desired capability. What outcome is wanted?
2. Gap analysis. What is missing: knowledge, representation, skill, hardware, access, or coordination?
3. Opportunity generation. Could the system learn it, build a tool, change architecture, simulate it, or use a different method?
4. Feasibility and means. What resources, evidence, permissions, and safety conditions are required?
5. Experiment and development. Implement the most promising permissible route.
6. Measured capability update. Did the system acquire something it could not previously do?

An unsuccessful approach updates the search. It does not by itself cancel the goal. Task performance and the ability to develop new abilities are both things to measure. Only task performance has been measured so far.

### Routes a gap may open

When a desired capability is unavailable, the search may ask whether the system can:

1. Learn the missing capability.
2. Develop a new representation.
3. Construct or acquire a new tool.
4. Combine existing capabilities in a new way.
5. Change its computational or physical organization.
6. Modify its environment or method of interaction.
7. Discover a previously unknown approach.

## Developmental exploration

The system should be able to notice opportunities to become more capable. Examples of such opportunities:

- Predictions are consistently inaccurate in one domain.
- A different representation makes a problem easier.
- Two existing specialists could be combined.
- An external resource contains information the system does not have.
- A new experiment could distinguish competing explanations.

Developmental exploration means identifying those directions and proposing them. It does not mean executing arbitrary experiments or editing the architecture without the existing governance. The system should be ambitious about legitimate goals, and disciplined about methods. Permissions constrain the means. A harmful goal is redirected.

The first runs already produced this kind of evidence. E227's value-of-information arm missed its error band, which locates a sensing question and leaves active sensing open. E228's acknowledgement and quorum arms increased false commitments, which locates a coordination question and blocks adoption of those policies until the cause is known. Those follow-ups are diagnostics. They are not a Capability Gap Manager.

## Seven principles for the next research stage

1. Capability is developmental. Current capabilities are starting points.
2. Memory is transformative. Experiences should become reusable knowledge, skills, and improved representations.
3. Intelligence is exploratory. The system should seek information and notice opportunities for learning.
4. Computation is adaptive. Resources are allocated by the value of the task. The objective is useful capability per unit of available resource.
5. Organization is flexible. Components, connections, and responsibilities may change through measured and governed processes.
6. Self-understanding enables action. Knowing what is missing initiates capability development.
7. Ethics governs goals and means. A legitimate goal is pursued through permissible methods. A harmful outcome is redirected toward a safe adjacent objective.

Principle 7 is binding. An obstacle is not by itself a reason to abandon a legitimate goal. Ambition is not permission to ignore consequences, and it is not permission to keep a harmful goal by changing methods.

## Operating intelligence and developing intelligence

Conceptual distinction, added after E232 and E233 were scoped. It is not a running component.

The operating intelligence uses the abilities the system already has. The developing intelligence identifies what would have to be learned or built before a currently unreachable outcome is possible. Authority, evaluation, and promotion stay separate from both. A candidate capability is still unable to approve itself.

The development cycle, named as a layer across the epistemic, action, and developmental loops:

1. Existing capabilities. Representations, knowledge, tools, skills, and resources already on hand.
2. Capability gap detection. What blocks the desired outcome.
3. Opportunity generation. New knowledge, representations, tools, combinations, or structural changes.
4. Development and experimentation. Candidate capabilities are built and evaluated on their own.
5. Capability acquisition. A validated skill becomes available to the operating intelligence.

Constructive capability development is the case where the system produces a new means: an algorithm, a tool, a procedure, a specialized model, a representation, or an experiment aimed at an unknown mechanism. Selecting an existing tool is a different act. E235 and E241 record that distinction inside closed lists. E241 randomizes list order so the evaluation count is a position, not a cost law. A product the list cannot express is marked as missing from the search space. Neither run measures how often an unimplemented capability becomes a working one in an open search, and neither lets the search approve itself.

## Communication responsibilities

E228 showed that correlated agreement can amplify a shared error, and that a tie coded as the wrong option inflates false commits. Four responsibilities stay distinct in any later coordinator:

| Responsibility | What it establishes |
|---|---|
| Delivery acknowledgement | The recipient received the message. |
| Comprehension acknowledgement | The recipient interpreted it. |
| Evidence corroboration | Independent evidence supports the claim. |
| Decision commitment | The available evidence justifies an outcome. |

An acknowledgement is not corroboration. A majority is not proof that the evidence was independent. A quorum is not by itself a reliable decision. Abstention is a legitimate outcome when the evidence is tied or insufficient. The alternative is to request an independent source, run another experiment, or defer.

A diversity-aware coordinator would score where evidence came from, which sources are shared, and which assumptions the specialists have in common. E232 tests source identity only. It does not test shared assumptions beyond a shared flip, and it does not install that coordinator.

## Active sensing responsibilities

E227 showed a residual proxy that can sit below its threshold while the tracking error is already past that threshold. The estimate and the confidence attached to the estimate are different objects. Four responsibilities:

1. State predictor. Advance the estimate when no observation arrives.
2. Uncertainty estimator. Track how uncertain that prediction has become, including accumulated process error and uncertainty about the model.
3. Information acquisition controller. Decide whether an observation, a sensor move, a query, or an experiment would materially improve the estimate.
4. Decision evaluator. Decide whether that gain is worth the computational, temporal, and operational cost.

On a linear Gaussian problem a Kalman filter is a baseline. Other perceptual problems may need a nonlinear state-space model or a particle filter. One filter is not assumed to cover every sensor. E233 runs one random-walk Kalman baseline against the scored feedback controller. It does not replace E227.

Three measures for later sensing experiments: prediction accuracy, uncertainty calibration, and the value of another observation against its cost. The objective is a useful tradeoff among accuracy, latency, and resources.

## Evidence, actions, and self-influence

Requirements recorded with the E232 and E233 audits. They are not components.

| Fact | Question it answers |
|---|---|
| Communication topology | Who can exchange a message with whom? |
| Information provenance | Where did the claim originate? |
| Evidence dependency | Which sources share information, assumptions, or failure modes? |
| Decision authority | Who is allowed to commit the system? |
| Estimated state | What is the current belief about the environment? |
| Predictive uncertainty | How uncertain should that estimate be? |
| Observation reliability | How trustworthy is the information under the conditions that produced it? |
| Action history | Which actions changed those conditions before the observation arrived? |

Counts of agreeing components do not replace the evidence behind the agreement. A shared source repeated twelve times is one body of evidence. An observation collected after the system moved the sensor from its own estimate is not the same confirmation as an observation from a sensor placed independently.

RQ-001 asks whether the system can recognize that its own action influenced the information it then received. The question covers retrieval, questions, experiments, specialists, and priority as well as sensors. It is registered in `docs/VERIFICATION_REQUIREMENT.md` and it is not implemented.

`docs/VERIFICATION_REQUIREMENT.md` is the standing rule that a failed implementation is investigated before the concept is retired. `docs/SOURCE_DISCOVERY.md` is how external implementations and datasets are inspected without becoming a required platform.

## Information acquisition, processing, and control

Three activities inside the existing loops. They are not a fourth loop.

| Activity | What it changes |
|---|---|
| Acquisition | Which information becomes available. |
| Processing | How available information is transformed. |
| Control | Which information is shared, suppressed, retained, or allowed to commit the system. |

E238 separates discovery, dance encoding, and the combination of decay, stop signals, and quorum. E239 separates active movement, the predictive noise calculation, and task correction. A local process can keep its own function while interacting with the others. The fish model does not fold station-keeping into the slip controller. The bee model does not fold recruitment, inhibition, and quorum into one tally. Those separations are what the two reference models measure. The runs are in `docs/EXPERIMENT_REPORTS.md`. They are not an accepted architecture.

RQ-002 asks whether performance improves when the system represents how its information was produced, including which other process influenced it. The question covers memory, learning, perception, and coordination. E244 ran the two-system comparison. The Brier gaps justify further investigation. They do not install a rule, and they do not add a loop. E252 repeats the comparison under missing and misleading provenance and reports coverage, selective risk, and a declared abstention cost beside Brier. A better Brier on that run is not the same as a better utility. E252 does not install a coordinator. The record is in `docs/VERIFICATION_REQUIREMENT.md`.

Provenance is evidence about evidence. A later design evaluates whether the account of origin is present, consistent, and reliable. It does not treat a dependency label as an authority that can discard the observation. World content, origin, generation, and the reliability of that provenance stay separate facts.

## Measurement, decision, and capability

These are three achievements. A better Brier score, a better variance ratio, or a persistent autocorrelation is a measurement result. A better commitment, a lower false-commit rate, or a higher utility under a cost declared in advance is a decision result. A capability result shows that what was learned changes performance on another task. E252 through E256 produced measurement results and, in E252 and E253, decision descriptions. They did not produce a capability result. The definitions are in `docs/VERIFICATION_REQUIREMENT.md`.

## Five concerns inside the existing loops

Recorded after E252–E256. They are not modules, and they are not a fourth loop.

| Concern | Question it keeps open |
|---|---|
| Information content | What does the observation say? |
| Information relationships | Where did it come from, and which other information or process influenced it? |
| Temporal structure | What came before and after, and which of those dependencies persist? |
| Decision value | What improves once errors, abstention, and the declared costs are counted? |
| Capability development | Can what was learned be used on another task? |

RQ-003 asks whether temporal relationships, provenance, and environmental statistics can be combined without one of them overpowering the others. It is registered and not implemented. It does not assume that using all three helps, and it does not give them equal weight on every task. A temporal relation, a source dependency, and a class prior can each be the relevant fact for a different question. Choosing among them is not a universal combiner. E257 through E261 are the follow-ups, in that order. E257 has been run once and is not installed. E258 has been run once and is not installed. On that run a training mixture of a class prior and temporal order did not raise accuracy above both sources. Accuracy, balanced accuracy, Brier, and calibration moved in different directions, so the mixture is not an improvement of the system. E259 has been run once and is not installed. A larger particle count moved the existing updates toward the posterior they were given, including a posterior that used the wrong noise law, and that measurement is not a capability on another task. E260 has been run once and is not installed. On that run targeted inhibition raised commitment on a shared-quality cell and lowered conditional quality when the site qualities differed. That scenario dependence is not a capability on another task. E261 has been run once and is not installed. Mean absolute cross-lane correlation exceeded a circular-shift null, and that dependence is not a route and not a capability on another task. D-030 sharpens their comparisons. The five runs now exist. The capability test on a working system has not been started. E262 has been run once and is not installed. The synthetic gate did not separate the registered mechanisms, so the biological prediction scores are not a capability on another task. This run does not start that comparison. A shared dynamic representation remains outside the runtime.

A claim that something improved names the concern, the conditions, and the added cost. A gain on one concern can accompany a loss on another. A capability on one task is not yet a gain for the system.

## Capability Acquisition Efficiency

Proposed measurement, not implemented in this follow-up.

For a new capability, record initial capability, learning cost (CPU, GPU, RAM, time, and data), acquisition, retention, transfer, interference with existing capabilities, and recovery after a component failure. A later comparison uses the same starting model, data, and resource budget, with one arm allowed to develop capabilities and one arm held fixed. That comparison is how the developmental claim gets tested. It is not a claim about today's prototype, and it is not a decision about whether this architecture will outperform a conventional model.

## What this requirement does not do

- It does not authorize a model to grant its own permissions or to promote its own weights.
- It does not turn a failed synthetic policy into an accepted coordination rule.
- It does not combine a synthetic result with a biological result.
- It does not treat a resource limit, including this machine's Ryzen 7 8700F, 32 GB RAM, and RTX 5070 12 GB, as a requirement that all computation live in VRAM.
- It does not decide whether the architecture will outperform conventional systems. The program of work is to make harder questions answerable by experiment.
- It does not treat a better probability score as a better decision.
- It does not treat a provenance label as an authority over the observation.
- It does not add a fourth loop for information relationships, temporal structure, or decision value.
- It does not treat an internally consistent provenance history as verified.
- It does not treat a signature, or agreement between records, as proof that the account is true.
- It does not treat a perfect score against a declared label as proof that the label names the property under study.
- It does not treat a larger particle count as a repair for a wrong observation model. E259 measured that separation. The larger count moved toward the posterior it was given, and the wrong-noise variance ratio stayed well below 1. That measurement is not an architectural gain.
- It does not install a universal combiner, or give temporal structure, provenance, and a class prior equal weight on every task.
- It does not treat the E258 training mixture as an improvement of the system. Accuracy, balanced accuracy, Brier, and calibration moved in different directions on that run.
- It does not treat a gain on one of the five concerns as a gain on the others. The claim names the concern, the conditions, and the cost.
