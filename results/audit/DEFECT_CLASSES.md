# Every defect found, by root cause, and the gate that now blocks it

Twenty-two defects were found across twenty-three audit passes. Sorted by root cause rather than by
the order they surfaced, because the pattern is what matters: **nine causes produced all twenty-two
findings**, and each cause now has a gate that fails if it recurs.

| cause | findings | why it happened | the gate that now blocks it |
|:--|--:|:--|:--|
| A. A summary was trusted instead of recomputed | 4 | values copied from a table or a chat message rather than derived from the artefact | `audit.py`, `audit2.py`, `audit4.py`, `audit7.py` |
| B. Content landed in one copy and not the other | 3 | the English and Chinese manuscripts are separate files; a fix applied to one does not propagate | `audit5.py` (number parity), `audit20.py` (abstract parity), `audit13.py` (both PDFs rebuilt) |
| C. The reference system was never tested end to end | 5 | citations added without rendering the bibliography; the Chinese heading and appendix heading differ from the English | `audit10.py` (keys, rendered coverage, entry count), `audit13.py` (undefined citations = 0), `audit15.py` (claim ledger) |
| D. A table shipped without a landed artefact | 2 | a result file sat outside the package, or its md5 was never recorded | `audit5.py` (SOURCE.md has md5), `audit8.py` (rows trace to a file), `audit9.py` (caption numbers recompute) |
| E. A cross-document number went stale | 1 | the delivery report quoted a check count from an earlier round | `audit23.py`, `audit21.py` |
| F. A source's subject was assumed, not read | 3 | the citation was placed by keyword rather than by what the work argues | `audit15.py` (ledger covers every key; recorded corrections must be present) |
| G. A placeholder survived to the release | 1 | registered as a to-do but not removed from a shipping file | `audit19.py` |
| H. Typography drifted between edits | 1 | ranges written with a literal en-dash in some places and LaTeX markup in others | `audit22.py` |

## What this table is for

Every cause above was invisible until a pass looked for it specifically. None of the twenty
defects would have been caught by a gate asking "does the paper read well" or "is this number
plausible". Each needed a check that asked *where did this value come from*.

## Causes that are not yet gated

Two residual risks are documented in `AUDIT_REPORT.md` §4 and have no automated gate:

- A wrong number that was wrong in the log first. No pass re-measures from a model; every metric is checked against the artefact that recorded it.
- Whether a citation's content supports the claim beyond its title. The ledger in
  `results/cited_sources/CLAIM_LEDGER.md` was checked by hand; that check is not automated.

Both are honest gaps rather than oversights, and both are named in the paper's own limitations.
## The twenty-second defect added a ninth cause

Round 25 found that §5 (viii) said the size-law re-fit "is not done" while §4.4 reported its result
--- a limitation that was honest when written and had silently become false.

| cause | findings | why it happened | the gate that now blocks it |
|:--|--:|:--|:--|
| I. An honest limitation went stale | 1 | the limitation was written before the work existed and was not revisited when the work was done | `audit25.py` (a negative claim may not co-exist with its own result), `audit26.py` (every "not done" is paired with a test for evidence that it was) |

**This is the one class where the defect is created by diligence rather than carelessness**, and it
is the reason rounds 25 and 26 exist.
