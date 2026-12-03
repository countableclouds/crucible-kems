# What resource numbers mean

Crucible uses a **project-specific measurement procedure** built on standard
OS/tool instruments and versioned local probes. Results are **machine-specific
observations**. Its theoretical attack accounts answer a different question.
Every value must identify its exact construction and configuration, method,
units, source and assumptions.

| Quantity | Meaning | Required context |
|---|---|---|
| Encoded bytes | Length of a specified serialized object or exchange | Encoding, setup delivery and key-reuse convention; private-key storage is separate from communication |
| Honest-operation time | Observed KeyGen, Encaps or Decaps duration | Implementation, build, machine, workload, sample statistic and failures |
| Observed memory | Process RSS, stack watermark or tracked heap + stack | Instrument, platform, lifetime, included components and sampling limits |
| Classical attack work | A sufficient work budget for a specified recovery strategy | Bit-RAM model, success argument, storage, preprocessing and premises |
| Quantum attack resources | Logical Toffoli count with companion resources | Gate set, success argument, qubits, other gates, depth and classical work/storage |

## Measuring an implementation

The native baseline times serialized operations with fresh keys. Required
randomness, validation, arithmetic, hashing, internal allocation, serialization
and temporary operation cleanup are inside the call. Process startup, fixed
public/library initialization, caller buffer allocation and post-call agreement
checks are outside it. Initialization and first-call observations are retained
separately. Prepared keys, batching and other setup policies need distinct profiles.

The current default uses five workers, each with a first exchange, three warmups
and twenty measured exchanges: 100 timed samples per operation. Medians and
quartiles describe those samples; they are not confidence intervals or tail
guarantees. Retain every planned outcome and all raw samples. Instrumented memory
timings never enter the runtime curve. Read the selected report's actual plan;
older reports keep their original methods and dates. See
[measurement profiles](MEASUREMENT-PROFILES.md) and the
[reference-worker procedure](REFERENCE-WORKER.md).

RSS is a process deployment observation, including resident dependencies and
buffers. Stack watermark and Massif track other scopes. None is a universal
algorithm RAM requirement or a worst-case guarantee. Do not add peaks from
different runs or subtract an unrelated baseline. The [memory contract](MEMORY.md)
records instrument limitations; [Massif's manual](https://valgrind.org/docs/manual/ms-manual.html)
explains its heap/stack and snapshot accounting.

These choices address the operation, platform, size and memory questions in
[NIST's PQC submission requirements, §2.B.2](https://csrc.nist.gov/Projects/Post-Quantum-Cryptography/Post-Quantum-Cryptography-Standardization/Submission-Requirements/Algo-Specs-%28PQC%29).
NIST's [cost criteria](https://csrc.nist.gov/Projects/Post-Quantum-Cryptography/Post-Quantum-Cryptography-Standardization/Evaluation-Criteria/Cost-%28Evaluation-Criteria%29)
also distinguish fresh and cached-key workloads. Neither source prescribes
Crucible's sampling plan or approves its machine, schema or results.

## Accounting for attacks

The website's separate attack analyses use one fresh honest KEM transcript and
complete shared-key recovery, without a decapsulation oracle. All attack setup
is charged to that target. The classical plot shows **log₂(W)**: a finite budget
within which a named strategy succeeds with probability at least one half under
its stated premises. This is not a security lower bound, expected runtime or
claim that the best known attack costs W. Equal upper bounds do not establish
equal security; an inefficient strategy can have a large bound.

`crucible-bit-ram-v1` charges one unit per Boolean operation on at most two bits
and per one-bit indirect memory read/write, independently of memory capacity.
Address arithmetic and control are additional work; fixed wiring is free.
Memory capacity is unrestricted, with peak stored bits reported separately.
This convention follows the bit-RAM discussion in
[NIST IR 8413-upd1, Appendix B](https://nvlpubs.nist.gov/nistpubs/ir/2022/NIST.IR.8413-upd1.pdf#page=90)
and the [December 2023 Kyber512 FAQ](https://csrc.nist.gov/csrc/media/Projects/post-quantum-cryptography/documents/faq/Kyber-512-FAQ.pdf).
Crucible's arithmetic algorithms, finite constants and success derivations remain
its own reviewable accounts. RAM operations are not CPU cycles or seconds.

`logical-clifford-toffoli-v1` counts ideal logical circuits with arbitrary
connectivity. Toffoli gates are one conventional resource; retain the other gate
counts, measurements/resets, peak logical qubits, depth and classical controller
costs. Published estimates likewise report multiple logical resources and need
additional assumptions to predict physical resources
([Gidney–Ekerå](https://arxiv.org/abs/1905.09749)). Do not combine classical and
quantum counts, halve a classical exponent, or infer physical runtime from a
logical gate count. This repository's operation measurements generate neither
attack curve nor a NIST security category.

## Reproducing or proposing a result

Pin the construction/configuration, implementation, dependencies, build and
method. For measurements, retain the machine profile, exact commands, operation
boundary, sampling plan, raw outcomes and original collection date. Rebuilding a
report checks retained evidence; rerunning collection is a new observation.

For attacks, also pin the algorithm, input distribution, success event, finite
stopping rule, work/storage derivation and every premise. Preserve exact integer
budgets; logarithms are display values. Compare only after reconciling units,
success, setup, storage and parallelism. Distinguish a reproduced calculation
from independent review of the argument. Missing evidence remains unknown.

Use [authoring](AUTHORING.md), [reproduction](REPRODUCING.md) and
[comparison](COMPARISON.md) instructions for the concrete package workflow.
