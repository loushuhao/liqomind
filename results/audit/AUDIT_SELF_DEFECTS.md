# The audit scripts' own defects, by cause

Sixteen defects were found in the audit scripts themselves, not in the paper. They are recorded
rather than deleted, because the pattern says something about how these checks go wrong.

| # | pass | the script said | the truth | cause |
|--:|:--|:--|:--|:--|
| 1 | 2 | `has_metric("iso dead", ...)` expected 3,024,276 | the paper printed `163,043,844` (a state-dict sum), which my regex matched as a 6-digit count | pattern too loose |
| 2 | 4 | the size-law fit returns b = 0.1698 | the paper's formula is `log10`; with `log10` it is 0.3909 | formula assumed, not read |
| 3 | 4 | eleven CSVs are "not rectangular" | they carry `#` comment lines and, in one case, two tables | file format assumed |
| 4 | 5 | `paper/figs` has no PDFs | the build includes PNGs; the tex says `figs/*.png` | extension assumed |
| 5 | 6 | three data-centre paths are unlocated | the paper's own convention (`ORDERS/`, `VAULT_`) *is* the locator | rule narrower than the convention |
| 6 | 7 | `iso live %` and `842M live` are missing | one is derivable from the printed total and live; the other is printed as 842.1M | expected a form the paper never promised |
| 7 | 9 | figure 7 has no caption | the body has Fig. 1–6; the appendix figure is Fig. D.1 | numbering assumed |
| 8 | 10 | nine bibliography entries are uncited | the citation regex split on `;` but the paper uses `, @key` | separator assumed |
| 9 | 12 | a `mean document length` row lacks its n | that row is a metric name, not a statistics row | row classifier too broad |
| 10 | 12 | 「无一例外」 is an unhedged universal | it modifies a five-point measured sequence, which is monotone | scope of the quantifier ignored |
| 11 | 13 | all four PDFs fail to build in a clean room | the clean room had no `.sty` or `figs/` | harness incomplete, not paper broken |
| 12 | 17 | three "the first …" phrases are priority claims | they are positional (`the first 511 tokens`) | sense of "first" not distinguished |
| 13 | 18 | the paper has no limitations section | it uses §6.6 "scope of the claims" with a numbered list | heading assumed |
| 14 | 19 | 24 placeholders are live in shipping files | most are the to-do register itself | scope of the scan |
| 15 | 23 | the theory package's 247 checks are stale | 247 is the theory gate's real count | two different gates conflated |
| 16 | 24 / 27 | the report is inconsistent | the cached suite total predated a new script | stale cache protected an old fact |

## The pattern

**Four of the sixteen (2, 4, 9, 13) assumed the document's form instead of reading it.** Four more
(1, 8, 12, 15) assumed a pattern's meaning instead of its context. Three (3, 5, 10) applied a rule
more narrowly than the document's own convention. Two (11, 16) were harness staleness. One (6)
demanded a form the paper never promised. Two (7, 14) were scope errors.

**So the dominant failure mode of a number-checking script is not missing a bad value --- it is
refusing a good one.** That is why every pass in this directory prints the number of checks it ran
*and* the evidence for its failures: a gate that fails silently is useless, and a gate that fails
loudly and wrongly is worse than none, because it teaches the reader to ignore it.

## The rule that came out of this

Nothing in `verify/audit/` may fail without printing what it looked at. Every `ck()` in this
directory records a detail string, and `run_all.py` prints the failures rather than only a count.
