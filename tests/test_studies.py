from aia_research.nwb_adapter import inspect_failure_cases
from aia_research.studies import e226_compare, e227_suite, e228_suite, e229_synthetic, e231_audit


def test_e226_flattened_drops_labels() -> None:
    trials = [
        {"trial_id": 0, "start_time": 0.0, "stop_time": 1.0, "phase": "encode"},
        {"trial_id": 1, "start_time": 2.0, "stop_time": 3.0, "phase": "probe"},
    ]
    result = e226_compare(trials)
    assert result["time_indexed"]["label_fidelity"] == 1.0
    assert result["flattened"]["label_fidelity"] == 0.0
    assert result["fidelity_advantage"] == 1.0
    assert result["boundary_retention"]["flattened"] == 0.0
    assert result["time_indexed"]["temporal_order_preserved"] is True


def test_e226_without_labels_is_inconclusive() -> None:
    result = e226_compare([{"trial_id": 0, "start_time": 0.0, "stop_time": 1.0}])
    assert result["label_keys"] == []
    assert result["fidelity_advantage"] is None


def test_e229_static_path_breaks() -> None:
    result = e229_synthetic()
    broken = result["scenario_broken_path"]
    assert broken["static_cost_after"] is None
    assert broken["recomputed_physical_cost"] == 10
    new = result["scenario_new_shortcut"]
    assert new["recomputed_physical_cost"] < new["history_restricted_physical_cost"]


def test_e231_detector() -> None:
    records = [
        {"unit": "s1", "window": 0},
        {"unit": "s1", "window": 1},
        {"unit": "s2", "window": 0},
        {"unit": "s2", "window": 1},
    ]
    leaky = e231_audit(records, [0, 2], [1, 3], "unit")
    clean = e231_audit(records, [0, 1], [2, 3], "unit")
    assert leaky["passed"] is False
    assert clean["passed"] is True


def test_synthetic_suites_return_required_fields() -> None:
    sensing = e227_suite([0, 1], steps=10)
    comms = e228_suite([0, 1], n_agents=6, groups=3)
    assert "passive" in sensing["summary"]
    assert sensing["summary"]["passive"]["observations_mean"] == 10
    assert "broadcast_false_commit" in comms["means"]
    assert comms["empirical_honeybee_used"] is False


def test_chara_header_rate(tmp_path) -> None:
    from aia_research.signals import _parse_numeric_text

    sample = tmp_path / "trace.txt"
    sample.write_text("Voltage, Run #1\nTime ( s )\tVoltage ( V )\n0.0000\t0.245\n0.0100\t0.245\n0.0200\t0.250\n", encoding="utf-8")
    parsed = _parse_numeric_text(sample)
    assert parsed["sample_rate_status"] == "from_time_header"
    assert parsed["sample_rate_hz"] == 100.0
    assert parsed["value_unit"] == "V"
    comma = tmp_path / "comma.txt"
    comma.write_text("0\t0,277\t0,273\n0,02\t0,278\t0,273\n0,04\t0,277\t0,273\n", encoding="utf-8")
    other = _parse_numeric_text(comma)
    assert other["sample_rate_hz"] is None
    assert other["row_count"] == 3
    assert other["numeric_columns"][0]["max"] == 0.04


def test_nwb_failure_cases(tmp_path) -> None:
    results = inspect_failure_cases(tmp_path)
    assert {item["case"] for item in results} == {
        "not_hdf5",
        "minimal_without_subject_or_trials",
        "truncated",
        "nonmonotonic_timestamps",
    }
    assert all(item["passed"] for item in results)
