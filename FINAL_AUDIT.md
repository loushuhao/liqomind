# Final audit

One page of evidence for the two requirements that drove this release and for the eight delivery
requirements. Every line below is a command you can re-run, not a claim.

## Requirement (A) — every `dyn0`/`dyn1` reading states each side's best-conditioned protocol

| check | command | result |
|:--|:--|:--|
| the rule is stated once, at the head of §4.7 | `grep -c "How to read any \`dyn0\`" paper/MAIN_PAPER_FINAL.md` | 1 |
| the routing arm's best reading is named with a reason | `grep -F "its carry-over branch exists to consume that prefix"` | present |
| the dense control's best reading is named | `grep -F "it has no prefix to receive"` | present |
| exactly two valid comparison modes are given | `grep -c "shared protocol\|best-conditioned each"` | 4 |
| no place states a one-sided conclusion | `verify_paper.py` blocks | 6 assertions |

## Requirement (B) — no deprecated data, withdrawn checkpoint, or corrected figure

| withdrawn item | occurrences in the manuscript |
|:--|--:|
| `3.715` (dense arm on the wrong corpus) | 0 |
| `0.208` (the withdrawn "reversal" gap) | 0 |
| "appears to reverse" | 0 |
| "the advantage *as published*" | 0 |
| `0.093 to` (the withdrawn protocol-corrected range) | 0 |
| `step_140000` (mid-training checkpoint) | 0 |

`CORRECTION_LEDGER.md` ships alongside: 19 correction/verdict files were read on the data
centre; five changed a printed number and the paper's response to each is recorded there,
eight were checked and found not to affect any printed number, six belong to other lines.
`verify_paper.py` contains eight assertions that fail the build if any withdrawn string
returns.

## The eight delivery requirements

| # | requirement | evidence |
|--:|:--|:--|
| 1 | line-by-line proofread | `verify_paper.py` 866 assertions; `verify_theory.py` 231; `verify_numbers.py` 92 external decimals each traced to a line; `verify_csv_vs_paper.py`, `verify_docs.py`, `verify_artefacts.py` |
| 2 | GitHub upload set | `README.md`, `LICENSE`, `CITATION.cff`, `requirements.txt`, `data/README.md`, `RELEASE_ASSETS.md`, `DEPOSIT.md` — all present, and every gate the READMEs cite ships |
| 3 | public weights | 10 files, 2.7 GB on huggingface.co/datasets/ShuhaoLou/liqomind, md5 sums in `RELEASE_ASSETS.md`, per-file landing record in `results/RELEASE_LANDING.md` |
| 4 | code comments | internal markers 0, `comment_gate.py` passes, comments agree with the code about env defaults and about the anti-collapse arithmetic |
| 5 | two-paper structure | main paper arXiv/CL shape with four contributions; theory paper theorem → proof → measurement → boundary conditions (§12) |
| 6 | typography | four PDFs (both papers, both languages): 0 errors, 0 overfull boxes, 0 missing glyphs, 0 undefined references; 79 + 29 subsections with no duplicate or dangling numbers |
| 7 | doubts resolved | six open doubts closed, each with a stated reason; `OPEN_ITEMS.md` records the two that remain and why |
| 8 | top-conference narrative | title restored to the settled one, 234-word abstract, four-paragraph introduction, and the three reviewer attacks a matched-parameter study invites are answered in §4.1, §4.2.2 and §3.7 |

## Reproduce this page

```bash
bash accept.sh                       # full suite, non-zero exit on any failure
bash code/build/final_check.sh       # 41 checks including a rebuild from the shipped markdown
python3 verify/verify_paper.py       # 866 assertions
```
