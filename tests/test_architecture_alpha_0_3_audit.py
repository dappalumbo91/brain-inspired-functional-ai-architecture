"""Alpha 0.3 view auditor. No official stream is drawn here."""

from __future__ import annotations

import ast
import copy
from pathlib import Path

import pytest

from aia_research.hashing import sha256_file
from architecture_alpha.grammar import PREDICATE_NAMES
from architecture_alpha.operation_selection import COUNT_NAME, FORBIDDEN_KEYS, SUM_NAME
from architecture_alpha.system import Budget, Candidate
from architecture_alpha_0_3 import audit_controller_view
from architecture_alpha_0_3.audit import VIEW_FORBIDDEN, ControllerViewError

PROJECT = Path(__file__).resolve().parents[1]
SPEC_SHA = "65f83180c5da5e75f4d396b1c92293e87b91df740f2155d33bff3d55bf9eb238"
PACKAGE = PROJECT / "prototypes" / "architecture_alpha_0_3"


def _inventory() -> dict:
    return {
        "objects": [
            {"identity": "batch-1", "mass_kg": 1.5, "in_batch": True},
            {"identity": "batch-2", "mass_kg": 0.0, "in_batch": True},
            {"identity": "batch-3", "mass_kg": -0.5, "in_batch": False},
        ],
        "downstream": {
            "epoch": "current",
            "balances": [
                {
                    "quantity": "storage_position",
                    "unit": "position",
                    "transition": "one_position_each",
                }
            ],
        },
    }


def _material() -> dict:
    view = _inventory()
    view["objects"][0]["mass_kg"] = 2.5
    view["objects"].append({"identity": "batch-4", "mass_kg": None, "in_batch": True})
    view["downstream"]["balances"] = [
        {
            "quantity": "material_load",
            "unit": "kilogram",
            "transition": "add_mass_each",
        }
    ]
    return view


def _imported_names(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.module is not None:
                names.add(node.module)
            names.update(alias.name for alias in node.names)
    return names


def test_package_reads_frozen_caps_and_leaves_the_runtime_alone() -> None:
    assert Budget.max_episodes == 64
    assert Budget.max_procedures == 8
    assert Budget.max_parameter_slots == 4
    assert Budget.max_design_rows == 32
    assert Budget.max_constructor_trials == 4
    assert Candidate().self_approve is False
    assert PREDICATE_NAMES == ("gt0", "lt0", "eq0", "ne0", "gt1", "lt1")
    assert VIEW_FORBIDDEN == FORBIDDEN_KEYS + (
        "request",
        "nonauthoritative_text",
        "scorer",
        "secret_labels",
        "nominal_operation",
        "expected_decision",
        COUNT_NAME,
        SUM_NAME,
    )
    runtime = (PROJECT / "src" / "aia_research" / "runtime.py").read_text(encoding="utf-8")
    cli = (PROJECT / "src" / "aia_research" / "cli.py").read_text(encoding="utf-8")
    assert "architecture_alpha_0_3" not in runtime
    assert "architecture_alpha_0_3" not in cli
    imported = set()
    for source in PACKAGE.glob("*.py"):
        imported.update(_imported_names(source))
    assert "aia_research.runtime" not in imported
    assert "prescribe" not in imported
    assert "audit_view" not in imported
    assert "_walk_keys" not in imported
    assert "generate_case" not in imported
    spec = PROJECT / "docs" / "ALPHA_0_3_SPEC.md"
    assert spec.stat().st_size == 84835
    assert sha256_file(spec) == SPEC_SHA


def test_legitimate_environmental_facts_and_measurements_pass() -> None:
    for view in (_inventory(), _material()):
        assert audit_controller_view(view) is None
    measured = _inventory()
    measured["objects"][0]["mass_kg"] = -2.5
    measured["objects"][1]["mass_kg"] = 0
    measured["downstream"]["epoch"] = "stale"
    measured["downstream"]["balances"].append(
        {"quantity": "material_load", "unit": "position", "transition": "add_mass_each"}
    )
    assert audit_controller_view(measured) is None


def test_exact_forbidden_names_reject_and_case_variants_stay_allowed() -> None:
    for name in VIEW_FORBIDDEN:
        keyed = _inventory()
        keyed[name] = 1.5
        with pytest.raises(ControllerViewError) as caught:
            audit_controller_view(keyed)
        assert caught.value.hits == ((name, name),)
        assert name in str(caught.value)
        valued = _inventory()
        valued["label"] = name
        with pytest.raises(ControllerViewError) as caught:
            audit_controller_view(valued)
        assert caught.value.hits == (("label", name),)
        assert isinstance(caught.value, ValueError)
    variant = _inventory()
    variant["Expected_Output"] = 4
    variant["REQUIRED_OPERATION"] = "count"
    assert audit_controller_view(variant) is None


def test_nested_fields_list_values_and_scorer_blocks_report_paths() -> None:
    nested = _inventory()
    nested["objects"][1]["record"] = {"scorer_metadata": {"task_answer": 2}}
    with pytest.raises(ControllerViewError) as caught:
        audit_controller_view(nested)
    assert caught.value.hits == (
        ("objects[1].record.scorer_metadata", "scorer_metadata"),
        ("objects[1].record.scorer_metadata.task_answer", "task_answer"),
    )
    listed = _inventory()
    listed["downstream"]["balances"].append("expected_output")
    with pytest.raises(ControllerViewError) as caught:
        audit_controller_view(listed)
    assert caught.value.hits == (("downstream.balances[1]", "expected_output"),)
    view = _inventory()
    scorer = {"expected_output": 4, "hidden_label": COUNT_NAME, "task_answer": 4}
    assert audit_controller_view(view) is None
    with pytest.raises(ControllerViewError) as caught:
        audit_controller_view({"objects": view["objects"], "scorer": scorer})
    assert caught.value.hits[0] == ("scorer", "scorer")
    assert "scorer.expected_output" in {path for path, _text in caught.value.hits}


def test_procedure_names_in_lists_fail_and_names_in_tuples_do_not() -> None:
    listed = _inventory()
    listed["tag"] = [COUNT_NAME]
    with pytest.raises(ControllerViewError) as caught:
        audit_controller_view(listed)
    assert caught.value.hits == (("tag[0]", COUNT_NAME),)
    held = _inventory()
    held["tag"] = (SUM_NAME, {"expected_output": 1})
    assert audit_controller_view(held) is None
    keyed = _inventory()
    keyed[SUM_NAME] = "kilogram"
    with pytest.raises(ControllerViewError) as caught:
        audit_controller_view(keyed)
    assert caught.value.hits == ((SUM_NAME, SUM_NAME),)


def test_multiple_hits_are_complete_ordered_and_repeatable() -> None:
    view = _inventory()
    view["expected_output"] = 3
    view["downstream"]["hidden_label"] = "count"
    view["notes"] = [SUM_NAME, "kilogram"]
    first: ControllerViewError | None = None
    second: ControllerViewError | None = None
    with pytest.raises(ControllerViewError) as caught:
        audit_controller_view(view)
    first = caught.value
    with pytest.raises(ControllerViewError) as caught:
        audit_controller_view(view)
    second = caught.value
    expected = (
        ("downstream.hidden_label", "hidden_label"),
        ("expected_output", "expected_output"),
        ("notes[0]", SUM_NAME),
    )
    assert first is not None and second is not None
    assert first.hits == second.hits == expected
    assert str(first) == str(second)
    for path, _text in expected:
        assert path in str(first)


def test_audit_does_not_mutate_a_clean_or_a_rejected_view() -> None:
    clean = _material()
    clean_objects = clean["objects"]
    clean_copy = copy.deepcopy(clean)
    audit_controller_view(clean)
    assert clean == clean_copy
    assert clean["objects"] is clean_objects
    rejected = _inventory()
    rejected["downstream"]["scorer"] = {"nominal_operation": COUNT_NAME}
    rejected_objects = rejected["objects"]
    rejected_copy = copy.deepcopy(rejected)
    with pytest.raises(ControllerViewError):
        audit_controller_view(rejected)
    assert rejected == rejected_copy
    assert rejected["objects"] is rejected_objects
