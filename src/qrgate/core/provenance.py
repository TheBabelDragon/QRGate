"""Provenance records and deterministic receipts."""

from __future__ import annotations

from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from typing import Any, Optional
import uuid


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


@dataclass
class ProvenanceRecord:
    """Single provenance step."""

    action: str
    actor: str
    timestamp: str
    details: dict[str, Any] = field(default_factory=dict)
    record_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def create(cls, action: str, actor: str = "qrgate", **details: Any) -> "ProvenanceRecord":
        return cls(
            action=action,
            actor=actor,
            timestamp=utc_now_iso(),
            details=details,
        )


@dataclass
class Receipt:
    """Deterministic admission / reconstruction receipt."""

    receipt_id: str
    package_id: str
    status: str  # admitted | rejected | incomplete | verified
    timestamp: str
    reason: Optional[str] = None
    checks: dict[str, bool] = field(default_factory=dict)
    provenance: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def create(
        cls,
        package_id: str,
        status: str,
        reason: Optional[str] = None,
        checks: Optional[dict[str, bool]] = None,
        provenance: Optional[list[dict[str, Any]]] = None,
    ) -> "Receipt":
        return cls(
            receipt_id=str(uuid.uuid4()),
            package_id=package_id,
            status=status,
            timestamp=utc_now_iso(),
            reason=reason,
            checks=checks or {},
            provenance=provenance or [],
        )
