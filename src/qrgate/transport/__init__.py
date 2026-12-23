"""Transport layer: QR and future transports."""

from qrgate.transport.qr.encoder import encode_to_qr_frames
from qrgate.transport.qr.decoder import ingest_frame, reconstruct_session, SessionState

__all__ = [
    "encode_to_qr_frames",
    "ingest_frame",
    "reconstruct_session",
    "SessionState",
]
