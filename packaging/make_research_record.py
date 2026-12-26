"""Build the v0.2 research-record zip. Do not overwrite the v0.1 milestone zip."""

from __future__ import annotations

import hashlib
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_NAME = "Brain_Inspired_Research_Record_v0.2.zip"
FORBIDDEN_V0_1 = "Brain_Inspired_Implementation_Milestone_v0.1.zip"
SKIP_DIR_PARTS = {".venv", "__pycache__", ".pytest_cache", ".git", "raw", "staging"}
SKIP_RELATIVE = {
    "reports/host_inventory.json",
    "reports/experiment_outputs.json",
    "experiments/D04/overview_text_sample.json",
}
SKIP_PREFIXES = ("logs/",)
TEXT_SUFFIXES = {".py", ".md", ".json", ".txt", ".csv", ".toml", ".cfg", ".tla", ".jsonl", ".yml", ".yaml"}
def _leak_needles() -> tuple[bytes, ...]:
    user = "Users"
    home = "damia"
    return (
        ("C:\\" + user + "\\").encode(),
        ("C:/" + user + "/").encode(),
        ("/" + user + "/" + home).encode(),
    )
TOKEN_PATTERN = re.compile(
    rb"(ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|hf_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})"
)


def include(path: Path) -> bool:
    relative = path.relative_to(ROOT).as_posix()
    parts = set(path.relative_to(ROOT).parts)
    if parts & SKIP_DIR_PARTS:
        return False
    if relative.startswith(SKIP_PREFIXES) or relative in SKIP_RELATIVE:
        return False
    if path.suffix in {".pyc", ".part", ".sqlite", ".sqlite-journal"}:
        return False
    if "packaging/out/" in relative or relative.endswith(FORBIDDEN_V0_1):
        return False
    return path.is_file()


def _suspicious_token(payload: bytes) -> bool:
    return TOKEN_PATTERN.search(payload) is not None


def main() -> None:
    out_dir = ROOT / "packaging" / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    bundle = out_dir / ARCHIVE_NAME
    if bundle.name == FORBIDDEN_V0_1:
        raise SystemExit("refusing to overwrite the v0.1 archive")
    files = [path for path in ROOT.rglob("*") if include(path)]
    leaks = []
    payloads: list[tuple[str, bytes]] = []
    for path in sorted(files):
        payload = path.read_bytes()
        relative = path.relative_to(ROOT).as_posix()
        if any(leak in payload for leak in _leak_needles()) or _suspicious_token(payload):
            leaks.append(relative)
        else:
            payloads.append((relative, payload))
    if leaks:
        raise SystemExit("refusing to package files with local paths or token markers: " + ", ".join(leaks))
    manifest_lines = []
    with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for relative, payload in payloads:
            digest = hashlib.sha256(payload).hexdigest()
            manifest_lines.append(f"{digest}  {relative}")
            archive.writestr(relative, payload)
        manifest = "\n".join(manifest_lines) + "\n"
        archive.writestr("SHA256SUMS.txt", manifest)
    bad = zipfile.ZipFile(bundle).testzip()
    if bad:
        raise SystemExit(f"corrupt member {bad}")
    with zipfile.ZipFile(bundle) as archive:
        for info in archive.infolist():
            if info.filename == "SHA256SUMS.txt":
                continue
            member = archive.read(info)
            expected = next(line.split("  ", 1)[0] for line in manifest_lines if line.endswith("  " + info.filename))
            actual = hashlib.sha256(member).hexdigest()
            if actual != expected:
                raise SystemExit(f"checksum mismatch {info.filename}")
    digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
    (out_dir / "Brain_Inspired_Research_Record_v0.2.sha256").write_text(
        f"{digest}  {bundle.name}\n",
        encoding="utf-8",
    )
    print(f"members={len(manifest_lines)} bytes={bundle.stat().st_size} sha256={digest}")


if __name__ == "__main__":
    main()
