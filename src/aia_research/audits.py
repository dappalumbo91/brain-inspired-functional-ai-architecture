"""Compare the second E232/E233 writing with the scored implementation.

Writes audit files only. ``experiments/E232/result.json`` and
``experiments/E233/result.json`` are hashed and left unchanged.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from aia_research import audit_impl
from aia_research.hashing import sha256_file
from aia_research.proposed import e232_suite, e233_suite

FAILURE_CLASSES = (
    "biological_mismatch",
    "mathematical_mismatch",
    "implementation_defect",
    "measurement_defect",
    "experimental_defect",
    "resource_constraint",
    "conceptual_limitation",
)


def _near(left: float, right: float) -> bool:
    return bool(np.isclose(left, right, rtol=0.0, atol=0.0))


def _rate_match(independent: dict[str, Any], original: dict[str, Any]) -> bool:
    keys = ("false_commit", "correct_commit", "abstain", "conditional_false_given_commitment")
    for key in keys:
        left = independent[key]
        right = original[key]
        if left is None or right is None:
            if left is not right and not (left is None and right is None):
                return False
            continue
        if not _near(float(left), float(right)):
            return False
    return True


def compare_e232() -> dict[str, Any]:
    independent = audit_impl.e232_grid()
    original = e232_suite()
    mismatches: list[str] = []
    denominator_ok = True
    for indie, scored in zip(independent["cells"], original["cells"]):
        if indie["name"] != scored["name"]:
            mismatches.append(f"cell order {indie['name']} != {scored['name']}")
            continue
        if not indie["delivery_ack_decisions_equal_broadcast"]:
            mismatches.append(f"{indie['name']}: delivery differed from broadcast in the second writing")
        if indie["delivery_ack_decisions_equal_broadcast"] != scored["delivery_ack_decisions_equal_broadcast"]:
            mismatches.append(f"{indie['name']}: delivery flag differs")
        for policy, indie_rates in indie["policies"].items():
            total = indie_rates["false_n"] + indie_rates["correct_n"] + indie_rates["abstain_n"]
            if total != indie_rates["n"]:
                denominator_ok = False
                mismatches.append(f"{indie['name']} {policy}: counts do not sum to the seed count")
            fraction_sum = indie_rates["false_commit"] + indie_rates["correct_commit"] + indie_rates["abstain"]
            if abs(fraction_sum - 1.0) > 1e-12:
                denominator_ok = False
                mismatches.append(f"{indie['name']} {policy}: rates do not sum to 1")
            if not _rate_match(indie_rates, scored["policies"][policy]):
                mismatches.append(f"{indie['name']} {policy}: rates differ")
    for key, supported in independent["hypotheses"].items():
        if bool(supported) != bool(original["hypotheses"][key]["supported"]):
            mismatches.append(f"hypothesis flag {key} differs")
    odd = next(row for row in independent["cells"] if row["name"] == "shared_groups_n9")
    if odd["policies"]["majority_tie_wrong"]["false_commit"] != odd["policies"]["majority_lead1"]["false_commit"]:
        mismatches.append("shared_groups_n9: tie coding changed an odd-sized vote")
    return {
        "implementation_matches": not mismatches,
        "denominator_check_passed": denominator_ok,
        "mismatches": mismatches,
        "hypotheses": independent["hypotheses"],
        "scored_hypotheses": {
            key: value["supported"]
            for key, value in original["hypotheses"].items()
            if isinstance(value, dict) and "supported" in value
        },
        "cells": [
            {
                "name": row["name"],
                "source_count": row["source_count"],
                "delivery_ack_decisions_equal_broadcast": row["delivery_ack_decisions_equal_broadcast"],
                "policies": row["policies"],
            }
            for row in independent["cells"]
        ],
    }


def _arm_match(independent: dict[str, float], original: dict[str, float]) -> list[str]:
    found: list[str] = []
    for key, value in original.items():
        if key not in independent or not _near(float(independent[key]), float(value)):
            found.append(key)
    return found


def compare_e233() -> dict[str, Any]:
    original = e233_suite()
    mismatches: list[str] = []
    arms: list[dict[str, Any]] = []

    def check(name: str, rows: list[dict[str, Any]], scored_arm: dict[str, Any]) -> None:
        summary = audit_impl.summarize_episodes(rows)
        bad = _arm_match(summary, scored_arm["summary"])
        if bad:
            mismatches.append(f"{name}: {', '.join(bad)}")
        arms.append({"name": name, "summary": summary, "fields_that_differ": bad})

    seeds = audit_impl.E233_SEEDS
    steps = audit_impl.E233_STEPS
    by_name = {arm["name"]: arm for arm in original["arms"]}
    check("kalman_always", [audit_impl.kalman_episode(seed, "always", steps) for seed in seeds], by_name["kalman_always"])
    for tau in audit_impl.TAU_GRID:
        label = f"kalman_std_{tau:.2f}"
        rows = [audit_impl.kalman_episode(seed, "std_gate", steps, tau=tau) for seed in seeds]
        check(label, rows, by_name[label])
    check("kalman_value", [audit_impl.kalman_episode(seed, "value", steps) for seed in seeds], by_name["kalman_value"])
    for budget in audit_impl.BUDGETS:
        label = f"kalman_first_{budget}"
        rows = [audit_impl.kalman_episode(seed, "first_k", steps, budget=budget) for seed in seeds]
        check(label, rows, by_name[label])

    primary_rows = [
        audit_impl.kalman_episode(seed, "std_gate", steps, tau=audit_impl.PRIMARY_TAU, collect=True) for seed in seeds
    ]
    geometry = {
        "mean_abs_sensor_minus_estimate": float(np.mean([row["mean_abs_sensor_minus_estimate"] for row in primary_rows])),
        "mean_abs_sensor_minus_truth": float(np.mean([row["mean_abs_sensor_minus_truth"] for row in primary_rows])),
        "mean_filter_r": float(np.mean([row["mean_filter_r"] for row in primary_rows])),
        "mean_world_noise_variance": float(np.mean([row["mean_world_noise_variance"] for row in primary_rows])),
        "r_matches_estimate_steps": int(sum(row["r_matches_estimate_steps"] for row in primary_rows)),
        "steps_where_geometry_differs_and_r_ignores_truth": int(
            sum(row["steps_where_geometry_differs_and_r_ignores_truth"] for row in primary_rows)
        ),
        "steps_total": int(sum(row["steps"] for row in primary_rows)),
    }
    if geometry["r_matches_estimate_steps"] != geometry["steps_total"]:
        mismatches.append("filter R did not follow |sensor - estimate| on every primary step")
    prefix = primary_rows[0]["operation_prefix"]
    if prefix != ["predict", "decide", "observe", "update", "move_sensor"] and prefix != [
        "predict",
        "decide",
        "skip",
        "no_update",
        "move_sensor",
    ]:
        mismatches.append(f"unexpected operation prefix {prefix}")
    return {
        "implementation_matches": not mismatches,
        "mismatches": mismatches,
        "arms": arms,
        "primary_geometry": geometry,
        "operation_prefix_seed0": prefix,
        "scored_primary_supported": bool(original["primary_supported"]),
        "recomputed_feedback_rmse_mean": original["recomputed_feedback_rmse_mean"],
    }


def _classes(applies: dict[str, str]) -> list[dict[str, str]]:
    rows = []
    for name in FAILURE_CLASSES:
        rows.append(
            {
                "class": name,
                "applies": name in applies,
                "because": applies.get(name, "Not indicated by this audit."),
            }
        )
    return rows


def classify(e232: dict[str, Any], e233: dict[str, Any]) -> dict[str, Any]:
    """Assign failure classes only from the comparison that just ran."""
    if not e232["implementation_matches"]:
        e232_why = {
            "implementation_defect": "The second writing of the voting equations disagreed with the scored module. Original scores stay. No threshold was edited.",
        }
    else:
        e232_why = {
            "biological_mismatch": (
                "The scored generator is a shared coin-flip and a vote tally. "
                "Scout exploration, waggle encoding, recruitment, dance decay, targeted stop signals, "
                "cross-inhibition, and a site quorum are absent. empirical_honeybee_used remains false."
            ),
            "conceptual_limitation": (
                "Source-id corroboration, implemented as specified, did not lower false commits below "
                "majority-with-abstention on the shared bloc. H1 stays unsupported. "
                "That limits this rule on this generator. It does not close the question of whether "
                "recruitment plus targeted inhibition can decide reliably."
            ),
        }
    if not e232["denominator_check_passed"]:
        e232_why["measurement_defect"] = "A false-commit, correct-commit, or abstention count did not use the seed denominator."

    if not e233["implementation_matches"]:
        e233_why = {
            "implementation_defect": "The second writing of the Kalman step disagreed with the scored module. Original scores stay. The filter constants were not edited.",
        }
    else:
        e233_why = {
            "biological_mismatch": (
                "The episode is one scalar tracker. It does not implement Eigenmannia refuge gain, "
                "two controllers, sensory-slip regulation, or the Gnathonemus sensorimotor adjustments "
                "measured by Pedraja and colleagues."
            ),
            "mathematical_mismatch": (
                "Inside this same simulator, filter measurement variance uses |sensor - estimate| and "
                "the observation noise uses |sensor - truth|. The second writing reproduces that split. "
                "The Kalman baseline remains the baseline that exposed it."
            ),
            "conceptual_limitation": (
                "Predictive variance was tight while the error was large, so the std gate is not evidence "
                "that uncertainty is reliable enough for adaptive sensing. Reported variance does not "
                "stand in for observation reliability."
            ),
        }
    return {"E232": _classes(e232_why), "E233": _classes(e233_why)}


def _result_record(path: Path, root: Path) -> dict[str, Any]:
    label = str(path.relative_to(root)) if path.is_relative_to(root) else path.name
    if not path.exists():
        return {"path": label, "present": False, "sha256": None, "bytes": None}
    return {
        "path": label,
        "present": True,
        "sha256": sha256_file(path),
        "bytes": path.stat().st_size,
    }


def _write(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def write_audit_artifacts(root: Path) -> dict[str, str]:
    root = Path(root)
    e232_result = root / "experiments" / "E232" / "result.json"
    e233_result = root / "experiments" / "E233" / "result.json"
    before = {path: path.read_bytes() if path.exists() else None for path in (e232_result, e233_result)}
    e232 = compare_e232()
    e233 = compare_e233()
    classes = classify(e232, e233)
    common = {
        "record_type": "implementation_audit",
        "replaces_scores": False,
        "preregistered_thresholds_edited": False,
        "accepted_as_architecture": False,
        "failure_classes_available": list(FAILURE_CLASSES),
    }
    e232_payload = {
        **common,
        "experiment_id": "E232",
        "original_result": _result_record(e232_result, root),
        "implementation_matches": e232["implementation_matches"],
        "denominator_check_passed": e232["denominator_check_passed"],
        "mismatches": e232["mismatches"],
        "hypotheses_second_writing": e232["hypotheses"],
        "hypotheses_scored_module": e232["scored_hypotheses"],
        "classifications": classes["E232"],
        "seed_reconstruction": (
            "Rates were recomputed from seeds range(40) with stream [232, seed, cell_index]. "
            "false_commit, correct_commit, and abstain use the seed count as the denominator. "
            "conditional_false_given_commitment uses the commitment count."
        ),
        "quorum_note": "Every scored cell has 3 groups. ones >= 2 then implies ones > zeros. A 4-group tie is not in this grid.",
        "cells": e232["cells"],
    }
    e233_payload = {
        **common,
        "experiment_id": "E233",
        "original_result": _result_record(e233_result, root),
        "implementation_matches": e233["implementation_matches"],
        "mismatches": e233["mismatches"],
        "operation_prefix_seed0": e233["operation_prefix_seed0"],
        "primary_geometry": e233["primary_geometry"],
        "scored_primary_supported": e233["scored_primary_supported"],
        "recomputed_feedback_rmse_mean": e233["recomputed_feedback_rmse_mean"],
        "classifications": classes["E233"],
        "order": "Each step adds process noise to the truth and to the variance, decides, updates only if an observation is drawn, then moves the sensor.",
        "units": "The world is one synthetic step. There is no seconds conversion in the filter.",
        "variance_versus_std": "The gate and the 1.96 interval use sqrt(variance). The reported ratio divides squared error by variance.",
        "arms": e233["arms"],
        "related_research_question": "RQ-001 Self-Influence Awareness. Registered. Not implemented.",
    }
    written = {
        "e232": root / "experiments" / "E232" / "implementation_audit.json",
        "e233": root / "experiments" / "E233" / "implementation_audit.json",
    }
    _write(written["e232"], e232_payload)
    _write(written["e233"], e233_payload)
    for path, snapshot in before.items():
        after = path.read_bytes() if path.exists() else None
        if snapshot != after:
            raise RuntimeError(f"audit writer changed a scored result: {path}")
    return {key: str(path.relative_to(root)) for key, path in written.items()}
