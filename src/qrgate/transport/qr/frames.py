"""QR frame structure and binary framing for multi-frame packages."""

from __future__ import annotations

import struct
import hashlib
from dataclasses import dataclass
from typing import Optional

FRAME_MAGIC = b"QRF1"
# Header: magic(4) | session_id(16) | seq(2) | total(2) | payload_len(2) | crc32(4) = 30 bytes
HEADER_SIZE = 30
MAX_FRAME_PAYLOAD = 1800  # conservative for QR version ~20 with ECC


@dataclass(frozen=True)
class FrameHeader:
    session_id: bytes  # 16 bytes
    seq: int
    total: int
    payload_len: int
    crc32: int

    def to_bytes(self) -> bytes:
        if len(self.session_id) != 16:
            raise ValueError("session_id must be 16 bytes")
        if not (0 <= self.seq < self.total <= 65535):
            raise ValueError("Invalid seq/total")
        return (
            FRAME_MAGIC
            + self.session_id
            + struct.pack(">H", self.seq)
            + struct.pack(">H", self.total)
            + struct.pack(">H", self.payload_len)
            + struct.pack(">I", self.crc32)
        )

    @classmethod
    def from_bytes(cls, data: bytes) -> "FrameHeader":
        if len(data) < HEADER_SIZE:
            raise ValueError("Header too short")
        if data[:4] != FRAME_MAGIC:
            raise ValueError("Invalid frame magic")
        session_id = data[4:20]
        seq = struct.unpack(">H", data[20:22])[0]
        total = struct.unpack(">H", data[22:24])[0]
        payload_len = struct.unpack(">H", data[24:26])[0]
        crc32 = struct.unpack(">I", data[26:30])[0]
        return cls(session_id=session_id, seq=seq, total=total, payload_len=payload_len, crc32=crc32)


@dataclass
class QRFrame:
    header: FrameHeader
    payload: bytes

    def to_bytes(self) -> bytes:
        return self.header.to_bytes() + self.payload

    @classmethod
    def from_bytes(cls, data: bytes) -> "QRFrame":
        header = FrameHeader.from_bytes(data)
        payload = data[HEADER_SIZE : HEADER_SIZE + header.payload_len]
        if len(payload) != header.payload_len:
            raise ValueError("Truncated frame payload")
        # Verify CRC
        expected = _crc32(payload)
        if expected != header.crc32:
            raise ValueError("CRC mismatch")
        return cls(header=header, payload=payload)

    @property
    def session_id_hex(self) -> str:
        return self.header.session_id.hex()


def _crc32(data: bytes) -> int:
    import zlib
    return zlib.crc32(data) & 0xFFFFFFFF


def make_session_id(seed: Optional[bytes] = None) -> bytes:
    """16-byte session identifier."""
    if seed is None:
        import os
        return os.urandom(16)
    return hashlib.sha256(seed).digest()[:16]
