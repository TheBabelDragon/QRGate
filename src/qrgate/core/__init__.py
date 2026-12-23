"""QRGate Core: canonical envelope, serialization, identity, signing, provenance."""

from qrgate.core.envelope import ArtifactEnvelope, PackageMeta, SchemaVersion
from qrgate.core.identity import content_hash, ContentIdentity
from qrgate.core.signing import KeyPair, sign_envelope, verify_envelope
from qrgate.core.provenance import ProvenanceRecord, Receipt
from qrgate.core.serialization import serialize_envelope, deserialize_envelope

__all__ = [
    "ArtifactEnvelope",
    "PackageMeta",
    "SchemaVersion",
    "content_hash",
    "ContentIdentity",
    "KeyPair",
    "sign_envelope",
    "verify_envelope",
    "ProvenanceRecord",
    "Receipt",
    "serialize_envelope",
    "deserialize_envelope",
]
