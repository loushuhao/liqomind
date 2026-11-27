# Release manifest

Generated after the final verification pass. Both repositories compile from their own
contents alone; neither needs the data centre, the NAS, or a GPU.

A copy of this file sits inside each repository as well, so that a reader who clones one of
them alone still reaches the checksums their Appendix A cites.

## Package digests

| repository | files | size | content digest (md5 of the sorted per-file md5 list) |
|:--|--:|--:|:--|
| `liqomind` | 401 | 26.9M | `0546fedded51819c97dd58c7df9898e7` |

**What the count excludes, and why.** It is the set that ships. `code/SNAP_V7OPT/` — thirteen archived
source modules at the data centre and in this working tree — is **not** part of it: §3.2 records their md5s and
Appendix A.3 states they are available on request rather than shipped, and six audit passes read them locally to
check the readable edition against the archived one. Before this revision the count above included them, so the
manifest described 413 files while 396 actually shipped; five gate files written during the review had never been
copied to the delivery zone at all.
| `lhe` | 49 | 19.7M | `332f778fb98502f83ed9b7b2463a912a` |

Excluded from the digest: `.git/`, the LaTeX intermediates `*.aux *.log *.blg *.out *.bbl`, and `RELEASE_MANIFEST.md` itself --- the file records the digest of the tree it sits in, so including it would be circular.

## Verification state

| gate | result |
|:--|:--|
| `liqomind/verify/verify_paper.py` | 1017 checks, exit 0 |
| `lhe/verify/verify_theory.py` | 248 checks, exit 0 |
| `liqomind/code/build/verify_csv_vs_paper.py` | 241 numeric cells, 0 unexplained gaps |
| `liqomind/code/build/nature_style.py` | 11 style metrics reported; abstract, introduction and discussion held to the paragraph target |
| `liqomind/code/build/verify_artefacts.py` | every filename the two papers cite that should ship is present on disk |
| `lhe/verify/verify_xrefs.py` | every §X.Y the two papers cite resolves to a heading in one of them |
| `final_check.sh` | ALL GATES PASS |
| `MAIN.pdf` | 90 pages, 0 errors, 0 overfull, 0 missing characters |
| `THEORY.pdf` | 26 pages, 0 errors, 0 missing characters |

## One table is labelled provisional, one was cleared

| table | status |
|:--|:--|
| `slot_ablation.csv` (§4.6) | provisional. The 13 E-group arm directories are on the data centre, but their stored per-1k evaluations settle about 0.07 lower in absolute terms than the printed column (baseline 5.8081 against 5.8805), with the same ordering and nearly the same deltas (A3b +0.199 against +0.189; A4b +0.011 against +0.014). The four B-group arms have no directory at all. §4.6's finding rests on the ordering, not on the absolute column. |
| `four_protocol_1024.csv` (§E.2) | provisional. The `dyn2` and `dyn3` columns --- the two protocols the section turns on --- have no archived evaluation anywhere on the data centre; a search for those readings returns no file. The `dyn0`/`dyn1` columns do exist but at 4,000 rows, not the 1,024 used in the table. The project's own protocol ledger records the legal protocol per arm without the per-protocol numbers. |
| `six_ruler_45062.csv` (§E.3) | cleared. The four clean-ruler rows reproduce bit-for-bit from `VAULT_HET700_FINAL/EVAL_45062_R3.log` and `EVAL_45062_R4.log`. An earlier release note called this table unverifiable; that was a directory error on our side --- the logs live under `VAULT_HET700_FINAL/`, not `VAULT_HET700/`. The two cross-domain rows and the contaminated R1 row come from the arm's cross-domain log and are not per-ruler re-reads. |

A re-run that stores its evaluation next to the arm is the fix for the remaining
provisional table.

## What is *not* in either package

- no model weights, no corpus, no tokeniser merge file
- no credentials of any kind
- no file over 50 MB (the largest is a 17.7 MB routing-tensor archive; the largest PDF is the 100-page Chinese main paper at 1.5 MB)
