# Architecture Alpha component contracts

Date: 2026-12-26. The implementation is `prototypes/architecture_alpha/`. Importing it does not change the research runtime.

## Budget

`Budget` counts episodes, parameter slots, procedures, design rows, least-squares fits, and constructor trials. The limits are 64, 4, 8, 32, and 4 trials. Crossing a limit raises `BudgetError`. Every arm receives the same limits and its own counters.

## Representations

An example is a tuple of floats and a target float. An affine task uses one input. A procedure task uses a short vector.

Episodic memory stores training examples only. Held-out examples used for approval are not written back into memory.

Parameter memory stores an intercept and a weight for a family name. The single-slot ablation uses one key for every family.

A procedure has a name, a pure function, and an origin: `primitive`, `found`, or `constructed`. The initial registry contains `min`, `max`, and `sub`. It does not contain `range`.

## Evaluator and registry

`Evaluator.approve` returns an approval token only when the held-out mean absolute error is at most 1e-8. `Registry.retain` accepts a procedure only when the token was minted by that evaluator. A default candidate has no path that retains a rejected procedure.

The self-approval ablation keeps the first proposal whose training error meets the same numeric tolerance and does not ask the evaluator. That path is how the ablation is allowed to be wrong. It is not available on the candidate arm.

## Development

For a procedure task, the candidate first looks up the capability. A hit is origin `found`, and the constructor is not called. A miss tries three proposals in order: `max`, `max - min`, and `min - max`. Each submitted proposal consumes one constructor trial. The evaluator sees held-out rows. Training rows decide nothing about retention on the candidate arm.

## Prediction

Affine prediction uses the parameter slot. Procedure prediction calls the retained or primitive function. A missing slot or procedure returns no prediction, which the comparison scores as a failure rather than as zero.

## What this contract does not promise

The approval token is an interface constraint inside the process. It is not a security boundary against a caller who can reach the evaluator's private token. The milestone's claim is narrower: the candidate's own development path does not approve itself, and the self-approval ablation is scored separately.
