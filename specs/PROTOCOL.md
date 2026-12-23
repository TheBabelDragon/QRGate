# QRGate Protocol Specification v0.1

## Overview

QRGate is a bidirectional, transport-independent artifact interchange framework.
QR is the first transport. WeightGate is the first domain subsystem.

## Envelope

Every interchange unit is an **ArtifactEnvelope**:

- Metadata (schema version, package_id, content SHA-256, size, type, labels)
- Opaque payload bytes (never executed by QRGate)
- Optional Ed25519 signature over a canonical subset of metadata
- Provenance chain

### Binary framing

```
magic (4 bytes) "QRGT"
format_version (1 byte) = 1
header_len (4 bytes BE)
header_json (canonical JSON, sorted keys, no whitespace)
payload_len (4 bytes BE)
payload (raw bytes)
sig_len (2 bytes BE)
signature (0 or 64 bytes for Ed25519)
pubkey_len (2 bytes BE)
public_key (0 or 32 bytes)
```

### Signing payload

```
schema_version | package_id | content_hash | size_bytes | artifact_type
```
(pipe-separated UTF-8)

## QR Transport

### Frame header (30 bytes)

```
magic (4) "QRF1"
session_id (16)
seq (2 BE)
total (2 BE)
payload_len (2 BE)
crc32 (4 BE)
```

followed by payload bytes.

- Sessions support out-of-order ingestion and duplicate detection.
- Reconstruction only succeeds when all frames are present.
- Partially reconstructed packages are never admitted.

## WeightGate WPP

Artifact type: `weightgate.wpp`

Payload:

```
header_len (4 BE)
manifest_json
tensor_data
```

Formats: `dense_delta`, `low_rank`.

Compatibility is validated against `ModelIdentity` (name + baseline_hash).
Patches are never applied during digestion.

## Security invariants

1. Never apply a weight patch during QR digestion.
2. Never execute imported artifacts.
3. Never admit partially reconstructed packages.
4. Never silently apply patches to incompatible model baselines.
5. Verify signatures, hashes, schemas, and size limits.
6. Reject malformed, ambiguous, or unsupported artifacts.
7. Preserve provenance across every transformation.

## Version negotiation

Only schema version `0.1.0` is supported in this release.
Unsupported versions are rejected at admission.
