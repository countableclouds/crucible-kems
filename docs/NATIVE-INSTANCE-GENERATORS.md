# Candidate website generators

`scripts/build_native_instance.py` builds a bounded, single-instance process from
the same exact core library and materialized operation adapter used for resource
collection. It currently supports the configuration-bound HQC and McEliece native
candidates. The specification, configuration, implementation, ABI, core library,
OpenSSL library and source hashes are retained in its build receipt. Instrumented
dependencies and mismatched configuration or library identities are refused.

The executable accepts only `generate`. It runs key generation, encapsulation and
decapsulation once, with no retry after observing agreement. It writes the existing
internal CPQ1 transport: magic, three big-endian lengths, agreement byte, public
key, ciphertext and encapsulated shared key. A decapsulation error or disagreement
sets the agreement byte to zero. Key generation or encapsulation errors produce
no packet. This preserves the honest distribution, including explicit aborts.

**The packet contains the answer key. It is an internal subprocess transport,
never a public API response.** The website must retain the answer privately and
expose only the public key and ciphertext under its normal challenge contract.
No private key is returned. Secret buffers are cleared before process exit.

The worker applies CPU, output-file and stack limits, a 20-second wall deadline,
and a 1 GiB virtual-memory limit on Linux. These are operational bounds, not a
promise that every random draw completes within them. The executable performs no
network access or installation. A build check records one honest draw without
retaining its answer in the receipt; a disagreement fails that check visibly.

For an exact uninstrumented core artifact:

```sh
python3 scripts/build_native_instance.py --scheme classic-mceliece --release rate-research-v2 --configuration mceliece-v2-configuration-1 --implementation reference-v1 --dependency /path/to/core/artifact.json --output /path/to/new-instance-build
```

`check_native_instances.py` builds and checks the smallest and published-endpoint
configurations from fresh cores. The focused test independently forces agreement,
disagreement and entropy failure. The candidate core qualification separately
covers all 67 HQC and 63 McEliece tuples, boundary errors and serialized encodings.

This tooling does not install workers, add a website version, approve correctness,
change defaults or publish measurements. Website integration must preserve the
new exact construction identities and qualify its final Linux runtime image.
Old workers, challenge records and resource curves cannot be relabeled as these
new constructions.
