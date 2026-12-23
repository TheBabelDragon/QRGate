"""Shared fixtures."""

import pytest
import numpy as np

from qrgate.core.signing import KeyPair
from qrgate.adapters.mock import register_all_mocks
from qrgate.adapters.registry import get_default_registry


@pytest.fixture
def key_pair():
    return KeyPair.generate()


@pytest.fixture
def sample_artifact():
    return b"QRGate sample artifact payload v0.1 - deterministic test data"


@pytest.fixture(autouse=True)
def _register_mocks():
    reg = get_default_registry()
    reg.clear()
    register_all_mocks(reg)
    yield
    reg.clear()


@pytest.fixture
def sample_delta():
    rng = np.random.default_rng(42)
    return rng.standard_normal((4, 8)).astype(np.float32)
