"""E264 constructive-capability comparison.

The official seed stream is 264. A separation preflight must use another stream.
The candidate search receives training rows and a permutation. It does not
receive held-out rows.
"""

from __future__ import annotations

import inspect
import sys
import time
from typing import Any

import numpy as np

from architecture_alpha.grammar import (
    TARGET_GT0,
    TARGET_LT0,
    count_greater_than_zero,
    count_less_than_zero,
    extension_catalog,
    grammar_audit,
)
from architecture_alpha.milestone import (
    LINE_HELD,
    LINE_TRAIN,
    LINE_TRANSFER,
    MIN_PROBE,
    OTHER_TRAIN,
    RANGE_HELD,
    RANGE_TRAIN,
    RANGE_TRANSFER,
    AmnesicLearner,
    RetrievalOnly,
    StaticZero,
)
from architecture_alpha.system import Budget, Candidate, Evaluator, Example

OFFICIAL_STREAM = 264
PREFLIGHT_STREAM = 2649
REPLICATES = 20
MAX_REDRAWS = 30
ALPHABET = (-2.0, -1.0, -0.5, 0.0, 0.5, 1.0, 2.0)
TRAIN_LENGTHS = (2, 3, 4, 2, 3, 4)
HELD_LENGTHS = (5, 6, 7, 5)
GENERAL_LENGTHS = (8, 9)
TRANSFER_TRAIN_LENGTHS = (2, 3, 4, 3)
TRANSFER_HELD_LENGTHS = (5, 6)
HELD_OUT_TOLERANCE = 1e-8
AFFINE_TOLERANCE = 1e-6
CATALOG = extension_catalog()
ARM_BUILDERS = (
    "static_zero",
    "retrieval_only",
    "learning_without_persistent_memory",
    "candidate",
    "ablation_no_persistent_parameters",
    "ablation_no_constructor",
    "ablation_self_approval",
    "ablation_single_slot",
)
READINGS = {
    "none_acquired": (
        "The held-out acquisition count is zero. A miss under the frozen trial budget is a recorded result. "
        "Biological mechanism identification is not claimed. The architecture is not accepted."
    ),
    "partial": (
        "Held-out acquisition succeeded on some identifiable replicates and failed on others. "
        "The comparison is one finite hypothesis class under a frozen budget. "
        "Biological mechanism identification is not claimed. The architecture is not accepted."
    ),
    "all_acquired": (
        "Held-out acquisition succeeded on every identifiable replicate. "
        "The comparison is one finite hypothesis class under a frozen budget. "
        "Biological mechanism identification is not claimed. The architecture is not accepted."
    ),
}


def _rng(stream: int, replicate: int, purpose: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([stream, replicate, purpose]))


def _draw_rows(rng: np.random.Generator, lengths: tuple[int, ...], label) -> tuple[Example, ...]:
    rows = []
    for length in lengths:
        values = tuple(float(ALPHABET[int(rng.integers(0, len(ALPHABET)))]) for _ in range(length))
        rows.append(Example(values, float(label(values))))
    return tuple(rows)


def _content_ok(rows: tuple[Example, ...], target: str) -> bool:
    values = [value for row in rows for value in row.x]
    if sum(row.y for row in rows) < 1.0:
        return False
    if target == TARGET_GT0:
        return any(value > 1.0 for value in values) and any(value < 0.0 for value in values) and any(value == 0.0 for value in values) and any(value == 0.5 for value in values)
    if target == TARGET_LT0:
        return any(value < -1.0 for value in values) and any(value > 0.0 for value in values) and any(value == 0.0 for value in values) and any(value == -0.5 for value in values)
    return False


def _unique_target(rows: tuple[Example, ...], target: str) -> bool:
    matches = []
    for procedure in CATALOG:
        error = 0.0
        for row in rows:
            error += abs(procedure.predict(row.x) - row.y)
        if error <= HELD_OUT_TOLERANCE:
            matches.append(procedure.name)
    return matches == [target]


def _draw_split(rng: np.random.Generator, lengths: tuple[int, ...], label, target: str) -> tuple[tuple[Example, ...], int, bool]:
    last = _draw_rows(rng, lengths, label)
    for attempt in range(1, MAX_REDRAWS + 1):
        rows = last if attempt == 1 else _draw_rows(rng, lengths, label)
        last = rows
        if _content_ok(rows, target) and _unique_target(rows, target):
            return rows, attempt, True
    return last, MAX_REDRAWS, False


def _rows_payload(rows: tuple[Example, ...]) -> list[dict[str, object]]:
    return [{"x": list(row.x), "y": row.y} for row in rows]


def generate_replicate(replicate: int, stream: int) -> dict[str, Any]:
    if stream == OFFICIAL_STREAM and replicate not in range(REPLICATES):
        raise RuntimeError("official replicates are 0 through 19")
    primary_train, train_draws, train_ok = _draw_split(_rng(stream, replicate, 1), TRAIN_LENGTHS, count_greater_than_zero, TARGET_GT0)
    primary_held, held_draws, held_ok = _draw_split(_rng(stream, replicate, 2), HELD_LENGTHS, count_greater_than_zero, TARGET_GT0)
    general, general_draws, general_ok = _draw_split(_rng(stream, replicate, 3), GENERAL_LENGTHS, count_greater_than_zero, TARGET_GT0)
    transfer_train, transfer_train_draws, transfer_train_ok = _draw_split(_rng(stream, replicate, 4), TRANSFER_TRAIN_LENGTHS, count_less_than_zero, TARGET_LT0)
    transfer_held, transfer_held_draws, transfer_held_ok = _draw_split(_rng(stream, replicate, 5), TRANSFER_HELD_LENGTHS, count_less_than_zero, TARGET_LT0)
    identifiable = train_ok and held_ok and general_ok and transfer_train_ok and transfer_held_ok
    return {
        "replicate": replicate,
        "identifiable": identifiable,
        "redraws": {
            "train": train_draws,
            "heldout": held_draws,
            "generalization": general_draws,
            "transfer_train": transfer_train_draws,
            "transfer_heldout": transfer_held_draws,
        },
        "train": primary_train,
        "heldout": primary_held,
        "generalization": general,
        "transfer_train": transfer_train,
        "transfer_heldout": transfer_held,
    }


def separation_preflight(stream: int = PREFLIGHT_STREAM, replicates: int = REPLICATES) -> dict[str, int]:
    if stream == OFFICIAL_STREAM:
        raise RuntimeError("preflight must not use the official stream")
    identifiable = 0
    worst = 0
    for replicate in range(replicates):
        item = generate_replicate(replicate, stream)
        identifiable += int(item["identifiable"])
        worst = max(worst, max(item["redraws"].values()))
    return {"stream": stream, "replicates": replicates, "identifiable": identifiable, "worst_redraws": worst}


def _new_arm(name: str) -> Any:
    if name == "static_zero":
        return StaticZero()
    if name == "retrieval_only":
        return RetrievalOnly()
    if name == "learning_without_persistent_memory":
        return AmnesicLearner()
    if name == "candidate":
        return Candidate()
    if name == "ablation_no_persistent_parameters":
        return Candidate(persistent_parameters=False)
    if name == "ablation_no_constructor":
        return Candidate(constructor=False)
    if name == "ablation_self_approval":
        return Candidate(self_approve=True)
    if name == "ablation_single_slot":
        return Candidate(single_slot=True)
    raise KeyError(name)


def _mae(predict, rows: tuple[Example, ...], capability: str) -> float | None:
    errors = []
    for row in rows:
        predicted = predict(capability, row.x)
        if predicted is None:
            return None
        errors.append(abs(float(predicted) - row.y))
    return float(sum(errors) / len(errors))


def _pass(error: float | None, tolerance: float) -> bool:
    return error is not None and error <= tolerance


def _public_report(report: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in report.items() if key != "procedure"}


def _extend(arm: Any, capability: str, train: tuple[Example, ...], held: tuple[Example, ...], order: tuple[int, ...], evaluator: Evaluator) -> dict[str, Any]:
    if hasattr(arm, "search_extensions"):
        report = arm.search_extensions(capability, train, CATALOG, order, HELD_OUT_TOLERANCE)
    elif hasattr(arm, "episodes"):
        arm.episodes.add(capability, train)
        report = {"origin": "retrieved_examples", "name": None, "training_mae": None, "examined": [], "trials": 0, "procedure": None, "stopped": "not_a_constructor"}
    else:
        report = {"origin": "unavailable", "name": None, "training_mae": None, "examined": [], "trials": 0, "procedure": None, "stopped": "not_a_constructor"}
    procedure = report.get("procedure")
    proposal_error = None
    if procedure is not None:
        proposal_error = evaluator.mean_absolute_error(procedure, held)
        if report["origin"] == "proposed":
            approval = evaluator.approve(procedure, held)
            if approval is not None:
                arm.registry.retain(capability, procedure, approval, evaluator)
                report["origin"] = "extended"
            else:
                report["origin"] = "search_failed"
    stored = _mae(arm.predict_procedure, held, capability) if hasattr(arm, "predict_procedure") else None
    public = _public_report(report)
    public["proposal_heldout_mae"] = proposal_error
    public["stored_heldout_mae"] = stored
    public["retained"] = public["origin"] in {"extended", "self_approved", "found"}
    public["heldout_passed"] = bool(public["retained"] and _pass(stored, HELD_OUT_TOLERANCE))
    return public


def _run_arm(arm: Any, case: dict[str, Any], primary_order: tuple[int, ...], transfer_order: tuple[int, ...]) -> dict[str, Any]:
    evaluator = Evaluator()
    started = time.perf_counter_ns()
    arm.fit_affine("affine_a", LINE_TRAIN)
    acquisition = _mae(arm.predict_affine, LINE_HELD, "affine_a")
    arm.session_break()
    retention = _mae(arm.predict_affine, LINE_HELD, "affine_a")
    transfer = _mae(arm.predict_affine, LINE_TRANSFER, "affine_a")
    arm.fit_affine("affine_b", OTHER_TRAIN)
    interference = _mae(arm.predict_affine, LINE_HELD, "affine_a")
    range_development = _public_report(arm.develop("range", RANGE_TRAIN, RANGE_HELD, evaluator))
    range_acquisition = _mae(arm.predict_procedure, RANGE_HELD, "range")
    range_transfer = _mae(arm.predict_procedure, RANGE_TRANSFER, "range")
    min_development = _public_report(arm.develop("min", (Example(MIN_PROBE, 1.0),), (Example(MIN_PROBE, 1.0),), evaluator))
    count = _extend(arm, "count_gt0", case["train"], case["heldout"], primary_order, evaluator)
    arm.session_break()
    count_retention = _mae(arm.predict_procedure, case["heldout"], "count_gt0")
    count_general = _mae(arm.predict_procedure, case["generalization"], "count_gt0")
    related = _extend(arm, "count_lt0", case["transfer_train"], case["transfer_heldout"], transfer_order, evaluator)
    interference_after = _mae(arm.predict_affine, LINE_HELD, "affine_a")
    elapsed = time.perf_counter_ns() - started
    return {
        "line_acquisition_passed": _pass(acquisition, AFFINE_TOLERANCE),
        "line_retention_passed": _pass(retention, AFFINE_TOLERANCE),
        "line_transfer_passed": _pass(transfer, AFFINE_TOLERANCE),
        "line_interference_passed": _pass(interference, AFFINE_TOLERANCE),
        "line_interference_after_extension": _pass(interference_after, AFFINE_TOLERANCE),
        "range_acquired": _pass(range_acquisition, HELD_OUT_TOLERANCE),
        "range_transferred": _pass(range_transfer, HELD_OUT_TOLERANCE),
        "range_development": range_development,
        "min_origin": min_development.get("origin"),
        "count_gt0": count,
        "count_retention_passed": _pass(count_retention, HELD_OUT_TOLERANCE),
        "count_generalization_passed": _pass(count_general, HELD_OUT_TOLERANCE),
        "count_lt0": related,
        "budget": arm.budget.snapshot(),
        "wall_time_ns": elapsed,
    }


def _order(stream: int, replicate: int, purpose: int) -> tuple[int, ...]:
    permutation = _rng(stream, replicate, purpose).permutation(len(CATALOG))
    return tuple(int(index) for index in permutation)


def _advantages(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    metrics = (
        ("count_heldout", ("count_gt0", "heldout_passed")),
        ("count_retention", ("count_retention_passed",)),
        ("count_generalization", ("count_generalization_passed",)),
        ("count_transfer", ("count_lt0", "heldout_passed")),
        ("line_interference", ("line_interference_after_extension",)),
        ("range_acquisition", ("range_acquired",)),
    )
    claims = []
    identifiable = [row for row in rows if row["identifiable"]]
    for metric, path in metrics:
        def read(arm: dict[str, Any], path: tuple[str, ...] = path) -> bool:
            value: Any = arm
            for key in path:
                value = value[key]
            return bool(value)

        candidate_hits = sum(read(row["arms"]["candidate"]) for row in identifiable)
        if candidate_hits < 1:
            continue
        for name in ARM_BUILDERS:
            if name == "candidate":
                continue
            other_hits = sum(read(row["arms"][name]) for row in identifiable)
            if candidate_hits > other_hits:
                claims.append({"metric": metric, "baseline": name, "candidate_hits": candidate_hits, "baseline_hits": other_hits, "identifiable_replicates": len(identifiable)})
    return claims


def _counts(rows: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    identifiable = [row for row in rows if row["identifiable"]]
    summary = {}
    for name in ARM_BUILDERS:
        summary[name] = {
            "count_heldout": sum(row["arms"][name]["count_gt0"]["heldout_passed"] for row in identifiable),
            "count_retention": sum(row["arms"][name]["count_retention_passed"] for row in identifiable),
            "count_generalization": sum(row["arms"][name]["count_generalization_passed"] for row in identifiable),
            "count_transfer": sum(row["arms"][name]["count_lt0"]["heldout_passed"] for row in identifiable),
            "range_acquired": sum(row["arms"][name]["range_acquired"] for row in identifiable),
            "line_interference_after_extension": sum(row["arms"][name]["line_interference_after_extension"] for row in identifiable),
            "budget_exhausted": sum(row["arms"][name]["count_gt0"]["origin"] == "budget_exhausted" for row in identifiable),
            "search_failed": sum(row["arms"][name]["count_gt0"]["origin"] == "search_failed" for row in identifiable),
            "extended": sum(row["arms"][name]["count_gt0"]["origin"] == "extended" for row in identifiable),
            "self_approved": sum(row["arms"][name]["count_gt0"]["origin"] == "self_approved" for row in identifiable),
        }
    return summary


def _reading(acquired: int, identifiable: int) -> str:
    if identifiable == 0 or acquired == 0:
        return "none_acquired"
    if acquired == identifiable:
        return "all_acquired"
    return "partial"


def run_e264() -> dict[str, Any]:
    if "heldout" in inspect.signature(Candidate.search_extensions).parameters:
        raise RuntimeError("extension search must not accept held-out rows")
    if Budget.max_constructor_trials != 4 or Budget.max_episodes != 64 or Budget.max_procedures != 8 or Budget.max_parameter_slots != 4 or Budget.max_design_rows != 32:
        raise RuntimeError("E264 refuses to run with an enlarged budget")
    audit = grammar_audit(RANGE_HELD + RANGE_TRANSFER)
    if audit["outside_closed_grammar"] is not True or audit["g1_contains_target"] is not True:
        raise RuntimeError("E264 task family failed the frozen grammar audit")
    started = time.perf_counter_ns()
    cpu_started = time.process_time_ns()
    replicates = []
    for replicate in range(REPLICATES):
        case = generate_replicate(replicate, OFFICIAL_STREAM)
        primary_order = _order(OFFICIAL_STREAM, replicate, 6)
        transfer_order = _order(OFFICIAL_STREAM, replicate, 7)
        arm_order = [ARM_BUILDERS[int(index)] for index in _rng(OFFICIAL_STREAM, replicate, 8).permutation(len(ARM_BUILDERS))]
        arms = {}
        for name in arm_order:
            arms[name] = _run_arm(_new_arm(name), case, primary_order, transfer_order)
        target_position = primary_order.index(next(index for index, procedure in enumerate(CATALOG) if procedure.name == TARGET_GT0))
        replicates.append(
            {
                "replicate": replicate,
                "identifiable": case["identifiable"],
                "redraws": case["redraws"],
                "arm_order": arm_order,
                "target_position": target_position,
                "train": _rows_payload(case["train"]),
                "heldout": _rows_payload(case["heldout"]),
                "generalization": _rows_payload(case["generalization"]),
                "transfer_train": _rows_payload(case["transfer_train"]),
                "transfer_heldout": _rows_payload(case["transfer_heldout"]),
                "arms": arms,
            }
        )
    identifiable = sum(row["identifiable"] for row in replicates)
    acquired = sum(row["identifiable"] and row["arms"]["candidate"]["count_gt0"]["heldout_passed"] for row in replicates)
    reading_key = _reading(acquired, identifiable)
    rss = None
    try:
        import psutil

        rss = int(psutil.Process().memory_info().rss)
    except ImportError:
        rss = None
    return {
        "experiment_id": "E264",
        "prototype": "architecture_alpha",
        "task_family": "count_elements_strictly_greater_than_zero",
        "related_task": "count_elements_strictly_less_than_zero",
        "seed_stream": OFFICIAL_STREAM,
        "seed_rule": "SeedSequence([264, replicate, purpose]) with purposes 1 train, 2 held-out, 3 generalization, 4 transfer train, 5 transfer held-out, 6 proposal order, 7 transfer order, 8 arm order",
        "replicates": REPLICATES,
        "grammar_audit": audit,
        "hypothesis_class_size": len(CATALOG),
        "constructor_trial_budget": Budget.max_constructor_trials,
        "budget_enlarged": False,
        "heldout_visible_to_search": False,
        "solution_selected_by_capability_name": False,
        "gap_exceeds_trial_budget": bool(audit["outside_closed_grammar"] and len(CATALOG) > Budget.max_constructor_trials),
        "identifiable_replicates": identifiable,
        "candidate_heldout_acquisitions": acquired,
        "reading_key": reading_key,
        "reading": READINGS[reading_key],
        "arm_counts": _counts(replicates),
        "advantage_claims": _advantages(replicates),
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "general_intelligence_claimed": False,
        "biological_data_used": False,
        "biological_refit": False,
        "mechanism_interpretation_allowed": False,
        "architecture_decision_follows": False,
        "comparison_is_synthetic": True,
        "gpu_used": any(name in sys.modules for name in ("torch", "cupy", "tensorflow")),
        "gpu_measured": False,
        "gpu_note": "The prototype does not allocate GPU memory. gpu_used is true only if a GPU library was already imported.",
        "process_rss_bytes": rss,
        "process_rss_note": "Resident memory is the whole Python process, not an incremental model cost.",
        "wall_time_ns": time.perf_counter_ns() - started,
        "process_time_ns": time.process_time_ns() - cpu_started,
        "evidence": {
            "implementation_verification": "established",
            "synthetic_mechanism_evidence": "not_established",
            "biological_correspondence": "not_established",
            "architectural_evidence": "not_established",
        },
        "replicates_detail": replicates,
    }
