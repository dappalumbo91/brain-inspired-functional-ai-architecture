"""Stage the reviewed tree. This script does not commit and does not set a git identity."""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHED_REMOVALS = (
    "logs/acquisition.jsonl",
    "logs/acquisition_results.json",
    "reports/host_inventory.json",
    "reports/experiment_outputs.json",
    "experiments/D04/overview_text_sample.json",
)
REDACTED = (
    "experiments/E225/result.json",
    "experiments/E228/workbook_audit.json",
)


def _git(*args: str) -> None:
    subprocess.run(["git", *args], cwd=ROOT, check=True)


def main() -> None:
    _git("rm", "--cached", "--ignore-unmatch", *CACHED_REMOVALS)
    _git("add", "-A")
    for relative in REDACTED:
        source = ROOT / "packaging" / "public_export" / relative
        hashed = subprocess.run(["git", "hash-object", "-w", str(source)], cwd=ROOT, check=True, capture_output=True, text=True)
        sha = hashed.stdout.strip()
        _git("update-index", "--cacheinfo", f"100644,{sha},{relative}")
        _git("update-index", "--skip-worktree", relative)
    _git("config", "--local", "core.hooksPath", ".githooks")
    subprocess.run([str(ROOT / ".venv" / "Scripts" / "python.exe"), str(ROOT / "packaging" / "check_staged_export.py")], cwd=ROOT, check=True)
    print("staged the reviewed tree; no commit was created")


if __name__ == "__main__":
    main()
