"""Predeclared comparisons for E226–E231.

Synthetic arms are labeled synthetic. They are not biological results.
"""

from __future__ import annotations

from typing import Any

import networkx as nx
import numpy as np


def e226_compare(trials: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare an explicit trial record with a duration-only flattened stream."""
    reserved = {"trial_id", "start_time", "stop_time"}
    label_keys = sorted({key for trial in trials for key in trial if key not in reserved})
    indexed = []
    flat = []
    for trial in trials:
        indexed.append(dict(trial))
        start = trial.get("start_time")
        stop = trial.get("stop_time")
        duration = None
        if start is not None and stop is not None:
            duration = float(stop) - float(start)
        flat.append({"duration": duration})
    starts = [trial.get("start_time") for trial in indexed]
    order_known = all(value is not None for value in starts)
    indexed_order_ok = bool(starts == sorted(starts)) if order_known else None
    label_present = bool(label_keys)
    indexed_label_fidelity = None
    if label_present:
        kept = 0
        for trial in indexed:
            if all(trial.get(key) is not None for key in label_keys):
                kept += 1
        indexed_label_fidelity = kept / len(indexed) if indexed else None
    flat_label_fidelity = 0.0 if label_present else None
    return {
        "trial_count": len(trials),
        "label_keys": label_keys,
        "boundary_retention": {
            "time_indexed": 1.0 if trials else None,
            "flattened": 0.0 if trials else None,
        },
        "time_indexed": {
            "trial_count_recovered": len(indexed),
            "temporal_order_preserved": indexed_order_ok,
            "label_fidelity": indexed_label_fidelity,
        },
        "flattened": {
            "trial_count_recovered": None,
            "temporal_order_preserved": None,
            "label_fidelity": flat_label_fidelity,
            "retained_fields": ["duration"],
        },
        "fidelity_advantage": (
            None
            if indexed_label_fidelity is None
            else indexed_label_fidelity - flat_label_fidelity
        ),
        "interpretation_rule": (
            "A fidelity advantage requires label_keys to exist in the source table. "
            "If they are absent, the comparison is inconclusive rather than a win."
        ),
    }


def _track_policy(seed: int, policy: str, steps: int = 40) -> dict[str, float]:
    rng = np.random.default_rng(seed)
    truth = 0.0
    sensor = 0.0
    estimate = 0.0
    uncertainty = 1.0
    errors = []
    observations = 0
    for _ in range(steps):
        truth = truth + float(rng.normal(0.0, 0.35))
        take_sample = True
        if policy == "value_of_information":
            take_sample = uncertainty > 0.45
        if take_sample:
            noise = 0.12 + 0.85 * abs(sensor - truth)
            observation = truth + float(rng.normal(0.0, noise))
            estimate = 0.65 * estimate + 0.35 * observation
            uncertainty = 0.55 * uncertainty + 0.45 * abs(observation - estimate)
            observations += 1
            if policy in {"feedback", "value_of_information"}:
                sensor = sensor + 0.7 * (estimate - sensor)
        else:
            uncertainty = min(2.5, uncertainty + 0.2)
        errors.append((estimate - truth) ** 2)
    rmse = float(np.sqrt(np.mean(errors)))
    return {"rmse": rmse, "observations": float(observations), "steps": float(steps)}


def e227_suite(seeds: list[int], steps: int = 40) -> dict[str, Any]:
    policies = ("passive", "feedback", "value_of_information")
    by_policy: dict[str, list[dict[str, float]]] = {name: [] for name in policies}
    for seed in seeds:
        for name in policies:
            by_policy[name].append(_track_policy(seed, name, steps=steps))
    summary = {}
    for name, rows in by_policy.items():
        rmse = np.array([row["rmse"] for row in rows])
        obs = np.array([row["observations"] for row in rows])
        summary[name] = {
            "rmse_mean": float(rmse.mean()),
            "rmse_std": float(rmse.std(ddof=1)) if len(rmse) > 1 else 0.0,
            "observations_mean": float(obs.mean()),
            "observations_std": float(obs.std(ddof=1)) if len(obs) > 1 else 0.0,
        }
    passive = np.array([row["rmse"] for row in by_policy["passive"]])
    feedback = np.array([row["rmse"] for row in by_policy["feedback"]])
    voi = np.array([row["rmse"] for row in by_policy["value_of_information"]])
    feedback_obs = np.array([row["observations"] for row in by_policy["feedback"]])
    voi_obs = np.array([row["observations"] for row in by_policy["value_of_information"]])
    return {
        "domain": "synthetic_1d_tracking",
        "seeds": seeds,
        "steps": steps,
        "summary": summary,
        "feedback_lower_rmse_than_passive_count": int(np.sum(feedback < passive)),
        "feedback_observation_count_le_passive": bool(np.all(feedback_obs <= steps)),
        "voi_fewer_observations_than_feedback_count": int(np.sum(voi_obs < feedback_obs)),
        "predeclared_rule": (
            "On this synthetic task, feedback supports the active-sensing hypothesis only if its mean RMSE "
            "is lower than passive sampling at the same step budget. Value-of-information supports a cost "
            "reduction only if its mean observation count is lower and its mean RMSE is not higher than feedback."
        ),
    }


def _agent_bits(rng: np.random.Generator, n_agents: int, groups: int, accuracy: float, bias_wrong_p: float) -> np.ndarray:
    private = rng.random(n_agents) < accuracy
    bits = private.astype(int)
    group_size = n_agents // groups
    for group in range(groups):
        if rng.random() < bias_wrong_p:
            start = group * group_size
            stop = n_agents if group == groups - 1 else (group + 1) * group_size
            bits[start:stop] = 1 - bits[start:stop]
    return bits


def e228_suite(seeds: list[int], n_agents: int = 12, groups: int = 3) -> dict[str, Any]:
    """Best option is coded 1. Correlated group-level bias is the confound."""
    rows = []
    for seed in seeds:
        rng = np.random.default_rng(seed)
        bits = _agent_bits(rng, n_agents, groups, accuracy=0.7, bias_wrong_p=0.45)
        sender = int(bits[0])
        broadcast_choice = sender
        messages_broadcast = 1
        dissent_broadcast = 0
        votes = list(bits.astype(int))
        messages_ack = 1 + n_agents
        ack_choice = int(np.sum(votes) > (n_agents / 2))
        dissent_ack = int(np.sum(np.array(votes) != ack_choice))
        group_votes = []
        group_size = n_agents // groups
        for group in range(groups):
            start = group * group_size
            stop = n_agents if group == groups - 1 else (group + 1) * group_size
            group_votes.append(int(np.sum(bits[start:stop]) > ((stop - start) / 2)))
        messages_quorum = groups
        if group_votes.count(1) >= 2:
            quorum_choice = 1
            abstain = 0
        elif group_votes.count(0) >= 2:
            quorum_choice = 0
            abstain = 0
        else:
            quorum_choice = None
            abstain = 1
        dissent_quorum = int(sum(vote != (quorum_choice if quorum_choice is not None else -1) for vote in group_votes))
        rows.append(
            {
                "broadcast_correct": int(broadcast_choice == 1),
                "broadcast_false_commit": int(broadcast_choice == 0),
                "broadcast_messages": messages_broadcast,
                "broadcast_dissent_retained": dissent_broadcast,
                "ack_correct": int(ack_choice == 1),
                "ack_false_commit": int(ack_choice == 0),
                "ack_messages": messages_ack,
                "ack_dissent_retained": dissent_ack,
                "quorum_correct": int(quorum_choice == 1),
                "quorum_false_commit": int(quorum_choice == 0),
                "quorum_abstain": abstain,
                "quorum_messages": messages_quorum,
                "quorum_dissent_retained": dissent_quorum,
            }
        )
    frame = {key: float(np.mean([row[key] for row in rows])) for key in rows[0]}
    return {
        "domain": "synthetic_receiver_policies",
        "seeds": seeds,
        "n_agents": n_agents,
        "independent_groups": groups,
        "means": frame,
        "empirical_honeybee_used": False,
        "predeclared_rule": (
            "Receiver-aware policies support the synthetic hypothesis only if false commits fall "
            "relative to sender-only broadcast without treating the honeybee workbook as this simulation."
        ),
    }


def e229_synthetic() -> dict[str, Any]:
    """Two controlled graphs. History is not assumed to win."""
    graph = nx.Graph()
    graph.add_edge(0, 1, weight=1)
    graph.add_edge(1, 2, weight=1)
    graph.add_edge(2, 3, weight=1)
    graph.add_edge(3, 4, weight=1)
    graph.add_edge(0, 4, weight=10)
    static_path = nx.shortest_path(graph, 0, 4, weight="weight")
    static_cost = nx.path_weight(graph, static_path, weight="weight")
    broken = graph.copy()
    broken.remove_edge(1, 2)
    broken.remove_edge(2, 3)

    def physical_cost(candidate: list[int], available: nx.Graph) -> float | None:
        for left, right in zip(candidate, candidate[1:]):
            if not available.has_edge(left, right):
                return None
        return float(nx.path_weight(available, candidate, weight="weight"))

    recomputed = nx.shortest_path(broken, 0, 4, weight="weight")
    history = broken.copy()
    for left, right in zip(static_path, static_path[1:]):
        if history.has_edge(left, right):
            history[left][right]["weight"] = 0.5
    history_path = nx.shortest_path(history, 0, 4, weight="weight")
    opened = broken.copy()
    opened.add_edge(0, 2, weight=1)
    opened.add_edge(2, 4, weight=1)
    recompute_new = nx.shortest_path(opened, 0, 4, weight="weight")
    history_only = nx.Graph()
    for left, right in zip(static_path, static_path[1:]):
        if broken.has_edge(left, right):
            history_only.add_edge(left, right, weight=1)
    history_only.add_edge(0, 4, weight=10)
    history_misses_new = nx.shortest_path(history_only, 0, 4, weight="weight")
    return {
        "domain": "synthetic_graph_perturbation",
        "scenario_broken_path": {
            "static_path": static_path,
            "static_cost_before": static_cost,
            "static_cost_after": physical_cost(static_path, broken),
            "recomputed_path": recomputed,
            "recomputed_physical_cost": physical_cost(recomputed, broken),
            "history_biased_path": history_path,
            "history_biased_physical_cost": physical_cost(history_path, broken),
        },
        "scenario_new_shortcut": {
            "recomputed_path": recompute_new,
            "recomputed_physical_cost": physical_cost(recompute_new, opened),
            "history_restricted_path": history_misses_new,
            "history_restricted_physical_cost": physical_cost(history_misses_new, opened),
        },
        "predeclared_rule": (
            "Time-varying recomputation supports the routing hypothesis on the broken-path scenario "
            "when its physical cost is finite and the frozen static path is not. "
            "Historical traces are a separate ablation and can miss a new shortcut."
        ),
    }


def _grid_graph(frame: np.ndarray, grid: int, quantile: float) -> nx.Graph:
    array = frame.astype(float)
    if array.ndim == 3:
        array = array.mean(axis=2)
    height, width = array.shape
    cell_h = max(1, height // grid)
    cell_w = max(1, width // grid)
    occupied = set()
    values = []
    coords = []
    for row in range(grid):
        for col in range(grid):
            block = array[row * cell_h : (row + 1) * cell_h, col * cell_w : (col + 1) * cell_w]
            if block.size == 0:
                continue
            values.append(float(block.mean()))
            coords.append((row, col))
    if not values:
        return nx.Graph()
    threshold = float(np.quantile(values, quantile))
    for (row, col), value in zip(coords, values):
        if value >= threshold:
            occupied.add((row, col))
    graph = nx.Graph()
    graph.add_nodes_from(occupied)
    for row, col in occupied:
        for neighbor in ((row + 1, col), (row, col + 1)):
            if neighbor in occupied:
                graph.add_edge((row, col), neighbor, weight=1)
    return graph


def _endpoints(graph: nx.Graph) -> tuple[tuple[int, int], tuple[int, int]] | None:
    if graph.number_of_nodes() < 2:
        return None
    nodes = list(graph.nodes)
    left = min(nodes, key=lambda item: (item[1], item[0]))
    right = max(nodes, key=lambda item: (item[1], item[0]))
    if left == right:
        return None
    return left, right


def _path_cost(graph: nx.Graph) -> dict[str, Any]:
    ends = _endpoints(graph)
    if ends is None:
        return {"connected": False, "cost": None, "path_length": None}
    try:
        path = nx.shortest_path(graph, ends[0], ends[1], weight="weight")
    except nx.NetworkXNoPath:
        return {"connected": False, "cost": None, "path_length": None, "endpoints": [list(ends[0]), list(ends[1])]}
    return {
        "connected": True,
        "cost": float(nx.path_weight(graph, path, weight="weight")),
        "path_length": len(path),
        "endpoints": [list(ends[0]), list(ends[1])],
    }


def e229_video(path: str, *, step: int, max_frames: int, grid: int, quantile: float) -> dict[str, Any]:
    import imageio.v3 as iio

    graphs = []
    kept = 0
    for index, frame in enumerate(iio.imiter(path)):
        if index % step:
            continue
        graphs.append(_grid_graph(np.asarray(frame), grid, quantile))
        kept += 1
        if kept >= max_frames:
            break
    if not graphs:
        return {"status": "failed", "reason": "no frames decoded"}
    costs = [_path_cost(graph) for graph in graphs]
    first = graphs[0]
    static_eval = []
    history_edges: set[tuple[tuple[int, int], tuple[int, int]]] = set()
    history_eval = []
    for graph in graphs:
        ends = _endpoints(graph)
        if ends is None or not first.has_node(ends[0]) or not first.has_node(ends[1]):
            static_eval.append({"connected": False, "cost": None})
        else:
            try:
                path_nodes = nx.shortest_path(first, ends[0], ends[1], weight="weight")
                frozen = all(graph.has_edge(a, b) for a, b in zip(path_nodes, path_nodes[1:]))
                static_eval.append(
                    {
                        "connected": frozen,
                        "cost": float(len(path_nodes) - 1) if frozen else None,
                    }
                )
            except nx.NetworkXNoPath:
                static_eval.append({"connected": False, "cost": None})
        biased = graph.copy()
        for left, right in graph.edges:
            key = tuple(sorted((left, right)))
            if key in history_edges:
                biased[left][right]["weight"] = 0.5
        history_eval.append(_path_cost(biased))
        for left, right in graph.edges:
            history_edges.add(tuple(sorted((left, right))))
    finite_recompute = [item["cost"] for item in costs if item["cost"] is not None]
    finite_static = [item["cost"] for item in static_eval if item["cost"] is not None]
    return {
        "status": "exploratory",
        "frames_used": kept,
        "frame_step": step,
        "grid": grid,
        "quantile": quantile,
        "extraction_fidelity_against_manual_labels": None,
        "extraction_fidelity_status": "unmeasured",
        "recomputed_finite_cost_count": len(finite_recompute),
        "static_finite_cost_count": len(finite_static),
        "recomputed_mean_cost": None if not finite_recompute else float(np.mean(finite_recompute)),
        "static_mean_cost": None if not finite_static else float(np.mean(finite_static)),
        "history_finite_cost_count": sum(item["cost"] is not None for item in history_eval),
        "node_count_first": int(graphs[0].number_of_nodes()),
        "node_count_last": int(graphs[-1].number_of_nodes()),
        "edge_count_first": int(graphs[0].number_of_edges()),
        "edge_count_last": int(graphs[-1].number_of_edges()),
        "note": "One clip and an unvalidated threshold graph. Not a multi-layout result.",
    }


def e231_audit(records: list[dict[str, Any]], train_idx: list[int], test_idx: list[int], unit_key: str) -> dict[str, Any]:
    def units(indices: list[int]) -> set[Any]:
        return {records[index][unit_key] for index in indices}

    overlap = units(train_idx) & units(test_idx)
    adjacent = []
    test_keys = {(records[index][unit_key], records[index].get("window")) for index in test_idx}
    for index in train_idx:
        unit = records[index][unit_key]
        window = records[index].get("window")
        if window is None:
            continue
        if (unit, window + 1) in test_keys or (unit, window - 1) in test_keys:
            adjacent.append({"unit": unit, "window": window})
    return {
        "unit_key": unit_key,
        "train_count": len(train_idx),
        "test_count": len(test_idx),
        "unit_overlap": sorted(overlap),
        "adjacent_window_leaks": adjacent,
        "passed": not overlap and not adjacent,
    }


def trials_from_nwb_table(columns: list[str], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep only fields that exist. Do not create phase names."""
    trials = []
    for index, row in enumerate(rows):
        trial = {"trial_id": row.get("id", index)}
        if "start_time" in columns:
            trial["start_time"] = row.get("start_time")
        if "stop_time" in columns:
            trial["stop_time"] = row.get("stop_time")
        for key, value in row.items():
            if key in {"id", "start_time", "stop_time"}:
                continue
            trial[key] = value
        trials.append(trial)
    return trials
