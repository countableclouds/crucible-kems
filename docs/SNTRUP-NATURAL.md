# Natural Streamlined NTRU Prime parameters

Construction `sntrup/4` is a candidate progression with 18 settings. The default
remains `sntrup/3`; no website binding or automatic measurement selects version 4.

Choose prime degrees $p\equiv1\pmod4$, from 5 through 653. Keep the published
sntrup653 weight density: $w=\max(1,\lfloor288p/653\rfloor)$. Choose the first
prime $q\equiv1\pmod6$ between $16w+1$ and $16p$ for which $X^p-X-1$ is
irreducible modulo $q$. Omit a degree if none exists. This arithmetic rule
produces `(5,79,2)` through the exact published `(653,4621,288)` endpoint.

The linear upper bound on the modulus is a design choice that avoids inflating
it without limit at an inconvenient degree. The field constraints cause gaps;
omitted degrees are not declared insecure. No attack estimator, bit target or
communication optimizer selects the tuples. This is neither a global optimum
nor a proof of increasing security. The endpoint bounds this release, rather
than precluding a future larger construction.

The published 2020 encoding, confirmation and key derivation are retained. The
research core uses exact rejection sampling and uniformly chosen supports and
signs instead of the original near-uniform maps. The smallest configuration has
40 encapsulation inputs; the KEM output remains 32 bytes at every configuration.

The standard coefficient argument gives $8w<q/2$. Together with the certified
quotient field and required invertibility modulo 3, this gives perfect honest
agreement for the mathematical construction. Program conformance, bounded
operation completion, randomness assumptions and side channels are separate.
Local tests do not prove a program-refinement or hardness theorem. The current
passive recovery claim is scoped to the exact rounded-product problem and hash
model; no new numerical classical or quantum attack curve is supplied.

The exact scientific specification is
`schemes/sntrup/constructions/4/specification.json`. Configuration identities bind
its bytes. Earlier construction identities and evidence are preserved.

To reproduce selection, with Sage installed:

```sh
sage -python scripts/check_sntrup_natural_parameters.py
```

Build from the pinned 2020 NTRU Prime source archive and a verified OpenSSL
dependency record, then run the independent native conformance checker:

```sh
python3 scripts/build_sntrup_research.py --release 4 \
  --archive /path/to/ntruprime-20201007.tar.gz \
  --dependency /path/to/openssl/artifact.json --output .local/sntrup4
python3 scripts/check_sntrup_native.py --release 4 \
  --dependency .local/sntrup4/artifact.json --output .local/sntrup4-check
```

The checker compares each setting against separate Python ring arithmetic,
encodings and decapsulation, including fixed-input encapsulations, malformed
lengths, implicit rejection and sampler support. The corresponding website
candidate also checks the published sntrup653 decapsulation vectors. Linux
qualification and fresh reference-resource evidence remain necessary before
adoption; existing reports must not be re-labelled as this construction.

Source: [NTRU Prime specification, 7 October 2020](https://ntruprime.cr.yp.to/nist/ntruprime-20201007.pdf),
especially the general parameter domain, coefficient argument and KEM transform.
