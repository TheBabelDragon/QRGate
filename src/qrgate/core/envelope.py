"""Canonical artifact envelope and package metadata."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional


class SchemaVersion(str, Enum):
    """Supported schema versions for negotiation."""

    V0_1 = "0.1.0"


CURRENT_SCHEMA = SchemaVersion.V0_1


@dataclass(frozen=True)
class PackageMeta:
    """Immutable package metadata."""

    schema_version: str
    package_id: str
    created_at: str
    artifact_type: str
    content_hash: str  # SHA-256 hex of canonical payload
    size_bytes: int
    media_type: str = "application/octet-stream"
    labels: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "PackageMeta":
        return cls(
            schema_version=d["schema_version"],
            package_id=d["package_id"],
            created_at=d["created_at"],
            artifact_type=d["artifact_type"],
            content_hash=d["content_hash"],
            size_bytes=int(d["size_bytes"]),
            media_type=d.get("media_type", "application/octet-stream"),
            labels=dict(d.get("labels", {})),
        )


@dataclass
class ArtifactEnvelope:
    """
    Canonical interchange envelope.

    payload is the raw artifact bytes (never executed by QRGate).
    signature and public_key are optional but required for admission of
    signed packages.
    """

    meta: PackageMeta
    payload: bytes
    signature: Optional[bytes] = None
    public_key: Optional[bytes] = None  # Ed25519 public key raw bytes
    provenance: list[dict[str, Any]] = field(default_factory=list)

    def is_signed(self) -> bool:
        return self.signature is not None and self.public_key is not None

    def to_dict(self) -> dict[str, Any]:
        """Metadata-only view (payload excluded for inspection)."""
        return {
            "meta": self.meta.to_dict(),
            "signed": self.is_signed(),
            "provenance": list(self.provenance),
            "payload_size": len(self.payload),
        }


def new_package_id() -> str:
    return str(uuid.uuid4())


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
