"""QR creation and multi-frame encoding."""

from __future__ import annotations

import io
from typing import List, Optional, Sequence, Union

import qrcode
from qrcode.constants import ERROR_CORRECT_M

from qrgate.transport.qr.frames import (
    FrameHeader,
    QRFrame,
    MAX_FRAME_PAYLOAD,
    make_session_id,
    _crc32,
)


class QREncoder:
    """Encode package bytes into one or more QR frames."""

    def __init__(
        self,
        max_payload: int = MAX_FRAME_PAYLOAD,
        error_correction: int = ERROR_CORRECT_M,
        box_size: int = 6,
        border: int = 2,
    ):
        self.max_payload = max_payload
        self.error_correction = error_correction
        self.box_size = box_size
        self.border = border

    def split_into_frames(
        self,
        package_bytes: bytes,
        session_id: Optional[bytes] = None,
    ) -> List[QRFrame]:
        if not package_bytes:
            raise ValueError("Empty package")
        sid = session_id or make_session_id()
        chunks: List[bytes] = []
        for i in range(0, len(package_bytes), self.max_payload):
            chunks.append(package_bytes[i : i + self.max_payload])
        total = len(chunks)
        frames: List[QRFrame] = []
        for seq, chunk in enumerate(chunks):
            crc = _crc32(chunk)
            header = FrameHeader(
                session_id=sid,
                seq=seq,
                total=total,
                payload_len=len(chunk),
                crc32=crc,
            )
            frames.append(QRFrame(header=header, payload=chunk))
        return frames

    def frames_to_qr_images(self, frames: Sequence[QRFrame]) -> List[bytes]:
        """Return PNG bytes for each frame."""
        images: List[bytes] = []
        for frame in frames:
            data = frame.to_bytes()
            qr = qrcode.QRCode(
                version=None,
                error_correction=self.error_correction,
                box_size=self.box_size,
                border=self.border,
            )
            qr.add_data(data, optimize=0)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            images.append(buf.getvalue())
        return images

    def frames_to_raw(self, frames: Sequence[QRFrame]) -> List[bytes]:
        """Return raw frame bytes (for file-based transport / testing)."""
        return [f.to_bytes() for f in frames]


def encode_to_qr_frames(
    package_bytes: bytes,
    *,
    session_id: Optional[bytes] = None,
    as_images: bool = False,
    max_payload: int = MAX_FRAME_PAYLOAD,
) -> Union[List[bytes], List[QRFrame]]:
    """
    Encode a serialized package into QR frames.

    If as_images=True, returns list of PNG bytes.
    Otherwise returns list of QRFrame objects (or use frames_to_raw).
    """
    encoder = QREncoder(max_payload=max_payload)
    frames = encoder.split_into_frames(package_bytes, session_id=session_id)
    if as_images:
        return encoder.frames_to_qr_images(frames)
    return frames
