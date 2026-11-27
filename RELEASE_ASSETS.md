# Release assets: weights

The repository ships code and paper. The trained weights are too large for Git and are
released as a separate archive (GitHub Release asset, mirrored to Zenodo). This file is the
inventory and the checksum list.

Some of these are kept for one specific reason.

The paper's numbers can be checked without them: every table in the paper traces to a CSV in
`results/`. What the weights add is the ability to re-run an evaluation and get the same number.

## What ships, and why only this

Each released file holds `model_state`, `config`, `tabby_env`, `step`, `tau` and
`tf_measured`, and nothing else.

Dropped from the training checkpoints:

- `optimizer_state` — 922 MB, 55% of the original file, useless once training has stopped
- `scheduler_state`, `rng_state_cpu`, `rng_state_cuda` — only meaningful for resuming
- `input_batch`, `target_batch` — the tensors of one particular step, not a dataset

Kept separately as JSONL, because figures in the paper are drawn from them:

- `*_trace.jsonl` — `tf` at every logged step
- `*_events.jsonl` — the full step-level event log (loss, ipr, entropy, collapse counters)

Total: 2.9 GB across 4 checkpoints and 7 logs.

## Files

| file | arm | step | what it is |
|:--|:--|--:|:--|
| `liqomind_S2_het_124M.pt` | `S2_HET_V38` | 27,636 | the heterogeneous 124M arm; the paper's main subject |
| `liqomind_S1_iso_124M.pt` | `S1_ISO_V42` | 27,636 | the isolated-pool control: five identical FFNs — **known truncated in this copy; see the note below** |
| `liqomind_G1_dense_124M.pt` | `G1_C4_s42` | 27,636 | the dense GPT-2 baseline, matched protocol |
| `liqomind_Rp0_152k.pt` | `R+0` | 152,000 | the long-budget arm (2.49B tokens) |

## One file is known to be truncated

`liqomind_S1_iso_124M.pt` is 680,525,824 bytes but is **not a readable zip**: it carries 727 local file
headers and no central directory, so the archive ends mid-entry. The other three checkpoints open normally
(887, 152 and 887 entries). The file hashes to `96db7606f6326c16d1896e1b46d1ad9a` on disk against
`de2631bcea3edb666dacdd614e6ba837` in the list below.

**What this does and does not affect.** The paper prints one number from this arm — terminal cross-entropy
**3.808645**, the isolated-pool control in the pool decomposition — and that number is sourced to
`results/pool_decomposition.csv`, which ships and is recomputed by `verify/verify_numbers.py`. No claim in
either paper depends on loading this checkpoint. What a reader cannot do is load the weights themselves.

**Where a good copy would come from.** The original training output is `S1_ISO_V42/step_final.pt` on the data
centre at 1,759,140,840 bytes — the full training checkpoint including optimiser state, from which this
release file was exported. The export that produced the `liqomind-release-v1` container is not in either
repository, so re-deriving a byte-identical copy is not possible from the published material;

## Checksums

```
7a3b03c7f581c33d72bb6c87cf3ed7f6  liqomind_S2_het_124M.pt
de2631bcea3edb666dacdd614e6ba837  liqomind_S1_iso_124M.pt
12fa833028ea7b99e7612bdfe8d2ef14  liqomind_G1_dense_124M.pt
081f784e89b9d312888f2a5826ffca48  liqomind_Rp0_152k.pt
4dfdf189fea62c9b555ba7b22729e11c  liqomind_S2_het_124M_trace.jsonl
fc32cec5c8c992a3af9e1fb12358589a  liqomind_S2_het_124M_events.jsonl
175433893fbec1233a5073c17c416930  liqomind_S1_iso_124M_trace.jsonl
dfc9a545ab89087448aa54385dbc143e  liqomind_S1_iso_124M_events.jsonl
0a100f9259045b57622f9196e474fb8a  liqomind_Rp0_152k_trace.jsonl
d4153e0a4f7e4a959e78a902d3e84166  liqomind_Rp0_152k_events.jsonl
```

The authoritative list is `md5sums.txt`, generated on the release host and verified by
loading each file and comparing `step` and `tf_measured` against the values the paper reports.

## Parameter counts: read this before counting

`model.parameters()` on the heterogeneous arm returns 124,498,013. Summing the released
`state_dict` instead returns 195,831,175, and the difference is aliasing rather than extra
weights: the tied embedding is stored under both `embed.weight` and `lm_head.weight`, and the
shared metric module is registered under the model's top level as well as under each of the
twelve blocks. The same effect appears in the dense control, whose `state_dict` sums to
163,043,844 for 124,446,468 real parameters.

The checkpoints ship the `state_dict` shape unchanged so that `load_state_dict(strict=True)`
works without a remapping step. Counting with `parameters()` after constructing the model is
the way to reproduce the paper's figures.

## Loading

```python
import torch
ckpt = torch.load('liqomind_S2_het_124M.pt', map_location='cpu', weights_only=False)
model.load_state_dict(ckpt['model_state'], strict=True)
```

The environment variables that determine the architecture are in `ckpt['tabby_env']`; set them
before constructing the model, or the pool will build with the wrong widths and load will fail
with a shape mismatch rather than silently succeeding.


## NAS landing status (2026-11-13)

The archive below is on the shared NAS at
huggingface.co/datasets/ShuhaoLou/liqomind, with `MD5SUMS` alongside it:

| file | size on disk | state |
|:--|--:|:--|
| `liqomind_S2_het_124M.pt` | 784 MB | landed, zip valid |
| `liqomind_S1_iso_124M.pt` | 681 MB | **landed but truncated — see the note above** |
| `liqomind_Rp0_152k.pt` | 784 MB | landed, zip valid |
| `liqomind_G1_dense_124M.pt` | 652 MB | landed, zip valid |
| 6 `*_trace.jsonl` / `*_events.jsonl` | 16 MB total | landed |
| `MD5SUMS` | 591 B | landed |

**The checksum step exists and it did not catch this file.** The transfer script compares the local md5
against `MD5SUMS` and aborts on mismatch, but the manifest it compared against listed
`de2631bcea3edb666dacdd614e6ba837` and the file on disk hashes to
`96db7606f6326c16d1896e1b46d1ad9a` — the comparison either did not run for this entry or ran against the
wrong manifest. `verify/verify_weights.py` now checks every released weight against `MD5SUMS` and reports
this file as the one mismatch of ten; it is a separate gate from `final_check.sh` and is not part of the
audit suite, which is why it went unreported for several rounds.

