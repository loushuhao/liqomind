# What is in this package, and what a reader can and cannot do with it

This file exists because "the code is available" is not a reproducibility statement. It maps each
artifact a reader of an architecture paper would look for onto where it actually is and **what state
it is in**, so that nothing has to be taken on trust and nothing missing is discovered after the fact.

Three states are used, and they are not interchangeable:

- shipped --- in this package, runs here, no download.
- archive --- exists and is checksummed, but lives on the shared NAS and must be fetched.
- absent --- does not exist. Listed so the gap is visible rather than implied.

---

## The artifact table

| # | artifact | state | where |
|--:|:--|:--|:--|
| 1 | training code (the trainer that produced the arms) | shipped | `code/SNAP_V7OPT/`, ten modules |
| 2 | evaluation code (BLiMP, PTB, WikiText-2, decontamination) | shipped, but ported for this release | `code/eval/`; see §2 below |
| 3 | per-run configuration | shipped | `launch/launch_*.sh` (the `TABBY_*` block) and the `[CALIBER-JSON]` line of each `results/arm_logs/*.log` |
| 4 | data recipe and checksums | shipped | `data/README.md`, `data/checksums.txt` |
| 5 | training logs | shipped | `results/arm_logs/` --- 1,831 lines for the `S2` arm alone |
| 6 | final checkpoints (4 × 124M arms) | archive | huggingface.co/datasets/ShuhaoLou/liqomind, 747 / 649 / 747 / 622 MB, with `MD5SUMS`; one was still in transit at the time of writing |
| 7 | intermediate checkpoints | absent | only the final step of each arm was archived |
| 8 | hardware and wall-clock accounting | shipped | paper §6.4, ~86.5 GPU-days itemised per experiment |
| 9 | model card | shipped | `MODEL_CARD.md` |
| 10 | the numbers the paper prints, recomputed from shipped artefacts | shipped | `bash verify-numbers.sh` (the audit suite, 1,545 checks) |
| 11 | evaluation re-derived from a checkpoint | runs if you supply a checkpoint | `bash replicate-eval.sh --ckpt FILE` |

---

## §1 What this means in practice

**You can check every number in the paper without a GPU, a corpus, or a checkpoint.** That is artifact
10, and it is the level to start at. It takes about half a minute and needs nothing but `python3`.

You cannot retrain an arm from this package alone. The corpus is rebuilt from public sources by
`data/README.md`'s recipe, and the recipe is complete, but the rebuild is ~10 GB and hours of work before
the first training step.

You can re-derive the §4.10 exams from a checkpoint, which is the strongest check available short of
retraining: it needs no corpus, one GPU, and a few hours per arm. Artifact 11. It requires the
checkpoints from artifact 6, which are not in this package.

---

## §2 The evaluation code, stated honestly

`code/eval/` holds the five scripts that produced the published numbers. As written for the internal
runs they resolved three paths from a fixed layout:

```
D     = 'data-disk/V8_PKG/code/SNAP_V7OPT'
TASKS = '<data-centre>/EXAM/blimp/**/*.parquet'
CKPT  = $CKPT
```

For this release those are flags --- `--ckpt`, `--model-dir`, `--blimp-dir`, `--out` --- and
`replicate-eval.sh` passes them. The scoring logic is unchanged; only the three path lines moved.
Where a script still cannot run without something not shipped (BLiMP's parquet files, which must be
fetched from the benchmark's own source), it says so and exits rather than producing a number from
nothing.

---

## §3 What is not claimed

- Not bitwise determinism. The paper states the run-to-run band it measured (§4.8); exact agreement
  across hardware is not expected and not claimed.
- Not a distributed-training recipe. Every arm was trained on one GPU.
- Not a data redistribution. No corpus bytes are shipped; the recipe and the checksums are.

---

## §4 How this compares with the papers this one is measured against

The open-LLM releases a reviewer will compare against --- OLMo being the clearest case --- ship weights,
training code, data recipe, training logs and configs together. **This package ships items 1--5, 8--10
and can run 11 given the weights; items 6 and 7 are on the archive and absent respectively.** That is a
narrower release than OLMo's, and the difference is stated here rather than left for a reader to
discover.

## §5 The one number that says your run is healthy

The `S2` arm's own log closes with

```
[TABBY-MATRIX-A2-4096-DONE] elapsed=33249s
```

against 27,636 steps, i.e. 0.831 steps/s over the whole run. A reproduction of this arm should land
in the 0.6--0.9 steps/s band.

If yours lands near 0.2, the run is in the state the trainer's own comments call the silent fallback:
`torch.compile` exhausts its recompilation budget after a handful of graph breaks and returns to eager
execution without raising anything. The rate is the only externally visible symptom. The guard is the
`graphsafe` flags the trainer sets on `model`, `mem`, `metric`, `router` and `gram` before compiling; a
component that loses its flag re-introduces a graph break.

This is stated here, and not only in a code comment, because a reader who hits it will otherwise conclude
that the architecture is four times slower than it is.
