# Per-1k evaluation traces for the three arms of the iso-pool control

Three arms, one file each. These are primary artefacts: every number §4.3.2 quotes is an entry of
one of them, and the three-way decomposition can be recomputed from the last line of each.

| file | arm | pool |
|:--|:--|:--|
| `S2_HET_V38_eval_per_1k.jsonl` | `S2_HET_V38` | het5, the five functional atoms |
| `S1_ISO_V42_eval_per_1k.jsonl` | `S1_ISO_V42` | iso, five identical FFNs |
| `G1_C4_s42_eval_per_1k.jsonl` | `G1_C4_s42` | dense GPT-2 recipe, no expert pool |

Format. One JSON object per logged evaluation: `{"step": int, "ce": float, "ppl": float}`, 32 lines
per arm at every 1,000 steps up to the terminal reading. `ce` is in nats per token and `ppl` is
`exp(ce)` — the units the paper uses throughout.

What the terminal lines are. 3.688281 (`S2`), 3.808645 (`S1`), 3.974068 (`G1`), from which
`S1 − S2 = 0.1204` (42% of the distance to dense) and `G1 − S1 = 0.1654` (58%).

Provenance. Copied from the data centre's `VAULT_V50B/{arm}/eval_per_1k.jsonl`; the three files are
byte-identical to those members apart from the filename. Their md5s are below, and
`verify/audit/audit5.py` requires a SOURCE with md5s in every `results/` subdirectory.

md5

```
a613a42550e8285a9a992c7faa253f6f  G1_C4_s42_eval_per_1k.jsonl
1c77aa9af421ff83eec487ffbccba90e  S1_ISO_V42_eval_per_1k.jsonl
1e37510671c42ea24bb88fc69ba593b8  S2_HET_V38_eval_per_1k.jsonl
```
