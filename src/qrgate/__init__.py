"""
QRGate: Bidirectional, transport-independent artifact interchange framework.

QR is the first transport; WeightGate is the first domain subsystem.
"""

from qrgate.core.api import (
    create_package,
    inspect_package,
    verify_package,
    export_artifact,
    register_adapter,
)
from qrgate.core.envelope import ArtifactEnvelope, PackageMeta
from qrgate.transport.qr.encoder import encode_to_qr_frames
from qrgate.transport.qr.decoder import ingest_frame, reconstruct_session
from qrgate.adapters.registry import AdapterRegistry

__version__ = "0.1.0"
__all__ = [
    "create_package",
    "inspect_package",
    "verify_package",
    "export_artifact",
    "register_adapter",
    "encode_to_qr_frames",
    "ingest_frame",
    "reconstruct_session",
    "ArtifactEnvelope",
    "PackageMeta",
    "AdapterRegistry",
]
