"""Build the v0.3 research-record zip. Do not overwrite v0.1 or v0.2."""

from __future__ import annotations

import hashlib
import re
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_NAME = "Brain_Inspired_Research_Record_v0.3.zip"
FORBIDDEN = {
    "Brain_Inspired_Implementation_Milestone_v0.1.zip",
    "Brain_Inspired_Research_Record_v0.2.zip",
}
V0_2_SHA = "066eb51b5d10aacd8101f78f51447944232a063c0d739ebebbcfa53dc7ea717a"
V0_1_SHA = "ff24c6cc0e7d84760e83dfb967060f2dd837bbd82536b5c81a8ab6b25fdf9934"
SKIP_DIR_PARTS = {".venv", "__pycache__", ".pytest_cache", ".git", "raw", "staging"}
SKIP_RELATIVE = {
    "reports/host_inventory.json",
    "reports/experiment_outputs.json",
    "experiments/D04/overview_text_sample.json",
}
SKIP_PREFIXES = ("logs/",)
TOKEN_PATTERN = re.compile(
    rb"(ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|hf_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})"
)


def _leak_needles() -> tuple[bytes, ...]:
    user = "Users"
    home = "damia"
    return (
        ("C:\\" + user + "\\").encode(),
        ("C:/" + user + "/").encode(),
        ("/" + user + "/" + home).encode(),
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
    if "packaging/out/" in relative or path.name in FORBIDDEN:
        return False
    return path.is_file()


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _require_closed_archives() -> None:
    expected = {
        ROOT / "packaging" / "out" / "Brain_Inspired_Research_Record_v0.2.zip": V0_2_SHA,
        ROOT.parent / "Brain_Inspired_Research_Record_v0.2.zip": V0_2_SHA,
        ROOT / "packaging" / "out" / "Brain_Inspired_Implementation_Milestone_v0.1.zip": V0_1_SHA,
        ROOT.parent / "Brain_Inspired_Implementation_Milestone_v0.1.zip": V0_1_SHA,
    }
    for path, digest in expected.items():
        if not path.exists():
            raise SystemExit(f"missing closed archive {path.name}")
        actual = _sha(path)
        if actual != digest:
            raise SystemExit(f"closed archive changed {path.name}")


def main() -> None:
    if ARCHIVE_NAME in FORBIDDEN:
        raise SystemExit("refusing to overwrite a closed archive")
    _require_closed_archives()
    out_dir = ROOT / "packaging" / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    bundle = out_dir / ARCHIVE_NAME
    files = [path for path in ROOT.rglob("*") if include(path)]
    leaks = []
    payloads: list[tuple[str, bytes]] = []
    for path in sorted(files):
        payload = path.read_bytes()
        relative = path.relative_to(ROOT).as_posix()
        if any(needle in payload for needle in _leak_needles()) or TOKEN_PATTERN.search(payload):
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
        archive.writestr("SHA256SUMS.txt", "\n".join(manifest_lines) + "\n")
    with zipfile.ZipFile(bundle) as archive:
        bad = archive.testzip()
        if bad:
            raise SystemExit(f"corrupt member {bad}")
        for info in archive.infolist():
            if info.filename == "SHA256SUMS.txt":
                continue
            actual = hashlib.sha256(archive.read(info)).hexdigest()
            expected = next(line.split("  ", 1)[0] for line in manifest_lines if line.endswith("  " + info.filename))
            if actual != expected:
                raise SystemExit(f"checksum mismatch {info.filename}")
    digest = _sha(bundle)
    (out_dir / "Brain_Inspired_Research_Record_v0.3.sha256").write_text(
        f"{digest}  {bundle.name}\n",
        encoding="utf-8",
    )
    sibling = ROOT.parent / bundle.name
    shutil.copyfile(bundle, sibling)
    (ROOT.parent / "Brain_Inspired_Research_Record_v0.3.sha256").write_text(
        f"{digest}  {bundle.name}\n",
        encoding="utf-8",
    )
    _require_closed_archives()
    if _sha(sibling) != digest:
        raise SystemExit("sibling copy does not match the build")
    print(f"members={len(manifest_lines)} bytes={bundle.stat().st_size} sha256={digest}")


if __name__ == "__main__":
    main()
