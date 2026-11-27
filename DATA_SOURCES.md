# Where every data source in this paper lives

Every file the manuscript cites as the origin of a number, and where a reader can find it.
Three dispositions, and every cited file is in exactly one of them.

| disposition | meaning |
|:--|:--|
| in this package | the file is here, byte for byte, with an md5 recorded beside it |
| inside a shipped archive | the file is a member of a `.tar.gz` that ships here |
| not shipped, with a reason | too large or too many; the reason, the md5 and the route are given |

## 1. In this package

| directory | what the paper takes from it |
|:--|:--|
| `results/*.csv`, `results/*.jsonl` | the ladder, the matched-parameter margins, the 14-arm slot ablation, the four-cell and protocol tables, the volume sweep, the sparse-MoE control, the pool decomposition |
| `results/arm_logs/` | the two `EVAL_45062_R{3,4}.log` files behind §E.3, and `S2_HET_V38.log` behind §4.2 |
| `results/cited_sources/` | four small per-arm result files §4.2 and §4.3 quote by value |
| `results/mask_top3/` | the top-3 decomposition of §4.5 |
| `results/routing_tensors/` | `R+0`'s routing dump at step 152,000 — the pre-mask and post-mask tensors §4.5 describes |
| `results/eval/`, `results/dynval_archive/` | the six sealed checkpoints' per-1k curves and the six-ruler JSONL |
| `results/eval_carm/` | the 2.49B capability exams of §4.10.3, each result carrying the md5 of the checkpoint that produced it |
| `results/dedup/` | the n-gram decontamination of Appendix H |
| `data/`, `data/README.md`, `data/checksums.txt` | the corpus description and checksums |

Each directory carries its own `SOURCE.md`: source machine, original path, md5, byte count,
which sentence of the paper it supports, and what it does not support.

## 2. Inside a shipped archive

| cited as | member of |
|:--|:--|
| `psi_batch.pt`, `weights.pt` | `results/routing_tensors/Rp0_allpoints_step152000.tar.gz`, at `allpoints/step_152000/` |

A reader who wants the raw routing tensors unpacks that one 17.7 MB archive; nothing else is
needed to recompute §4.5's decomposition table.

## 3. Not shipped, with a reason

| cited file | why not | md5 | where to get it |
|:--|:--|:--|:--|
| `fineweb_4096_2490M.npy` | 9.96 GB, exceeds any repository limit | `37725bba1d7396b5195fad67ec6bb5b1` (of the version that produced these runs) | the deposit named in `DEPOSIT.md`; or rebuild from the FineWeb `sample/10BT` parquet shards with `code/build/` |
| `train_4096.npy` (the one-epoch stream) | 1.81 GB, and it is the first 110,546 rows of the file above | `4b91a25d66ac7d0aba6306d145704e78` | reconstruct by truncating the stream above to 110,546 rows; Appendix F.1 verifies the two agree element by element |
| `step_152000.pt` ×6, `step_45062.pt` | 0.65–1.76 GB each; the weights are the release itself | per-file md5 in `RELEASE_ASSETS.md` and `results/RELEASE_LANDING.md` | huggingface.co/datasets/ShuhaoLou/liqomind (10 files, 2.7 GB) |
| `caliber.json`, `config.txt` | one per arm, 71 arms; a directory of them would dwarf the paper | recorded per arm on the data centre | §3.4's protocol table reproduces the fields that matter; `results/arm_logs/*.log` shows the parsed values |
| `eval_per_1k.jsonl`, `monitor.jsonl`, `cross_T4096.json` | one per arm, up to 21 MB each | per-arm, in each arm's `MD5SUMS` | the derived readings are shipped in `results/`; the per-arm files are the raw record |

Nothing cited falls outside these three lists, and `code/build/verify_artefacts.py` fails the
build if a cited name resolves to none of them.
