"""E265 adaptive program construction.

Three strategies share one setup and then receive the same four incremental
constructor trials. Historical setup trials are recorded separately. The
declared budget constants stay at the E264 limits.

The example-driven grammar reads training rows only. It does not read held-out
rows and it does not select a program by capability name.
"""

from __future__ import annotations

import inspect
import sys
import time
from typing import Any

import numpy as np

from architecture_alpha.e264 import generate_replicate
from architecture_alpha.grammar import (
    TARGET_GT0,
    TARGET_LT0,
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
)
from architecture_alpha.system import (
    Budget,
    Candidate,
    Evaluator,
    Example,
    Procedure,
    range_proposals,
    training_mean_absolute_error,
)

OFFICIAL_STREAM = 265
PREFLIGHT_STREAM = 2659
REPLICATES = 20
HELD_OUT_TOLERANCE = 1e-8
AFFINE_TOLERANCE = 1e-6
INCREMENTAL_TRIALS = 4
ARMS = ("original_allocation", "targeted_fold", "example_driven")
CATALOG = extension_catalog()
CLOSED = range_proposals()
PAD_PIVOTS = (1.0, -1.0)


def _rng(stream: int, replicate: int, purpose: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([stream, replicate, purpose]))


def _order(stream: int, replicate: int, purpose: int, size: int) -> tuple[int, ...]:
    if size <= 0:
        return ()
    return tuple(int(index) for index in _rng(stream, replicate, purpose).permutation(size))


def _format_pivot(pivot: float) -> str:
    return format(float(pivot), ".12g")


def _schema(rows: tuple[Example, ...]) -> str:
    for row in rows:
        if abs(row.y - round(row.y)) > HELD_OUT_TOLERANCE:
            return "sum"
        if row.y < -HELD_OUT_TOLERANCE or row.y - len(row.x) > HELD_OUT_TOLERANCE:
            return "sum"
    return "count"


def _threshold_program(schema: str, direction: str, pivot: float) -> Procedure:
    def program(values: tuple[float, ...], schema: str = schema, direction: str = direction, pivot: float = pivot) -> float:
        accumulator = 0.0
        for value in values:
            matched = float(value) > pivot if direction == "gt" else float(value) < pivot
            if not matched:
                continue
            accumulator = accumulator + 1.0 if schema == "count" else accumulator + float(value)
        return accumulator

    name = f"threshold:{schema}:{direction}:{_format_pivot(pivot)}"
    return Procedure(name, program, "synthesized")


def propose_from_training(rows: tuple[Example, ...]) -> dict[str, Any]:
    """Propose at most four threshold programs from training rows.

    Pivot 0 is the origin of the number line. The other pivots are the minimum,
    median, and maximum of the pooled training values, then 1 and -1 only when
    fewer than four pivots were produced. Direction is the sign of one covariance
    between the labels and a count of values above the training median.
    """
    if not rows:
        return {
            "schema": None,
            "direction": None,
            "pivots": [],
            "covariance": None,
            "median": None,
            "programs": (),
            "training_rows_read": 0,
            "pooled_values_read": 0,
            "covariance_probes": 0,
            "heldout_rows_read": 0,
        }
    pooled = [float(value) for row in rows for value in row.x]
    median = float(np.median(np.asarray(pooled, dtype=float)))
    probe = [float(sum(value > median for value in row.x)) for row in rows]
    labels = np.asarray([row.y for row in rows], dtype=float)
    probe_values = np.asarray(probe, dtype=float)
    covariance = float(np.mean((probe_values - probe_values.mean()) * (labels - labels.mean())))
    direction = "gt" if covariance >= 0.0 else "lt"
    schema = _schema(rows)
    ordered = [0.0, float(np.min(pooled)), median, float(np.max(pooled))]
    pivots: list[float] = []
    for pivot in ordered + list(PAD_PIVOTS):
        if any(abs(pivot - earlier) <= HELD_OUT_TOLERANCE for earlier in pivots):
            continue
        pivots.append(float(pivot))
        if len(pivots) == INCREMENTAL_TRIALS:
            break
    programs = tuple(_threshold_program(schema, direction, pivot) for pivot in pivots)
    return {
        "schema": schema,
        "direction": direction,
        "pivots": pivots,
        "covariance": covariance,
        "median": median,
        "programs": programs,
        "training_rows_read": len(rows),
        "pooled_values_read": len(pooled),
        "covariance_probes": 1,
        "heldout_rows_read": 0,
    }


def _public_generation(proposal: dict[str, Any] | None) -> dict[str, Any] | None:
    if proposal is None:
        return None
    return {
        "schema": proposal["schema"],
        "direction": proposal["direction"],
        "pivots": list(proposal["pivots"]),
        "covariance": proposal["covariance"],
        "median": proposal["median"],
        "candidate_names": [program.name for program in proposal["programs"]],
        "training_rows_read": proposal["training_rows_read"],
        "pooled_values_read": proposal["pooled_values_read"],
        "covariance_probes": proposal["covariance_probes"],
        "heldout_rows_read": proposal["heldout_rows_read"],
        "candidates_emitted": len(proposal["programs"]),
    }


def _catalog_for(strategy: str, proposal: dict[str, Any] | None, permutation: tuple[int, ...]) -> tuple[tuple[Procedure, ...], tuple[int, ...]]:
    if strategy == "original_allocation":
        catalog = CLOSED + CATALOG
        order = tuple(range(len(CLOSED))) + tuple(index + len(CLOSED) for index in permutation)
        return catalog, order
    if strategy == "targeted_fold":
        return CATALOG, permutation
    if strategy == "example_driven":
        programs = () if proposal is None else tuple(proposal["programs"])
        return programs, tuple(range(len(programs)))
    raise KeyError(strategy)


def _failure_class(report: dict[str, Any], behavior_in_language: bool) -> str:
    if report["heldout_passed"]:
        return "acquired"
    if report["origin"] == "budget_exhausted" and report["trials"] == 0:
        return "budget_exhaustion"
    if report["origin"] == "construction_failure":
        return "construction_failure"
    examined_behavior = bool(report["behavior_examined"])
    if not behavior_in_language:
        return "search_space_insufficiency"
    if not examined_behavior:
        return "search_failure"
    return "validation_failure"


def _behavior_examined(strategy: str, examined: list[str], training_mae: float | None, task_target: str) -> bool:
    if strategy == "example_driven":
        return training_mae is not None and training_mae <= HELD_OUT_TOLERANCE
    return task_target in examined


def _extend(
    arm: Candidate,
    strategy: str,
    capability: str,
    train: tuple[Example, ...],
    held: tuple[Example, ...],
    permutation: tuple[int, ...],
    stream: int,
    replicate: int,
    purpose: int,
    task_target: str,
    evaluator: Evaluator,
) -> dict[str, Any]:
    if arm.self_approve:
        raise RuntimeError("E265 candidates cannot approve themselves")
    if arm.budget.constructor_trials > INCREMENTAL_TRIALS:
        raise RuntimeError("incremental constructor counter exceeded four")
    proposal = None
    if strategy == "example_driven":
        proposal = propose_from_training(train)
        if proposal["heldout_rows_read"] != 0:
            raise RuntimeError("example-driven generation read held-out rows")
        if not proposal["programs"]:
            public = {
                "origin": "construction_failure",
                "name": None,
                "training_mae": None,
                "examined": [],
                "trials": 0,
                "stopped": "no_candidate",
                "behavior_examined": False,
                "proposal_heldout_mae": None,
                "stored_heldout_mae": None,
                "retained": False,
                "heldout_passed": False,
                "generation": _public_generation(proposal),
            }
            public["failure_class"] = _failure_class(public, False)
            return public
    elif strategy not in ARMS:
        raise KeyError(strategy)
    catalog, base_order = _catalog_for(strategy, proposal, permutation)
    if strategy == "example_driven":
        order = _order(stream, replicate, purpose, len(catalog))
    else:
        order = base_order
    report = arm.search_extensions(capability, train, catalog, order, HELD_OUT_TOLERANCE)
    if report["origin"] in {"self_approved", "found"}:
        raise RuntimeError("E265 search retained a program without held-out approval")
    procedure = report.get("procedure")
    proposal_error = None
    if procedure is not None and report["origin"] == "proposed":
        proposal_error = evaluator.mean_absolute_error(procedure, held)
        approval = evaluator.approve(procedure, held)
        if approval is not None:
            arm.registry.retain(capability, procedure, approval, evaluator)
            report["origin"] = "extended"
        else:
            report["origin"] = "search_failed"
    examined = list(report["examined"])
    training_mae = None if report["training_mae"] is None else float(report["training_mae"])
    if strategy == "example_driven":
        behavior_in_language = training_mae is not None and training_mae <= HELD_OUT_TOLERANCE
        if report.get("stopped") == "training_fit":
            behavior_in_language = True
    else:
        behavior_in_language = True
    stored = None
    retained_now = report["origin"] == "extended"
    if retained_now:
        errors = []
        for row in held:
            predicted = arm.predict_procedure(capability, row.x)
            if predicted is None:
                errors = None
                break
            errors.append(abs(float(predicted) - row.y))
        stored = None if errors is None else float(sum(errors) / len(errors))
    public = {
        "origin": report["origin"],
        "name": report["name"],
        "training_mae": training_mae,
        "examined": examined,
        "trials": int(report["trials"]),
        "stopped": report.get("stopped"),
        "behavior_examined": _behavior_examined(strategy, examined, training_mae, task_target),
        "proposal_heldout_mae": proposal_error,
        "stored_heldout_mae": stored,
        "retained": retained_now,
        "heldout_passed": bool(retained_now and stored is not None and stored <= HELD_OUT_TOLERANCE),
        "generation": _public_generation(proposal),
    }
    public["failure_class"] = _failure_class(public, behavior_in_language)
    return public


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


def _shared_prefix(arm: Candidate, evaluator: Evaluator) -> dict[str, Any]:
    arm.fit_affine("affine_a", LINE_TRAIN)
    acquisition = _mae(arm.predict_affine, LINE_HELD, "affine_a")
    arm.session_break()
    retention = _mae(arm.predict_affine, LINE_HELD, "affine_a")
    transfer = _mae(arm.predict_affine, LINE_TRANSFER, "affine_a")
    arm.fit_affine("affine_b", OTHER_TRAIN)
    interference = _mae(arm.predict_affine, LINE_HELD, "affine_a")
    range_development = arm.develop("range", RANGE_TRAIN, RANGE_HELD, evaluator)
    range_acquisition = _mae(arm.predict_procedure, RANGE_HELD, "range")
    range_transfer = _mae(arm.predict_procedure, RANGE_TRANSFER, "range")
    min_development = arm.develop("min", (Example(MIN_PROBE, 1.0),), (Example(MIN_PROBE, 1.0),), evaluator)
    min_prediction = arm.predict_procedure("min", MIN_PROBE)
    historical = arm.budget.snapshot()
    arm.budget.constructor_trials = 0
    if arm.budget.constructor_trials != 0:
        raise RuntimeError("incremental trial counter was not reset")
    return {
        "line_acquisition_passed": _pass(acquisition, AFFINE_TOLERANCE),
        "line_retention_passed": _pass(retention, AFFINE_TOLERANCE),
        "line_transfer_passed": _pass(transfer, AFFINE_TOLERANCE),
        "line_interference_passed": _pass(interference, AFFINE_TOLERANCE),
        "range_acquired": _pass(range_acquisition, HELD_OUT_TOLERANCE),
        "range_transferred": _pass(range_transfer, HELD_OUT_TOLERANCE),
        "range_origin": range_development.get("origin"),
        "range_trials": int(range_development.get("trials", 0)),
        "min_origin": min_development.get("origin"),
        "min_retained": min_prediction is not None and abs(float(min_prediction) - 1.0) <= HELD_OUT_TOLERANCE,
        "historical_budget": historical,
    }


def _run_arm(
    strategy: str,
    case: dict[str, Any],
    permutation: tuple[int, ...],
    transfer_permutation: tuple[int, ...],
    stream: int,
    replicate: int,
) -> dict[str, Any]:
    evaluator = Evaluator()
    arm = Candidate()
    started = time.perf_counter_ns()
    cpu_started = time.process_time_ns()
    prefix = _shared_prefix(arm, evaluator)
    primary = _extend(arm, strategy, "count_gt0", case["train"], case["heldout"], permutation, stream, replicate, 9, TARGET_GT0, evaluator)
    arm.session_break()
    count_retention = _mae(arm.predict_procedure, case["heldout"], "count_gt0")
    count_general = _mae(arm.predict_procedure, case["generalization"], "count_gt0")
    related = _extend(
        arm,
        strategy,
        "count_lt0",
        case["transfer_train"],
        case["transfer_heldout"],
        transfer_permutation,
        stream,
        replicate,
        10,
        TARGET_LT0,
        evaluator,
    )
    interference_after = _mae(arm.predict_affine, LINE_HELD, "affine_a")
    range_after = _mae(arm.predict_procedure, RANGE_HELD, "range")
    min_after = arm.predict_procedure("min", MIN_PROBE)
    incremental = arm.budget.snapshot()
    elapsed = time.perf_counter_ns() - started
    historical_trials = int(prefix["historical_budget"]["constructor_trials"])
    incremental_trials = int(incremental["constructor_trials"])
    return {
        **prefix,
        "count_gt0": primary,
        "count_retention_passed": _pass(count_retention, HELD_OUT_TOLERANCE),
        "count_generalization_passed": _pass(count_general, HELD_OUT_TOLERANCE),
        "count_lt0": related,
        "line_interference_after_extension": _pass(interference_after, AFFINE_TOLERANCE),
        "range_after_extension": _pass(range_after, HELD_OUT_TOLERANCE),
        "min_after_extension": min_after is not None and abs(float(min_after) - 1.0) <= HELD_OUT_TOLERANCE,
        "incremental_budget": incremental,
        "historical_constructor_trials": historical_trials,
        "incremental_constructor_trials": incremental_trials,
        "total_constructor_executions": historical_trials + incremental_trials,
        "wall_time_ns": elapsed,
        "process_time_ns": time.process_time_ns() - cpu_started,
    }


def _rows_payload(rows: tuple[Example, ...]) -> list[dict[str, object]]:
    return [{"x": list(row.x), "y": row.y} for row in rows]


def _assert_budget_constants() -> None:
    if (
        Budget.max_constructor_trials != INCREMENTAL_TRIALS
        or Budget.max_episodes != 64
        or Budget.max_procedures != 8
        or Budget.max_parameter_slots != 4
        or Budget.max_design_rows != 32
    ):
        raise RuntimeError("E265 refuses to run with an enlarged budget")


def _assert_search_boundary() -> None:
    if "heldout" in inspect.signature(Candidate.search_extensions).parameters:
        raise RuntimeError("extension search must not accept held-out rows")
    if "heldout" in inspect.signature(propose_from_training).parameters:
        raise RuntimeError("example-driven generation must not accept held-out rows")
    constants = propose_from_training.__code__.co_consts
    if any(item in constants for item in (TARGET_GT0, TARGET_LT0, "count_gt0", "count_lt0", "fold:gt0:inc:keep")):
        raise RuntimeError("example-driven generation names the target procedure")


def generation_preflight(stream: int = PREFLIGHT_STREAM, replicates: int = REPLICATES) -> dict[str, int]:
    if stream in {OFFICIAL_STREAM, 264}:
        raise RuntimeError("preflight must not use the official stream")
    _assert_budget_constants()
    identifiable = 0
    primary_fit = 0
    transfer_fit = 0
    for replicate in range(replicates):
        case = generate_replicate(replicate, stream)
        identifiable += int(case["identifiable"])
        if not case["identifiable"]:
            continue
        primary = propose_from_training(case["train"])
        transfer = propose_from_training(case["transfer_train"])
        primary_fit += int(any(training_mean_absolute_error(program, case["train"]) <= HELD_OUT_TOLERANCE for program in primary["programs"]))
        transfer_fit += int(
            any(training_mean_absolute_error(program, case["transfer_train"]) <= HELD_OUT_TOLERANCE for program in transfer["programs"])
        )
    return {
        "stream": stream,
        "replicates": replicates,
        "identifiable": identifiable,
        "primary_proposal_contains_training_fit": primary_fit,
        "transfer_proposal_contains_training_fit": transfer_fit,
    }


def _counts(rows: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    identifiable = [row for row in rows if row["identifiable"]]
    summary = {}
    for name in ARMS:
        summary[name] = {
            "count_heldout": sum(row["arms"][name]["count_gt0"]["heldout_passed"] for row in identifiable),
            "count_retention": sum(row["arms"][name]["count_retention_passed"] for row in identifiable),
            "count_generalization": sum(row["arms"][name]["count_generalization_passed"] for row in identifiable),
            "count_transfer": sum(row["arms"][name]["count_lt0"]["heldout_passed"] for row in identifiable),
            "range_acquired": sum(row["arms"][name]["range_acquired"] for row in identifiable),
            "range_after_extension": sum(row["arms"][name]["range_after_extension"] for row in identifiable),
            "min_retained": sum(row["arms"][name]["min_retained"] for row in identifiable),
            "min_after_extension": sum(row["arms"][name]["min_after_extension"] for row in identifiable),
            "line_interference_after_extension": sum(row["arms"][name]["line_interference_after_extension"] for row in identifiable),
            "search_failure": sum(row["arms"][name]["count_gt0"]["failure_class"] == "search_failure" for row in identifiable),
            "search_space_insufficiency": sum(row["arms"][name]["count_gt0"]["failure_class"] == "search_space_insufficiency" for row in identifiable),
            "construction_failure": sum(row["arms"][name]["count_gt0"]["failure_class"] == "construction_failure" for row in identifiable),
            "validation_failure": sum(row["arms"][name]["count_gt0"]["failure_class"] == "validation_failure" for row in identifiable),
            "budget_exhaustion": sum(row["arms"][name]["count_gt0"]["failure_class"] == "budget_exhaustion" for row in identifiable),
            "transfer_budget_exhaustion": sum(row["arms"][name]["count_lt0"]["failure_class"] == "budget_exhaustion" for row in identifiable),
            "transfer_search_failure": sum(row["arms"][name]["count_lt0"]["failure_class"] == "search_failure" for row in identifiable),
            "transfer_search_space_insufficiency": sum(
                row["arms"][name]["count_lt0"]["failure_class"] == "search_space_insufficiency" for row in identifiable
            ),
        }
    return summary


def _best_strategy(summary: dict[str, dict[str, int]]) -> str | None:
    scores = {name: summary[name]["count_heldout"] for name in ARMS}
    best = max(scores.values())
    winners = [name for name, score in scores.items() if score == best]
    if len(winners) != 1 or best == 0:
        return None
    return winners[0]


def _advantages(summary: dict[str, dict[str, int]], identifiable: int) -> list[dict[str, Any]]:
    claims = []
    metrics = ("count_heldout", "count_retention", "count_generalization", "count_transfer")
    for metric in metrics:
        for name in ARMS:
            hits = summary[name][metric]
            if hits < 1:
                continue
            for other in ARMS:
                if other == name:
                    continue
                if hits > summary[other][metric]:
                    claims.append(
                        {
                            "metric": metric,
                            "strategy": name,
                            "baseline": other,
                            "strategy_hits": hits,
                            "baseline_hits": summary[other][metric],
                            "identifiable_replicates": identifiable,
                            "architecture_accepted": False,
                        }
                    )
    return claims


def _abstractions(rows: list[dict[str, Any]]) -> dict[str, Any]:
    identifiable = [row for row in rows if row["identifiable"]]
    schemas = {"count": 0, "sum": 0, "none": 0}
    same_schema = 0
    related_passed_with_same_schema = 0
    retained = 0
    for row in identifiable:
        primary = row["arms"]["example_driven"]["count_gt0"]["generation"]
        related = row["arms"]["example_driven"]["count_lt0"]["generation"]
        schema = None if primary is None else primary["schema"]
        if schema in schemas:
            schemas[schema] += 1
        else:
            schemas["none"] += 1
        if primary is not None and related is not None and primary["schema"] is not None and primary["schema"] == related["schema"]:
            same_schema += 1
            if row["arms"]["example_driven"]["count_lt0"]["heldout_passed"]:
                related_passed_with_same_schema += 1
        if row["arms"]["example_driven"]["count_gt0"]["heldout_passed"]:
            retained += 1
    return {
        "installed": False,
        "iteration_evaluated": True,
        "predicate_evaluation_evaluated": True,
        "conditional_execution_evaluated": True,
        "accumulation_evaluated": True,
        "composition_of_prior_procedures_demonstrated": False,
        "schema_counts": schemas,
        "same_schema_on_related_task": same_schema,
        "related_heldout_when_same_schema": related_passed_with_same_schema,
        "example_driven_retentions": retained,
        "note": "Evaluated operations stay in the experiment record. They are not added to the runtime.",
    }


def run_e265() -> dict[str, Any]:
    _assert_budget_constants()
    _assert_search_boundary()
    audit = grammar_audit(RANGE_HELD + RANGE_TRANSFER)
    if audit["outside_closed_grammar"] is not True or audit["g1_contains_target"] is not True:
        raise RuntimeError("E265 task family failed the frozen grammar audit")
    if len(CATALOG) != 96 or len(CLOSED) != 3:
        raise RuntimeError("E265 catalog shape changed")
    started = time.perf_counter_ns()
    cpu_started = time.process_time_ns()
    replicates = []
    for replicate in range(REPLICATES):
        case = generate_replicate(replicate, OFFICIAL_STREAM)
        permutation = _order(OFFICIAL_STREAM, replicate, 6, len(CATALOG))
        transfer_permutation = _order(OFFICIAL_STREAM, replicate, 7, len(CATALOG))
        arm_order = [ARMS[int(index)] for index in _rng(OFFICIAL_STREAM, replicate, 8).permutation(len(ARMS))]
        arms = {}
        for name in arm_order:
            arms[name] = _run_arm(name, case, permutation, transfer_permutation, OFFICIAL_STREAM, replicate)
        historical = {name: arms[name]["historical_constructor_trials"] for name in ARMS}
        if len(set(historical.values())) != 1:
            raise RuntimeError("shared setup cost differed across arms")
        for name in ARMS:
            if arms[name]["incremental_constructor_trials"] > INCREMENTAL_TRIALS:
                raise RuntimeError("an arm spent more than four incremental trials")
            if arms[name]["total_constructor_executions"] != historical[name] + arms[name]["incremental_constructor_trials"]:
                raise RuntimeError("constructor cost ledger does not add")
        target_position = permutation.index(next(index for index, procedure in enumerate(CATALOG) if procedure.name == TARGET_GT0))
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
    _assert_budget_constants()
    identifiable = sum(row["identifiable"] for row in replicates)
    summary = _counts(replicates)
    best = _best_strategy(summary)
    rss = None
    try:
        import psutil

        rss = int(psutil.Process().memory_info().rss)
    except ImportError:
        rss = None
    return {
        "experiment_id": "E265",
        "prototype": "architecture_alpha",
        "task_family": "count_elements_strictly_greater_than_zero",
        "related_task": "count_elements_strictly_less_than_zero",
        "seed_stream": OFFICIAL_STREAM,
        "seed_rule": (
            "SeedSequence([265, replicate, purpose]) with purposes 1 train, 2 held-out, 3 generalization, "
            "4 transfer train, 5 transfer held-out, 6 fold order, 7 transfer fold order, 8 arm order, "
            "9 example-driven order, 10 example-driven transfer order"
        ),
        "replicates": REPLICATES,
        "grammar_audit": audit,
        "hypothesis_class_size": len(CATALOG),
        "constructor_trial_budget": Budget.max_constructor_trials,
        "incremental_trial_cap": INCREMENTAL_TRIALS,
        "historical_trials_excluded_from_incremental_cap": True,
        "budget_enlarged": False,
        "budget_constants": {
            "episodes": Budget.max_episodes,
            "parameter_slots": Budget.max_parameter_slots,
            "procedures": Budget.max_procedures,
            "design_rows": Budget.max_design_rows,
            "constructor_trials": Budget.max_constructor_trials,
        },
        "heldout_visible_to_search": False,
        "solution_selected_by_capability_name": False,
        "self_approval_used": False,
        "abstraction_installed": False,
        "identifiable_replicates": identifiable,
        "arm_counts": summary,
        "best_strategy_by_heldout_count": best,
        "advantage_claims": _advantages(summary, identifiable),
        "reusable_abstraction": _abstractions(replicates),
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "general_intelligence_claimed": False,
        "architecture_improvement_claimed": False,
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
