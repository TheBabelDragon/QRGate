"""Adapter registration and lookup."""

from __future__ import annotations

from typing import Any, Dict, Optional

from qrgate.adapters.base import Adapter


class AdapterRegistry:
    def __init__(self) -> None:
        self._adapters: Dict[str, Adapter] = {}

    def register(self, name: str, adapter: Adapter) -> None:
        if not isinstance(adapter, Adapter):
            # Allow duck-typed adapters with .export method
            if not hasattr(adapter, "export"):
                raise TypeError("Adapter must implement export()")
        self._adapters[name] = adapter

    def get(self, name: str) -> Optional[Adapter]:
        return self._adapters.get(name)

    def list_names(self) -> list[str]:
        return sorted(self._adapters.keys())

    def clear(self) -> None:
        self._adapters.clear()


_default_registry = AdapterRegistry()


def get_default_registry() -> AdapterRegistry:
    return _default_registry


def register_adapter(name: str, adapter: Any) -> None:
    _default_registry.register(name, adapter)
