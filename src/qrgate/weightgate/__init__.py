"""WeightGate: Weight Patch Protocol (WPP) domain subsystem."""

from qrgate.weightgate.wpp import (
    WeightPatch,
    PatchManifest,
    ModelIdentity,
    create_dense_patch,
    create_low_rank_patch,
    validate_patch,
    admit_patch,
)
from qrgate.weightgate.validation import CompatibilityError

__all__ = [
    "WeightPatch",
    "PatchManifest",
    "ModelIdentity",
    "create_dense_patch",
    "create_low_rank_patch",
    "validate_patch",
    "admit_patch",
    "CompatibilityError",
]
