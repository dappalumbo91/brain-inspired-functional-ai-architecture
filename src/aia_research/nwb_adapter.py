"""Metadata-first NWB inspection and a generic HDF5 listing.

Unknown fields stay null with status 'absent'. This module does not fill
sample rates, units, or subject identifiers that the file does not contain.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import h5py
import numpy as np

from aia_research.hashing import sha256_file


def _absent() -> dict[str, Any]:
    return {"value": None, "status": "absent"}


def _present(value: Any) -> dict[str, Any]:
    if isinstance(value, datetime):
        value = value.isoformat()
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    if isinstance(value, np.generic):
        value = value.item()
    return {"value": value, "status": "present"}


def _field(obj: Any, name: str) -> dict[str, Any]:
    if obj is None or not hasattr(obj, name):
        return _absent()
    value = getattr(obj, name)
    if value is None or value == "":
        return _absent()
    return _present(value)


def generic_h5_listing(path: Path, limit: int = 400) -> dict[str, Any]:
    """List HDF5 objects without interpreting the NWB schema."""
    path = Path(path)
    datasets: list[dict[str, Any]] = []
    with h5py.File(path, "r") as handle:
        def visit(name: str, item: h5py.Dataset | h5py.Group) -> None:
            if len(datasets) >= limit:
                return
            if isinstance(item, h5py.Dataset):
                datasets.append(
                    {
                        "path": name,
                        "shape": list(item.shape),
                        "dtype": str(item.dtype),
                    }
                )

        handle.visititems(visit)
        nwb_version = handle.attrs.get("nwb_version")
        if isinstance(nwb_version, bytes):
            nwb_version = nwb_version.decode()
    return {
        "loader": "generic_h5py",
        "nwb_version_attr": None if nwb_version is None else str(nwb_version),
        "dataset_count_listed": len(datasets),
        "listing_truncated": len(datasets) >= limit,
        "datasets": datasets,
    }


def _column_names(table: Any) -> list[str]:
    if table is None:
        return []
    names = getattr(table, "colnames", None)
    return list(names) if names else []


def _series_preview(series: Any, preview: int) -> dict[str, Any]:
    if series is None:
        return _absent()
    data = np.asarray(series.data[:preview]) if getattr(series, "data", None) is not None else None
    timestamps = getattr(series, "timestamps", None)
    rate = getattr(series, "rate", None)
    ts_preview = None
    monotonic = None
    if timestamps is not None:
        ts_preview = np.asarray(timestamps[:preview]).tolist()
        full = np.asarray(timestamps[:])
        if full.size > 1:
            monotonic = bool(np.all(np.diff(full.astype(float)) >= 0))
    return {
        "status": "present",
        "unit": _field(series, "unit"),
        "rate_hz": None if rate in (None, 0) else float(rate),
        "starting_time": getattr(series, "starting_time", None),
        "timestamp_preview": ts_preview,
        "timestamps_monotonic": monotonic,
        "data_preview": None if data is None else data.tolist(),
        "data_dtype": None if data is None else str(data.dtype),
    }


def inspect_nwb(path: Path, preview: int = 20) -> dict[str, Any]:
    """Read NWB metadata and bounded previews. Large arrays are not copied in full."""
    from pynwb import NWBHDF5IO

    path = Path(path)
    report: dict[str, Any] = {
        "loader": "typed_pynwb",
        "path": str(path),
        "sha256": sha256_file(path),
        "byte_length": path.stat().st_size,
        "warnings": [],
        "errors": [],
    }
    try:
        with NWBHDF5IO(path, "r") as io:
            nwb = io.read()
            report["identifier"] = _field(nwb, "identifier")
            report["session_description"] = _field(nwb, "session_description")
            report["session_start_time"] = _field(nwb, "session_start_time")
            report["session_id"] = _field(nwb, "session_id")
            report["institution"] = _field(nwb, "institution")
            report["experiment_description"] = _field(nwb, "experiment_description")
            subject = getattr(nwb, "subject", None)
            if subject is None:
                report["subject"] = _absent()
            else:
                report["subject"] = {
                    "status": "present",
                    "subject_id": _field(subject, "subject_id"),
                    "species": _field(subject, "species"),
                    "age": _field(subject, "age"),
                    "sex": _field(subject, "sex"),
                    "description": _field(subject, "description"),
                }
            trials = getattr(nwb, "trials", None)
            report["trials"] = {
                "status": "absent" if trials is None else "present",
                "columns": _column_names(trials),
                "count": 0 if trials is None else int(len(trials)),
            }
            if trials is not None and "start_time" in trials.colnames:
                starts = np.asarray(trials["start_time"][:], dtype=float)
                stops = np.asarray(trials["stop_time"][:], dtype=float) if "stop_time" in trials.colnames else None
                report["trials"]["start_time_monotonic"] = bool(np.all(np.diff(starts) >= 0)) if starts.size else None
                report["trials"]["start_time_min"] = float(starts.min()) if starts.size else None
                report["trials"]["start_time_max"] = float(starts.max()) if starts.size else None
                if stops is not None and stops.size == starts.size:
                    report["trials"]["nonpositive_duration_count"] = int(np.sum(stops < starts))
                else:
                    report["trials"]["stop_time"] = _absent()
            units = getattr(nwb, "units", None)
            report["units"] = {
                "status": "absent" if units is None else "present",
                "columns": _column_names(units),
                "count": 0 if units is None else int(len(units)),
            }
            if units is not None and len(units) and "spike_times" in units.colnames:
                first = np.asarray(units["spike_times"][0][:preview], dtype=float)
                report["units"]["first_unit_spike_preview"] = first.tolist()
                report["units"]["first_unit_spike_dtype"] = "float"
                if first.size > 1:
                    report["units"]["first_unit_preview_monotonic"] = bool(np.all(np.diff(first) >= 0))
            electrodes = getattr(nwb, "electrodes", None)
            report["electrodes"] = {
                "status": "absent" if electrodes is None else "present",
                "columns": _column_names(electrodes),
                "count": 0 if electrodes is None else int(len(electrodes)),
            }
            if electrodes is not None and "unit" in _column_names(electrodes):
                values = [str(item) for item in electrodes["unit"][:]]
                report["electrodes"]["unit_values_unique"] = sorted(set(values))
            elif electrodes is not None:
                report["electrodes"]["unit_values_unique"] = None
                report["warnings"].append("electrode table has no unit column")
            intervals = {}
            for name in getattr(nwb, "intervals", {}) or {}:
                table = nwb.intervals[name]
                intervals[name] = {"columns": _column_names(table), "count": int(len(table))}
            report["intervals"] = intervals or _absent()
            processing = sorted((getattr(nwb, "processing", {}) or {}).keys())
            report["processing_modules"] = processing
            acquisition = {}
            for name, series in (getattr(nwb, "acquisition", {}) or {}).items():
                acquisition[name] = _series_preview(series, preview)
                if len(acquisition) >= 8:
                    break
            report["acquisition_preview"] = acquisition or _absent()
            if report["subject"]["status"] == "absent":
                report["warnings"].append("subject metadata is absent")
            if report["trials"]["status"] == "absent":
                report["warnings"].append("trials table is absent")
    except Exception as exc:
        report["errors"].append(f"{type(exc).__name__}: {exc}")
        report["status"] = "failed"
        return report
    report["status"] = "ok"
    return report


def compare_loaders(path: Path, preview: int = 20) -> dict[str, Any]:
    typed = inspect_nwb(path, preview=preview)
    try:
        generic = generic_h5_listing(path)
    except Exception as exc:
        generic = {"loader": "generic_h5py", "errors": [f"{type(exc).__name__}: {exc}"]}
    required = {
        "identifier": typed.get("identifier", {}).get("status") == "present",
        "session_start_time": typed.get("session_start_time", {}).get("status") == "present",
        "subject_or_explicit_absence": "subject" in typed,
        "trials_or_explicit_absence": "trials" in typed,
        "units_or_explicit_absence": "units" in typed,
    }
    generic_paths = {item["path"] for item in generic.get("datasets", [])}
    return {
        "typed_status": typed.get("status"),
        "typed_warnings": typed.get("warnings", []),
        "typed_errors": typed.get("errors", []),
        "generic_dataset_count_listed": generic.get("dataset_count_listed"),
        "generic_has_nwb_version_attr": bool(generic.get("nwb_version_attr")),
        "required_field_presence": required,
        "generic_interprets_trials": any(path.endswith("start_time") and "trials" in path for path in generic_paths),
        "note": (
            "The generic listing preserves HDF5 paths, shapes and dtypes. "
            "It does not assign NWB meaning. Trial alignment and subject lineage "
            "are reported only by the typed adapter, and only when those objects exist."
        ),
        "typed": typed,
        "generic_summary": {
            "nwb_version_attr": generic.get("nwb_version_attr"),
            "dataset_count_listed": generic.get("dataset_count_listed"),
            "listing_truncated": generic.get("listing_truncated"),
            "errors": generic.get("errors", []),
        },
    }


def inspect_failure_cases(directory: Path) -> list[dict[str, Any]]:
    """Build small broken files and require an explicit failure or warning."""
    from datetime import timezone

    import pynwb
    from pynwb import NWBHDF5IO, NWBFile, TimeSeries

    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    results = []

    missing = directory / "not_nwb.bin"
    missing.write_bytes(b"this is not an nwb file")
    missing_report = inspect_nwb(missing)
    results.append(
        {
            "case": "not_hdf5",
            "passed": missing_report.get("status") == "failed" and bool(missing_report.get("errors")),
            "errors": missing_report.get("errors"),
        }
    )

    valid = directory / "valid_minimal.nwb"
    nwb = NWBFile(
        session_description="synthetic minimal session",
        identifier="synthetic-minimal",
        session_start_time=datetime.now(timezone.utc),
    )
    series = TimeSeries(
        name="synthetic_trace",
        data=[1.0, 2.0, 0.0],
        unit="volt",
        timestamps=[0.0, 0.1, 0.2],
    )
    nwb.add_acquisition(series)
    with NWBHDF5IO(valid, "w") as io:
        io.write(nwb)
    valid_report = inspect_nwb(valid)
    results.append(
        {
            "case": "minimal_without_subject_or_trials",
            "passed": valid_report.get("status") == "ok"
            and valid_report.get("subject", {}).get("status") == "absent"
            and any("subject" in warning for warning in valid_report.get("warnings", [])),
            "warnings": valid_report.get("warnings"),
            "invented_subject_id": valid_report.get("subject", {}).get("status") == "present",
        }
    )

    truncated = directory / "truncated.nwb"
    truncated.write_bytes(valid.read_bytes()[:80])
    truncated_report = inspect_nwb(truncated)
    results.append(
        {
            "case": "truncated",
            "passed": truncated_report.get("status") == "failed" and bool(truncated_report.get("errors")),
            "errors": truncated_report.get("errors"),
        }
    )

    bad_time = directory / "nonmonotonic.nwb"
    bad = NWBFile(
        session_description="nonmonotonic timestamps",
        identifier="synthetic-nonmonotonic",
        session_start_time=datetime.now(timezone.utc),
    )
    bad.add_acquisition(
        TimeSeries(
            name="bad_trace",
            data=[1.0, 2.0, 3.0],
            unit="volt",
            timestamps=[0.0, 0.2, 0.1],
        )
    )
    with NWBHDF5IO(bad_time, "w") as io:
        io.write(bad)
    bad_report = inspect_nwb(bad_time)
    preview = bad_report.get("acquisition_preview", {}).get("bad_trace", {})
    results.append(
        {
            "case": "nonmonotonic_timestamps",
            "passed": preview.get("timestamps_monotonic") is False,
            "timestamps_monotonic": preview.get("timestamps_monotonic"),
        }
    )
    return results
