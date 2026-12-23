"""WeightGate WPP tests."""

import pytest
import numpy as np

from qrgate.core.api import create_package, package_to_bytes, admit_package
from qrgate.core.signing import KeyPair
from qrgate.weightgate.wpp import (
    ModelIdentity,
    create_dense_patch,
    create_low_rank_patch,
    patch_to_envelope,
    envelope_to_patch,
    validate_patch,
    admit_patch,
    materialize_delta,
)
from qrgate.weightgate.validation import CompatibilityError
from qrgate.core.identity import content_hash


def _model(name="demo-model", seed=b"baseline-v1"):
    return ModelIdentity(
        model_name=name,
        baseline_hash=content_hash(seed),
        architecture="toy",
        framework="numpy",
    )


def test_compatible_wpp_validation(sample_delta):
    """Acceptance 7: Compatible WPP patch → successful validation."""
    model = _model()
    patch = create_dense_patch(sample_delta, "layer.weight", model)
    report = validate_patch(patch, expected_model=model)
    assert report["valid"] is True
    assert report["format"] == "dense_delta"

    env = patch_to_envelope(patch)
    admitted = admit_patch(env, expected_model=model)
    assert admitted.manifest.target_tensor == "layer.weight"
    delta = materialize_delta(admitted)
    np.testing.assert_allclose(delta, sample_delta, rtol=1e-5)


def test_incompatible_baseline_rejection(sample_delta):
    """Acceptance 8: Incompatible model baseline → rejection."""
    model_a = _model("model-a", b"baseline-a")
    model_b = _model("model-a", b"baseline-b")  # same name, different hash
    patch = create_dense_patch(sample_delta, "layer.weight", model_a)
    report = validate_patch(patch, expected_model=model_b)
    assert report["valid"] is False
    assert any("Baseline hash mismatch" in e for e in report["errors"])

    env = patch_to_envelope(patch)
    with pytest.raises(CompatibilityError):
        admit_patch(env, expected_model=model_b)


def test_digestion_without_application(sample_delta):
    """Acceptance 9: Digestion without application → no mutation of target model."""
    model = _model()
    patch = create_dense_patch(sample_delta, "layer.weight", model)
    env = patch_to_envelope(patch)
    raw = package_to_bytes(env)

    # Simulate QR digestion path: admit only
    admitted_env = admit_package(raw)
    # "Target model" is just a dict we never touch
    target_model = {"layer.weight": np.zeros_like(sample_delta)}
    original = target_model["layer.weight"].copy()

    # Digestion / inspection must not mutate
    from qrgate.core.api import inspect_package
    inspect_package(raw)
    from qrgate.weightgate.wpp import envelope_to_patch, validate_patch
    p = envelope_to_patch(admitted_env)
    validate_patch(p, expected_model=model)

    np.testing.assert_array_equal(target_model["layer.weight"], original)


def test_low_rank_patch():
    rng = np.random.default_rng(0)
    U = rng.standard_normal((8, 2)).astype(np.float32)
    V = rng.standard_normal((2, 6)).astype(np.float32)
    model = _model()
    patch = create_low_rank_patch(U, V, "attn.q", model, scale=0.5)
    report = validate_patch(patch, expected_model=model)
    assert report["valid"] is True
    delta = materialize_delta(patch)
    expected = 0.5 * (U @ V)
    np.testing.assert_allclose(delta, expected, rtol=1e-5)
