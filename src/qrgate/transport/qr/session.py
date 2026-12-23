"""Session store for multi-frame reconstruction."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional, Set

from qrgate.transport.qr.frames import QRFrame


@dataclass
class SessionState:
    session_id: bytes
    total: int
    received: Dict[int, bytes] = field(default_factory=dict)
    duplicates: int = 0

    @property
    def session_id_hex(self) -> str:
        return self.session_id.hex()

    @property
    def received_count(self) -> int:
        return len(self.received)

    @property
    def is_complete(self) -> bool:
        return self.received_count == self.total and self.total > 0

    @property
    def missing(self) -> Set[int]:
        return set(range(self.total)) - set(self.received.keys())

    def add_frame(self, frame: QRFrame) -> str:
        """
        Add a frame. Returns status:
          accepted | duplicate | mismatch | out_of_range
        """
        if frame.header.session_id != self.session_id:
            return "mismatch"
        if frame.header.total != self.total:
            return "mismatch"
        seq = frame.header.seq
        if seq < 0 or seq >= self.total:
            return "out_of_range"
        if seq in self.received:
            self.duplicates += 1
            return "duplicate"
        self.received[seq] = frame.payload
        return "accepted"

    def reconstruct(self) -> Optional[bytes]:
        if not self.is_complete:
            return None
        parts = [self.received[i] for i in range(self.total)]
        return b"".join(parts)


class SessionStore:
    """In-memory store of active QR sessions."""

    def __init__(self) -> None:
        self._sessions: Dict[bytes, SessionState] = {}

    def get_or_create(self, frame: QRFrame) -> SessionState:
        sid = frame.header.session_id
        if sid not in self._sessions:
            self._sessions[sid] = SessionState(
                session_id=sid,
                total=frame.header.total,
            )
        return self._sessions[sid]

    def get(self, session_id: bytes) -> Optional[SessionState]:
        return self._sessions.get(session_id)

    def remove(self, session_id: bytes) -> None:
        self._sessions.pop(session_id, None)

    def clear(self) -> None:
        self._sessions.clear()


# Process-global default store for convenience
_default_store = SessionStore()


def get_default_store() -> SessionStore:
    return _default_store
