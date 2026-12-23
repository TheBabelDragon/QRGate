"""Mock adapters for all intended integrations.

These do not claim real integration with external systems; they exercise
the adapter contract and preserve canonical artifact identity.
"""

from __future__ import annotations

from typing import Any

from qrgate.adapters.base import Adapter, AdapterExportResult
from qrgate.core.envelope import ArtifactEnvelope
from qrgate.core.identity import content_hash


class _EchoAdapter(Adapter):
    """Base mock that returns the payload with identity preserved."""

    name = "echo"

    def export(self, envelope: ArtifactEnvelope) -> AdapterExportResult:
        return AdapterExportResult(
            success=True,
            artifact_type=envelope.meta.artifact_type,
            data=envelope.payload,
            message=f"{self.name}: exported {len(envelope.payload)} bytes",
            metadata={
                "package_id": envelope.meta.package_id,
                "content_hash": envelope.meta.content_hash,
                "verified_hash": content_hash(envelope.payload),
            },
        )


class MockTensorGate(_EchoAdapter):
    name = "tensorgate"

    def can_handle(self, artifact_type: str) -> bool:
        return artifact_type.startswith("weightgate") or artifact_type.startswith("tensor")


class MockNeuralese(_EchoAdapter):
    name = "neuralese"


class MockMetaField(_EchoAdapter):
    name = "metafield"


class MockBabelCompiler(_EchoAdapter):
    name = "babelcompiler"


class MockBabelCodec(_EchoAdapter):
    name = "babelcodec"


class MockBabelRadio(_EchoAdapter):
    name = "babelradio"


def register_all_mocks(registry: Any = None) -> None:
    from qrgate.adapters.registry import get_default_registry

    reg = registry or get_default_registry()
    for cls in (
        MockTensorGate,
        MockNeuralese,
        MockMetaField,
        MockBabelCompiler,
        MockBabelCodec,
        MockBabelRadio,
    ):
        reg.register(cls.name, cls())
