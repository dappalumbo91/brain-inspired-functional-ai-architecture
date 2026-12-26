"""Reject a staged tree that would publish local paths, tokens, or the unredacted experiment bytes."""

from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REDACTED = {
    "experiments/E225/result.json": "39f1f683ed20d32630bbd9b21c09a0f87f92020b1a9b2f193cba40e5f8fc4b23",
    "experiments/E228/workbook_audit.json": "907c9d5347cffa8000a7a95a402789565e5a443aa24d47e52d25fe9f0ced0b75",
}
TOKEN_PATTERN = re.compile(
    rb"(ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|hf_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})"
)


def _needles() -> tuple[bytes, ...]:
    user = "Users"
    home = "damia"
    return (
        ("C:\\" + user + "\\").encode(),
        ("C:/" + user + "/").encode(),
        ("/" + user + "/" + home).encode(),
        ("C:\\\\" + user + "\\\\").encode(),
    )


def _git(*args: str) -> str:
    completed = subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True)
    return completed.stdout.decode("utf-8")


def staged_blobs() -> list[tuple[str, str]]:
    rows = []
    for line in _git("ls-files", "-s").splitlines():
        _mode, sha, _stage, path = line.split(maxsplit=3)
        rows.append((path.replace("\\", "/"), sha))
    return rows


def main() -> None:
    needles = _needles()
    failures = []
    seen = {path: False for path in REDACTED}
    for path, sha in staged_blobs():
        payload = subprocess.run(["git", "cat-file", "blob", sha], cwd=ROOT, check=True, capture_output=True).stdout
        if any(needle in payload for needle in needles) or TOKEN_PATTERN.search(payload):
            failures.append(path)
        if path in REDACTED:
            seen[path] = True
            digest = hashlib.sha256(payload).hexdigest()
            if digest != REDACTED[path]:
                failures.append(path + " (not the redacted bytes)")
    missing = [path for path, present in seen.items() if not present]
    if missing or failures:
        raise SystemExit("public export check failed: " + ", ".join(missing + failures))
    print(f"staged_files={len(staged_blobs())} redacted_members=2")


if __name__ == "__main__":
    main()
