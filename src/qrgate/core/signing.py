"""Ed25519 signing and verification."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives import serialization

from qrgate.core.envelope import ArtifactEnvelope
from qrgate.core.identity import content_hash


@dataclass
class KeyPair:
    """Ed25519 key pair (raw 32-byte seeds / public keys)."""

    private_key: bytes
    public_key: bytes

    @classmethod
    def generate(cls) -> "KeyPair":
        priv = Ed25519PrivateKey.generate()
        priv_bytes = priv.private_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PrivateFormat.Raw,
            encryption_algorithm=serialization.NoEncryption(),
        )
        pub_bytes = priv.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        return cls(private_key=priv_bytes, public_key=pub_bytes)

    def private(self) -> Ed25519PrivateKey:
        return Ed25519PrivateKey.from_private_bytes(self.private_key)

    def public(self) -> Ed25519PublicKey:
        return Ed25519PublicKey.from_public_bytes(self.public_key)


def _signing_payload(envelope: ArtifactEnvelope) -> bytes:
    """
    Canonical bytes that are signed: schema + package_id + content_hash + size.
    Does not include the full payload to keep signatures small and deterministic.
    """
    meta = envelope.meta
    parts = [
        meta.schema_version.encode("utf-8"),
        b"|",
        meta.package_id.encode("utf-8"),
        b"|",
        meta.content_hash.encode("utf-8"),
        b"|",
        str(meta.size_bytes).encode("utf-8"),
        b"|",
        meta.artifact_type.encode("utf-8"),
    ]
    return b"".join(parts)


def sign_envelope(envelope: ArtifactEnvelope, key_pair: KeyPair) -> ArtifactEnvelope:
    """Return a new envelope with signature and public_key attached."""
    payload = _signing_payload(envelope)
    sig = key_pair.private().sign(payload)
    return ArtifactEnvelope(
        meta=envelope.meta,
        payload=envelope.payload,
        signature=sig,
        public_key=key_pair.public_key,
        provenance=list(envelope.provenance),
    )


def verify_envelope(envelope: ArtifactEnvelope) -> bool:
    """
    Verify Ed25519 signature if present.
    Returns True if unsigned or if signature is valid.
    Raises InvalidSignature / ValueError on failure when signed.
    """
    if not envelope.is_signed():
        return True
    if envelope.signature is None or envelope.public_key is None:
        return False
    pub = Ed25519PublicKey.from_public_bytes(envelope.public_key)
    payload = _signing_payload(envelope)
    try:
        pub.verify(envelope.signature, payload)
        return True
    except InvalidSignature:
        return False


def verify_content_identity(envelope: ArtifactEnvelope) -> bool:
    """Verify that meta.content_hash matches the actual payload."""
    return envelope.meta.content_hash == content_hash(envelope.payload)
