"""Core envelope, identity, signing, serialization tests."""

import pytest

from qrgate.core.api import (
    create_package,
    inspect_package,
    verify_package,
    admit_package,
    package_to_bytes,
    package_from_bytes,
    AdmissionError,
)
from qrgate.core.identity import content_hash
from qrgate.core.signing import KeyPair, verify_envelope, verify_content_identity
from qrgate.core.serialization import serialize_envelope, deserialize_envelope


def test_create_and_roundtrip(sample_artifact, key_pair):
    env = create_package(sample_artifact, "test.blob", key_pair=key_pair)
    assert env.meta.content_hash == content_hash(sample_artifact)
    assert env.is_signed()
    assert verify_envelope(env)
    assert verify_content_identity(env)

    raw = package_to_bytes(env)
    env2 = package_from_bytes(raw)
    assert env2.meta.package_id == env.meta.package_id
    assert env2.payload == sample_artifact
    assert verify_envelope(env2)


def test_inspect_without_apply(sample_artifact):
    env = create_package(sample_artifact, "test.blob")
    raw = package_to_bytes(env)
    info = inspect_package(raw)
    assert info["valid"] is True
    assert info["meta"]["artifact_type"] == "test.blob"
    assert info["payload_size"] == len(sample_artifact)


def test_verify_ok(sample_artifact, key_pair):
    env = create_package(sample_artifact, "test.blob", key_pair=key_pair)
    raw = package_to_bytes(env)
    receipt = verify_package(raw, require_signature=True)
    assert receipt.status == "verified"
    assert receipt.checks["signature"] is True
    assert receipt.checks["content_hash"] is True


def test_modified_package_hash_failure(sample_artifact, key_pair):
    """Acceptance 5: Modified package → hash verification failure."""
    env = create_package(sample_artifact, "test.blob", key_pair=key_pair)
    raw = bytearray(package_to_bytes(env))
    # Flip a byte in the payload region (after header)
    # Safer: reconstruct with wrong payload
    from qrgate.core.envelope import ArtifactEnvelope, PackageMeta
    bad = ArtifactEnvelope(
        meta=env.meta,  # same meta (wrong hash)
        payload=sample_artifact + b"X",
        signature=env.signature,
        public_key=env.public_key,
        provenance=env.provenance,
    )
    bad_raw = package_to_bytes(bad)
    receipt = verify_package(bad_raw)
    assert receipt.status == "rejected"
    assert receipt.checks["content_hash"] is False


def test_invalid_signature_rejection(sample_artifact, key_pair):
    """Acceptance 6: Invalid signature → admission rejection."""
    env = create_package(sample_artifact, "test.blob", key_pair=key_pair)
    # Tamper signature
    bad_sig = bytearray(env.signature)
    bad_sig[0] ^= 0xFF
    from qrgate.core.envelope import ArtifactEnvelope
    tampered = ArtifactEnvelope(
        meta=env.meta,
        payload=env.payload,
        signature=bytes(bad_sig),
        public_key=env.public_key,
        provenance=env.provenance,
    )
    raw = package_to_bytes(tampered)
    receipt = verify_package(raw, require_signature=True)
    assert receipt.status == "rejected"
    assert receipt.checks["signature"] is False

    with pytest.raises(AdmissionError):
        admit_package(raw, require_signature=True)


def test_unsigned_optional(sample_artifact):
    env = create_package(sample_artifact, "test.blob")
    assert not env.is_signed()
    raw = package_to_bytes(env)
    receipt = verify_package(raw, require_signature=False)
    assert receipt.status == "verified"
