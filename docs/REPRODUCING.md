# Build and measure from source

## Toolchain setup

Run commands from the checkout root. Use Python 3.12+, Clang, a C development
toolchain, CMake, `make`, `ar`, `size`, Perl and `curl`. Node.js is needed for
frontend checks. Valgrind is optional for local RSS runs and required for full
Linux memory collection. The supported distribution is a source checkout.

The native runner resolves `cc` under its fixed path, rather than your `CC`
environment variable. Confirm it resolves to Clang:

```sh
env PATH=/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin cc --version
python3 scripts/check_source.py
python3 -m crucible_schemes list
python3 -m crucible_schemes show ml-kem --release fips203-oqs016-v1
```

`check_source.py` runs the public source validation scope. It does not claim to
audit historical measurements or perform every native conformance experiment.

## Build a published reference and measure it

This example selects ML-KEM-512 explicitly:

```sh
mkdir -p .local/downloads
curl --fail --location --retry 3 --output .local/downloads/liboqs.tar.gz \
  https://codeload.github.com/open-quantum-safe/liboqs/tar.gz/5a1a854b0dc9f2141bdc771c555ee60c37950183
python3 scripts/build_liboqs.py --archive .local/downloads/liboqs.tar.gz \
  --output .local/oqs
python3 scripts/check_liboqs.py .local/oqs --output .local/oqs-kats.json
python3 -m crucible_schemes evaluate ml-kem --release fips203-oqs016-v1 \
  --configuration ml-kem-fips203-oqs016-v1-ml-kem-512 \
  --dependency .local/oqs/artifact.json --memory rss --output .local/mlkem512
```

The builder checks the pinned archive digest. The KAT checker runs the enabled
upstream algorithms. The separate `evaluate` command builds the selected adapter,
collects the standard native plan on your hardware, audits its receipts and
writes `.local/mlkem512/dashboard.html`. Retain the KAT output as separate library
evidence; it is not an adapter audit. All output directories must be new.

Always select a configuration for a bounded first run. Omitting it follows the
entire declared route. Use `parameters SCHEME --release RELEASE` to inspect other
aliases. `--memory full` adds the full Linux instruments and requires Valgrind.

Regenerate your dashboard without rerunning the implementation:

```sh
python3 -m crucible_schemes report-evaluation .local/mlkem512 \
  --output .local/mlkem512-rebuilt
```

## OpenSSL-based implementations

```sh
mkdir -p .local/downloads
curl --fail --location --retry 3 --output .local/downloads/openssl.tar.gz \
  https://github.com/openssl/openssl/releases/download/openssl-3.6.3/openssl-3.6.3.tar.gz
python3 scripts/build_openssl.py --archive .local/downloads/openssl.tar.gz \
  --output .local/openssl
python3 scripts/check_rsa_v5_native.py --dependency .local/openssl/artifact.json \
  --output .local/rsa-v5-checks.json
```

This builds the pinned `libcrypto.a` and checks RSA release 5 using the included
public fixtures. Other family-specific build/check scripts expose their inputs
with `--help`; parameterized Frodo, HQC, McEliece and NTRU research cores require
their corresponding derived build artifacts. Do not substitute a published
parameter-set library for a research configuration.

See [IMPLEMENTATION-CHOICES.md](IMPLEMENTATION-CHOICES.md) for conformance gaps and
[WORKFLOW.md](WORKFLOW.md) for dependency maps, implementation selection and
portable result bundles. Sharing newly built libraries or source adaptations also
requires their [third-party notices](THIRD-PARTY-NOTICES.md).
