# Number provenance

Every number the two papers print, classified by where it comes from. The check is
`verify/verify_provenance.py`, and it fails the build if any printed value is neither
shipped nor arithmetic over shipped values.

## The rule

A printed number is acceptable if it is in one of three classes:

| class | meaning |
|:--|:--|
| shipped | the literal string appears in a file under `results/` |
| derived | it equals `a ± b` (or `a / b`) over two other printed numbers, to 1e-9 |
| unaccounted | neither --- fails the build |

## Current counts

| paper | printed values | shipped | derived | unaccounted |
|:--|--:|--:|--:|--:|
| liqomind | 697 | 316 | 381 | 0 |
| lhe | 117 | 39 | 78 | 0 |

"Derived" is not a licence: it says the value is an arithmetic consequence of numbers that
*are* shipped, so a reader can rebuild it from the data. It does not say the arithmetic is
correct --- that is what `verify_paper.py`'s 893 assertions are for, and the two checks are
independent on purpose.

## What "shipped" means in practice

`results/` carries the per-arm evaluation files the tables are transcribed from:

| file | what it feeds |
|:--|:--|
| `five_size_ladder.csv` | §4.2's five-rung ladder |
| `het_vs_gpt2.csv` | the matched-parameter margins |
| `slot_ablation.csv` | §4.6's 14-arm ablation |
| `f5_results.jsonl` | the 2.49B four-cell readings |
| `protocol_effect.csv`, `four_protocol_1024.csv`, `six_cell_native.csv` | §E.1/§E.2's protocol tables |
| `volume_constraint_2p49B.csv` | the volume-mechanism sweep |
| `sparse_moe_control.csv`, `pool_decomposition.csv`, `two_by_two_factorial.csv` | §4.3, §4.3.3, §E.1 |
| `metric_g_trajectory_RpB.json` | Fig. 6 and §4.5's prior. `code/collapse_sim/read_metric_trajectory.py` writes it to `<data-centre>/mg_traj_RpB.json`; that is the same file under its script-side name, and only one copy ships |
| `eval/*.jsonl` | the six sealed checkpoints' per-1k curves |
| `dynval_archive/evdyn_HET700_s45062.jsonl` | §E.3's six-ruler reading |
| `mask_top3/top3_Rp0_152000.json` + `SOURCE.md` | §4.5's top-3 decomposition |
| `nsweep/` (four files + `SOURCE.md`) | the companion paper's §9 N-sweep |

Every directory under `results/` also carries its own `SOURCE.md` naming the machine, the
path on that machine, and the md5, so a reader can go back to the original.

## Numbers that are not shipped and never will be

Three families cannot be packaged and are named wherever they are used rather than hidden:

1. The training and validation streams (`fineweb_4096_2490M.npy` and relatives, 11.8 GB):
   too large for a repository, deposited separately or regenerated from the FineWeb sample-10BT
   shards by the scripts in `code/`. (Some dense control arms are named `*_C4_*` for historical
   reasons; their corpus is recorded in each arm's `caliber.json`, and it is not the stream above.)
2. The 71 per-arm environments (`caliber.json`, `config.txt`): recorded on the data centre
   and described in §3.4; the fields that matter are reproduced in the paper's constant table
   (§3.4).
3. The raw per-step logs (`events.jsonl`, `monitor.jsonl`): hundreds of megabytes per arm.
   The derived readings they support are shipped; the logs are named in Appendix A's artefact
   index for a reader who has data-centre access.

