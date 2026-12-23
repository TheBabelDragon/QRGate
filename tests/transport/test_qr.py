"""QR transport: encoding, out-of-order, missing, corruption."""

import pytest
import random

from qrgate.core.api import create_package, package_to_bytes
from qrgate.transport.qr.encoder import encode_to_qr_frames, QREncoder
from qrgate.transport.qr.decoder import ingest_frame, reconstruct_session
from qrgate.transport.qr.session import SessionStore
from qrgate.transport.qr.frames import QRFrame


def test_artifact_to_qr_to_identical(sample_artifact, key_pair):
    """Acceptance 1: Arbitrary supported artifact → QR → reconstructed identical."""
    env = create_package(sample_artifact, "test.blob", key_pair=key_pair)
    pkg = package_to_bytes(env)

    frames = encode_to_qr_frames(pkg, as_images=False)
    assert len(frames) >= 1

    store = SessionStore()
    for f in frames:
        result = ingest_frame(f.to_bytes(), store=store)
        assert result.status in ("accepted", "complete")

    final = reconstruct_session(frames[0].session_id_hex, store=store)
    assert final.status == "complete"
    assert final.package_bytes == pkg


def test_out_of_order_frames(sample_artifact):
    """Acceptance 2: Multiple QR frames received out of order → successful reconstruction."""
    # Force multiple frames
    env = create_package(sample_artifact * 50, "test.blob")
    pkg = package_to_bytes(env)
    encoder = QREncoder(max_payload=200)
    frames = encoder.split_into_frames(pkg)
    assert len(frames) > 1

    store = SessionStore()
    order = list(frames)
    random.Random(42).shuffle(order)

    for f in order:
        result = ingest_frame(f.to_bytes(), store=store)
        assert result.status in ("accepted", "complete", "duplicate")

    final = reconstruct_session(frames[0].session_id_hex, store=store)
    assert final.status == "complete"
    assert final.package_bytes == pkg


def test_missing_frames_incomplete(sample_artifact):
    """Acceptance 3: Missing frames → explicit incomplete-session result."""
    env = create_package(sample_artifact * 50, "test.blob")
    pkg = package_to_bytes(env)
    encoder = QREncoder(max_payload=200)
    frames = encoder.split_into_frames(pkg)
    assert len(frames) > 2

    store = SessionStore()
    # Skip last frame
    for f in frames[:-1]:
        ingest_frame(f.to_bytes(), store=store)

    final = reconstruct_session(frames[0].session_id_hex, store=store)
    assert final.status == "incomplete"
    assert final.package_bytes is None
    assert len(final.missing) == 1
    assert frames[-1].header.seq in final.missing


def test_corrupted_frame_rejection(sample_artifact):
    """Acceptance 4: Corrupted frame → rejection or recoverable error."""
    env = create_package(sample_artifact, "test.blob")
    pkg = package_to_bytes(env)
    frames = encode_to_qr_frames(pkg)
    raw = bytearray(frames[0].to_bytes())
    # Corrupt payload CRC region
    if len(raw) > 40:
        raw[40] ^= 0xFF
    result = ingest_frame(bytes(raw))
    assert result.status == "error"
    assert result.error is not None


def test_duplicate_detection(sample_artifact):
    env = create_package(sample_artifact, "test.blob")
    pkg = package_to_bytes(env)
    frames = encode_to_qr_frames(pkg)
    store = SessionStore()
    r1 = ingest_frame(frames[0].to_bytes(), store=store)
    assert r1.status in ("accepted", "complete")
    r2 = ingest_frame(frames[0].to_bytes(), store=store)
    assert r2.status == "duplicate"
