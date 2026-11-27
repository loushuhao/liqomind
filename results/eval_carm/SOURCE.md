# The 2.49B capability exams: source record

Seven arms, two perplexity exams, both protocols for the six heterogeneous arms and the dense
control at its best-conditioned protocol. This file states where every number came from and
what it does not licence.

## Machine and data

```
machine   23818, NVIDIA vGPU-48GB (49,140 MiB)
stream    data-disk/FINE/fineweb_4096_2490M.npy   (608000, 4097)   2,490,368,000 tok
          data_md5 37725bba1d7396b5195fad67ec6bb5b1  — the exact stream all seven arms trained on
exams     WikiText-2 test (wikitext-2-raw-v1, 4,358 rows)
          scored tokens 285,921 --- the `n_tok` every arm records in `blimp_oneepoch_wt2.json`
          (the dedup analysis counts the same split differently, 283,287 tokens; that number is
          `results/dedup/dedup_fineweb_big.json`'s and is not the exam's)
          PTB test (raw.githubusercontent.com/wojzaremba/lstm/master/data/ptb.test.txt, 105,243 tokens)
```

## Checkpoints

| arm | DC1 path | notes |
|:--|:--|:--|
| `R+0` | `VAULT_RPLUS/R+0/checkpoints/step_152000.pt` | md5 `d11137caaca22ae276e21c3b7b4441c1` |
| `R+A` | `VAULT_RPLUS/R+A/checkpoints/step_152000.pt` | md5 `4fe8473e5afd342d2456cc4eb60c5719` |
| `R+B` | `VAULT_RPLUS/R+B/checkpoints/step_152000.pt` | |
| `R+C` | `VAULT_RPLUS/R+C/checkpoints/step_152000.pt` | |
| `C_HET_S2ENV` | `VAULT_CHET/C_HET_S2ENV/step_152000.pt` | `DYNEXP=1` |
| `C_HET_NOPREFIX` | `VAULT_CHET/C_HET_NOPREFIX/step_152000.pt` | `DYNEXP=0` |
| `C2_GPT2_FWBIG` | `VAULT_C2/40747_C2_GPT2_FWBIG/step_final.pt` | dense, 652,222,194 B, `step=152000` |

The six heterogeneous arms were evaluated with the training-side harness
`tabby8_het_train.py --eval_ckpt … --eval_dyn {0,1}`, which reconstructs the model through
`mx_build.wire(arm=A2, layers=12, pool=het5, ring=1)` and restores `tau` and `tf_measured`
from the checkpoint. Every run reported `missing=0 unexpected=0`, i.e. the weights loaded
completely — this is the check that the model is the one that was trained.

The dense arm was evaluated with a purpose-written script using `gpt2_matrix.py`'s `GPT2`
class: geometry inferred from the checkpoint (`dim=768, layers=12, heads=12, rope=True,
ffn_ratio=4.0560`), `missing=0 unexpected=0`, `step=152000`.

## Protocols

| protocol | input | meaning |
|:--|:--|:--|
| `dyn0` | 4,096 tokens, prefix-free | the convention in which every arm sees the same input |
| `dyn1` | 4,608 tokens with the 511 real preceding tokens restored | each prefix-trained arm at its best-conditioned reading |

Per §4.7's rule the dense arm has no prefix branch, so **its best-conditioned reading is
`dyn0`** and only that is reported. Its `dyn1` would score the same weights on an input they
were never trained to receive.

Scoring is a single pass over the whole split per exam: no truncation, no shuffling, GPT-2 BPE
(50,257), cross-entropy over every real target position. The PTB exam is word-level by
construction (the source text is space-tokenised before BPE).

## What "one task at a time" cost

The machine allows one job at a time, so the arms were run sequentially: transfer of a 1.755 GB
checkpoint (≈3.5 min at ~8.6 MB/s server-to-server), then two evaluations per arm. Drive
scripts live at `<data-centre>/XFR/d6.sh` on the data centre with logs at `<data-centre>/XFR/d6.log`.

## A bug worth recording

An earlier driver grepped the first `CE=` line from the harness output. The harness prints
the `dyn0` result unconditionally and only then the requested protocol, so an `--eval_dyn 1`
invocation prints two `CE=` lines and the first is `dyn0`. That driver therefore produced
"`dyn1`" readings identical to `dyn0` — eight numbers, all void. They are marked
`"VOID - remeasure"` in `carm_exams_partial.json` and were replaced by re-runs using
`grep "eval_dyn=1" | tail -1`. No void number ever entered the paper.

## What these numbers do not licence

1. No BLiMP for these arms. The grammaticality exam exists only for the one-epoch ladder;
   §4.10.3 says so and makes no grammaticality claim at 2.49B.
2. Not a scale comparison. Both groups are 152,000-step / 2.49B-token arms; nothing here
   says anything about 842M or 1.2B.
3. The PTB anchor is not a comparison. GPT-2's published 65.85 word-level PTB perplexity
   is measured on a model with a different training budget and a different tokeniser
   convention for the same text; it is printed as an anchor and labelled not comparable
   wherever it appears.
4. `dyn0` is the shared-protocol reading, and §4.7 says that convention handicaps the
   prefix-trained arms. The `dyn1` column is where those arms are read at their best; the two
   columns answer different questions and neither is "the" answer.

## BLiMP: what is in this directory and what was thrown away

Six verified files, one per arm, each carrying the md5 of the checkpoint that produced it and
the restored `tau`:

| file | arm | macro (8/67 subtasks) | `DYNEXP` |
|:--|:--|--:|:--:|
| `blimp_verified_CHETNOPREFIX.json` | `C_HET_NOPREFIX` | 0.8901 | 0 |
| `blimp_verified_Rp0.json` | `R+0` | 0.7120 | 1 |
| `blimp_verified_RpC.json` | `R+C` | 0.6711 | 1 |
| `blimp_verified_RpB.json` | `R+B` | 0.6633 | 1 |
| `blimp_verified_RpA.json` | `R+A` | 0.6536 | 1 |
| `blimp_verified_CHETS2ENV.json` | `C_HET_S2ENV` | 0.6335 | 1 |

**Which of the two BLiMP tables is the paper's.** Two sets of numbers exist for these arms and they differ
by a lot --- `R+B` reads 0.6633 on the 8-of-67 verification subset and 0.7644 on all 67. **The paper quotes
the 67-subtask files under `blimp67/`**, which is what its "67 subtasks x 1000 pairs" header claims. The
`blimp_verified_*` files exist for a different purpose: they carry the checkpoint md5 and the restored
`tau` alongside the accuracy, and `blimp_collect_final.txt` uses them to establish that the six arms are
six distinct checkpoints. A reader who finds the 8-subtask column and compares it to the paper will see
0.6633 against 0.7644 and should read this paragraph rather than conclude either is wrong.

`blimp_collect_final.txt` is the collector's output: six arms, **all md5s distinct, all `tau`
values distinct**. That check is the point --- see `blimp_ANOMALY.md`.

Discarded, and no longer in this directory: an earlier six-run batch whose results were
written to one shared file name. Two of its arms returned bit-identical per-task accuracies and
identical `tau`, which cannot happen for two different checkpoints; the cause was that arm
loading the previous arm's checkpoint. Those files were deleted rather than kept beside the
verified ones, because a directory that holds both invites exactly the mistake the batch made.

What the table means and does not. The `DYNEXP` column, not the accuracy column, drives
this table: the single prefix-free-trained arm scores 0.8901 and the five prefix-trained arms
score 0.6335--0.7120. §4.10.3 reports that as a *protocol confound*, not as a capability
ranking, and states the fix that has not been run. `blimp_ANOMALY.md` is the working note that
established it.

**Four file names, one set of weights (and two pairs of aliases).** The `ckpt` field in these files names the
file each run loaded, not the model it is. `cur_Rp0.pt`, `cur_Rp0_eos.pt`, `cur_Rp0_unrel.pt` and
`cur_pfx.pt` **all carry md5 `d11137caaca22ae2`** --- they are the same `R+0` checkpoint scored under four
different 511-token prefixes (neutral, end-of-text, irrelevant, and the neutral one again from an earlier
run). Likewise `cur_CHETS2ENV.pt` / `cur_C_HET_S2ENV.pt` are one checkpoint under two names, and
`cur_C_HET_NOPREFIX.pt` / `cur_np.pt` are one checkpoint under two names. **A difference between two rows
that share an md5 is a difference of protocol, never of model.**

## The checkpoint md5s the paper prints

The seven-arm table prints the first 16 hex of each checkpoint's md5. Where the full value is
recorded, it is given here; where only the truncation survives in the record, that is said rather
than filled in.

```
d11137caaca22ae276e21c3b7b4441c1   R+0               results/eval_carm/blimp67/pfx_Rp0_eos.json
4fe8473e5afd342d2456cc4eb60c5719   R+A               results/eval_carm/blimp67/std_RpA.json
9d5e01bf24537faf94ad77959f5dcb55   R+C               results/eval_carm/blimp67/pfx_RpC.json
7a5310faf1323d1b10771f0dc1ff6916   R+B               results/eval_carm/blimp67/pfx_RpB.json
e4d29f8fedb4944aebe11d588487b61f   C_HET_S2ENV       results/eval_carm/blimp67/pfx_CHETS2ENV.json
2040e3cd9a4e25a0a6fe3d9682909827   C_HET_NOPREFIX    results/eval_carm/blimp67/std_CHETNOPREFIX.json
238fbd935f5f85d6b56db07d9f9a78f5   C2_GPT2_FWBIG     results/eval_carm/blimp67/SOURCE.md
```

| `blimp67_Rp0.json` | the first 67-subtask run of `R+0`, before the collector was split per arm; superseded by `blimp67/pfx_Rp0.json` and `blimp67/std_Rp0.json`, kept so the earlier value is auditable |

| `blimp_oneepoch_67sub.json` | the one-epoch BLiMP results, six arms, `n_sub = 67` with the full `sub_acc` map: the source of the 0.6384 / 0.6221 / 0.6209 figures and of the 2.4-point cost |

| `carm_exams_full7.json` | the seven-arm capability sweep in one file, per arm and per exam, from which the §4.10.3 table rows are transcribed |

| `blimp_collect_snapshot.txt` | the collector's console output at the time the six checkpoints were verified; `blimp_collect_final.txt` is the settled version |
