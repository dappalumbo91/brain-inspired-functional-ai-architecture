"""Bounded, resumable dataset acquisition."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import requests

from aia_research.hashing import md5_file, sha256_file
from aia_research.logutil import append_jsonl, utc_now

CHUNK = 256 * 1024


class AcquisitionError(RuntimeError):
    pass


def _free_bytes(path: Path) -> int:
    usage = shutil.disk_usage(path.anchor or path)
    return int(usage.free)


def _safe_name(name: str) -> str:
    cleaned = Path(name).name
    if not cleaned or cleaned in {".", ".."} or "/" in name or "\\" in name:
        raise AcquisitionError(f"unsafe filename {name!r}")
    return cleaned


def download_file(
    url: str,
    dest: Path,
    *,
    timeout_s: float,
    max_bytes: int,
    resume: bool = True,
    log_path: Path | None = None,
) -> dict[str, Any]:
    """Stream a URL to dest. A partial file is kept beside dest with a .part suffix."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    existing = part.stat().st_size if part.exists() else 0
    headers = {"User-Agent": "aia-research/0.1 (local research acquisition)"}
    if resume and existing:
        headers["Range"] = f"bytes={existing}-"
    if _free_bytes(dest.parent) < max_bytes + 2 * 1024**3:
        raise AcquisitionError("refusing download: free disk space is below the safety margin")

    with requests.get(url, stream=True, timeout=timeout_s, headers=headers, allow_redirects=True) as response:
        if response.status_code == 416 and part.exists():
            existing_ok = True
        else:
            existing_ok = False
            response.raise_for_status()
        status = response.status_code
        if not existing_ok:
            if status == 200:
                existing = 0
                mode = "wb"
            elif status == 206:
                mode = "ab"
            else:
                raise AcquisitionError(f"unexpected HTTP status {status}")
            content_length = response.headers.get("Content-Length")
            projected = existing + int(content_length) if content_length and content_length.isdigit() else None
            if projected is not None and projected > max_bytes:
                raise AcquisitionError(f"content length {projected} exceeds max_bytes {max_bytes}")
            written = existing
            with part.open(mode) as handle:
                for chunk in response.iter_content(CHUNK):
                    if not chunk:
                        continue
                    written += len(chunk)
                    if written > max_bytes:
                        handle.close()
                        raise AcquisitionError(f"download exceeded max_bytes {max_bytes}")
                    handle.write(chunk)
        final_url = response.url

    if not part.exists():
        raise AcquisitionError("download produced no file")
    part.replace(dest)
    record = {
        "path": str(dest),
        "bytes": dest.stat().st_size,
        "sha256": sha256_file(dest),
        "md5": md5_file(dest),
        "url": public_url(url),
        "final_url": public_url(final_url),
        "retrieved_at": utc_now(),
        "resumed_from": existing,
    }
    if log_path:
        append_jsonl(log_path, {"event": "downloaded", **record})
    return record


def acquire_sources(
    sources: list[dict[str, Any]],
    *,
    raw_root: Path,
    safety: dict[str, Any],
    log_path: Path,
    only: set[str] | None = None,
) -> list[dict[str, Any]]:
    budget = int(safety["max_download_bytes"])
    spent = 0
    results: list[dict[str, Any]] = []
    for source in sources:
        sid = source["manifest_id"]
        if only and sid not in only:
            continue
        filename = _safe_name(source["filename"])
        dest = raw_root / sid / filename
        expected = source.get("expected_bytes")
        max_bytes = int(source.get("max_bytes") or expected or safety.get("default_file_max_bytes") or budget)
        record: dict[str, Any] = {
            "manifest_id": sid,
            "filename": filename,
            "license": source.get("license"),
            "doi": source.get("doi"),
            "version": source.get("version"),
            "status": "started",
            "redistribution": "excluded_from_package",
        }
        try:
            if dest.exists():
                digest = sha256_file(dest)
                publisher = (source.get("publisher_sha256") or "").lower()
                if publisher and digest != publisher:
                    record["status"] = "checksum_mismatch"
                    record["sha256"] = digest
                    record["error"] = "existing file does not match publisher sha256"
                else:
                    record.update(
                        {
                            "status": "already_present",
                            "path": str(dest),
                            "bytes": dest.stat().st_size,
                            "sha256": digest,
                            "md5": md5_file(dest),
                        }
                    )
            else:
                if spent + int(expected or max_bytes) > budget:
                    raise AcquisitionError("acquisition budget exhausted")
                downloaded = download_file(
                    source["url"],
                    dest,
                    timeout_s=float(safety.get("download_timeout_s", 600)),
                    max_bytes=min(max_bytes, budget - spent),
                    log_path=log_path,
                )
                record.update(downloaded)
                publisher = (source.get("publisher_sha256") or "").lower()
                publisher_md5 = (source.get("publisher_md5") or "").lower()
                record["publisher_sha256_match"] = (digest_match(publisher, downloaded["sha256"]) if publisher else None)
                record["publisher_md5_match"] = (digest_match(publisher_md5, downloaded["md5"]) if publisher_md5 else None)
                if publisher and record["publisher_sha256_match"] is False:
                    record["status"] = "checksum_mismatch"
                elif publisher_md5 and record["publisher_md5_match"] is False:
                    record["status"] = "checksum_mismatch"
                else:
                    record["status"] = "downloaded_and_hashed"
                    if not publisher and not publisher_md5:
                        record["checksum_note"] = "local sha256 only; no publisher checksum was available"
                    elif publisher:
                        record["checksum_note"] = "publisher sha256 matched"
                    else:
                        record["checksum_note"] = "publisher md5 matched; local sha256 also recorded"
            if record["status"] in {"downloaded_and_hashed", "already_present"}:
                spent += int(record["bytes"])
        except Exception as exc:  # acquisition must record the blocker and continue
            record["status"] = "failed"
            record["error"] = f"{type(exc).__name__}: {exc}"
            record["failed_at"] = utc_now()
        record["retrieved_at"] = record.get("retrieved_at") or utc_now()
        results.append(record)
        append_jsonl(log_path, {"event": "acquire_result", **record})
    summary = {"event": "budget", "bytes_acquired": spent, "budget_bytes": budget, "at": utc_now()}
    append_jsonl(log_path, summary)
    (log_path.parent / "acquisition_results.json").write_text(
        json.dumps({"results": results, "bytes_acquired": spent, "budget_bytes": budget}, indent=2),
        encoding="utf-8",
    )
    return results


def digest_match(expected: str, actual: str) -> bool:
    return expected.lower() == actual.lower()


def public_url(url: str) -> str:
    """Drop query strings. Presigned S3 links carry short-lived credentials."""
    base, _, _query = url.partition("?")
    return base
