HQC v5.1 candidate build input

sources.json pins 28 Git objects from the public HQC authors' repository at
06567ccbad10580d78dd7863b15d23f41076d57f. No upstream source/history is vendored
here. scripts/prepare_hqc_source.py obtains that exact commit; the builder
verifies every source hash before compiling and retains LICENSE in each output.

The upstream LICENSE declares public domain and names the FIPS202/PQClean
lineage. Those terms, including the original notices in individual files, stay
with the generated sources; Crucible's MIT license is not substituted for them.

scripts/build_hqc_staged.py changes only parameter constants, derived RS tables,
API sizes/research labels, three unused x86 header includes and an exact
configuration header. The final point matches HQC v5.1 HQC-1. Intermediate
points are project-defined research parameters, not official HQC parameter sets.
The operation adapter and separate OpenSSL entropy provider are original code.

Registering this source candidate does not activate challenges or graph
publication. Its published endpoint failure bound still requires the stated
exact-specification review; source tests do not grant that exception.
