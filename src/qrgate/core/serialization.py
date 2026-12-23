"""Canonical serialization rules for envelopes.

Binary framing:
  magic (4) | version (1) | header_len (4 BE) | header_json
  | payload_len (4 BE) | payload
  | sig_len (2 BE) | sig | pubkey_len (2 BE) | pubkey
"""

from __future__ import annotations

import json
import struct
from typing import Any

from qrgate.core.envelope import ArtifactEnvelope, PackageMeta

MAGIC = b"QRGT"
FORMAT_VERSION = 1
MAX_HEADER_SIZE = 64 * 1024
MAX_PAYLOAD_SIZE = 64 * 1024 * 1024  # 64 MiB hard limit for v0.1


class SerializationError(Exception):
    pass


def _canonical_json(obj: dict[str, Any]) -> bytes:
    """Deterministic JSON: sorted keys, no whitespace."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def serialize_envelope(envelope: ArtifactEnvelope) -> bytes:
    """Serialize envelope to canonical binary form."""
    if len(envelope.payload) > MAX_PAYLOAD_SIZE:
        raise SerializationError(f"Payload exceeds max size {MAX_PAYLOAD_SIZE}")

    header = {
        "meta": envelope.meta.to_dict(),
        "provenance": envelope.provenance,
    }
    header_bytes = _canonical_json(header)
    if len(header_bytes) > MAX_HEADER_SIZE:
        raise SerializationError("Header too large")

    sig = envelope.signature or b""
    pub = envelope.public_key or b""
    if len(sig) > 65535 or len(pub) > 65535:
        raise SerializationError("Signature or public key too large")

    parts = [
        MAGIC,
        struct.pack("B", FORMAT_VERSION),
        struct.pack(">I", len(header_bytes)),
        header_bytes,
        struct.pack(">I", len(envelope.payload)),
        envelope.payload,
        struct.pack(">H", len(sig)),
        sig,
        struct.pack(">H", len(pub)),
        pub,
    ]
    return b"".join(parts)


def deserialize_envelope(data: bytes) -> ArtifactEnvelope:
    """Deserialize canonical binary form to envelope."""
    if len(data) < 9:
        raise SerializationError("Data too short")

    if data[:4] != MAGIC:
        raise SerializationError(f"Invalid magic")

    version = data[4]
    if version != FORMAT_VERSION:
        raise SerializationError(f"Unsupported format version: {version}")

    header_len = struct.unpack(">I", data[5:9])[0]
    if header_len > MAX_HEADER_SIZE or 9 + header_len > len(data):
        raise SerializationError("Invalid header length")

    header_bytes = data[9 : 9 + header_len]
    try:
        header = json.loads(header_bytes.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise SerializationError(f"Invalid header JSON: {e}") from e

    meta = PackageMeta.from_dict(header["meta"])
    provenance = header.get("provenance", [])

    offset = 9 + header_len
    if offset + 4 > len(data):
        raise SerializationError("Missing payload length")

    payload_len = struct.unpack(">I", data[offset : offset + 4])[0]
    offset += 4
    if payload_len > MAX_PAYLOAD_SIZE or offset + payload_len > len(data):
        raise SerializationError("Invalid payload length")

    payload = data[offset : offset + payload_len]
    offset += payload_len

    if offset + 2 > len(data):
        raise SerializationError("Missing signature length")
    sig_len = struct.unpack(">H", data[offset : offset + 2])[0]
    offset += 2
    if sig_len > 65535 or offset + sig_len > len(data):
        raise SerializationError("Invalid signature length")
    sig = data[offset : offset + sig_len] if sig_len else b""
    offset += sig_len

    if offset + 2 > len(data):
        raise SerializationError("Missing public key length")
    pub_len = struct.unpack(">H", data[offset : offset + 2])[0]
    offset += 2
    if pub_len > 65535 or offset + pub_len > len(data):
        raise SerializationError("Invalid public key length")
    pub = data[offset : offset + pub_len] if pub_len else b""

    return ArtifactEnvelope(
        meta=meta,
        payload=payload,
        signature=sig if sig else None,
        public_key=pub if pub else None,
        provenance=list(provenance),
    )
