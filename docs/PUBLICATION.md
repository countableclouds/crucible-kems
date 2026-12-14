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
whole comparison. Operation times alone say nothing about attack cost.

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

Qualification uses a fixed dependent integer loop and a 16 MiB memory
sweep. Each phase takes seven samples of each control. The same checks
bracket every scheme. Each sample must last at least 50 ms, with no paging,
at most 1% observed CPU steal per window and at most 5% phase-median drift.
The three session medians and all before/after medians together must fit
within a 5% range relative to their median for each control. These checks
screen for machine drift. They do not guarantee a 5% error bound on KEM
timings. The worker-level timing review also runs on the reconstructed
receipts. Some operations, especially randomized key generation, vary
substantially even on a stable host. Inspect their raw distributions.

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

The measurements collected on 4 December remain provisional. The first
fixed-work qualification had excessive memory variation. Its failure
cannot be waived by renaming the VM, reusing successful observations or
editing the original receipts.

## Historical hosted publisher

The earlier workflow and wire format are retained below to interpret
archived reports. Its scheduling, activation and upload instructions are
obsolete. Current hosted jobs have no publishing permission, the CLI
rejects an origin before it can announce work, and the production website
does not accept live uploads through this interface.

<details>
<summary>Archived publisher and old operating instructions</summary>

Hosted publication is restricted to `countableclouds/crucible-kems` (repository
ID `1481562442`). Forks and public source copies can run local measurements and ordinary CI;
they acquire no authority to update Crucible's live charts.

A reviewed entry in `publication/registry.json` connects one construction release
to its existing website scheme and profiles. It chooses exactly one main
implementation revision and maps every parameter configuration to a website
profile. The protocol identity covers parameters, distributions, algorithms,
encodings and KDF; an implementation improvement cannot quietly rename a different
protocol as the old one. The registry currently connects all 17 registered construction
releases, covering 501 configurations.

“Approved” here means approved for resource publication by review/merge into the
trusted repository's `main` branch. It does not certify security, negligible
failure probability, side-channel resistance or NIST acceptance. The website's
existing admission, security and correctness processes remain authoritative.

## Author workflow

1. Add the standard implementation and register its immutable revision using the
   authoring guide. Source changes require a new revision and fresh source hashes.
2. Change the binding's `implementation` to the revision chosen as main. A new
   construction also needs an admitted website release and exact profile mapping.
3. Review and merge. Once enabled, **Measure and publish approved website resources**
   checks `main` daily at 03:17 UTC. It announces the full approved catalogue,
   compares the website's completed and terminal-attempt evidence with each exact
   desired activation, and measures only new or unattempted bindings. An unchanged day queues no
   measurements and uploads no replacement report. For an urgent update, dispatch
   it manually with `publish=true`; choose a binding, scheme or `all`. Select
   `force=true` only for a deliberate fresh measurement of unchanged inputs,
   including a retry of a known failure.
4. The workflow builds pinned dependencies, measures the whole declared route
   with full memory instruments, and uploads the evidence. A separate clean job
   downloads and numerically audits it without executing adapter code, then sends
   the data to Crucible. Website charts use the resulting main publication.

Common OpenSSL/liboqs preparation is shared only within that exact run/attempt;
it has no publishing permission. [The handoff contract](SHARED-DEPENDENCIES.md)
checks the trusted job-output digest, complete restored inventory, exact source
and compiler/system compatibility. Every consumer performs its own liboqs KATs
and exact configuration-specific builds. A preparation failure produces failed
measurement jobs without starting measurements; the finalizer can retain their
terminal failure and cannot turn missing observations into a complete report.
An intact shared archive with incompatible runner metadata is not executed; that
consumer rebuilds the pinned source locally and retains both compatibility
profiles and its decision. Integrity or identity failures still stop the job.

A changed construction or selected implementation is picked up at the next daily
check. Changes to shared measurement/build inputs require new evidence for all
bindings. Documentation-only edits do not. A retained incomplete, failed,
cancelled or timed-out attempt is not automatically retried with identical
inputs. Investigate it, then change the implementation or explicitly request a
fresh measurement. This prevents daily repeat-until-success selection. A missing
terminal receipt remains unattempted; absence alone does not establish an outcome.
Bounded transport retries of the same immutable archive are separate from fresh
measurement, and remain idempotent.
Until a check announces new inputs, the site describes the last announced
binding, not every Git commit. Bindings are processed separately,
so one failed family does not invalidate another family's completed run. Workflows
use at most three concurrent measurement runners and a 120-minute limit per
binding. Hosted-runner conditions remain visible; matching methods do not make
GitHub a controlled reference machine. Compare only matching instrument profiles.

Measurement policy profiles under `profiles/` participate in both scheduling and
the desired-input fingerprint. Source commit identity is separate from the
construction, implementation and measurement inputs that define compatibility.
The planner checks current main before announcing desired resources; an old
workflow rerun cannot announce a stale catalogue.

The manual workflow can select `scheme@release`, a whole scheme, or the exact
reserved selector `all` for all approved bindings. Do not leave the input blank
to request everything: GitHub can substitute the safe default for a blank input.
Before treating a run as a full catalogue run, check the planner matrix contains
all 17 approved release bindings (currently 501 configurations).
The manual default remains a collection-only DHKEM(X25519) run. Collection-only
runs measure the requested route without website access. Publishing runs skip
compatible completed reports and known terminal attempts by default;
`force=true` overrides that choice without deleting previous outcomes.

CSIDH uses `csidh-kem@csidh-action-v1`. Its 64 identifiers run from
`csidh-n11` through `csidh-n74` in order of prime count. MinRank uses
`mr39@mr39-ladder-v1` for dimensions 9, 11, 14, 18, 23, 30, 39, 50, 64 and 81.
QFESTA Split uses `qfesta-kem@qfesta-split-v1`. Its 32 scale values start at
10 and end at 128. The gaps increase from one to two, four and eight.
All three bindings pin the website protocol digest for each profile and
use the `native-v1` implementation. The QFESTA entry must exactly match
the construction's `website-binding.json`.

### First refresh with CSIDH and QFESTA Split

Deploy the receiver for both schemes before merging the registry additions.
The updated OpenSSL dependency selection changes a shared producer input.
The MR39 profile mapping stays the same, but its measurement fingerprint
changes along with the other releases. Even a single-release publishing
request announces the full desired catalogue. The previous reports become
historical when the new activations take effect.

For a one-scheme rehearsal, set `publish=false`. For the first published
refresh, select `all` and verify the 17 entries and 501 configurations in
the plan. Check the results per release, including any terminal failures.
A scheduled full run may already have started after the merge.

```sh
gh workflow run publish-resources.yml --repo countableclouds/crucible-kems \
  --ref main -f binding=all -f publish=true
```

Once the full refresh has completed, individual selectors include
`mr39@mr39-ladder-v1`, `csidh-kem@csidh-action-v1` and
`qfesta-kem@qfesta-split-v1`. Measurement and hosted challenge admission
are separate decisions.

The website reads a successful audited publication dynamically and displays
the time and memory graphs without an asset rebuild. Challenge availability,
security estimates and the daily schedule each have separate controls.

The scheduled run selects `all`, publishes after audit, and never forces a rerun.
Manual and scheduled runs share a concurrency group and do not cancel an active
measurement. A failed plan cannot start measurements. The summary distinguishes
selected bindings, work to measure and retained outcomes. A zero-work check can
include failed attempts: it proves that no unchanged work was queued, not that
every binding has complete measurements.

These are GitHub-hosted Linux observations, not a fixed physical reference worker.
Hardware, OS image and toolchain can change; every new report records its actual
comparison profiles. Existing reports keep their original machine and dates.
The daily check does not prove that an unchanged implementation was remeasured
on today's runner, normalize different CPUs, or upgrade the controlled local
reference-worker evidence. Use a deliberate matched-machine comparison for small
performance claims.

## Timing review before publication

Install the receiver that understands the five-worker profile and the
`timing_unstable` reason **before** enabling this producer. The small
`timing_quality.py` module is shared as identical source in the two
repositories. Review both copies together. New graph submissions must
carry a measured profile and the five worker medians for each operation.

The clean publisher rebuilds the numeric report from the receipts. It
applies the [repeatability rules](MEASUREMENT-PROFILES.md#repeatability-of-a-single-timing-measurement)
to the complete ordered route. The website also applies them at ingest.
Both compute the decision from the evidence regardless of any supplied
dashboard summary. The check applies to new reports. Stored archives
and the separate reference catalogue keep their original values.

A timing hold keeps the entire binding out of the current graph. The
run is retained as a failed publication with reason `timing_unstable`.
The measurement job itself can have succeeded. The failure archive
follows the ordinary size cap and records whether partial evidence
could be included. The archive transfer and the lifecycle notice are
both attempted. Delivery failures remain visible in CI. The workflow
also retains the original collection and the final ZIP as artifacts.

For a hold, inspect the run's `COVERAGE.md`, `resources.json` and original
receipts. Record the configuration IDs and worker medians, investigate
the environment and keep the original evidence. A deliberate refresh
collects the complete route after the cause has been investigated.
Automatic checks retain the terminal outcome. A collection-only
rehearsal stops with the diagnostic and sends nothing to the website.
A lifecycle notice is not proof that the evidence archive arrived.

## Publication and retention

The versioned publication ZIP is the authoritative machine report. A completed
report contains `publication.json` and the complete portable evaluation bundle,
including compact `resources.json`. It pins the construction, implementation,
profile mapping, desired activation, measurement-input fingerprint, source commit,
GitHub run/attempt, resource projection and every evidence file. Compiled binaries
are excluded. Generated reports are not committed back into Git, so publishing
does not recursively trigger another benchmark. Readers can
download the ZIP from the website and rebuild `bundle/` with `report-evaluation`
using its source checkout.

The website authenticates GitHub's signed short-lived OIDC credential, restricted
to repository ID `1481562442`, owner ID `24554788`, `refs/heads/main`, and the exact
`publish-resources.yml` workflow, from a manual or scheduled main run. Its audience is the destination site's exact
`/api/resource-publications` URL. PRs, forks, other workflows, other branches and
expired credentials cannot publish. The measurement job has no OIDC publishing
permission; only the clean planner and publication jobs do. There is no long-lived website
API secret in the repository. This follows GitHub's [OIDC identity model](https://docs.github.com/en/actions/reference/security/oidc).

The website checks the complete inventory, bindings, plan and measurement coverage
before committing a publication. It stores immutable projections and ZIP evidence
in PostgreSQL (SQLite in local development), not the app's ephemeral filesystem.
It never executes uploaded code or serves uploaded HTML inline. Participant access
rules also protect the downloadable evidence. The same run can retry identical
bytes; conflicting evidence from the same run/attempt/release is rejected. Current
requires the active desired binding, exact activation and matching measurement
inputs. Among compatible completed reports, authenticated run/attempt orders the
evidence; it never selects the fastest observation. An older run finishing late
cannot roll back a newer binding or reactivate a removed binding.

Unchanged desired bindings retain their activation. Changes, removal/readdition
and rollback create a new activation and require a new measurement. Historical
reports remain retained; they are not relabeled as a newly executed report.

Queued events are explicit; the site does not infer that a job is running. The
clean publisher checks the exact measurement job through GitHub's
[run-attempt jobs API](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt).
Incomplete, failed, cancelled and timed-out executions produce a durable terminal
report with `failure.json` and available partial evidence. Numeric fragments are
inert historical evidence and cannot populate a complete graph. If no artifact
was uploaded, the report says `unavailable`. Over-capacity partial evidence says
`omitted_capacity`; no observations are invented. If cancellation prevents the
clean finalizer from executing, no terminal state is fabricated: queued remains
the last known event until a later execution supplies evidence.

Missing current measurements display **Resources not calculated**; results for an
older binding remain explicitly historical. A failed refresh of the same binding
does not erase its prior compatible completed report. Machine/instrument profiles
remain distinct and cannot be combined into a single comparable curve.

Artifact names include the attempt number. For a new attempt, rerun **all jobs**
or dispatch a fresh workflow: rerunning only the publisher cannot relabel an old
attempt's measurements. An interrupted transfer can retry the same immutable
archive while its matching workflow identity is available.

The initial limits are 128 MiB compressed and 192 MiB expanded per construction
publication. Packaging and upload preflight enforce both limits before requesting
credentials or transferring data. These limits allow for evidence from long stage
routes; they are not a promise that every future route fits in one publication.
Retained publications are not automatically deleted. Monitor database
and backup growth; large evidence archives can later move to content-addressed
object storage without changing the projection or binding contract. GitHub's
30-day artifact retention is supplemental, not the website's evidence store.

## Activation and operation

The website already has the resource tables (migrations 0026/0027). Deploy the
receiver update that trusts this public repository and returns both the measurement
and terminal-attempt inventories before enabling this producer. This switch needs no new database schema
or website secret. It removes the private archive's authority to publish new
reports while preserving its historical evidence and exact source attribution.
Keep `CRUCIBLE_RESOURCE_PUBLISHING=true` in the existing hosted configuration.

1. Set this repository's Actions variable `CRUCIBLE_RESOURCE_ORIGIN` to
   `https://crucible.fail` (no trailing slash). It is a public destination, not a secret.
2. Drain any old private-repository publication jobs. Enable the public workflow;
   optionally run a collection-only pilot without changing the website.
3. Dispatch `all` with `publish=true` for the initial public-producer refresh.
   Shared producer inputs changed, so a one-binding live pilot would leave the
   other activations without current evidence. Check complete reports, website
   receipts and source identities for the full registered catalogue. Retain and
   investigate failures; do not keep rerunning until every result is green.
4. Repeat `all` without force on unchanged producer inputs. The planner should
   report zero jobs, explicitly retaining any terminal failures. New workflow/measurement edits legitimately invalidate this
   expectation; documentation-only edits do not.
5. Set `CRUCIBLE_RESOURCE_DAILY_ENABLED=true`. To pause scheduled checks, set it
   to `false`; manual dispatch remains available. No DigitalOcean edits are needed
   for later runs.

The receiver automatically verifies the actual maximum retained old-repository
run order before the first new-publisher snapshot. GitHub does not promise ordering
between repositories. The durable cutover receipt records that checked maximum;
if it would outrank the new run, the transition is refused and needs an explicit
ordering migration. Historical reports are never deleted to make this check pass.

The first run after changed measurement inputs may measure the whole catalogue.
Reports are retained permanently by the website; unchanged days create only a
small desired-state receipt. Scheduled runs can be delayed or dropped by GitHub,
and schedules in public repositories are disabled after 60 days without repository
activity. Check the Actions run history if the daily check stops; enable the
workflow again or use a manual dispatch. This is a freshness convenience, not a
clock-accurate SLA. Failures are visible in Actions and retained lifecycle evidence.
https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule

Standard GitHub-hosted runner compute in a public repository is free under the
current Actions policy; artifact storage and website evidence storage still need
monitoring. The old private-repository full run took 44m18s elapsed and 108.45
runner-minutes before per-job rounding (125 rounded). That is historical evidence,
not a timing guarantee for this public repository or a bill. Unchanged checks do
not build dependencies or run benchmarks. Full benchmark uploads remain bounded;
30-day Actions artifacts supplement, rather than replace, the website archive.
https://docs.github.com/en/actions/concepts/billing-and-usage

New schemes still require normal admission, a reviewed builder if needed, and an
explicit registry mapping. Merging a performance improvement updates measurement
selection only; it cannot change challenge algorithms, security claims or correctness.

</details>
