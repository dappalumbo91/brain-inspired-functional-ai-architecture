"""Profile the Alpha 0.4 store, projection, and existing controller.

Engineering characterization only. This module does not register an
experiment, assign an E-number, or write a result JSON file. It does not
change store, projection, or controller behavior.
"""

from __future__ import annotations

import copy
import csv
import gc
import math
import platform
import subprocess
import sys
import time
import tracemalloc
from pathlib import Path
from statistics import median
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "prototypes"))

from architecture_alpha.operation_selection import COUNT_NAME, SUM_NAME
from architecture_alpha_0_3.audit import audit_controller_view
from architecture_alpha_0_3.planning import (
    consider_later_view,
    execute_plan,
    plan_views,
    select_one,
    validate_plan,
)
from architecture_alpha_0_4.fixture import (
    BOTH_QUERY,
    INVENTORY_QUERY,
    MATERIAL_QUERY,
    MISSING_QUERY,
    STALE_QUERY,
    UNKNOWN_QUERY,
    append_correction,
    append_initial,
    execute_projected,
    prepare_controller,
)
from architecture_alpha_0_4.project import project_controller_view
from architecture_alpha_0_4.store import (
    ENTITY,
    IN_BATCH_KEY,
    MASS_KEY,
    OBSERVATION,
    PROPERTY,
    EnvironmentStore,
    RecordDraft,
    derive_current,
)


class TimedStore(EnvironmentStore):
    """Same admission rules. Each append records its own wall and process time."""

    def __init__(self) -> None:
        super().__init__()
        self.append_walls: list[int] = []
        self.append_cpus: list[int] = []

    def append(self, draft: RecordDraft):  # type: ignore[override]
        cpu_start = time.process_time_ns()
        wall_start = time.perf_counter_ns()
        record = super().append(draft)
        self.append_walls.append(time.perf_counter_ns() - wall_start)
        self.append_cpus.append(time.process_time_ns() - cpu_start)
        return record

    def take_appends(self) -> tuple[list[int], list[int]]:
        walls = self.append_walls
        cpus = self.append_cpus
        self.append_walls = []
        self.append_cpus = []
        return walls, cpus

OUT_DIR = Path(__file__).resolve().parent
SIZES = (56, 560, 5_600, 56_000)
BUILD_LIMIT_NS = 300_000_000_000
PROBE_SKIP_NS = 120_000_000_000
PREFIX_ORDER = 54
SOURCE = "source-fixture"
P95_MIN_SAMPLES = 10


def _rss() -> int | None:
    try:
        import psutil
    except ImportError:
        return None
    return int(psutil.Process().memory_info().rss)


def _p95(values: list[int]) -> int | None:
    if len(values) < P95_MIN_SAMPLES:
        return None
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def _blank(value: int | None) -> str:
    return "" if value is None else str(value)


class Table:
    def __init__(self) -> None:
        self.rows: list[dict[str, str]] = []

    def add(self, **fields: Any) -> None:
        row = {key: "" if value is None else str(value) for key, value in fields.items()}
        self.rows.append(row)
        print(
            f"{row.get('series', '')} n={row.get('actual_records', '')} "
            f"{row.get('operation', '')} median_ns={row.get('median_wall_ns', '')} "
            f"samples={row.get('samples', '')}",
            flush=True,
        )


def _timed(call: Callable[[], Any], *, warmup: int, samples: int) -> tuple[list[int], list[int]]:
    for _ in range(warmup):
        call()
    walls: list[int] = []
    cpus: list[int] = []
    for _ in range(samples):
        cpu_start = time.process_time_ns()
        wall_start = time.perf_counter_ns()
        call()
        wall_ns = time.perf_counter_ns() - wall_start
        cpu_ns = time.process_time_ns() - cpu_start
        walls.append(wall_ns)
        cpus.append(cpu_ns)
    return walls, cpus


def _trace(call: Callable[[], Any]) -> tuple[int, int]:
    tracemalloc.start()
    call()
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return current, peak


def _sample_plan(size: int) -> tuple[int, int]:
    if size <= 56:
        return 3, 30
    if size <= 560:
        return 2, 20
    if size <= 5_600:
        return 1, 10
    return 1, 5


def _record_times(
    table: Table,
    *,
    series: str,
    target: int,
    actual: int,
    operation: str,
    walls: list[int],
    cpus: list[int],
    warmup: int,
    rss: int | None,
    baseline_rss: int | None,
    traced: tuple[int, int] | None = None,
    aux: int | None = None,
    aux_unit: str = "",
    note: str = "",
) -> None:
    delta = None if rss is None or baseline_rss is None else rss - baseline_rss
    table.add(
        series=series,
        target_records=target,
        actual_records=actual,
        operation=operation,
        samples=len(walls),
        warmup=warmup,
        median_wall_ns=int(median(walls)) if walls else "",
        p95_wall_ns=_p95(walls),
        min_wall_ns=min(walls) if walls else "",
        max_wall_ns=max(walls) if walls else "",
        median_cpu_ns=int(median(cpus)) if cpus else "",
        p95_cpu_ns=_p95(cpus),
        tracemalloc_current_bytes=None if traced is None else traced[0],
        tracemalloc_peak_bytes=None if traced is None else traced[1],
        rss_bytes=rss,
        rss_delta_from_baseline_bytes=delta,
        aux_value=aux,
        aux_unit=aux_unit,
        note=note,
    )


def _append_unrelated(store: EnvironmentStore, index: int) -> None:
    identity = f"extra-{index}"
    observation_id = f"obs-extra-{index}"
    store.append(
        RecordDraft(
            record_id=observation_id,
            record_kind=OBSERVATION,
            source_id=SOURCE,
            observation_label="extra-observation",
            validity="current",
        )
    )
    store.append(
        RecordDraft(
            record_id=f"ent-extra-{index}",
            record_kind=ENTITY,
            source_id=SOURCE,
            observation_label="entity",
            validity="current",
            identity=identity,
        )
    )
    store.append(
        RecordDraft(
            record_id=f"prop-extra-{index}-batch",
            record_kind=PROPERTY,
            source_id=SOURCE,
            validity="current",
            observation_id=observation_id,
            entity_identity=identity,
            key=IN_BATCH_KEY,
            absence=False,
            value=True,
        )
    )
    store.append(
        RecordDraft(
            record_id=f"prop-extra-{index}-mass",
            record_kind=PROPERTY,
            source_id=SOURCE,
            validity="current",
            observation_id=observation_id,
            entity_identity=identity,
            key=MASS_KEY,
            absence=False,
            value=1.0,
            unit="kilogram",
        )
    )


def _append_chain(store: EnvironmentStore, step: int, previous_id: str) -> str:
    observation_id = f"obs-chain-{step}"
    record_id = f"prop-chain-{step}"
    store.append(
        RecordDraft(
            record_id=observation_id,
            record_kind=OBSERVATION,
            source_id=SOURCE,
            observation_label="load-correction",
            validity="current",
            supersedes=(previous_id,),
        )
    )
    store.append(
        RecordDraft(
            record_id=record_id,
            record_kind=PROPERTY,
            source_id=SOURCE,
            validity="current",
            supersedes=(previous_id,),
            observation_id=observation_id,
            entity_identity="load-1",
            key=MASS_KEY,
            absence=False,
            value=float(step + 2),
            unit="kilogram",
        )
    )
    return record_id


def _grow_unrelated(store: TimedStore, target: int, extra_index: int) -> tuple[int, int, bool]:
    started = time.perf_counter_ns()
    stopped = False
    if len(store.log()) == 0:
        append_initial(store)
        append_correction(store)
    while len(store.log()) < target:
        if time.perf_counter_ns() - started > BUILD_LIMIT_NS:
            stopped = True
            break
        _append_unrelated(store, extra_index)
        extra_index += 1
    return extra_index, time.perf_counter_ns() - started, stopped


def _grow_corrections(
    store: TimedStore,
    target: int,
    previous_id: str,
    step: int,
) -> tuple[str, int, int, bool]:
    started = time.perf_counter_ns()
    stopped = False
    if len(store.log()) == 0:
        append_initial(store)
    while len(store.log()) < target:
        if time.perf_counter_ns() - started > BUILD_LIMIT_NS:
            stopped = True
            break
        if len(store.log()) == 54:
            append_correction(store)
            previous_id = "prop-load-1-mass-next"
            step = 1
            continue
        previous_id = _append_chain(store, step, previous_id)
        step += 1
    return previous_id, step, time.perf_counter_ns() - started, stopped


def _check_view(series: str, store: EnvironmentStore, expected_mass: float) -> dict[str, Any]:
    material = project_controller_view(store, MATERIAL_QUERY)
    inventory = project_controller_view(store, INVENTORY_QUERY)
    missing = project_controller_view(store, MISSING_QUERY)
    stale = project_controller_view(store, STALE_QUERY)
    both = project_controller_view(store, BOTH_QUERY)
    unknown = project_controller_view(store, UNKNOWN_QUERY)
    masses = tuple(item["mass_kg"] for item in material.view["objects"])
    if masses != (expected_mass, 0.5, -0.5):
        raise SystemExit(f"{series} material projection changed shape: {masses}")
    if len(inventory.view["objects"]) != 8:
        raise SystemExit(f"{series} inventory projection changed width")
    if inventory.view["objects"][-1]["in_batch"] is not False:
        raise SystemExit(f"{series} held object changed batch flag")
    if missing.view["objects"][0]["mass_kg"] is not None:
        raise SystemExit(f"{series} missing mass was filled")
    if both.view["downstream"]["balances"][0]["quantity"] == both.view["downstream"]["balances"][1]["quantity"]:
        raise SystemExit(f"{series} contradictory requirements collapsed")
    choices = {
        "material": select_one(material.view),
        "inventory": select_one(inventory.view),
        "missing": select_one(missing.view),
        "stale": select_one(stale.view),
        "both": select_one(both.view),
        "unknown": select_one(unknown.view),
    }
    if choices["material"]["capability_key"] != SUM_NAME or choices["inventory"]["capability_key"] != COUNT_NAME:
        raise SystemExit(f"{series} controller selected a different capability")
    if choices["missing"]["decision"] != "abstain" or choices["stale"]["decision"] != "refuse":
        raise SystemExit(f"{series} adverse decisions were not preserved")
    if choices["both"]["decision"] != "abstain" or choices["unknown"]["decision"] != "abstain":
        raise SystemExit(f"{series} conflicting decisions were not preserved")
    return {
        "material": material,
        "inventory": inventory,
        "missing": missing,
        "stale": stale,
        "both": both,
        "unknown": unknown,
    }


def _measure_size(
    table: Table,
    *,
    series: str,
    target: int,
    store: EnvironmentStore,
    system: Any,
    evaluator: Any,
    baseline_rss: int | None,
    append_walls: list[int],
    append_cpus: list[int],
    build_wall_ns: int,
    build_traced: tuple[int, int] | None,
    scan_mode: str,
) -> None:
    actual = len(store.log())
    rss = _rss()
    _record_times(
        table,
        series=series,
        target=target,
        actual=actual,
        operation="store_construction_window",
        walls=[build_wall_ns],
        cpus=[sum(append_cpus)],
        warmup=0,
        rss=rss,
        baseline_rss=baseline_rss,
        traced=build_traced,
        aux=len(append_walls),
        aux_unit="appends",
        note="Wall time includes every admission in this growth window and no separate warm-up.",
    )
    if append_walls:
        added = len(append_walls)
        current = None if build_traced is None else build_traced[0]
        _record_times(
            table,
            series=series,
            target=target,
            actual=actual,
            operation="record_append",
            walls=append_walls,
            cpus=append_cpus,
            warmup=0,
            rss=rss,
            baseline_rss=baseline_rss,
            aux=None if current is None else current // added,
            aux_unit="python_bytes_per_append_window",
            note="Each sample is one admission while the log grows. There is no warm-up. The aux value divides traced Python bytes by appends when tracing was on.",
        )
    if actual != target:
        table.add(
            series=series,
            target_records=target,
            actual_records=actual,
            operation="stopped_early",
            samples=0,
            note="Construction reached the time limit before the target size. Larger sizes in this series were not measured.",
        )
        return

    warmup, samples = _sample_plan(actual)
    scan_warmup, scan_samples = (0, 1) if scan_mode == "once" else (warmup, samples)
    rss = _rss()

    def _run(
        operation: str,
        call: Callable[[], Any],
        *,
        note: str,
        trace: bool = False,
        aux: int | None = None,
        aux_unit: str = "",
        call_warmup: int | None = None,
        call_samples: int | None = None,
    ) -> None:
        used_warmup = warmup if call_warmup is None else call_warmup
        used_samples = samples if call_samples is None else call_samples
        walls, cpus = _timed(call, warmup=used_warmup, samples=used_samples)
        traced = _trace(call) if trace else None
        _record_times(
            table,
            series=series,
            target=target,
            actual=actual,
            operation=operation,
            walls=walls,
            cpus=cpus,
            warmup=used_warmup,
            rss=rss,
            baseline_rss=baseline_rss,
            traced=traced,
            aux=aux,
            aux_unit=aux_unit,
            note=note,
        )

    _run(
        "record_retrieval",
        lambda: store.get("prop-load-1-mass"),
        note="Single-record lookup through the store index. The original corrected record stays addressable.",
    )
    _run(
        "log_materialization",
        store.log,
        note="Copies the full admitted log into a tuple. This is the input to derivation and projection.",
        trace=True,
    )
    if scan_mode == "none":
        original = store.get("prop-load-1-mass")
        if original.value != 0.5:
            raise SystemExit(f"{series} original mass record is no longer addressable")
        table.add(
            series=series,
            target_records=target,
            actual_records=actual,
            operation="full_log_scans_skipped",
            samples=0,
            note="Derivation and projection were not repeated. The estimate from the previous measured size exceeded the scan limit.",
        )
        return

    expected = 2.0 if series == "unrelated_history" else _latest_correction_mass(store)
    views = _check_view(series, store, expected)
    cached_log = store.log()
    prefix = tuple(record for record in cached_log if record.observation_order <= PREFIX_ORDER)
    identity_count = len(derive_current(cached_log).identities)
    scan = {"call_warmup": scan_warmup, "call_samples": scan_samples}
    _run(
        "current_state_derivation",
        lambda: derive_current(cached_log),
        note="derive_current on a log tuple built outside the timer.",
        trace=True,
        aux=identity_count,
        aux_unit="identities",
        **scan,
    )
    _run(
        "current_state_from_store",
        lambda: derive_current(store.log()),
        note="Includes log materialization plus derive_current.",
        **scan,
    )
    _run(
        "historical_prefix_derivation",
        lambda: derive_current(prefix),
        note="derive_current on the cached observation_order <= 54 prefix.",
        trace=True,
        **scan,
    )
    _run(
        "historical_prefix_from_store",
        lambda: derive_current(
            tuple(record for record in store.log() if record.observation_order <= PREFIX_ORDER)
        ),
        note="Includes full log materialization, prefix filtering, and derive_current.",
        **scan,
    )
    _run(
        "project_inventory",
        lambda: project_controller_view(store, INVENTORY_QUERY),
        note="Public projection of the fixed inventory query.",
        trace=True,
        **scan,
    )
    material_trace = views["material"].trace
    _run(
        "project_material",
        lambda: project_controller_view(store, MATERIAL_QUERY),
        note="Public projection of the fixed material query.",
        trace=True,
        aux=len(material_trace.fields),
        aux_unit="trace_fields",
        **scan,
    )
    _run(
        "project_missing",
        lambda: project_controller_view(store, MISSING_QUERY),
        note="Projection that keeps an absent mass absent.",
        **scan,
    )
    _run(
        "project_stale",
        lambda: project_controller_view(store, STALE_QUERY),
        note="Projection of a requirement whose validity label is not current.",
        **scan,
    )
    _run(
        "project_contradictory",
        lambda: project_controller_view(store, BOTH_QUERY),
        note="Projection that names two different known requirement triples.",
        **scan,
    )
    _run(
        "project_unknown",
        lambda: project_controller_view(store, UNKNOWN_QUERY),
        note="Projection that names an unknown requirement triple.",
        **scan,
    )
    cited = sum(len(field.record_ids) for field in material_trace.fields)
    table.add(
        series=series,
        target_records=target,
        actual_records=actual,
        operation="projection_trace_size",
        samples=1,
        aux_value=cited,
        aux_unit="cited_record_ids",
        note=f"Material trace fields={len(material_trace.fields)}. This is a size, not a time.",
    )

    inventory_view = views["inventory"].view
    material_view = views["material"].view
    stale_view = views["stale"].view
    plan = plan_views((inventory_view, material_view))
    executed = execute_projected(system, evaluator, (inventory_view, material_view))["executed"]
    if executed["outcome"] != "executed":
        raise SystemExit(f"{series} controller did not execute the projected plan")
    stale_plan = plan_views((stale_view,))

    _run("controller_audit", lambda: audit_controller_view(material_view), note="Auditor on the projected material view. No scoring.")
    _run("controller_selection", lambda: select_one(material_view), note="Selection on the projected material view. The numeric result is not scored.")
    _run(
        "controller_plan",
        lambda: plan_views((inventory_view, material_view)),
        note="Plan construction in the fixture order: inventory view, then material view.",
    )
    _run(
        "controller_validation",
        lambda: validate_plan(system, plan, evaluator),
        note="Validation of the already built two-view plan. The procedure is not invoked.",
    )
    _run(
        "controller_execution",
        lambda: execute_plan(system, plan, evaluator),
        note="Execution of the already built plan. Expected outputs are not compared inside the timer.",
    )
    _run(
        "controller_review_supported",
        lambda: consider_later_view(system, executed, material_view),
        note="Later-view review for the same capability. This review does not execute.",
    )

    def review_stale() -> None:
        consider_later_view(system, copy.deepcopy(executed), stale_view)

    _run(
        "controller_review_stale",
        review_stale,
        note="Stale later view. Each sample deep-copies the executed record first, then reviews that copy. The copy keeps invalidation off the retained plan.",
    )
    _run(
        "controller_execute_stale_plan",
        lambda: execute_plan(system, stale_plan, evaluator),
        note="A one-view stale plan. The controller does not invoke a procedure.",
    )

    def end_to_end() -> None:
        projected_inventory = project_controller_view(store, INVENTORY_QUERY)
        projected_material = project_controller_view(store, MATERIAL_QUERY)
        execute_projected(system, evaluator, (projected_inventory.view, projected_material.view))

    _run(
        "end_to_end",
        end_to_end,
        note="Project inventory, project material, then audit, select, plan, validate, and execute. No expected-output scoring.",
        trace=True,
        **scan,
    )


def _latest_correction_mass(store: EnvironmentStore) -> float:
    state = derive_current(store.log())
    for identity in state.identities:
        if identity.identity == "load-1":
            payloads = [payload for payload in identity.mass_payloads if payload[0] is False and isinstance(payload[1], float)]
            if len(payloads) != 1:
                raise SystemExit("load-1 does not have one current mass payload")
            return payloads[0][1]
    raise SystemExit("load-1 is not in the derived state")


def _propagate(
    table: Table,
    *,
    store: EnvironmentStore,
    system: Any,
    evaluator: Any,
    baseline_rss: int | None,
    target: int,
    previous_id: str,
    step: int,
    samples: int | None = None,
) -> tuple[str, int]:
    inventory_view = project_controller_view(store, INVENTORY_QUERY).view
    if samples is None:
        samples = 5 if len(store.log()) <= 56 else 10
    groups = {"append": [], "derive": [], "project": [], "execute": []}
    cpu_groups = {"append": [], "derive": [], "project": [], "execute": []}
    start_records = len(store.log())
    for offset in range(samples):
        current_step = step + offset
        stages: list[tuple[str, Callable[[], None]]] = []
        holder: dict[str, Any] = {}

        def append_pair(current_step: int = current_step) -> None:
            holder["previous"] = _append_chain(store, current_step, holder["previous"])

        holder["previous"] = previous_id

        def derive_call() -> None:
            holder["state"] = derive_current(store.log())

        def project_call() -> None:
            holder["projected"] = project_controller_view(store, MATERIAL_QUERY)

        def execute_call() -> None:
            execute_projected(system, evaluator, (inventory_view, holder["projected"].view))

        calls = (
            ("append", append_pair),
            ("derive", derive_call),
            ("project", project_call),
            ("execute", execute_call),
        )
        for name, call in calls:
            cpu_start = time.process_time_ns()
            wall_start = time.perf_counter_ns()
            call()
            groups[name].append(time.perf_counter_ns() - wall_start)
            cpu_groups[name].append(time.process_time_ns() - cpu_start)
        projected_mass = holder["projected"].view["objects"][0]["mass_kg"]
        if projected_mass != float(current_step + 2):
            raise SystemExit("correction did not reach the new material projection")
        previous_id = holder["previous"]
    rss = _rss()
    notes = {
        "append": "Appends one correction observation and one replacement mass. The original record is not overwritten.",
        "derive": "Derives current state after that correction, including log materialization.",
        "project": "Projects the material query after that correction.",
        "execute": "Executes the cached inventory view and the new material view. The new sum is not scored inside the timer.",
    }
    for name in ("append", "derive", "project", "execute"):
        _record_times(
            table,
            series="correction_history",
            target=target,
            actual=start_records,
            operation=f"correction_{name}",
            walls=groups[name],
            cpus=cpu_groups[name],
            warmup=0,
            rss=rss,
            baseline_rss=baseline_rss,
            note=notes[name] + " Samples advance the same log, so later samples see a slightly longer history.",
        )
    return previous_id, step + samples


def _scan_mode(series: str, previous_probe: int | None, previous_size: int | None, target: int) -> tuple[str, int | None]:
    if previous_probe is None or previous_size is None or previous_size == 0:
        return "full", None
    ratio = target / previous_size
    predicted = int(previous_probe * ratio) if series == "correction_history" else int(previous_probe * ratio * ratio)
    if predicted > PROBE_SKIP_NS:
        return "none", predicted
    if predicted > 5_000_000_000:
        return "once", predicted
    return "full", predicted


def _profile_series(
    table: Table,
    *,
    series: str,
    system: Any,
    evaluator: Any,
    baseline_rss: int | None,
) -> None:
    store = TimedStore()
    previous_id = "prop-load-1-mass"
    chain_step = 0
    extra_index = 0
    previous_probe: int | None = None
    previous_size: int | None = None
    for target in SIZES:
        mode, predicted = _scan_mode(series, previous_probe, previous_size, target)
        if predicted is not None:
            table.add(
                series=series,
                target_records=target,
                actual_records=len(store.log()),
                operation="scale_gate",
                samples=0,
                aux_value=predicted,
                aux_unit="estimated_ns",
                note=(
                    "Estimate only, made before this size was scanned. "
                    "Unrelated history uses a quadratic identity-times-record model. "
                    "Correction history uses a linear record model. "
                    f"Selected scan mode: {mode}."
                ),
            )
        store.take_appends()
        use_trace = target <= 560
        if use_trace:
            tracemalloc.start()
        if series == "unrelated_history":
            extra_index, build_wall, stopped = _grow_unrelated(store, target, extra_index)
        else:
            previous_id, chain_step, build_wall, stopped = _grow_corrections(
                store, target, previous_id, chain_step
            )
        traced = None
        if use_trace:
            gc.collect()
            traced = tracemalloc.get_traced_memory()
            tracemalloc.stop()
        walls, cpus = store.take_appends()
        _measure_size(
            table,
            series=series,
            target=target,
            store=store,
            system=system,
            evaluator=evaluator,
            baseline_rss=baseline_rss,
            append_walls=walls,
            append_cpus=cpus,
            build_wall_ns=build_wall,
            build_traced=traced,
            scan_mode="none" if stopped else mode,
        )
        if stopped or len(store.log()) != target:
            return
        if series == "correction_history" and mode != "none":
            propagation_samples = 1 if mode == "once" else None
            previous_id, chain_step = _propagate(
                table,
                store=store,
                system=system,
                evaluator=evaluator,
                baseline_rss=baseline_rss,
                target=target,
                previous_id=previous_id,
                step=chain_step,
                samples=propagation_samples,
            )
        if mode != "none":
            cached = store.log()
            probe_start = time.perf_counter_ns()
            derive_current(cached)
            previous_probe = time.perf_counter_ns() - probe_start
            previous_size = len(cached)


def _hardware_rows() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []

    def add(item: str, value: str, note: str = "") -> None:
        rows.append({"item": item, "value": value, "note": note})

    add("python", sys.version.replace("\n", " "), "Interpreter used to run this profile.")
    add("platform", platform.platform(), "")
    add("implementation_uses_gpu", "no", "The profiled modules were imported without torch, cupy, or a CUDA runtime.")
    commands = (
        (
            "cpu",
            "Get-CimInstance Win32_Processor | Select-Object -First 1 Name,NumberOfLogicalProcessors | ConvertTo-Json",
        ),
        (
            "memory",
            "Get-CimInstance Win32_ComputerSystem | Select-Object TotalPhysicalMemory | ConvertTo-Json",
        ),
        (
            "os",
            "Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber | ConvertTo-Json",
        ),
        (
            "gpu_cim",
            "Get-CimInstance Win32_VideoController | Select-Object Name,AdapterRAM,DriverVersion | ConvertTo-Json",
        ),
    )
    for item, command in commands:
        completed = subprocess.run(
            ["pwsh", "-NoProfile", "-Command", command],
            check=False,
            capture_output=True,
            text=True,
        )
        text = completed.stdout.strip() if completed.returncode == 0 else completed.stderr.strip()
        add(item, text, "CIM inventory. AdapterRAM is not used as discrete VRAM when nvidia-smi is present.")
    smi = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,memory.total,memory.used", "--format=csv,noheader"],
        check=False,
        capture_output=True,
        text=True,
    )
    if smi.returncode == 0:
        add(
            "nvidia_smi",
            smi.stdout.strip(),
            "Device memory observed at process start. This profile does not allocate GPU memory.",
        )
    else:
        add("nvidia_smi", "unavailable", "nvidia-smi did not return a device. No GPU memory was allocated.")
    try:
        import importlib.metadata as metadata
    except ImportError:
        metadata = None  # type: ignore[assignment]
    for package in ("psutil", "pytest", "numpy"):
        if metadata is None:
            break
        try:
            add(f"package_{package}", metadata.version(package), "")
        except metadata.PackageNotFoundError:
            add(f"package_{package}", "not installed", "")
    return rows


def main() -> None:
    hardware = _hardware_rows()
    with (OUT_DIR / "hardware.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=("item", "value", "note"))
        writer.writeheader()
        writer.writerows(hardware)
    system, evaluator, _retained = prepare_controller()
    gc.collect()
    baseline = _rss()
    table = Table()
    table.add(
        series="process",
        target_records=0,
        actual_records=0,
        operation="interpreter_baseline",
        samples=1,
        rss_bytes=baseline,
        rss_delta_from_baseline_bytes=0,
        note="Resident set after imports and frozen-procedure retention, before any environmental store.",
    )
    _profile_series(table, series="unrelated_history", system=system, evaluator=evaluator, baseline_rss=baseline)
    _profile_series(table, series="correction_history", system=system, evaluator=evaluator, baseline_rss=baseline)
    fieldnames = (
        "series",
        "target_records",
        "actual_records",
        "operation",
        "samples",
        "warmup",
        "median_wall_ns",
        "p95_wall_ns",
        "min_wall_ns",
        "max_wall_ns",
        "median_cpu_ns",
        "p95_cpu_ns",
        "tracemalloc_current_bytes",
        "tracemalloc_peak_bytes",
        "rss_bytes",
        "rss_delta_from_baseline_bytes",
        "aux_value",
        "aux_unit",
        "note",
    )
    with (OUT_DIR / "measurements.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in table.rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})
    print(f"rows={len(table.rows)}", flush=True)


if __name__ == "__main__":
    main()
