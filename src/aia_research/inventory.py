"""Live host inventory. Serial numbers and account names are not collected."""

from __future__ import annotations

import json
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any

import psutil

from aia_research.logutil import utc_now
from aia_research.telemetry import _nvidia_query


def _run(command: list[str]) -> str | None:
    try:
        completed = subprocess.run(command, check=False, capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.strip()


def collect() -> dict[str, Any]:
    memory = psutil.virtual_memory()
    disks = []
    for part in psutil.disk_partitions(all=False):
        try:
            usage = shutil.disk_usage(part.mountpoint)
        except OSError:
            continue
        disks.append(
            {
                "mount": part.mountpoint,
                "fstype": part.fstype,
                "total_gb": usage.total / (1024**3),
                "free_gb": usage.free / (1024**3),
            }
        )
    freq = psutil.cpu_freq()
    return {
        "collected_at": utc_now(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "cpu_physical": psutil.cpu_count(logical=False),
        "cpu_logical": psutil.cpu_count(logical=True),
        "cpu_freq_mhz": None if freq is None else freq.current,
        "ram_total_gb": memory.total / (1024**3),
        "ram_available_gb": memory.available / (1024**3),
        "power_plan": _run(["powercfg", "/getactivescheme"]),
        "disks": disks,
        "gpu": _nvidia_query(),
        "cuda_toolkit_dirs": _cuda_dirs(),
    }


def _cuda_dirs() -> list[str]:
    root = Path(r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA")
    if not root.exists():
        return []
    return sorted(path.name for path in root.iterdir() if path.is_dir())


def write_inventory(path: Path) -> dict[str, Any]:
    payload = collect()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload
