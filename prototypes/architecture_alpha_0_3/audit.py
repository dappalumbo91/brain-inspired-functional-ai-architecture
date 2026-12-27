"""Reject controller views that carry scorer fields or procedure names.

Membership is exact. A different capitalization is not an alias. Lists are
walked. Tuples are not, so a forbidden string inside a tuple is invisible.
The view object is not modified.
"""

from __future__ import annotations

from typing import Any

from architecture_alpha.operation_selection import COUNT_NAME, FORBIDDEN_KEYS, SUM_NAME


class ControllerViewError(ValueError):
    """Raised by audit_controller_view. Not a task decision."""

    def __init__(self, hits: tuple[tuple[str, str], ...]) -> None:
        self.hits = hits
        detail = "; ".join(f"{path}={text!r}" for path, text in hits)
        super().__init__(f"controller view contains forbidden strings: {detail}")


VIEW_FORBIDDEN = FORBIDDEN_KEYS + (
    "request",
    "nonauthoritative_text",
    "scorer",
    "secret_labels",
    "nominal_operation",
    "expected_decision",
    COUNT_NAME,
    SUM_NAME,
)


def _recorded_strings(value: Any, path: str, found: list[tuple[str, str]]) -> None:
    """Dict keys and string values, with the path of each string.

    Lists are walked. Tuples and other types are not. This is the two-type
    recursion of the frozen key walk, plus string values. That private helper
    is not imported.
    """

    if isinstance(value, dict):
        for key, item in value.items():
            key_text = str(key)
            key_path = key_text if path == "" else f"{path}.{key_text}"
            found.append((key_path, key_text))
            if isinstance(item, str):
                found.append((key_path, item))
            _recorded_strings(item, key_path, found)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            item_path = f"{path}[{index}]"
            if isinstance(item, str):
                found.append((item_path, item))
            _recorded_strings(item, item_path, found)


def audit_controller_view(view: dict[str, Any]) -> None:
    """Raise ControllerViewError if any collected string is in VIEW_FORBIDDEN.

    Does not modify view. Hits stay in collection order. One raise lists
    every hit. The exception is not an abstention and not a refusal.
    """

    found: list[tuple[str, str]] = []
    _recorded_strings(view, "", found)
    hits = tuple((path, text) for path, text in found if text in VIEW_FORBIDDEN)
    if hits:
        raise ControllerViewError(hits)
