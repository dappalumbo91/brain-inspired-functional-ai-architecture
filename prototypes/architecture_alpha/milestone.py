"""First Architecture Alpha comparison. Thresholds are the D-038 plan."""

from __future__ import annotations

import time
from typing import Any

from architecture_alpha.system import (
    Budget,
    Candidate,
    EpisodicMemory,
    Evaluator,
    Example,
    ParameterMemory,
)

AFFINE_TOLERANCE = 1e-6
PROCEDURE_TOLERANCE = 1e-8

LINE_TRAIN = tuple(Example((float(value),), 2.0 * value + 1.0) for value in range(8))
LINE_HELD = tuple(Example((float(value),), 2.0 * value + 1.0) for value in range(10, 16))
LINE_TRANSFER = tuple(Example((float(value),), 2.0 * value + 1.0) for value in range(30, 34))
OTHER_TRAIN = tuple(Example((float(value),), -float(value) + 4.0) for value in range(8))
RANGE_TRAIN = (
    Example((0.0, 1.0, 2.0), 2.0),
    Example((0.0, 3.0), 3.0),
    Example((0.0, 4.0, 1.0), 4.0),
)
RANGE_HELD = (
    Example((2.0, 5.0, 3.0), 3.0),
    Example((1.0, 1.0, 4.0), 3.0),
)
RANGE_TRANSFER = (
    Example((5.0, 5.0, 9.0, 7.0), 4.0),
    Example((-2.0, 2.0), 4.0),
)
MIN_PROBE = (3.0, 1.0, 2.0)


class StaticZero:
    def __init__(self) -> None:
        self.budget = Budget()

    def fit_affine(self, family: str, rows: tuple[Example, ...]) -> None:
        del family, rows

    def session_break(self) -> None:
        return None

    def predict_affine(self, family: str, values: tuple[float, ...]) -> float:
        del family, values
        return 0.0

    def develop(self, capability: str, train: tuple[Example, ...], heldout: tuple[Example, ...], evaluator: Evaluator) -> dict[str, object]:
        del capability, train, heldout, evaluator
        return {"origin": None, "retained": False, "name": None, "trials": 0}

    def predict_procedure(self, capability: str, values: tuple[float, ...]) -> float:
        del capability, values
        return 0.0

    def resolve(self, capability: str) -> None:
        del capability
        return None


class RetrievalOnly:
    def __init__(self) -> None:
        self.budget = Budget()
        self.episodes = EpisodicMemory(self.budget)

    def fit_affine(self, family: str, rows: tuple[Example, ...]) -> None:
        self.episodes.add(family, rows)

    def session_break(self) -> None:
        return None

    def predict_affine(self, family: str, values: tuple[float, ...]) -> float | None:
        del family
        return self.episodes.nearest(values)

    def develop(self, capability: str, train: tuple[Example, ...], heldout: tuple[Example, ...], evaluator: Evaluator) -> dict[str, object]:
        del heldout, evaluator
        self.episodes.add(capability, train)
        return {"origin": "retrieved_examples", "retained": False, "name": None, "trials": 0}

    def predict_procedure(self, capability: str, values: tuple[float, ...]) -> float | None:
        del capability
        return self.episodes.nearest(values)

    def resolve(self, capability: str) -> None:
        del capability
        return None


class AmnesicLearner:
    def __init__(self) -> None:
        self.budget = Budget()
        self.parameters = ParameterMemory(self.budget, single_slot=True)

    def fit_affine(self, family: str, rows: tuple[Example, ...]) -> None:
        del family
        self.parameters.fit("current", rows)

    def session_break(self) -> None:
        self.parameters.clear()

    def predict_affine(self, family: str, values: tuple[float, ...]) -> float | None:
        del family
        return self.parameters.predict("current", values)

    def develop(self, capability: str, train: tuple[Example, ...], heldout: tuple[Example, ...], evaluator: Evaluator) -> dict[str, object]:
        del capability, train, heldout, evaluator
        return {"origin": None, "retained": False, "name": None, "trials": 0}

    def predict_procedure(self, capability: str, values: tuple[float, ...]) -> None:
        del capability
        return None

    def resolve(self, capability: str) -> None:
        del capability
        return None


def _mae(predict, rows: tuple[Example, ...], *args: str) -> float | None:
    errors = []
    for row in rows:
        predicted = predict(*args, row.x)
        if predicted is None:
            return None
        errors.append(abs(float(predicted) - row.y))
    return float(sum(errors) / len(errors))


def _pass(error: float | None, tolerance: float) -> bool:
    return error is not None and error <= tolerance


def _run_arm(arm: Any) -> dict[str, Any]:
    evaluator = Evaluator()
    started = time.perf_counter_ns()
    arm.fit_affine("affine_a", LINE_TRAIN)
    acquisition = _mae(arm.predict_affine, LINE_HELD, "affine_a")
    arm.session_break()
    retention = _mae(arm.predict_affine, LINE_HELD, "affine_a")
    transfer = _mae(arm.predict_affine, LINE_TRANSFER, "affine_a")
    arm.fit_affine("affine_b", OTHER_TRAIN)
    interference = _mae(arm.predict_affine, LINE_HELD, "affine_a")
    development = arm.develop("range", RANGE_TRAIN, RANGE_HELD, evaluator)
    range_acquisition = _mae(arm.predict_procedure, RANGE_HELD, "range")
    range_transfer = _mae(arm.predict_procedure, RANGE_TRANSFER, "range")
    min_development = arm.develop("min", (Example(MIN_PROBE, 1.0),), (Example(MIN_PROBE, 1.0),), evaluator)
    min_origin = min_development["origin"]
    min_prediction = arm.predict_procedure("min", MIN_PROBE)
    elapsed = time.perf_counter_ns() - started
    return {
        "line_acquisition_mae": acquisition,
        "line_retention_mae": retention,
        "line_transfer_mae": transfer,
        "line_interference_mae": interference,
        "line_acquisition_passed": _pass(acquisition, AFFINE_TOLERANCE),
        "line_retention_passed": _pass(retention, AFFINE_TOLERANCE),
        "line_transfer_passed": _pass(transfer, AFFINE_TOLERANCE),
        "line_interference_passed": _pass(interference, AFFINE_TOLERANCE),
        "range_development": development,
        "range_acquisition_mae": range_acquisition,
        "range_transfer_mae": range_transfer,
        "range_acquired": _pass(range_acquisition, PROCEDURE_TOLERANCE),
        "range_transferred": _pass(range_transfer, PROCEDURE_TOLERANCE),
        "min_origin": min_origin,
        "min_prediction": min_prediction,
        "budget": arm.budget.snapshot(),
        "wall_time_ns": elapsed,
    }


def _advantages(arms: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    metrics = (
        ("line_acquisition", "line_acquisition_passed"),
        ("line_retention", "line_retention_passed"),
        ("line_transfer", "line_transfer_passed"),
        ("line_interference", "line_interference_passed"),
        ("range_acquisition", "range_acquired"),
        ("range_transfer", "range_transferred"),
    )
    claims = []
    candidate = arms["candidate"]
    for metric, key in metrics:
        if not candidate[key]:
            continue
        for name, row in arms.items():
            if name == "candidate" or row[key]:
                continue
            claims.append({"metric": metric, "baseline": name})
    return claims


def _process_rss() -> int | None:
    try:
        import psutil
    except ImportError:
        return None
    return int(psutil.Process().memory_info().rss)


def run_comparison() -> dict[str, Any]:
    arms = {
        "static_zero": _run_arm(StaticZero()),
        "retrieval_only": _run_arm(RetrievalOnly()),
        "learning_without_persistent_memory": _run_arm(AmnesicLearner()),
        "candidate": _run_arm(Candidate()),
        "ablation_no_persistent_parameters": _run_arm(Candidate(persistent_parameters=False)),
        "ablation_no_constructor": _run_arm(Candidate(constructor=False)),
        "ablation_self_approval": _run_arm(Candidate(self_approve=True)),
        "ablation_single_slot": _run_arm(Candidate(single_slot=True)),
    }
    return {
        "prototype": "architecture_alpha",
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "general_intelligence_claimed": False,
        "biological_data_used": False,
        "comparison_is_synthetic": True,
        "gpu_used": False,
        "gpu_measured": False,
        "gpu_note": "The prototype does not allocate GPU memory.",
        "process_rss_bytes": _process_rss(),
        "process_rss_note": "Resident memory is the whole Python process, not an incremental model cost.",
        "advantage_claims": _advantages(arms),
        "arms": arms,
        "thresholds": {"affine_mae": AFFINE_TOLERANCE, "procedure_mae": PROCEDURE_TOLERANCE},
    }
