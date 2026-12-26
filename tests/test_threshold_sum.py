"""E273 guards. The official suite is not called here."""

from __future__ import annotations

import inspect
import json
from pathlib import Path

from aia_research.hashing import sha256_file
from architecture_alpha.e266 import propose_fresh
from architecture_alpha.grammar import PREDICATE_NAMES
from architecture_alpha.system import Budget
from architecture_alpha.threshold_sum import (
    OFFICIAL_STREAM,
    TARGET_NAME,
    _run_arm,
    generate_case,
    mechanism_preflight,
    schema_inspection,
)

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "prototypes" / "architecture_alpha" / "threshold_sum.py"
BANNED = ("required_operation", "correct_operator", "expected_procedure", "hidden_task_label", "anti_unify", "force_unapproved", "operation_direction", "required_count")
E272_SHA = "85a567cb78ea0253a10a3535bb3ca0b2e6885f698e94436a2c096baf3d8c2123"
E273_SHA = "ace3f23195cb12b31506250229478db9d304fc145f001432f5262e44c90eb4e5"


def test_preflight_refuses_scored_streams() -> None:
    for stream in (OFFICIAL_STREAM, 264, 265, 266, 267, 268, 269, 270, 271, 272):
        try:
            mechanism_preflight(stream, replicates=1)
        except RuntimeError as error:
            assert "official" in str(error)
        else:
            raise AssertionError("scored stream was accepted")
    try:
        generate_case(OFFICIAL_STREAM, 0)
    except RuntimeError as error:
        assert "official" in str(error)
    else:
        raise AssertionError("official generator was accepted")


def test_existing_schema_is_a_strict_sum_above_zero() -> None:
    report = schema_inspection()
    text = SOURCE.read_text(encoding="utf-8")
    assert report["probe_program"] == report["probe_literal"] == report["probe_fold"]
    assert report["count_differs"] is True
    assert report["total_sum_differs"] is True
    assert report["below_sum_differs"] is True
    assert report["zero_is_excluded"] is True
    assert report["inclusive_emitted_by_proposer"] is False
    assert report["g1_was_searched"] is False
    assert report["grammar_expanded"] is False
    assert report["threshold_is_a_free_slot"] is False
    assert report["heldout_rows_read"] == 0
    assert list(inspect.signature(propose_fresh).parameters) == ["rows"]
    assert report["proposer_parameters"] == ["rows"]
    assert PREDICATE_NAMES == ("gt0", "lt0", "eq0", "ne0", "gt1", "lt1")
    for banned in BANNED:
        assert banned not in text
    assert "propose_fresh(train)" in text
    assert Budget.max_constructor_trials == 4
    assert Budget.max_procedures == 8
    assert Budget.max_episodes == 64
    assert Budget.max_parameter_slots == 4
    assert Budget.max_design_rows == 32
    assert sha256_file(PROJECT / "experiments" / "E272" / "result.json") == E272_SHA


def test_one_preflight_replicate_keeps_the_questions_separate() -> None:
    case = generate_case(2739, 0)
    assert case["identifiable"] is True
    persistent = _run_arm("persistent_construction", case)["sufficient"]
    retrieval = _run_arm("retrieval_only", case)["sufficient"]
    fresh = _run_arm("fresh_construction", case)["sufficient"]
    control = _run_arm("count_substitution_control", case)["sufficient"]
    empty = _run_arm("persistent_construction", case)["empty"]
    assert persistent["program_name"] == TARGET_NAME
    assert persistent["decision"] == "correct_sum"
    assert persistent["retrieved_after_break"] is True
    assert persistent["reconstructed"] is False
    assert persistent["correct_rows"] == len(case["heldout"])
    assert persistent["false_execution_rows"] == 0
    assert persistent["constructor_trials"] <= 4
    assert persistent["historical_constructor_trials"] == 2
    assert persistent["proposal"]["schema"] == "sum"
    assert persistent["proposal"]["direction"] == "gt"
    assert persistent["proposal"]["heldout_rows_read"] == 0
    assert len(persistent["validation"]) >= 2
    assert sum(1 for item in persistent["validation"] if item["approved"]) == 1
    assert retrieval["correct_rows"] == 0
    assert retrieval["executed_rows"] == 0
    assert retrieval["decision"] == "unavailable_capability"
    assert fresh["correct_rows"] == len(case["heldout"])
    assert fresh["reconstructed"] is True
    assert fresh["retrieved_after_break"] is False
    assert fresh["retained"] is False
    assert control["correct_rows"] == 0
    assert control["executed_rows"] == len(case["heldout"])
    assert control["false_execution_rows"] == len(case["heldout"])
    assert empty["executed_rows"] == 0
    assert empty["decision"] == "no_candidate"


def test_e273_records_thresholded_sum_acquisition() -> None:
    path = PROJECT / "experiments" / "E273" / "result.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    persistent = payload["arms"]["persistent_construction"]
    retrieval = payload["arms"]["retrieval_only"]
    fresh = payload["arms"]["fresh_construction"]
    control = payload["arms"]["count_substitution_control"]
    assert sha256_file(path) == E273_SHA
    assert path.stat().st_size == 981196
    assert payload["identifiable"] == 20
    assert payload["worst_attempt"] == 0
    assert payload["grammar_expanded"] is False
    assert payload["installed_in_runtime"] is False
    assert payload["e272_modified"] is False
    assert payload["preserved_benchmarks"]["E272"] == E272_SHA
    assert persistent["sufficient_correct_rows"] == 120
    assert persistent["sufficient_false_execution"] == 0
    assert persistent["sufficient_approved_candidates"] == 20
    assert persistent["sufficient_rejected_candidates"] == 20
    assert persistent["sufficient_retrieved_replicates"] == 20
    assert persistent["sufficient_trials"] == 80
    assert persistent["empty_executed"] == 0
    assert retrieval["sufficient_correct_rows"] == 0
    assert retrieval["sufficient_executed"] == 0
    assert retrieval["sufficient_row_unavailable_capability"] == 120
    assert fresh["sufficient_correct_rows"] == 120
    assert fresh["sufficient_trials"] == 80
    assert fresh["sufficient_reconstructed_correct_replicates"] == 20
    assert fresh.get("sufficient_retrieved_replicates", 0) == 0
    assert control["sufficient_correct_rows"] == 0
    assert control["sufficient_false_execution"] == 120
    assert control["sufficient_row_count_alias"] == 38
    assert control["sufficient_row_count_substitution"] == 82
    assert payload["comparison"]["persistent_improves_on_retrieval"] is True
    assert payload["comparison"]["construction_advantage_over_fresh"] is False
    assert payload["comparison"]["fresh_mixed_into_improvement"] is False
    assert payload["comparison"]["architecture_improvement_claimed"] is False
    assert payload["comparison"]["operation_selection_claimed"] is False
