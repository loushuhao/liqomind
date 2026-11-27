# Per-arm logs referenced by the paper

Repository status. These three files **are published**: they are what §4.2 and §4.17 read their numbers from, and a reader who cannot open them cannot check those sections. They are sanitised rather than withheld: the data-centre root `data-disk` appears in the logs as `<DATA_ROOT>`, so the numbers are untouched and no internal path ships. The digests below are of the sanitised copies in this directory.

Three files the manuscript cites as the place a number was read from. They are copied here
verbatim so a reader does not need data-centre access to check them.

| file | bytes | md5 | what the paper uses it for |
|:--|--:|:--|:--|
| `EVAL_45062_R3.log` | 6,685 | `9644a016eff595bc3638039bc5156ae8` | §4.17's six-ruler reading of `HET700` at step 45,062, ruler R3 |
| `EVAL_45062_R4.log` | 6,685 | `f71f137f877119590e3563359a051624` | §4.17, same checkpoint, ruler R4 |
| `S2_HET_V38.log` | 167,596 | `41dec8fcda7ee1afc08595be8a118ee2` | §4.2's one-epoch ladder; the `LAUNCHB` line records the arm's pool, scale mode and data path |

## Provenance

```
EVAL_45062_R3.log   data-disk/VAULT_HET700_FINAL/EVAL_45062_R3.log
EVAL_45062_R4.log   data-disk/VAULT_HET700_FINAL/EVAL_45062_R4.log
S2_HET_V38.log      data-disk/VAULT_V50B/S2_HET_V38/S2_HET_V38.log
```

All three were copied from the data-centre host on 2026-11-13 with `scp`; the byte counts and
md5s above are of the copies in this directory, so they identify what a reader is looking at.

## What they establish, and what they do not

Do: the per-ruler cross-entropy readings in §4.17 come from these logs and not from a
summary; the `[EVAL-ONLY]` lines record which checkpoint step was scored, how many environment
variables were parsed, and `missing=` / `unexpected=` for the weight load. `S2_HET_V38.log`
records `pool=het5 scale=n_free gen5=1` on its first line, which is what §4.3's two limits
paragraph describes as the difference between the S1 and S2 arms.

Do not: any of them establish *why* a reading has the value it has. They are the primary
record of what was run, not an explanation of it.
