# The read-out gain trajectory of the `R+B` arm

`state_gain_trajectory_RpB.json` is the fifteen sampled points of
`data-disk/VAULT_RPLUS/R+B/monitor.jsonl` on the data centre, extracted verbatim and shipped
here because §4.7.1 quotes five of them.

It replaces an earlier table whose three columns --- a "pre-normalization magnitude", a `gain exp(stu)`,
and an "anisotropy" --- could not be traced to any shipped or archived record, and whose fourth row
cited a step (145,477) at which no checkpoint exists. The arm's fifteen checkpoints are 6,006 through
152,000; there is nothing at 145,477.

**Fields.** `s = exp(stu_scale)` is the learned read-out gain, recorded per block; `s_mean`, `s_max` and
`s_min` summarise the twelve blocks; `cap_used = 4.0` is the projection cap this arm was trained under.

**Why the trajectory matters.** The mean gain rises from 2.8547 at step 22,022 to 3.6205 at step 146,000, the maximum reaches the cap
at step 18,018 and stays, and the minimum rises more than twofold, so the spread between the most and
least amplified block narrows from 3.14 to 1.65 across the four tabulated rows (2.26 to 1.65 across all fifteen). That is the mechanism §4.7.1 attributes to the cap.

**md5**

```
679777889816ed683d015a58b7821cd0  state_gain_trajectory_RpB.json
```
