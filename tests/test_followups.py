from pathlib import Path

import numpy as np
import pandas as pd

from aia_research.followups import (
    PROBE_RMSE_LIMIT,
    analyze_honeybee_workbook,
    assert_scored_files_match,
    column_roles,
    decide_from_bits,
    diagnose_e228,
    diagnose_voi,
    probe_succeeds,
    run_voi_probes,
    sample_decision_c,
)


def test_probe_c_uses_threshold_cost_and_wait() -> None:
    assert sample_decision_c(0.50, 0) is False
    assert sample_decision_c(0.10, 1) is False
    assert sample_decision_c(0.50, 2) is True
    assert sample_decision_c(0.10, 2) is True
    assert sample_decision_c(1.0, 0) is True


def test_probe_success_rule_is_closed() -> None:
    assert probe_succeeds(PROBE_RMSE_LIMIT, 39) is True
    assert probe_succeeds(PROBE_RMSE_LIMIT + 1e-9, 39) is False
    assert probe_succeeds(0.1, 40) is False


def test_acknowledgement_tie_is_coded_as_the_wrong_option() -> None:
    bits = np.array([1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0])
    decision = decide_from_bits(bits, 3)
    assert decision["ack_tie"] is True
    assert decision["ack_choice"] == 0
    assert decision["groups"][1]["sum"] == 2
    assert decision["groups"][1]["tie"] is True
    assert decision["groups"][1]["vote"] == 0


def test_odd_count_has_no_tie() -> None:
    below = decide_from_bits(np.array([1] * 7 + [0] * 8), 3)
    above = decide_from_bits(np.array([1] * 8 + [0] * 7), 3)
    assert below["ack_tie"] is False
    assert below["ack_choice"] == 0
    assert above["ack_choice"] == 1


def test_voi_trace_matches_scored_function() -> None:
    traced = diagnose_voi([0, 1, 2], steps=15)
    assert traced["trace_matches_scored_function"] is True
    assert traced["aggregate"]["sensor_frozen_on_every_skip"] is True


def test_e228_replay_matches_scored_suite() -> None:
    report = diagnose_e228(list(range(40)))
    assert report["replay_matches_scored_means"] is True
    assert report["empirical_honeybee_used"] is False
    assert report["ablation_bias_off"]["adopted"] is False
    assert report["ablation_odd_groups"]["adopted"] is False


def test_probes_do_not_replace_the_scored_arm() -> None:
    report = run_voi_probes([0, 1], steps=8)
    assert report["iteration"] == "not_performed"
    assert all(item["replaces_scored_voi"] is False for item in report["probes"])


def test_column_roles_do_not_invent_a_nest_site() -> None:
    assert column_roles("Distance (m)") == []
    assert "recruitment" in column_roles("Number of dance followers")
    assert "signaling" in column_roles("Waggle run durations (ms)")
    assert column_roles("nest site choice") == ["nest_site_selection"]


def test_fixture_keeps_colony_conflicts_unresolved(tmp_path: Path) -> None:
    path = tmp_path / "bees.xlsx"
    with pd.ExcelWriter(path) as writer:
        pd.DataFrame(
            {
                "Experiment": [1, None],
                "Description": ["Altering total audience", None],
                "Colonies used": ["A", "B"],
                "Number of bees used in this experiment ": [24, 24],
            }
        ).to_excel(writer, sheet_name="Sample sizes table", index=False)
        pd.DataFrame(
            {
                "Colony": ["A"],
                "Bee ID": ["only-one"],
                "Waggle run durations (ms)": [10.0],
            }
        ).to_excel(writer, sheet_name="Exp 1-2", index=False)
        pd.DataFrame(
            {
                "Colony": ["H", "H"],
                "Bee ID": [1, 1],
                "Number of dance followers": [3.0, 4.0],
            }
        ).to_excel(writer, sheet_name="Ctrl 4 side AB", index=False)
    report = analyze_honeybee_workbook(path)
    assert report["experimental_unit"] == "Colony"
    assert report["confirmatory_statistics"] == "not_computed"
    assert report["questions"]["nest_site_selection"]["supports_a_nest_site_claim"] is False
    kinds = {item["type"] for item in report["conflicts_left_unresolved"]}
    assert "unique_bee_count_differs_from_sample_sizes" in kinds
    assert "stated_colony_absent_from_sheet" in kinds
    assert "colony_label_not_in_sample_sizes_table" in kinds
    assert all(item["resolution"] == "unresolved" for item in report["conflicts_left_unresolved"])


def test_recorded_scores_still_match() -> None:
    root = Path(__file__).resolve().parents[1]
    if not (root / "experiments" / "E227" / "result.json").exists():
        return
    assert_scored_files_match(root)
