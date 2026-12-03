# Published code-family endpoint checks

`adapter_kat.c` calls the unchanged research adapter. It reuses liboqs's pinned
`test_helpers.c` to select the upstream KAT coin generator: SHAKE for HQC and the
NIST AES-CTR-DRBG for Classic McEliece. The upstream `kat_kem` executable runs in a
separate process, and its complete output must match the pinned KAT table before
its `pk`, `sk`, `ct` and `ss` bytes are compared with the adapter transcript.
Separate processes prevent the common symbol names of the original and derived
cores from turning the comparison into a call to the same linked function.

From the repository root, with retained dependency artifacts produced by the
existing builders, run:

```sh
python3 scripts/check_code_endpoints.py endpoints \
  --oqs-dependency /path/to/liboqs/artifact.json \
  --hqc-dependency /path/to/hqc-endpoint/artifact.json \
  --mceliece-dependency /path/to/mceliece-endpoint/artifact.json \
  --output .local/code-endpoints
```

The two endpoint configuration IDs are fixed in the checker. Inputs are read
only, compiler commands are constructed locally, and commands recorded inside
dependency metadata are never executed. The output directory must be new. The
checker records artifact, source, library, adapter, ABI, harness, KAT and checker
binary identities. A failed check does not produce a passing receipt.

This is one deterministic endpoint case per family, not reduced-tuple/full-route
conformance, a failure-rate estimate, a side-channel review or a performance
measurement. New checker binaries do not retroactively validate old measurement
executables.

The separate offline source audit reconstructs all 116 archived research builds
from the exact pinned liboqs archive, checks the parameter and size relations,
and compares every derived-source hash after validating each archived run:

```sh
python3 scripts/check_code_endpoints.py source-audit \
  --archive /path/to/liboqs-0.16.0.tar.gz \
  --output .local/code-source-audit.json
```

The default run directory is `evidence/runs/linux-reference-v2`. This mode does
not compile or execute native code. Its receipt describes recorded source
inventories, not a reproducible source-to-binary build.
