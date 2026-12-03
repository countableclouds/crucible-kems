# RSA KEM

One family package; each construction release keeps its own specification,
parameter domain, stages, native backend and evidence identity.

| Release | Kind | Configurations | Native backend |
|---|---|---:|---|
| [4](constructions/4/definition.json) | research | 50 | native-adapter |
| [5](constructions/5/definition.json) | research candidate | 50 | native-adapter |

A native backend means the code path exists, not that all implementations are
independently validated or production-ready. See the [implementation review](../../docs/IMPLEMENTATION-CHOICES.md)
and [reproduction commands](../../docs/REPRODUCING.md).

The default research release is `4`. Use `--release` to select among the releases listed above explicitly. `parameters` lists admitted tuples;
`costs` inspects one without executing scheme code.

Release 5 follows the RFC 9690 KEM/KDF direction and has a separately retained
native batch. It is an explicit candidate, not the current admitted default.
See the [implementation review](../../docs/IMPLEMENTATION-CHOICES.md).
