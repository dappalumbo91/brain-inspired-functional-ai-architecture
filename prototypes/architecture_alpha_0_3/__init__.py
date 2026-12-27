"""Architecture Alpha 0.3, an integration prototype outside the research runtime.

This package is not an accepted architecture. CognitiveRuntime does not
import it. Frozen Alpha modules are imported and are not edited here.
"""

from architecture_alpha.operation_selection import COUNT_NAME, FORBIDDEN_KEYS, SUM_NAME
from architecture_alpha.system import Budget, Candidate

assert Budget.max_episodes == 64
assert Budget.max_procedures == 8
assert Budget.max_parameter_slots == 4
assert Budget.max_design_rows == 32
assert Budget.max_constructor_trials == 4
assert COUNT_NAME == "threshold:count:gt:0"
assert SUM_NAME == "threshold:sum:gt:0"
assert isinstance(FORBIDDEN_KEYS, tuple) and len(FORBIDDEN_KEYS) == 9
assert Candidate().self_approve is False

from architecture_alpha_0_3.development import check_empty_evidence, retain_without_approval
from architecture_alpha_0_3.audit import (  # noqa: E402
    VIEW_FORBIDDEN,
    ControllerViewError,
    audit_controller_view,
    normalize_field_name,
)
from architecture_alpha_0_3.execute import execute_retained
from architecture_alpha_0_3.planning import (
    consider_later_view,
    execute_plan,
    plan_views,
    select_one,
    validate_plan,
)
from architecture_alpha_0_3.registry import retain_approved, retain_frozen_procedures
from architecture_alpha_0_3.fixture import run_fixed_fixture

__all__ = [
    "COUNT_NAME",
    "FORBIDDEN_KEYS",
    "SUM_NAME",
    "VIEW_FORBIDDEN",
    "ControllerViewError",
    "audit_controller_view",
    "check_empty_evidence",
    "consider_later_view",
    "execute_plan",
    "execute_retained",
    "normalize_field_name",
    "plan_views",
    "retain_approved",
    "retain_without_approval",
    "retain_frozen_procedures",
    "run_fixed_fixture",
    "select_one",
    "validate_plan",
]
