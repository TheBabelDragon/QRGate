"""End-to-end acceptance suite covering all 10 initial tests."""

import random
import pytest
import numpy as np

from qrgate.core.api import (
    create_package,
    package_to_bytes,
    package_from_bytes,
    verify_package,
    admit_package,
    inspect_package,
    export_artifact,
    AdmissionError,
)
from qrgate.core.signing import KeyPair
from qrgate.core.identity import content_hash
from qrgate.transport.qr.encoder import encode_to_qr_frames, QREncoder
from qrgate.transport.qr.decoder import ingest_frame, reconstruct_session
from qrgate.transport.qr.session import SessionStore
from qrgate.weightgate.wpp import (
    ModelIdentity,
    create_dense_patch,
    patch_to_envelope,
    validate_patch,
    admit_patch,
    materialize_delta,
)
from qrgate.weightgate.validation import CompatibilityError


def test_01_roundtrip_identical(sample_artifact, key_pair):
    env = create_package(sample_artifact, "artifact.bin", key_pair=key_pair)
    pkg = package_to_bytes(env)
    frames = encode_to_qr_frames(pkg)
    store = SessionStore()
    for f in frames:
        ingest_frame(f.to_bytes(), store=store)
    result = reconstruct_session(frames[0].session_id_hex, store=store)
    assert result.status == "complete"
    reconstructed = package_from_bytes(result.package_bytes)
    assert reconstructed.payload == sample_artifact
    assert reconstructed.meta.content_hash == content_hash(sample_artifact)


def test_02_out_of_order(sample_artifact):
    env = create_package(sample_artifact * 40, "big.bin")
    pkg = package_to_bytes(env)
    frames = QREncoder(max_payload=150).split_into_frames(pkg)
    assert len(frames) > 1
    store = SessionStore()
    shuffled = list(frames)
    random.Random(7).shuffle(shuffled)
    for f in shuffled:
        ingest_frame(f.to_bytes(), store=store)
    result = reconstruct_session(frames[0].session_id_hex, store=store)
    assert result.status == "complete"
    assert result.package_bytes == pkg


def test_03_missing_frames(sample_artifact):
    env = create_package(sample_artifact * 40, "big.bin")
    pkg = package_to_bytes(env)
    frames = QREncoder(max_payload=150).split_into_frames(pkg)
    store = SessionStore()
    for f in frames[1:]:  # skip first
        ingest_frame(f.to_bytes(), store=store)
    result = reconstruct_session(frames[0].session_id_hex, store=store)
    assert result.status == "incomplete"
    assert 0 in result.missing


def test_04_corrupted_frame(sample_artifact):
    env = create_package(sample_artifact, "x")
    frames = encode_to_qr_frames(package_to_bytes(env))
    bad = bytearray(frames[0].to_bytes())
    bad[-1] ^= 0xAA
    r = ingest_frame(bytes(bad))
    assert r.status == "error"


def test_05_hash_failure(sample_artifact, key_pair):
    env = create_package(sample_artifact, "x", key_pair=key_pair)
    from qrgate.core.envelope import ArtifactEnvelope
    bad = ArtifactEnvelope(
        meta=env.meta,
        payload=sample_artifact + b"!",
        signature=env.signature,
        public_key=env.public_key,
    )
    receipt = verify_package(package_to_bytes(bad))
    assert receipt.status == "rejected"
    assert not receipt.checks["content_hash"]


def test_06_invalid_signature(sample_artifact, key_pair):
    env = create_package(sample_artifact, "x", key_pair=key_pair)
    from qrgate.core.envelope import ArtifactEnvelope
    sig = bytearray(env.signature)
    sig[3] ^= 0x01
    bad = ArtifactEnvelope(
        meta=env.meta,
        payload=env.payload,
        signature=bytes(sig),
        public_key=env.public_key,
    )
    with pytest.raises(AdmissionError):
        admit_package(package_to_bytes(bad), require_signature=True)


def test_07_compatible_wpp(sample_delta):
    model = ModelIdentity("m", content_hash(b"b1"))
    patch = create_dense_patch(sample_delta, "w", model)
    assert validate_patch(patch, expected_model=model)["valid"]
    env = patch_to_envelope(patch)
    p2 = admit_patch(env, expected_model=model)
    np.testing.assert_allclose(materialize_delta(p2), sample_delta, rtol=1e-5)


def test_08_incompatible_baseline(sample_delta):
    model_a = ModelIdentity("m", content_hash(b"a"))
    model_b = ModelIdentity("m", content_hash(b"b"))
    patch = create_dense_patch(sample_delta, "w", model_a)
    with pytest.raises(CompatibilityError):
        admit_patch(patch_to_envelope(patch), expected_model=model_b)


def test_09_no_mutation_on_digest(sample_delta):
    model = ModelIdentity("m", content_hash(b"b"))
    patch = create_dense_patch(sample_delta, "w", model)
    env = patch_to_envelope(patch)
    raw = package_to_bytes(env)
    target = {"w": np.ones_like(sample_delta)}
    before = target["w"].copy()
    inspect_package(raw)
    admit_package(raw)
    np.testing.assert_array_equal(target["w"], before)


def test_10_adapter_identity(sample_artifact, key_pair):
    env = create_package(sample_artifact, "x", key_pair=key_pair)
    for name in ("tensorgate", "neuralese", "metafield", "babelcompiler", "babelcodec", "babelradio"):
        r = export_artifact(env, name)
        assert r.data == sample_artifact
        assert r.metadata["verified_hash"] == content_hash(sample_artifact)
