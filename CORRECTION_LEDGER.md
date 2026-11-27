# Known-correction ledger

Every correction the project has recorded on the data centre (`ORDERS/`, 2026-11-01 →
2026-11-12), and what this paper does about each. The purpose is narrow and worth stating:
**a number can survive a correction it never depended on, and cannot survive one it did.**
This file is the list we checked the paper against, so that a reader can see which of the
two cases each correction is.

The corrections were found by scanning every `REPORT_*`, `*_CORRECTION*`, `*_VERDICT*` and
`*_BLOCKER*` file under `ORDERS/` on the data centre (21 verdict/correction files and 8
`REPORT_*` files as of 2026-11-12).

## 1. Corrections that changed a number this paper prints

| # | correction | what was wrong | what the paper now does |
|--:|:--|:--|:--|
| 1 | `REPORT_CORRECTION_C2CKPT_20261112.md` | The dense 2.49B arm was scored from `checkpoints/step_140000.pt` (a mid-training checkpoint, 1,647,921,568 B, with optimizer state) instead of `step_final.pt` (652,219,986 B). The two differ by 0.209 CE. | §4.7 and §4.16 print the `step_final` readings only: R3 3.868164 / 3.879100, R4 3.901329 / 3.889061. The withdrawn mid-checkpoint numbers appear nowhere. |
| 2 | Same file, plus the stream audit | An earlier §4.7 compared the routing arm against `EHE_CHINCHILLA_GPT2_ARCHIVE`, which was trained on C4 (`data_md5 2c8457ec`), not the FineWeb extension the routing arms used (`37725bba`). The two streams share only their 110,546-row prefix; `np.array_equal` on the first 110,546 rows is `True` and on the last row is `False`. | The comparison uses `C2_GPT2_FWBIG` (`data_md5 37725bba`, 608,000 rows, 2,490,368,000 tokens, 152,000 steps) — the arm matched on stream, step count, batch, schedule, warm-up and seed. `EHE_CHINCHILLA_GPT2` is not cited as a control anywhere. |
| 3 | Consequence of 1 and 2 | The paper concluded that "the advantage appears to reverse at 2.49B" (het 3.923 vs gpt2 3.715, "0.21 above"). That pairing was wrong on both arms. | The reversal claim is withdrawn. §4.7 now reports a 0.18-nat lead prefix-free and 0.26 best-conditioned, and a gate asserts that the strings `apparent reversal`, `appears to reverse`, `the advantage *as published*`, `3.715` and `0.093 to` never reappear in the paper. |
| 4 | `VERDICT_PARAMS_SIZES.md` | Two rung labels were wrong: what was called 600M is 532M, and what was called 1B is 842M (793.5M was a mis-scaled smoke-test artefact). | The ladder is reported as 48M / 124M / 400M / 532M / 842M, with counted parameter totals (51.8 / 124.5 / 341.5 / 501.8 / 842.1 M) rather than labels. No config was changed; only the naming. |
| 5 | `CE_012_VERDICT_FINAL.md` + `FUSECE_AB_VERDICT.md` | Two arms of the same architecture, same parameter count, same data/schedule/seed, differed by 0.12 nats, traced to one gate implemented two ways (two independent `Linear` layers vs one merged `Linear(dim→2)`); `wskip.weight` has norm 0.0000 with 0 of 36,864 entries non-zero in one checkpoint and 9.8433 with 36,864 of 36,864 non-zero in the other. | §3.7 now reports this as the paper's implementation floor: every architectural comparison here is a 0.48–0.81 nat gap, which is 6–10× this floor, and no claim rests on a difference smaller than 0.12 nats. |

## 2. Corrections checked and found not to affect any printed number

| correction | finding | why it does not bite |
|:--|:--|:--|
| `CAUSAL_LEAK_VERDICT_V2.md` | Adjudicates S2_HET_V38 as clean (`past_maxdiff = 0.000000e+00` at the pre-training check). The window-leak report from the closing line referred to a *different* architecture (the H-group, built on an older pool) and to a library-line arm also named "S2". | The arm this paper calls S2 is the clean one; §4.2.4 states the pre-training check and the source line. |
| `DEFINITION_RULING_AND_CORRECTIONS.md` | Fixes the vocabulary: token-level collapse = `ipr < 0.3N`, a per-token event; layer-mean bias = a tilted layer mean, which is specialisation, not collapse; expert death = marginal usage < 1% pooled over all layers and steps. | The paper already keeps the three apart: §6 reports the layer-mean maximum (20.52–22.34%) and the token-level collapse rate (0.003%) as explicitly different statistics, and §4.5 reports usage shares (1.164% floor) rather than calling them collapse. |
| `V60_ROUND68_GPT2_VERDICT.md` | Five machines carried five different `gpt2_matrix.py` md5s. Diffing them: training mathematics (RoPE, `ffn_ratio`, `--no-pe`, eval grid) identical; the only differences are a `ppl` overflow guard in a log line and an MoE branch that defaults off. Verdict: the gpt2 arms are comparable. | No number changes. §3.7's convention paragraph records the environment-diff discipline this verdict established. |
| `STATUS_CORRECTION_842M.md` | Two false alarms during monitoring ("process gone", "checkpoints empty"); the 842M run was healthy throughout. | No number changes. |
| `IMPACT_VERDICT.md` | Audits each of the data-source claims in the paper against actual files on the data centre; all resolve. | Independently confirms the provenance statements in §7 and Appendix A. |
| `VERDICT_DYN2.md` | Fixes the `dyn2` wrong-prefix protocol: prefix row index `(i + 1024) mod N`, and `dyn3` added as an all-EOT sanity condition. | §4.16.1 documents `dyn2` and `dyn3` exactly this way, and ships the six-ruler evaluation JSONL that contains them (`results/dynval_archive/`). |
| `REBUILD_249B_CORRECTION.md` | Records that a hand-built 2.49B extension (cycling the prefix) was inferior and was deleted; the official stream is the one built shard-by-shard from real C4/FineWeb shards. | The paper's declared 2.49B stream is the official one (`data_md5 37725bba…`), and `data/README.md` gives its row count, byte count and md5. |
| The remaining library-line verdicts (`LIB_*`, `WIN_DA_V7`, `FUSECE_AB`, `EXP22_B_GROUP_BLOCKER`, `HET_RERUN_BLOCKER`, `CKPT_DIFF_VERDICT`) | These belong to the library/retrieval line or to superseded arm campaigns. | Neither paper cites them; Appendix A's artefact index does not list them. |

## 3. What this ledger does not cover

The ledger covers corrections that exist as written records on the data centre. It
cannot cover a change nobody wrote down. Two places where that risk is real are stated in
the paper rather than here: §4.8 gives the one training-noise scale the design makes
measurable (0.013 nats) and compares every margin against it explicitly, and §3.7 gives the
implementation floor (0.12 nats) with the same instruction. A number that is smaller than
either of those is not treated as a difference anywhere in this paper.

## 4. Re-running the scan

```bash
# on the data centre
ls ORDERS/ | grep -iE 'CORRECTION|VERDICT|BLOCKER'
grep -l 'CORRECTION\|correction' ORDERS/*.md
```

A new correction file appearing under `ORDERS/` should be added to §1 or §2 above before the
next release, and `code/build/verify_numbers.py` will catch any digit that no longer traces
to the paper.
