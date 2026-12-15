# A durable reference worker

For a website refresh, use the [complete reference campaign](PUBLICATION.md).
The individual jobs below are useful for local experiments and historical
replay. A single job or a cached observation cannot refresh the website.

Use a named Linux machine profile and one durable store for deliberate reference
measurements. The existing native collectors, operation boundaries and sampling
remain unchanged. This workflow adds a machine check, retained dependencies,
serial scheduling and explicit reuse of previous observations.

The first durable local reference is `lima-apple-m5-20261201-v2`: a two-vCPU, 4-GiB Debian
13 ARM64 VM on an Apple M5, pinned to guest CPU 0. It is an operator-controlled
reference, not a fixed-frequency bare-metal benchmark or independent attestation.
Physical-host load and scheduling still matter. The website does not run these
jobs, and these commands do not publish results or admit schemes.

That archived profile predates the explicit collector execution-environment
identity. It remains valid for offline inspection and `reference-report`, but
the current producer refuses it for `reference-check` or fresh collection.
The operator must deliberately requalify the worker and create a new named
profile epoch; do not edit the v1/v2 profiles or relabel their evidence. No
replacement official epoch has been qualified by this source-only correction.

## One-time setup

Start with the [toolchain setup](REPRODUCING.md#toolchain-setup), including Clang
selected as `cc` on the native runner's fixed path. Install Valgrind before
freezing a profile intended for full memory collection. Choose a CPU from
`python3 -c 'import os; print(sorted(os.sched_getaffinity(0)))'`; CPU 0 in the
example must be available to your process.

Keep the worker's source, profiles, dependencies and measurements under
`/var/lib/crucible-reference`, owned by the non-root measurement operator. Do not
use `/tmp` or `/var/tmp`: normal cleanup previously removed unused build inputs
there. One store is shared by all reference jobs on this worker.
An administrator can create the parent directory for the measurement operator:

```sh
sudo install -d -o "$(id -u)" -g "$(id -g)" /var/lib/crucible-reference
```

Record the physical CPU, memory and VM settings in a small JSON declaration,
without hostnames, serial numbers or personal identifiers. Then establish a
profile explicitly:

For example, `physical-host.json` can contain the following structure, with values
replaced by your actual hardware and VM settings:

```json
{
  "cpu": "your physical CPU model",
  "memory_bytes": 25769803776,
  "virtualization": "your hypervisor and version, or bare metal",
  "guest": {"architecture": "aarch64", "cpus": 2, "memory_bytes": 4294967296}
}
```

```sh
python3 -m crucible_schemes reference-init \
  --name reference-arm64-v1 --cpu 0 \
  --physical-host physical-host.json \
  --profile /var/lib/crucible-reference/profiles/reference-arm64-v1.json
```

The profile freezes CPU/ISA identifiers, guest RAM, OS/kernel, virtualization,
affinity, libc, installed-package fingerprint, compiler/tool binaries and
versions, compiler target/macros, system/compiler headers, Python, and the
measurement policy. Sampled clock speed, available memory, load and timestamps
remain observations. The physical-host declaration is not remotely attested.
New profiles also freeze the collectors' sanitized execution environment and
tool-resolution policy. Native compiler/tool hashes use the runner's fixed path;
Valgrind is resolved from the operator's path, as its collector does, and then
executed by that explicit path. Compiler resource headers come from the selected
`cc`. A shell-only compiler cannot supply the identity of a different compiler
used by the native build.
The executable hash follows symlinks, while the version probe preserves the
collector's invocation (for example `cc`). A compiler driver can report different
installation paths when invoked through a resolved path instead of that alias.
Valgrind retains its collector's resolved-path invocation. Both are recorded.
This initial implementation expects a Debian-family Linux worker with `cc`,
Clang and `dpkg-query`; full memory collection also needs Valgrind.

An independent contributor can use this procedure to collect the same instruments
under their own named profile. Matching a CPU label or VM size does not reproduce
the archived official epoch or promise identical timings. The saved profile,
package list and VM configuration document that epoch; they are not a bootable
system snapshot or an automatic recipe for recreating every installed byte.

The restart trial exposed a 4-KiB change in Linux `MemTotal` with unchanged VM
hardware. The final profile therefore pins the online/offline memory-block
topology and retains usable RAM as an observation, allowing at most 1 MiB of
boot-reservation variation from the frozen baseline. Larger usable-RAM changes
or any memory-block change fail. The tolerance is explicit and bounded; raw
observations are retained. Only graph records with this bound reference profile
normalize that field. Historical/unprofiled records keep their original strict
identity. The initial v1 profile and its measurements remain archived.
Linux documents [MemTotal as usable RAM](https://docs.kernel.org/filesystems/proc.html)
and [memory-block topology separately](https://docs.kernel.org/admin-guide/mm/memory-hotplug.html).

An OS, compiler or hardware change fails the check. Create a new named profile
after reviewing that change; never rewrite an earlier profile to make it pass.
Do not disable security updates to preserve a comparison identity. The profiles
identify measurement epochs, not a promise that one machine stays unchanged
forever. Different epochs remain separate observations/comparison profiles.

```sh
python3 -m crucible_schemes reference-check --profile /path/to/profile.json
```

Prepare a dependency through the [pinned build commands](REPRODUCING.md#build-a-published-reference-and-measure-it), or retain an
already reviewed local artifact before its original build directory disappears:

```sh
python3 -m crucible_schemes retain-dependency /path/to/artifact.json \
  --store /var/lib/crucible-reference/store-v1
```

Use the printed artifact path. This copies static libraries and complete include
trees into content-addressed storage, retaining the original build record and
an explicit relocation record. It does not rebuild the library, rerun its KATs
or manufacture independent build assurance. Configuration bindings are retained;
a configuration-specific library cannot be used for another tuple. Missing or
modified bytes fail instead of silently rebuilding with different inputs.

## Routine measurements

```sh
python3 -m crucible_schemes reference-evaluate teaching-dh-kem --release 7 \
  --configuration dh-v7-tier-1 --configuration dh-v7-tier-25 \
  --configuration dh-v7-tier-50 \
  --profile /path/to/profile.json \
  --store /var/lib/crucible-reference/store-v1 \
  --dependency /path/to/retained/artifact.json \
  --output /var/lib/crucible-reference/reports/dh-20261201
```

No selection flags means the declared stage route. Exact configuration hashes
and `--parameters` work as in `evaluate`; `--dependency-map` supports libraries
compiled for particular tuples. A new output directory is required each time.

For each tuple, the command either measures once or reuses a completed matching
observation. The identity includes the exact definition, implementation sources,
parameters, dependency record/libraries/headers, machine profile, measurement
producer and sampling/instrument choices. The cache is a trusted local operator
store, not a location to accept untrusted uploaded benchmark claims.

Reused evidence keeps its original samples, timestamps, build and history.
Every reuse rechecks the portable inventory and numerical receipts. It is
neither a new experiment nor a fresh correctness test. Adding a previously
unmeasured tuple need not rerun the other selected tuples. A definition or
producer change conservatively invalidates affected keys; this version may
repeat more work than strictly necessary rather than infer scientific equivalence.

The default `--memory full` retains the standard 100 native observations per
operation, fresh RSS trials, companion stack trials and separate Massif trials.
For runtime/RSS-only work, explicitly select `--memory rss`. That is a different
request with the omitted instruments clearly marked. Instrumented elapsed
times never become cryptographic runtime measurements. See
[measurement profiles](MEASUREMENT-PROFILES.md) for the quantities and boundaries.

Failures and interrupted attempts remain durable. They are not automatically
retried or replaced with a successful-looking average. After inspection, use
`--rerun-reason 'reason'` for a deliberate new attempt. This repeats the selected
tuples, including any successful ones; select only the tuples you intend to
repeat. The most recent deliberately completed attempt is selected, never the
fastest. All earlier attempt records remain visible in `batch.json`.

One store-wide process lock prevents overlapping jobs using this workflow. It
does not stop unrelated host activity or an operator bypassing the workflow.
Keep the physical host quiet during new collection. A killed process releases
the lock; its unfinished attempt remains and requires an explicit decision.

## Reports, retention and recovery

The output contains `dashboard.html`, `resources.json`, `batch.json`, the exact
machine profile, per-configuration portable evaluations and `inventory.json`.
The dashboard links to `measurement-settings.html`, a readable account of the
physical host, VM, OS, compiler, sampling, affinity and measurement boundaries.
Its accompanying `measurement-settings.json` retains exact build commands,
binary/library/source identities and links to every raw receipt, along with
original collection times and reuse history. Report generation checks these
against the frozen requests, executed plans and actual receipt environments;
changing a machine label cannot relabel an observation as another machine.
Graph metadata links to the detailed batch instead of duplicating its dependency
inventories. Original inputs, dates, failures and reuse decisions stay inspectable.

```sh
python3 -m crucible_schemes reference-report /path/to/saved/report \
  --output /path/to/new/render
```

This verifies inventories and numerical receipts, and runs no scheme code. It
works without the reference VM, compiler or original binaries. Presentation
changes belong in `reference_reports.py`/the dashboard and do not invalidate
measurement inputs. Keep the corresponding producer sources with the evidence.

The private archive retains earlier reference experiments, including the RSA-v5
candidate. Those experiment bundles are not included in this public source
distribution. Use the procedures above to create and retain your own evidence.

Native execution removes interpreter overhead but does not establish equal
optimization quality across implementations. Compare matched operation,
procedure and machine profiles, and keep implementation identities visible.
Another computer gets a distinct profile rather than a timing normalization.

Back up profiles, the store (including indexes, failed attempts and dependency
bytes), and source snapshots to a second disk/location. The store is durable
across worker restarts, not automatically replicated. Restoring portable reports
on another machine permits inspection and graph rendering. Collecting new
measurements on another machine requires its own checked profile. Preserve old
absolute build paths as provenance rather than editing historical receipts.

The existing GitHub publication workflow remains separate. It still requires
reviewed bindings and GitHub provenance; these local batches are not a shortcut
around those checks and are not automatically imported into the live website.
No new service, paid runner or scheduled measurement job is required here.

## Validation and limits

`scripts/check_reference_workflow.py` exercises three DH configurations, reuse,
one additional configuration, ML-KEM-512 with all instruments, and offline report
regeneration. It requires explicit reviewed dependencies and a fresh measurement
store; it never downloads or publishes. Unit tests cover drift, failed/interrupted
attempts, concurrent jobs, changed inputs, corrupted evidence and dependency
retention. The earlier timing and restart/restore evidence belongs to the separate private
archive; source tests do not reproduce or attest those experiments.

This is not a full-catalogue recollection or a tail-latency guarantee. Expensive
key generation and instrumentation still take real time on a fresh run.
Fresh-process hosting feasibility, with its provisional time/cgroup caps, remains
a separate [feasibility check](FEASIBILITY.md); warm graph medians do not establish
that every challenge issuance fits those caps. Shared cached file pages also
make cgroup memory accounting different from process RSS. Keep those scopes
separate, and do not introduce a misleading combined RAM graph.
