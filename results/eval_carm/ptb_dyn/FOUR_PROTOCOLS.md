# PTB and WikiText-2 under four prefix protocols, two arms

Read from `/tmp/ev_Rp0_{ptb,wt2}_{1,2,3}.txt` on 51247, run 2026-11-15 01:43–01:51.
Each evaluation prints dyn0 as well, so the four protocols come from three invocations per exam.

| protocol | PTB CE | PTB PPL | WT2 CE | WT2 PPL |
|:--|--:|--:|--:|--:|
| dyn0 — no prefix, 4096 window | 4.170993 | 64.78 | 4.250964 | 70.17 |
| dyn1 — 511 real prefix | 3.927952 | 50.80 | 3.920180 | 50.41 |
| dyn2 — 511 tokens from another row | 3.874186 | 48.14 | 3.926712 | 50.74 |
| dyn3 — 511 x end-of-text | 4.781496 | 119.28 | 4.767401 | 117.61 |

## Reproduction check

**`dyn0` reproduces the historical readings exactly: PTB 4.170993 against the paper's 4.1710, and
WT2 4.250964 against 4.2510.** That is the evidence that the model was built, the checkpoint
loaded and the data read correctly in this run.

## What the four protocols say, alongside BLiMP

| exam | none | real prefix | unrelated prefix | end-of-text |
|:--|--:|--:|--:|--:|
| BLiMP macro-accuracy | 0.6495 | 0.7834 | 0.7659 | 0.5175 |
| PTB CE | 4.1710 | 3.9280 | 3.8742 | 4.7815 |
| WT2 CE | 4.2510 | 3.9202 | 3.9267 | 4.7674 |

**The same ordering appears on all three exams: real prefix ≈ unrelated prefix, both clearly better
than no prefix, and a language-less prefix is worst by a wide margin.**

**On perplexity the end-of-text penalty is +0.854 nats on PTB (PPL 50.8 → 119.3) and +0.847 on
WT2 (50.4 → 117.6)** --- a factor of 2.3 in perplexity, against a 0.266 drop in BLiMP
macro-accuracy.

## `R+A`, the same four protocols

| protocol | PTB CE | PTB PPL | WT2 CE | WT2 PPL |
|:--|--:|--:|--:|--:|
| dyn0 no prefix | 4.149482 | 63.40 | 4.220951 | 68.10 |
| dyn1 511 real prefix | 4.032680 | 56.41 | 4.084676 | 59.42 |
| dyn2 511 tokens from another row | 4.038239 | 56.72 | 4.118303 | 61.45 |
| dyn3 511 x end-of-text | 4.994725 | 147.63 | 5.023083 | 151.88 |

**Its `dyn0` also reproduces the paper's recorded value exactly: PTB 4.149482 against 4.1495, WT2
4.220951 against 4.2210.** Four historical readings, four exact reproductions.

## The arm order reverses with the protocol

| protocol | `R+0` PTB | `R+A` PTB | better |
|:--|--:|--:|:--|
| dyn0 (the paper's headline protocol) | 4.170993 | 4.149482 | `R+A` by 0.022 |
| dyn1 real prefix | 3.927952 | 4.032680 | `R+0` by 0.105 |
| dyn2 unrelated prefix | 3.874186 | 4.038239 | `R+0` by 0.164 |
| dyn3 end-of-text | 4.781496 | 4.994725 | `R+0` by 0.213 |

**`R+A` is slightly better when neither arm gets a prefix, and `R+0` is better under all three
prefixes, by a margin that grows as the prefix gets better.** That is not a contradiction between
measurements --- it is the same pair of checkpoints read under four input conditions, and the
ordering depends on which one you read. §4.7's own ranking is a `dyn0` ranking.

## Caveats

- Both arms are covered; the earlier version of this file said only `R+0`.
- `dyn2` beats `dyn1` slightly on PTB (3.8742 against 3.9280). **The unrelated prefix is not worse
  than the real one, so nothing here claims the prefix must be *about* the text** --- only that it
  must be real language.
- One evaluation per protocol per exam. No variance estimate.
