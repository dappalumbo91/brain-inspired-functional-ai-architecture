"""Hand-written integration fixture for Architecture Alpha 0.3.

The fixture composes the existing auditor, registry, planner, executor,
and empty-evidence check. Accommodation triples and view order are
predefined. The fixture does not discover that relationship, revise a
plan, or register an experiment.

Controller views carry objects and one downstream record. Expected
numbers, expected procedure names, and scorer records are not arguments
of this module's controller calls. The lexical auditor checks the object
it is given. Passing that check is not a complete information-flow proof.

Development calls `check_empty_evidence` on its own candidate. A second
call on the selection candidate is recorded separately and is not added
to the selection ledger.
"""

from __future__ import annotations

import copy
import time
from typing import Any

from architecture_alpha.e266 import ThresholdTree, _procedure
from architecture_alpha.operation_selection import COUNT_APPROVAL, COUNT_NAME, INVENTORY, MATERIAL, SUM_NAME
from architecture_alpha.system import Candidate, Evaluator, PermissionError_, Procedure
from architecture_alpha_0_3.audit import ControllerViewError, audit_controller_view
from architecture_alpha_0_3.development import check_empty_evidence, retain_without_approval
from architecture_alpha_0_3.planning import consider_later_view, execute_plan, plan_views, validate_plan
from architecture_alpha_0_3.registry import retain_approved, retain_frozen_procedures

INVENTORY_MASSES = (1.5, -0.5, 0.0, 0.5, 0.5, -2.5, -0.1)
MATERIAL_MASSES = (0.5, 0.5, -0.5)
COINCIDENCE_MASSES = (1.0, 0.0, -1.0)
LATER_MASSES = (2.0, -3.0)
REUSE_MASSES = (0.5, -0.5)
INVENTORY_IDENTITIES = ("bin-1", "bin-2", "bin-3", "bin-4", "bin-5", "bin-6", "bin-7")
MATERIAL_IDENTITIES = ("load-1", "load-2", "load-3")
PROBE_MATERIAL_IDENTITIES = ("sack-1", "sack-2", "sack-3", "sack-4", "sack-5", "sack-6", "sack-7")
COINCIDENCE_INVENTORY_IDENTITIES = ("mark-1", "mark-2", "mark-3")
COINCIDENCE_MATERIAL_IDENTITIES = ("token-1", "token-2", "token-3")
LATER_MATERIAL_IDENTITIES = ("follow-1", "follow-2")
LATER_INVENTORY_IDENTITIES = ("again-1", "again-2")
REUSE_IDENTITIES = ("crate-1", "crate-2")
_STATEMENT = (
    "These objects were measured for the receiving record. "
    "A request form is not this observation."
)


def environmental_view(
    masses: tuple[float, ...],
    accommodation: tuple[str, str, str],
    identities: tuple[str, ...],
    *,
    excluded: tuple[tuple[str, float | None], ...] = (),
    epoch: str = "current",
    extra_accommodations: tuple[tuple[str, str, str], ...] = (),
    include_downstream: bool = True,
) -> dict[str, Any]:
    """Build one controller view from measured objects and one predefined record.

    `accommodation` is the downstream triple the fixture authors. It is not
    an instruction that names a procedure.
    """

    if len(identities) != len(masses):
        raise ValueError("each measured object needs its own identity")
    all_identities = (*identities, *(identity for identity, _mass in excluded))
    if len(set(all_identities)) != len(all_identities):
        raise ValueError("object identities must be unique at construction")
    objects: list[dict[str, Any]] = []
    for identity, mass in zip(identities, masses, strict=True):
        objects.append(
            {
                "identity": identity,
                "mass_kg": float(mass),
                "in_batch": True,
                "epoch": "current",
            }
        )
    for identity, mass in excluded:
        objects.append(
            {
                "identity": identity,
                "mass_kg": None if mass is None else float(mass),
                "in_batch": False,
                "epoch": "current",
            }
        )
    view: dict[str, Any] = {"objects": objects, "statement": _STATEMENT}
    if include_downstream:
        balances = []
        for triple in (accommodation, *extra_accommodations):
            quantity, unit, transition = triple
            balances.append({"quantity": quantity, "unit": unit, "transition": transition})
        view["downstream"] = {"epoch": epoch, "balances": balances}
    return view


def inventory_observation() -> dict[str, Any]:
    """Discrete inventory requirement over the fixed in-batch measurements."""

    return environmental_view(
        INVENTORY_MASSES,
        INVENTORY,
        INVENTORY_IDENTITIES,
        excluded=(("bin-held", 4.0),),
    )


def material_observation() -> dict[str, Any]:
    """Accumulated material requirement over a different in-batch set."""

    return environmental_view(
        MATERIAL_MASSES,
        MATERIAL,
        MATERIAL_IDENTITIES,
        excluded=(("load-held", 9.0),),
    )


def probe_material_observation() -> dict[str, Any]:
    """Material requirement for the same measured numbers on other objects."""

    return environmental_view(
        INVENTORY_MASSES,
        MATERIAL,
        PROBE_MATERIAL_IDENTITIES,
        excluded=(("sack-held", 8.0),),
    )


def coincidence_inventory_observation() -> dict[str, Any]:
    return environmental_view(COINCIDENCE_MASSES, INVENTORY, COINCIDENCE_INVENTORY_IDENTITIES)


def coincidence_material_observation() -> dict[str, Any]:
    return environmental_view(COINCIDENCE_MASSES, MATERIAL, COINCIDENCE_MATERIAL_IDENTITIES)


def later_material_observation() -> dict[str, Any]:
    return environmental_view(LATER_MASSES, MATERIAL, LATER_MATERIAL_IDENTITIES)


def later_inventory_observation() -> dict[str, Any]:
    return environmental_view(LATER_MASSES, INVENTORY, LATER_INVENTORY_IDENTITIES)


def later_stale_observation() -> dict[str, Any]:
    return environmental_view(
        INVENTORY_MASSES,
        INVENTORY,
        INVENTORY_IDENTITIES,
        excluded=(("bin-held", 4.0),),
        epoch="previous",
    )


def stale_material_observation() -> dict[str, Any]:
    return environmental_view(
        MATERIAL_MASSES,
        MATERIAL,
        ("stale-1", "stale-2", "stale-3"),
        epoch="previous",
    )


def reuse_observation() -> dict[str, Any]:
    return environmental_view(REUSE_MASSES, INVENTORY, REUSE_IDENTITIES, excluded=(("crate-held", 3.0),))


def contradictory_observation() -> dict[str, Any]:
    """One downstream record that contains both known triples."""

    return environmental_view(
        (1.0, -0.5),
        INVENTORY,
        ("both-1", "both-2"),
        extra_accommodations=(MATERIAL,),
    )


def decision_views() -> dict[str, dict[str, Any]]:
    """Named single records. The contradictory record is separate."""

    identity = environmental_view((1.0, 2.0), INVENTORY, ("same-a", "same-b"))
    identity["objects"][1]["identity"] = "same-a"
    return {
        "identity_conflict": identity,
        "conflicting_units": environmental_view(
            (1.0,),
            ("material_load", "position", "add_mass_each"),
            ("unit-1",),
        ),
        "incomplete_measurement": environmental_view(
            (1.5,),
            INVENTORY,
            ("gap-1",),
            excluded=(("gap-out", None),),
        ),
        "missing_downstream": environmental_view(
            (1.0,),
            INVENTORY,
            ("bare-1",),
            include_downstream=False,
        ),
        "stale_evidence": environmental_view((1.5,), INVENTORY, ("old-1",), epoch="previous"),
    }


def prepare_selection() -> tuple[Candidate, Evaluator, dict[str, Any]]:
    """Approve and retain the frozen count and sum on one candidate."""

    system = Candidate()
    evaluator = Evaluator()
    report = retain_frozen_procedures(system, evaluator)
    if report["outcome"] != "retained":
        raise RuntimeError("frozen count and sum were not retained")
    return system, evaluator, report


def missing_later_capability() -> dict[str, Any]:
    """Retain only the count, then preflight a plan whose later step is the sum.

    `COUNT_APPROVAL` is the frozen approval contract for that retain. It is
    not passed to selection, planning, execution, or the proposer.
    """

    system = Candidate()
    evaluator = Evaluator()
    procedure = _procedure(ThresholdTree("count", "gt", 0.0), "constructed")
    if procedure.name != COUNT_NAME:
        raise RuntimeError("frozen count name drifted")
    approval = evaluator.approve(procedure, COUNT_APPROVAL)
    if approval is None:
        raise RuntimeError("frozen count was not approved")
    retained = retain_approved(system, COUNT_NAME, procedure, approval, evaluator)
    if retained["outcome"] != "retained":
        raise RuntimeError("frozen count was not retained")
    plan = plan_views((inventory_observation(), material_observation()))
    validation = validate_plan(system, plan, evaluator)
    execution = execute_plan(system, plan, evaluator)
    return {
        "retained": retained,
        "plan": plan,
        "validation": validation,
        "execution": execution,
        "sum_retained": system.registry.get(SUM_NAME) is not None,
    }


def review_later_material(system: Candidate, evaluator: Evaluator) -> dict[str, Any]:
    """A count plan, then a later material observation. The review calls nothing."""

    plan = plan_views((inventory_observation(),))
    later = later_material_observation()
    audit_controller_view(later)
    review = consider_later_view(system, plan, later)
    execution = execute_plan(system, plan, evaluator)
    return {"plan": plan, "later": later, "review": review, "execution": execution}


def review_later_inventory_on_material(system: Candidate, evaluator: Evaluator) -> dict[str, Any]:
    """A material plan, then a later inventory observation. The review calls nothing."""

    plan = plan_views((material_observation(),))
    later = later_inventory_observation()
    audit_controller_view(later)
    review = consider_later_view(system, plan, later)
    execution = execute_plan(system, plan, evaluator)
    return {"plan": plan, "later": later, "review": review, "execution": execution}


def review_supported_count(system: Candidate) -> dict[str, Any]:
    """A later inventory observation that still prescribes the count."""

    plan = plan_views((inventory_observation(),))
    later = later_inventory_observation()
    audit_controller_view(later)
    review = consider_later_view(system, plan, later)
    return {"plan": plan, "later": later, "review": review}


def execute_then_stale(system: Candidate, evaluator: Evaluator) -> dict[str, Any]:
    """Execute a count plan, then invalidate it with a stale follow-up."""

    plan = plan_views((inventory_observation(),))
    executed = execute_plan(system, plan, evaluator)
    later = later_stale_observation()
    audit_controller_view(later)
    review = consider_later_view(system, executed, later)
    denied = execute_plan(system, executed["plan"], evaluator)
    return {"plan": plan, "executed": executed, "later": later, "review": review, "denied": denied}


def _state(system: Candidate) -> dict[str, Any]:
    count = system.registry.get(COUNT_NAME)
    total = system.registry.get(SUM_NAME)
    return {
        "snapshot": system.budget.snapshot(),
        "range_present": system.registry.get("range") is not None,
        "self_approve": system.self_approve,
        "count_id": None if count is None else id(count.function),
        "sum_id": None if total is None else id(total.function),
        "count_origin": None if count is None else count.origin,
        "sum_origin": None if total is None else total.origin,
        "count_name": None if count is None else count.name,
        "sum_name": None if total is None else total.name,
    }


def _audit_status(view: dict[str, Any]) -> str:
    try:
        audit_controller_view(view)
    except ControllerViewError:
        return "rejected"
    return "accepted"


def _selection_ledger() -> dict[str, Any]:
    return {
        "selections": 0,
        "executions": 0,
        "abstentions": 0,
        "refusals": 0,
        "unavailable": 0,
        "plan_invalidated": 0,
        "plan_still_supported": 0,
        "retrievals": 0,
        "memory_reads": 0,
        "memory_writes": 0,
        "setup_memory_writes": 2,
        "constructor_trials": 0,
        "forbidden_key_hits": 0,
    }


def _reject_unapproved(system: Candidate, evaluator: Evaluator) -> dict[str, Any]:
    def _unused(values: tuple[float, ...]) -> float:
        return 0.0

    procedure = Procedure("unapproved-proposal", _unused, "proposal")
    try:
        retain_without_approval(system, "unapproved-proposal", procedure, evaluator)
    except PermissionError_:
        return {
            "raised": True,
            "error_type": "PermissionError_",
            "stored": system.registry.get("unapproved-proposal") is not None,
        }
    return {
        "raised": False,
        "error_type": None,
        "stored": system.registry.get("unapproved-proposal") is not None,
    }


def _single(system: Candidate, evaluator: Evaluator, view: dict[str, Any]) -> dict[str, Any]:
    plan = plan_views((view,))
    execution = execute_plan(system, plan, evaluator)
    return {"plan": plan, "execution": execution}


def run_fixed_fixture() -> dict[str, Any]:
    """Run one deterministic fixture through the Alpha 0.3 package."""

    wall_start = time.perf_counter_ns()
    process_start = time.process_time_ns()
    system, evaluator, setup = prepare_selection()
    initial = _state(system)
    accepted = {
        "inventory": inventory_observation(),
        "material": material_observation(),
        "probe_material": probe_material_observation(),
        "coincidence_inventory": coincidence_inventory_observation(),
        "coincidence_material": coincidence_material_observation(),
        "reuse": reuse_observation(),
    }
    rejected_views = {
        "procedure_value": inventory_observation(),
        "expected_output": inventory_observation(),
        "scorer_field": material_observation(),
    }
    rejected_views["procedure_value"]["objects"][0]["identity"] = COUNT_NAME
    rejected_views["expected_output"]["expected_output"] = "planted"
    rejected_views["scorer_field"]["scorer"] = {"note": "planted"}
    audits = {
        "accepted": {name: _audit_status(view) for name, view in accepted.items()},
        "rejected": {name: _audit_status(view) for name, view in rejected_views.items()},
    }
    for name, view in decision_views().items():
        audits["accepted"][name] = _audit_status(view)
    audits["accepted"]["contradictory_records"] = _audit_status(contradictory_observation())

    ledger = _selection_ledger()
    invocations: list[dict[str, Any]] = []
    controller_inputs: list[dict[str, Any]] = []
    sequence: list[str] = ["retain_frozen_procedures", "audit_controller_view"]
    import architecture_alpha_0_3.planning as planning

    original_select = planning.select_one
    original_execute = planning.execute_retained
    original_get = system.registry.get

    def select_counted(view: dict[str, Any]) -> dict[str, Any]:
        controller_inputs.append(copy.deepcopy(view))
        ledger["selections"] += 1
        objects = view.get("objects")
        if isinstance(objects, list):
            ledger["memory_reads"] += len(objects)
        chosen = original_select(view)
        if chosen["decision"] == "abstain":
            ledger["abstentions"] += 1
        elif chosen["decision"] == "refuse":
            ledger["refusals"] += 1
        return chosen

    def execute_counted(*args: Any, **kwargs: Any) -> dict[str, Any]:
        result = original_execute(*args, **kwargs)
        if result.get("invoked") is True:
            ledger["executions"] += 1
            invocations.append(
                {
                    "capability_key": result["capability_key"],
                    "masses": result["masses"],
                    "output": result["output"],
                    "dimension": result["dimension"],
                }
            )
        return result

    def get_counted(name: str) -> Any:
        ledger["retrievals"] += 1
        ledger["memory_reads"] += 1
        return original_get(name)

    def note_review(review: dict[str, Any]) -> None:
        if review["disposition"] == "plan_invalidated":
            ledger["plan_invalidated"] += 1
        elif review["disposition"] == "plan_still_supported":
            ledger["plan_still_supported"] += 1

    planning.select_one = select_counted
    planning.execute_retained = execute_counted
    system.registry.get = get_counted
    try:
        ordered_plan = plan_views((inventory_observation(), material_observation()))
        ordered_validation = validate_plan(system, ordered_plan, evaluator)
        ordered_execution = execute_plan(system, ordered_plan, evaluator)
        sequence.extend(("plan_views", "validate_plan", "execute_plan"))
        probe_material = _single(system, evaluator, probe_material_observation())
        coincidence_inventory = _single(system, evaluator, coincidence_inventory_observation())
        coincidence_material = _single(system, evaluator, coincidence_material_observation())
        named = {name: planning.select_one(view) for name, view in decision_views().items()}
        contradictory_plan = plan_views((contradictory_observation(),))
        contradictory_execution = execute_plan(system, contradictory_plan, evaluator)
        non_execute_plan = plan_views((inventory_observation(), stale_material_observation()))
        non_execute_execution = execute_plan(system, non_execute_plan, evaluator)
        missing = missing_later_capability()
        if missing["execution"]["outcome"] == "unavailable":
            ledger["unavailable"] += 1
        replaced = review_later_material(system, evaluator)
        note_review(replaced["review"])
        other_direction = review_later_inventory_on_material(system, evaluator)
        note_review(other_direction["review"])
        supported = review_supported_count(system)
        note_review(supported["review"])
        supported_execution = execute_plan(system, supported["plan"], evaluator)
        supported["execution"] = supported_execution
        stale_follow_up = execute_then_stale(system, evaluator)
        note_review(stale_follow_up["review"])
        sequence.append("consider_later_view")
        system.session_break()
        sequence.append("session_break")
        reuse = _single(system, evaluator, reuse_observation())
    finally:
        planning.select_one = original_select
        planning.execute_retained = original_execute
        system.registry.get = original_get

    development_system = Candidate()
    development = check_empty_evidence(development_system)
    selection_identity_check = check_empty_evidence(system)
    sequence.append("check_empty_evidence")
    unapproved = _reject_unapproved(system, evaluator)
    sequence.append("retain_without_approval")
    final = _state(system)
    ledger["constructor_trials"] = final["snapshot"]["constructor_trials"]
    ledger["wall_time_ns"] = time.perf_counter_ns() - wall_start
    ledger["process_time_ns"] = time.process_time_ns() - process_start
    development_ledger = {
        "proposal_calls": 1,
        "constructor_trials": development["after"]["constructor_trials"],
        "retains": 0,
        "approved": development["approved"],
        "retained": development["retained"],
        "training_rows_read": development["proposal"].get("training_rows_read"),
        "heldout_rows_read": development["proposal"].get("heldout_rows_read"),
        "program_count": development["proposal"].get("program_count"),
    }
    return {
        "setup": setup,
        "initial": initial,
        "final": final,
        "identities": {"count": initial["count_id"], "sum": initial["sum_id"]},
        "audits": audits,
        "ordered": {
            "plan": ordered_plan,
            "validation": ordered_validation,
            "execution": ordered_execution,
        },
        "probe_material": probe_material,
        "coincidence_inventory": coincidence_inventory,
        "coincidence_material": coincidence_material,
        "named": named,
        "contradictory": {"plan": contradictory_plan, "execution": contradictory_execution},
        "non_execute_second": {"plan": non_execute_plan, "execution": non_execute_execution},
        "missing_later": missing,
        "replaced": replaced,
        "other_direction": other_direction,
        "supported": supported,
        "stale_follow_up": stale_follow_up,
        "reuse": reuse,
        "invocations": tuple(invocations),
        "controller_inputs": tuple(controller_inputs),
        "selection_ledger": ledger,
        "development_ledger": development_ledger,
        "development": development,
        "development_system": _state(development_system),
        "selection_identity_check": selection_identity_check,
        "unapproved_retain": unapproved,
        "sequence": tuple(sequence),
        "system": system,
        "evaluator": evaluator,
        "demonstrated": (
            "ordered_count_then_sum",
            "complete_plan_preflight_refusal",
            "stale_plan_invalidation_without_replacement_execution",
            "empty_evidence_retains_nothing",
        ),
        "not_demonstrated": (
            "adaptive_replanning",
            "discovery_of_the_accommodation_map",
            "architecture_acceptance",
            "experimental_performance",
            "biological_correspondence",
            "general_capability",
        ),
    }
