"""Transport-independent interfaces."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Sequence


class TransportEncoder(ABC):
    @abstractmethod
    def encode(self, package_bytes: bytes, **kwargs: Any) -> Sequence[Any]:
        ...


class TransportDecoder(ABC):
    @abstractmethod
    def ingest(self, frame: Any) -> Any:
        ...

    @abstractmethod
    def reconstruct(self) -> Any:
        ...
