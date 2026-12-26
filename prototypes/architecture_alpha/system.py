"""Local parameters, explicit procedures, and held-out approval.

The approval token is an interface constraint. It is not a security boundary
against a caller who can reach the evaluator's private token.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


class BudgetError(RuntimeError):
    pass


class PermissionError_(PermissionError):
    pass


@dataclass(frozen=True)
class Example:
    x: tuple[float, ...]
    y: float


@dataclass(frozen=True)
class Procedure:
    name: str
    function: object
    origin: str

    def predict(self, values: tuple[float, ...]) -> float:
        return float(self.function(values))


class Approval:
    def __init__(self, token: object) -> None:
        self.token = token


class Budget:
    max_episodes = 64
    max_procedures = 8
    max_parameter_slots = 4
    max_design_rows = 32
    max_constructor_trials = 4

    def __init__(self) -> None:
        self.episodes = 0
        self.procedures = 0
        self.slots = 0
        self.design_rows = 0
        self.fits = 0
        self.constructor_trials = 0

    def note_episode(self) -> None:
        if self.episodes >= self.max_episodes:
            raise BudgetError("episode limit")
        self.episodes += 1

    def note_procedure(self) -> None:
        if self.procedures >= self.max_procedures:
            raise BudgetError("procedure limit")
        self.procedures += 1

    def note_slot(self) -> None:
        if self.slots >= self.max_parameter_slots:
            raise BudgetError("parameter-slot limit")
        self.slots += 1

    def note_design(self, rows: int) -> None:
        if self.design_rows + rows > self.max_design_rows:
            raise BudgetError("design-row limit")
        self.design_rows += rows
        self.fits += 1

    def note_trial(self) -> None:
        if self.constructor_trials >= self.max_constructor_trials:
            raise BudgetError("constructor-trial limit")
        self.constructor_trials += 1

    def snapshot(self) -> dict[str, int]:
        return {
            "episodes": self.episodes,
            "procedures": self.procedures,
            "slots": self.slots,
            "design_rows": self.design_rows,
            "fits": self.fits,
            "constructor_trials": self.constructor_trials,
        }


def _as_vector(values: tuple[float, ...]) -> np.ndarray:
    return np.asarray(values, dtype=float)


def primitive_min(values: tuple[float, ...]) -> float:
    return float(np.min(_as_vector(values)))


def primitive_max(values: tuple[float, ...]) -> float:
    return float(np.max(_as_vector(values)))


def primitive_range(values: tuple[float, ...]) -> float:
    vector = _as_vector(values)
    return float(np.max(vector) - np.min(vector))


def primitive_inverted_range(values: tuple[float, ...]) -> float:
    vector = _as_vector(values)
    return float(np.min(vector) - np.max(vector))


def range_proposals() -> tuple[Procedure, ...]:
    return (
        Procedure("max", primitive_max, "proposal"),
        Procedure("range", primitive_range, "proposal"),
        Procedure("inverted_range", primitive_inverted_range, "proposal"),
    )


def training_mean_absolute_error(procedure: Procedure, rows: tuple[Example, ...]) -> float:
    errors = [abs(procedure.predict(row.x) - row.y) for row in rows]
    return float(sum(errors) / len(errors))


class Evaluator:
    def __init__(self, tolerance: float = 1e-8) -> None:
        self.tolerance = tolerance
        self._token = object()

    def mean_absolute_error(self, procedure: Procedure, rows: tuple[Example, ...]) -> float:
        errors = [abs(procedure.predict(row.x) - row.y) for row in rows]
        return float(sum(errors) / len(errors))

    def approve(self, procedure: Procedure, rows: tuple[Example, ...]) -> Approval | None:
        if self.mean_absolute_error(procedure, rows) <= self.tolerance:
            return Approval(self._token)
        return None


class Registry:
    def __init__(self, budget: Budget) -> None:
        self.budget = budget
        self._items: dict[str, Procedure] = {}

    def add_primitive(self, name: str, function: object) -> None:
        self.budget.note_procedure()
        self._items[name] = Procedure(name, function, "primitive")

    def get(self, name: str) -> Procedure | None:
        return self._items.get(name)

    def retain(self, capability: str, procedure: Procedure, approval: Approval, evaluator: Evaluator) -> None:
        if not isinstance(approval, Approval) or approval.token is not evaluator._token:
            raise PermissionError_("a procedure needs approval from the evaluator")
        if capability in self._items:
            return
        self.budget.note_procedure()
        self._items[capability] = Procedure(capability, procedure.function, "constructed")

    def force_unapproved(self, capability: str, procedure: Procedure) -> None:
        if capability in self._items:
            return
        self.budget.note_procedure()
        self._items[capability] = Procedure(capability, procedure.function, "self_approved")


class ParameterMemory:
    def __init__(self, budget: Budget, single_slot: bool) -> None:
        self.budget = budget
        self.single_slot = single_slot
        self._slots: dict[str, tuple[float, float]] = {}

    def _key(self, family: str) -> str:
        return "slot" if self.single_slot else family

    def fit(self, family: str, rows: tuple[Example, ...]) -> None:
        self.budget.note_design(len(rows))
        key = self._key(family)
        if key not in self._slots:
            self.budget.note_slot()
        design = np.asarray([[1.0, row.x[0]] for row in rows], dtype=float)
        target = np.asarray([row.y for row in rows], dtype=float)
        intercept, weight = np.linalg.lstsq(design, target, rcond=None)[0]
        self._slots[key] = (float(intercept), float(weight))

    def predict(self, family: str, values: tuple[float, ...]) -> float | None:
        slot = self._slots.get(self._key(family))
        if slot is None:
            return None
        intercept, weight = slot
        return intercept + weight * float(values[0])

    def clear(self) -> None:
        self._slots.clear()
        self.budget.slots = 0


class EpisodicMemory:
    def __init__(self, budget: Budget) -> None:
        self.budget = budget
        self.rows: list[tuple[str, Example]] = []

    def add(self, family: str, rows: tuple[Example, ...]) -> None:
        for row in rows:
            self.budget.note_episode()
            self.rows.append((family, row))

    def nearest(self, values: tuple[float, ...]) -> float | None:
        best_distance = None
        best_y = None
        for _family, row in self.rows:
            if len(row.x) != len(values):
                continue
            distance = float(np.sum((_as_vector(row.x) - _as_vector(values)) ** 2))
            if best_distance is None or distance < best_distance:
                best_distance = distance
                best_y = row.y
        return best_y


class Candidate:
    def __init__(
        self,
        *,
        persistent_parameters: bool = True,
        constructor: bool = True,
        self_approve: bool = False,
        single_slot: bool = False,
        remember_episodes: bool = True,
    ) -> None:
        self.budget = Budget()
        self.persistent_parameters = persistent_parameters
        self.constructor = constructor
        self.self_approve = self_approve
        self.remember_episodes = remember_episodes
        self.parameters = ParameterMemory(self.budget, single_slot=single_slot)
        self.episodes = EpisodicMemory(self.budget)
        self.registry = Registry(self.budget)
        self.registry.add_primitive("min", primitive_min)
        self.registry.add_primitive("max", primitive_max)
        self.registry.add_primitive("sub", lambda values: float(values[0] - values[1]))
        self.last_development: dict[str, object] = {}

    def fit_affine(self, family: str, rows: tuple[Example, ...]) -> None:
        if self.remember_episodes:
            self.episodes.add(family, rows)
        self.parameters.fit(family, rows)

    def session_break(self) -> None:
        if not self.persistent_parameters:
            self.parameters.clear()

    def predict_affine(self, family: str, values: tuple[float, ...]) -> float | None:
        return self.parameters.predict(family, values)

    def develop(self, capability: str, train: tuple[Example, ...], heldout: tuple[Example, ...], evaluator: Evaluator) -> dict[str, object]:
        existing = self.registry.get(capability)
        if existing is not None:
            report = {"origin": "found", "retained": False, "name": existing.name, "trials": 0}
            self.last_development = report
            return report
        if self.remember_episodes:
            self.episodes.add(capability, train)
        if not self.constructor:
            report = {"origin": None, "retained": False, "name": None, "trials": 0}
            self.last_development = report
            return report
        trials = 0
        for proposal in range_proposals():
            self.budget.note_trial()
            trials += 1
            if self.self_approve:
                training_error = evaluator.mean_absolute_error(proposal, train)
                if training_error <= evaluator.tolerance:
                    self.registry.force_unapproved(capability, proposal)
                    report = {
                        "origin": "self_approved",
                        "retained": True,
                        "name": proposal.name,
                        "trials": trials,
                    }
                    self.last_development = report
                    return report
                continue
            approval = evaluator.approve(proposal, heldout)
            if approval is not None:
                self.registry.retain(capability, proposal, approval, evaluator)
                report = {"origin": "constructed", "retained": True, "name": proposal.name, "trials": trials}
                self.last_development = report
                return report
        report = {"origin": None, "retained": False, "name": None, "trials": trials}
        self.last_development = report
        return report

    def search_extensions(
        self,
        capability: str,
        train: tuple[Example, ...],
        catalog: tuple[Procedure, ...],
        order: tuple[int, ...],
        tolerance: float = 1e-8,
    ) -> dict[str, object]:
        """Search a supplied catalog with training rows only.

        The caller supplies the permutation. Held-out rows are not an argument.
        """
        existing = self.registry.get(capability)
        if existing is not None:
            report = {"origin": "found", "name": existing.name, "training_mae": None, "examined": [], "trials": 0, "procedure": existing}
            self.last_development = {key: value for key, value in report.items() if key != "procedure"}
            return report
        if self.budget.constructor_trials >= Budget.max_constructor_trials or not self.constructor:
            origin = "unavailable" if not self.constructor else "budget_exhausted"
            report = {"origin": origin, "name": None, "training_mae": None, "examined": [], "trials": 0, "procedure": None}
            self.last_development = {key: value for key, value in report.items() if key != "procedure"}
            return report
        if self.remember_episodes:
            self.episodes.add(capability, train)
        best: Procedure | None = None
        best_error: float | None = None
        examined: list[str] = []
        trials = 0
        stopped = "catalog"
        for index in order:
            try:
                self.budget.note_trial()
            except BudgetError:
                stopped = "budget"
                break
            trials += 1
            proposal = catalog[int(index)]
            error = training_mean_absolute_error(proposal, train)
            examined.append(proposal.name)
            if best is None or best_error is None or error < best_error:
                best = proposal
                best_error = error
            if error <= tolerance:
                stopped = "training_fit"
                break
        if best is None or best_error is None:
            report = {"origin": "budget_exhausted", "name": None, "training_mae": None, "examined": examined, "trials": trials, "procedure": None, "stopped": stopped}
            self.last_development = {key: value for key, value in report.items() if key != "procedure"}
            return report
        if self.self_approve and best_error <= tolerance:
            self.registry.force_unapproved(capability, best)
            report = {
                "origin": "self_approved",
                "name": best.name,
                "training_mae": best_error,
                "examined": examined,
                "trials": trials,
                "procedure": best,
                "stopped": stopped,
            }
            self.last_development = {key: value for key, value in report.items() if key != "procedure"}
            return report
        if self.self_approve:
            report = {
                "origin": "rejected_on_training",
                "name": best.name,
                "training_mae": best_error,
                "examined": examined,
                "trials": trials,
                "procedure": best,
                "stopped": stopped,
            }
            self.last_development = {key: value for key, value in report.items() if key != "procedure"}
            return report
        report = {
            "origin": "proposed",
            "name": best.name,
            "training_mae": best_error,
            "examined": examined,
            "trials": trials,
            "procedure": best,
            "stopped": stopped,
        }
        self.last_development = {key: value for key, value in report.items() if key != "procedure"}
        return report

    def predict_procedure(self, capability: str, values: tuple[float, ...]) -> float | None:
        procedure = self.registry.get(capability)
        if procedure is None:
            return None
        return procedure.predict(values)

    def resolve(self, capability: str) -> str | None:
        procedure = self.registry.get(capability)
        if procedure is None:
            return None
        return procedure.origin
