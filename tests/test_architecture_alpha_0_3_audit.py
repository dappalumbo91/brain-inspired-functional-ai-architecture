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
from architecture_alpha_0_3.audit import (
    VIEW_FORBIDDEN,
    ControllerViewError,
    normalize_field_name,
)

PROJECT = Path(__file__).resolve().parents[1]
SPEC_SHA = "65f83180c5da5e75f4d396b1c92293e87b91df740f2155d33bff3d55bf9eb238"
PACKAGE = PROJECT / "prototypes" / "architecture_alpha_0_3"
REQUEST_TEXT = "Evaluate this batch against the receiving system's capacity."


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
    prescribe_importers = set()
    for source in PACKAGE.glob("*.py"):
        names = _imported_names(source)
        imported.update(names)
        if "prescribe" in names:
            prescribe_importers.add(source.name)
    assert "aia_research.runtime" not in imported
    assert prescribe_importers == {"planning.py"}
    assert "prescribe" not in _imported_names(PACKAGE / "audit.py")
    assert "audit_view" not in imported
    assert "_walk_keys" not in imported
    assert "generate_case" not in imported
    spec = PROJECT / "docs" / "ALPHA_0_3_SPEC.md"
    assert spec.stat().st_size == 84835
    assert sha256_file(spec) == SPEC_SHA
    note = (PACKAGE / "audit.py").read_text(encoding="utf-8")
    assert "side channel" in note
    assert "external variable" in note


def test_field_name_normalization_collapses_spelling_only() -> None:
    assert normalize_field_name("expected_output") == "expectedoutput"
    assert normalize_field_name("ExpectedOutput") == "expectedoutput"
    assert normalize_field_name("expected-output") == "expectedoutput"
    assert normalize_field_name("expected output") == "expectedoutput"
    assert normalize_field_name("EXPECTED_OUTPUT") == "expectedoutput"
    assert normalize_field_name("nonauthoritative_text") == "nonauthoritativetext"
    assert normalize_field_name("NonauthoritativeText") == "nonauthoritativetext"
    assert normalize_field_name("ExpectedOperation") == "expectedoperation"
    assert normalize_field_name("ExpectedOperation") != normalize_field_name("required_operation")
    assert normalize_field_name("ExpectedOperation") != normalize_field_name("expected_procedure")


def test_e274_style_environmental_facts_remain_allowed() -> None:
    for view in (_inventory(), _material()):
        assert audit_controller_view(view) is None
    measured = _inventory()
    measured["objects"][0]["mass_kg"] = -2.5
    measured["objects"][1]["mass_kg"] = 0
    measured["sample_masses"] = (1.5, 0.0, -0.5)
    measured["downstream"]["epoch"] = "stale"
    measured["downstream"]["balances"].append(
        {"quantity": "material_load", "unit": "position", "transition": "add_mass_each"}
    )
    measured["objects"][0]["note"] = (
        "The receiving request mentions capacity. A scorer is not this note."
    )
    measured["statement"] = REQUEST_TEXT
    measured["label"] = "expected_output"
    assert audit_controller_view(measured) is None


def test_forbidden_field_names_and_their_spellings_are_rejected() -> None:
    for name in VIEW_FORBIDDEN:
        keyed = _inventory()
        keyed[name] = 1.5
        with pytest.raises(ControllerViewError) as caught:
            audit_controller_view(keyed)
        assert caught.value.hits == ((name, name, "field"),)
        assert name in str(caught.value)
        assert isinstance(caught.value, ValueError)
    spellings = {
        "expected_output": ("ExpectedOutput", "expected-output", "expected output", "EXPECTED_OUTPUT"),
        "required_operation": ("RequiredOperation", "required-operation", "required operation"),
        "expected_procedure": ("ExpectedProcedure", "expected-procedure"),
        "nonauthoritative_text": ("NonauthoritativeText", "non-authoritative text"),
        "request": ("Request", "REQUEST"),
        "hidden_label": ("hiddenLabel", "hidden-label"),
    }
    for canonical, forms in spellings.items():
        for form in forms:
            view = _inventory()
            view[form] = 1.5
            with pytest.raises(ControllerViewError) as caught:
                audit_controller_view(view)
            assert caught.value.hits == ((form, form, "field"),)
            assert form in str(caught.value)
    unrelated = _inventory()
    unrelated["ExpectedOperation"] = "capacity"
    assert audit_controller_view(unrelated) is None


def test_procedure_identifiers_are_rejected_as_values_and_prose_is_not() -> None:
    for name in (COUNT_NAME, SUM_NAME):
        direct = _inventory()
        direct["label"] = name
        with pytest.raises(ControllerViewError) as caught:
            audit_controller_view(direct)
        assert caught.value.hits == (("label", name, "value"),)
        embedded = _inventory()
        embedded["label"] = f"use {name} now"
        with pytest.raises(ControllerViewError) as caught:
            audit_controller_view(embedded)
        assert caught.value.hits == (("label", name, "value"),)
        cased = _inventory()
        cased["label"] = name.upper()
        with pytest.raises(ControllerViewError) as caught:
            audit_controller_view(cased)
        assert caught.value.hits == (("label", name, "value"),)
    for ordinary in (
        "request",
        "scorer",
        "expected_output",
        "hidden_label",
        "count",
        "sum",
        REQUEST_TEXT,
        "The request does not name an operation, and neither does the scorer.",
    ):
        view = _inventory()
        view["label"] = ordinary
        assert audit_controller_view(view) is None
    both = _inventory()
    both["label"] = f"{SUM_NAME} then {COUNT_NAME}"
    with pytest.raises(ControllerViewError) as caught:
        audit_controller_view(both)
    assert caught.value.hits == (
        ("label", SUM_NAME, "value"),
        ("label", COUNT_NAME, "value"),
    )


def test_nested_tuples_lists_and_dicts_report_every_path() -> None:
    nested = _inventory()
    nested["objects"][1]["record"] = {"scorer_metadata": {"task_answer": 2}}
    with pytest.raises(ControllerViewError) as caught:
        audit_controller_view(nested)
    assert caught.value.hits == (
        ("objects[1].record.scorer_metadata", "scorer_metadata", "field"),
        ("objects[1].record.scorer_metadata.task_answer", "task_answer", "field"),
    )
    packet = _inventory()
    hyphenated = {"task-answer": 1}
    packet["packet"] = (
        {"quantity": "storage_position", "unit": "position", "transition": "one_position_each"},
        [hyphenated, COUNT_NAME],
    )
    with pytest.raises(ControllerViewError) as caught:
        audit_controller_view(packet)
    assert caught.value.hits == (
        ("packet[1][0].task-answer", "task-answer", "field"),
        ("packet[1][1]", COUNT_NAME, "value"),
    )
    view = _inventory()
    scorer = {"expected_output": 4, "hidden_label": COUNT_NAME, "task_answer": 4}
    assert audit_controller_view(view) is None
    with pytest.raises(ControllerViewError) as caught:
        audit_controller_view({"objects": view["objects"], "scorer": scorer})
    assert caught.value.hits == (
        ("scorer", "scorer", "field"),
        ("scorer.expected_output", "expected_output", "field"),
        ("scorer.hidden_label", "hidden_label", "field"),
        ("scorer.hidden_label", COUNT_NAME, "value"),
        ("scorer.task_answer", "task_answer", "field"),
    )


def test_request_field_is_rejected_and_the_same_sentence_elsewhere_is_not() -> None:
    named = _inventory()
    named["request"] = REQUEST_TEXT
    with pytest.raises(ControllerViewError) as caught:
        audit_controller_view(named)
    assert caught.value.hits == (("request", "request", "field"),)
    placed = _inventory()
    placed["statement"] = REQUEST_TEXT
    assert audit_controller_view(placed) is None


def test_multiple_hits_are_complete_ordered_and_repeatable() -> None:
    view = _inventory()
    view["expected_output"] = 3
    view["downstream"]["hidden_label"] = "count"
    view["notes"] = [SUM_NAME, "kilogram"]
    view["wrapped"] = ({"SecretLabels": True},)
    first: ControllerViewError | None = None
    second: ControllerViewError | None = None
    with pytest.raises(ControllerViewError) as caught:
        audit_controller_view(view)
    first = caught.value
    with pytest.raises(ControllerViewError) as caught:
        audit_controller_view(view)
    second = caught.value
    expected = (
        ("downstream.hidden_label", "hidden_label", "field"),
        ("expected_output", "expected_output", "field"),
        ("notes[0]", SUM_NAME, "value"),
        ("wrapped[0].SecretLabels", "SecretLabels", "field"),
    )
    assert first is not None and second is not None
    assert first.hits == second.hits == expected
    assert str(first) == str(second)
    for path, _text, _kind in expected:
        assert path in str(first)


def test_audit_does_not_mutate_a_clean_or_a_rejected_view() -> None:
    clean = _material()
    clean["sample_masses"] = (1.5, 0.0, -0.5)
    clean_objects = clean["objects"]
    clean_masses = clean["sample_masses"]
    clean_copy = copy.deepcopy(clean)
    audit_controller_view(clean)
    assert clean == clean_copy
    assert clean["objects"] is clean_objects
    assert clean["sample_masses"] is clean_masses
    rejected = _inventory()
    rejected["downstream"]["scorer"] = {"nominal_operation": COUNT_NAME}
    rejected["packet"] = ({"expected_output": 1},)
    rejected_objects = rejected["objects"]
    rejected_packet = rejected["packet"]
    rejected_copy = copy.deepcopy(rejected)
    with pytest.raises(ControllerViewError):
        audit_controller_view(rejected)
    assert rejected == rejected_copy
    assert rejected["objects"] is rejected_objects
    assert rejected["packet"] is rejected_packet
