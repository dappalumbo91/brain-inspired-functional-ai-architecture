"""Closed procedure grammar and a finite fold class for Architecture Alpha.

G0 enumerates the operations the current constructor and registered primitives
can express. G1 is a separate finite hypothesis class. Programs are selected
by training fit, not by a capability name.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

import numpy as np

from architecture_alpha.system import Example, Procedure, primitive_inverted_range, primitive_max, primitive_min, primitive_range

Program = Callable[[tuple[float, ...]], float]
PREDICATE_NAMES = ("gt0", "lt0", "eq0", "ne0", "gt1", "lt1")
UPDATE_NAMES = ("inc", "add", "keep", "replace")
TARGET_GT0 = "fold:gt0:inc:keep"
TARGET_LT0 = "fold:lt0:inc:keep"

COUNT_GT0_AUDIT = (
    Example((1.0, -1.0), 1.0),
    Example((1.0, -1.0, 1.0), 2.0),
    Example((-2.0, -3.0), 0.0),
    Example((0.0, 0.0, 1.0), 1.0),
    Example((2.0, 2.0), 2.0),
    Example((1.0, 0.0, -1.0, 3.0), 2.0),
    Example((-1.0, 4.0, -1.0), 1.0),
    Example((5.0,), 1.0),
)


def count_greater_than_zero(values: tuple[float, ...]) -> float:
    return float(sum(value > 0.0 for value in values))


def count_less_than_zero(values: tuple[float, ...]) -> float:
    return float(sum(value < 0.0 for value in values))


def _predicate(name: str) -> Callable[[float], bool]:
    if name == "gt0":
        return lambda value: value > 0.0
    if name == "lt0":
        return lambda value: value < 0.0
    if name == "eq0":
        return lambda value: value == 0.0
    if name == "ne0":
        return lambda value: value != 0.0
    if name == "gt1":
        return lambda value: value > 1.0
    if name == "lt1":
        return lambda value: value < 1.0
    raise KeyError(name)


def _update(name: str) -> Callable[[float, float], float]:
    if name == "inc":
        return lambda accumulator, _value: accumulator + 1.0
    if name == "add":
        return lambda accumulator, value: accumulator + value
    if name == "keep":
        return lambda accumulator, _value: accumulator
    if name == "replace":
        return lambda _accumulator, value: value
    raise KeyError(name)


def _fold(predicate: str, when_true: str, when_false: str) -> Program:
    pred = _predicate(predicate)
    update_true = _update(when_true)
    update_false = _update(when_false)

    def program(values: tuple[float, ...]) -> float:
        accumulator = 0.0
        for value in values:
            step = update_true if pred(float(value)) else update_false
            accumulator = float(step(accumulator, float(value)))
        return accumulator

    return program


def extension_catalog() -> tuple[Procedure, ...]:
    programs = []
    for predicate in PREDICATE_NAMES:
        for when_true in UPDATE_NAMES:
            for when_false in UPDATE_NAMES:
                name = f"fold:{predicate}:{when_true}:{when_false}"
                programs.append(Procedure(name, _fold(predicate, when_true, when_false), "extension"))
    return tuple(programs)


def _sub(values: tuple[float, ...]) -> float:
    vector = np.asarray(values, dtype=float)
    return float(vector[0] - vector[1])


def _safe(function: Program) -> Program:
    def wrapped(values: tuple[float, ...]) -> float:
        return float(function(values))

    return wrapped


def closed_grammar() -> tuple[Procedure, ...]:
    bases: list[tuple[str, Program]] = [
        ("min", primitive_min),
        ("max", primitive_max),
        ("sub", _sub),
        ("range", primitive_range),
        ("inverted_range", primitive_inverted_range),
    ]
    programs: list[Procedure] = [Procedure(f"const:{value}", lambda _values, value=value: float(value), "grammar") for value in (-1.0, 0.0, 1.0)]
    for name, function in bases:
        programs.append(Procedure(name, _safe(function), "grammar"))
        programs.append(Procedure(f"neg:{name}", lambda values, function=function: float(-function(values)), "grammar"))
        for constant in (-1.0, 0.0, 1.0):
            programs.append(Procedure(f"add:{name}:{constant}", lambda values, function=function, constant=constant: float(function(values) + constant), "grammar"))
            programs.append(Procedure(f"sub:{name}:{constant}", lambda values, function=function, constant=constant: float(function(values) - constant), "grammar"))
            programs.append(Procedure(f"rsub:{constant}:{name}", lambda values, function=function, constant=constant: float(constant - function(values)), "grammar"))
            programs.append(Procedure(f"mul:{constant}:{name}", lambda values, function=function, constant=constant: float(constant * function(values)), "grammar"))
    for left_name, left in bases:
        for right_name, right in bases:
            programs.append(Procedure(f"sum:{left_name}:{right_name}", lambda values, left=left, right=right: float(left(values) + right(values)), "grammar"))
            programs.append(Procedure(f"diff:{left_name}:{right_name}", lambda values, left=left, right=right: float(left(values) - right(values)), "grammar"))
    return tuple(programs)


def mean_absolute_error(procedure: Procedure, rows: Sequence[Example]) -> float | None:
    if not rows:
        return None
    errors = []
    for row in rows:
        try:
            predicted = procedure.predict(row.x)
        except (ValueError, IndexError, FloatingPointError):
            return None
        if predicted is None or not np.isfinite(predicted):
            return None
        errors.append(abs(float(predicted) - float(row.y)))
    return float(sum(errors) / len(errors))


def matching_names(programs: Sequence[Procedure], rows: Sequence[Example], tolerance: float = 1e-8) -> tuple[str, ...]:
    found = []
    for procedure in programs:
        error = mean_absolute_error(procedure, rows)
        if error is not None and error <= tolerance:
            found.append(procedure.name)
    return tuple(found)


def grammar_audit(range_rows: Sequence[Example]) -> dict[str, object]:
    g0 = closed_grammar()
    g1 = extension_catalog()
    g0_matches = matching_names(g0, COUNT_GT0_AUDIT)
    constructor = (
        Procedure("max", primitive_max, "proposal"),
        Procedure("range", primitive_range, "proposal"),
        Procedure("inverted_range", primitive_inverted_range, "proposal"),
    )
    left = COUNT_GT0_AUDIT[0]
    right = COUNT_GT0_AUDIT[1]
    shared_first = left.x[0] == right.x[0] and left.y != right.y
    return {
        "task": "count_elements_strictly_greater_than_zero",
        "audit_rows": len(COUNT_GT0_AUDIT),
        "g0_program_count": len(g0),
        "g0_matches": g0_matches,
        "outside_closed_grammar": len(g0_matches) == 0,
        "closed_constructor_matches": matching_names(constructor, COUNT_GT0_AUDIT),
        "shared_first_element_with_different_counts": shared_first,
        "affine_first_element_can_represent_task": False if shared_first else True,
        "g1_program_count": len(g1),
        "g1_target": TARGET_GT0,
        "g1_contains_target": TARGET_GT0 in matching_names(g1, COUNT_GT0_AUDIT),
        "related_target": TARGET_LT0,
        "range_positive_control_matches": matching_names(g0, range_rows),
    }
