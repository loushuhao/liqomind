# Model card — LiqoMind 124M (the arm this paper measures)

Following the model-card convention the open-weight releases use. Everything here is stated in the
paper or recomputed by this package; nothing is new.

## What it is

A 124,498,013-parameter decoder-only transformer whose feed-forward is replaced by a pool of five
functionally distinct operators, apportioned per token by a router that is a completely positive,
trace-preserving map over a five-component prior the task loss cannot reach. Trained from scratch on a
4,096-token-tokenised FineWeb sample-10BT stream at one epoch (452,788,224 tokens, 27,636 steps; `data_md5 4b91a25d`) — **not C4: the dense control arms carry `C4` in their names for historical reasons, and the heterogeneous arms do not use that corpus.**

| | |
|:--|:--|
| parameters, ledger | 124,498,013 |
| parameters, receiving a gradient | 120,893,153 (97.10%) |
| layers / width / heads | 12 / 768 / 12 |
| context | 4,096 scored, 4,097 stored (the extra column carries the 511-token prefix) |
| vocabulary | GPT-2 BPE (50,257) |
| training tokens | 452,788,224 (one epoch) |
| optimiser | AdamW, `lr` per `launch/launch_s2_het.sh`, WSD schedule, **warmup 62 steps = 1,015,808 tokens** (62 × b4 × 4,096, as the arm's `[CALIBER-ENV] warm_steps=62` line records) |
| seed | 42 |
| hardware | one RTX-class GPU; 4.0 GPU-days for this arm (§6.4) |

## Intended use

Research on transformer architecture: what happens when the feed-forward is a routed pool of distinct
operators rather than a stack of identical ones. It is a subject of study, not a product. It has not
been instruction-tuned, aligned, or safety-evaluated, and it should not be deployed.

## What it is not

- Not comparable to GPT-2 or any other model at a different data budget. The paper's dense control is a
  GPT-2-*recipe* transformer trained from scratch on the same stream, not OpenAI's released checkpoint.
- Not a claim of general capability. Its only measured advantages are terminal cross-entropy on the
  training distribution and, at the 2.49B budget, on two held-out exams; on BLiMP at one epoch it
  *loses* 2.4 points (§4.10), and the paper says so in the abstract.
- Not multilingual, not long-context beyond 4,096, not evaluated on reasoning, code, or safety.

## Known limitations

Each is a numbered item in the paper's §5: single seed (no error bars), one GPU per arm, the 842M rung
needing gradient checkpointing, the 2.49B stream being a **three-segment** construction (a byte-copy of the V50B prefix, the remainder of shard `000`, and shards `001`–`003` filtered to `token_count ≥ 300`) read sequentially, the
PTB exam not run at one epoch, and every measured budget at or below the Chinchilla point.

## How to check this card

```
bash verify-numbers.sh        # every figure above, recomputed from the shipped artefacts
```

`audit59.py` requires the ledger figures on this card to equal each arm's own `[params]` line and its
`caliber.json`.
