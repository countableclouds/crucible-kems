# Classic McEliece

One family package; each construction release keeps its own specification,
parameter domain, stages, native backend and evidence identity.

| Release | Kind | Configurations | Native backend |
|---|---|---:|---|
| [length-research-v1](constructions/length-research-v1/definition.json) | research | 50 | native-adapter |
| [20221023-oqs016-v1](constructions/20221023-oqs016-v1/definition.json) | published-reference | 5 | native-adapter |

A native backend means the code path exists, not that all implementations are
independently validated or production-ready. See the [implementation review](../../docs/IMPLEMENTATION-CHOICES.md)
and [reproduction commands](../../docs/REPRODUCING.md).

The default research release is `length-research-v1`. Use `--release` to select among the releases listed above explicitly. `parameters` lists admitted tuples;
`costs` inspects one without executing scheme code.
