"""Reject controller views that carry scorer fields or procedure identifiers.

The approved specification keeps `request`, `nonauthoritative_text`, and the
scorer record off the controller view. A field whose normalized spelling is
one of those names is rejected. Ordinary prose is not a field name, so a
sentence that contains the word "request" or "scorer" is allowed.

Field names and values are different checks. A field name is judged by
`normalize_field_name`. A value is judged only when it is, or contains, one
of the two stored procedure identifiers. A string such as "expected_output"
is forbidden as a key and allowed as a value.

Dictionaries, lists, and tuples are walked. A tuple is not the required
shape of `objects` or `balances`. If one is supplied, its contents are
inspected so a nested key cannot hide. The view object is not modified.

This function validates the object it is given. It does not prove that
scorer information is absent from an external variable, shared state,
another argument, or any other side channel. It is a lexical denylist.
`ExpectedOperation` stays allowed because it is not an approved spelling
of a forbidden key. A later controller must build its view from an
explicit allowed schema. It must not forward an arbitrary dictionary and
assume these checks have caught every answer-bearing field.
"""

from __future__ import annotations

from typing import Any

from architecture_alpha.operation_selection import COUNT_NAME, FORBIDDEN_KEYS, SUM_NAME


class ControllerViewError(ValueError):
    """Raised by audit_controller_view. Not a task decision."""

    def __init__(self, hits: tuple[tuple[str, str, str], ...]) -> None:
        self.hits = hits
        detail = "; ".join(f"{path}={text!r} ({kind})" for path, text, kind in hits)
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
PROCEDURE_NAMES = (COUNT_NAME, SUM_NAME)


def normalize_field_name(name: str) -> str:
    """Collapse case, camelCase boundaries, underscores, hyphens, and spaces.

    The result is a lowercase alphanumeric spelling of that field name.
    It is not a reading of prose and it does not add synonyms.
    """

    pieces: list[str] = []
    current: list[str] = []
    for character in name:
        if character.isupper() and current and (current[-1].islower() or current[-1].isdigit()):
            pieces.append("".join(current))
            current = [character]
        elif character.isalnum():
            current.append(character)
        elif current:
            pieces.append("".join(current))
            current = []
    if current:
        pieces.append("".join(current))
    return "".join(piece.lower() for piece in pieces)


_FIELD_SPELLINGS = {normalize_field_name(name): name for name in VIEW_FORBIDDEN}
if len(_FIELD_SPELLINGS) != len(VIEW_FORBIDDEN):
    raise RuntimeError("forbidden field spellings are not unique")


def _value_identifiers(text: str) -> tuple[str, ...]:
    """Procedure identifiers present in one value, in left-to-right order."""

    folded = text.casefold()
    found: list[tuple[int, str]] = []
    for name in PROCEDURE_NAMES:
        start = folded.find(name.casefold())
        if start >= 0:
            found.append((start, name))
        elif normalize_field_name(text) == normalize_field_name(name):
            found.append((len(text) + 1, name))
    found.sort()
    ordered: list[str] = []
    for _start, name in found:
        if name not in ordered:
            ordered.append(name)
    return tuple(ordered)


def _walk(value: Any, path: str, found: list[tuple[str, str, str]]) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            key_text = str(key)
            key_path = key_text if path == "" else f"{path}.{key_text}"
            if normalize_field_name(key_text) in _FIELD_SPELLINGS:
                found.append((key_path, key_text, "field"))
            if isinstance(item, str):
                for name in _value_identifiers(item):
                    found.append((key_path, name, "value"))
            _walk(item, key_path, found)
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            item_path = f"{path}[{index}]"
            if isinstance(item, str):
                for name in _value_identifiers(item):
                    found.append((item_path, name, "value"))
            _walk(item, item_path, found)


def audit_controller_view(view: dict[str, Any]) -> None:
    """Raise ControllerViewError when the supplied object fails the two checks.

    Does not modify view. Hits stay in walk order. One raise lists every hit.
    The exception is not an abstention and not a refusal.
    """

    found: list[tuple[str, str, str]] = []
    _walk(view, "", found)
    if found:
        raise ControllerViewError(tuple(found))
