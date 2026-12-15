# Comparable resource measurements

Use the [reference worker](REFERENCE-WORKER.md) for the website comparison.
Every release in one comparison runs on the same declared VM. A single
campaign measures all selected levels, and a separate reader rebuilds every
chart before a website change can be reviewed. The operator initiates each
campaign. There is no scheduled upload or website credential on the VM.

GitHub-hosted runners remain useful for diagnostics. An individual run can
identify missing dependencies, measure coverage and retain failures. Its
timings cannot replace website measurements. Do not compare timings across
runners or convert old times by multiplying them by a processor speed ratio.
Byte counts are independent of the timing host for the same encoding.

## What gets measured

`publication/reference-cohort.json` pins the machine profile, route order,
configuration count and exact binding digest per website release. The
catalogue combines the existing 17 historical bindings with four additions
that were previously present only in the website's reference packages.
The 11 current routes cover 490 levels. A change to a definition, selected
implementation, protocol mapping or stage order requires a fresh review.

Run `python3 -m crucible_schemes.reference_campaign plan` in the reviewed
checkout. Compare the emitted plan digest with the independent reader.
The digest includes the producer, preparation recipes and sampling policy.
Retain the commit, source archive digest and dependency receipts separately.

For each level, five single-threaded workers run serially on one pinned
vCPU. Each performs three warmups and 20 timed trials per operation.
The summary reports the median of 100 warm timings for key generation,
encapsulation and decapsulation separately. Five process peak RSS samples
per operation are recorded separately. The complete run therefore contains
147,000 timings and 7,350 RSS samples. The stack and heap instruments are
outside this contract. A missing or failed required measurement blocks the
whole comparison. Adapter self-tests must succeed where implemented. A
worker failure or a failed self-test disqualifies the whole run, even
when the timing and RSS samples are complete. An explicitly unsupported
optional test is recorded separately. These checks do not establish
cryptographic security. Operation times alone say nothing about attack cost.

## Prepare the existing machine

Use the non-login measurement account through the approved operator path,
a clean checkout of the reviewed commit and a new durable workspace on the
evidence volume. Use one operator at a time. Leave the second vCPU free while
measuring. Complete updates, build work and backups outside the measured
interval and keep normal maintenance enabled. Check the host-wide operator
lock and that no earlier worker, maintenance or backup unit is running.
This workflow does not manage access, updates or billing.

On this host the supervisor takes the existing exclusive
`/var/lib/crucible-reference/.host.lock` with nonblocking `flock`, then runs
each host command below as `crucible-measure`. Run the independent audit
off-host. Set `COMMIT` to the full ID of the reviewed source that was
installed and use a new durable path for `WORK`. The
profile must already exist. It pins CPU affinity, toolchain, guest OS,
machine, memory configuration, launch policy and sampling. Check that
the selected host and declaration match the reviewed provisioning receipt.

```sh
python3 -m crucible_schemes reference-check --profile "$PROFILE"
python3 -m crucible_schemes.reference_campaign prepare \
  --profile "$PROFILE" --root "$WORK" --source-commit "$COMMIT"
python3 -m crucible_schemes reference-qualification-init \
  --campaign "$WORK/qualification" --profile "$PROFILE" --store "$WORK"
```

Preparation builds the pinned dependencies on this VM before any benchmark.
It records hashes of each individual configuration request. Repeating it
checks the original inputs and skips work when they are unchanged. Preserve
partial builds if preparation fails. Never replace a historical profile after
a software or hardware change. Establish a new named epoch with
`reference-init` and review its digest before starting a new comparison.
For a replacement qualification include `--previous OLD --reason "…"` on
initialization and keep the previous complete evidence.

## Qualify and collect

Run one session at a time using the same checkout and store. Use session
numbers 1, 2 and 3 in order, leaving at least 30 minutes after the preceding
session. At least two distinct boots must be represented. Coordinate any
necessary reboot with the machine owner. Verify the evidence volume and
profile again after a reboot.

```sh
python3 -m crucible_schemes reference-qualification-session \
  --campaign "$WORK/qualification" --number "$NUMBER"
```

After all three sessions, check the report and collect the full cohort.

```sh
python3 -m crucible_schemes reference-qualification-report \
  --campaign "$WORK/qualification"
python3 -m crucible_schemes.reference_campaign collect \
  --root "$WORK" --profile "$PROFILE" --qualification "$WORK/qualification"
```

Version 4 of qualification uses a dependent integer loop and four memory
sweeps. Every early and late phase takes seven samples of each, reversing
the order on alternate rounds. The same checks bracket every scheme.
Each observation must have the expected work, buffer size and checksum
and last at least 50 ms. No paging and at most 1% observed CPU steal are
allowed per window. For each control in each phase the summed process CPU
and elapsed durations must agree to within 5%. Use the same executable
throughout qualification and collection.

For integer work, 4 MiB and 8 MiB, allow up to 5% timing variation.
For the 64 MiB stress test, allow up to 10%. Apply each limit to the
early and late medians in a window, the three session medians, the six
qualification phases and all 28 phases together. In a window, divide the
difference by the median of all 14 samples. Across windows, divide the
range of medians by their median. Report variation over 5% at 16 MiB in
`diagnostics`. The 5% process CPU time check applies at every size.

Use a new qualification and collection. A version 3 campaign can be
linked as a predecessor, even though its timing policy differs. Its
observations cannot qualify under version 4.
Review [the measurements behind this choice](REFERENCE-CONTROLS.md)
before interpreting a comparison. These checks screen for machine drift.
They give no error bound on individual KEM timings. Reconstruct and review
the worker timings independently. Some operations, especially randomized
key generation, vary substantially even on a stable host. Inspect their
raw distributions.

Once the original measurements pass, keep the same boot, CPU and store
lock for five more rounds. Each round runs one fresh timing worker on
every setting in the original order. The collector verifies the local
executable against the measured build before each launch. Retain the five
numeric records in `evidence/repeat/` with the full evidence directory.
This adds 147,000 calls for independent verification. These observations
never contribute to a graph median.

An interrupted or failed comparison is retained for diagnosis. No failed
scheme is dropped. Repeating a successful collection only audits it again.
A fresh attempt uses a new workspace with a documented reason and a link
to earlier evidence. Never retry a campaign until a favorable timing appears.

## Independent verification and publication

Restore the complete evidence directory on a separate reader. Use the
same reviewed source, a clean output directory and no measurement VM
connection. The reader never executes binaries from the evidence.

```sh
python3 -m crucible_schemes.reference_campaign audit \
  --evidence "$RESTORED/evidence" --output "$CANDIDATE" --source-commit "$(git rev-parse HEAD)"
```

The reader verifies profile, controls, request history, inventory, sampling,
every original operation receipt and every reconstructed graph. An intact
candidate includes one ZIP per scheme and `candidate.json`. Retain the
original evidence, restored copy, failed attempts and independent audit
digest. The candidate is ready for review only. No upload, activation,
schema change or score change occurs. Use the website's reviewed package
import process to validate every binding against its actual protocol, check
the machine epoch, and review the single coordinated chart change. Keep
prior reports and original dates available by exact report ID.

The 15 December machine profile starts a new epoch after an OS update
changed the kernel, C library, headers and installed packages. The CPU,
compiler, workload and memory tolerance are unchanged. The pin identifies
the inputs to qualification. It cannot turn an existing run into an
approved comparison.

The measurements collected on 4 December remain provisional. The first
fixed-work qualification had excessive memory variation. Its failure
cannot be waived by renaming the VM, reusing successful observations or
editing the original receipts.

## Timing review before publication

Reconstruct every worker median and apply the
[repeatability checks](MEASUREMENT-PROFILES.md#repeatability-of-a-single-timing-measurement)
in the producer and the website reader. If either fails, retain the whole
attempt, investigate the underlying cause and document any changes before
starting a new comparison. Report slow operations and outliers honestly.
Compare each original median with the median of its 100 repeat calls.
Review every single-operation change greater than a factor of 1.25, in
either direction. Inspect the underlying distribution, including the
spread of randomized key generation. Record the explanation with the
measurement review. If two or more operations at the same setting differ
by more than that factor, hold the entire comparison. A missing, reordered
or incomplete repeat is ineligible. The website and producer independently
recompute the same checks.

## Diagnostic and historical data

The manual GitHub workflow **Diagnose resource measurements** retains its
historical filename `publish-resources.yml`. It can package a diagnostic
artifact for a selected binding. It has no delivery or activation step.
Use **Implementation to resource graphs** for a local investigation on
a GitHub runner. Preserve the original host, observation dates and raw
receipts whenever examining older data.

Historical reports identify their original workflow run and attempt.
Look up their original wire-format documentation in the corresponding
source revision. A successful historical upload, a changed CPU label
or an existing activation gives no authority to replace a comparison.
