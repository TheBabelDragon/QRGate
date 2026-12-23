"""Adapter export/import identity tests."""

from qrgate.core.api import create_package, export_artifact, package_to_bytes, package_from_bytes
from qrgate.core.identity import content_hash
from qrgate.adapters.mock import register_all_mocks
from qrgate.adapters.registry import get_default_registry


def test_export_import_mock_adapters(sample_artifact, key_pair):
    """Acceptance 10: Export/import through mock adapters → identical canonical artifact."""
    env = create_package(sample_artifact, "test.blob", key_pair=key_pair)
    expected_hash = env.meta.content_hash

    for name in (
        "tensorgate",
        "neuralese",
        "metafield",
        "babelcompiler",
        "babelcodec",
        "babelradio",
    ):
        result = export_artifact(env, name)
        assert result.success is True
        assert result.data == sample_artifact
        assert result.metadata["content_hash"] == expected_hash
        assert result.metadata["verified_hash"] == content_hash(result.data)


def test_register_third_party():
    from qrgate.adapters.base import Adapter, AdapterExportResult
    from qrgate.core.envelope import ArtifactEnvelope
    from qrgate.core.api import register_adapter

    class Custom(Adapter):
        name = "custom"

        def export(self, envelope: ArtifactEnvelope) -> AdapterExportResult:
            return AdapterExportResult(
                success=True,
                artifact_type=envelope.meta.artifact_type,
                data=envelope.payload[::-1],
                message="reversed",
            )

    register_adapter("custom", Custom())
    env = create_package(b"abc", "test")
    result = export_artifact(env, "custom")
    assert result.data == b"cba"
