# The evaluation scripts behind §4.10

Five scripts, and none of them is a one-off: each is the exact code that produced a published
number, kept so the number can be regenerated rather than trusted.

| script | what it does | produces |
|:--|:--|:--|
| `mkwt2.sh` | pulls WikiText-2's test split through a mirror and writes `wt2.test.txt` | the exam text |
| `blimp.py` | scores BLiMP minimal pairs by summed log-probability, per subtask | `blimp_res_<arm>.json`, carrying the checkpoint md5 it loaded and the restored `tau` |
| `g2exam.py` | scores a dense checkpoint on the same two evaluation sets — the arm that has no prefix branch | the dense control's `dyn0` readings |
| `collect.py` | folds the per-arm BLiMP results into one table and checks that every md5 and every `tau` is distinct | `blimp_verified_all.json` |
| `dedup_full.py` | the 13-gram / 50-token / sentence-level decontamination of §4.10.1 | the overlap counts |

## Why `collect.py` exists

An earlier batch wrote every arm's result to one file name. Two of its runs came back
bit-identical — same per-task accuracies, same `tau` — which cannot happen for two different
checkpoints. `collect.py` is the check that catches that class of error: it refuses to summarise
until every checkpoint md5 and every restored `tau` is distinct. See `blimp_ANOMALY.md`.

## Dependencies

`torch`, `numpy`, `transformers` (for the GPT-2 BPE tokenizer), `pandas` (for BLiMP's parquet
files), `datasets` (for WikiText-2). `blimp.py` and `g2exam.py` need the model code in
`code/SNAP_V7OPT/`; the first constructs the heterogeneous pool through `mx_build`, the second
builds the dense model from `gpt2_matrix.py`.

## Running them

`blimp.py` takes `CKPT`, `LOGS` (the arm's `train.log`, from which the 47 `TABBY_*` environment
variables are parsed) and `ARM` (used only to name the output). The per-arm logs are in
`results/arm_logs/` for the one-epoch arms; for the 2.49B arms they live in the data area.

Nothing here reads a cached intermediate. Each score is computed from the checkpoint and the
exam text on the run that reports it.
