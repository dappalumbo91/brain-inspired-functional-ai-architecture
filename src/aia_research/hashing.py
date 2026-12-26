"""File digests. A local hash checks the bytes we stored. It does not prove publisher authenticity."""

from __future__ import annotations

import hashlib
from pathlib import Path


def _digest(path: Path, algo: str) -> str:
    h = hashlib.new(algo)
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_file(path: Path) -> str:
    return _digest(path, "sha256")


def md5_file(path: Path) -> str:
    return _digest(path, "md5")


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()
