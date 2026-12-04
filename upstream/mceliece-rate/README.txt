Rate-scaled Classic McEliece candidate

sources.json identifies each selected file from liboqs commit
5a1a854b0dc9f2141bdc771c555ee60c37950183, component
src/kem/classic_mceliece/pqclean_mceliece348864_clean. The component's
public-domain LICENSE is retained in every generated source directory.
Original upstream source/history is not vendored here.

The four C/header templates in this directory are original Crucible code,
under the repository's MIT license. They generalize polynomial-basis field
arithmetic, apply canonical Benes controls at any chosen field width, and
implement the bounded seeded KEM with explicit canonical serialization.

The builder retains the pinned upstream key polynomial generator, matrix
generation/elimination, Berlekamp-Massey decoder, syndrome/roots, sorting and
canonical control-bit algorithm. It changes field/extension parameters,
coefficient wire widths, non-byte-aligned public-row extraction, bit reversal,
and provider/platform interfaces as recorded in the generated source inventory.
The canonical control-bit generator gets an explicit failure return instead
of repeating an identical failed self-check forever; cleansing sizes are fixed.
No public-column pivot repair, changed error weight or secret/key cache is added.

The frozen Python transcript fixture was generated independently from the
general-parameter algebraic reference. Its public field representations and
expected public/ciphertext/shared-secret hashes cover all 63 exact tuples.
The published endpoint is additionally compared byte for byte, including the
full private key, with a separately compiled original component. These tests
are finite conformance evidence, not a program or side-channel proof.
