# QRGate

**Bidirectional, transport-independent artifact interchange framework**

QR is the first transport. WeightGate is the first domain subsystem.

[![CI](https://github.com/TheBabelDragon/QRGate/actions/workflows/ci.yml/badge.svg)](https://github.com/TheBabelDragon/QRGate/actions/workflows/ci.yml)

## Architecture

One repository, four distinct components:

| Component | Role |
|-----------|------|
| **QRGate Core** | Canonical envelope, serialization, SHA-256 identity, Ed25519 signing, provenance, stable APIs |
| **QR Transport** | Single- and multi-frame QR encoding/digestion, sessions, out-of-order ingestion, reconstruction |
| **WeightGate** | Weight Patch Protocol (WPP): dense delta & low-rank patches, model baseline identity, validation |
| **Adapter SDK** | TensorGate, Neuralese, MetaField, BabelCompiler, BabelCodec, BabelRadio (mock adapters in v0.1) |

Core remains independent of all consumer repositories.

## Security invariants

- Never apply a weight patch during QR digestion
- Never execute imported artifacts
- Never admit partially reconstructed packages
- Never silently apply patches to incompatible model baselines
- Verify signatures, hashes, schemas, and size limits
- Reject malformed, ambiguous, or unsupported artifacts
- Preserve provenance across every transformation

## Installation

```bash
pip install -e .
# or
pip install -r requirements.txt
```

Requires Python 3.10+.

## Quick start

```python
from qrgate import create_package, encode_to_qr_frames, ingest_frame, reconstruct_session
from qrgate.core.api import package_to_bytes, package_from_bytes, verify_package
from qrgate.core.signing import KeyPair
from qrgate.transport.qr.session import SessionStore

key = KeyPair.generate()
env = create_package(b"my artifact", "demo.bin", key_pair=key)
pkg = package_to_bytes(env)

frames = encode_to_qr_frames(pkg)
store = SessionStore()
for f in frames:
    ingest_frame(f.to_bytes(), store=store)

result = reconstruct_session(frames[0].session_id_hex, store=store)
assert result.status == "complete"
assert package_from_bytes(result.package_bytes).payload == b"my artifact"
```

See `examples/` for more.

## API surface

| API | Purpose |
|-----|---------|
| `create_package(artifact, artifact_type, ...)` | Build interchange package |
| `encode_to_qr_frames(package_bytes)` | Encode into QR frames |
| `ingest_frame(frame_data)` | Ingest scanned/received frame |
| `reconstruct_session(session_id)` | Reconstruct from unordered/incomplete set |
| `inspect_package(data)` | Metadata without admission |
| `verify_package(data)` / `admit_package(data)` | Signature & identity checks |
| `export_artifact(envelope, consumer)` | Export to registered adapter |
| `register_adapter(name, adapter)` | Third-party adapter registration |

## WeightGate

```python
from qrgate.weightgate import ModelIdentity, create_dense_patch, validate_patch
from qrgate.weightgate.wpp import patch_to_envelope, admit_patch
from qrgate.core.identity import content_hash
import numpy as np

model = ModelIdentity("my-model", content_hash(b"baseline-weights"))
patch = create_dense_patch(np.zeros((4, 4), np.float32), "layer.weight", model)
assert validate_patch(patch, expected_model=model)["valid"]
env = patch_to_envelope(patch)
# admit_patch never applies the patch — only validates & returns it
```

## Repository layout

```
src/qrgate/
  core/          # envelope, identity, signing, serialization, API
  transport/qr/  # frames, encoder, decoder, session
  weightgate/    # WPP, patches, validation
  adapters/      # base, registry, mocks
schemas/         # JSON schemas
specs/           # protocol specification
examples/
tests/
```

## Protocol

See [specs/PROTOCOL.md](specs/PROTOCOL.md) for binary framing, frame format, and version rules.

## Testing

```bash
pytest -v
```

CI runs on Python 3.10, 3.11, and 3.12.

### Acceptance coverage (v0.1)

1. Artifact → QR → identical reconstruction  
2. Out-of-order frames → success  
3. Missing frames → incomplete result  
4. Corrupted frame → error  
5. Modified package → hash failure  
6. Invalid signature → rejection  
7. Compatible WPP → validation success  
8. Incompatible baseline → rejection  
9. Digestion without application → no model mutation  
10. Mock adapter export → identical canonical artifact  

## Roadmap

- Additional transports (BLE, file chunk, HTTP)
- Real TensorGate / Neuralese adapters (external repos)
- Streaming multi-session concurrent reconstruction
- Schema negotiation beyond 0.1.0
- Optional QR image decode path (`pyzbar`)

## License

MIT
