"""QR frame ingestion, out-of-order support, reconstruction."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, List, Optional, Set, Union

from qrgate.transport.qr.frames import QRFrame, FrameHeader
from qrgate.transport.qr.session import SessionState, SessionStore, get_default_store


@dataclass
class FrameIngestResult:
    status: str  # accepted | duplicate | mismatch | out_of_range | error | complete
    session_id: Optional[str] = None
    seq: Optional[int] = None
    total: Optional[int] = None
    received_count: int = 0
    missing: List[int] = field(default_factory=list)
    error: Optional[str] = None
    package_bytes: Optional[bytes] = None


def ingest_frame(
    frame_data: Union[bytes, QRFrame],
    *,
    store: Optional[SessionStore] = None,
) -> FrameIngestResult:
    """
    Ingest a single QR frame (raw bytes or QRFrame).
    Supports out-of-order arrival and duplicate detection.
    Never applies or executes package contents.
    """
    store = store or get_default_store()
    try:
        if isinstance(frame_data, QRFrame):
            frame = frame_data
        else:
            frame = QRFrame.from_bytes(frame_data)
    except (ValueError, Exception) as e:
        return FrameIngestResult(status="error", error=str(e))

    session = store.get_or_create(frame)
    status = session.add_frame(frame)

    result = FrameIngestResult(
        status=status,
        session_id=session.session_id_hex,
        seq=frame.header.seq,
        total=session.total,
        received_count=session.received_count,
        missing=sorted(session.missing),
    )

    # Only promote to complete when this ingest newly completed the session
    if status == "accepted" and session.is_complete:
        result.status = "complete"
        result.package_bytes = session.reconstruct()
    elif session.is_complete and status == "duplicate":
        result.package_bytes = session.reconstruct()
    return result


def reconstruct_session(
    session_id: Union[str, bytes],
    *,
    store: Optional[SessionStore] = None,
) -> FrameIngestResult:
    """
    Attempt reconstruction of a session.
    Returns incomplete result with missing frames if not complete.
    Never admits partially reconstructed packages as valid packages.
    """
    store = store or get_default_store()
    if isinstance(session_id, str):
        try:
            sid = bytes.fromhex(session_id)
        except ValueError:
            return FrameIngestResult(status="error", error="Invalid session_id hex")
    else:
        sid = session_id

    session = store.get(sid)
    if session is None:
        return FrameIngestResult(status="error", error="Unknown session")

    if session.is_complete:
        return FrameIngestResult(
            status="complete",
            session_id=session.session_id_hex,
            total=session.total,
            received_count=session.received_count,
            missing=[],
            package_bytes=session.reconstruct(),
        )

    return FrameIngestResult(
        status="incomplete",
        session_id=session.session_id_hex,
        total=session.total,
        received_count=session.received_count,
        missing=sorted(session.missing),
    )


def parse_frame_bytes(data: bytes) -> QRFrame:
    """Parse and validate a single frame; raises on corruption."""
    return QRFrame.from_bytes(data)
