# Third-party sources and notices

This inventory covers the implementation repository's source distribution.
Original Crucible code remains under the [project MIT license](../LICENSE),
including original project code preserved under `upstream/` and `evaluation/`.
Directory names and source hashes do not change third-party terms. See
[LICENSING.md](LICENSING.md) for the distinction between code licensing and
authorization to publish historical research or participant material.

## Material included in the source tree

| Material | Location and attribution | Applicable notice |
|---|---|---|
| RFC 9180 test vectors | `evaluation/examples/dhkem/adapter.c`, common KEM inputs/results from Appendix A.1.1 and A.1.2; R. Barnes, K. Bhargavan, B. Lipp and C. Wood, February 2022 | [Adjacent IETF Trust / Revised BSD notice](../evaluation/examples/dhkem/rfc9180-LICENSE.txt); [original RFC](https://www.rfc-editor.org/rfc/rfc9180.html#appendix-A.1). Retain this notice with copies of the example. |
| RFC 9690 test vectors | `tests/fixtures/rsa-kem-v5/rfc9690-rsa-kem.json`; R. Housley and S. Turner, February 2025 | [Existing IETF Trust / Revised BSD notice](../tests/fixtures/rsa-kem-v5/rfc9690-LICENSE.txt) and [extraction provenance](../tests/fixtures/rsa-kem-v5/provenance.json); [original RFC](https://www.rfc-editor.org/rfc/rfc9690.html#appendix-D). |

The selected original project source retains its lineage in
`SOURCE-PROVENANCE.json`. The original project snapshot and private archive are
not included. Preserve the project license and the adjacent fixture notices when
redistributing the measurement tools or examples.

## Separately obtained build inputs

The following are downloaded build dependencies, not a grant to redistribute a
compiled library or a derived source directory under Crucible's MIT license.
Keep the original license and attribution files when distributing their source
or binaries, including required notices for linked components.

| Input pinned by the build recipes | Terms and primary source |
|---|---|
| liboqs 0.16.0, commit `5a1a854b0dc9f2141bdc771c555ee60c37950183` | [MIT for liboqs generally, with explicit component exceptions](https://github.com/open-quantum-safe/liboqs/blob/5a1a854b0dc9f2141bdc771c555ee60c37950183/LICENSE.txt). Algorithm and common-primitive subdirectories retain their own terms. |
| ML-KEM through that liboqs pin: mlkem-native `0ba906cb14b1c241476134d7403a811b382ca498` | [`mlkem/*` source: Apache-2.0 OR ISC OR MIT](https://github.com/pq-code-package/mlkem-native/blob/0ba906cb14b1c241476134d7403a811b382ca498/LICENSE); retain the file-specific copyright holders. |
| FrodoKEM through that liboqs pin: Microsoft PQCrypto-LWEKE `a2f9dec8917ccc3464b3378d46b140fa7353320d` | [MIT, copyright Microsoft Corporation](https://github.com/microsoft/PQCrypto-LWEKE/blob/a2f9dec8917ccc3464b3378d46b140fa7353320d/LICENSE). `scripts/build_frodo_research.py` makes parameter substitutions in this source. |
| HQC through that liboqs pin: upstream `161cd4fdf6b4a5198cf40b3a1243f9f27f13e03d` | [Pinned liboqs component metadata declares public domain](https://github.com/open-quantum-safe/liboqs/blob/5a1a854b0dc9f2141bdc771c555ee60c37950183/docs/algorithms/kem/hqc.yml). |
| HQC v5.1 candidate: authors' commit `06567ccbad10580d78dd7863b15d23f41076d57f` | [Original LICENSE](https://gitlab.com/pqc-hqc/hqc/-/blob/06567ccbad10580d78dd7863b15d23f41076d57f/LICENSE) declares public domain and preserves the FIPS202/PQClean lineage. The [exact object inventory](../upstream/hqc-v51/sources.json) includes LICENSE; every generated source directory retains it. This newer candidate is separate from the older liboqs construction. |
| Classic McEliece through that liboqs pin: PQClean `1eacfdafc15ddc5d5759d0b85b4cef26627df181` | [Included component public-domain notice](https://github.com/open-quantum-safe/liboqs/blob/5a1a854b0dc9f2141bdc771c555ee60c37950183/src/kem/classic_mceliece/pqclean_mceliece348864_clean/LICENSE). |
| Rate-scaled Classic McEliece candidate derived from that component | The same public-domain component notice is retained in every generated source directory. [Exact source inventory and modification scope](../upstream/mceliece-rate/README.txt) separate pinned upstream algorithms from original MIT-licensed Crucible templates. OpenSSL's terms also apply to linked builds. |
| sntrup761 through that liboqs pin: OpenSSH `1cc936b2fabffeac7fff14ca1070d7d7a317ab7b` | [Included public-domain notice and named authors](https://github.com/open-quantum-safe/liboqs/blob/5a1a854b0dc9f2141bdc771c555ee60c37950183/src/kem/ntruprime/sntrup761_openssh/LICENSE). This is distinct from the 2020 reference below. |
| OpenSSL 3.6.3 | [Apache-2.0](https://github.com/openssl/openssl/blob/openssl-3.6.3/LICENSE.txt). Redistributing source or linked binaries requires the license and applicable retained notices; modified files need change notices. |
| NTRU Prime reference archive `ntruprime-20201007.tar.gz`, SHA-256 `280e5dad090144446a49cc0e283163b8167a7961f5ccb183817501fcc3b695ce` | [Authors' original archive](https://ntruprime.cr.yp.to/nist/ntruprime-20201007.tar.gz), used by `scripts/build_sntrup_research.py` and preserved builders. The exact archive inspected has no standalone license file or license declaration for the selected reference sources. Terms for redistributing that code or copied adaptations remain to be established; the newer libntruprime license is not substituted for them. |

The source-only candidate does not include generated dependency trees or linked
executables. A distribution that adds them needs a component notice review for
its actual contents. In particular, copying only a Frodo/HQC source subdirectory,
or retaining only static libraries and headers, does not by itself carry all
outer license notices.
