# The data area, and what of it goes public

Two collections, and the difference is scope, not completeness of the record:

| | data area (`results/`, beside the paper) | GitHub (public) |
|:--|:--|:--|
| what it is | the complete record: every file a number was computed from, plus the file that explains it | the public artefact: paper, code, and the parts of the data area that carry no internal detail |
| complete? | yes — nothing is left out | no, by design |
| reader | someone who wants to recompute, including from primary dumps | someone who wants to check a printed number, or cite the work |

The data area is the authority. GitHub is a copy of it with the machine-identifying material
removed, and every removal is listed below so nobody has to guess what was withheld.

## The rule

A file stays in the data area and is also published if it is a *result*: a table, a reading, a
per-arm curve, a decomposition. A file stays in the data area and is withheld if it is a *raw
capture* whose text embeds machine paths, hostnames or console framing — the numbers in it are
already published in derived form, and the capture itself only adds infrastructure detail.

## Withheld from the public package

Nothing is withheld. Two items were, and both were resolved in favour of publishing:

| item | how it was resolved |
|:--|:--|
| `results/arm_logs/` (3 files, 178 KB) | published, with `data-disk` replaced by `<DATA_ROOT>`; the numbers are untouched and no internal path ships |
| `results/routing_tensors/` (1 archive, 17.7 MB) | published; it is what the §4.5 mask table is recomputed from |



## Published from the data area

```
results/*.csv, results/*.jsonl     the ladder, margins, slot ablation, protocol and volume tables
results/eval/                      the six sealed checkpoints' per-1k curves
results/eval_carm/                 the 2.49B capability exams, each with its checkpoint md5
results/dedup/                     the n-gram decontamination
results/mask_top3/                 the top-3 decomposition
results/routing_tensors/           the 17.7 MB archive the top-3 table is recomputed from
results/cited_sources/             four small per-arm result files
results/dynval_archive/            the six-ruler JSONL
results/nsweep/                    the N = 4/5/6 arms (theory package)
```

Several of these keep a `SOURCE.md` that quotes an original path such as
`data-disk/VAULT_RPLUS/R+0/`. That is a generic container path inside the machine, not an
access route; it is kept because provenance without it is worth less than provenance with it.

## Not in either collection

The training corpora (9.96 GB, and its 1.81 GB prefix), the checkpoints (0.65–1.76 GB each — they
*are* the release), and the 71 per-arm environment files. `DATA_SOURCES.md` names every one with its
md5 and the route to it.

## No endpoint is published anywhere

Neither collection contains a hostname, a port, or a credential. Hardware is described by
specification (`RTX 4090`, `48 GB vGPU`) because that is scientifically relevant; where those
machines lived is not. `code/build/final_check.sh` scans the tree for credential patterns and
internal IP ranges, and `verify/verify_paper.py` fails the build if a cluster endpoint reappears in
the manuscript.
