# One-epoch WikiText-2 exam, six sealed checkpoints

Source: `data-disk/ORDERS/exam_wt2_results.json` on DC1, copied here verbatim.
md5 of this file: `e38158d2720c6fcb4c2de46a15f0436f`.

| arm | PPL | CE | tokens |
|:--|--:|--:|--:|
| S2_HET_V38 | 76.85 | 4.3419 | 285,921 |
| S3_HET_V39b | 77.64 | 4.3520 | 285,921 |
| S4_HET_V44 | 78.68 | 4.3653 | 285,921 |
| G1_C4_s42 | 99.61 | 4.6012 | 285,921 |
| G2_C4_s43 | 109.51 | 4.6960 | 285,921 |
| G3_C4_s44 | 100.56 | 4.6108 | 285,921 |

Protocol as recorded in the file: whole-split cross-window evaluation, GPT-2 BPE, 285,921 test
tokens, `miss: 0` on every arm. Group means recomputed from these six rows: **het CE 4.353 PPL
77.72, dense CE 4.636 PPL 103.23** — the values the paper prints.

**This file was added to the package because the paper's §4.11 table had no landed artefact.**
The audit that found the gap is `verify/audit/audit8.py`.
