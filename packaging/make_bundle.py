"""Build a transfer zip without the virtualenv, caches, or raw third-party bytes."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".venv", "__pycache__", ".pytest_cache", "raw", "staging", ".git"}
SKIP_SUFFIXES = {".part", ".pyc"}


def include(path: Path) -> bool:
    parts = set(path.relative_to(ROOT).parts)
    if parts & SKIP_DIRS:
        return False
    if path.suffix in SKIP_SUFFIXES:
        return False
    if path.name.endswith(".sqlite-journal") or path.name.endswith(".sqlite-wal") or path.name.endswith(".sqlite-shm"):
        return False
    return path.is_file()


def main() -> None:
    out_dir = ROOT / "packaging" / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    bundle = out_dir / "Brain_Inspired_Implementation_Milestone_v0.1.zip"
    files = [path for path in ROOT.rglob("*") if include(path) and "packaging/out" not in path.as_posix() and "packaging\\out" not in str(path)]
    manifest_lines = []
    with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(files):
            rel = path.relative_to(ROOT).as_posix()
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            manifest_lines.append(f"{digest}  {rel}")
            archive.write(path, rel)
        manifest = "\n".join(manifest_lines) + "\n"
        archive.writestr("SHA256SUMS.txt", manifest)
    bad = zipfile.ZipFile(bundle).testzip()
    if bad:
        raise SystemExit(f"corrupt member {bad}")
    digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
    (out_dir / "BUNDLE_SHA256.txt").write_text(f"{digest}  {bundle.name}\n", encoding="utf-8")
    print(f"{digest}  {bundle}  bytes={bundle.stat().st_size}")


if __name__ == "__main__":
    main()
