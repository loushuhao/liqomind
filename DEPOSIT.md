# Deposit checklist

Two artefacts go to Zenodo: the code repository (this one) and the weight archive.
The paper is deposited separately, or published on arXiv with the same files.

## What is deposited where

| artefact | size | destination | why |
|:--|--:|:--|:--|
| this repository (code, paper, tables, gates) | **27 MB** (`RELEASE_MANIFEST.md` carries the exact file count and digest, and both change whenever a gate is added) | GitHub, mirrored to Zenodo | small enough for Git |
| the weight archive (`RELEASE_ASSETS.md`) | 2.9 GB | Zenodo (GitHub Release as a mirror) | too large for Git history |
| the two token streams | 11.8 GB | not deposited | rebuildable from public FineWeb; `data/README.md` carries the recipe and the md5 sum |

The streams are the one thing a reader has to rebuild rather than download. That is a
deliberate choice: they are **1.81 GB and 9.96 GB** (11.78 GB together) of FineWeb tokenised with GPT-2's vocabulary,
the recipe is nine lines in `data/README.md`, and the md5 sum makes the rebuild checkable.
Depositing them would add 11.8 GB to a 2.9 GB deposit for data that anyone can regenerate.

## Before the first deposit

1. Add `repository-code:` to `CITATION.cff` once the public URL exists. The placeholder URL has been removed so the file is valid as shipped.
2. Run `bash accept.sh` and confirm `ACCEPTANCE PASS`.
3. Confirm `code/build/final_check.sh` prints `ALL GATES PASS`. The script reports its own count on the
   final line; a count quoted here would go stale, which is what happened to the "41 checks" this line
   used to carry.
4. Tag the release and push; Zenodo assigns the DOI from the tag.
5. Paste the DOI into `CITATION.cff` (the placeholder line is commented out) and re-tag.

## What the DOI should point at

The repository, not the weight archive. The weights are versioned beside it and are named
in `RELEASE_ASSETS.md` with their md5 sums, so a citation to the repository plus that file
identifies the exact weights a result was computed from.

## Files that must not be edited after tagging

`RELEASE_MANIFEST.md` carries a digest over both repositories. If it is edited after a tag,
`accept.sh` in the mirror will disagree with the tag, and a reader cannot tell which copy is
authoritative. Regenerate it with `python3 code/build/make_status.py` and re-tag.

## Checklist for the deposit page

- [ ] title matches `CITATION.cff`
- [ ] abstract matches the paper's abstract
- [ ] authors and affiliations complete
- [ ] licence: MIT (code) — the paper's licence is stated in `LICENSE`
- [ ] related identifiers: the arXiv id of the paper and of the theory paper
- [ ] keywords: mixture-of-experts, routing, trace preservation, load balancing
- [ ] the weight archive linked as a related deposit
