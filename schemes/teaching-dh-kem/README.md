# Finite-field DH

One family package; each construction release keeps its own specification,
parameter domain, stages, native backend and evidence identity.

| Release | Kind | Configurations | Native backend |
|---|---|---:|---|
| [7](constructions/7/definition.json) | research | 50 | native-adapter |

A native backend means the code path exists, not that all implementations are
independently validated or production-ready. See the [implementation review](../../docs/IMPLEMENTATION-CHOICES.md)
and [reproduction commands](../../docs/REPRODUCING.md).

The default research release is `7`. Use `--release` to select among the releases listed above explicitly. `parameters` lists admitted tuples;
`costs` inspects one without executing scheme code.
