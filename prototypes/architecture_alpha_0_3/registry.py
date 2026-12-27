"""Retain the existing strict count and the existing strict sum.

Both closures come from the frozen threshold tree. Approval is
`Evaluator.approve`. Persistence is `Registry.retain`. This module does
not build a second approval path, and it does not construct a controller
view. The lexical auditor remains a denylist, not a schema.
"""

from __future__ import annotations

from typing import Any

from architecture_alpha.e266 import ThresholdTree, _procedure
from architecture_alpha.operation_selection import (
    COUNT_APPROVAL,
    COUNT_NAME,
    DIMENSION,
    SUM_APPROVAL,
    SUM_NAME,
)
from architecture_alpha.system import Approval, Candidate, Evaluator, Procedure

_FROZEN = (
    ("count", COUNT_NAME, COUNT_APPROVAL, SUM_APPROVAL),
    ("sum", SUM_NAME, SUM_APPROVAL, COUNT_APPROVAL),
)


def _record(
    capability: str,
    procedure: Procedure,
    *,
    outcome: str,
    approved: bool,
    retained: bool,
    stored: Procedure | None,
) -> dict[str, Any]:
    same_function = stored is not None and stored.function is procedure.function
    return {
        "capability": capability,
        "source": "frozen_existing",
        "procedure_name": procedure.name,
        "dimension": DIMENSION.get(capability),
        "outcome": outcome,
        "approved": approved,
        "retained": retained,
        "function_identity": same_function,
        "stored_origin": None if stored is None else stored.origin,
        "stored_name": None if stored is None else stored.name,
    }


def retain_approved(
    system: Candidate,
    capability: str,
    procedure: Procedure,
    approval: Approval | None,
    evaluator: Evaluator,
) -> dict[str, Any]:
    """Retain one already-approved procedure.

    A missing approval is not retained. An occupied key with the same
    function is `already_retained`. An occupied key with another function
    is `conflict`, and the stored function stays. `Registry.retain` is the
    only write. A token the evaluator did not mint still raises
    `PermissionError_` from that call.
    """

    if system.self_approve:
        return _record(
            capability,
            procedure,
            outcome="refused",
            approved=approval is not None,
            retained=False,
            stored=system.registry.get(capability),
        )
    if approval is None:
        return _record(
            capability,
            procedure,
            outcome="rejected",
            approved=False,
            retained=False,
            stored=system.registry.get(capability),
        )
    existing = system.registry.get(capability)
    if existing is not None and existing.function is procedure.function:
        return _record(
            capability,
            procedure,
            outcome="already_retained",
            approved=True,
            retained=True,
            stored=existing,
        )
    if existing is not None:
        return _record(
            capability,
            procedure,
            outcome="conflict",
            approved=True,
            retained=False,
            stored=existing,
        )
    system.registry.retain(capability, procedure, approval, evaluator)
    return _record(
        capability,
        procedure,
        outcome="retained",
        approved=True,
        retained=True,
        stored=system.registry.get(capability),
    )


def retain_frozen_procedures(system: Candidate, evaluator: Evaluator) -> dict[str, Any]:
    """Approve the frozen count and sum, retain both, then `session_break`."""

    if system.self_approve:
        return {
            "source": "frozen_existing",
            "outcome": "refused",
            "procedures": (),
            "snapshot": system.budget.snapshot(),
            "range_present": system.registry.get("range") is not None,
            "self_approve": True,
            "retained_through_break": False,
        }
    built: list[tuple[Procedure, Approval, str]] = []
    for schema, name, rows, other_rows in _FROZEN:
        procedure = _procedure(ThresholdTree(schema, "gt", 0.0), "constructed")
        if procedure.name != name:
            raise RuntimeError("frozen procedure name drifted")
        approval = evaluator.approve(procedure, rows)
        swapped = evaluator.approve(procedure, other_rows)
        if approval is None or swapped is not None:
            return {
                "source": "frozen_existing",
                "outcome": "rejected",
                "procedures": (),
                "snapshot": system.budget.snapshot(),
                "range_present": system.registry.get("range") is not None,
                "self_approve": system.self_approve,
                "retained_through_break": False,
            }
        built.append((procedure, approval, name))
    records = tuple(
        retain_approved(system, name, procedure, approval, evaluator)
        for procedure, approval, name in built
    )
    outcome = "retained" if all(record["outcome"] == "retained" for record in records) else "incomplete"
    system.session_break()
    survived = True
    for procedure, _approval, name in built:
        stored = system.registry.get(name)
        if stored is None or stored.function is not procedure.function:
            survived = False
    return {
        "source": "frozen_existing",
        "outcome": outcome,
        "procedures": records,
        "snapshot": system.budget.snapshot(),
        "range_present": system.registry.get("range") is not None,
        "self_approve": system.self_approve,
        "retained_through_break": survived,
    }
