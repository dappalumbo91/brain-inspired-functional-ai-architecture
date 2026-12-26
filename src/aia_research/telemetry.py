"""Bounded host telemetry. Missing instruments stay null."""

from __future__ import annotations

import csv
import json
import platform
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

import numpy as np
import psutil

from aia_research.logutil import utc_now


def _nvidia_query() -> dict[str, Any]:
    fields = [
        "name",
        "driver_version",
        "memory.total",
        "memory.used",
        "memory.free",
        "utilization.gpu",
        "utilization.memory",
        "temperature.gpu",
        "power.draw",
        "clocks.sm",
        "clocks.mem",
        "clocks_throttle_reasons.sw_power_cap",
    ]
    command = [
        "nvidia-smi",
        f"--query-gpu={','.join(fields)}",
        "--format=csv,noheader,nounits",
    ]
    try:
        completed = subprocess.run(command, check=False, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"available": False, "error": f"{type(exc).__name__}: {exc}"}
    if completed.returncode != 0:
        return {"available": False, "error": completed.stderr.strip() or f"exit {completed.returncode}"}
    values = [item.strip() for item in completed.stdout.strip().split(",")]
    record: dict[str, Any] = {"available": True}
    for key, value in zip(fields, values):
        if value in {"", "[N/A]", "N/A", "[Not Supported]"}:
            record[key] = None
        else:
            try:
                record[key] = float(value) if any(ch.isdigit() for ch in value) and key != "name" and key != "driver_version" else value
            except ValueError:
                record[key] = value
    return record


def sample_once() -> dict[str, Any]:
    memory = psutil.virtual_memory()
    process = psutil.Process()
    disk = shutil.disk_usage(Path.cwd().anchor)
    return {
        "timestamp": utc_now(),
        "cpu_percent": psutil.cpu_percent(interval=None),
        "cpu_freq_mhz": None if psutil.cpu_freq() is None else psutil.cpu_freq().current,
        "ram_total_mb": memory.total / (1024**2),
        "ram_available_mb": memory.available / (1024**2),
        "ram_used_mb": memory.used / (1024**2),
        "process_rss_mb": process.memory_info().rss / (1024**2),
        "disk_free_gb": disk.free / (1024**3),
        "gpu": _nvidia_query(),
        "package_power_w": None,
        "package_power_status": "unavailable_from_this_sampler",
    }


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    flat = []
    for row in rows:
        gpu = row.get("gpu") or {}
        flat.append(
            {
                "timestamp": row["timestamp"],
                "cpu_percent": row["cpu_percent"],
                "ram_available_mb": row["ram_available_mb"],
                "ram_used_mb": row["ram_used_mb"],
                "process_rss_mb": row["process_rss_mb"],
                "gpu_util_percent": gpu.get("utilization.gpu"),
                "vram_used_mib": gpu.get("memory.used"),
                "vram_free_mib": gpu.get("memory.free"),
                "gpu_temp_c": gpu.get("temperature.gpu"),
                "gpu_power_w": gpu.get("power.draw"),
            }
        )
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(flat[0]))
        writer.writeheader()
        writer.writerows(flat)


def smoke(out_dir: Path, *, idle_samples: int = 3, cpu_seconds: float = 2.0) -> dict[str, Any]:
    """Idle samples plus a short CPU matmul. This is not a stress test."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    psutil.cpu_percent(interval=None)
    rows = []
    for _ in range(idle_samples):
        time.sleep(1.0)
        rows.append(sample_once())
    started = time.perf_counter()
    size = 512
    left = np.random.default_rng(0).random((size, size))
    while time.perf_counter() - started < cpu_seconds:
        left = left @ left.T
        left = left / (np.linalg.norm(left) + 1e-9)
    cpu_row = sample_once()
    cpu_row["phase"] = "cpu_probe"
    rows.append(cpu_row)
    peak_rss = max(row["process_rss_mb"] for row in rows)
    peak_vram = max((row["gpu"].get("memory.used") or 0) for row in rows)
    _write_csv(out_dir / "telemetry.csv", rows)
    summary = {
        "host": platform.platform(),
        "python": platform.python_version(),
        "samples": len(rows),
        "idle_samples": idle_samples,
        "cpu_probe_seconds": cpu_seconds,
        "peak_process_rss_mb": peak_rss,
        "peak_vram_used_mib": peak_vram,
        "gpu_available": bool(rows[-1]["gpu"].get("available")),
        "gpu_name": rows[-1]["gpu"].get("name"),
        "package_power_w": None,
        "notes": [
            "Sampling interval is about one second.",
            "CPU package power was not exposed by this sampler.",
            "No model inference workload was run in the smoke test.",
            "The CPU probe is a 512x512 matmul loop for a few seconds.",
        ],
        "finished_at": utc_now(),
    }
    (out_dir / "telemetry_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
