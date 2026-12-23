"""SHA-256 content identity."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Union


def content_hash(data: Union[bytes, bytearray, memoryview]) -> str:
    """Compute SHA-256 hex digest of data. Deterministic content identity."""
    h = hashlib.sha256()
    h.update(data)
    return h.hexdigest()


@dataclass(frozen=True)
class ContentIdentity:
    """Content identity record."""

    algorithm: str
    digest: str

    @classmethod
    def from_bytes(cls, data: bytes, algorithm: str = "sha256") -> "ContentIdentity":
        if algorithm != "sha256":
            raise ValueError(f"Unsupported hash algorithm: {algorithm}")
        return cls(algorithm=algorithm, digest=content_hash(data))

    def matches(self, data: bytes) -> bool:
        return self.digest == content_hash(data)
