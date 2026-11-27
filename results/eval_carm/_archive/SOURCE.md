# Archived raw artefacts from 51247

Both tarballs were produced on 51247 and verified by md5 on both sides.

| file | bytes | md5 | contents |
|:--|--:|:--|:--|
| `EXAM_SYNC_V1.tgz` | 18,287 | `c43ecbce658f525b45ef9c7bfbfe03f2` | 13 result JSONs, 4 scorer scripts, 5 driver scripts, 4 run logs |
| `EXAMS_RAW_V1.tgz` | 3,218 | `95fdc9c512ef93ea5aaf7f1218d19f91` | the 12 `/tmp/ev_*.txt` files, the complete output of every `dyn1/2/3` evaluation |

Why these exist. The JSON files in `blimp67/` and `ptb_dyn/` are the readable summaries;
these are the unedited originals behind them, so that any number in the paper can be walked back to
the run that produced it without trusting the summary.

`EXAMS_RAW_V1.tgz` is unpacked here as `ev_Rp{0,A}_*.txt`. Each holds one invocation of
`tabby8_het_train.py --eval_only`, which prints the `dyn0` line as well as the requested
`dyn1/2/3` line, so the four protocols for an arm come from three invocations per exam.

## The three copies

The same two tarballs exist in three places, and all three hash identically:

| where | path |
|:--|:--|
| the compute host (51247) | `<data-centre>/EXAM_SYNC_V1.tgz`, `<data-centre>/EXAMS_RAW_V1.tgz` |
| the data centre (DC1) | `data-disk/ORDERS/EXAMS_20261115/` |
| this package | `results/eval_carm/_archive/` |

Checked byte-for-byte with `md5sum` on all three on 2026-11-15: `c43ecbce…` and `95fdc9c5…`.
`verify/audit/audit27.py` re-hashes the local copies and requires this table to name both remote
locations, so a package that lost its mirror record fails the gate.

## The three-copy check, and what it covers

Each archive exists in three places and the md5 is identical in all three:

| copy | path | md5 |
|:--|:--|:--|
| compute host (51247) | `<data-centre>/EXAM_SYNC_V1.tgz`, `<data-centre>/EXAMS_RAW_V1.tgz` | `c43ecbce658f525b45ef9c7bfbfe03f2` / `95fdc9c512ef93ea5aaf7f1218d19f91` |
| data centre (DC1) | `data-disk/ORDERS/EXAMS_20261115/…` | same two |
| this package | `results/eval_carm/_archive/…` | same two |

Re-verified at the end of the current pass: the local copies still hash to those two values, and both
remote copies were read over ssh and hashed in place, returning the same strings. `verify/audit/audit58.py`
re-checks the local side and the recorded values on every run; the remote comparison needs a network
round trip and is therefore recorded here rather than in the suite.
