#!/usr/bin/env python3
"""Basic artifact → package → QR frames → reconstruct → verify."""

from qrgate import create_package, encode_to_qr_frames, ingest_frame, reconstruct_session
from qrgate.core.api import package_to_bytes, package_from_bytes, verify_package
from qrgate.core.signing import KeyPair
from qrgate.transport.qr.session import SessionStore


def main():
    key = KeyPair.generate()
    artifact = b"Hello from QRGate v0.1"
    env = create_package(artifact, "demo.text", key_pair=key, labels={"source": "example"})
    pkg = package_to_bytes(env)
    print(f"Package id: {env.meta.package_id}")
    print(f"Content hash: {env.meta.content_hash}")

    frames = encode_to_qr_frames(pkg)
    print(f"Encoded into {len(frames)} QR frame(s)")

    store = SessionStore()
    for i, f in enumerate(frames):
        r = ingest_frame(f.to_bytes(), store=store)
        print(f"  Frame {i}: {r.status}")

    result = reconstruct_session(frames[0].session_id_hex, store=store)
    assert result.status == "complete"
    reconstructed = package_from_bytes(result.package_bytes)
    assert reconstructed.payload == artifact

    receipt = verify_package(result.package_bytes, require_signature=True)
    print(f"Verification: {receipt.status}")
    print("Roundtrip OK")


if __name__ == "__main__":
    main()
