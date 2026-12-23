"""Stable public import/export APIs for QRGate Core."""

from __future__ import annotations

from typing import Any, Optional, Callable

from qrgate.core.envelope import (
    ArtifactEnvelope,
    PackageMeta,
    CURRENT_SCHEMA,
    new_package_id,
    utc_now_iso,
)
from qrgate.core.identity import content_hash
from qrgate.core.signing import KeyPair, sign_envelope, verify_envelope, verify_content_identity
from qrgate.core.serialization import serialize_envelope, deserialize_envelope, SerializationError
from qrgate.core.provenance import ProvenanceRecord, Receipt
from qrgate.adapters.registry import AdapterRegistry, get_default_registry


class AdmissionError(Exception):
    """Raised when a package fails admission checks."""

    def __init__(self, message: str, receipt: Optional[Receipt] = None):
        super().__init__(message)
        self.receipt = receipt


def create_package(
    artifact: bytes,
    artifact_type: str,
    *,
    media_type: str = "application/octet-stream",
    labels: Optional[dict[str, str]] = None,
    key_pair: Optional[KeyPair] = None,
    actor: str = "qrgate",
) -> ArtifactEnvelope:
    """
    Create an interchange package from an artifact.

    Returns a signed or unsigned ArtifactEnvelope.
    """
    if not isinstance(artifact, (bytes, bytearray)):
        raise TypeError("artifact must be bytes")
    payload = bytes(artifact)
    digest = content_hash(payload)
    meta = PackageMeta(
        schema_version=CURRENT_SCHEMA.value,
        package_id=new_package_id(),
        created_at=utc_now_iso(),
        artifact_type=artifact_type,
        content_hash=digest,
        size_bytes=len(payload),
        media_type=media_type,
        labels=dict(labels or {}),
    )
    env = ArtifactEnvelope(
        meta=meta,
        payload=payload,
        provenance=[
            ProvenanceRecord.create(
                action="create_package",
                actor=actor,
                artifact_type=artifact_type,
                size_bytes=len(payload),
            ).to_dict()
        ],
    )
    if key_pair is not None:
        env = sign_envelope(env, key_pair)
        env.provenance.append(
            ProvenanceRecord.create(action="sign", actor=actor).to_dict()
        )
    return env


def inspect_package(data: bytes) -> dict[str, Any]:
    """
    Inspect package metadata without applying or fully admitting the artifact.
    Does not execute or mutate anything.
    """
    try:
        env = deserialize_envelope(data)
    except SerializationError as e:
        return {"valid": False, "error": str(e)}
    return {
        "valid": True,
        "meta": env.meta.to_dict(),
        "signed": env.is_signed(),
        "provenance": env.provenance,
        "payload_size": len(env.payload),
    }


def verify_package(data: bytes, *, require_signature: bool = False) -> Receipt:
    """
    Verify signatures, content identity, schema, and size limits.
    Never applies the artifact.
    """
    try:
        env = deserialize_envelope(data)
    except SerializationError as e:
        return Receipt.create(
            package_id="unknown",
            status="rejected",
            reason=f"serialization: {e}",
            checks={"deserialized": False},
        )

    checks: dict[str, bool] = {"deserialized": True}
    checks["schema_supported"] = env.meta.schema_version == CURRENT_SCHEMA.value
    checks["content_hash"] = verify_content_identity(env)
    checks["size_ok"] = env.meta.size_bytes == len(env.payload)

    sig_ok = verify_envelope(env)
    checks["signature"] = sig_ok if env.is_signed() else (not require_signature)

    all_ok = all(checks.values())
    if require_signature and not env.is_signed():
        all_ok = False
        checks["signature_required"] = False

    status = "verified" if all_ok else "rejected"
    reason = None if all_ok else "one or more checks failed"
    return Receipt.create(
        package_id=env.meta.package_id,
        status=status,
        reason=reason,
        checks=checks,
        provenance=env.provenance,
    )


def admit_package(
    data: bytes,
    *,
    require_signature: bool = False,
    max_size: int = 64 * 1024 * 1024,
) -> ArtifactEnvelope:
    """
    Fully verify and admit a package. Raises AdmissionError on failure.
    Never applies / executes the artifact.
    """
    receipt = verify_package(data, require_signature=require_signature)
    if receipt.status != "verified":
        raise AdmissionError(f"Admission rejected: {receipt.reason}", receipt=receipt)

    env = deserialize_envelope(data)
    if len(env.payload) > max_size:
        raise AdmissionError("Payload exceeds size limit", receipt=receipt)
    return env


def export_artifact(
    envelope: ArtifactEnvelope,
    consumer: str,
    *,
    registry: Optional[AdapterRegistry] = None,
) -> Any:
    """
    Export reconstructed artifact to a registered consumer adapter.
    Does not mutate the envelope.
    """
    reg = registry or get_default_registry()
    adapter = reg.get(consumer)
    if adapter is None:
        raise KeyError(f"No adapter registered for consumer: {consumer}")
    return adapter.export(envelope)


def register_adapter(name: str, adapter: Any, *, registry: Optional[AdapterRegistry] = None) -> None:
    """Register a third-party adapter."""
    reg = registry or get_default_registry()
    reg.register(name, adapter)


def package_to_bytes(envelope: ArtifactEnvelope) -> bytes:
    """Serialize envelope for transport."""
    return serialize_envelope(envelope)


def package_from_bytes(data: bytes) -> ArtifactEnvelope:
    """Deserialize without full admission (use admit_package for admission)."""
    return deserialize_envelope(data)
