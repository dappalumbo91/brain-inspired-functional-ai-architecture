"""Architecture Alpha 0.4 environmental store and controller-view projection.

The store is the task-independent record log. The projection reads that
log and returns a view plus a trace. It does not call a controller.
This package is not an accepted architecture.
"""

from architecture_alpha_0_4.store import (
    ENTITY,
    IN_BATCH_KEY,
    MASS_KEY,
    OBSERVATION,
    PROPERTY,
    RECORD_KINDS,
    RELATIONSHIP,
    REQUIREMENT,
    CurrentState,
    EnvironmentalRecord,
    EnvironmentStore,
    IdentityCurrent,
    RecordDraft,
    StoreIntegrityError,
    derive_current,
)
from architecture_alpha_0_4.project import (
    FieldSource,
    ProjectionError,
    ProjectionQuery,
    ProjectionResult,
    ProjectionTrace,
    project_controller_view,
)

__all__ = [
    "ENTITY",
    "IN_BATCH_KEY",
    "MASS_KEY",
    "OBSERVATION",
    "PROPERTY",
    "RECORD_KINDS",
    "RELATIONSHIP",
    "REQUIREMENT",
    "CurrentState",
    "EnvironmentalRecord",
    "EnvironmentStore",
    "IdentityCurrent",
    "RecordDraft",
    "StoreIntegrityError",
    "derive_current",
    "FieldSource",
    "ProjectionError",
    "ProjectionQuery",
    "ProjectionResult",
    "ProjectionTrace",
    "project_controller_view",
]
