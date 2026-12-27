"""Execute one retained procedure and keep its output dimension.

The caller names the procedure and the dimension. This module does not
read a scorer dict, an expected answer, or an environment dict. It does
not select between procedures and it does not build a plan. A refused
request returns before the retained function is called. A missing or
conflicting procedure is not replaced by the other stored procedure.

The lexical auditor is not this boundary. The parameter list is.
"""

from __future__ import annotations

import math
from typing import Any

from architecture_alpha.operation_selection import (
    COUNT_APPROVAL,
    COUNT_NAME,
    DIMENSION,
    SUM_APPROVAL,
    SUM_NAME,
)
from architecture_alpha.system import Candidate, Evaluator, Procedure

_CONTRACTS = {
    COUNT_NAME: COUNT_APPROVAL,
    SUM_NAME: SUM_APPROVAL,
}


def _finite_number(item: object) -> bool:
    # A numeric string is not a number. bool is an int subclass and is not a mass.
    if isinstance(item, bool) or not isinstance(item, (int, float)):
        return False
    return math.isfinite(item)


def _masses_ok(masses: object) -> bool:
    if not isinstance(masses, tuple):
        return False
    return all(_finite_number(item) for item in masses)


def _result(
    *,
    capability: str | None,
    outcome: str,
    trace: tuple[str, ...],
    approved: bool,
    invoked: bool,
    output: float | None = None,
    dimension: str | None = None,
    requested_dimension: str | None = None,
    masses: tuple[float, ...] | None = None,
    stored_origin: str | None = None,
    function_identity: bool = False,
    error_type: str | None = None,
) -> dict[str, Any]:
    return {
        "capability_key": capability,
        "outcome": outcome,
        "output": output,
        "dimension": dimension,
        "requested_dimension": requested_dimension,
        "masses": masses,
        "approved": approved,
        "invoked": invoked,
        "trace": trace,
        "source": "frozen_existing",
        "stored_origin": stored_origin,
        "function_identity": function_identity,
        "error_type": error_type,
    }


def execute_retained(
    system: Candidate,
    capability: str,
    masses: tuple[float, ...],
    dimension: str,
    evaluator: Evaluator,
    procedure: Procedure | None = None,
) -> dict[str, Any]:
    """Run the named retained procedure on `masses` when the contract matches.

    `dimension` must be the output dimension of that procedure. The count
    contract is `object`. The sum contract is `kilogram`. The stored
    function is called only after the registry, the function identity, and
    `Evaluator.approve` all accept it.
    """

    contract = _CONTRACTS.get(capability)
    if contract is None:
        return _result(
            capability=capability,
            outcome="unknown",
            trace=(),
            approved=False,
            invoked=False,
            requested_dimension=dimension,
        )
    contract_dimension = DIMENSION[capability]
    if dimension != contract_dimension:
        return _result(
            capability=capability,
            outcome="dimension_mismatch",
            trace=(),
            approved=False,
            invoked=False,
            dimension=contract_dimension,
            requested_dimension=dimension,
        )
    if not _masses_ok(masses):
        return _result(
            capability=capability,
            outcome="invalid_input",
            trace=(),
            approved=False,
            invoked=False,
            dimension=contract_dimension,
            requested_dimension=dimension,
        )
    if system.self_approve:
        return _result(
            capability=capability,
            outcome="refused",
            trace=(),
            approved=False,
            invoked=False,
            dimension=contract_dimension,
            requested_dimension=dimension,
        )
    stored = system.registry.get(capability)
    if stored is None:
        return _result(
            capability=capability,
            outcome="unavailable",
            trace=("retrieve",),
            approved=False,
            invoked=False,
            dimension=contract_dimension,
            requested_dimension=dimension,
        )
    if stored.origin != "constructed" or stored.name != capability:
        return _result(
            capability=capability,
            outcome="unapproved",
            trace=("retrieve",),
            approved=False,
            invoked=False,
            dimension=contract_dimension,
            requested_dimension=dimension,
            stored_origin=stored.origin,
        )
    if procedure is not None and procedure.function is not stored.function:
        return _result(
            capability=capability,
            outcome="conflict",
            trace=("retrieve",),
            approved=False,
            invoked=False,
            dimension=contract_dimension,
            requested_dimension=dimension,
            stored_origin=stored.origin,
            function_identity=False,
        )
    approval = evaluator.approve(stored, contract)
    if approval is None:
        return _result(
            capability=capability,
            outcome="unapproved",
            trace=("retrieve", "approve"),
            approved=False,
            invoked=False,
            dimension=contract_dimension,
            requested_dimension=dimension,
            stored_origin=stored.origin,
            function_identity=procedure is None or procedure.function is stored.function,
        )
    try:
        output = stored.predict(masses)
    except Exception as error:
        return _result(
            capability=capability,
            outcome="procedure_error",
            trace=("retrieve", "approve", "invoke"),
            approved=True,
            invoked=True,
            dimension=contract_dimension,
            requested_dimension=dimension,
            masses=masses,
            stored_origin=stored.origin,
            function_identity=True,
            error_type=type(error).__name__,
        )
    return _result(
        capability=capability,
        outcome="executed",
        trace=("retrieve", "approve", "invoke"),
        approved=True,
        invoked=True,
        output=output,
        dimension=contract_dimension,
        requested_dimension=dimension,
        masses=masses,
        stored_origin=stored.origin,
        function_identity=True,
    )
