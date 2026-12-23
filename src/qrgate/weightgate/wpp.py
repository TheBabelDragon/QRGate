"""Weight Patch Protocol (WPP) structures and operations.

Security invariant: never apply a weight patch during QR digestion.
Application is a separate, explicit step performed by a consumer adapter
only after full admission and compatibility validation.
"""

from __future__ import annotations

import json
import struct
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Optional, Tuple

import numpy as np

from qrgate.core.identity import content_hash
from qrgate.core.signing import KeyPair
from qrgate.core.envelope import ArtifactEnvelope
from qrgate.weightgate.validation import CompatibilityError, validate_baseline


class PatchFormat(str, Enum):
    DENSE_DELTA = "dense_delta"
    LOW_RANK = "low_rank"


@dataclass(frozen=True)
class ModelIdentity:
    """Identifies a model baseline for compatibility checks."""

    model_name: str
    baseline_hash: str  # SHA-256 of baseline weights (or config)
    architecture: str = ""
    framework: str = "generic"
    extra: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ModelIdentity":
        return cls(
            model_name=d["model_name"],
            baseline_hash=d["baseline_hash"],
            architecture=d.get("architecture", ""),
            framework=d.get("framework", "generic"),
            extra=dict(d.get("extra", {})),
        )


@dataclass
class PatchManifest:
    """Manifest describing a weight patch."""

    format: str
    target_tensor: str
    shape: Tuple[int, ...]
    dtype: str
    model: ModelIdentity
    quantization: Optional[dict[str, Any]] = None
    rank: Optional[int] = None  # for low_rank
    scale: float = 1.0
    labels: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = {
            "format": self.format,
            "target_tensor": self.target_tensor,
            "shape": list(self.shape),
            "dtype": self.dtype,
            "model": self.model.to_dict(),
            "scale": self.scale,
            "labels": self.labels,
        }
        if self.quantization:
            d["quantization"] = self.quantization
        if self.rank is not None:
            d["rank"] = self.rank
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "PatchManifest":
        return cls(
            format=d["format"],
            target_tensor=d["target_tensor"],
            shape=tuple(d["shape"]),
            dtype=d["dtype"],
            model=ModelIdentity.from_dict(d["model"]),
            quantization=d.get("quantization"),
            rank=d.get("rank"),
            scale=float(d.get("scale", 1.0)),
            labels=dict(d.get("labels", {})),
        )


@dataclass
class WeightPatch:
    """A tensor-targeted weight patch with manifest and binary payload."""

    manifest: PatchManifest
    data: bytes  # serialized numpy data (or U/V for low-rank)
    signature: Optional[bytes] = None
    public_key: Optional[bytes] = None

    def content_digest(self) -> str:
        return content_hash(self.data)

    def to_artifact_bytes(self) -> bytes:
        """Serialize patch to artifact bytes for packaging."""
        header = json.dumps(self.manifest.to_dict(), sort_keys=True, separators=(",", ":")).encode("utf-8")
        # framing: header_len(4) | header | data
        return struct.pack(">I", len(header)) + header + self.data

    @classmethod
    def from_artifact_bytes(cls, raw: bytes) -> "WeightPatch":
        if len(raw) < 4:
            raise ValueError("Truncated patch")
        hlen = struct.unpack(">I", raw[:4])[0]
        if 4 + hlen > len(raw):
            raise ValueError("Invalid header length")
        header = json.loads(raw[4 : 4 + hlen].decode("utf-8"))
        data = raw[4 + hlen :]
        return cls(manifest=PatchManifest.from_dict(header), data=data)


def _numpy_to_bytes(arr: np.ndarray) -> bytes:
    # Simple portable format: dtype str + shape + raw
    dtype_str = str(arr.dtype).encode("ascii")
    shape = arr.shape
    header = struct.pack(">H", len(dtype_str)) + dtype_str
    header += struct.pack(">H", len(shape)) + struct.pack(f">{len(shape)}q", *shape)
    return header + arr.tobytes(order="C")


def _numpy_from_bytes(data: bytes) -> np.ndarray:
    if len(data) < 4:
        raise ValueError("Truncated numpy data")
    dlen = struct.unpack(">H", data[:2])[0]
    dtype_str = data[2 : 2 + dlen].decode("ascii")
    offset = 2 + dlen
    ndim = struct.unpack(">H", data[offset : offset + 2])[0]
    offset += 2
    shape = struct.unpack(f">{ndim}q", data[offset : offset + 8 * ndim])
    offset += 8 * ndim
    arr = np.frombuffer(data[offset:], dtype=np.dtype(dtype_str))
    return arr.reshape(shape).copy()


def create_dense_patch(
    delta: np.ndarray,
    target_tensor: str,
    model: ModelIdentity,
    *,
    scale: float = 1.0,
    quantization: Optional[dict[str, Any]] = None,
    labels: Optional[dict[str, str]] = None,
) -> WeightPatch:
    """Create a dense delta patch."""
    if not isinstance(delta, np.ndarray):
        raise TypeError("delta must be a numpy ndarray")
    data = _numpy_to_bytes(delta.astype(delta.dtype, copy=False))
    manifest = PatchManifest(
        format=PatchFormat.DENSE_DELTA.value,
        target_tensor=target_tensor,
        shape=delta.shape,
        dtype=str(delta.dtype),
        model=model,
        quantization=quantization,
        scale=scale,
        labels=dict(labels or {}),
    )
    return WeightPatch(manifest=manifest, data=data)


def create_low_rank_patch(
    U: np.ndarray,
    V: np.ndarray,
    target_tensor: str,
    model: ModelIdentity,
    *,
    scale: float = 1.0,
    labels: Optional[dict[str, str]] = None,
) -> WeightPatch:
    """
    Create a low-rank patch: delta ≈ scale * U @ V.
    U shape (M, R), V shape (R, N).
    """
    if U.ndim != 2 or V.ndim != 2:
        raise ValueError("U and V must be 2-D")
    if U.shape[1] != V.shape[0]:
        raise ValueError("Inner dimensions of U and V must match")
    rank = U.shape[1]
    # Pack U then V
    u_bytes = _numpy_to_bytes(U)
    v_bytes = _numpy_to_bytes(V)
    data = struct.pack(">I", len(u_bytes)) + u_bytes + v_bytes
    manifest = PatchManifest(
        format=PatchFormat.LOW_RANK.value,
        target_tensor=target_tensor,
        shape=(U.shape[0], V.shape[1]),
        dtype=str(U.dtype),
        model=model,
        rank=rank,
        scale=scale,
        labels=dict(labels or {}),
    )
    return WeightPatch(manifest=manifest, data=data)


def patch_to_envelope(
    patch: WeightPatch,
    *,
    key_pair: Optional[KeyPair] = None,
) -> ArtifactEnvelope:
    """Wrap a WeightPatch as a QRGate ArtifactEnvelope."""
    from qrgate.core.api import create_package as core_create_package

    raw = patch.to_artifact_bytes()
    return core_create_package(
        raw,
        artifact_type="weightgate.wpp",
        media_type="application/x-weightgate-wpp",
        labels={"format": patch.manifest.format, "target": patch.manifest.target_tensor},
        key_pair=key_pair,
    )


def envelope_to_patch(envelope: ArtifactEnvelope) -> WeightPatch:
    if envelope.meta.artifact_type != "weightgate.wpp":
        raise ValueError(f"Not a WPP artifact: {envelope.meta.artifact_type}")
    return WeightPatch.from_artifact_bytes(envelope.payload)


def validate_patch(
    patch: WeightPatch,
    expected_model: Optional[ModelIdentity] = None,
) -> dict[str, Any]:
    """
    Validate patch structure and optional baseline compatibility.
    Does NOT apply the patch.
    """
    result = {
        "valid": True,
        "format": patch.manifest.format,
        "target_tensor": patch.manifest.target_tensor,
        "errors": [],
    }
    try:
        if patch.manifest.format == PatchFormat.DENSE_DELTA.value:
            arr = _numpy_from_bytes(patch.data)
            if arr.shape != patch.manifest.shape:
                result["errors"].append("shape mismatch")
                result["valid"] = False
        elif patch.manifest.format == PatchFormat.LOW_RANK.value:
            if len(patch.data) < 4:
                result["errors"].append("truncated low-rank data")
                result["valid"] = False
            else:
                ulen = struct.unpack(">I", patch.data[:4])[0]
                U = _numpy_from_bytes(patch.data[4 : 4 + ulen])
                V = _numpy_from_bytes(patch.data[4 + ulen :])
                if U.shape[1] != V.shape[0]:
                    result["errors"].append("rank mismatch")
                    result["valid"] = False
                if (U.shape[0], V.shape[1]) != patch.manifest.shape:
                    result["errors"].append("reconstructed shape mismatch")
                    result["valid"] = False
        else:
            result["errors"].append(f"unsupported format: {patch.manifest.format}")
            result["valid"] = False

        if expected_model is not None:
            try:
                validate_baseline(patch.manifest.model, expected_model)
            except CompatibilityError as e:
                result["errors"].append(str(e))
                result["valid"] = False
    except Exception as e:
        result["errors"].append(str(e))
        result["valid"] = False
    return result


def admit_patch(
    envelope: ArtifactEnvelope,
    expected_model: Optional[ModelIdentity] = None,
    *,
    require_signature: bool = False,
) -> WeightPatch:
    """
    Admit a WPP package: verify, validate compatibility, return patch.
    NEVER applies the patch to any model.
    """
    from qrgate.core.api import admit_package

    env = admit_package(
        # re-serialize to use standard path; or use envelope directly
        __import__("qrgate.core.serialization", fromlist=["serialize_envelope"]).serialize_envelope(envelope),
        require_signature=require_signature,
    )
    patch = envelope_to_patch(env)
    report = validate_patch(patch, expected_model=expected_model)
    if not report["valid"]:
        raise CompatibilityError("; ".join(report["errors"]))
    return patch


# Convenience: materialize dense delta for inspection only (not application)
def materialize_delta(patch: WeightPatch) -> np.ndarray:
    """Return the delta array for inspection. Does not apply to a model."""
    if patch.manifest.format == PatchFormat.DENSE_DELTA.value:
        return _numpy_from_bytes(patch.data)
    if patch.manifest.format == PatchFormat.LOW_RANK.value:
        ulen = struct.unpack(">I", patch.data[:4])[0]
        U = _numpy_from_bytes(patch.data[4 : 4 + ulen])
        V = _numpy_from_bytes(patch.data[4 + ulen :])
        return (patch.manifest.scale * (U @ V)).astype(U.dtype)
    raise ValueError(f"Unknown format: {patch.manifest.format}")
