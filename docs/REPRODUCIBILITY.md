# Reproducibility

## What is claimed, and to what tolerance

| claim | tolerance | how to check |
|:--|:--|:--|
| S2 terminal CE 3.6882812 | ±0.01 at every constant-LR evaluation point | `launch/launch_s2_het.sh`, compare `results/eval/S2_HET_V38_eval_per_1k.jsonl` |
| S1 terminal CE 3.808645 | ±0.01 | `launch/launch_s1_iso.sh`, compare `results/eval/S2_HET_V38_eval_per_1k.jsonl` |
| G1 terminal CE 3.9741 | ±0.01 | `launch/launch_g1_gpt2.sh` |
| five-size ladder is monotone | ordering only | `results/five_size_ladder.csv` |
| protocol cost curve | ±0.01 nats per point | `results/protocol_effect.csv`, re-measure at your own budget |

Bit-for-bit reproduction is not claimed and is not obtainable: cuBLAS kernel
selection and reduction order differ across GPU models and driver versions, and two
runs of identical code on the same machine diverge at the first step to within one
float32 ULP (7.63e-6 measured), which chaos amplifies to ~3 nats in a 200-step
training CE. Every number in the paper is therefore a tolerance claim, and the
tolerance is stated above rather than hidden.

## What you need

- 1 × 48 GB GPU for the 124M arms (27.6k steps ≈ 8 h at ~1.0 s/step for a
  *single uninterrupted* run). The paper's §6.4 compute ledger charges the whole
  training-order matrix 25 GPU-days for eight such arms plus the paused and
  restarted runs, so the 8 h figure is a per-launch floor, not the matrix's total.
- Python 3.10+, PyTorch ≥2.1, one GPU per arm
- ~11 GB disk per arm for checkpoints if you keep every milestone
- The two data files from `data/README.md`

## Determinism knobs

Set these if you want the *tightest* reproduction available on your hardware:

```bash
export CUBLAS_WORKSPACE_CONFIG=:4096:8
# in-process: torch.use_deterministic_algorithms(True, warn_only=True)
#             torch.backends.cudnn.deterministic = True
#             torch.backends.cudnn.benchmark     = False
```

`warn_only=True` matters: strict mode fails on this stack for a handful of ops
that have no deterministic implementation, and the failure is in the library, not
in the training loop. With the knobs set, two runs still diverge at step 6 by one
ULP — which is why the tolerance above is 0.01 and not 1e-6.

## The five failure modes we hit, so you don't

1. `--warm-tokens 1024` instead of `1024000`. The trainer computes
   `warm_steps = round(warm_tokens / (batch*seq))` and floors at 1, so a missing
   three zeros silently gives a 1-step warmup instead of 62. The arm still
   trains and the loss still falls; the endpoint is ~0.2 worse. Every launch
   script here prints `warm_steps` in its preflight for exactly this reason.
2. A checkpoint directory without `CKPT_KEEP_LIST`. The trainer then writes
   only `step_final.pt`, so you cannot evaluate at intermediate steps and cannot
   plot a trajectory. Set it explicitly.
3. Killing a run that has finished its steps but not its finalisation. The
   step counter reaches its target before the final eval and the final checkpoint
   are written. A launch script that checks only the step counter will kill the
   previous arm mid-finalisation and lose its terminal weights. Wait for
   `[TABBY-…-DONE]` and the checkpoint file and process exit.
4. Comparing two arms evaluated under different protocols. See
   `docs/PROTOCOL.md`. This one is worth more than the other four combined.
5. Trusting a row-level overlap check. It passes contaminated validation sets
   (see `docs/PROTOCOL.md` §4). Use 64-token probes.

## Log lines worth grepping

| line | meaning |
|:--|:--|
| `[CONFIG-ENV] … warm_tokens=1024000 warm_steps=62` | the warmup is right |
| `[PREFLIGHT] train_md5=… val_md5=… rows=… steps=…` | the data is the data the paper used |
| `[EVAL-ONLY] eval_dyn=0 … CE=…` | prefix-free reading |
| `[EVAL-ONLY] eval_dyn=1 … CE=…` | prefix-restored reading |
| `[EVAL-ONLY] DELTA (dyn1 - dyn0) = …` | the protocol cost for that checkpoint |
| `[TABBY-MATRIX-A2-4096-DONE] elapsed=…` | training finished *and* finalised |
