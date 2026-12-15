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

## What version 2 requires

The integer control uses 2²⁵ dependent updates. Each memory control
performs 2²⁷ word updates followed by one checksum pass. Varying the
buffer changes the number of passes. Every sample touches all pages
before the clock starts. The original 16 MiB control retains its name
`memory-sweep`, operation count and checksum.

The 4 MiB check exercises repeated access at a scale similar to the
earlier worker process sizes. The 64 MiB check covers a much larger
streaming workload. Both must pass separately along with the integer
loop under the [same 5% limits](PUBLICATION.md#qualify-and-collect).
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
