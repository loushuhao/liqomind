# Routing tensors for the top-k mask decomposition (§4.5)

Repository status. This directory is part of the data area, not of the public
repository. The archive is 17.7 MB and is available on request; `PUBLIC_RELEASE.md` states the
split. The paper's §4.5 decomposition ships in `results/mask_top3/`, which needs no unpacking.

The archive `Rp0_allpoints_step152000.tar.gz` (17,732,500 B, md5
`819522c73a74f567c71737a0757d52ba`) is the routing state of `R+0` at step 152,000, as that run
archived it. It is what makes the "before the mask / after the mask" claim in §4.5 checkable
rather than asserted.

## What is inside

| member | bytes | what the paper does with it |
|:--|--:|:--|
| `allpoints/step_152000/psi_batch.pt` | 18,433,508 | the router's complex amplitudes, `real`/`imag` of shape 4 × 4608 × 5 × 25; the Born readout is the pre-mask distribution |
| `allpoints/step_152000/weights.pt` | 369,820 | shape 4 × 4608 × 5; exactly three entries non-zero per token, which is what shows `topk_mask(weights, 3)` is live |
| `allpoints/step_152000/collapse_mask.pt` | 19,642 | the sentinel — `ipr < 0.3N` — per token |
| `allpoints/step_152000/input_ids.pt` | 148,646 | the batch the routing above belongs to |
| `allpoints/step_152000/labels.pt` | 148,567 | targets for that batch |
| `allpoints/step_152000/metrics.json` | 209 | the per-call metrics recorded with the dump |

## Provenance

```
source      data-disk/VAULT_RPLUS/R+0/allpoints.tar.gz   on the data-centre host
copied      2026-11-13 with scp, byte count and md5 verified after transfer
layer       4 = eval batch size; 4608 = 511 prefix + 4096 window + 1 pad; 5 = experts; 25 = Kraus rank
```

## What this licenses

Reproducible from the package: the claim that every token has five non-zero pre-mask
entries and exactly three post-mask entries; the layer-level shares in the decomposition table;
and the retained-atom counts. A reader with torch can recompute all of it from this archive
alone.

Not licensed: anything about arms other than `R+0`, and anything about a different step.
This is one checkpoint's one batch. The paper's mask table is drawn from exactly this dump, and
`results/mask_top3/` holds the top-3 decomposition computed from it.

| `SHARE_RECOMPUTE.md` | the one run that recomputed the twelve expert shares from `psi_batch.pt` and `weights.pt`; produced on the compute host, where torch and the archive both live |
