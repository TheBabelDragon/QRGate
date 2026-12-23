"""Base adapter interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Optional

from qrgate.core.envelope import ArtifactEnvelope


@dataclass
class AdapterExportResult:
    success: bool
    artifact_type: str
    data: Any = None
    message: str = ""
    metadata: Optional[dict] = None


class Adapter(ABC):
    """Base class for consumer adapters."""

    name: str = "base"

    @abstractmethod
    def export(self, envelope: ArtifactEnvelope) -> AdapterExportResult:
        """
        Export a verified envelope's artifact to the consumer domain.
        Must not mutate the envelope or execute untrusted code.
        """
        ...

    def can_handle(self, artifact_type: str) -> bool:
        return True
