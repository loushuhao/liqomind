# One-click launch packages

Three self-contained launch scripts, one per baseline in the paper's matched
comparison. Each refuses to start unless the data checksums match, because every
number in the paper is tied to a specific stream.

| script | arm | pool | tokens | steps | terminal CE (prefix-free) |
|:--|:--|:--|--:|--:|--:|
| `launch_s2_het.sh` | S2 | `het5` (5 functional atoms) | 452.8M | 27,636 | 3.6883 |
| `launch_s1_iso.sh` | S1 | `iso` (5 identical FFNs) | 452.8M | 27,636 | 3.8086 |
| `launch_g1_gpt2.sh` | G1 | dense GPT-2 | 452.8M | 27,636 | 3.9741 |

## The geometry these reproduce

All three launch `dim=768`, `layers=12`, `heads=12` --- the S2/S1/G1 arms whose
terminal readings the table above quotes. That is *not* the `672x16x12` configuration
of the five-size ladder's 124M rung: the ladder uses a rebalanced depth, the paper's
§4.2.3 records both and notes that the deeper one gains 0.077 nats, and reproducing the
ladder requires those per-size dims instead (the paper's §6.5 lists them). Pick the
geometry that matches whichever number you are trying to reproduce; the numbers in this
README belong to `768x12x12`.

## Why these three

`S2` vs `S1` isolates the heterogeneity of the expert pool: same geometry,
same token budget, same schedule, same seed, but the five slots are five distinct
operations instead of five copies of one. `S2` vs `G1` isolates the **whole
architecture** against a dense transformer at matched depth, width and parameter
count (124,446,468 vs OpenAI GPT-2's 124,439,808, +0.0054%).

## The three environments differ in exactly three places

`S2` (het) and `S1` (iso) are matched controls, so their environments differ in
only three variables. That is the point of the pair — if more differed, the
comparison would not isolate expertise heterogeneity.

| variable | S2 (het) | S1 (iso) | why it differs |
|:--|:--|:--|:--|
| `TABBY_FFN_H` | 376 | 280 | the het pool spends parameter budget on the causal convolution; the iso pool has nothing to spend it on |
| `TABBY_GEN5` | 1 | 0 | generation-5 expert content is a het-pool feature |
| `TABBY_SCALE_MODE` | `n_free` | `both_unit` | the volume normalisation the pool requires |

`G1` takes no `TABBY_*` variables at all: its architecture is specified entirely
by command-line flags, which is what makes it a clean external reference.

## Running

```bash
export CODE_DIR=/path/to/code/SNAP_V7OPT
export DATA_DIR=/path/to/data_c4          # must contain train_4096.npy, val_4096.npy
export OUT_DIR=/path/to/out/S2_REPRO
bash launch/launch_s2_het.sh
```

Each script prints a `[PREFLIGHT]` line before it launches. If that line is
absent from your log, the preflight did not run and the result is not
comparable — see `docs/PROTOCOL.md`.

## What "terminal CE" means here, and the trap it hides

All three numbers above are measured prefix-free: a window enters at 4,096
tokens with no preceding context. For `S2` and `S1` that is a fair protocol
(neither is given a prefix at training either — wait, `S1` also trains with
`TABBY_DYNEXP=1`, so it does). For any arm trained with `TABBY_DYNEXP=1` the
prefix-free protocol removes the input the mechanism supplies and costs it
0.03–0.08 nats at one epoch, rising to 0.29–0.33 at a 2.49B budget.

`G1` has no carry-over to remove, so it is unaffected.

**⇒ A prefix-free comparison therefore under-rates the het arm and cannot, on its
own, rank het against gpt2.** The paper reports both readings everywhere it
matters (§4.15.5, §4.16) and so should anyone reproducing it. See
`docs/PROTOCOL.md` for the full protocol ledger and the measured cost curve.
