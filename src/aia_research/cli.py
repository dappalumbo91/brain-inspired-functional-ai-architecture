"""Command line entry points for the local milestone."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from aia_research import __version__
from aia_research.acquire import acquire_sources
from aia_research.inventory import write_inventory
from aia_research.manifest import load_manifest, validate_manifest
from aia_research.pipeline import run_experiments
from aia_research.telemetry import smoke


def project_root(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit)
    return Path(__file__).resolve().parents[2]


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="aia-research")
    parser.add_argument("--root", default=None)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("version")
    sub.add_parser("inventory")
    sub.add_parser("validate-manifest")
    acquire = sub.add_parser("acquire")
    acquire.add_argument("--only", default="", help="Comma-separated manifest ids")
    sub.add_parser("run")
    sub.add_parser("telemetry")
    sub.add_parser("followups")
    sub.add_parser("proposed")
    sub.add_parser("audit")
    sub.add_parser("discover")
    sub.add_parser("reference-models")
    sub.add_parser("capability-sequence")
    sub.add_parser("extend-experiments")
    sub.add_parser("condition-round")
    sub.add_parser("inhibition-round")
    sub.add_parser("baseline-round")
    sub.add_parser("integrity-round")
    sub.add_parser("combination-round")
    sub.add_parser("estimator-round")
    sub.add_parser("commitment-round")
    sub.add_parser("dependence-round")
    sub.add_parser("field-round")
    sub.add_parser("diagnostic-round")
    sub.add_parser("alpha-milestone")
    sub.add_parser("constructive-round")
    sub.add_parser("adaptive-round")
    sub.add_parser("abstraction-round")
    sub.add_parser("integrated-round")
    sub.add_parser("transfer-round")
    sub.add_parser("evidence-round")
    sub.add_parser("objective-round")
    sub.add_parser("capability-round")
    sub.add_parser("setpoint-round")
    sub.add_parser("sum-round")
    sub.add_parser("selection-round")
    sub.add_parser("milestone")

    args = parser.parse_args(argv)
    root = project_root(args.root)
    if args.command == "version":
        print(__version__)
        return 0
    if args.command == "inventory":
        payload = write_inventory(root / "reports" / "host_inventory.json")
        print(json.dumps({"python": payload["python"], "ram_total_gb": payload["ram_total_gb"], "gpu": payload["gpu"].get("name")}, indent=2))
        return 0
    if args.command == "validate-manifest":
        manifest = load_manifest(
            root / "data" / "manifests" / "DATA_ACQUISITION_MANIFEST_v0.2.csv",
            root / "data" / "manifests" / "DATA_ACQUISITION_MANIFEST_v0.2.json",
        )
        issues = validate_manifest(manifest)
        print(json.dumps({"version": manifest.manifest_version, "issues": issues}, indent=2))
        return 1 if issues else 0
    if args.command == "acquire":
        safety = _load_json(root / "configs" / "safety.json")
        sources = _load_json(root / "configs" / "resolved_sources.json")["sources"]
        only = {item for item in args.only.split(",") if item} or None
        results = acquire_sources(
            sources,
            raw_root=root / "data" / "raw",
            safety=safety,
            log_path=root / "logs" / "acquisition.jsonl",
            only=only,
        )
        print(json.dumps([{"id": row["manifest_id"], "status": row["status"], "bytes": row.get("bytes")} for row in results], indent=2))
        return 0 if any(row["status"] in {"downloaded_and_hashed", "already_present"} for row in results) else 1
    if args.command == "run":
        results_path = root / "logs" / "acquisition_results.json"
        acquisition = json.loads(results_path.read_text(encoding="utf-8"))["results"] if results_path.exists() else []
        outputs = run_experiments(root, acquisition)
        print(json.dumps(outputs, indent=2, default=str))
        return 0
    if args.command == "telemetry":
        summary = smoke(root / "reports" / "telemetry")
        print(json.dumps(summary, indent=2))
        return 0
    if args.command == "followups":
        from aia_research.followups import write_followup_artifacts

        written = write_followup_artifacts(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "proposed":
        from aia_research.proposed import write_proposed_results

        written = write_proposed_results(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "audit":
        from aia_research.audits import write_audit_artifacts

        written = write_audit_artifacts(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "discover":
        from aia_research.discovery import ensure_seed, load_registry

        ensure_seed(root)
        rows = [{"id": row["id"], "kind": row["kind"], "downloaded": row["downloaded"]} for row in load_registry(root)]
        print(json.dumps({"entries": rows, "network": "off"}, indent=2))
        return 0
    if args.command == "reference-models":
        from aia_research.reference_models import write_reference_results

        written = write_reference_results(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "capability-sequence":
        from aia_research.capability_experiments import write_capability_results
        from aia_research.inspections import write_inspections

        written = write_inspections(root)
        written.update(write_capability_results(root))
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "extend-experiments":
        from aia_research.extension import write_extension_results

        written = write_extension_results(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "condition-round":
        from aia_research.condition_round import write_condition_results

        written = write_condition_results(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "inhibition-round":
        from aia_research.condition_round import write_inhibition_result

        written = write_inhibition_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "baseline-round":
        from aia_research.baseline_round import write_baseline_results

        written = write_baseline_results(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "integrity-round":
        from aia_research.integrity_round import write_integrity_result

        written = write_integrity_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "combination-round":
        from aia_research.combination_round import write_combination_result

        written = write_combination_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "estimator-round":
        from aia_research.estimator_round import write_estimator_result

        written = write_estimator_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "commitment-round":
        from aia_research.commitment_round import write_commitment_result

        written = write_commitment_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "dependence-round":
        from aia_research.lane_dependence_round import write_dependence_result

        written = write_dependence_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "field-round":
        from aia_research.field_coupling_round import write_field_result

        written = write_field_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "diagnostic-round":
        from aia_research.diagnostic_round import write_diagnostic_result

        written = write_diagnostic_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "constructive-round":
        from aia_research.constructive_round import write_constructive_result

        written = write_constructive_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "adaptive-round":
        from aia_research.adaptive_round import write_adaptive_result

        written = write_adaptive_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "abstraction-round":
        from aia_research.abstraction_round import write_abstraction_result

        written = write_abstraction_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "integrated-round":
        from aia_research.integrated_round import write_integrated_result

        written = write_integrated_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "transfer-round":
        from aia_research.transfer_round import write_transfer_result

        written = write_transfer_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "evidence-round":
        from aia_research.evidence_round import write_evidence_result

        written = write_evidence_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "objective-round":
        from aia_research.objective_round import write_objective_result

        written = write_objective_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "capability-round":
        from aia_research.capability_round import write_capability_result

        written = write_capability_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "setpoint-round":
        from aia_research.setpoint_round import write_setpoint_result

        written = write_setpoint_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "sum-round":
        from aia_research.threshold_sum_round import write_threshold_sum_result

        written = write_threshold_sum_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "selection-round":
        from aia_research.operation_selection_round import write_operation_selection_result

        written = write_operation_selection_result(root)
        print(json.dumps(written, indent=2))
        return 0
    if args.command == "alpha-milestone":
        import sys

        prototype_path = str(root / "prototypes")
        if prototype_path not in sys.path:
            sys.path.insert(0, prototype_path)
        from architecture_alpha.milestone import run_comparison

        print(json.dumps(run_comparison(), indent=2))
        return 0
    if args.command == "milestone":
        write_inventory(root / "reports" / "host_inventory.json")
        manifest = load_manifest(
            root / "data" / "manifests" / "DATA_ACQUISITION_MANIFEST_v0.2.csv",
            root / "data" / "manifests" / "DATA_ACQUISITION_MANIFEST_v0.2.json",
        )
        issues = validate_manifest(manifest)
        if issues:
            raise SystemExit(f"manifest validation failed: {issues}")
        safety = _load_json(root / "configs" / "safety.json")
        sources = _load_json(root / "configs" / "resolved_sources.json")["sources"]
        acquisition = acquire_sources(
            sources,
            raw_root=root / "data" / "raw",
            safety=safety,
            log_path=root / "logs" / "acquisition.jsonl",
        )
        outputs = run_experiments(root, acquisition)
        summary = smoke(root / "reports" / "telemetry")
        print(json.dumps({"experiments": outputs, "telemetry_peak_rss_mb": summary["peak_process_rss_mb"]}, indent=2, default=str))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
