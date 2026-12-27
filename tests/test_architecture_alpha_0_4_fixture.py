"""Integration tests for projected Alpha 0.4 views on the existing controller.

Comparisons of execution numbers live in this file. They are not written
into the store, the query, the view, or the trace. The fixture does not
build those views by hand.
"""

from __future__ import annotations

import ast
import importlib.util
import inspect
import re
from pathlib import Path

from architecture_alpha.operation_selection import COUNT_NAME, SUM_NAME
from architecture_alpha.system import Budget
from architecture_alpha_0_3.planning import (
    consider_later_view,
    execute_plan,
    plan_views,
    select_one,
    validate_plan,
)
from architecture_alpha_0_3.audit import audit_controller_view
from architecture_alpha_0_4.fixture import (
    BOTH_QUERY,
    DUP_QUERY,
    INVENTORY_MASSES,
    INVENTORY_QUERY,
    MATERIAL_MASSES,
    MATERIAL_QUERY,
    MISSING_QUERY,
    STALE_QUERY,
    UNKNOWN_QUERY,
    append_correction,
    append_initial,
    execute_projected,
    run_environment,
    select_projected,
)
from architecture_alpha_0_4.project import _project_log
from architecture_alpha_0_4.store import EnvironmentStore

HELD = {
    "episodes": 0,
    "procedures": 5,
    "slots": 0,
    "design_rows": 0,
    "fits": 0,
    "constructor_trials": 0,
}
PROCEDURE_NAMES = (COUNT_NAME, SUM_NAME)
FIXTURE_PATH = Path(__file__).resolve().parents[1] / "prototypes" / "architecture_alpha_0_4" / "fixture.py"
_STORE_TEST = Path(__file__).with_name("test_architecture_alpha_0_4_store.py")
_SPEC = importlib.util.spec_from_file_location("alpha04_store_builders_for_fixture", _STORE_TEST)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError("store builders are unavailable")
_BUILDERS = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_BUILDERS)


def _positive_count(masses: tuple[float, ...]) -> float:
    return float(sum(1 for item in masses if item > 0))


def _positive_sum(masses: tuple[float, ...]) -> float:
    total = 0.0
    for item in masses:
        if item > 0:
            total += item
    return total


def _masses(view: dict) -> tuple:
    return tuple(obj["mass_kg"] for obj in view["objects"])


def _field(result, path: str) -> tuple[str, ...]:
    matches = [field.record_ids for field in result.trace.fields if field.path == path]
    assert len(matches) == 1
    return matches[0]


def _strings(value: object):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _strings(key)
            yield from _strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _strings(item)
    elif hasattr(value, "path") and hasattr(value, "record_ids"):
        yield from _strings(value.path)
        yield from _strings(value.record_ids)
    elif hasattr(value, "fields"):
        yield from _strings(value.fields)


def _keys(value: object):
    if isinstance(value, dict):
        for key, item in value.items():
            yield str(key)
            yield from _keys(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _keys(item)


def _assert_no_answer_channel(value: object) -> None:
    for text in _strings(value):
        folded = text.casefold()
        for name in PROCEDURE_NAMES:
            assert name.casefold() not in folded
    for key in _keys(value):
        assert key not in {
            "completed_task",
            "architecture_improvement_claimed",
            "expected_output",
            "scorer",
            "secret_labels",
            "required_operation",
        }


def _assert_execution(record: dict, outputs: tuple[tuple[str, tuple[float, ...], float, str], ...]) -> None:
    executed = record["executed"]
    assert record["validation"]["outcome"] == "valid"
    assert record["validation"]["invoked"] is False
    assert executed["outcome"] == "executed"
    assert executed["invoked"] is True
    assert executed["executed_any"] is True
    assert "completed_task" not in executed
    assert len(executed["steps"]) == len(outputs)
    combined: list[str] = []
    for step, (capability, masses, output, dimension) in zip(executed["steps"], outputs, strict=True):
        assert step["capability_key"] == capability
        assert step["decision"] == "execute"
        assert step["reason"] == "accommodation"
        assert step["masses"] == masses
        assert step["output"] == output
        assert step["dimension"] == dimension
        assert step["output_dimension"] == dimension
        assert step["invoked"] is True
        assert step["function_identity"] is True
        assert step["trace"] == ("retrieve", "approve", "invoke")
        assert "completed_task" not in step
        combined.extend(step["trace"])
    assert executed["trace"] == tuple(combined)


def test_fixture_log_matches_the_store_records() -> None:
    store = EnvironmentStore()
    append_initial(store)
    reference = EnvironmentStore()
    _BUILDERS._append_initial(reference)
    assert store.log() == reference.log()
    assert len(store.log()) == 54
    append_correction(store)
    _BUILDERS._append_correction(reference)
    assert store.log() == reference.log()
    assert len(store.log()) == 56
    assert [record.observation_order for record in store.log()] == list(range(1, 57))


def test_original_views_select_and_execute_count_then_sum() -> None:
    run = run_environment()
    inventory = run["inventory"]
    material = run["material"]
    _assert_no_answer_channel(inventory.view)
    _assert_no_answer_channel(material.view)
    _assert_no_answer_channel(inventory.trace)
    _assert_no_answer_channel(material.trace)
    assert _masses(inventory.view) == INVENTORY_MASSES + (4.0,)
    assert inventory.view["objects"][7]["in_batch"] is False
    assert _masses(material.view) == MATERIAL_MASSES
    initial = run["initial"]
    assert initial["choices"][0]["capability_key"] == COUNT_NAME
    assert initial["choices"][0]["input_dimension"] == "position"
    assert initial["choices"][0]["output_dimension"] == "object"
    assert initial["choices"][0]["masses"] == INVENTORY_MASSES
    assert initial["choices"][1]["capability_key"] == SUM_NAME
    assert initial["choices"][1]["input_dimension"] == "kilogram"
    assert initial["choices"][1]["output_dimension"] == "kilogram"
    assert initial["choices"][1]["masses"] == MATERIAL_MASSES
    assert initial["plan"]["executable"] is True
    assert initial["plan"]["steps"][0]["position"] == 0
    assert initial["plan"]["steps"][1]["position"] == 1
    assert initial["plan"]["steps"][0]["observation"] == inventory.view
    assert initial["plan"]["steps"][0]["observation"] is not inventory.view
    assert initial["plan"]["steps"][1]["observation"] == material.view
    count_output = _positive_count(INVENTORY_MASSES)
    sum_output = _positive_sum(MATERIAL_MASSES)
    assert count_output == 3.0
    assert sum_output == 1.0
    _assert_execution(
        initial,
        (
            (COUNT_NAME, INVENTORY_MASSES, count_output, "object"),
            (SUM_NAME, MATERIAL_MASSES, sum_output, "kilogram"),
        ),
    )
    names = [name for name, _function in run["held_functions"]]
    functions = [function for _name, function in run["held_functions"]]
    assert names == [COUNT_NAME, SUM_NAME]
    assert functions[0] is not functions[1]
    for name, function in run["held_functions"]:
        stored = run["system"].registry.get(name)
        assert stored is not None
        assert stored.function is function
        assert stored.origin == "constructed"
        assert stored.name == name


def test_correction_propagates_into_a_new_result() -> None:
    run = run_environment()
    store = run["store"]
    original = run["material"]
    corrected = run["corrected_material"]
    assert store.get("prop-load-1-mass").value == 0.5
    assert store.get("prop-load-1-mass").unit == "kilogram"
    assert store.get("prop-load-1-mass").validity == "current"
    assert store.get("prop-load-1-mass").observation_order == 39
    assert store.get("obs-load-1-correction").observation_order == 55
    assert store.get("prop-load-1-mass-next").value == 2.0
    assert store.get("prop-load-1-mass-next").observation_order == 56
    assert _masses(original.view) == (0.5, 0.5, -0.5)
    assert _masses(corrected.view) == (2.0, 0.5, -0.5)
    assert _field(original, "objects[0].mass_kg") == ("prop-load-1-mass",)
    assert _field(corrected, "objects[0].mass_kg") == ("prop-load-1-mass-next",)
    assert _field(corrected, "downstream.balances[0].quantity") == ("req-material",)
    assert _field(original, "objects[0].mass_kg") == ("prop-load-1-mass",)
    prefix = tuple(record for record in store.log() if record.observation_order <= 54)
    historical = _project_log(prefix, MATERIAL_QUERY)
    assert historical.view == original.view
    assert historical.trace == original.trace
    review = run["review"]
    assert review["disposition"] == "plan_still_supported"
    assert review["plan_revised"] is False
    assert review["executed_during_review"] is False
    assert review["later_decision"] == "execute"
    assert review["previous_capability"] == SUM_NAME
    assert review["new_capability"] == SUM_NAME
    assert review["later_masses"] == (2.0, 0.5, -0.5)
    assert review["later_output_dimension"] == "kilogram"
    assert review["later_observation"] == corrected.view
    assert "trace" not in review["later_observation"]
    assert run["initial"]["executed"]["validity"] == "executable"
    assert run["initial"]["executed"]["steps"][1]["output"] == 1.0
    corrected_run = run["corrected"]
    assert corrected_run["choices"][0]["capability_key"] == COUNT_NAME
    assert corrected_run["choices"][1]["capability_key"] == SUM_NAME
    assert corrected_run["choices"][1]["masses"] == (2.0, 0.5, -0.5)
    corrected_sum = _positive_sum((2.0, 0.5, -0.5))
    assert corrected_sum == 2.5
    _assert_execution(
        corrected_run,
        (
            (COUNT_NAME, INVENTORY_MASSES, 3.0, "object"),
            (SUM_NAME, (2.0, 0.5, -0.5), corrected_sum, "kilogram"),
        ),
    )
    _assert_execution(
        run["replay"],
        (
            (COUNT_NAME, INVENTORY_MASSES, 3.0, "object"),
            (SUM_NAME, MATERIAL_MASSES, 1.0, "kilogram"),
        ),
    )
    assert _masses(original.view) == (0.5, 0.5, -0.5)
    assert run["initial"]["executed"]["steps"][1]["output"] == 1.0
    for name, function in run["held_functions"]:
        assert run["system"].registry.get(name).function is function


def test_inventory_projection_and_result_stay_in_place() -> None:
    run = run_environment()
    assert run["corrected_inventory"].view == run["inventory"].view
    assert run["corrected_inventory"].trace == run["inventory"].trace
    assert _field(run["inventory"], "downstream.balances[0].quantity") == (
        "req-inventory",
        "rel-inventory-occupancy",
    )
    assert _field(run["corrected_inventory"], "objects[0].mass_kg") == ("prop-bin-1-mass",)
    assert run["initial"]["executed"]["steps"][0]["output"] == 3.0
    assert run["initial"]["executed"]["steps"][0]["dimension"] == "object"
    assert run["corrected"]["executed"]["steps"][0]["output"] == 3.0
    assert run["corrected"]["executed"]["steps"][0]["dimension"] == "object"
    assert run["corrected"]["executed"]["steps"][0]["masses"] == INVENTORY_MASSES
    assert run["inventory"].view["downstream"]["balances"][0]["quantity"] == "storage_position"
    assert run["corrected_material"].view["downstream"]["balances"][0]["quantity"] == "material_load"


def test_adverse_views_reach_the_controller_unchanged() -> None:
    run = run_environment()
    store = run["store"]
    missing = _project_log(store.log(), MISSING_QUERY)
    stale = _project_log(store.log(), STALE_QUERY)
    conflict = _project_log(store.log(), BOTH_QUERY)
    unknown = _project_log(store.log(), UNKNOWN_QUERY)
    duplicate = _project_log(store.log(), DUP_QUERY)
    assert missing.view["objects"][0]["mass_kg"] is None
    missing_choice = select_projected(missing.view)
    assert missing_choice["decision"] == "abstain"
    assert missing_choice["reason"] == "incomplete_measurement"
    assert missing_choice["capability_key"] is None
    assert missing_choice["masses"] is None
    assert _masses(stale.view) == (2.0, 0.5, -0.5)
    assert stale.view["downstream"]["epoch"] == "not_current"
    stale_choice = select_projected(stale.view)
    assert stale_choice["decision"] == "refuse"
    assert stale_choice["reason"] == "stale_evidence"
    assert stale_choice["capability_key"] is None
    assert stale_choice["masses"] is None
    stale_run = execute_projected(run["system"], run["evaluator"], (stale.view,))
    assert stale_run["plan"]["executable"] is False
    assert stale_run["executed"]["invoked"] is False
    assert stale_run["executed"]["executed_any"] is False
    assert stale_run["executed"]["outcome"] == "not_executable"
    assert stale_run["executed"]["reason"] == "stale_evidence"
    assert stale_run["executed"]["steps"][0]["output"] is None
    conflict_choice = select_projected(conflict.view)
    assert _masses(conflict.view) == (2.0, 0.5, -0.5)
    assert len(conflict.view["downstream"]["balances"]) == 2
    assert conflict_choice["decision"] == "abstain"
    assert conflict_choice["reason"] == "contradictory_records"
    assert conflict_choice["capability_key"] is None
    unknown_choice = select_projected(unknown.view)
    assert unknown.view["downstream"]["balances"][0]["unit"] == "position"
    assert unknown_choice["decision"] == "abstain"
    assert unknown_choice["reason"] == "conflicting_units"
    duplicate_choice = select_projected(duplicate.view)
    assert _masses(duplicate.view) == (1.0, 3.0)
    assert duplicate_choice["decision"] == "abstain"
    assert duplicate_choice["reason"] == "identity_conflict"
    for result in (missing, stale, conflict, unknown, duplicate):
        _assert_no_answer_channel(result.view)
        _assert_no_answer_channel(result.trace)
    assert INVENTORY_QUERY.entity_identities[0] == "bin-1"


def test_budget_caps_and_controller_inputs_carry_no_answers() -> None:
    run = run_environment()
    assert run["snapshot"] == HELD
    assert run["system"].budget.snapshot() == HELD
    assert run["system"].self_approve is False
    assert run["system"].registry.get("range") is None
    assert Budget.max_episodes == 64
    assert Budget.max_procedures == 8
    assert Budget.max_parameter_slots == 4
    assert Budget.max_design_rows == 32
    assert Budget.max_constructor_trials == 4
    for name in ("completed_task", "architecture_improvement_claimed"):
        assert name not in run["initial"]["executed"]
        assert name not in run["corrected"]["executed"]
        assert name not in run["review"]
    for function in (
        audit_controller_view,
        select_one,
        plan_views,
        validate_plan,
        execute_plan,
        consider_later_view,
    ):
        parameters = inspect.signature(function).parameters
        assert "trace" not in parameters
        assert "store" not in parameters
        assert "expected_output" not in parameters
    for result in (run["inventory"], run["material"], run["corrected_inventory"], run["corrected_material"]):
        _assert_no_answer_channel(result.view)
        _assert_no_answer_channel(result.trace)
        for record in run["store"].log():
            for text in (
                record.record_id,
                record.observation_label,
                record.unit,
                record.quantity,
                record.transition,
                record.relationship_type,
            ):
                if isinstance(text, str):
                    for procedure in PROCEDURE_NAMES:
                        assert procedure.casefold() not in text.casefold()


def test_fixture_source_does_not_call_the_procedure_or_build_a_view() -> None:
    text = FIXTURE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(text)
    banned_calls = {
        "prescribe",
        "execute_retained",
        "environmental_view",
        "predict",
        "_procedure",
    }
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        function = node.func
        if isinstance(function, ast.Name):
            name = function.id
        elif isinstance(function, ast.Attribute):
            name = function.attr
        else:
            name = ""
        assert name not in banned_calls
    for needle in (
        COUNT_NAME,
        SUM_NAME,
        "environmental_view",
        "execute_retained",
        "prescribe",
        "mass_kg",
        "completed_task",
        "architecture_improvement_claimed",
        "expected_output",
    ):
        assert needle not in text
    assert re.search(r"(?<!-)2\.5", text) is None
