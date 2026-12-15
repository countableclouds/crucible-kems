# What the reference checks measure

Would an identical small calculation and a large memory scan take roughly
the same time before and after each scheme runs? The checks ask that
question on the exact VM that supplies the graphs. They cannot make two
machines comparable, estimate an algorithm’s working set or predict the
cost of a particular deployment.

## Why the controls changed

On 4 December 2026 the original 16 MiB test varied by 7.57% across three
session medians. On 15 December the first six phase medians on an updated
system were within 4.50%. The very next phase, before the first scheme,
took 155.60 ms against a previous low of 135.34 ms. This brought the range
to 14.56% of the median. The integer control varied by 0.16%. Both
campaigns are ineligible for use in the comparison. Keep their receipts
and link the new campaign to its predecessor.

A separate diagnostic on 4 December cycled through four sizes, rotating
the order and taking 14 observations per size. The table gives elapsed
time in milliseconds. Each half contains seven observations. The final
column is the sample standard deviation divided by the mean over all 14.

| Buffer | First median | Second median | Min | Max | Variation |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 MiB | 126.695 | 127.064 | 126.468 | 128.804 | 0.44% |
| 4 MiB | 127.058 | 127.008 | 126.231 | 127.259 | 0.20% |
| 16 MiB | 149.744 | 150.490 | 135.112 | 156.707 | 5.26% |
| 64 MiB | 170.898 | 171.171 | 169.742 | 203.144 | 4.97% |

The timings depend on buffer size. Cache pressure is a possible
explanation. These observations cannot identify the cause. The 64 MiB
series includes a 203 ms observation, so even the larger sweep can vary.
These short diagnostics cannot qualify a machine.

## What version 2 required

The integer control uses 2²⁵ dependent updates. Each memory control
performs 2²⁷ word updates followed by one checksum pass. Varying the
buffer changes the number of passes. Every sample touches all pages
before the clock starts. The original 16 MiB control retains its name
`memory-sweep`, operation count and checksum.

The 4 MiB check exercises repeated access at a scale similar to the
earlier worker process sizes. The 64 MiB check covers a much larger
streaming workload. Both had to pass separately along with the integer
loop under the same 5% limits.
A large shift at 16 MiB remains visible in the data and requires an
explanation before publication. A configuration with a similar memory
access pattern may still be sensitive to that shift.

Check the full distributions and worker medians of the schemes themselves.
Hold a comparison if a problem appears in those measurements. Never scale
a measured duration by the control time, select a subset of the controls,
drop a slow worker or apply the new rules retrospectively. Version 1 lacks
the two new workloads and cannot supply observations to version 2.

The December diagnostic plan has SHA-256
`a402fd00a2a64a39a14406d8716c91f8e52ce4ed51f16805c792ca31517bc7a0`.
The retained sample file has SHA-256
`eec4a52c1ad69d9e8114fed9f0b02aae3d4988b847eed8cee133ef81a236aef7`.

## What happened on 15 December

The table shows the range of phase medians divided by their median.
The first and third attempts include three qualification sessions and
all 11 batches. The second stopped after qualification. Every attempt
below was rejected under the rules in place when it began.

| Attempt | Phases | Integer | 4 MiB | 16 MiB | 64 MiB | Reason |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| A, version 1 | 28 | 0.24% | — | 15.43% | — | 16 MiB |
| B, version 2 | 6 | 0.18% | 0.36% | 15.87% | 8.28% | 64 MiB |
| C, version 2 | 28 | 0.31% | 0.72% | 13.13% | 7.60% | 64 MiB |

In C, all dependencies were prepared before the first boot. At least
30 minutes of idle time preceded each qualification session. The first
six 64 MiB phase medians were within 1.72%. Across the full collection
they ranged from 169.34 to 182.77 ms. They also fell from 179.67 to
170.41 ms across a single batch. A quiet start did not resolve the
variation.

### How much did the actual operation times move?

For each of 490 settings we compared key generation, encapsulation and
decapsulation. The median absolute change across the 1,470 points was
0.34% relative to A. That overall figure conceals important exceptions.
In four settings, two or more operation medians differed by a factor
greater than 1.25. In one case, ML-KEM at level 2, all five workers in
the first run agreed closely with each other. The key generation median
was nevertheless about 22 microseconds in A and 12 in C.

The two runs used separate builds. All 490 pairs had identical executable
sections. In 410 pairs, the full files differed in read-only data and
build identifiers. The comparison cannot isolate the effect of any one
memory workload or qualify either set of measurements. The new check
reuses each exact executable within a collection.

### Why check the schemes again?

Five processes launched consecutively can all see the same temporary
conditions. A repeat uses the same local executables in a different
schedule. Each of five rounds runs every setting once. All 100 calls per
operation in the second pass contribute to its own median. The check
compares this median with the original one in both directions. The
graphs always use the original 100 calls.

A factor above 1.25 in one operation calls for inspection. For example,
a variable number of attempts to generate a key can affect the median.
A change that large in multiple operations at one setting holds the
entire comparison. The threshold catches the large paired changes
observed in A and C. Smaller changes can still matter. Passing this
screen gives no guarantee about the accuracy of individual graph points.

### The additional memory workload

The largest observed process peak across the two complete collections
was 6.375 MiB. This includes library and program pages. It is only a guide
to the scale of a useful control. Resident set size cannot identify the
working set or the memory access pattern of a particular operation.

We tested an 8 MiB buffer as well as the previous controls immediately
after C and again after 30 quiet minutes. In each block we took seven
observations per phase on the same CPU, with two phases per block. The
longer diagnostic lasted 53 minutes and included 21,000 observations.
No phase failed the CPU time check and no block exceeded the scheduling
or paging limits.

| Diagnostic | Phases | Integer | 4 MiB | 8 MiB | 16 MiB | 64 MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Immediately after C | 24 | 0.14% | 0.62% | 1.22% | 8.30% | 4.40% |
| After the quiet interval | 600 | 0.58% | 0.76% | 1.41% | 15.38% | 6.76% |

The larger buffer varied even without a scheme running. Its median
over the first 60 phases was 185.70 ms, compared with 184.73 ms over
the last 60. A simple warmup delay would not explain the full change
between qualification and collection in C. We cannot identify the cause
from these measurements.

The [phase medians](reference-control-medians.csv) are in nanoseconds.
Blank cells denote controls absent from that version. Rows for the two
diagnostics are labelled `post` and `ramp`. The range depends on the
number and duration of the windows. These 600 consecutive phases cannot
stand in for 28 checks spread across two boots and a full collection.

## Fourth attempt and the large memory test

Version 3 added the 8 MiB workload at 5%, kept the earlier limits and
required a second pass over all 490 settings after the initial checks.
Attempt D used that policy. It passed three sessions on two boots, then
failed the 64 MiB check. Both the VM and an independent reader rejected
the attempt before the second pass. D cannot supply any graph point.

| Attempt | Phases | Integer | 4 MiB | 8 MiB | 16 MiB | 64 MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| D, version 3 | 28 | 0.21% | 0.53% | 4.20% | 10.68% | 7.39% |

The first 64 MiB phase before the schemes took 170.11 ms in C and
170.00 ms in D. The last one took 182.55 and 182.97 ms. The drop just
after FrodoKEM also recurred, to 170.41 and 170.49 ms. The similarity
suggests checking what else changes as a run progresses. It does not
identify the cause.

We compared C and D only to diagnose variation. Across 1,470 operation
medians, the median absolute change relative to C was 0.31%. At the
fourth DHKEM-X25519 setting all three operation medians more than
doubled. At the eleventh finite-field DH setting they rose by more than
50%. All five workers at the former setting were slower. This is why we
require the separate [timing pass](PUBLICATION.md#timing-review-before-publication)
even when the machine checks pass.

## What version 4 requires

Use the same five workloads and program as version 3. Keep the 5%
limit on integer work and the 4 and 8 MiB sweeps. Keep 16 MiB as a
reported diagnostic with a 5% warning. Allow up to 10% timing spread
only for 64 MiB. Keep all checks on work, scheduling, CPU time and
checksums, including the 5% limit on the gap between process CPU and
elapsed time at every size. Both timing passes remain mandatory.

The largest process peak in D was again 6.375 MiB. The two smaller
buffers bracket the scale of many of these measurements. The 64 MiB
sweep asks how the machine copes with a much larger stream of data.
The 10% limit is an operational choice informed by the rejected runs.
It permits the 7–8% variation seen at that scale while retaining a
check for larger changes. It implies no bound on the error in a scheme
timing. Review the memory figures and the distributions again for
each new collection, especially if the programs grow.

Start from a fresh workspace, link the previous attempt and keep all
earlier observations. The new limits apply only to new runs.
