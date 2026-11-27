# Where the 3,604,860 non-trainable parameters are

The paper's `live` count for the heterogeneous arm is 120,893,153 against a ledger of
124,498,013 — 2.9% of the parameters receive no gradient. This file names them.

## Method, and why it reproduces the training log exactly

The arm is rebuilt through `mx_build.wire(arm=A2, layers=12, pool=het5, ring=1)` **with the 45
`TABBY_*` environment variables parsed from that arm's own `train.log`**, then run through one
forward and backward on random data; any parameter whose `.grad` is still `None` is dead. The
checkpoint is not needed — the dead set is a property of the wired model, not of the weights.

This reproduces the training log's own line bit for bit:

```
[params] arm=A2 pool=het5 total=124498013 live=120893153 (97.1%)   ← from S2_HET_V38.log
        same build:  total=124498013 live=120893153 (97.10%)       ← from this measurement
```

The environment is what makes it match. Built with the default environment the same code reports a
different live count; the arm's own `TABBY_*` configuration is what puts it at 120,893,153. That is the
answer to "why does the same architecture have different live counts across arms": it is the env, not the
architecture.

**`deadparams_het5.log` is the record; the JSON that used to sit beside it is quarantined.** That JSON
recorded a different build and disagreed with both this log and the arm, and it was mistaken for the
record once already — see `_stale/SOURCE.md`. Do not cite it.

## The 3,604,860 dead parameters, by group

| parameter group | params | share of the dead total | what it is |
|:--|--:|--:|:--|
| `backbone_attn` (3 tensors) | 2,360,064 | 65.5% | the pyramid backbone's attention |
| `backbone_ffn` (4 tensors) | 590,976 | 16.4% | the pyramid backbone's FFN |
| `blocks.*.pool.k.weight` | 589,824 | 16.4% | the per-block pool key matrix, 12 x 49,152 |
| `metric` (5 tensors) | 24,778 | 0.7% | the fixed part of the `g` module |
| `blocks.*.mem.w_stu.weight` | 9,216 | 0.26% | the read-out path not used in this configuration |
| `blocks.*.mem.skip.weight` | 9,216 | 0.26% | a skip path the read-out bypasses |
| `blocks.*.mem.w_proj.weight` | 9,216 | 0.26% | same |
| `blocks.*._need_w.weight` | 9,216 | 0.26% | the need-gate weight, bypassed |
| `backbone_norm` (2) | 1,536 | 0.04% | |
| `gram` (3) | 770 | 0.02% | |
| biases, 4 groups x 12 | 72 | 0.002% | |

98.2% of the dead total is two things: the pyramid backbone at 2,950,040 (81.8%), which
§3.1 says is deliberately detached, and `pool.k.weight` at 589,824 (16.4%).

## The one that is not explained by the paper

The backbone is expected: the paper describes it as a detached, zero-contribution forward. **The
589,824-parameter `pool.k.weight` is not.** Twelve blocks each carry a 49,152-parameter key
matrix that is constructed, sized, and counted — and receives no gradient, because in this
configuration the routing weight is read from the Born read-out of `psi` rather than from a
learned key. It is 16.4% of the dead total and 0.47% of the whole ledger, and it has been in
every reported run.

We do not remove it: doing so would change the parameter ledger that every arm in this paper
was matched on. It is disclosed instead, and `pool.k.weight` is listed among the modules that are
present but not on the path, in the same class as the guardrails §D.1 catalogues.

## What this licenses

- The live count is reproducible from the released code and a log, not a claim.
- The 0.041% ledger match to the dense control does not extend to the live count: on the
  live axis the heterogeneous arm is 2.9% smaller than the control it beats.

## What it does not license

Nothing about training dynamics. A parameter with no gradient is a different object from a
parameter whose gradient happens to be small; this file reports the first and says nothing
about the second.

## The dense control and the iso pool, measured the same way

`live2_dense_iso.log` records both, run on 51247:

```
DENSE total=124446468 live=124446468 dead_tensors=0 dead_params=0
ISO   total=124534865 live=121510589 (97.57%) dead=3024276
```

The dense arm has zero dead tensors — every parameter in a dense transformer touches the
loss, so `live == total` by construction, and the measurement confirms it rather than assuming it.

The iso pool's dead list is the het5 list minus one row: `backbone_attn` 2,360,064,
`backbone_ffn` 590,976, `metric` 24,778, the four `mem` bypass groups at 9,216–18,432 each, and
`backbone_norm` 1,536. **What is missing from it is `blocks.*.pool.k.weight`, 589,824** — the
routing key matrix that the heterogeneous configuration constructs and does not read. That is the
single largest architectural difference between the two pools' parameter accounting, and it is
visible only because both were measured with the same instrument.

## The dense model can actually be built to that size

`dense_build_check.log` records building the dense architecture with the geometry the checkpoint
declares and one forward pass:

```
class: GPT2
built with: dim,layers,heads,vocab,ctx,ffn_ratio,rope
forward ok, logits (2, 64, 50257)
params 124446468
```

The reconstructed model sums to exactly 124,446,468 parameters --- the value the dense arm's
own log records. That is the check that the dense control evaluated in §4.10.3 is the same
architecture the paper describes, and it needed no checkpoint to run.

## Per-file md5

| file | bytes | md5 |
|:--|--:|:--|
| `deadparams_het5.json` | 10226 | `3b8990b9073a9701dd3e36c09a68aa16` |
| `deadparams_het5.log` | 6171 | `dec1b4104158dd0505c4d06158f2d9a6` |
| `dense_build_check.log` | 133 | `af1e6dfab5d326cfb62caa44ac980efc` |
| `ledger.md` | 4,895 | `e1c02e2d6968133d5633ecc77eba07b7` |
| `live2_dense_iso.log` | 4798 | `e7d2fccf77f4498c71b3f03d9b008ca0` |

