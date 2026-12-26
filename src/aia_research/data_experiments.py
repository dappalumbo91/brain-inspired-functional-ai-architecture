"""E236 and E237. The reading rules are fixed before either result is written.

E236 asks whether the Physarum lane workbook and the scripts shipped with it
identify a graph. Angular neighbors in the mask script are chip geometry.
The README names a solution-lane partition. Neither of those is an edge list.
No route is computed. E229 is not rescored.

E237 states the Chara interpretation rules before any count. The overview's
published example is the only voltage arithmetic. Files without a Time (s)
header stay unresolved. Stored voltages are not rewritten. No event threshold
is invented, so the event count is null.
"""

from __future__ import annotations

import io
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from aia_research.hashing import sha256_file
from aia_research.signals import inspect_chara_zip

D19_MEMBER_README = "Image_processing_and_Lane_states_extraction-mainF/README.md"
D19_MEMBER_MASK = "Image_processing_and_Lane_states_extraction-mainF/Virtual_mask_and_roi_extraction.py"
D19_MEMBER_XVK = "Image_processing_and_Lane_states_extraction-mainF/XVk_extraction.py"
D19_MEMBER_TABLE = "Image_processing_and_Lane_states_extraction-mainF/Output/XVK_N_8_13_110622.xlsx"
D19_EXPECTED_SHA = "8476b128a36a88335bf9fbc4c3474d125c79a8c17706d58db5dbd4860ff4eb83"
TIME_COLUMN = "Time (in sec)"

D04_EXPECTED_SHA = "935b7d07ef4b19b9e3386b95e96d08c90557e4a07d0b7a736af7d5ea3396f1db"
STATED_SECONDS_EXPECTED = 160
UNRESOLVED_EXPECTED = 14
KCL_OFFSET_MV = 90
MEASURED_EXAMPLE_MV = 270
CLASSICAL_EXAMPLE_MV = -180
EVENT_RULE = (
    "The overview does not state a threshold, a width, or a derivative. "
    "No event count is produced. The 14 traces without a Time (s) header stay unresolved. "
    "Stored voltages are not rewritten."
)


def classical_membrane_mV(measured_mV: float, offset_mV: float = KCL_OFFSET_MV) -> float:
    """Apply the overview's published example identity. Do not apply it to stored files."""
    return -measured_mV + offset_mV


def _read_member(archive: zipfile.ZipFile, name: str) -> str:
    return archive.read(name).decode("utf-8", "replace")


def _solution_lanes(readme: str) -> list[str]:
    lines = readme.splitlines()
    for index, line in enumerate(lines):
        if "solution corresponds to the following lanes" in line.lower():
            for follower in lines[index + 1 :]:
                if follower.strip():
                    return [part.strip() for part in follower.split(",") if part.strip()]
    return []


def _snippet(text: str, token: str, width: int = 80) -> str | None:
    folded = text.lower()
    at = folded.find(token.lower())
    if at < 0:
        return None
    return " ".join(text[max(0, at - width) : at + width].split())


def e236_suite(root: Path) -> dict[str, Any]:
    root = Path(root)
    zip_path = root / "data" / "raw" / "D19" / "Image_processing_and_Lane_states_extraction-main.zip"
    e229 = root / "experiments" / "E229" / "result.json"
    e229_before = e229.read_bytes() if e229.exists() else None
    digest = sha256_file(zip_path)
    with zipfile.ZipFile(zip_path) as archive:
        readme = _read_member(archive, D19_MEMBER_README)
        mask = _read_member(archive, D19_MEMBER_MASK)
        xvk = _read_member(archive, D19_MEMBER_XVK)
        table_bytes = archive.read(D19_MEMBER_TABLE)
    frame = pd.read_excel(io.BytesIO(table_bytes), engine="openpyxl")
    lanes = _solution_lanes(readme)
    columns = [str(column) for column in frame.columns]
    lane_columns = [column for column in columns if column != TIME_COLUMN]
    time = pd.to_numeric(frame[TIME_COLUMN], errors="coerce") if TIME_COLUMN in frame.columns else pd.Series(dtype=float)
    deltas = np.diff(time.to_numpy(dtype=float)) if len(time) else np.array([])
    time_min = float(time.min()) if len(time) else None
    time_max = float(time.max()) if len(time) else None
    row_count = int(len(frame))
    formula_end = None if time_min is None else time_min + 6.0 * (row_count - 1)
    step_ok = bool(len(deltas) and np.all(deltas == 6))
    formula_ok = bool(time_max is not None and formula_end is not None and time_max == formula_end and time_min == 1.0)
    names_are_columns = bool(lanes) and set(lanes).issubset(set(lane_columns))
    graph_tokens = ("networkx", "nx.graph", "adjacency_matrix", "edge_list")
    sources = mask + "\n" + xvk
    graph_library = any(token in sources.lower() for token in graph_tokens)
    script_time = "TIME_START = 1" in xvk and "TIME_STEP = 6" in xvk and "NUM_LANES = 64" in xvk
    radial = "CIRCLE_RADIUS" in mask and "NUM_LANES" in mask
    values = frame[lane_columns].to_numpy(dtype=float) if lane_columns else np.empty((0, 0))
    if names_are_columns and values.size:
        solution_mean = float(np.mean(frame[lanes].to_numpy(dtype=float)))
        others = [column for column in lane_columns if column not in set(lanes)]
        other_mean = float(np.mean(frame[others].to_numpy(dtype=float))) if others else None
    else:
        solution_mean = None
        other_mean = None
    e229_after = e229.read_bytes() if e229.exists() else None
    graph_identified = False
    route_computed = False
    h_sources = (
        digest == D19_EXPECTED_SHA
        and names_are_columns
        and len(lanes) == 8
        and script_time
        and radial
        and not graph_library
    )
    h_time = bool(step_ok and formula_ok and len(lane_columns) == 64)
    h_graph = graph_identified is False and route_computed is False and e229_before == e229_after
    hypotheses = {
        "H1_scripts_name_a_partition_and_do_not_build_a_graph": {
            "supported": h_sources,
            "evidence_label": "implementation_verification",
            "rule": "The zip hash matches the acquisition record. The README names eight solution lanes and those names are columns. The extraction script sets time start 1, step 6, and 64 lanes. The mask script sets a circle radius. Neither script contains a graph-library or edge-list token.",
        },
        "H2_the_table_time_grid_matches_the_script": {
            "supported": h_time,
            "evidence_label": "implementation_verification",
            "rule": "The time column starts at 1, every step is 6, the last time equals 1 + 6 * (rows - 1), and there are 64 lane columns.",
        },
        "H3_no_route_is_computed": {
            "supported": h_graph,
            "evidence_label": "implementation_verification",
            "rule": "graph_identified stays false, route_computed stays false, and the E229 result bytes stay as they were. Angular ROI geometry and the word TSP in the mask docstring are not an adjacency list.",
        },
    }
    verified = all(item["supported"] for item in hypotheses.values())
    return {
        "experiment_id": "E236",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "replaces_e229_scores": False,
        "parameters_adjusted_after_results": False,
        "graph_identified": graph_identified,
        "route_computed": route_computed,
        "graph_question_answer": "no_edge_list",
        "evidence_labels": {
            "implementation_verification": "established" if verified else "not_established",
            "synthetic_mechanism_evidence": "not_claimed",
            "biological_correspondence": "not_established",
            "architectural_evidence": "not_established",
        },
        "source": {
            "zip_sha256": digest,
            "expected_sha256": D19_EXPECTED_SHA,
            "table_member": D19_MEMBER_TABLE,
            "rows": row_count,
            "time_column": TIME_COLUMN if TIME_COLUMN in frame.columns else None,
            "time_min_s": time_min,
            "time_max_s": time_max,
            "lane_columns": len(lane_columns),
            "value_min": None if values.size == 0 else float(np.min(values)),
            "value_max": None if values.size == 0 else float(np.max(values)),
            "solution_lanes": lanes,
            "solution_lanes_are_columns": names_are_columns,
            "readme_order_is_a_tour": False,
            "readme_statement": "Treat the named lanes as solution lanes and the remaining lanes as non-solution lanes. The file does not list edges.",
            "tsp_string_in_mask_docstring": _snippet(mask, "tsp"),
            "radial_roi_constants_present": radial,
            "graph_library_present": graph_library,
            "script_time_constants_present": script_time,
        },
        "descriptive_not_a_criterion": {
            "note": "Mean XVk over the README partition versus the other columns. The README does not define a higher value as a recovered tour. These means do not select a route.",
            "solution_lane_mean": solution_mean,
            "other_lane_mean": other_mean,
        },
        "hypotheses": hypotheses,
        "e229_result_unchanged": e229_before == e229_after,
    }


def e237_suite(root: Path) -> dict[str, Any]:
    root = Path(root)
    zip_path = root / "data" / "raw" / "D04" / "1_raw_data.zip"
    overview_path = root / "experiments" / "D04" / "overview_text_sample.json"
    before = sha256_file(zip_path)
    overview = json_text(overview_path)
    folded = "".join(character.lower() for character in overview if character.isalnum())
    tokens = {token: token in folded for token in ("inverted", "kcl", "90", "270", "180")}
    example = classical_membrane_mV(MEASURED_EXAMPLE_MV)
    with tempfile.TemporaryDirectory(prefix="e237-chara-") as staging:
        report = inspect_chara_zip(zip_path, Path(staging))
    after = sha256_file(zip_path)
    tables = [entry for entry in report.get("files", []) if "table" in entry]
    stated = [entry for entry in tables if entry["table"].get("sample_rate_status") == "from_time_header"]
    absent = [entry for entry in tables if entry["table"].get("sample_rate_status") == "absent"]
    unresolved_names = [entry["name"] for entry in absent]
    rates_only_from_header = all(entry["table"].get("sample_rate_hz") is not None for entry in stated)
    absent_have_no_rate = all(entry["table"].get("sample_rate_status") == "absent" for entry in absent)
    h_calibration = example == CLASSICAL_EXAMPLE_MV and all(tokens.values())
    h_timing = len(stated) == STATED_SECONDS_EXPECTED and len(absent) == UNRESOLVED_EXPECTED and rates_only_from_header and absent_have_no_rate
    h_events = before == after == D04_EXPECTED_SHA and example == CLASSICAL_EXAMPLE_MV
    hypotheses = {
        "H1_published_calibration_example": {
            "supported": h_calibration,
            "evidence_label": "implementation_verification",
            "rule": "The extracted overview says the sign is inverted and a KCl offset of about 90 mV is present. The only arithmetic is the published example: a measured +270 mV corresponds to -270 + 90 = -180 mV. Stored files are not converted.",
        },
        "H2_sample_rate_only_from_a_time_header": {
            "supported": h_timing,
            "evidence_label": "implementation_verification",
            "rule": "160 tables whose header supports Time (s) receive a rate. 14 tables without that header do not. No rate is assigned to the unresolved files.",
        },
        "H3_no_event_count_and_the_zip_is_unchanged": {
            "supported": h_events and EVENT_RULE.startswith("The overview does not state a threshold"),
            "evidence_label": "implementation_verification",
            "rule": "event_count is null because the overview states no threshold, width, or derivative. The zip hash matches the acquisition record before and after the inspection.",
        },
    }
    verified = all(item["supported"] for item in hypotheses.values())
    return {
        "experiment_id": "E237",
        "status": "executed_not_accepted",
        "accepted_as_architecture": False,
        "parameters_adjusted_after_results": False,
        "event_rule": EVENT_RULE,
        "event_count": None,
        "zip_sha256_before": before,
        "zip_sha256_after": after,
        "zip_unchanged": before == after,
        "expected_sha256": D04_EXPECTED_SHA,
        "calibration_example": {
            "measured_mV": MEASURED_EXAMPLE_MV,
            "offset_mV": KCL_OFFSET_MV,
            "identity": "classical_mV = -measured_mV + 90",
            "classical_mV": example,
            "overview_tokens_present": tokens,
            "applied_to_stored_files": False,
        },
        "files_with_stated_seconds": len(stated),
        "files_without_time_header": len(absent),
        "unresolved_files": unresolved_names,
        "sample_rate_hz_median_of_stated": report.get("sample_rate_hz"),
        "sample_rate_status": report.get("sample_rate_status"),
        "evidence_labels": {
            "implementation_verification": "established" if verified else "not_established",
            "synthetic_mechanism_evidence": "not_claimed",
            "biological_correspondence": "not_established",
            "architectural_evidence": "not_established",
        },
        "hypotheses": hypotheses,
    }


def json_text(path: Path) -> str:
    import json

    payload = json.loads(path.read_text(encoding="utf-8"))
    pages = payload.get("pages_extracted", [])
    return "\n".join(page.get("text", "") for page in pages)
