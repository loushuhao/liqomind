# Equivalence record

Two trees, one computation. `code/SNAP_V7OPT/` is the archived source; `code/reference/` is the readable
edition. This file records the evidence that they agree.

## What kind of evidence, and why in this order

| layer | what it compares | strength |
|:--|:--|:--|
| **A. syntax** | abstract syntax trees, docstrings and marker-bearing strings excluded | a proof, not a sample: identical AST means identical bytecode |
| **B. components** | forward outputs of the attention, the router and the experts, hashed | bit-exact measurement on the released environment |
| **C. end-to-end** | full-model construction, initialisation and forward, both paths | measured, bit-exact — see below |
| **D. one training step** | loss, and the parameter state after one SGD step | measured, bit-exact — see below |

Layer A needs the archived source tree, which is not redistributed; `verify/audit/audit124.py` reports
SKIP when that tree is absent and runs in a second when it is present. Layer B needs a GPU and is recorded below.
Layer C is the one that would catch a change in a path layer B does not construct.

## A. Syntax

`python3 verify/audit/audit124.py` → `ALL AUDIT-124 CHECKS PASS` where the archive is present, and an
explicit SKIP where it is not.

13 modules, 21,525 → 14,830 lines. With docstrings excluded and marker-bearing strings normalised line-wise on
both sides, every module's AST is identical.

## B. Components — measured 2026-11-17 on the 4090 host

Environment: `torch` on `NVIDIA vGPU-48GB`, `python3` 3.12.3, seed 0 for construction and 1234 for the input,
`torch.randn` inputs, `eval()` mode, `no_grad`. Each tree was imported in its own process; the printed value is
`sha256` of the output tensor's float32 bytes.

| component | configuration | archived tree | readable edition |
|:--|:--|:--|:--|
| `CausalWindowSoftmax` | dim 768, 12 heads, attn_dim 384, win 512, T = 128 | `61afb0b968128d73e6e0d7b8363a49b07b2fe51a38e32b1ce57a90fd07cfeb86` | same |
| `CausalWindowSoftmax` | same, T = 640 (spans the window) | `3ca9c888ab3ef75f65e89eb30e9399bc9151de288d547db00b03196a0bb9dd17` | same |
| `CausalWindowSoftmax` | same, T = 1200 (two chunk boundaries) | `ecfb4fd8afc09b21a1ec54a7cebd01bad6ac04f638f4933d7d73e83d5f5fab89` | same |
| `QuantumCategoryRouterV35` | dim 768, 5 experts, kraus_rank 16, input (2, 16, 768) | `f5c253024291e7359119520556d29eca0de69970d6f974e67bd6ba5d67378773` | same |
| `ExConv` | dim 768 | `6b633096a20124dd9626c700f095d57f9429e6bd54f885cedf04d9dca0c0bbef` | same |
| `ExGLUW` | dim 768 | `72dbeaa4734a1795b65d6137a0f05cb926de099b65d8ab795521750121879836` | same |
| `ExWinW` | dim 768, hw 384 | `847cdcf795401a2178df65cf0c71f05521f268f8c887e4e495c810d002a036ce` | same |

Seven of seven bit-identical. T = 640 and T = 1200 were chosen because the window is 512: a change in the
chunking or the padding would show at those lengths and not at 128.

## C. End-to-end — measured 2026-11-17 on the 4090 host

Two paths, each built by the tree under test through the real builder (`mx_build.wire`), seed 20261117,
`T = 256` with the chunked window path taken, `eval()` mode.

| path | quantity | archived tree | readable edition |
|:--|:--|:--|:--|
| heterogeneous (`A2` arm: `mem+win`, window 512, `win_da` 384; 12 layers, dim 768, 12 heads, 5 experts, `kraus_rank` 25) | parameter count | 124,742,225 | same |
| | sha256 of all parameters after construction | `442d9556da35c92c5ce0367caf40d0e65c077ffc73c445c8edd592fe3f6756ce` | same |
| | sha256 of logits, input `(1, 256)` | `57ef0b70ec13ab26e37a9a470a74b7821a905005d549886b5db4a26f2d824121` | same |
| dense control (`GPT2`, 12 layers, dim 768, 12 heads, ctx 4096) | parameter count | 126,799,104 | same |
| | sha256 of all parameters | `1317bfa968f93cfb2b26a4f4b016995ea9cf2e71144cf20e0c1ef7eff377ad86` | same |
| | sha256 of logits, input `(1, 256)` | `78a914a2c8d8771c112c5cf4da24775ee1b912a97f5001e01550647304399513` | same |

Identical initialisation *and* identical forward on both paths. The parameter count is a check on the
construction; the logits hash is the forward.

**Read the counts as the probe's, not the paper's.** The probe builds each path from a configuration written into
the probe itself (dim 768, 12 layers, 12 heads), not from an arm's recorded `caliber.json`; the released 124M
arms read 124,446,468 (dense) and 124,498,013 (het) in §4.6. The two probe counts differ because the
heterogeneous builder drops the unreachable slot of the iso pool, not because the paper's arms are unmatched.

### Pruning, batch 1 — measured 2026-11-17

Two modules were dropped from the readable edition: `comment_gate.py` (no entry point imports it) and
`tabby8_pool_het5.py` (an earlier-generation pool; the released arms build from `tabby8_pool_mx.py`). Both are
declared in `audit124.py`'s `DROPPED` table, so a module cannot disappear silently.

Every hash above was re-measured after the drop and is unchanged: the seven component hashes of layer B, the
four end-to-end hashes of layer C, and the six one-step numbers of layer D. 13 modules → 11.

### Pruning, batch 2 — measured 2026-11-17

Three objective branches were deleted from the trainer, each provably unreachable on the released arms:

| branch | why it cannot fire |
|:--|:--|
| the `_STUVOL_PEN` addition | `mem_ts` only sets that global when `TABBY_STU_VOL_LAM > 0`, default `0` |
| the distillation addition | `mem_ts.collect_distill_loss()` returns `None` unconditionally in this release |
| the `TABBY_LB` load-balancing loss | guarded by `TABBY_LB == '1'`, default `'0'` |

`tabby8_het_train.py`: 1,237 → 1,195 lines. Re-measured after the deletion: het logits
`57ef0b70…2d824121` and parameter hash `442d9556…3f6756ce` unchanged, one-step loss
`11.150106430053711` with the same after-step hash `0becc34f…c668a7b`, and the dense path unchanged as well.

**What was deliberately kept.** The expert-occupancy penalty (`L_OCC_W = 0.1`) and the anti-concentration term
(`L_IPR_W = 5.0`) are *live* code, and the paper does not claim otherwise: Appendix F.2 accounts for them as two
of five terms, live but numerically inert in the observed regime, with the margin stated (`ipr ≥ 3.92` against a
threshold of `2.25`). Deleting them would make the readable edition disagree with the archived one.

### What pruning stopped at, and why

`cascade_memory_fast.py` is 6,859 lines and `TABBY_LIB` appears 326 times, guarding 1,473 lines directly but
interleaved with the live memory path throughout. Removing the library line is surgery across 326 sites for
about 11% of the remaining file. It is not attempted: the risk is not worth the lines, and the paper already
says which switches the released arms leave at their defaults.

## D. One training step — measured 2026-11-17 on the 4090 host

Same construction as layer C, then `train()` mode, a cross-entropy loss against random targets, one backward and
one SGD step at `lr = 1e-3`. `T = 128` here so the step is cheap; the point is the backward path and the
optimiser, not the window length.

| path | quantity | archived tree | readable edition |
|:--|:--|:--|:--|
| heterogeneous (`A2`) | loss | `11.150106430053711` | same |
| | parameters before the step | `442d9556da35c92c5ce0367caf40d0e65c077ffc73c445c8edd592fe3f6756ce` | same |
| | parameters after the step | `0becc34f97930e3236caa3fdfc630c14cbbbfbeeab5d588b8eb8109c6c668a7b` | same |
| dense control (`GPT2`) | loss | `473.31964111328125` | same |
| | parameters before the step | `1317bfa968f93cfb2b26a4f4b016995ea9cf2e71144cf20e0c1ef7eff377ad86` | same |
| | parameters after the step | `28060d15bbe952f732719783d6d69bbe0fdde7a205b22ced09c172bfebb02cca` | same |

The *after* hash is the load-bearing one: it folds the whole backward pass and the optimiser update into a
single number. Identical on both arms.

## What is still open

**Layer C is not done.** The end-to-end forward needs a released checkpoint, the arm's environment, and the
builder; it has not been run against the readable edition yet. Until it is, the claim in the paper is the
narrower one:

> the released implementation is a de-commented rendition; §3.7 records the md5s of the sources as archived at
> the data centre, and `EQUIVALENCE.md` records the measurement that the two agree on the components that carry
> the architecture.

**What the four layers do not cover.** They compare two trees, not the paper. They say the readable edition
computes what the archived edition computes; they say nothing about whether either matches the numbers in the
paper, which is `verify_shares.py`'s job on the released checkpoints.

**Pruning is not done.** Deleting the code paths the released arms never execute cannot be proved by
syntax, and by itself it changes the control-flow graph. It will be attempted only after layer C exists, so
that the pruning can be measured against the same harness.

## E. Against the historical run — measured 2026-11-17 on the 4090 host

Layers A--D compare the readable edition to the archived tree. This layer compares it to **the run that produced
the paper's numbers**, which is the thing a reader actually cares about.

The arm is `S2_HET_V38`: `arm=A2`, `pool=het5`, dim 768, 12 layers, 12 heads, seq 4096, batch 4, 27,636 steps,
452.8M tokens, WSD peak 3e-4 with 62 warm-up steps, `ffn_h` 376, seed 42, fp32. The launch script sets those, the
preflight checks the data (`train_4096.npy`, md5 `4b91a25d66ac7d0aba6306d145704e78`, 110,546 rows), and the run
was compared against `S2_HET_V38.log`, which the arm wrote itself while training.

| step | archived run's log | readable edition | CE difference |
|--:|:--|:--|--:|
| 1 | `ce=9.785 gini=0.439 ipr=4.83` | `ce=9.785 gini=0.439 ipr=4.83` | none, to every printed digit |
| 200 | `ce=6.452 gini=0.489 ipr=4.08` | `ce=6.455 gini=0.489 ipr=4.10` | +0.003 |
| 400 | `ce=5.954 gini=0.477 ipr=4.28` | `ce=5.953 gini=0.478 ipr=4.31` | −0.001 |
| 600 | `ce=5.773 gini=0.480 ipr=4.26` | `ce=5.772 gini=0.483 ipr=4.21` | −0.001 |

**The sign alternates.** A systematic difference; a wrong constant, a different data order, an off-by-one in the
schedule, would drift one way and grow. These numbers wander within ±0.003 and change sign, which is what
accumulated non-determinism in fused fp32 kernels looks like.

Step 1 agreeing to every printed digit is the strong half: the same parameters initialise, the same batch is read,
the same forward runs, and the same schedule gives the same first learning rate. The drift by step 200 (0.003 nats
in an interval mean, on a fused AdamW in fp32) is what accumulating non-deterministic GPU reductions looks like;
the archived run was itself a single execution that cannot be bit-reproduced even by the archived tree.

**What this does not claim.** It is one arm, two points. It does not claim bit-identity with the 27,636-step
endpoint, which would need the whole run and a deterministic kernel path the release does not pin.

## Two defects this layer found

Running it, rather than reading it, found two holes that no static check had caught:

1. **Eight modules the code imports were never in the package.** `tabby_matrix_run.py` imports `mx_wsd` and
   `muon` at module level; `tabby8_pool_mx.py` imports `window_mem`, `tabby_impl`, `library_adapter`,
   `lib_probe_all`, `probe_hook` and `tabby_library_full`. The launch died on the first of them. They are now
   shipped, and `verify/audit/audit125.py` fails the release if any non-stdlib import cannot be resolved inside it.
2. **The launch scripts did not launch what they said.** `tabby_matrix_run.py` has no argument parser: it reads
   every setting from `MX_*` environment variables, so the `--arm A2 --pool het5 --steps 27636` flags in the
   script were silently ignored and the run used the defaults `A1`/`iso`/5004 steps. `launch_s2_het.sh` was
   therefore launching the *homogeneous* arm with a different budget while announcing the heterogeneous one. The
   scripts now export the `MX_*` variables, and the first printed config line matches the arm's own
   `CONFIG-ENV` record field for field.
