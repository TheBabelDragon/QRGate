"""Compatibility validation and admission helpers for WeightGate."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from qrgate.weightgate.wpp import ModelIdentity


class CompatibilityError(Exception):
    """Raised when a patch is incompatible with the target model baseline."""


def validate_baseline(patch_model: "ModelIdentity", expected: "ModelIdentity") -> None:
    """
    Strict baseline compatibility check.
    Rejects silent application to incompatible models.
    """
    if patch_model.model_name != expected.model_name:
        raise CompatibilityError(
            f"Model name mismatch: patch={patch_model.model_name!r} expected={expected.model_name!r}"
        )
    if patch_model.baseline_hash != expected.baseline_hash:
        raise CompatibilityError(
            f"Baseline hash mismatch: patch={patch_model.baseline_hash[:16]}... "
            f"expected={expected.baseline_hash[:16]}..."
        )
    if expected.architecture and patch_model.architecture and patch_model.architecture != expected.architecture:
        raise CompatibilityError(
            f"Architecture mismatch: patch={patch_model.architecture!r} expected={expected.architecture!r}"
        )
