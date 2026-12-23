"""QR transport: creation, digestion, multi-frame sessions."""

from qrgate.transport.qr.frames import FrameHeader, QRFrame, FRAME_MAGIC
from qrgate.transport.qr.encoder import encode_to_qr_frames, QREncoder
from qrgate.transport.qr.decoder import (
    ingest_frame,
    reconstruct_session,
    SessionState,
    FrameIngestResult,
)
from qrgate.transport.qr.session import SessionStore

__all__ = [
    "FrameHeader",
    "QRFrame",
    "FRAME_MAGIC",
    "encode_to_qr_frames",
    "QREncoder",
    "ingest_frame",
    "reconstruct_session",
    "SessionState",
    "FrameIngestResult",
    "SessionStore",
]
