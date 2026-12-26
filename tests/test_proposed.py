import numpy as np

from aia_research.proposed import (
    assign_sources,
    corroboration_choice,
    e233_cost_claim,
    majority_choice,
    policy_choice,
    run_cell,
)
from aia_research.followups import PROBE_RMSE_LIMIT


def test_tie_abstains_and_the_old_coding_does_not() -> None:
    bits = np.array([1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0])
    assert majority_choice(bits, "lead", 1) is None
    assert majority_choice(bits, "tie_wrong") == 0


def test_shared_bloc_counts_as_one_source() -> None:
    bits = np.array([0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1])
    sources = assign_sources("shared_bloc", 12, 3)
    assert corroboration_choice(bits, sources) == 1
    assert policy_choice("majority_lead1", bits, sources, 3) is None
    assert policy_choice("majority_tie_wrong", bits, sources, 3) == 0
    assert policy_choice("broadcast", bits, sources, 3) == 0
    assert policy_choice("delivery_ack", bits, sources, 3) == 0


def test_one_source_cannot_corroborate_itself() -> None:
    bits = np.ones(12, dtype=int)
    sources = np.zeros(12, dtype=int)
    assert corroboration_choice(bits, sources) is None


def test_delivery_matches_broadcast_on_a_cell() -> None:
    cell = {"name": "independent_p70", "kind": "private", "n_agents": 12, "groups": 3, "accuracy": 0.7, "flip_p": 0.0}
    report = run_cell(cell, list(range(10)), 1)
    assert report["delivery_ack_decisions_equal_broadcast"] is True
    assert report["messages"]["delivery_ack"] == 13
    assert report["messages"]["broadcast"] == 1


def test_cost_claim_stays_on_the_e227_band() -> None:
    assert e233_cost_claim(PROBE_RMSE_LIMIT, 39) is True
    assert e233_cost_claim(PROBE_RMSE_LIMIT, 40) is False
    assert e233_cost_claim(PROBE_RMSE_LIMIT + 1e-9, 10) is False
