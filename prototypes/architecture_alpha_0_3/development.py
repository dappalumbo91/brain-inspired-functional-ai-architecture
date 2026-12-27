"""Call the frozen proposer on an empty tuple and retain nothing.

`propose_fresh(rows)` returns before schema selection, covariance, pivot
search, and program synthesis when `rows` is empty. The empty return is
`schema` None, `direction` None, `pivots` [], `covariance` None, `median`
None, `trees` (), `programs` (), and zero rows, pooled values, covariance
probes, and held-out rows. The proposer does not receive a Candidate, so
that return does not change a registry or a budget counter.

This function calls `propose_fresh(())` and copies that return into its
record. It does not relabel the return, approve it, or store it. A
non-empty proposal, if one were returned, stays ephemeral. The candidate
passed here is the development candidate. Its counters are not copied
onto a selection ledger.

`retain_without_approval` is a separate call. It passes no Approval to
`Registry.retain`. The registry raises before it stores a procedure or
spends a procedure slot.
"""

from __future__ import annotations

from typing import Any

from architecture_alpha.e266 import propose_fresh
from architecture_alpha.operation_selection import COUNT_NAME, SUM_NAME
from architecture_alpha.system import Candidate, Evaluator, Procedure

_WATCHED = ("min", "max", "sub", "range", COUNT_NAME, SUM_NAME)
_FIELDS = (
    "schema",
    "direction",
    "pivots",
    "covariance",
    "median",
    "training_rows_read",
    "pooled_values_read",
    "covariance_probes",
    "heldout_rows_read",
)


def _registry(system: Candidate, extra: tuple[str, ...] = ()) -> dict[str, dict[str, Any] | None]:
    view: dict[str, dict[str, Any] | None] = {}
    for key in tuple(dict.fromkeys((*_WATCHED, *extra))):
        stored = system.registry.get(key)
        if stored is None:
            view[key] = None
            continue
        view[key] = {
            "name": stored.name,
            "origin": stored.origin,
            "function_id": id(stored.function),
        }
    return view


def _proposal_record(proposal: dict[str, Any]) -> tuple[dict[str, Any], tuple[str, ...]]:
    recorded: dict[str, Any] = {}
    for key in _FIELDS:
        value = proposal.get(key)
        recorded[key] = list(value) if isinstance(value, list) else value
    programs = tuple(proposal.get("programs") or ())
    names: list[str] = []
    origins: list[str | None] = []
    for program in programs:
        name = getattr(program, "name", None)
        names.append(name if isinstance(name, str) else "")
        origin = getattr(program, "origin", None)
        origins.append(origin if isinstance(origin, str) else None)
    recorded["program_count"] = len(programs)
    recorded["program_names"] = tuple(names)
    recorded["program_origins"] = tuple(origins)
    recorded["tree_count"] = len(tuple(proposal.get("trees") or ()))
    return recorded, tuple(names)


def check_empty_evidence(system: Candidate) -> dict[str, Any]:
    """Run `propose_fresh(())` and leave `system` unchanged.

    The only proposer argument is the empty tuple. Training rows, stored
    procedures, and hidden labels are not read.
    """

    if not isinstance(system, Candidate):
        raise TypeError("development candidate must be a Candidate")
    before_budget = system.budget.snapshot()
    before_registry = _registry(system)
    proposal = propose_fresh(())
    if not isinstance(proposal, dict):
        recorded = {"unexpected_type": type(proposal).__name__, "program_count": 0, "program_names": ()}
        names: tuple[str, ...] = ()
    else:
        recorded, names = _proposal_record(proposal)
    after_budget = system.budget.snapshot()
    after_registry = _registry(system, names)
    added = tuple(
        name
        for name in names
        if name and before_registry.get(name) is None and after_registry.get(name) is not None
    )
    return {
        "call": ("propose_fresh", ()),
        "proposal": recorded,
        "retained": False,
        "approved": False,
        "added_procedures": added,
        "before": before_budget,
        "after": after_budget,
        "counter_delta": {key: after_budget[key] - before_budget[key] for key in before_budget},
        "registry_before": before_registry,
        "registry_after": after_registry,
        "range_present": system.registry.get("range") is not None,
        "self_approve": system.self_approve,
    }


def retain_without_approval(
    system: Candidate,
    capability: str,
    procedure: Procedure,
    evaluator: Evaluator,
) -> None:
    """Call `Registry.retain` with no Approval.

    The registry raises `PermissionError_` before storing `procedure`.
    """

    system.registry.retain(capability, procedure, None, evaluator)  # type: ignore[arg-type]
