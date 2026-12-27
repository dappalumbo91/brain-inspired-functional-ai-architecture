"""Compare indexed Alpha 0.4 memory with the published v1.8 store.

Engineering measurement only. This module does not register an experiment,
assign an E-number, or write an experiment result file. It does not modify
``measurements.csv`` or ``hardware.csv`` from the v1.8 characterization.
"""

from __future__ import annotations

import csv
import gc
import json
import math
import os
import platform
import subprocess
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path
from statistics import median
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "prototypes"))

from architecture_alpha_0_4.fixture import (  # noqa: E402
    INVENTORY_QUERY,
    MATERIAL_QUERY,
    append_correction,
    append_initial,
    execute_projected,
    prepare_controller,
)
from architecture_alpha_0_4.project import project_controller_view  # noqa: E402
from architecture_alpha_0_4.store import (  # noqa: E402
    ENTITY,
    IN_BATCH_KEY,
    MASS_KEY,
    OBSERVATION,
    PROPERTY,
    EnvironmentStore,
    RecordDraft,
    derive_current,
)

OUT_DIR = Path(__file__).resolve().parent
V18 = "e0ed87e992ad822ec1e3fd991df660c2f337942f"
SIZES = (56, 560, 5_600, 56_000)
SOURCE = "source-fixture"
P95_MIN_SAMPLES = 10
FIELDS = (
    "implementation",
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

BASELINE_PROBE = r"""
import json
import time
from statistics import median

from architecture_alpha_0_4.fixture import append_correction, append_initial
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

SOURCE = "source-fixture"
SIZES = (56, 560, 5600, 56000)


def append_unrelated(store, index, walls):
    identity = f"extra-{index}"
    observation_id = f"obs-extra-{index}"
    drafts = (
        RecordDraft(
            record_id=observation_id,
            record_kind=OBSERVATION,
            source_id=SOURCE,
            observation_label="extra-observation",
            validity="current",
        ),
        RecordDraft(
            record_id=f"ent-extra-{index}",
            record_kind=ENTITY,
            source_id=SOURCE,
            observation_label="entity",
            validity="current",
            identity=identity,
        ),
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
        ),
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
        ),
    )
    for draft in drafts:
        started = time.perf_counter_ns()
        store.append(draft)
        walls.append((draft.record_kind, time.perf_counter_ns() - started))


def append_chain(store, step, previous_id, walls):
    observation_id = f"obs-chain-{step}"
    record_id = f"prop-chain-{step}"
    drafts = (
        RecordDraft(
            record_id=observation_id,
            record_kind=OBSERVATION,
            source_id=SOURCE,
            observation_label="load-correction",
            validity="current",
            supersedes=(previous_id,),
        ),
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
        ),
    )
    for draft in drafts:
        started = time.perf_counter_ns()
        store.append(draft)
        walls.append((draft.record_kind, time.perf_counter_ns() - started))
    return record_id


def grow(store, series, target, extra, previous, step, walls):
    if len(store.log()) == 0:
        if series == "unrelated_history":
            append_initial(store)
            append_correction(store)
        else:
            append_initial(store)
    while len(store.log()) < target:
        if series == "unrelated_history":
            append_unrelated(store, extra, walls)
            extra += 1
        elif len(store.log()) == 54:
            append_correction(store)
            previous = "prop-load-1-mass-next"
            step = 1
        else:
            previous = append_chain(store, step, previous, walls)
            step += 1
    return extra, previous, step


def main():
    if hasattr(EnvironmentStore, "current_state"):
        raise SystemExit("baseline imported the optimized store")
    rows = []
    for series in ("unrelated_history", "correction_history"):
        store = EnvironmentStore()
        extra = 0
        previous = "prop-load-1-mass"
        step = 0
        for target in SIZES:
            walls = []
            started = time.perf_counter_ns()
            extra, previous, step = grow(store, series, target, extra, previous, step, walls)
            build = time.perf_counter_ns() - started
            actual = len(store.log())
            rows.append(
                {
                    "series": series,
                    "target_records": target,
                    "actual_records": actual,
                    "operation": "construction",
                    "samples": 1,
                    "warmup": 0,
                    "median_wall_ns": build,
                    "walls": [build],
                    "note": "One construction window on the v1.8 store.",
                }
            )
            for kind, operation in (
                (None, "append"),
                (ENTITY, "entity_admission"),
                (PROPERTY, "property_admission"),
            ):
                chosen = [wall for item, wall in walls if kind is None or item == kind]
                if not chosen:
                    continue
                rows.append(
                    {
                        "series": series,
                        "target_records": target,
                        "actual_records": actual,
                        "operation": operation,
                        "samples": len(chosen),
                        "warmup": 0,
                        "walls": chosen,
                        "note": "Admission times from this construction window only.",
                    }
                )
            samples = 1 if series == "unrelated_history" and target >= 56000 else 10
            warmup = 0 if samples == 1 else 1
            cached = store.log()
            for _ in range(warmup):
                derive_current(cached)
            measured = []
            for _ in range(samples):
                t0 = time.perf_counter_ns()
                state = derive_current(cached)
                measured.append(time.perf_counter_ns() - t0)
            rows.append(
                {
                    "series": series,
                    "target_records": target,
                    "actual_records": actual,
                    "operation": "current_state_derivation",
                    "samples": samples,
                    "warmup": warmup,
                    "walls": measured,
                    "aux_value": len(state.identities),
                    "aux_unit": "identities",
                    "note": "Paired v1.8 derive_current on a log tuple built outside the timer.",
                }
            )
            print(f"baseline {series} {actual} derive_ns={measured[-1]}", flush=True)
    print("BASELINE_JSON:" + json.dumps(rows), flush=True)


if __name__ == "__main__":
    main()
"""


def _p95(values: list[int]) -> int | None:
    if len(values) < P95_MIN_SAMPLES:
        return None
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def _rss() -> int | None:
    try:
        import psutil
    except ImportError:
        return None
    return int(psutil.Process().memory_info().rss)


def _blank(value: Any) -> str:
    return "" if value is None else str(value)


class Table:
    def __init__(self) -> None:
        self.rows: list[dict[str, str]] = []

    def add(self, **fields: Any) -> None:
        row = {key: "" if value is None else str(value) for key, value in fields.items()}
        self.rows.append(row)
        print(
            f"{row.get('implementation', '')} {row.get('series', '')} "
            f"n={row.get('actual_records', '')} {row.get('operation', '')} "
            f"median_ns={row.get('median_wall_ns', '')}",
            flush=True,
        )

    def add_walls(
        self,
        *,
        implementation: str,
        series: str,
        target: int,
        actual: int,
        operation: str,
        walls: list[int],
        cpus: list[int] | None = None,
        warmup: int = 0,
        rss: int | None = None,
        baseline_rss: int | None = None,
        traced: tuple[int, int] | None = None,
        aux: int | None = None,
        aux_unit: str = "",
        note: str = "",
    ) -> None:
        self.add(
            implementation=implementation,
            series=series,
            target_records=target,
            actual_records=actual,
            operation=operation,
            samples=len(walls),
            warmup=warmup,
            median_wall_ns=int(median(walls)) if walls else None,
            p95_wall_ns=_p95(walls),
            min_wall_ns=min(walls) if walls else None,
            max_wall_ns=max(walls) if walls else None,
            median_cpu_ns=int(median(cpus)) if cpus else None,
            p95_cpu_ns=_p95(cpus or []),
            tracemalloc_current_bytes=None if traced is None else traced[0],
            tracemalloc_peak_bytes=None if traced is None else traced[1],
            rss_bytes=rss,
            rss_delta_from_baseline_bytes=None
            if rss is None or baseline_rss is None
            else rss - baseline_rss,
            aux_value=aux,
            aux_unit=aux_unit,
            note=note,
        )


def _repeat(call: Any, *, warmup: int, samples: int) -> tuple[list[int], list[int]]:
    for _ in range(warmup):
        call()
    walls: list[int] = []
    cpus: list[int] = []
    for _ in range(samples):
        cpu0 = time.process_time_ns()
        wall0 = time.perf_counter_ns()
        call()
        walls.append(time.perf_counter_ns() - wall0)
        cpus.append(time.process_time_ns() - cpu0)
    return walls, cpus


def _append_unrelated(store: EnvironmentStore, index: int, walls: list[tuple[str, int]]) -> None:
    identity = f"extra-{index}"
    observation_id = f"obs-extra-{index}"
    drafts = (
        RecordDraft(
            record_id=observation_id,
            record_kind=OBSERVATION,
            source_id=SOURCE,
            observation_label="extra-observation",
            validity="current",
        ),
        RecordDraft(
            record_id=f"ent-extra-{index}",
            record_kind=ENTITY,
            source_id=SOURCE,
            observation_label="entity",
            validity="current",
            identity=identity,
        ),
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
        ),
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
        ),
    )
    for draft in drafts:
        started = time.perf_counter_ns()
        store.append(draft)
        walls.append((draft.record_kind, time.perf_counter_ns() - started))


def _append_chain(
    store: EnvironmentStore,
    step: int,
    previous_id: str,
    walls: list[tuple[str, int]],
) -> str:
    observation_id = f"obs-chain-{step}"
    record_id = f"prop-chain-{step}"
    drafts = (
        RecordDraft(
            record_id=observation_id,
            record_kind=OBSERVATION,
            source_id=SOURCE,
            observation_label="load-correction",
            validity="current",
            supersedes=(previous_id,),
        ),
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
        ),
    )
    for draft in drafts:
        started = time.perf_counter_ns()
        store.append(draft)
        walls.append((draft.record_kind, time.perf_counter_ns() - started))
    return record_id


def _grow(
    store: EnvironmentStore,
    series: str,
    target: int,
    extra: int,
    previous: str,
    step: int,
    walls: list[tuple[str, int]],
) -> tuple[int, str, int]:
    if len(store.log()) == 0:
        if series == "unrelated_history":
            append_initial(store)
            append_correction(store)
        else:
            append_initial(store)
    while len(store.log()) < target:
        if series == "unrelated_history":
            _append_unrelated(store, extra, walls)
            extra += 1
        elif len(store.log()) == 54:
            append_correction(store)
            previous = "prop-load-1-mass-next"
            step = 1
        else:
            previous = _append_chain(store, step, previous, walls)
            step += 1
    return extra, previous, step


def _container_bytes(root: object, stop: set[int]) -> int:
    seen = set(stop)
    total = 0

    def add(obj: object) -> None:
        nonlocal total
        if obj is None or isinstance(obj, (str, int, float, bool)):
            return
        identity = id(obj)
        if identity in seen:
            return
        seen.add(identity)
        total += sys.getsizeof(obj)
        if isinstance(obj, dict):
            items = list(obj.items())
            for key, value in items:
                add(key)
                add(value)
            return
        if isinstance(obj, (list, tuple, set, frozenset)):
            for item in obj:
                add(item)
            return
        payload = getattr(obj, "__dict__", None)
        if isinstance(payload, dict):
            add(payload)
        slots = getattr(type(obj), "__slots__", ())
        if isinstance(slots, str):
            slots = (slots,)
        for name in slots:
            if name.startswith("__"):
                continue
            add(getattr(obj, name, None))

    add(root)
    return total


def _index_bytes(store: EnvironmentStore) -> int:
    stop = {id(record) for record in store._records}
    return _container_bytes(
        (
            store._index,
            store._by_kind,
            store._by_entity,
            store._entity_identities,
            store._entity_identity_order,
            store._requirement_ids,
            store._supersession,
            store._support,
        ),
        stop,
    )


def _cache_bytes(store: EnvironmentStore) -> int:
    state = store.current_state()
    stop = {id(record) for record in store._records}
    return _container_bytes(state, stop)


def _check_unrelated(store: EnvironmentStore) -> None:
    material = project_controller_view(store, MATERIAL_QUERY)
    masses = tuple(item["mass_kg"] for item in material.view["objects"])
    if masses != (2.0, 0.5, -0.5):
        raise SystemExit(f"material projection changed: {masses}")
    if store.get("prop-load-1-mass").value != 0.5:
        raise SystemExit("original mass record changed")
    prefix = tuple(record for record in store.log() if record.observation_order <= 54)
    historical = derive_current(prefix)
    payload = historical.identity("load-1")
    if payload is None or payload.mass_payloads != ((False, 0.5, "kilogram"),):
        raise SystemExit("historical prefix lost the original mass")
    store.verify_indexes()


def _profile_optimized(table: Table, baseline_rss: int | None, system: Any, evaluator: Any) -> None:
    for series in ("unrelated_history", "correction_history"):
        store = EnvironmentStore()
        extra = 0
        previous = "prop-load-1-mass"
        step = 0
        for target in SIZES:
            walls: list[tuple[str, int]] = []
            trace = target <= 560
            if trace:
                tracemalloc.start()
            started = time.perf_counter_ns()
            extra, previous, step = _grow(store, series, target, extra, previous, step, walls)
            build = time.perf_counter_ns() - started
            traced = None
            if trace:
                gc.collect()
                traced = tracemalloc.get_traced_memory()
                tracemalloc.stop()
            actual = len(store.log())
            rss = _rss()
            table.add_walls(
                implementation="optimized",
                series=series,
                target=target,
                actual=actual,
                operation="construction",
                walls=[build],
                warmup=0,
                rss=rss,
                baseline_rss=baseline_rss,
                traced=traced,
                note="One construction window on the indexed store. Traced bytes include records and indexes.",
            )
            for kind, operation, note in (
                (None, "append", "Every admission in this construction window."),
                (ENTITY, "entity_admission", "Entity-record admissions in this window."),
                (
                    PROPERTY,
                    "property_admission",
                    "Property admissions. Unrelated properties name a just-added entity. "
                    "Correction properties name load-1.",
                ),
            ):
                chosen = [wall for item, wall in walls if kind is None or item == kind]
                if not chosen:
                    continue
                table.add_walls(
                    implementation="optimized",
                    series=series,
                    target=target,
                    actual=actual,
                    operation=operation,
                    walls=chosen,
                    warmup=0,
                    rss=rss,
                    baseline_rss=baseline_rss,
                    note=note,
                )
            if series == "unrelated_history":
                _check_unrelated(store)
            cached = store.log()
            state_holder: dict[str, Any] = {}

            def derive_once(cached: tuple[Any, ...] = cached, holder: dict[str, Any] = state_holder) -> None:
                holder["state"] = derive_current(cached)

            derive_walls, derive_cpus = _repeat(derive_once, warmup=1, samples=10)
            identities = len(state_holder["state"].identities)
            table.add_walls(
                implementation="optimized",
                series=series,
                target=target,
                actual=actual,
                operation="current_state_derivation",
                walls=derive_walls,
                cpus=derive_cpus,
                warmup=1,
                rss=rss,
                baseline_rss=baseline_rss,
                aux=identities,
                aux_unit="identities",
                note="derive_current on a log tuple built outside the timer.",
            )
            store._state_cache = None

            def cached_state() -> None:
                store.current_state()

            warm_walls, warm_cpus = _repeat(cached_state, warmup=1, samples=10)
            table.add_walls(
                implementation="optimized",
                series=series,
                target=target,
                actual=actual,
                operation="current_state_cache_hit",
                walls=warm_walls,
                cpus=warm_cpus,
                warmup=1,
                rss=rss,
                baseline_rss=baseline_rss,
                note="Second and later current_state calls at the same log version.",
            )
            prefix = tuple(record for record in cached if record.observation_order <= 54)
            half = cached[: max(1, len(cached) // 2)]

            def derive_prefix(rows: tuple[Any, ...] = prefix) -> None:
                derive_current(rows)

            def derive_half(rows: tuple[Any, ...] = half) -> None:
                derive_current(rows)

            prefix_walls, prefix_cpus = _repeat(derive_prefix, warmup=1, samples=10)
            table.add_walls(
                implementation="optimized",
                series=series,
                target=target,
                actual=len(prefix),
                operation="historical_prefix_54",
                walls=prefix_walls,
                cpus=prefix_cpus,
                warmup=1,
                rss=rss,
                baseline_rss=baseline_rss,
                note="derive_current on the original observation_order <= 54 prefix.",
            )
            half_walls, half_cpus = _repeat(derive_half, warmup=1, samples=10)
            table.add_walls(
                implementation="optimized",
                series=series,
                target=target,
                actual=len(half),
                operation="historical_prefix_half",
                walls=half_walls,
                cpus=half_cpus,
                warmup=1,
                rss=rss,
                baseline_rss=baseline_rss,
                note="derive_current on the first half of the current log. Not the current-state cache.",
            )

            def cold_project() -> None:
                store._state_cache = None
                project_controller_view(store, MATERIAL_QUERY)

            def warm_project() -> None:
                project_controller_view(store, MATERIAL_QUERY)

            store.current_state()
            cold_walls, cold_cpus = _repeat(cold_project, warmup=1, samples=10)
            table.add_walls(
                implementation="optimized",
                series=series,
                target=target,
                actual=actual,
                operation="project_material_cold",
                walls=cold_walls,
                cpus=cold_cpus,
                warmup=1,
                rss=rss,
                baseline_rss=baseline_rss,
                note="One material projection after the derived-state cache is dropped.",
            )
            store.current_state()
            warm_project_walls, warm_project_cpus = _repeat(warm_project, warmup=1, samples=10)
            table.add_walls(
                implementation="optimized",
                series=series,
                target=target,
                actual=actual,
                operation="project_material_warm",
                walls=warm_project_walls,
                cpus=warm_project_cpus,
                warmup=1,
                rss=rss,
                baseline_rss=baseline_rss,
                note="One material projection when the current log version is already derived.",
            )

            def six_warm() -> None:
                for _ in range(6):
                    project_controller_view(store, MATERIAL_QUERY)

            store.current_state()
            six_walls, six_cpus = _repeat(six_warm, warmup=1, samples=10)
            table.add_walls(
                implementation="optimized",
                series=series,
                target=target,
                actual=actual,
                operation="project_material_warm_six",
                walls=six_walls,
                cpus=six_cpus,
                warmup=1,
                rss=rss,
                baseline_rss=baseline_rss,
                aux=6,
                aux_unit="projections",
                note="Six material projections at one log version, timed as one batch.",
            )

            def lookup() -> None:
                store.get("prop-load-1-mass")

            lookup_walls, lookup_cpus = _repeat(lookup, warmup=1, samples=30)
            table.add_walls(
                implementation="optimized",
                series=series,
                target=target,
                actual=actual,
                operation="record_retrieval",
                walls=lookup_walls,
                cpus=lookup_cpus,
                warmup=1,
                rss=rss,
                baseline_rss=baseline_rss,
                note="Record-id lookup of the original load-1 mass.",
            )
            views = (
                project_controller_view(store, INVENTORY_QUERY).view,
                project_controller_view(store, MATERIAL_QUERY).view,
            )

            def execute() -> None:
                execute_projected(system, evaluator, views)

            execute_walls, execute_cpus = _repeat(execute, warmup=1, samples=10)
            table.add_walls(
                implementation="optimized",
                series=series,
                target=target,
                actual=actual,
                operation="controller_execution",
                walls=execute_walls,
                cpus=execute_cpus,
                warmup=1,
                rss=rss,
                baseline_rss=baseline_rss,
                note="Audit, selection, planning, validation, and execution of two already projected views.",
            )

            def end_to_end() -> None:
                store._state_cache = None
                inventory = project_controller_view(store, INVENTORY_QUERY)
                material = project_controller_view(store, MATERIAL_QUERY)
                execute_projected(system, evaluator, (inventory.view, material.view))

            end_walls, end_cpus = _repeat(end_to_end, warmup=1, samples=10)
            table.add_walls(
                implementation="optimized",
                series=series,
                target=target,
                actual=actual,
                operation="end_to_end",
                walls=end_walls,
                cpus=end_cpus,
                warmup=1,
                rss=rss,
                baseline_rss=baseline_rss,
                note="Cold cache, then inventory and material projections share one derivation, then the controller runs.",
            )
            table.add(
                implementation="optimized",
                series=series,
                target_records=target,
                actual_records=actual,
                operation="index_container_bytes",
                samples=1,
                aux_value=_index_bytes(store),
                aux_unit="bytes",
                rss_bytes=rss,
                rss_delta_from_baseline_bytes=None
                if rss is None or baseline_rss is None
                else rss - baseline_rss,
                note="getsizeof of index containers. Record objects are excluded. This is not process RSS.",
            )
            table.add(
                implementation="optimized",
                series=series,
                target_records=target,
                actual_records=actual,
                operation="derived_cache_bytes",
                samples=1,
                aux_value=_cache_bytes(store),
                aux_unit="bytes",
                rss_bytes=rss,
                rss_delta_from_baseline_bytes=None
                if rss is None or baseline_rss is None
                else rss - baseline_rss,
                note="getsizeof of the cached CurrentState graph. Record objects are excluded. The store keeps one version.",
            )
        if series == "correction_history":
            _profile_propagation(table, store, baseline_rss, system, evaluator, target=len(store.log()), previous=previous, step=step)


def _profile_propagation(
    table: Table,
    store: EnvironmentStore,
    baseline_rss: int | None,
    system: Any,
    evaluator: Any,
    *,
    target: int,
    previous: str,
    step: int,
) -> None:
    groups: dict[str, list[int]] = {name: [] for name in ("append", "derive", "project", "execute")}
    inventory = project_controller_view(store, INVENTORY_QUERY).view
    for sample in range(10):
        walls: list[tuple[str, int]] = []
        started = time.perf_counter_ns()
        previous = _append_chain(store, step + sample, previous, walls)
        groups["append"].append(time.perf_counter_ns() - started)
        started = time.perf_counter_ns()
        derive_current(store.log())
        groups["derive"].append(time.perf_counter_ns() - started)
        started = time.perf_counter_ns()
        material = project_controller_view(store, MATERIAL_QUERY)
        groups["project"].append(time.perf_counter_ns() - started)
        started = time.perf_counter_ns()
        execute_projected(system, evaluator, (inventory, material.view))
        groups["execute"].append(time.perf_counter_ns() - started)
    rss = _rss()
    notes = {
        "append": "One further correction of load-1. The original record is not overwritten.",
        "derive": "derive_current after that correction, including log materialization.",
        "project": "Material projection after that correction. The cache misses because the version changed.",
        "execute": "Controller execution of the cached inventory view and the new material view.",
    }
    for name in ("append", "derive", "project", "execute"):
        table.add_walls(
            implementation="optimized",
            series="correction_propagation",
            target=target,
            actual=target,
            operation=f"correction_{name}",
            walls=groups[name],
            warmup=0,
            rss=rss,
            baseline_rss=baseline_rss,
            note=notes[name] + " Later samples see a slightly longer log.",
        )


def _baseline_rows(table: Table) -> None:
    work = Path(tempfile.gettempdir()) / f"alpha04-v18-{os.getpid()}"
    probe = work / "baseline_probe.py"
    try:
        subprocess.check_call(
            ["git", "worktree", "add", "--detach", str(work), V18],
            cwd=ROOT,
        )
        probe.write_text(BASELINE_PROBE, encoding="utf-8")
        env = os.environ.copy()
        env["PYTHONPATH"] = str(work / "prototypes")
        completed = subprocess.run(
            [sys.executable, str(probe)],
            cwd=work,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode != 0:
            raise SystemExit(completed.stderr[-4000:] or completed.stdout[-4000:])
        line = next(item for item in completed.stdout.splitlines() if item.startswith("BASELINE_JSON:"))
        payload = json.loads(line[len("BASELINE_JSON:") :])
    finally:
        subprocess.run(
            ["git", "worktree", "remove", "--force", str(work)],
            cwd=ROOT,
            check=False,
        )
    for item in payload:
        walls = [int(value) for value in item["walls"]]
        table.add_walls(
            implementation="v1.8_paired",
            series=item["series"],
            target=int(item["target_records"]),
            actual=int(item["actual_records"]),
            operation=item["operation"],
            walls=walls,
            warmup=int(item["warmup"]),
            aux=item.get("aux_value"),
            aux_unit=item.get("aux_unit") or "",
            note=item["note"] + " Same machine and workload shape. Not the stored v1.8 CSV.",
        )


def _hardware_rows() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []

    def add(item: str, value: str, note: str = "") -> None:
        rows.append({"item": item, "value": value, "note": note})

    add("python", sys.version.replace("\n", " "), "Interpreter used for the optimized measurements and the paired baseline.")
    add("platform", platform.platform(), "")
    add("v18_commit", V18, "Worktree used for the paired baseline store.")
    add(
        "implementation_uses_gpu",
        "no",
        "The profiled modules were imported without torch, cupy, or a CUDA runtime.",
    )
    commands = (
        ("cpu", "Get-CimInstance Win32_Processor | Select-Object -First 1 Name,NumberOfLogicalProcessors | ConvertTo-Json"),
        ("memory", "Get-CimInstance Win32_ComputerSystem | Select-Object TotalPhysicalMemory | ConvertTo-Json"),
        ("os", "Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber | ConvertTo-Json"),
        ("gpu_cim", "Get-CimInstance Win32_VideoController | Select-Object Name,AdapterRAM,DriverVersion | ConvertTo-Json"),
    )
    for item, command in commands:
        completed = subprocess.run(
            ["pwsh", "-NoProfile", "-Command", command],
            check=False,
            capture_output=True,
            text=True,
        )
        text = completed.stdout.strip() if completed.returncode == 0 else completed.stderr.strip()
        add(item, text, "CIM inventory. AdapterRAM is not discrete VRAM when nvidia-smi is present.")
    smi = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,memory.total,memory.used", "--format=csv,noheader"],
        check=False,
        capture_output=True,
        text=True,
    )
    if smi.returncode == 0:
        add("nvidia_smi", smi.stdout.strip(), "Observed at process start. This profile does not allocate GPU memory.")
    else:
        add("nvidia_smi", "unavailable", "nvidia-smi did not return a device. No GPU memory was allocated.")
    return rows


def main() -> None:
    hardware = _hardware_rows()
    with (OUT_DIR / "hardware_pr4.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=("item", "value", "note"))
        writer.writeheader()
        writer.writerows(hardware)
    system, evaluator, _retained = prepare_controller()
    gc.collect()
    baseline_rss = _rss()
    table = Table()
    table.add(
        implementation="optimized",
        series="process",
        target_records=0,
        actual_records=0,
        operation="interpreter_baseline",
        samples=1,
        rss_bytes=baseline_rss,
        rss_delta_from_baseline_bytes=0,
        note="Resident set after imports and frozen-procedure retention, before the profiled stores.",
    )
    _baseline_rows(table)
    _profile_optimized(table, baseline_rss, system, evaluator)
    with (OUT_DIR / "measurements_pr4.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in table.rows:
            writer.writerow({name: row.get(name, "") for name in FIELDS})
    print(f"rows={len(table.rows)}", flush=True)


if __name__ == "__main__":
    main()
