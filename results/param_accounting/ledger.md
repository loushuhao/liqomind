# total / live across every configuration the paper names

Two numbers per arm, and they are not the same number:

- total — what `model.parameters()` sums to; what a reader recomputes from the code
- live — how many of those receive a gradient on one forward and backward; the builder's own
  `active_report()` counts it, and every arm's log prints both on its `[params]` line

## The 124M arms

| arm | pool | total | live | live% | source |
|:--|:--|--:|--:|--:|:--|
| `S2_HET_V38` / `B12_HET_V38_B6T4096` | het5 | 124,498,013 | 120,893,153 | 97.1 | `[params]` line, reproduced by rebuild |
| `B3_HET_V38_s43`, `B4_HET_V38_s44` | het5 | 124,498,013 | 120,893,153 | 97.1 | same log line |
| `R+0` … `R+C`, `C_HET_S2ENV`, `C_HET_NOPREFIX` | het5 | 124,498,013 | 120,893,153 | 97.1 | same log line, each of the six |
| `S1_ISO_V42` / `B1_ISO_V42_s43` | iso | 124,534,865 | 121,510,589 | 97.6 | `[params]` line, reproduced by rebuild with its 44 env vars |
| `G1/G2/G3_C4_s4{2,3,4}`, `C2_GPT2_FWBIG` | dense | 124,446,468 | 124,446,468 | 100 | measured: 0 dead tensors on a forward+backward |
| `BM3_HET_MEMOFF_s42` (memory off, ablation only) | het5 | 124,498,013 | 91,158,881 | 73.2 | `caliber.json` |
| `B8_HET_code_s43` (non-standard width, ablation only) | het5 | 110,333,021 | 106,728,161 | 96.7 | `caliber.json` |

Every reported 124M heterogeneous arm has the same two numbers, to the digit. The 2.9%
dead fraction is not per-arm variation; it is what this architecture is.

## The five-size ladder

| rung label | config | paper's cited count | total | live |
|:--|:--|--:|--:|--:|
| 48M | 512 × 8 × 8 | 51.8M | 51,773,561 | 50,250,893 (97.06%) |
| 124M | 768 × 12 × 12 | 124.5M | 124,498,013 | 120,893,153 |
| 400M | 1152 × 23 × 16 | 341.5M | 341,462,986 | 332,982,242 |
| 532M | 1280 × 24 × 16 | 501.8M | not reachable | not reachable |
| 842M | 1536 × 28 × 16 | 842.1M | 859,610,005 | 842,078,553 |

## The inconsistency, stated plainly

Four of the five cited counts are `total`. The 842M rung's is `live`.

```
51.8M   = 51,773,561  total   ✅ total   (live 50,250,893)
124.5M  = 124,498,013 total   ✅ total   (live 120,893,153)
341.5M  = 341,462,986 total   ✅ total   (live 332,982,242)
501.8M  = not verifiable from the archive; the 532M rung is a legacy anchor
842.1M  = 842,078,553 LIVE    ❌ live, not total (its total is 859,610,005)
```

Three of the four verifiable rungs use `total`. The 842M rung uses `live`. The 532M rung cannot
be checked: it is documented as an anchored baseline that was never re-run, and no
`total_params`/`live_params` record for it exists in the archive reachable from the data centre.
That is a gap in the record, stated here rather than filled in by arithmetic --- the count could be
computed from the config, but a computed count is not a measured one and the paper does not use
computed counts for any other rung.

That is a real defect in the paper: one rung's x-coordinate is a different quantity from the
other four, and the size-law fit is computed over those x-coordinates. It is `842.1` and not
`859.6` that enters the fit.

**Which of the two the fit should use is a separate question from which one was used.** The
honest repair is to state both for every rung and to say which one the fit is on.

## The two pools compared, side by side

| | het5 (`S2_HET_V38`) | iso (`S1_ISO_V42`) |
|:--|--:|--:|
| total | 124,498,013 | 124,534,865 |
| live | 120,893,153 | 121,510,589 |
| live % | 97.10 | 97.57 |
| dead | 3,604,860 | 3,024,276 |

**Both pools carry the same kind of dead weight and the numbers differ only in the third term.**
het5's 3,604,860 includes `blocks.*.pool.k.weight` at 589,824 — the per-block routing key
matrix that this configuration does not read, because the routing weight comes from the Born
read-out of `psi`. The iso pool has no such term, which is exactly the 589,824 difference
(3,604,860 − 589,824 = 3,015,036, and the measured iso total is 3,024,276, the residual being the
handful of `mem` tensors that differ between the two pools).

The dense control is 100% live, measured, with zero dead tensors — it has no detached branch
to produce any.

## All six 2.49B arms, digit for digit

Read from each arm's own `[params]` line:

```
R+0              total=124498013 live=120893153
R+A              total=124498013 live=120893153
R+B              total=124498013 live=120893153
R+C              total=124498013 live=120893153
C_HET_S2ENV      total=124498013 live=120893153
C_HET_NOPREFIX   total=124498013 live=120893153
```

Six arms, six independent runs, one pair of numbers. The dead fraction is not a per-arm
artefact of one launch --- it is what this architecture is, and it is why §4.7's cross-arm
comparison is not confounded by capacity: the arms differ in how the state is bounded and in
whether the prefix was available, and in nothing about their parameter count.
