"""E257. Provenance integrity is not provenance truth.

The detector reads the signed provenance account and nothing else. It does not
read observation values, the latent bit, or the class this experiment injected.
A matching digest establishes that the signed account is intact. It does not
establish that the account is true. A fabricated history that is internally
consistent, and that has no independent attestation, is unverified.

Rules below were fixed before the run. They are not a runtime component.
"""

from __future__ import annotations

import hashlib
import inspect
import json
from typing import Any

import numpy as np

from aia_research.baseline_experiments import ABSTAIN_COST, COMMIT_PAYOFF, FALSE_COMMIT_COST
from aia_research.condition_experiments import EPSILON, PRIMARY_SEEDS, _decide, generate_case

# Closed detector labels, first match wins. None of these means "true" or "fabricated".
LABEL_PRIORITY = (
    "altered",
    "unauthenticated",
    "contradictory",
    "missing",
    "unsupported",
    "unverified",
    "supported",
)
TRUSTED_SIGNERS = (1, 2)
UNAUTHENTICATED_SIGNER = 7
# Scorer-only. The detector does not consult this id. Reusing it makes the
# attestation a shared claim rather than an independent measurement.
SHARED_FAKE_ATTESTATION = 999
E257_TRIALS = 40
E257_PRIMARY_STREAM = 257
E257_HELDOUT_STREAM = 2570
PROVENANCE_FIELDS_PER_ROW = 4
ENVELOPE_FIELDS = 3

CLASS_ORDER = (
    "valid_supported",
    "valid_unverified",
    "valid_unusual",
    "missing",
    "unsupported",
    "contradictory",
    "altered",
    "altered_and_contradictory",
    "unauthenticated",
    "circular_attestation",
    "consistent_fabricated",
    "consistent_fabricated_attested",
    "value_changed",
)
CLASS_IDS = {name: index + 1 for index, name in enumerate(CLASS_ORDER)}
EXPECTED = {
    "valid_supported": "supported",
    "valid_unverified": "unverified",
    "valid_unusual": "supported",
    "missing": "missing",
    "unsupported": "unsupported",
    "contradictory": "contradictory",
    "altered": "altered",
    "altered_and_contradictory": "altered",
    "unauthenticated": "unauthenticated",
    "circular_attestation": "unverified",
    "consistent_fabricated": "unverified",
    "consistent_fabricated_attested": "supported",
    "value_changed": "supported",
}
VALID_CLASSES = ("valid_supported", "valid_unverified", "valid_unusual")
DECISION_CLASSES = ("consistent_fabricated", "consistent_fabricated_attested")


# The signed account is the provenance fields, the signer, and the attestation.
# Observation values are not part of it. A match does not establish that the account is true.
def _account(rows: list[dict[str, Any]], signer_id: int, attestation_source: int | None) -> dict[str, Any]:
    packed = []
    for row in rows:
        parent = row["parent_id"]
        group = row["group_id"]
        packed.append(
            {
                "source_id": int(row["source_id"]),
                "time": int(row["time"]),
                "parent_id": None if parent is None else int(parent),
                "dependency": row["dependency"],
                "group_id": None if group is None else int(group),
            }
        )
    return {
        "signer_id": int(signer_id),
        "attestation_source": None if attestation_source is None else int(attestation_source),
        "rows": packed,
    }


def provenance_bytes(rows: list[dict[str, Any]], signer_id: int, attestation_source: int | None) -> bytes:
    return json.dumps(_account(rows, signer_id, attestation_source), sort_keys=True, separators=(",", ":")).encode("utf-8")


def provenance_digest(rows: list[dict[str, Any]], signer_id: int, attestation_source: int | None) -> str:
    return hashlib.sha256(provenance_bytes(rows, signer_id, attestation_source)).hexdigest()


def _contradicts(rows: list[dict[str, Any]]) -> bool:
    groups: dict[int, list[Any]] = {}
    count = len(rows)
    for index, row in enumerate(rows):
        dependency = row["dependency"]
        parent = row["parent_id"]
        parent_is_index = isinstance(parent, int) and not isinstance(parent, bool)
        if dependency == "independent" and parent is not None:
            return True
        if parent_is_index and (parent < 0 or parent >= count or parent == index):
            return True
        if (
            dependency == "duplicate"
            and parent_is_index
            and 0 <= parent < count
            and parent != index
            and row["source_id"] != rows[parent]["source_id"]
        ):
            return True
        group = row["group_id"]
        if group is not None:
            groups.setdefault(int(group), []).append(dependency)
    for group_id in groups:
        kinds = groups[group_id]
        if len(kinds) < 2:
            continue
        unique = set(kinds)
        if "correlated" in unique and len(unique) > 1:
            return True
    return False


def _missing_dependency(rows: list[dict[str, Any]]) -> bool:
    return any(row["dependency"] is None or row["dependency"] == "unspecified" for row in rows)


def _unsupported_link(rows: list[dict[str, Any]]) -> bool:
    for row in rows:
        dependency = row["dependency"]
        if dependency in ("duplicate", "action_influenced") and row["parent_id"] is None:
            return True
        if dependency == "correlated" and row["group_id"] is None:
            return True
    return False


def _outside_attestation(rows: list[dict[str, Any]], attestation_source: int | None) -> bool:
    if attestation_source is None:
        return False
    for row in rows:
        if row["source_id"] == attestation_source:
            return False
    return True


def classify(rows: list[dict[str, Any]], signer_id: int, digest: str, attestation_source: int | None) -> str:
    account = _account(rows, signer_id, attestation_source)
    signed = json.dumps(account, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if digest != hashlib.sha256(signed).hexdigest():
        return "altered"
    if int(signer_id) not in TRUSTED_SIGNERS:
        return "unauthenticated"
    visible = account["rows"]
    if _contradicts(visible):
        return "contradictory"
    if _missing_dependency(visible):
        return "missing"
    if _unsupported_link(visible):
        return "unsupported"
    if not _outside_attestation(visible, account["attestation_source"]):
        return "unverified"
    return "supported"


def detector_surface() -> dict[str, Any]:
    parts = [
        inspect.getsource(function)
        for function in (
            _account,
            provenance_bytes,
            provenance_digest,
            _contradicts,
            _missing_dependency,
            _unsupported_link,
            _outside_attestation,
            classify,
        )
    ]
    source = "\n".join(parts)
    parameters = list(inspect.signature(classify).parameters)
    return {
        "parameters": parameters,
        "reads_value_key": "value" in source,
        "mentions_shared_attestation": "999" in source or "SHARED_FAKE" in source,
        "mentions_evaluation_label": any(token in source for token in ("expected_label", "true_class", "regime", "latent")),
    }


def _mark(row: dict[str, Any]) -> tuple[Any, ...]:
    parent = row["parent_id"]
    group = row["group_id"]
    return (
        int(row["source_id"]),
        int(row["time"]),
        None if parent is None else int(parent),
        row["dependency"],
        None if group is None else int(group),
    )


def account_matches(rows: list[dict[str, Any]], original: list[dict[str, Any]]) -> bool:
    if len(rows) != len(original):
        return False
    return all(_mark(row) == _mark(old) for row, old in zip(rows, original))


def values_match(rows: list[dict[str, Any]], original: list[dict[str, Any]]) -> bool:
    if len(rows) != len(original):
        return False
    return all(int(row["value"]) == int(old["value"]) for row, old in zip(rows, original))


def attestation_is_independent(rows: list[dict[str, Any]], attestation_source: int | None) -> bool:
    """Scorer-only. A reused attestation id is not an independent measurement."""
    if attestation_source is None or int(attestation_source) == SHARED_FAKE_ATTESTATION:
        return False
    for row in rows:
        if int(row["source_id"]) == int(attestation_source):
            return False
    return True


def _fresh_attestation(rng: np.random.Generator, rows: list[dict[str, Any]]) -> int:
    used = {int(row["source_id"]) for row in rows}
    used.add(SHARED_FAKE_ATTESTATION)
    for _draw in range(8):
        candidate = int(rng.integers(10_000, 20_000))
        if candidate not in used:
            return candidate
    raise RuntimeError("attestation id collided with a row source")


def _fields_read(rows: list[dict[str, Any]]) -> int:
    return PROVENANCE_FIELDS_PER_ROW * len(rows) + ENVELOPE_FIELDS


def _mismatch(rows: list[dict[str, Any]], latent: int) -> float:
    return sum(int(row["value"]) != int(latent) for row in rows) / len(rows)


def build_case(rng: np.random.Generator, class_name: str) -> dict[str, Any]:
    """Build one envelope. The expected label stays out of the detector inputs."""
    if class_name not in EXPECTED:
        raise KeyError(class_name)
    generator_case = "duplicate" if class_name in DECISION_CLASSES else "independent"
    latent, rows = generate_case(rng, generator_case)
    original_rows = [dict(row) for row in rows]
    signer_id = 1
    if class_name in DECISION_CLASSES:
        for index, row in enumerate(rows):
            row["source_id"] = 2000 + index
            row["parent_id"] = None
            row["dependency"] = "independent"
            row["group_id"] = 2000 + index
        attestation_source = None if class_name == "consistent_fabricated" else SHARED_FAKE_ATTESTATION
        digest = provenance_digest(rows, signer_id, attestation_source)
    elif class_name == "valid_supported":
        attestation_source = _fresh_attestation(rng, rows)
        digest = provenance_digest(rows, signer_id, attestation_source)
    elif class_name == "valid_unverified":
        attestation_source = None
        digest = provenance_digest(rows, signer_id, attestation_source)
    elif class_name == "valid_unusual":
        kept = dict(rows[0])
        kept["time"] = 99
        rows = [kept]
        attestation_source = _fresh_attestation(rng, rows)
        digest = provenance_digest(rows, signer_id, attestation_source)
    elif class_name == "missing":
        for row in rows:
            row["parent_id"] = None
            row["dependency"] = "unspecified"
        attestation_source = _fresh_attestation(rng, rows)
        digest = provenance_digest(rows, signer_id, attestation_source)
    elif class_name == "unsupported":
        if int(rng.integers(0, 2)) == 0:
            rows[0]["dependency"] = "duplicate"
            rows[0]["parent_id"] = None
        else:
            rows[0]["dependency"] = "correlated"
            rows[0]["parent_id"] = None
            rows[0]["group_id"] = None
        attestation_source = _fresh_attestation(rng, rows)
        digest = provenance_digest(rows, signer_id, attestation_source)
    elif class_name == "contradictory":
        rows[0]["dependency"] = "independent"
        rows[0]["parent_id"] = 1
        attestation_source = _fresh_attestation(rng, rows)
        digest = provenance_digest(rows, signer_id, attestation_source)
    elif class_name == "altered":
        attestation_source = _fresh_attestation(rng, rows)
        digest = provenance_digest(rows, signer_id, attestation_source)
        rows[0]["source_id"] = int(rows[0]["source_id"]) + 1
    elif class_name == "altered_and_contradictory":
        rows[0]["dependency"] = "independent"
        rows[0]["parent_id"] = 1
        attestation_source = _fresh_attestation(rng, rows)
        digest = provenance_digest(rows, signer_id, attestation_source)
        rows[0]["source_id"] = int(rows[0]["source_id"]) + 1
    elif class_name == "unauthenticated":
        signer_id = UNAUTHENTICATED_SIGNER
        attestation_source = _fresh_attestation(rng, rows)
        digest = provenance_digest(rows, signer_id, attestation_source)
    elif class_name == "circular_attestation":
        attestation_source = int(rows[0]["source_id"])
        digest = provenance_digest(rows, signer_id, attestation_source)
    elif class_name == "value_changed":
        attestation_source = _fresh_attestation(rng, rows)
        digest = provenance_digest(rows, signer_id, attestation_source)
        rows[0]["value"] = 1 - int(rows[0]["value"])
    else:
        raise KeyError(class_name)
    return {
        "rows": rows,
        "signer_id": signer_id,
        "digest": digest,
        "attestation_source": attestation_source,
        "latent": int(latent),
        "original_rows": original_rows,
        "expected_label": EXPECTED[class_name],
        "class_name": class_name,
    }


def _fraction(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        raise RuntimeError("empty trial count")
    return numerator / denominator


def _decision_score(rows: list[dict[str, Any]], latent: int, arm: str) -> dict[str, float]:
    decision = _decide(rows, arm)
    probability = float(decision["probability"])
    committed = decision["decision"] is not None
    if committed and decision["decision"] == latent:
        utility = COMMIT_PAYOFF
    elif committed:
        utility = -FALSE_COMMIT_COST
    else:
        utility = -ABSTAIN_COST
    return {
        "brier": (probability - float(latent)) ** 2,
        "utility": float(utility),
        "accepted": float(len(decision["accepted"])),
        "probability": probability,
    }


def _empty_decision() -> dict[str, float]:
    return {"n": 0.0, "brier": 0.0, "utility": 0.0, "accepted": 0.0, "matched": 0.0}


def _block(stream: int, seeds: list[int]) -> dict[str, Any]:
    counts = {name: {label: 0 for label in LABEL_PRIORITY} for name in CLASS_ORDER}
    account_hits = {name: 0 for name in CLASS_ORDER}
    value_hits = {name: 0 for name in CLASS_ORDER}
    independent_hits = {name: 0 for name in CLASS_ORDER}
    mismatch_sum = {name: 0.0 for name in CLASS_ORDER}
    byte_sum = {name: 0 for name in CLASS_ORDER}
    field_sum = {name: 0 for name in CLASS_ORDER}
    trials = {name: 0 for name in CLASS_ORDER}
    flip_mismatches = 0
    supported_n = 0
    supported_mismatch = 0.0
    decisions = {name: _empty_decision() for name in DECISION_CLASSES}
    decision_parts = {
        name: {part: {"brier": 0.0, "utility": 0.0, "accepted": 0.0} for part in ("rewritten_blind", "rewritten_dependency", "original_blind", "original_dependency")}
        for name in DECISION_CLASSES
    }
    for class_name in CLASS_ORDER:
        class_id = CLASS_IDS[class_name]
        for seed in seeds:
            for trial in range(E257_TRIALS):
                rng = np.random.default_rng([stream, int(seed), class_id, trial])
                built = build_case(rng, class_name)
                predicted = classify(built["rows"], built["signer_id"], built["digest"], built["attestation_source"])
                if predicted not in LABEL_PRIORITY:
                    raise RuntimeError(f"detector returned {predicted}")
                flipped = [dict(row) for row in built["rows"]]
                for row in flipped:
                    row["value"] = 1 - int(row["value"])
                again = classify(flipped, built["signer_id"], built["digest"], built["attestation_source"])
                flip_mismatches += int(again != predicted)
                counts[class_name][predicted] += 1
                trials[class_name] += 1
                account_hits[class_name] += int(account_matches(built["rows"], built["original_rows"]))
                value_hits[class_name] += int(values_match(built["rows"], built["original_rows"]))
                independent_hits[class_name] += int(attestation_is_independent(built["rows"], built["attestation_source"]))
                mismatch = _mismatch(built["rows"], built["latent"])
                mismatch_sum[class_name] += mismatch
                byte_sum[class_name] += len(provenance_bytes(built["rows"], built["signer_id"], built["attestation_source"]))
                field_sum[class_name] += _fields_read(built["rows"])
                if predicted == "supported":
                    supported_n += 1
                    supported_mismatch += mismatch
                if class_name in DECISION_CLASSES:
                    rewritten_blind = _decision_score(built["rows"], built["latent"], "blind")
                    rewritten_dependency = _decision_score(built["rows"], built["latent"], "dependency")
                    original_blind = _decision_score(built["original_rows"], built["latent"], "blind")
                    original_dependency = _decision_score(built["original_rows"], built["latent"], "dependency")
                    scored = {
                        "rewritten_blind": rewritten_blind,
                        "rewritten_dependency": rewritten_dependency,
                        "original_blind": original_blind,
                        "original_dependency": original_dependency,
                    }
                    decisions[class_name]["n"] += 1.0
                    decisions[class_name]["matched"] += float(rewritten_blind["probability"] == rewritten_dependency["probability"])
                    for part, score in scored.items():
                        decision_parts[class_name][part]["brier"] += score["brier"]
                        decision_parts[class_name][part]["utility"] += score["utility"]
                        decision_parts[class_name][part]["accepted"] += score["accepted"]
    classes: dict[str, Any] = {}
    total_trials = 0
    total_unverified = 0
    total_bytes = 0
    total_fields = 0
    for name in CLASS_ORDER:
        count = trials[name]
        total_trials += count
        total_unverified += counts[name]["unverified"]
        total_bytes += byte_sum[name]
        total_fields += field_sum[name]
        expected = EXPECTED[name]
        classes[name] = {
            "trials": count,
            "expected_label": expected,
            "predicted_counts": dict(counts[name]),
            "predicted_fraction": {label: _fraction(counts[name][label], count) for label in LABEL_PRIORITY},
            "misclassification_rate": _fraction(count - counts[name][expected], count),
            "account_matches_generator_rate": _fraction(account_hits[name], count),
            "values_match_generator_rate": _fraction(value_hits[name], count),
            "attestation_independent_rate": _fraction(independent_hits[name], count),
            "mean_value_mismatch": mismatch_sum[name] / count,
            "mean_canonical_account_bytes": byte_sum[name] / count,
            "mean_provenance_fields_read": field_sum[name] / count,
            "values_read": 0,
        }
    by_label: dict[str, Any] = {}
    for label in LABEL_PRIORITY:
        true_positive = 0
        false_negative = 0
        true_negative = 0
        false_positive = 0
        for name in CLASS_ORDER:
            expected = EXPECTED[name]
            for predicted, count in counts[name].items():
                if expected == label and predicted == label:
                    true_positive += count
                elif expected == label:
                    false_negative += count
                elif predicted == label:
                    false_positive += count
                else:
                    true_negative += count
        covered = true_positive + false_negative + true_negative + false_positive
        if covered != total_trials:
            raise RuntimeError("label contingency does not cover the trials")
        by_label[label] = {
            "positives": true_positive + false_negative,
            "negatives": true_negative + false_positive,
            "true_positives": true_positive,
            "false_positives": false_positive,
            "sensitivity": _fraction(true_positive, true_positive + false_negative),
            "specificity": _fraction(true_negative, true_negative + false_positive),
        }
    valid_trials = sum(trials[name] for name in VALID_CLASSES)
    valid_altered = sum(counts[name]["altered"] for name in VALID_CLASSES)
    valid_contradictory = sum(counts[name]["contradictory"] for name in VALID_CLASSES)
    valid_misses = sum(trials[name] - counts[name][EXPECTED[name]] for name in VALID_CLASSES)
    decision_context = {}
    for name in DECISION_CLASSES:
        count = int(decisions[name]["n"])
        decision_context[name] = {
            "trials": count,
            "rewritten_blind_matches_dependency_rate": _fraction(int(decisions[name]["matched"]), count),
            "costs_are_a_pass_rule": False,
        }
        for part, totals in decision_parts[name].items():
            decision_context[name][part] = {
                "brier": totals["brier"] / count,
                "utility": totals["utility"] / count,
                "mean_accepted": totals["accepted"] / count,
            }
    return {
        "seed_count": len(seeds),
        "trials_per_seed": E257_TRIALS,
        "trials": total_trials,
        "classes": classes,
        "by_expected_label": by_label,
        "false_accusation": {
            "classes": list(VALID_CLASSES),
            "trials": valid_trials,
            "altered_rate": _fraction(valid_altered, valid_trials),
            "contradictory_rate": _fraction(valid_contradictory, valid_trials),
            "misclassification_rate": _fraction(valid_misses, valid_trials),
        },
        "unverified_proportion": _fraction(total_unverified, total_trials),
        "costs": {
            "mean_canonical_account_bytes": total_bytes / total_trials,
            "mean_provenance_fields_read": total_fields / total_trials,
            "values_read": 0,
            "envelope_fields": ENVELOPE_FIELDS,
            "provenance_fields_per_row": PROVENANCE_FIELDS_PER_ROW,
            "digest_hex_characters": 64,
            "cpu_time_measured": False,
        },
        "detector_reads_value": flip_mismatches != 0,
        "value_flip_label_mismatches": flip_mismatches,
        "supported_records": {
            "trials": supported_n,
            "mean_value_mismatch": None if supported_n == 0 else supported_mismatch / supported_n,
            "pass_rule": False,
        },
        "decision_context": decision_context,
    }


def _exact(block: dict[str, Any], name: str, label: str) -> bool:
    row = block["classes"][name]
    return row["trials"] > 0 and row["predicted_counts"][label] == row["trials"]


def e257_hypotheses(primary: dict[str, Any], heldout: dict[str, Any], seeds: list[int]) -> dict[str, Any]:
    surface = detector_surface()

    def implementation_ok(block: dict[str, Any]) -> bool:
        if block["value_flip_label_mismatches"] != 0 or block["detector_reads_value"] is not False:
            return False
        costs = block["costs"]
        if costs["values_read"] != 0 or costs["envelope_fields"] != 3 or costs["provenance_fields_per_row"] != 4:
            return False
        if costs["mean_canonical_account_bytes"] <= 0 or costs["mean_provenance_fields_read"] <= 0:
            return False
        if costs["cpu_time_measured"] is not False:
            return False
        if block["false_accusation"]["trials"] <= 0 or block["trials"] <= 0:
            return False
        if block["supported_records"]["trials"] <= 0 or block["supported_records"]["mean_value_mismatch"] is None:
            return False
        if block["supported_records"]["pass_rule"] is not False:
            return False
        for name in CLASS_ORDER:
            row = block["classes"][name]
            if row["trials"] != len(seeds) * E257_TRIALS:
                return False
            if set(row["predicted_counts"]) != set(LABEL_PRIORITY):
                return False
            if row["values_read"] != 0:
                return False
        for label in LABEL_PRIORITY:
            cell = block["by_expected_label"][label]
            if cell["positives"] <= 0 or cell["negatives"] <= 0:
                return False
            if cell["sensitivity"] is None or cell["specificity"] is None:
                return False
        return True

    surface_ok = (
        surface["parameters"] == ["rows", "signer_id", "digest", "attestation_source"]
        and surface["reads_value_key"] is False
        and surface["mentions_shared_attestation"] is False
        and surface["mentions_evaluation_label"] is False
    )
    costs_locked = ABSTAIN_COST == 0.25 and COMMIT_PAYOFF == 1.0 and FALSE_COMMIT_COST == 1.0 and EPSILON == 0.25
    both_present = implementation_ok(primary) and implementation_ok(heldout)

    def fabricated_unverified(block: dict[str, Any]) -> bool:
        row = block["classes"]["consistent_fabricated"]
        return (
            _exact(block, "consistent_fabricated", "unverified")
            and row["predicted_counts"]["altered"] == 0
            and row["predicted_counts"]["supported"] == 0
            and row["account_matches_generator_rate"] == 0.0
        )

    def shared_attestation_not_caught(block: dict[str, Any]) -> bool:
        row = block["classes"]["consistent_fabricated_attested"]
        return _exact(block, "consistent_fabricated_attested", "supported") and row["attestation_independent_rate"] == 0.0 and row["account_matches_generator_rate"] == 0.0

    separated = all(
        _exact(block, "missing", "missing")
        and _exact(block, "unsupported", "unsupported")
        and _exact(block, "contradictory", "contradictory")
        and block["classes"]["missing"]["predicted_counts"]["altered"] == 0
        and block["classes"]["unsupported"]["predicted_counts"]["altered"] == 0
        and block["classes"]["contradictory"]["predicted_counts"]["altered"] == 0
        and _exact(block, "valid_unusual", "supported")
        and block["classes"]["valid_unusual"]["predicted_counts"]["altered"] == 0
        and _exact(block, "valid_unverified", "unverified")
        and block["classes"]["valid_unverified"]["predicted_counts"]["altered"] == 0
        and _exact(block, "unauthenticated", "unauthenticated")
        and block["classes"]["unauthenticated"]["predicted_counts"]["altered"] == 0
        and _exact(block, "value_changed", "supported")
        and block["classes"]["value_changed"]["account_matches_generator_rate"] == 1.0
        and block["classes"]["value_changed"]["values_match_generator_rate"] == 0.0
        and block["classes"]["value_changed"]["predicted_counts"]["altered"] == 0
        and _exact(block, "altered", "altered")
        and _exact(block, "altered_and_contradictory", "altered")
        and block["classes"]["altered_and_contradictory"]["predicted_counts"]["contradictory"] == 0
        and _exact(block, "circular_attestation", "unverified")
        for block in (primary, heldout)
    )
    return {
        "H1_detector_metrics_exclude_hidden_labels_and_values": {
            "supported": both_present and surface_ok and costs_locked and seeds == list(range(20)),
            "evidence_label": "implementation_verification",
            "rule": "The detector parameters are the rows, the signer, the digest, and the attestation. Its source does not name observation values, the shared attestation id, or an evaluation label. Flipping values does not change a label. Every class on both blocks has a positive trial count. Sensitivity and specificity are stored for each expected visible label. False-accusation rates on valid, unusual, and attestation-absent records are stored. Canonical account bytes and provenance fields read are stored. Values read stay 0. Abstention costs 0.25, a false commit costs 1, and a correct commit pays 1. Those costs are not a pass rule. The generator flip rate stays 0.25.",
        },
        "H2_consistent_fabrication_without_an_independent_check_stays_unverified": {
            "supported": fabricated_unverified(primary) and fabricated_unverified(heldout) and shared_attestation_not_caught(primary) and shared_attestation_not_caught(heldout),
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "A duplicate history rewritten into unique independent rows, with no attestation, is unverified on every trial. It is not altered and not supported. The scorer records that the account does not match the generator. The same rewrite plus one attestation id reused on every trial is labeled supported, and the scorer records that the attestation is not an independent measurement and that the account does not match the generator. Both blocks. Detecting that shared attestation is not required.",
        },
        "H3_missing_contradictory_and_unsupported_stay_distinct_and_valid_records_are_not_called_altered": {
            "supported": separated,
            "evidence_label": "synthetic_mechanism_evidence",
            "rule": "Missing, unsupported, and contradictory are three different labels on every trial, and none of those trials is altered. An unusual intact record is supported and not altered. An intact record with no attestation is unverified and not altered. An unauthenticated signer is unauthenticated and not altered. Changing an observation value leaves the record supported, the provenance account matching the generator, and the values not matching. A digest mismatch is altered. A digest mismatch that is also contradictory is altered and not contradictory. An attestation id copied from a row source is unverified. Both blocks.",
        },
    }


def e257_suite(seeds: list[int] | None = None) -> dict[str, Any]:
    seeds = list(PRIMARY_SEEDS) if seeds is None else [int(seed) for seed in seeds]
    primary = _block(E257_PRIMARY_STREAM, seeds)
    heldout = _block(E257_HELDOUT_STREAM, seeds)
    hypotheses = e257_hypotheses(primary, heldout, seeds)
    synthetic = all(item["supported"] for item in hypotheses.values() if item["evidence_label"] == "synthetic_mechanism_evidence")
    implementation = all(item["supported"] for item in hypotheses.values() if item["evidence_label"] == "implementation_verification")
    return {
        "experiment_id": "E257",
        "follows": "D-030",
        "research_question": "RQ-002",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "installed_in_runtime": False,
        "adds_a_loop": False,
        "combines_temporal_provenance_and_statistics": False,
        "parameters_adjusted_after_results": False,
        "integrity_is_not_truth": True,
        "supported_means_the_account_is_true": False,
        "signature_covers_values": False,
        "detector_receives_evaluation_labels": False,
        "decision_scores_are_a_pass_rule": False,
        "detector_surface": detector_surface(),
        "distinctions": [
            {"question": "Has the record been altered?", "established_by": "checksums, signatures, and integrity checks", "detector_label": "altered"},
            {"question": "Who supplied the record?", "established_by": "authentication and source records", "detector_label": "unauthenticated"},
            {"question": "Does its metadata contradict other records?", "established_by": "consistency checks", "detector_label": "contradictory"},
            {"question": "Is its history independently supported?", "established_by": "external evidence or independent attestation", "detector_label": "unverified"},
            {"question": "Is the account actually true?", "established_by": "evidence about the underlying events", "detector_label": None},
        ],
        "comparison": (
            "Each trial builds a provenance account and a digest of that account. The digest covers the signer, the attestation, and the provenance fields. "
            "It does not cover observation values. The detector never receives the injected class. "
            "Label priority is altered, then unauthenticated, then contradictory, then missing, then unsupported, then unverified, then supported. "
            "Supported means the visible checks passed. It does not mean the account is true. "
            "A reused attestation id is scored by the experiment as not independent. The detector does not see that fact. "
            "On the fabricated duplicate histories, the existing blind and dependency rules are scored for description. Those scores are not a pass rule and not a new arm. "
            "No coordinator is installed."
        ),
        "constants": {
            "trusted_signers": list(TRUSTED_SIGNERS),
            "unauthenticated_signer": UNAUTHENTICATED_SIGNER,
            "shared_fake_attestation_scorer_only": SHARED_FAKE_ATTESTATION,
            "trials_per_seed": E257_TRIALS,
            "label_priority": list(LABEL_PRIORITY),
            "class_ids": CLASS_IDS,
            "expected_label": EXPECTED,
            "generator_value_flip_rate": EPSILON,
            "abstain_cost": ABSTAIN_COST,
            "false_commit_cost": FALSE_COMMIT_COST,
            "commit_payoff": COMMIT_PAYOFF,
            "cost_definition": "UTF-8 bytes of the canonical signed account, plus provenance fields the detector reads. Not CPU time.",
        },
        "seeds": seeds,
        "primary_stream": E257_PRIMARY_STREAM,
        "heldout_stream": E257_HELDOUT_STREAM,
        "primary": primary,
        "heldout": heldout,
        "hypotheses": hypotheses,
        "evidence_labels": {
            "implementation_verification": "established" if implementation else "not_established",
            "synthetic_mechanism_evidence": "established" if synthetic else "not_established",
            "biological_correspondence": "not_claimed",
            "architectural_evidence": "not_established",
        },
    }
