# Resource baseline decisions

The default comparison uses six quantities: complete public-key bytes, ciphertext
bytes, public-setup delivery bytes, and separate warmed KeyGen/Encaps/Decaps median
times. They expose useful application costs without a combined score or a hidden
exchange rate between bandwidth and computation.

Process RSS is an opt-in deployment metric. It includes resident libraries,
initialization and caller buffers, so a common process floor can obscure an
algorithm's memory growth. Keep baseline RSS, stack watermarks and tracked
heap-plus-stack measurements separate. Do not subtract unrelated process peaks
or add maxima from different executions.

The default native plan uses five workers, each with a first exchange, three
warmups and twenty measured fresh-key exchanges: 100 observations per operation.
It retains medians, quartiles, means, full samples and worker identities. These
are descriptive statistics, not confidence intervals or future worst-case bounds.
Per-key work stays inside the operation; prepared-key, batching and multithreaded
workloads need separately named profiles. Elapsed time is the primary clock.

Use `--memory rss` for a small local iteration. Request stack/Massif collection
when investigating memory behavior; instrumentation time never becomes KEM time.
For a close A/B performance claim, alternate fresh repetitions. A fresh fixed
configuration before and after a larger batch can reveal drift; the scheduler
does not automatically provide that control or normalize results by it.

Included historical machine declarations describe an Apple M5 host and a
two-vCPU, 4-GiB Debian ARM64 VM with guest CPU affinity and OS-managed host
scheduling/frequency. That is a useful named platform context, not a portable
ranking or access to a current reference worker. New local runs record their own
environment. New reference collection requires a separately qualified profile
epoch; retaining an old declaration does not qualify a machine.

Implementation optimization and provider choices matter as much as machine
selection; see [IMPLEMENTATION-CHOICES.md](IMPLEMENTATION-CHOICES.md). Empirical
costs remain separate from correctness claims, security estimates and conditional
attack-work bounds as defined in [RESOURCE-MODELS.md](RESOURCE-MODELS.md).
