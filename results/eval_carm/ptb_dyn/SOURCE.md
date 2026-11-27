# Four prefix protocols on two perplexity exams

Companion to `results/eval_carm/blimp67/`, which does the same comparison on a third exam.
All numbers here come from `tabby8_het_train.py --eval_only` on 51247, run 2026-11-15
01:43–02:00, with each arm's 45–52 `TABBY_*` environment variables parsed out of its own
`train.log` and exported before the model was built.

| file | what it is |
|:--|:--|
| `FOUR_PROTOCOLS.md` | the two arms' readings under four protocols, the reproduction check, and the arm-order reversal |
| `Rp0_readings.txt` | raw `eval_dyn=` lines from the six `R+0` evaluations |
| `RpA_readings.txt` | the same for `R+A` |

## The four protocols, as the code defines them

| flag | prefix | printed tag |
|:--|:--|:--|
| `eval_dyn=0` | none, 4096-token window | `training-protocol, 4096` |
| `eval_dyn=1` | 511 real preceding tokens | `native, 4608 w/ 511 real prefix` |
| `eval_dyn=2` | 511 tokens from a different row | `irrelevant prefix` |
| `eval_dyn=3` | 511 x token 50256 | `all-EOS prefix` |

## The reproduction check that validates the run

`eval_dyn=0` on both arms reproduces the paper's recorded values to the digit — `R+0` PTB
4.170993 (paper 4.1710) and WT2 4.250964 (paper 4.2510); `R+A` PTB 4.149482 (paper 4.1495) and WT2
4.220951 (paper 4.2210). **That is the evidence that the checkpoints were loaded into the right
architectures** and that the earlier failed attempts were driver bugs, not data problems.

## What the two exams say, alongside BLiMP

| exam | none | real prefix | unrelated prefix | end-of-text |
|:--|--:|--:|--:|--:|
| BLiMP macro-accuracy (`R+0`) | 0.6495 | 0.7834 | 0.7659 | 0.5175 |
| PTB CE (`R+0`) | 4.1710 | 3.9280 | 3.8742 | 4.7815 |
| WT2 CE (`R+0`) | 4.2510 | 3.9202 | 3.9267 | 4.7674 |
| PTB CE (`R+A`) | 4.1495 | 4.0327 | 4.0382 | 4.9947 |
| WT2 CE (`R+A`) | 4.2210 | 4.0847 | 4.1183 | 5.0231 |

**Three exams, two arms, one ordering: a real prefix and an unrelated real prefix are both far
better than no prefix, and a language-less prefix is worst by a wide margin.** On perplexity the
end-of-text penalty is +0.84 to +0.96 nats, a factor of 2.3–3 in perplexity.

## What this does not establish

- One evaluation per cell. No variance estimate, and no seed sweep.
- Two arms. No claim that the ordering or the penalty size generalises beyond these two.
- `dyn2` is not worse than `dyn1` (it is better on `R+0` PTB, 3.8742 against 3.9280), so
  nothing here says the prefix must be *about* the text — only that it must be real language.
- It does not test a non-English language. The strongest supported claim is that those 511
  positions must carry real language tokens.

## Per-file md5

| file | bytes | md5 |
|:--|--:|:--|
| `FOUR_PROTOCOLS.md` | 3364 | `c45e6444881aa135012cabf553735437` |
| `Rp0_readings.txt` | 1714 | `1e73c3d25dfed1c09f139fa7329835bb` |
| `RpA_readings.txt` | 1714 | `eb629b54e6152b868532d43f16115589` |
