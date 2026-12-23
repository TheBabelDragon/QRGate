#!/usr/bin/env python3
"""Create, package, and validate a WeightGate dense delta patch."""

import numpy as np

from qrgate.core.identity import content_hash
from qrgate.core.signing import KeyPair
from qrgate.weightgate import (
    ModelIdentity,
    create_dense_patch,
    validate_patch,
)
from qrgate.weightgate.wpp import patch_to_envelope, admit_patch, materialize_delta
from qrgate.core.api import package_to_bytes


def main():
    model = ModelIdentity(
        model_name="toy-mlp",
        baseline_hash=content_hash(b"toy-mlp-weights-v1"),
        architecture="mlp",
        framework="numpy",
    )
    delta = np.array([[0.1, -0.2], [0.05, 0.0]], dtype=np.float32)
    patch = create_dense_patch(delta, "fc1.weight", model, scale=1.0)
    report = validate_patch(patch, expected_model=model)
    print("Validation:", report)

    key = KeyPair.generate()
    env = patch_to_envelope(patch, key_pair=key)
    raw = package_to_bytes(env)
    print(f"WPP package size: {len(raw)} bytes")

    admitted = admit_patch(env, expected_model=model, require_signature=False)
    recovered = materialize_delta(admitted)
    print("Recovered delta:\n", recovered)
    assert np.allclose(recovered, delta)
    print("WeightGate example OK")


if __name__ == "__main__":
    main()
