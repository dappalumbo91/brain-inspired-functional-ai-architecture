"""Local registry of research finds.

Recording a find does not download it, upload project data, or authorize an
experiment. Callers that acquire a file still go through the existing
acquisition checks. This module does not call GitHub, Hugging Face, or Kaggle.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

REQUIRED_FIELDS = (
    "id",
    "discovered",
    "architectural_problem",
    "kind",
    "usability",
    "cost_to_test",
    "alternatives",
    "decisive_experiment",
    "source_url",
    "version_or_revision",
    "license",
    "downloaded",
)

KINDS = frozenset({"implementation", "dataset", "model", "research_result", "tool"})
_TOKEN = re.compile(r"(ghp_[A-Za-z0-9]+|github_pat_[A-Za-z0-9_]+|hf_[A-Za-z0-9]+|AKIA[0-9A-Z]{16})")
_SECRET_ASSIGNMENT = re.compile(r"(?i)(token|password|secret|api[_-]?key)\s*[:=]\s*\S+")

SEED_ENTRIES: tuple[dict[str, Any], ...] = (
    {
        "id": "RD-001",
        "discovered": (
            "Honeybee swarms decide nest sites by scout exploration, waggle dances that encode "
            "direction, distance, and site quality, recruitment, dance decay across visits, "
            "targeted stop signals, and a quorum at the site before piping and liftoff."
        ),
        "architectural_problem": "Evidence dependency and collective commitment under competing options.",
        "kind": "research_result",
        "usability": "citable_primary_literature",
        "cost_to_test": (
            "A new simulation of recruitment, cross-inhibition, dance decay, and quorum, "
            "compared with the published patterns. Not started. No dataset download in this record."
        ),
        "alternatives": (
            "E232 source-id corroboration and majority voting, already scored and not accepted. "
            "Passino and Seeley 2006 is a named modeling paper and has not been inspected or selected."
        ),
        "decisive_experiment": (
            "A preregistered naturalistic run whose recruitment, stop-signal targeting, dance decay, "
            "and quorum timing can be set beside the published observations, on seeds other than the E232 stream."
        ),
        "source_url": "https://doi.org/10.1126/science.1210361",
        "version_or_revision": "Science 335(6064):108-111 (2012); PMID 22157081",
        "license": "Publisher copyright. Cite the paper. The PDF was not downloaded and is not redistributed.",
        "downloaded": False,
        "bytes": None,
        "sha256": None,
        "related_sources": [
            "https://doi.org/10.1126/science.1216563",
            "https://doi.org/10.1007/s00265-003-0598-z",
            "https://doi.org/10.1007/s00265-004-0814-5",
            "https://pubmed.ncbi.nlm.nih.gov/19011208/",
        ],
        "constraint_notes": "The Zenodo audience workbook is not a nest-site stop-signal dataset. Dryad nest-site bytes were not acquired.",
    },
    {
        "id": "RD-002",
        "discovered": (
            "Eigenmannia virescens regulates fore-aft active-sensing movements when a refuge's "
            "reafferent gain changes, holding sensory-slip magnitude roughly steady. One controller "
            "is tied to that sensing feedback and another holds position in the refuge."
        ),
        "architectural_problem": "Action-conditioned observation and the split between state, uncertainty, and observation reliability.",
        "kind": "research_result",
        "usability": "citable_primary_literature",
        "cost_to_test": (
            "A new active-sensing model with separate sensing and task movements and an observation "
            "that depends on the physical sensor-target geometry. Not started. Fish recordings were not downloaded."
        ),
        "alternatives": (
            "The scored E227 feedback and value-of-information controllers, and the E233 random-walk Kalman baseline. "
            "None of those is replaced by this record."
        ),
        "decisive_experiment": (
            "A matched comparison in which sensing movement, task movement, and the observation noise model "
            "can be turned on one at a time, with calibration reported separately from tracking error."
        ),
        "source_url": "https://doi.org/10.1016/j.cub.2018.11.002",
        "version_or_revision": "Current Biology 28(24):4029-4036.e4 (2018); PMID 30503617",
        "license": "Publisher copyright. Cite the paper. The PDF was not downloaded and is not redistributed.",
        "downloaded": False,
        "bytes": None,
        "sha256": None,
        "related_sources": [],
        "constraint_notes": "D24 remains deferred. CC BY-NC was not treated as permission to skip the acquisition budget.",
    },
    {
        "id": "RD-003",
        "discovered": (
            "Gnathonemus petersii, while learning an object-detection task, changes motor patterns "
            "in a way that increases electrosensory information and extends the behavioral detection range "
            "beyond static neuronal thresholds."
        ),
        "architectural_problem": "Self-influence awareness: actions taken while learning change the evidence that arrives later.",
        "kind": "research_result",
        "usability": "citable_primary_literature",
        "cost_to_test": (
            "A learning task in which the sensing policy can change the observation geometry, with retention "
            "measured after the policy is learned. Not started."
        ),
        "alternatives": "The E233 Kalman baseline keeps a fixed observation equation. It is the mismatch detector, not this species' controller.",
        "decisive_experiment": (
            "Show that a policy which changes its own sensing geometry can be identified as action-conditioned "
            "in the record, and that an otherwise matched policy with an independent sensor is scored separately."
        ),
        "source_url": "https://doi.org/10.1523/JNEUROSCI.1024-19.2019",
        "version_or_revision": "J. Neurosci. 40(5):1097-1109 (29 January 2020); PMID 31818975",
        "license": "Publisher copyright. Cite the paper. The PDF was not downloaded and is not redistributed.",
        "downloaded": False,
        "bytes": None,
        "sha256": None,
        "related_sources": ["https://pubmed.ncbi.nlm.nih.gov/31818975/"],
        "constraint_notes": "Five fish in the reported task. This is a different species and apparatus from the E227 synthetic line.",
    },
)


def scrub_text(value: str) -> str:
    cleaned = _TOKEN.sub("[redacted]", value)
    cleaned = _SECRET_ASSIGNMENT.sub(lambda match: match.group(1) + "=[redacted]", cleaned)
    return cleaned


def scrub(value: Any) -> Any:
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            key_text = scrub_text(str(key))
            if re.search(r"(?i)token|password|secret|api[_-]?key|credential", key_text):
                cleaned[key_text] = "[redacted]"
            else:
                cleaned[key_text] = scrub(item)
        return cleaned
    if isinstance(value, list):
        return [scrub(item) for item in value]
    if isinstance(value, str):
        return scrub_text(value)
    return value


def validate_entry(entry: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    for field in REQUIRED_FIELDS:
        if field not in entry:
            issues.append(f"missing {field}")
    kind = entry.get("kind")
    if kind not in KINDS:
        issues.append(f"kind {kind!r} is outside {sorted(KINDS)}")
    if entry.get("downloaded") is True:
        if not entry.get("license"):
            issues.append("a download requires a license")
        if entry.get("bytes") is None or entry.get("sha256") in (None, ""):
            issues.append("a download requires bytes and sha256")
        if not entry.get("resource_justification"):
            issues.append("a download requires resource_justification")
    blob = json.dumps(entry, default=str)
    if _TOKEN.search(blob):
        issues.append("entry contains a token-shaped string")
    if any(key in entry for key in ("upload", "credentials", "token")):
        issues.append("entry carries an upload or credential field")
    return issues


def registry_path(root: Path) -> Path:
    return Path(root) / "reports" / "discovery_registry.json"


def load_registry(root: Path) -> list[dict[str, Any]]:
    path = registry_path(root)
    if not path.exists():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    entries = payload.get("entries", [])
    if not isinstance(entries, list):
        raise RuntimeError("discovery registry entries must be a list")
    return entries


def _write(root: Path, entries: list[dict[str, Any]]) -> None:
    path = registry_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    body = {
        "record_type": "research_capability_discovery_registry",
        "network_default": "off",
        "uploads": "forbidden",
        "entries": entries,
    }
    path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")


def add_entry(root: Path, entry: dict[str, Any]) -> dict[str, Any]:
    cleaned = scrub(entry)
    issues = validate_entry(cleaned)
    if issues:
        raise ValueError("; ".join(issues))
    entries = load_registry(root)
    if any(row["id"] == cleaned["id"] for row in entries):
        raise ValueError(f"registry id {cleaned['id']} already exists")
    entries.append(cleaned)
    _write(root, entries)
    return cleaned


def ensure_seed(root: Path) -> list[str]:
    entries = load_registry(root)
    known = {row["id"] for row in entries}
    added: list[str] = []
    for entry in SEED_ENTRIES:
        issues = validate_entry(entry)
        if issues:
            raise RuntimeError(f"{entry['id']}: {issues}")
        if entry["id"] in known:
            continue
        entries.append(entry)
        added.append(entry["id"])
    _write(root, entries)
    return added


def acquisition_allowed(entry: dict[str, Any]) -> tuple[bool, str]:
    """A registry row never grants a download by itself."""
    if entry.get("downloaded") is True:
        return False, "already recorded as downloaded"
    if not entry.get("license"):
        return False, "license has not been recorded"
    if not entry.get("resource_justification"):
        return False, "no resource justification is recorded"
    return False, "this registry does not authorize downloads or uploads"
