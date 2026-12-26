"""Grammar audit for the E264 task family. This file does not score E264."""

from __future__ import annotations

import inspect

from architecture_alpha.grammar import (
    COUNT_GT0_AUDIT,
    TARGET_GT0,
    TARGET_LT0,
    closed_grammar,
    count_greater_than_zero,
    count_less_than_zero,
    extension_catalog,
    grammar_audit,
    matching_names,
)
from architecture_alpha.milestone import RANGE_HELD, RANGE_TRANSFER
from architecture_alpha.system import Budget, Candidate, Evaluator, Example


def test_count_task_is_outside_the_closed_grammar_and_inside_the_fold_class() -> None:
    audit = grammar_audit(RANGE_HELD + RANGE_TRANSFER)
    assert audit["outside_closed_grammar"] is True
    assert audit["g0_matches"] == ()
    assert audit["closed_constructor_matches"] == ()
    assert audit["shared_first_element_with_different_counts"] is True
    assert audit["affine_first_element_can_represent_task"] is False
    assert audit["g1_program_count"] == 96
    assert audit["g1_contains_target"] is True
    assert "range" in audit["range_positive_control_matches"]
    assert "diff:max:min" in audit["range_positive_control_matches"]
    assert len(closed_grammar()) == audit["g0_program_count"]
    assert len(extension_catalog()) == 96


def test_audit_labels_match_the_named_reductions() -> None:
    for row in COUNT_GT0_AUDIT:
        assert count_greater_than_zero(row.x) == row.y
    negatives = tuple(Example(row.x, count_less_than_zero(row.x)) for row in COUNT_GT0_AUDIT)
    assert matching_names(extension_catalog(), negatives) == (TARGET_LT0,) or TARGET_LT0 in matching_names(extension_catalog(), negatives)
    assert TARGET_GT0 in matching_names(extension_catalog(), COUNT_GT0_AUDIT)


def test_extension_search_does_not_accept_held_out_rows() -> None:
    assert "heldout" not in inspect.signature(Candidate.search_extensions).parameters
    catalog = extension_catalog()
    order = tuple(index for index, procedure in enumerate(catalog) if procedure.name != TARGET_GT0)
    order = (catalog.index(next(item for item in catalog if item.name == TARGET_GT0)),) + order
    train = COUNT_GT0_AUDIT[:4]
    candidate = Candidate()
    found = candidate.search_extensions("count_gt0", train, catalog, order)
    assert found["origin"] == "proposed"
    assert found["name"] == TARGET_GT0
    assert found["trials"] == 1
    evaluator = Evaluator()
    approval = evaluator.approve(found["procedure"], COUNT_GT0_AUDIT[4:])
    assert approval is not None
    candidate.registry.retain("count_gt0", found["procedure"], approval, evaluator)
    assert candidate.predict_procedure("count_gt0", (1.0, -2.0, 3.0)) == 2.0


def test_two_trials_miss_a_program_placed_at_the_end() -> None:
    catalog = extension_catalog()
    target_index = next(index for index, procedure in enumerate(catalog) if procedure.name == TARGET_GT0)
    order = tuple(index for index in range(len(catalog)) if index != target_index) + (target_index,)
    candidate = Candidate()
    candidate.budget.constructor_trials = Budget.max_constructor_trials - 2
    found = candidate.search_extensions("count_gt0", COUNT_GT0_AUDIT, catalog, order)
    assert found["name"] != TARGET_GT0
    assert found["trials"] == 2
    assert candidate.budget.constructor_trials == Budget.max_constructor_trials
    blocked = candidate.search_extensions("count_lt0", COUNT_GT0_AUDIT, catalog, order)
    assert blocked["origin"] == "budget_exhausted"
    assert blocked["trials"] == 0
