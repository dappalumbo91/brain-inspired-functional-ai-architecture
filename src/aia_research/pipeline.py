"""Run the milestone experiments from acquired files and write their artifacts."""

from __future__ import annotations

import json
import time
import zipfile
from pathlib import Path
from typing import Any

import numpy as np

from aia_research import __version__
from aia_research.hashing import sha256_file
from aia_research.logutil import utc_now
from aia_research.nwb_adapter import compare_loaders, inspect_failure_cases, inspect_nwb
from aia_research.provenance import ProvenanceStore
from aia_research.signals import inspect_chara_zip, pdf_text_sample
from aia_research.studies import (
    e226_compare,
    e227_suite,
    e228_suite,
    e229_synthetic,
    e229_video,
    e231_audit,
    trials_from_nwb_table,
)
from aia_research.workbook_audit import audit_workbook

TASK_HINTS = ("phase", "stage", "period", "stim", "probe", "memory", "encode", "response", "correct", "task", "label")


def _write(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


def _artifact(results: list[dict], manifest_id: str, suffix: str) -> Path | None:
    for row in results:
        if row.get("manifest_id") == manifest_id and row.get("status") in {"downloaded_and_hashed", "already_present"}:
            path = Path(row["path"])
            if path.exists() and path.name.endswith(suffix) or suffix == "":
                return path
            if path.exists():
                return path
    return None


def _find(results: list[dict], manifest_id: str) -> dict | None:
    matches = [row for row in results if row.get("manifest_id") == manifest_id and row.get("path")]
    return matches[-1] if matches else None


def _trial_rows(path: Path, limit: int = 5000) -> tuple[list[str], list[dict[str, Any]]]:
    from pynwb import NWBHDF5IO

    with NWBHDF5IO(path, "r") as io:
        nwb = io.read()
        trials = nwb.trials
        if trials is None:
            return [], []
        columns = list(trials.colnames)
        rows = []
        count = min(len(trials), limit)
        for index in range(count):
            row: dict[str, Any] = {}
            for column in columns:
                value = trials[column][index]
                if isinstance(value, bytes):
                    value = value.decode("utf-8", errors="replace")
                elif hasattr(value, "item") and np.size(value) == 1:
                    try:
                        value = value.item()
                    except Exception:
                        value = str(value)
                elif hasattr(value, "tolist"):
                    listed = value.tolist()
                    value = listed if isinstance(listed, (int, float, str)) else str(type(value).__name__)
                row[column] = None if value is None else value
            rows.append(row)
        return columns, rows


def _task_trials(columns: list[str], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    keep = {"start_time", "stop_time", "id"}
    keep.update(column for column in columns if any(hint in column.lower() for hint in TASK_HINTS))
    filtered = []
    for row in rows:
        filtered.append({key: row.get(key) for key in row if key in keep or key in {"start_time", "stop_time"}})
    return trials_from_nwb_table([key for key in columns if key in keep or key in {"start_time", "stop_time"}], filtered)


def run_experiments(project: Path, acquisition: list[dict]) -> dict[str, Any]:
    project = Path(project)
    store = ProvenanceStore(project / "data" / "processed" / "provenance.sqlite")
    started = time.perf_counter()
    for row in acquisition:
        if row.get("sha256") and row.get("path"):
            store.add_artifact(
                f"raw:{row['manifest_id']}:{Path(row['path']).name}",
                role="raw",
                path=row.get("path"),
                sha256=row.get("sha256"),
                byte_length=row.get("bytes"),
                source_id=row.get("manifest_id"),
                license=row.get("license"),
                doi=row.get("doi"),
                version=row.get("version"),
                retrieved_at=row.get("retrieved_at"),
                notes=row.get("status"),
            )

    outputs: dict[str, Any] = {}
    outputs["E225"] = _e225(project, acquisition, store)
    outputs["E226"] = _e226(project, acquisition, store)
    outputs["E227"] = _e227(project, store)
    outputs["E228"] = _e228(project, acquisition, store)
    outputs["E229"] = _e229(project, acquisition, store)
    outputs["E230"] = _e230(project, store)
    outputs["E231"] = _e231(project, acquisition, store)
    outputs["chara"] = _chara(project, acquisition, store)
    store.add_transform(
        "milestone-run",
        "run_experiments",
        software_version=__version__,
        parameters={"acquisition_rows": len(acquisition)},
        status="completed",
        inputs=[row.get("manifest_id", "") for row in acquisition],
        outputs=list(outputs),
        notes=f"elapsed_s={time.perf_counter() - started:.3f}",
    )
    store.close()
    _write(project / "reports" / "experiment_outputs.json", outputs)
    return outputs


def _e225(project: Path, acquisition: list[dict], store: ProvenanceStore) -> dict[str, Any]:
    out = project / "experiments" / "E225"
    failure = inspect_failure_cases(project / "data" / "synthetic" / "e225")
    session = _find(acquisition, "D22")
    report: dict[str, Any] = {
        "experiment_id": "E225",
        "hypothesis": "A typed NWB adapter preserves task timing, units and lineage where a path listing does not.",
        "software_version": __version__,
        "ran_at": utc_now(),
        "failure_cases": failure,
        "failure_cases_passed": all(item.get("passed") for item in failure),
    }
    if session is None:
        report["status"] = "synthetic_only"
        report["real_data"] = None
        report["limitation"] = "DANDI 000004 session was not acquired"
    else:
        path = Path(session["path"])
        comparison = compare_loaders(path)
        # Drop the full generic dataset list from the saved comparison by using compare_loaders' summary.
        report["real_data"] = {
            "manifest_id": "D22",
            "path": str(path),
            "sha256": session.get("sha256"),
            "bytes": session.get("bytes"),
            "license": session.get("license"),
            "version": session.get("version"),
            "doi": session.get("doi"),
            "comparison": comparison,
            "clinical_note": "Intracranial clinical cohort. One session is not a universal cognition sample.",
        }
        typed_ok = comparison.get("typed_status") == "ok"
        report["status"] = "executed" if typed_ok else "executed_with_loader_error"
        store.add_transform(
            "E225-dandi000004",
            "compare_loaders",
            software_version=__version__,
            parameters={"preview": 20},
            status=report["status"],
            inputs=[session.get("sha256") or ""],
            outputs=[str(out / "result.json")],
        )
    _write(out / "result.json", report)
    return {"status": report["status"], "failure_cases_passed": report["failure_cases_passed"], "path": str(out / "result.json")}


def _e226(project: Path, acquisition: list[dict], store: ProvenanceStore) -> dict[str, Any]:
    out = project / "experiments" / "E226"
    session = _find(acquisition, "D23")
    report: dict[str, Any] = {
        "experiment_id": "E226",
        "hypothesis": "Time-indexed trial records keep task fields that a duration-only stream drops.",
        "software_version": __version__,
        "ran_at": utc_now(),
        "split": "single session; no train/test claim",
        "experimental_unit": "subject-session",
    }
    if session is None:
        report["status"] = "not_executed_on_real_data"
        report["limitation"] = "DANDI 000469 session was not acquired"
    else:
        path = Path(session["path"])
        meta = inspect_nwb(path, preview=5)
        columns, rows = _trial_rows(path)
        trials = _task_trials(columns, rows) if columns else []
        comparison = e226_compare(trials) if trials else None
        report["source"] = {
            "manifest_id": "D23",
            "sha256": session.get("sha256"),
            "bytes": session.get("bytes"),
            "license": session.get("license"),
            "version": session.get("version"),
            "subject_status": meta.get("subject"),
            "trial_columns": columns,
            "trial_count": len(rows),
        }
        report["comparison"] = comparison
        if not trials:
            report["status"] = "executed_inconclusive"
            report["limitation"] = "No trials table was available, so phase reconstruction was not scored."
        elif comparison and comparison["label_keys"]:
            report["status"] = "executed"
        else:
            report["status"] = "executed_inconclusive_for_phase_labels"
            report["limitation"] = (
                "Trial boundaries are present, but no column name matched the task-phase hints. "
                "Boundary retention favors the time-indexed record. Phase-label fidelity is inconclusive."
            )
        store.add_transform(
            "E226-dandi000469",
            "e226_compare",
            software_version=__version__,
            parameters={"task_hints": list(TASK_HINTS)},
            status=report["status"],
            inputs=[session.get("sha256") or ""],
            outputs=[str(out / "result.json")],
        )
    _write(out / "result.json", report)
    return {"status": report["status"], "path": str(out / "result.json")}


def _e227(project: Path, store: ProvenanceStore) -> dict[str, Any]:
    out = project / "experiments" / "E227"
    seeds = list(range(20))
    suite = e227_suite(seeds)
    feedback = suite["summary"]["feedback"]["rmse_mean"]
    passive = suite["summary"]["passive"]["rmse_mean"]
    voi = suite["summary"]["value_of_information"]
    feedback_obs = suite["summary"]["feedback"]["observations_mean"]
    suite["support"] = {
        "feedback_lower_mean_rmse_than_passive": feedback < passive,
        "voi_lower_cost_without_higher_rmse": voi["observations_mean"] < feedback_obs and voi["rmse_mean"] <= feedback * 1.05,
    }
    suite["biological_dataset"] = {
        "manifest_id": "D24",
        "status": "not_acquired_this_milestone",
        "reason": "CC BY-NC 4.0 permits local non-commercial use, but the 230.5 MB archive was left for the next batch so the first milestone stayed inside the smaller verified set.",
    }
    report = {
        "experiment_id": "E227",
        "status": "executed_synthetic_only",
        "software_version": __version__,
        "ran_at": utc_now(),
        "suite": suite,
    }
    _write(out / "result.json", report)
    store.add_transform(
        "E227-synthetic",
        "e227_suite",
        software_version=__version__,
        parameters={"seeds": seeds},
        status=report["status"],
        inputs=["synthetic"],
        outputs=[str(out / "result.json")],
    )
    return {"status": report["status"], "path": str(out / "result.json"), "support": suite["support"]}


def _e228(project: Path, acquisition: list[dict], store: ProvenanceStore) -> dict[str, Any]:
    out = project / "experiments" / "E228"
    seeds = list(range(40))
    suite = e228_suite(seeds)
    workbook = _find(acquisition, "D21")
    audit = None
    if workbook:
        audit = audit_workbook(Path(workbook["path"]))
    nest = _find(acquisition, "D20")
    nest_listing = None
    if nest:
        nest_listing = _zip_listing(Path(nest["path"]))
    means = suite["means"]
    report = {
        "experiment_id": "E228",
        "status": "executed",
        "software_version": __version__,
        "ran_at": utc_now(),
        "empirical_workbook": None if audit is None else {
            "sha256": workbook.get("sha256") if workbook else None,
            "license": workbook.get("license") if workbook else None,
            "sheet_count": audit["sheet_count"],
            "sheet_names": [sheet["name"] for sheet in audit["sheets"]],
            "experimental_unit": audit["experimental_unit"],
            "confirmatory_statistics": audit["confirmatory_statistics"],
        },
        "nest_site_archive": None if nest_listing is None else {
            "sha256": nest.get("sha256") if nest else None,
            "license": "CC0-1.0",
            "listing": nest_listing,
            "note": "Field observations and simulation outputs are both possible members. This run lists the archive and does not pool them.",
        },
        "synthetic": suite,
        "support": {
            "ack_false_commit_below_broadcast": means["ack_false_commit"] < means["broadcast_false_commit"],
            "quorum_false_commit_below_broadcast": means["quorum_false_commit"] < means["broadcast_false_commit"],
        },
    }
    if audit:
        _write(out / "workbook_audit.json", audit)
    _write(out / "result.json", report)
    store.add_transform(
        "E228",
        "workbook_audit_and_synthetic",
        software_version=__version__,
        parameters={"seeds": seeds},
        status="executed",
        inputs=[(workbook or {}).get("sha256") or "no-workbook"],
        outputs=[str(out / "result.json")],
    )
    return {"status": "executed", "path": str(out / "result.json"), "support": report["support"]}


def _zip_listing(path: Path, limit: int = 80) -> dict[str, Any]:
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        members = [
            {"name": item.filename, "bytes": item.file_size}
            for item in infos[:limit]
        ]
    return {"member_count": len(infos), "members_listed": members, "listing_truncated": len(infos) > limit}


def _e229(project: Path, acquisition: list[dict], store: ProvenanceStore) -> dict[str, Any]:
    out = project / "experiments" / "E229"
    synthetic = e229_synthetic()
    broken = synthetic["scenario_broken_path"]
    synthetic["support"] = {
        "recompute_recovers_when_static_path_breaks": broken["static_cost_after"] is None
        and broken["recomputed_physical_cost"] is not None
    }
    video = _find(acquisition, "D18")
    video_result = None
    if video:
        video_result = e229_video(
            video["path"],
            step=30,
            max_frames=16,
            grid=24,
            quantile=0.8,
        )
        video_result["sha256"] = video.get("sha256")
        video_result["license"] = video.get("license")
    lane = _find(acquisition, "D19")
    lane_listing = _zip_listing(Path(lane["path"])) if lane else None
    report = {
        "experiment_id": "E229",
        "status": "executed",
        "software_version": __version__,
        "ran_at": utc_now(),
        "synthetic": synthetic,
        "video": video_result,
        "lane_state_archive": lane_listing,
        "limitation": "The video graph is one clip with an unvalidated threshold. The lane-state zip is listed, not treated as an independent multi-trial benchmark.",
    }
    _write(out / "result.json", report)
    store.add_transform(
        "E229",
        "routing_comparison",
        software_version=__version__,
        parameters={"video_step": 30, "grid": 24, "quantile": 0.8},
        status="executed",
        inputs=[(video or {}).get("sha256") or "no-video"],
        outputs=[str(out / "result.json")],
    )
    return {
        "status": "executed",
        "path": str(out / "result.json"),
        "synthetic_support": synthetic["support"],
        "video_status": None if video_result is None else video_result.get("status"),
    }


def _e230(project: Path, store: ProvenanceStore) -> dict[str, Any]:
    report = {
        "experiment_id": "E230",
        "status": "deferred",
        "software_version": __version__,
        "ran_at": utc_now(),
        "reason": (
            "DANDI 000727 is catalogued at 609.6 GB across 18 files. "
            "The milestone download budget is 1 GB, and no small session containing both structural connectivity "
            "and synchronized behavior was selected. Structure, activity and behavior stay separate evidence layers."
        ),
    }
    _write(project / "experiments" / "E230" / "result.json", report)
    store.add_transform(
        "E230",
        "defer",
        software_version=__version__,
        parameters={},
        status="deferred",
        inputs=[],
        outputs=[str(project / "experiments" / "E230" / "result.json")],
        notes=report["reason"],
    )
    return {"status": "deferred", "path": str(project / "experiments" / "E230" / "result.json")}


def _e231(project: Path, acquisition: list[dict], store: ProvenanceStore) -> dict[str, Any]:
    out = project / "experiments" / "E231"
    records = [
        {"unit": "s1", "window": 0},
        {"unit": "s1", "window": 1},
        {"unit": "s1", "window": 2},
        {"unit": "s2", "window": 0},
        {"unit": "s2", "window": 1},
        {"unit": "s2", "window": 2},
    ]
    leaky = e231_audit(records, [0, 1, 3], [2, 4, 5], "unit")
    clean = e231_audit(records, [0, 1, 2], [3, 4, 5], "unit")
    sources = []
    for row in acquisition:
        if row.get("status") not in {"downloaded_and_hashed", "already_present"}:
            continue
        sources.append(
            {
                "manifest_id": row.get("manifest_id"),
                "sha256": row.get("sha256"),
                "bytes": row.get("bytes"),
                "license": row.get("license"),
                "role": "raw",
                "confirmatory_split": "not_supported",
                "reason": "The acquired batch is one file or one session per source. Adjacent windows inside that file are not independent replications.",
            }
        )
    report = {
        "experiment_id": "E231",
        "status": "executed",
        "software_version": __version__,
        "ran_at": utc_now(),
        "detector": {"leaky_split_flagged": leaky["passed"] is False, "group_split_passed": clean["passed"] is True, "leaky": leaky, "clean": clean},
        "acquired_sources": sources,
        "confirmatory_claims_allowed": False,
    }
    _write(out / "result.json", report)
    store.add_transform(
        "E231",
        "lineage_audit",
        software_version=__version__,
        parameters={},
        status="executed",
        inputs=[row.get("sha256") or "" for row in acquisition],
        outputs=[str(out / "result.json")],
    )
    return {"status": "executed", "path": str(out / "result.json"), "detector_ok": report["detector"]["leaky_split_flagged"] and report["detector"]["group_split_passed"]}


def _chara(project: Path, acquisition: list[dict], store: ProvenanceStore) -> dict[str, Any]:
    raw = _find(acquisition, "D04")
    if raw is None:
        report = {"status": "not_acquired"}
        _write(project / "experiments" / "D04" / "signal_report.json", report)
        return report
    report = inspect_chara_zip(Path(raw["path"]), project / "data" / "staging" / "D04")
    overview = None
    for row in acquisition:
        if row.get("manifest_id") == "D04-overview" and row.get("path"):
            overview = pdf_text_sample(Path(row["path"]))
    report["overview_pdf_text_sampled"] = overview is not None
    report["license"] = raw.get("license")
    report["sha256_confirmed"] = raw.get("sha256")
    _write(project / "experiments" / "D04" / "signal_report.json", report)
    if overview:
        _write(project / "experiments" / "D04" / "overview_text_sample.json", overview)
    store.add_transform(
        "D04-inspect",
        "inspect_chara_zip",
        software_version=__version__,
        parameters={},
        status=report.get("status", "inspected"),
        inputs=[raw.get("sha256") or ""],
        outputs=[str(project / "experiments" / "D04" / "signal_report.json")],
    )
    return {"status": report.get("status"), "sample_rate_status": report.get("sample_rate_status")}
