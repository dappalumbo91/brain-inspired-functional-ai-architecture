"""Validate records against the copied draft JSON Schemas."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

SCHEMA_DIR = Path(__file__).resolve().parent / "schemas"


def schema_dir() -> Path:
    return SCHEMA_DIR


@lru_cache(maxsize=1)
def registry() -> Registry:
    reg: Registry = Registry()
    for path in sorted(SCHEMA_DIR.glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        resource = Resource.from_contents(document, default_specification=DRAFT202012)
        reg = reg.with_resource(document.get("$id", path.name), resource)
        reg = reg.with_resource(path.name, resource)
        reg = reg.with_resource(
            f"https://example.invalid/brain-inspired/schemas/{path.name}",
            resource,
        )
    return reg


def validator(name: str) -> Draft202012Validator:
    document = json.loads((SCHEMA_DIR / name).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(document)
    return Draft202012Validator(
        document,
        registry=registry(),
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )


def validate(name: str, instance: dict) -> list[str]:
    errors: list[str] = []
    try:
        validator(name).validate(instance)
    except ValidationError as exc:
        errors.append(exc.message)
    return errors
