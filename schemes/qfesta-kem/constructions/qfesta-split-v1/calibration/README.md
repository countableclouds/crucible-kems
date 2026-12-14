# A check on ordinary sampling rates

Each of 32 settings has two norm searches. The [plan](plan.json) fixes
131,072 single trials for each search and a threshold of 96 acceptances.
The [public seed](public-seed.hex) was drawn after writing that local plan.
There was one sample. Its replay against the final headers produced
identical [counts and block positions](results.csv). No public timestamp
or independent registration of the experiment is claimed.

The [driver](audit.c) uses the production sampler with domains 128 and 129,
counts every trial and never stops early. Normal exchanges use different
domains and take the first success. The [header changes](changes.diff)
between the plan and the final build remove an unused coordinate routine
and add a test counter for a doubling branch. Neither participates in this
calculation.

| Quantity | Value |
| --- | ---: |
| Trials | 8,388,608 |
| Accepted | 195,902 |
| Smallest count | 547 of 131,072 |
| Setting with that count | Level 32, degree D |
| Preselected threshold per row | 96 |

If independent trials have probability at most $2^{-14}$, the expected
count is at most 8. The multiplicative Chernoff bound on observing 96
or more is $e^{-8}(8e/96)^{96}<2^{-217}$. Summing that bound over all
64 rows gives less than $2^{-211}$. This calculation tests a low-rate
hypothesis in an ideal sampling model. It cannot rule out a defect shared
by the experiment and the implementation. It does not assign a posterior
probability to the hypothesis or establish agreement at a $2^{-128}$ tail.

From this directory, run `python3 replay.py` with a C11 compiler,
pkg-config and OpenSSL 3. Use `python3 replay.py --summary` to check the
plan and results without executing C. For the direct integer argument
and its coverage, see [the separate agreement analysis](../../../CORRECTNESS.md).
