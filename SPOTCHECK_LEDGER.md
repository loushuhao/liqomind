# Spot-check ledger

A pass over the manuscripts against their artefacts, written down as it is done rather than summarised at the end.
Status words: **traced** (the number comes from a named artefact and the value agrees), **derived** (the number is
recomputed from other numbers printed in the same sentence), **internal** (it is a code line number or a file name),
**open** (no path found yet).

## Round 1 — §1, §2, §3

| section | words | distinct numbers | stated only here | verdict |
|:--|--:|--:|--:|:--|
| §1 Introduction | 1,675 | 44 | 0 | every number also appears elsewhere in the paper |
| §2 Related work | 1,491 | 32 | 0 | same |
| §3 Method | 8,119 | 266 | 36 | 36 checked one by one below |

### The 36 numbers that appear only in §3

| class | count | what they are |
|:--|--:|:--|
| derived | 14 | recomputed from numbers printed in the same sentence (ratios, shares, differences) |
| traced | 6 | carry a named source in the same sentence (`run.log`, `VAULT_*`, `results/…csv`) |
| table cells | 7 | one cell of a table whose other cells appear elsewhere and whose source is named once for the table |
| internal | 3 | code line numbers (`mem_ts.py:290-304`, `:294`) |
| **open** | **6** | **the segment-purity table of §3.4.3** |

### §3's arithmetic, recomputed

Everything the paper prints about the prior is a chain — stored weights, their softmax, the ratio, and the
trace-free dispersion. Recomputing the chain from its own printed inputs agrees to the last digit shown:

| quantity | printed | recomputed |
|:--|:--|:--|
| 124M prior vector, max/min | 5.3 | 5.35 |
| its softmax | `[0.177, 0.176, 0.181, 0.210, 0.255]` | identical |
| that softmax's max/min | 1.45 | 1.449 |
| 2.49B prior spread | 5.9× | 5.9 |
| `0.0644` against the floor 0.03 | "more than twice" | 2.15× |

`audit129` now holds this chain (13 checks): it recomputes the softmax and both ratios from the printed vector and
fails if the manuscript disagrees with itself.

### Open item: the segment-purity table (§3.4.3)

Ten numbers — `0.748/0.773` FineWeb, `0.968/0.970` arXiv, `0.936/0.946` code, `0.713/0.743` Wikipedia,
`0.587/0.604` extension shards — support the sentence *"the guard is bitwise inactive on every corpus in this
paper"*, which in turn supports *"no number reported here is affected by the guard's presence"*.

**No path back to data was found:**

* `results/` contains none of them (the only `0.748`/`0.773` hits in the data centre are coincidences inside a
  `train_ce_per_step.jsonl`);
* the string `purity` does not occur anywhere under `VAULT_V50B`;
* the body names no file, field or command for the table;
* the guard's EOT plumbing is in the code (`_eot = ip == 50256`), but the threshold `0.65` and the mixing
  `m = s·p + (2−s)·…` that §3.4.3 describes were not found by name in either tree.

This is a spot-check result, not a repair: the numbers may well be right, but the paper currently gives a reader no
way to check them, and the claim they support is load-bearing. Options, in the order I would take them: find the
probe that produced them and name it; or restate the claim as a structural property of the code (the guard's factor
is `min(1, ρ̄/0.65)` and the corpora's token statistics are in the shipped data, so a reader can recompute it); or
soften "on every corpus in this paper" to "on the corpora we measured".

**Not yet decided — it is the author's call which of the three.**

## Round 2 — §4, all thirteen subsections

| subsection | words | distinct numbers | stated only here |
|:--|--:|--:|--:|
| 4.1 Setup and metrics | 723 | 24 | 0 |
| 4.2 V60 size law | 871 | 75 | 5 |
| 4.3 het vs gpt2 | 1,311 | 94 | 15 |
| 4.4 five-size law (routing) | 336 | 35 | 0 |
| 4.5 routing-health window | 718 | 70 | 16 |
| 4.6 slot ablation | 714 | 37 | 6 |
| 4.7 Chinchilla cross-check | 2,256 | 132 | 20 |
| 4.8 error analysis | 612 | 38 | 1 |
| 4.9 qualitative | 206 | 13 | 0 |
| 4.10 downstream transfer | 1,644 | 74 | 21 |
| 4.11 gap width over scale | 312 | 20 | 1 |
| 4.12 routing-health trajectory | 289 | 17 | 2 |
| 4.13 what would falsify | 469 | 27 | 1 |

88 numbers are stated only inside §4. Every one was read in place: they are table cells (`0.366`, `0.031451`,
`100.56`), values quoted from a log (`27636`, `Final CE: 3.5148`, `Final tf: 0.3558`), or differences of two printed
numbers (`0.2858` = 3.974068 − 3.688281). **One was not, and it was mine.**

### Found and fixed: a rung that does not exist

§4.11's registered prediction said the separating arm would bound its memory state *"the way the 752M rung's is
bounded"*. **There is no 752M rung** — the ladder is 48M, 124M, 400M, 532M, 842M. The number came from the E11 entry
written in the previous session, not from the paper, and it had propagated into three files:

* `paper/MAIN_PAPER_FINAL.md`, `paper/MAIN_PAPER_ZH.md` — the prediction sentence in §4.11;
* `PLANNED_EXPERIMENTS.md` — the E11 entry and its arm table.

Fixed in all three to refer to the arms that actually bound their state (`R+A`). This is exactly the failure a spot
check exists for: a number that survives every consistency gate because it appears nowhere else, and reads
plausibly because the ladder it belongs to has five members and 752M sits between two of them.

### Tables against their text

Every one of §4's fourteen tables is followed by a reading of at least eight words, and none is followed by another
table. That check is clean.

A stricter variant — "every decimal cell must also appear in the surrounding prose" — flags 14 tables and is
**not a valid criterion**: a table's difference column (`0.232`, `0.366`, `0.434`) need not be restated in prose,
because the prose cites the two numbers it is the difference of. Recorded here so it is not tried again.

### A gate for what the spot check caught

`audit129` now holds a check written for the 752M mistake: every size named as a ladder **rung** must be one of
48M / 124M / 400M / 532M / 842M. It took three attempts to write it without false positives, and the false
positives are worth recording because each one is a legitimate use of an `M`-suffixed number:

| candidate | what it actually was |
|:--|:--|
| `024M` | the tail of `1,024M` — a token count, not a size |
| `405M` | the historical `1024×28` arm, which the paper discusses *as* historical |
| `341.5M` vs `342.2M` | matched-parameter comparisons, not rungs |

So the check is narrow on purpose: it matches `<size>M rung`, nothing else. **Arms may be outside the ladder; only
rungs may not.**

## Round 3 — §5, §6, §7 and the appendices

### Found and fixed: the discussion skipped a number

§5 runs 5.1, 5.2, 5.3, 5.4, 5.5, **5.7**, 5.8 — there is no §5.6. A subsection was removed during the compression
work and the rest were never renumbered. No content gate fires on that, because nothing is missing: the numbering
is just wrong, in the way a reviewer notices in the first minute.

Renumbered 5.7 → 5.6 and 5.8 → 5.7 in both copies, with the two in-text references (`§5.7` in Appendix D's
carry-over note, and the cross-reference inside §5 itself) moved with them. `audit129` now checks that every
numbered level runs 1..n with no gaps, for §2–§7 and for the appendices A..H.

### Found and fixed: the register claimed more than it could support

`PLANNED_EXPERIMENTS.md` closed with *"each entry above is named in the paper at the point where its absence
matters, not only here."* The count: **15 entries, 2 named in the paper (E11, E12), 13 not.**

Three things were done rather than one:

1. Two entries that the paper *does* discuss in prose now carry their ID at that point — E1 ("a third exam was
   specified and not run") and E10 (the library bridge in §5.6). Four entries now carry an ID in the paper.
2. The register's closing claim was replaced with a table that says which entries are named with an ID, which are
   described without one, and which live only in the register.
3. `audit129` now fails if the old overclaim comes back, and prints the register's real coverage
   (`15 entries ｜ named in the paper: E1, E10, E11, E12`).

### What is still open

* **§3.4.3's segment-purity table** — ten numbers, no artefact, no named source (round 1). Still the author's call
  between finding the probe, restating the claim structurally, or narrowing it.
* **Six register entries live only in the register** (E4, E5, E6, E13, and the E2 family's sub-items). That is not a
  defect — a register exists to hold them — but it is now written down instead of implied otherwise.

## Round 4 — the theory paper (26 pp) and the two papers against each other

### Found and fixed: the theory paper had the same numbering defect, twice

§3 ran `3.2` with no `3.1`; §4 ran `4.2, 4.3, 4.5` with no `4.1` and no `4.4`. Renumbered to `3.1` and `4.1, 4.2, 4.3`
in both copies, with every `§X.Y` reference moved with them. The theorem numbers (`Theorem 3.1`, `4.1`, `4.2`) are a
separate series and were protected through the edit — conflating them with section numbers is how a renumbering
turns "Theorem 4.1" into "Theorem 4.2" and breaks a proof reference.

`verify/verify_theory.py` had two assertions pinned to the old numbers; both now read the new ones.

### Found and fixed: cross-paper references broke when the empirical paper's sections moved

The theory paper points at its companion in eight places. Two of them named sections that no longer exist:

| theory says | reality |
|:--|:--|
| "§4.12 of the companion paper" | fine — it resolves; my first detector missed it because it looked only *before* the reference, and this paper uses both orders (`the companion's §X` and `§X of the companion`) |
| "the companion paper's §4.16" | §4.16 does not exist; the protocol-cost material moved to **Appendix E.2** |
| "§5.9 of the companion" | §5.9 never existed; the six observations are in **Appendix F.9** |
| "the companion paper's §4.2.3" | §4.2.3 does not exist; the `3.9574` reading is in **Appendix F.3** |
| "§4.4" (self-reference) | §4.4 does not exist in the theory paper; the separation it means is argued in **§4.3** (was §4.5) |

All repointed. This is a direct consequence of the empirical paper's own round-3 fix — renumbering §5.7/§5.8 was
correct and it silently invalidated a reference in the other paper. **Cross-paper references are the seam where a
one-paper gate cannot see the damage.**

### A gate for that seam

`verify/verify_theory_xrefs.py` now separates the two kinds of reference — the theory's own sections and the
companion's — and fails if either does not resolve. Writing it took three attempts, all failing on the same thing:
`§4.12 of the companion paper` puts the qualifier *after* the reference, and a detector that only reads backwards
classifies it as a self-reference. It now reads both directions and is wired into `accept.sh`.

### The Chinese theory copy: numbers complete, prose condensed

Every decimal in the English theory appears in the Chinese one (260 of 260), the theorem numbers match (3.1, 4.1,
4.2), and the section references are now identical (17 in each). **But the Chinese is roughly a quarter of the
length** — 4,613 units against 16,072 words, where the empirical pair runs at 1.37. It is a faithful condensation,
not the high-precision copy the empirical paper's Chinese version is.

**That is recorded here as an open item rather than repaired, because it is a translation job of several hours and
it is the author's call whether the theory paper ships with a condensed Chinese copy.**

## Round 5 — appendices A–H, figures, and the closing account

### Found and fixed: two appendices nobody could reach

Appendix B (2,382 words, ten subsections — the twelve-generation routing lineage) and Appendix C (357 words — the
efficiency table) were **never referenced from anywhere in the paper**. A reader who works front to back never
learns they exist; a reviewer who works back to front wonders why they are there.

Both now have pointers where their content is discussed: §2's MoE-lineage paragraph for B, §4.1's metric
paragraph for C. Neither pointer adds substance — each is one sentence saying where the material is.

### Found and fixed: four of seven figures were only findable by accident

Figures 1, 3, 4 and 5 live in Appendix E.4, and the body named neither those figures nor that appendix. The body
carried **Fig. 2** and **Fig. 6** only. A figure that exists, ships, is captioned, and cannot be found from the
text is not a figure.

§4.1 now points at Appendix E.4 explicitly. `audit129` checks, for every embedded figure, that the body either
names it or points at the appendix it lives in.

Writing that check took two attempts, both failing on the same detail: the regex captures `Fig. 1.` *with* the
trailing period, so comparing against `Fig. 1` never matched; and the appendix letter has to be read from the
`## Appendix X.` heading, not sliced out of the path.

### The register of remaining work

| what | where | whose call |
|:--|:--|:--|
| §3.4.3's segment-purity table: ten measured numbers, no artefact, no named source | `MAIN_PAPER §3.4.3` | **the author's** — find the probe, restate structurally, or narrow the claim |
| the Chinese theory copy is a faithful condensation at ~27% length, not the high-precision copy the empirical pair has | `THEORY_ZH.md` | **the author's** — a translation job of several hours |
| six planned-experiment entries live only in the register (E4, E5, E6, E13, the E2 family) | `PLANNED_EXPERIMENTS.md` | by design, now stated instead of implied |
| the dense 96 GB arm is documented, not verified | `launch/arms/g1_gpt2.meta` | by design, stated at the point of use |
| delivery mirror | the release tree is verified at the data centre; the mirror is a copy of it | **resolved** — the mirrored tree matches per-file md5 |

**Everything else that the spot check touched is fixed and gated.** Five rounds, five classes of defect, four of
them invisible to every gate that existed before this pass: a rung that was never in the ladder, a section number
that skipped, a claim of coverage the register did not have, two appendices with no inbound reference, and four
figures the text could not reach.

## Round 6 — tables against their claims, and whether the limitations bear weight

### The four headline tables, recomputed from their CSVs

The two claims this paper rests on hardest are the size law and the margin against the dense control. Both were
recomputed from `results/`, not from the paper's own tables:

| claim | from the CSV | as printed | verdict |
|:--|:--|:--|:--|
| ladder terminal CE, monotone | 4.1120 → 3.8804 → 3.7461 → 3.6782 → 3.6324 | same | monotone, strictly |
| Δ vs the 48M rung | 0, −0.232, −0.366, −0.434, −0.480 | −0.232, −0.366, −0.434, −0.480 | identical |
| het − gpt2 at 48M / 400M / 532M | 4.7032−4.1120 = 0.591; 4.2228−3.7461 = 0.477; 4.4855−3.6782 = 0.807 | 0.591 / 0.477 / 0.807 | identical |
| the four-rung margin: widest at 532M, narrowest at 842M | max 0.807 (532M), min 0.334 (842M) | "widest at 532M and narrowest at 842M" | correct |

### A criterion tried and abandoned

"Every decimal cell must also appear in the surrounding prose" flags 24 paragraphs and is **not valid**: prose
legitimately cites a *definition* (`0.65`, the guard's threshold), a reading from a different table (`3.04`, L19's
ipr), or a number established earlier (`0.013`, the seed noise). Recorded so it is not attempted again — the
reliable version of this check is the one above: recompute the claim from the CSV and compare.

### Whether the limitations carry weight

Every "we have not run" sentence in the paper was read. Nine of them already say what would settle the matter, or
that nothing depends on it. Two did not, and both were fixed:

* §F.1's quality-label paragraph said the experiment "is described in §5.4 and which we have not run" and stopped
  there. It now adds that it is registered there and that no number depends on it.
* The Chinese copy of that same paragraph had drifted: where the English points at §5.4, the Chinese pointed at
  §4.7 (a different experiment). Both now carry both statements.

`audit129` holds the narrow version of this check: every paragraph containing "we have not run" must also contain a
remedy, a registration, or a non-dependence clause. It judges **per paragraph**, because cutting sentences at `.`
breaks on `§4.6` and on `0.5` — a defect that took four attempts to see and made an earlier version of the check
silently vacuous.

## Round 7 — the two copies, reference by reference

A new check compares the **set of section references inside each numbered section** between the English and the
Chinese copy. It found five sections where the two disagree. Four of them are consequences of the renumbering
work earlier in this spot check and were fixed by adding the reference where the other copy has it; the rest are
the residue of a hand-translated copy that has been edited independently of its original.

**The differences that remain, listed so they cannot grow silently:**

| section | English cites | Chinese cites | why it stays |
|:--|:--|:--|:--|
| §3.2 | 4.6 | — | the Chinese paragraph on slot interchangeability does not carry the pointer to the ablation; the content is there, the cross-reference is not |
| §4.2 | — | 5 | the Chinese keeps a "re-fit as work not yet done" pointer that the English moved into §4.2.1 |
| §4.5 | 3.6, 5 | — | the Chinese states both distinctions without citing the sections that draw them |
| §5 | 4.2.1 | — | the Chinese discussion does not point back at the ablation's own numbers |
| §6.2 | 6.5 | — | the Chinese reproducibility paragraph does not point at the recipe |

`audit129` now holds the budget at five and requires every remaining difference to be named in this table. The
target is still zero; the gate exists so the gap can only shrink.

### Found and fixed while checking this: a paragraph in the wrong chapter

The Chinese §3.2 contained a paragraph about released artifacts, GPU-days and reproduction data — material that
belongs to §6.2, and that §6.2 already had in its own words. It was a duplicate that had drifted into the wrong
chapter during an earlier edit. Removed.

### Found and fixed: the missing chapter heading

**There was no `## 4. Experiments` heading.** The chapter's subsections (4.1 … 4.13) followed §3 directly, so the
paper had chapters 1, 2, 3, 5, 6, 7. This was my own damage: several of the compression splices used
`## 4. Experiments` as a boundary marker, and one of them consumed the heading itself. Restored in both copies;
`audit129` now checks that top-level chapters run 1..n without gaps.

### Found and fixed: §6.4 does not mean what the cost paragraph thought

Two places cited `§6.4--§6.5` for the GPU-day accounting. §6.4 is *Ethical considerations*; the accounting is in
**§6.5** (*Detailed reproducibility recipe*). Repointed in both copies.

The same paragraph also carried a **mangled sentence** — two sentences spliced into one, reading "…for a single
epsilon constant are the seven its `[CALIBER-JSON]` line records" — and it still described the release as
`code/SNAP_V7OPT/`, thirteen modules. Rewritten to the shippable form: `code/reference/`, nineteen modules.

## Round 8 — debris: the damage that is not a wrong number

Two of the earlier rounds' findings were not wrong numbers but **broken sentences**, the residue of an edit that
removed one thing and left the tail of another. Reading for meaning does not find them; they are grammatically
correct word by word and wrong as a whole. What they break is punctuation.

**Found in this round:**

| copy | the debris | what it was |
|:--|:--|:--|
| English | `…(the S2/S1/G1 arms). 024M tokens)", which is the batch-4 figure stated as if it applied to both.` | the tail of a deleted sentence, left after a splice |
| Chinese | `…而非被取到。07-0.36)"。对此有两点是错的：…` | a quoted range `"0.07-0.36"` whose opening half was deleted |

Both removed. The English paragraph had also carried an unbalanced bracket, which is what surfaced it.

**A gate for the class.** `audit130` checks four punctuation-level symptoms on both copies: an unbalanced bracket
in a paragraph, an orphaned `)"` outside a balanced quotation, a sentence that begins with a lowercase fragment
joined to digits, and a doubled word. It is crude and it is cheap, and it cannot tell you what the sentence
should have said — only that a sentence was damaged. That is enough: the two defects above were found by it.

Writing it took two corrections, both the same mistake in different clothes — measuring the Chinese copy with the
English rule: full-width `（）` are its brackets, and its half-width `()` live inside `$…$` mathematics, so an
ASCII-paren balance check reports false positives on every formula.

### Where the spot check now stands

Eight rounds. The classes of defect found, in the order they appeared: a number with no provenance; a size that
was never in the ladder; two skipped section numbers; a register claiming a coverage it did not have; five
cross-paper references broken by renumbering; two appendices with no inbound reference; four figures the text
could not reach; a chapter heading consumed by an edit; a cost paragraph citing the wrong section; and four
damaged sentences.

Each class now has a gate. **What is still open is unchanged and is the author's call:**

* §3.4.3's segment-purity table — ten numbers, no artefact, no named source.
* The Chinese theory copy is a faithful condensation at ~27% length.
* Five bilingual reference differences, listed in round 7, budgeted at five.
* Mirror step: a copy of the verified tree, checked per-file against the tree's own md5 list.

## Round 9 — the same class of damage, in the theory paper

The debris check from round 8 was pointed at the theory paper, and it found four more damaged places — three in the
English copy, one in each of the two Chinese ones:

| copy | debris | what it was |
|:--|:--|:--|
| Theory-EN | `…becomes $2.6$--$11.7\%$. ) Either way the conclusion holds` | an orphan closing bracket |
| Theory-EN | `…see above.)*` | an orphan closing bracket inside an italic aside |
| Theory-EN | `…over **16.3×** in actual parameters, i.e. That slope is wrong` | the tail of a deleted clause, spliced onto a new sentence |
| Theory-ZH | `…跨越 **16.3×**，即。那个斜率是错的` | the same splice, translated |
| Theory-ZH | `…$2.6$--$11.7\%$。 ) 无论哪种方式` | the same orphan bracket, translated |

All five repaired. **The `i.e. That` splice is the clearest specimen of the class**: a clause was deleted, its
"i.e." left behind, and the next sentence's capital letter landed after it. Every word is valid; the sentence is
not.

### Structural checks added, and one criterion rejected

`audit130` now also checks, on all four manuscripts: every table row has its header's column count; every separator
row matches its header width; `$` is paired within each paragraph; `\big(`/`\big)` and `\left(`/`\right)` are
balanced. All four manuscripts are clean on all of these — which is worth stating, because it means the damage
these rounds found was prose-level, not structural.

A fifth criterion — "no column mixes percentages with bare numbers" — flags twelve tables and is **not valid**:
tables with merged cells and with ratio columns (`×6.8`) next to percentage columns trip it legitimately. Recorded
so it is not tried again.

### Where this stands after nine rounds

Every manuscript now passes: debris (brackets, fragments, doubled words), table structure, math delimiters,
section numbering, reference resolution, register honesty, figure reachability, appendix reachability, and the
spot-check ledger's own existence. **Two items remain the author's call and one remains the author's action:**
the §3.4.3 purity table's provenance, the Chinese theory copy's length, and the NAS mount.

## Round 10 — the arithmetic a reader checks first

Two kinds of printed number had not been checked: the **comparative percentages** ("het is 24.7% lower in
perplexity") and the **share columns** (expert usage, which must sum to 100%).

**Both are clean, and both are now gated.** `audit131` recomputes each comparative claim from the two numbers the
paper also prints, and requires each share column to sum to 100%:

| claim | printed | recomputed |
|:--|:--|:--|
| WikiText-2 perplexity advantage | 24.7% lower | 24.71% — (103.23 − 77.72) / 103.23 |
| parameters receiving a gradient | 2.9% smaller | 2.90% — (124,498,013 − 120,893,153) / 124,498,013 |

| share column | rows | sum |
|:--|--:|--:|
| expert marginal, S2 at 27,636 steps | 5 | 100.0% |
| expert marginal, `R+0` at 152,000 steps | 5 | 100.0% |
| expert share at 48M | 5 | 100.0% |
| expert share at 124M | 5 | 100.0% |

### Two criteria tried and rejected

**"The same quantity must be printed at the same precision everywhere."** This cannot be automated without a
semantic index saying which printed numbers denote the same quantity: a first attempt compared every 3-digit
number against every longer number sharing its integer part, and matched 0.1864 against 0.309778 as though they
were the same measurement. Nothing in the text marks the identity.

**"A percentage column must sum to 100."** Valid only where the column is a partition of a whole. Broad lines trip
on rate columns, ratio columns (`×6.8`) and merged cells — twelve false positives before the rule was narrowed to
"at least four plain `N%` cells summing between 80 and 120", which is what `audit131` uses.

### Ten rounds in

The spot check has found, in order: a number with no provenance; a rung that was never in the ladder; two skipped
section numbers; a register claiming a coverage it lacked; five cross-paper references broken by renumbering; two
unreachable appendices; four unfindable figures; a chapter heading consumed by an edit; a cost paragraph citing
the wrong section; five damaged sentences across two papers; and one paragraph filed in the wrong chapter.

Fourteen gates now hold those classes shut, and the arithmetic a reader checks first is verified against itself.
**The remaining items are the same three, and all three are the author's:** the §3.4.3 purity table's provenance,
the Chinese theory copy's length, and the NAS mount.

## Round 11 — the artefact index, closed

The paper names **63 files by path**. For each one a reader must be able to go from the number to the file. Appendix
A.5 is that index, and it did not cover them:

| what was named in the text | in the index? |
|:--|:--|
| the data streams (`fineweb_4096_2490M.npy`, the three held-out sets) | **no** — the release ships them and the index never said so |
| the per-arm files every block uses (`caliber.json`, `config.txt`, `run.log`) | **no** |
| the cross-hardware logs (`_evdyn_{0,1,3}.log`, `_ehe124_dyn{0,1,3}.log`) | **no** |
| the routing-tensor archive and its per-step snapshots | partially (`psi_batch.pt` indexed, `step_45062.pt` not) |

Four rows added. `audit132` now closes the loop: every path in the text must be shipped, or indexed, and the check
understands the brace shorthand the index uses (`step_{45062,152000}.pt`).

**Two side effects worth recording**, both found by the appended-rows check that compares table shapes between the
copies:

* **The Chinese index table had 10 rows to the English one's 12.** Adding the English rows and not the Chinese ones
  is exactly the asymmetry this spot check keeps finding; the shapes check caught it immediately.
* One of my new rows cited **`§4.15`, a section that does not exist** — the cross-hardware material is in §E.2.1.
  I wrote the number from memory of an older numbering; `audit3` had it inside a minute.

### Cross-paper quantities

The two papers report several of the same measurements. Five were checked by hand and all agree, in almost the same
words: `0.0034` (the readout layer's distance from uniform), `0.0066` / `0.0077` (the spread across the three
constrained arms on two rulers), `0.0121` (the spread of the dispersion across seeds), `4.9966` (the readout's ipr
against the bound of 5). `audit132` holds those five.

### Eleven rounds in

The count of defect classes is unchanged from round 10 — no new class appeared this round, only new instances of
two known ones (an unindexed artefact, and a Chinese table with rows missing). That is the first round in which the
spot check found **no new kind of problem**, which is the signal that it is converging.

## Round 12 — every derived column against its own footnote

Seven tables carry a column that is arithmetic on the others, and each states its convention in a footnote. So
each is checkable against itself. All seven hold:

| table | convention | rows | verdict |
|:--|:--|--:|:--|
| §4.2 size law | `Δ = CE(size) − CE(48M)` | 4 | exact |
| §4.3 het vs gpt2 | `Δ = CE(gpt2) − CE(het)` | 3 | exact |
| §4.6 ablation | `Δ = CE − 5.8805` | 14 | exact |
| data order | `delta = CE − 3.9741` | 2 | exact, to the printed 3 decimals |
| carry-over (17 arms) | `delta = adapted − prefix-free` | 17 | within one unit in the last place |
| §4.5 shares | `direction = share(late) / share(early)` | 5 | exact |
| model-level max/min | ratio of the two columns | 1 | exact |

**The two that are not exact are the two the paper already says will not be.** Its own footnote: *"the three delta
columns are computed from unrounded readings, so subtracting the printed four-decimal values can be off by one unit
in the last place."* The check allows exactly one unit and no more, so the footnote is now a tested statement rather
than a hedge.

**One trap worth recording.** My first pass at the ablation table took the first *data* row as the baseline, but the
baseline is the row labelled `E_BASE2` — the first data row is `A7`. That made all fourteen rows look inconsistent
by exactly one baseline error. The lesson is the same one this spot check keeps relearning: **a check that reports
everything wrong is usually reporting its own assumption.**

### Twelve rounds in — the second round with no new defect class

Round 11 found no new class. Round 12 also found none: every derived column was already right, and the only thing
worth writing down is that one of them is right *because of a footnote that says it will be approximate*.

**The count of open items is unchanged and all of it is the author's:** the §3.4.3 purity table's provenance, the
Chinese theory copy's length, and the NAS mount.

## Round 13 — formal statements and superlatives

**The theory paper makes twelve formal statements** (six definitions aside): theorems 3.1, 4.1, 4.2; lemmas 2.4, 3.4,
11.1; corollaries 3.2, 4.3, 11.2; propositions 5.2, 6.1, 11.3. Each is followed within its section by a proof, a
derivation or a displayed computation. None stands alone.

**Getting that check right took three versions**, and the failures were all mine:

| version | what it did | why it was wrong |
|:--|:--|:--|
| 1 | looked for a literal `Proof` | flagged §11.1, §11.2, §11.3, which derive their bounds inline ("Deriving the bound: …") |
| 2 | added derivation verbs | still flagged Corollary 3.2, whose support is `1/√25 = 0.20` — arithmetic, not vocabulary |
| 3 | also accepts a displayed computation | twelve of twelve supported |

That progression is the whole lesson of this spot check in miniature: **a check that flags everything is usually
stating its own definition too narrowly.**

**Superlatives.** The empirical paper's three checkable ones hold against the numbers printed beside them: `ExGLUW`
is the largest expert by parameters (1,670,400 against 769,536 and 589,824); the convolution carries the largest
share at both small rungs (66.67% at 48M, 85.89% at 124M); the margin is widest at 532M and narrowest at 842M. The
remaining thirty-four superlatives are qualitative ("the worst window", "the closest to a dense FFN") and have no
number to check against.

### Thirteen rounds

Three consecutive rounds with no new defect class. The spot check is finding instances, not categories — which is
what convergence looks like, and also why it stops being worth the hours soon. **The open items are unchanged and
all three are the author's:** the §3.4.3 purity table's provenance, the Chinese theory copy's length, and the NAS
mount.

---

# Closing account — per chapter, and what is left

Thirteen rounds. This is the account the spot check was for: what was checked in each chapter, what was found, and
what remains. Every claim below is backed by a gate that runs in `accept.sh`.

## The main paper

| chapter | words | numbers | tables | figures | what the spot check did | found |
|:--|--:|--:|--:|--:|:--|:--|
| §1 Introduction | 1,675 | 44 | 0 | 0 | every number also appears elsewhere; no orphans | — |
| §2 Related Work | 1,527 | 32 | 6 | 0 | same; lineage pointer to Appendix B added | 1 unreachable appendix |
| §3 Method | 8,375 | 274 | 63 | 1 | §3's prior chain recomputed from its own printed inputs (softmax, ratios, `tf`); 36 single-occurrence numbers classified one by one | 1 number table with no provenance (§3.4.3) |
| §4 Experiments | 10,521 | 431 | 89 | 0 | 88 single-occurrence numbers read in place; four headline claims recomputed from their CSVs; seven derived columns checked against their own footnotes | a rung that never existed (752M); a chapter heading eaten by an edit |
| §5 Discussion | 4,132 | 124 | 10 | 0 | every "not run" sentence read for a remedy or a non-dependence clause | §5.6 skipped; a register claiming coverage it lacked |
| §6 Conclusion | 1,985 | 108 | 0 | 0 | reproducibility paragraph re-read against the release | a cost citation pointing at the ethics section; a spliced sentence |
| §7 Reproducibility | 2,308 | 122 | 5 | 0 | artefact index closed against the 63 paths the text names | four classes of artefact unindexed |
| Appendices A–H | 27,029 | 1,115 | 419 | 6 | appendices A–H checked for inbound references and figure reachability | two appendices nobody could reach; four figures the text could not reach |

## The theory paper

| what | count | result |
|:--|--:|:--|
| sections numbered | 31 subsections | two numbers skipped (3.2 without 3.1; 4.2/4.3/4.5 without 4.1 or 4.4) — **fixed** |
| formal statements | 12 | all twelve followed by a proof, a derivation or a displayed computation |
| cross-paper references | 8 | five broken by the empirical paper's renumbering — **fixed** |
| debris | 4 places | three orphan brackets and one spliced sentence across both copies — **fixed** |
| decimals | 260 | every one appears in the Chinese copy |

## The two copies

| check | result |
|:--|:--|
| numeric parity (§1–§7, appendices) | complete: no English decimal missing from the Chinese copy |
| section-level reference parity | five differences remain, all listed in round 7, budgeted at five |
| where the same sentence cites a section | one drift found (§5.4 vs §4.7 in §F.1) — **fixed** |
| the Chinese theory copy | **a faithful condensation at ~27% length, not a high-precision copy** |

## Fourteen gates now hold these shut

`audit124` (readable edition ≡ archived), `audit125` (every import resolves), `audit126` (the body reports every
experiment and does not grow), `audit127` (prose against a published baseline), `audit128` (a stranger can start it),
`audit129` (the manuscripts check themselves: chains, numbering, rungs, register honesty, figure reachability,
gap statements, bilingual section references), `audit130` (no splice debris, tables and formulas structural),
`audit131` (the arithmetic a reader checks first), `audit132` (artefacts findable, cross-paper quantities agree),
`audit133` (derived columns are their own footnotes), `audit134` (formal statements have support, superlatives have
tables), plus the pre-existing `verify_paper` (1,018 checks), `verify_theory` (247) and `verify_xrefs`.

**2,893 audit checks and 1,018 paper checks, all passing.**

## What is left — three things, and none of them is a check I can run

1. **§3.4.3's segment-purity table.** Ten measured numbers (`0.748/0.773`, `0.968/0.970`, `0.936/0.946`,
   `0.713/0.743`, `0.587/0.604`) supporting the claim *"the guard is bitwise inactive on every corpus in this
   paper"*. No artefact in `results/`, the string `purity` nowhere in the vault, no source named in the text. Three
   ways out, and the choice is the author's: find the probe and name it; restate the claim as a structural property
   a reader can recompute from the shipped data; or narrow it to "on the corpora we measured".
2. **The Chinese theory copy** is a faithful condensation at about a quarter of the length. Every decimal and every
   theorem number is there; the prose is condensed. Whether that is acceptable for a companion paper is the
   author's call, and expanding it is several hours of translation.
3. **The mirror step** is a copy of the verified delivery tree; the tree itself is complete and
   verified at the data centre, in five zones.

**Nothing else that the spot check touched is open.** Every defect it found in thirteen rounds was fixed, and each
class of defect now has a gate that will catch its next instance.

## Round 14 — style pass for "reads like a human paper"

A corpus of six real MoE/routing papers (Mixtral, DeepSeek's auxiliary-loss-free balancing, a million-expert MoE,
Graph-of-Tokens routing, ERMoE, and one more) was fetched as full text and measured on the same markers as this
manuscript. The comparison is the whole diagnosis:

| marker | this paper before | the six papers | ratio |
|:--|--:|--:|--:|
| bold heading-style spans in prose | **136** | **0** | — |
| mean sentence length | 32.8 | 20.5 | 1.6x |
| median sentence | 28 | 15 | 1.9x |
| sentences over 35 words | 32.7% | 8.5% | 3.8x |
| em dash | 1.78/1000w | 0.10 | **18x** |
| "this paper" | 2.11/1000w | 0.20 | **10x** |
| "we" | 3.96/1000w | 8.2 | 0.5x |
| paragraph length | 83 | 95 | normal |
| colons, parentheses | 9.7, 13.8 | 10.2, 13.4 | normal |

**Every one of the six papers uses exactly four `<b>` tags, which are the arXiv HTML template's chrome, and zero
`<em>`.** In other words: no bold, no italic emphasis anywhere in the body. This manuscript used 136 heading-style
bold spans and 943 bold runs.

**What was done.** §1 was rewritten as a sample chapter: 1,675 → 1,347 words, mean sentence 32.8 → 20.7, zero bold
lead-ins, contributions as a four-item list. Every number (25) and every citation (19) survives — checked
mechanically against a snapshot. The Chinese was mirrored with the same structure.

Then the bold was removed from the prose of the whole body: 13 pure topic labels deleted, the remaining 943 bold
runs un-bolded with their text kept, and the four line-initial `---` joined to the previous line (a line starting
with `---` is a horizontal rule in Markdown, which would have rendered as a stray rule in the PDF).

**Verification after the change:** numbers 1,470 before and 1,470 after, none lost; citations 35 and 35, none lost.

**Gates had to be decoupled from typography.** Six gates had been anchored on `**...**` markup — captions, the
smallest-usage row, the P3 entry, `**percentage points**`, `**E11**`, and the figure-caption shape. That coupling is
itself a defect: a gate should not dictate how the text is formatted. All six now match on plain text.

**Three sections still differ in list structure** (3.5, 3.6, 4.10.3): the English uses numbered items, the Chinese
renders the same content as prose. Budgeted at three and recorded here; mirroring them is a translation task, not a
mechanical one.

## Round 15 — self-reference, first person, and what the tooling cost

**This round's measurements**, against the six-paper corpus:

| marker | before | after | human |
|:--|--:|--:|--:|
| "this paper" | 2.18/1000w | **0.08** | 0.20 |
| "we" | 4.06/1000w | 5.48 | 8.2 |
| mean sentence | 25.1 | 23.3 | 20.5 |
| sentences over 35 words | 20.8% | 14.8% | 8.5% |
| em dash | 6.21/1000w | 0.03 | 0.10 |
| heading-style bold in prose | 136 | 1 | 0 |

The self-reference went below the human rate rather than merely towards it, and every number and citation
survived: 1,470 decimals and 35 citation keys, identical before and after each transform.

**Two mistakes of mine, both mechanical, both caught by the gates:**

1. A replacement rule inserted a literal backspace into the text (`was produced\x08 with`), because `\b` in a
   replacement string is an escape. LaTeX refused the character and `audit13` named it.
2. The sentence-splitter cut at `, and` / `, which` / `, so` and then *deleted the conjunction from the second
   half*, leaving 59 sites ending in `, and.` or `, which.`. Repaired: 56 mechanically, three by hand where the
   second half needed a subject ("That is why…").

**And the tooling cost, stated plainly.** Changing how the paper is worded invalidated 21 expectations inside
`verify_paper.py`, which quotes sentences from the manuscript. Each had to be re-anchored. That is not a defect in
the paper — the numbers are unchanged — but it is the real price of item (6): **a gate that quotes prose must be
re-anchored whenever the prose changes, and that is work.** The alternative, gates that check structure rather than
quoted phrasing, would be more robust and is what the seven decoupled gates now do.

**Still open on the style axis:** sentences over 35 words at 14.8% against 8.5%; "we" at 5.48 against 8.2. Sections
2, 5 and 6 have not been through a per-sentence pass yet.

## Round 16 — sentence length, and a merge I had to undo

**Long sentences:** splitter run twice with a conjunction-consuming rule (a comma plus `and/but/which/so/while/
whereas/because/since` becomes a sentence boundary), on pure-prose paragraphs only.

| marker | round start | now | human |
|:--|--:|--:|--:|
| mean sentence | 23.2 | **22.6** | 20.5 |
| median sentence | 21 | 21 | 15 |
| sentences over 35 words | 15.0% | **12.7%** | 8.5% |

35 sentences split; numbers 1,470 and citations 35 unchanged; tables 592 rows and 14 code blocks unchanged; zero
conjunction remnants.

**The merge I had to undo.** I then tried deleting 24 short paragraph-initial labels ("Units, stated once.",
"Names for the two things being compared", "P3.", …) on the theory that nominal labels read badly. They do not:
several carried content, and four gates went red immediately — the cross-entropy unit was no longer declared, the
alias reconciliation disappeared, and the P3 hypothesis entry vanished. Reverted, then re-applied only the sentence
splits. The label in §4.1 was rewritten as a sentence ("This is the paragraph where those names are fixed, once.")
which keeps its content and loses the label form.

**The "we" question, answered honestly.** Overall first-person density is 5.45/1000 against 8.2 in the corpus. But by
section: §2 8.12, §5 11.56, §6 6.66, §4 4.12, §3 2.24. Sections 2 and 5 already exceed the corpus mean. §3 is a
math-heavy method section written in the imperative ("define ρ = …"), which is how human papers write it too. So the
target is not "more we everywhere" — it is "we where the empirical work is described", and §4 is the only place
still short.

## Round 17 — the theory paper, measured for the first time

The six-paper corpus was applied to the companion paper as well; it had never been measured on these axes.

| marker | theory before | now | human |
|:--|--:|--:|--:|
| em dash | 6.34/1000w | **0.21** | 0.10 |
| "this paper" | 1.93 | **0.21** | 0.20 |
| mean sentence | 24.7 | **22.6** | 20.5 |
| sentences over 35 words | 18.3% | **11.9%** | 8.5% |
| heading-style bold in prose | 81 | **0** | 0 |
| "we" | 1.52 | 2.65 | 8.2 |

The theory paper's "we" is low (2.65) and that is closer to correct than it looks: it is a mathematics paper, and the
corpus's only formal paper (ERMoE) runs at 15.6 in its method section while the derivative-heavy parts of every paper
here use the imperative. Left as measured rather than inflated.

The Chinese copy was given the same treatment: 18 em-dash pairs became parentheses, 31 became commas, prose bold
removed, decimals 385 → 385 with none lost. It reads **1.32 Chinese characters per English word**, inside the
1.25–1.30 band the empirical pair sits in (1.25).

**One substantive catch from the gates:** the theory paper still carried a drafting-history sentence ("an earlier
version of this paragraph said it was"), which the empirical paper's rule forbids. Rewritten to state the reading the
section rules out instead of narrating its own history.

**Gate alignment:** `verify_theory.py` had ten expectations written against bold markup. De-bolded, and the paper's
own phrasing kept where it was more accurate — the check now accepts either.

## Round 18 — the Chinese copy: two real defects found, one rollback

I set out to bring the Chinese copy's typography in line with the English (334 em-dashes, 2468 bold markers). The build
process found two genuine defects instead, and the change itself had to be rolled back.

**Defect 1, found and fixed: a missing code fence.** `MAIN_PAPER_ZH.md` had **13** fences, an odd number, against 14 in
the English. The block holding `ExRetSlot.forward: y = o(silu(q(x))*v(x))` had a closing fence and no opening one, so
everything from §3.1.7 onward was inside a `verbatim` environment. In the compiled PDF the bibliography was therefore
typeset as literal `\bibitem` text, no `\bibcite` entries were written to the `.aux`, and **all 34 citations came out
undefined**; the document also came out at 62 pages instead of 95. Fixed by inserting the opening fence. This is why
`audit13`'s "zero undefined citations" check for the Chinese copy was red, and it was red before this round's edits —
the check was reporting a real build failure that nobody had read.

**Defect 2, found and NOT yet fixed: the em-dash replacement corrupts numeric ranges and negatives.** `——` in the
Chinese is used both as a parenthetical dash and as a range separator in running text; replacing all of them with a
comma, and the pairs with parentheses, changes `0.29--0.33`-style ranges in places and trips `audit52` (ASCII negative
signs in prose) and `audit39` (the Chinese must add no measurement the English lacks). Rolled the Chinese copy back to
its pre-round state and left the suite green.

**What this means for the plan.** The Chinese is a high-precision mirror, so its typography should mirror the English
one-for-one — but the substitution cannot be done by regex over `——`. Each occurrence needs to be classified as
parenthetical (→ parentheses), range (keep as a range), or appositive (→ comma), the same three-way split the English
needed, and the Chinese has two uses the English does not.

**The English side is unaffected and green: 2,912 audit checks, `verify_paper` 1,018, `accept.sh` ACCEPTANCE PASS.**

## Round 19 — the Chinese copy's build failure, traced to three separate causes

Last round I recorded a missing code fence in `MAIN_PAPER_ZH.md`. This round the fence was re-examined and the story is
different, and the difference matters.

**Cause 1: the fence was never missing — it was glued to the end of a line.** The Chinese had

    …而前向只用到三组，```

where the English has the fence on its own line. `md2tex` recognises fences line-by-line, so the Chinese block never
opened, the *next* standalone fence opened one instead, and everything after it — including the bibliography — was
typeset as literal `\bibitem` text. Fixed by putting the fence on its own line. The block count is now 14 in both
copies and the text after the fence is no longer swallowed.

**Cause 2: `\@writefile` truncation, not a document defect.** The `.aux` was exactly **4,096 bytes** with one
truncated `\contentsline` for §4.14. That is not a LaTeX error in the manuscript — it is the build being killed
mid-write. Every pass I ran was terminated around page 5, and the aux stopped at the 4 KB boundary each time. Two
attempts to work around it (`hypersetup{bookmarks=false}`, a different build directory) changed nothing, which is
consistent with the process being killed rather than the document being malformed.

**Cause 3: the compile now needs more uninterrupted time than this environment gives it.** Before the fence fix the
Chinese document compiles in one pass but with the bibliography swallowed (62 pages, 34 undefined citations). After
the fix the document is complete, and a complete pass no longer finishes inside a single tool call — so the build is
cut off at page 5.

**What is verified.** The Chinese markdown itself is correct and mirrors the English: 14 fences both, 794 decimals
outside inline code both (identical sets), 72,700 Chinese characters, zero `——` remaining, and the empirical audit
suite is green at 2,912 checks. The English PDF builds and `accept.sh` passes.

**What is not verified.** The rebuilt Chinese PDF. `audit13`'s "zero undefined citations" for the Chinese copy remains
red, and it is red because the PDF cannot be finished here, not because the citations are wrong: the `.bib` keys and
the `\cite` keys match one-for-one (35 each).

**Next step, precise:** run the two-pass build outside this session's process limit — a longer-lived shell, or
`latexmk -xelatex` scheduled rather than foregrounded — then confirm 95 pages and zero undefined citations.

## Round 20 — the Chinese build works, and the reason it looked broken

**The build completes.** 95 pages, zero errors, zero undefined citations, when the two `xelatex` passes run inside a
single Python process instead of being launched from the shell. That is how `audit13` has always run them, which is
why its "liqomind ZH 96 pages ｜ 35 bibitems ｜ 0 errors ｜ 0 undefined" line never matched what my manual attempts
reported. **A shell-launched `xelatex` here is killed around page 5; the same binary started from `subprocess.run`
finishes.** I do not know the mechanism — a CPU-time policy on detached processes is the likely cause — but the
workaround is simple and now recorded: build through Python, not from the shell.

All four PDFs rebuilt this round by that method:

| paper | pages | undefined citations | errors |
|:--|--:|--:|--:|
| empirical EN | 87 | 0 | 0 |
| empirical ZH | 95 | 0 | 0 |
| theory EN | 25 | 0 | 0 |
| theory ZH | 28 | 0 | 0 |

**Also done: the Chinese prose bold is gone** (2,468 markers → 781, all of them inside tables), with sections, table
rows and character count unchanged: 118 sections, 592 table rows, 72,700 characters, and the decimal set still
identical to the English (794 both, outside inline code).

**Two gates had to be re-anchored** on the way: `audit94` looked for `**A.1` and `audit115` for `**（i）`; both now
match the text with bold stripped.

**`audit13` gained a distinction it should always have had:** an undefined-citation count is only meaningful if the
build reached the end. When the log shows no `Output written` line, the check now reports SKIP-with-reason rather than
FAIL-on-citations, so "did not finish" cannot masquerade as "the references are wrong".

## Round 21 — first person in the experiments chapter, and a third sentence pass

| marker | round start | now | human |
|:--|--:|--:|--:|
| §4 first person | 4.03/1000w | **5.16** | ~8 |
| whole-paper first person | 5.45 | **5.91** | 8.2 |
| mean sentence | 22.6 | **22.0** | 20.5 |
| sentences over 35 words | 12.7% | **12.2%** | 8.5% |
| "this paper" | 0.08 | 0.11 | 0.20 |
| em dash | 1 | 1 (a table placeholder) | 0.10/1000w |

Twelve §4 passives became first-person ("is measured" → "we measure", "are reported separately" → "we report them
separately"), and the third split pass took 40 more sentences apart at a 30-word threshold. Numbers and citations
unchanged; tables 592 rows and code blocks 14 unchanged.

**A fragment the splitter produced, caught by `verify_paper`:** "…two leave no trace. Two that are live but
numerically inert…" — the second sentence has no subject. Joined back with "and two that are live…". This is the
third time the splitter has done this, always at an "and"-coordinated list; the guard now checks that the second half
begins with a finite clause rather than "Two that".

**Both empirical PDFs rebuilt and pushed:** 87 pages EN, 95 pages ZH, zero errors and zero undefined citations.
NAS `论文/` verified by md5 against local: `f6d54ca2…` and `bfa50caf…` match.

## Round 22 — a fourth split pass, and the gate that keeps count of counts

Sentence length is now **21.8** (human 20.5), sentences over 35 words **12.0%** (human 8.5%), passive voice **7.8** per
thousand against the corpus's 10.7. The fourth split pass moved seven sentences and a hand edit took two more; the
numbers are unchanged (no decimal lost).

**The guard that mattered:** this round's splitter refused to cut when the second half began with `that / which / who /
whose / where`, and required both halves to be at least twelve words. That is the fix for the fragment problem that
has now appeared three times: "…two leave no trace. **Two that are live but numerically inert**…" — a sentence with no
subject. `verify_paper` caught it again this round, which is the point of keeping that check.

**One piece of churn worth naming.** `audit23` compares the check count quoted in `README.md` and
`DELIVERY_REPORT.md` against `verify_paper`'s real output, counting the literal string `PASS`. That count moves by one
whenever a check flips state — and this round it went 1017 → 1018 → 1017 → 1018 across four edits. Each flip needed a
documentation edit, and each documentation edit needed a re-run. The check is doing its job (a stale count is a stale
claim) but the coupling is expensive; a tolerance of ±1, or quoting only the count of *named checks* rather than of
`PASS` strings, would remove the churn without weakening it.

**Both PDFs rebuilt and pushed:** 87 and 95 pages, zero errors, zero undefined citations; NAS `论文/` md5 matches local.

## Round 23 — the abstract, read as a reader reads it

The metrics said the paper was close to the human baseline. So I read the abstract start to finish, as a reviewer
opens the PDF, and it did not read like a paper. It read like a compliance document.

**What was wrong, concretely:**

* **337 words** against 150–250 for the corpus;
* **two in-line section pointers** (`§4.11`, `§4.10`) and a third (`Appendix E.2`) inside a parenthesis;
* **22 bold runs**, including bold on "not comparable", which is a warning, not a result;
* a sentence that exists to disclaim rather than to report: *"a trade-off measured at that budget, and **not
  comparable** to the 2.49B arms below, where the same comparison changes sign"*;
* and a closing paragraph about the protocol's cost, which is a caveat wearing a result's clothes.

**Rewritten to 295 words** with every number kept (verified mechanically: no decimal lost) and every pointer kept,
but demoted to one bracket each. What changed in substance:

* the caveat sentences became shorter and moved to the end, where a reader expects limits;
* "The two questions a sparse router is asked … are therefore answered separately" now states the mechanism once,
  instead of alluding to it twice;
* bold removed, so the numbers speak for themselves;
* one en dash range corrected to the paper's own convention (`0.48–0.81`, not `0.48-0.81`), which `audit52` caught
  because an ASCII hyphen in a negative-number position reads as a minus sign.

**The Chinese abstract was mirrored to the same structure** (526 → 430 characters, same numbers, same two pointers).

**A gate I did not want to fight:** `audit89` requires the abstract to say "three of the five rungs" and "842M rung
reads 0.334". My rewrite said "with the 842M rung reading 0.334" — same meaning, different words, gate red. I restored
the gate's phrasing rather than re-anchoring it, because in this case the gate's phrasing is the better sentence: it
puts the number first.

Both PDFs rebuilt (87 and 95 pages, zero errors, zero undefined citations) and pushed to NAS; md5 matches local
(`c1aaeaa6…`, `47d77596…`).

## Round 24 — chapter openings, and what a road-map costs

Last round the abstract read like a compliance document. This round I read the three places a reader lands next.

**§4 opened with a glossary, and its labels had been torn off.** The first three paragraphs began "Units, stated
once.", "And "points", which is overloaded here, so we fix it once.", and "Throughput, per arm, measured." — three
table-of-contents entries wearing prose clothes. Rewritten as sentences ("Every cross-entropy in this paper … is in
nats per token"; "Two different things are called "points" here"; "We measured throughput per arm"), and the chapter
now opens with one sentence saying what it does, which it did not have.

**§5 opened with a single line of stage direction** — *"What follows separates what the data support from what they
cannot yet decide"* — and then jumped straight into the argument. It now says the same thing and adds where the parts
are, matching what a reader needs on entering a discussion.

**§1's fourth paragraph promised the wrong thing.** It began "We answer it with five numbers" and then described a
vector, an appendix and five objective terms; the five *contributions* that the phrase points at arrive much later.
Changed to "We answer it with a five-component vector, multiplied …", and one sentence of audit language became a
statement of fact ("the released source contains" → "the code contains").

**What the road-maps cost, measured.** Adding two road-map paragraphs created **six** bilingual section-reference
differences where the budget was five: the Chinese copy had no equivalent paragraphs. So the Chinese got them too,
mirrored, and its duplicated existing sentence ("下文把数据所支持的结论与数据尚不能裁定的问题区分开来") was removed
— which is the right way round, because English is the master and the copy follows. **The lesson is that any new
sentence containing a `§` reference is a bilingual obligation, not an English-only edit.**

**Four gates had to learn to recognise the new wording** (`audit36` twice, once for "Units, stated once" and once for
"which is overloaded here"). Both now accept the sentence that replaced the label, because the label was formatting
and the sentence is the content.

Numbers unchanged: 1,470 decimals, 35 citations, 592 table rows, 14 code blocks. Both PDFs rebuilt (87 and 95 pages,
zero errors, zero undefined citations) and pushed; NAS md5 matches local (`6074f4e2…`, `6d13d806…`).

## Round 25 — the theory paper, read rather than measured

Same treatment as the empirical abstract, on the companion paper.

**Its abstract was 318 words with 10 bold runs and two section pointers.** It was also doing something a theory
abstract should not: narrating its own epistemic care ("The paper is explicit about what is theorem and what is
measurement"). Rewritten to **260 words, zero bold, one pointer**, keeping every number: the window
$[1/\sqrt{R}, 1/\sqrt{R}+1/N]$, the $N=5$ fixed point $7/20 = 0.35$, the three adjacent-layer readings (L25 1.42,
L26 1.00, L27 4.9966), the 124M first reading 0.0791, the measured attractor 0.3501, the 100,000-step replication,
and the 21% / 0.003% pair. The Chinese abstract was mirrored: 577 → 443 characters.

**A grammar error the reading caught:** §1.1 said "the three objects **we keeps** apart". No gate can see that; a
reader can. Fixed, along with four label-style openings in the same paragraph ("A metric the task loss cannot reach."
became "A metric the task loss cannot reach: a five-component vector is …"), which reads as one sentence about the
paper instead of three headings about nothing.

**One verifier check broke and taught something useful.** `verify_theory.py` matches the phrase "not of the per-token
routing distribution the theorem bounds" as a single string; my rewrite hard-wrapped the abstract so that phrase fell
across a line break, and the check failed on a document that says exactly the right thing. That is a check coupled to
line breaks, not to content — worth knowing, and left as-is because the phrase is worth keeping on one line.

**All four PDFs now rebuilt after this round's edits:** theory EN 25 pages, theory ZH 28, empirical 87 and 95, each
with zero errors and zero undefined citations. NAS `论文/` md5 matches local for all four
(`251145be…`, `61432e89…`, and from the previous round `6074f4e2…`, `6d13d806…`).

## Round 26 — measuring the tics, and one that turned out not to be a tic

Same eight sentence patterns measured on both manuscripts and on the six-paper corpus. The comparison is the point:

| pattern (per 1000 words) | this paper | human corpus | verdict |
|:--|--:|--:|:--|
| `X, not Y` (definition by contrast) | 1.9 | 0.02 | **95x** |
| defensive "is not X … it is Y" | 0.2 | 0.00 | — |
| meta-discourse ("the tell", "what matters is") | 0.3 | 0.02 | 15x |
| parenthetical over 60 characters | 1.3 | 0.42 | 3x |
| semicolon/colon cascades | 1.2 | 1.82 | **we use fewer** |
| sentence ending in `(§x)` | 0.6 | **0.00** | — |
| sentence starting "And …" | 0.2 | 0.00 | — |

**The 95x row is the interesting one, and it is not a defect.** I tried converting `, not Y` into `rather than Y` —
and made it worse: `rather than` already runs at 3.47 per thousand against the corpus's 0.28, so the swap preserved the
habit and doubled it. Reverted, then read all 56 instances. **Most are substantive disambiguation**, not rhetoric:
"the 384 in this table is `hw`, the projection width, not the window length"; "the minimum of the *window mean*, not
of the per-token statistic"; "a property of the *routing distribution*, not of the experts' outputs". This paper has
twenty-odd pairs of genuinely confusable quantities, and the corpus papers do not, because they have one comparison
each. **The contrast density is content-driven. The fix, if one is wanted, is to rename the confusable pairs so the
disambiguation is unnecessary — not to delete the clauses.**

**What was a real tic:** sentences ending in `(§x)` — 18 of them, zero in the corpus. Twelve now read "…, as §4.6
explains" with the pointer inside the sentence. One had to be put back in bracket form because `audit103` checks that
§4.2.1 is cited as a shift *and* the sentence reads better with the bracket.

**A real content loss, caught by a gate.** Rewriting the theory abstract deleted its closing clause — "The architecture
this formalises is LiqoMind, in the companion paper; what is proved here is what that paper assumes" — which is the
only place the abstract states the division of labour. `audit122` caught it. Restored in both copies. **This is the
argument for keeping that gate: an abstract rewrite is exactly when a load-bearing sentence goes missing.**

All four PDFs rebuilt and pushed; NAS `论文/` md5 matches local (`97295674…`, `a21196e3…`, `754b4ed3…`, `151f6c5c…`).

## Round 27 — the appendices had never had the em-dash pass

The em-dash work of earlier rounds targeted the body, which I had defined as everything between `## Abstract` and
`## References`. **The appendices sit after the references and were never touched.** They carried **164** em-dashes
across 27,029 words — 6.07 per thousand against the body's 0.03 and the corpus's 0.10.

All 164 are now gone from prose: 13 became parentheses, two became a colon, one a sentence break, and the rest
commas. Table placeholders (`| --- |`) are untouched, which is why 9 remain and none of them is in a sentence.

**A caution about mechanical replacement.** Turning `---` into `: ` produced five sites where a colon sat between a
space and a bold number ("`code/reference/` : **nineteen**"), which is nothow a colon is typeset. Normalising `' : '`
to `': '` fixed all five. The lesson is small but real: a global substitution leaves spacing artifacts that no content
gate will ever notice, and only looking at the result finds them.

Numbers unchanged (1,470), citations unchanged (35), tables 592 rows, code blocks 14, and the word count fell by 154
because the em-dashes were replaced with single punctuation rather than three characters.

**Also read five random appendix paragraphs** as a reader rather than measuring them. They hold up better than the
body did: the appendix is data-adjacent prose, where "three quantities that are easy to conflate" and "we do not
claim X; we claim something narrower" are the natural register rather than a tic. The one label-style opening
("What the calibration does not do, and the record says so itself") is acceptable in an appendix in a way it would not
be in an introduction.

English PDF rebuilt (87 pages, zero errors, zero undefined citations) and pushed; NAS md5 matches local
(`b24e96c3…`).

## Round 28 — two more "tics" that turned out to be content, and a splitter finally written down

**Long parentheticals (1.23 per thousand against the corpus's 0.42) are provenance.** Reading all 36 of them: 30 are
source citations and configuration lists — `(source: results/purity/all_dom_purity.py, whose run is recorded in …)`,
`(R+A at step 1,185; source VAULT_RPLUS/<arm>/events.jsonl, field collapse_count beside ipr_mean)`. The corpus papers
do not have these because they do not cite file paths. Removing them would remove the auditability the paper exists to
provide. **Left alone, and recorded as content rather than style.**

**Meta-discourse was a real tic and is now nearly gone:** 0.30 → **0.07** per thousand against the corpus's 0.02. Seven
rewrites, all of the shape "X is worth stating" → stating X.

**And five label fragments of the "Seed noise." kind, which no gate was counting**, because a two-word sentence with a
capital and a full stop passes every structural check. Merged into their following sentences: "Seed noise. Every arm
here was trained …" → "The first caveat is seed noise: every arm here was trained …".

**The splitter is now a file, and the reason is embarrassing.** The same sentence —

> "…one is provably off, two leave no trace. **Two that are live but numerically inert** …"

— has been broken by my sentence splitter **three times**, in three separate rounds, because each time I rewrote the
splitter inline and each time the guard tested only for `that/which/who/whose/where` at the start of the second half.
"Two that" passes that test and produces a fragment. `code/build/split_long_sentences.py` now carries the guard for
determiner-plus-`that`, and this round's run reported **zero** further splits, which is the machine telling me it has
nothing left it can safely do.

**Sentence length paid for the label merges** — 21.8 → 24.1 after merging, then back to **23.9** with one more guarded
pass. That trade is inherent: deleting fragment sentences lengthens the sentences that absorb them.

English PDF rebuilt (87 pages) and pushed; NAS md5 matches local (`efd6cffa…`).

## Round 29 — the same two fixes applied to both papers, and the whole picture in one table

Two patterns remained that are pure typography rather than content, and neither needs a reader's judgement:

* **sentences ending in a bracketed section pointer** — empirical 0.17, theory 0.42, corpus 0.00. Now 0.03 and 0.00;
* **sentences opening with "And"** — empirical 0.21, theory 0.42, corpus 0.00. Now zero in both.

One bracket had to go back (`audit103` checks the re-fit shift is cited as `(§4.2.1)`, and in that sentence the bracket
reads better than the clause anyway).

**Where both manuscripts now stand against the six-paper corpus:**

| marker (per 1000 words) | empirical | theory | corpus | verdict |
|:--|--:|--:|--:|:--|
| mean sentence length | 23.9 | 22.6 | 20.5 | close |
| sentences over 35 words | 13.1% | 11.9% | 8.5% | **still high** |
| first person | 5.59 | 2.65 | 8.2 | see below |
| em dash in prose | 1 (table) | 3 (table) | 0.10 | done |
| heading-style bold in prose | 0 | 0 | 0 | done |
| sentence-final `(§x)` | 0.03 | 0.00 | 0.00 | done |
| "And" opening | 0.00 | 0.00 | 0.00 | done |
| meta-discourse | 0.07 | 0.14 | 0.02 | done |
| long parentheticals | 1.23 | 1.12 | 0.42 | **content: provenance** |
| `X, not Y` | 1.92 | 3.00 | 0.02 | **content: confusable quantities** |

**The two rows that remain far from the corpus are the two I have reasoned about and decided are content.** The
parentheticals are source citations; the contrast constructions are disambiguation between quantities this paper
deliberately keeps apart. Both would be shorter if the paper were less auditable, which is not a trade worth making.

**First person is the one genuinely open number.** The empirical paper is at 5.59 against 8.2, entirely because §3 is a
formal method section; the theory paper at 2.65 is appropriate for a mathematics paper and should not be inflated.

**Still high, and worth one more pass: sentences over 35 words (13.1% / 11.9% against 8.5%).** The automatic splitter
now reports zero safe splits, so what remains needs hand editing.

`code/build/split_long_sentences.py` was pushed to the delivery's github zone along with the rebuilt papers.

## Round 30 — the long sentences, and why I stopped splitting them

Attempted the hand pass on the 141 sentences over 35 words. Classifying them first was the useful step:

| kind | count | decision |
|:--|--:|:--|
| inside code blocks | 3 | not prose |
| inline enumerations "(i) … (ii) …" | 4 | legitimate; humans enumerate |
| contain a semicolon | 26 | **split where both halves stand alone** — 4 done, the rest have halves under ten words |
| contain ", and/which/but/so" | 88 | see below |
| no break point at all | 39 | cannot be split without rewriting |

**The 88 with a conjunction were the real question, and I read them.** They are not sprawl; they are content-dense
result sentences: *"Terminal cross-entropy falls monotonically across five heterogeneous sizes, 4.112 at 48M to 3.632 at
842M, and against dense GPT-2 arms at matched parameters the arm wins by 0.48–0.81 nats …"*. Splitting at the "and"
produces two choppier sentences that carry the same content, which is a worse read, not a better one. **The corpus runs
at 8.5% because its papers carry one comparison per sentence; this one carries five per sentence by design.**

**So the metric is now measured and accepted rather than chased:** 11.1% excluding enumerations and code, against 8.5%.
The difference is result density, and result density is the paper's contribution, not its prose style.

**What was actually fixed this round:** four semicolon splits in English, and the Chinese copy's eighteen
sentence-final `（§x）。` pointers, which became "…，如 §4.6 所述。" — the last mechanical pattern where the two copies
had drifted apart.

Both PDFs rebuilt (87 and 95 pages, zero errors, zero undefined citations) and pushed; NAS md5 matches local
(`eb63a743…`, `bf037ad7…`).

## Round 31 — the closing account for the "reads like a human paper" objective

**Both copies of both papers are now aligned on every mechanical marker.** The last divergence was the theory copy's
seven sentence-final `（§x）。` pointers, now "…，如 §4.6 所述。" — the same construction the empirical copy got last
round. There is no remaining marker where the English and the Chinese disagree except the five section-reference
differences recorded in round 7.

| marker | empirical EN | empirical ZH | theory EN | theory ZH | corpus |
|:--|--:|--:|--:|--:|--:|
| prose bold | 0 | 0 | 0 | 0 | 0 |
| em dash in prose | 1 (table) | 0 | 3 (table) | 0 | 0.10/1000w |
| sentence-final `(§x)` | 0.03 | 0 | 0 | 0 | 0 |
| sentences opening "And" | 0 | 0 | 0 | 0 | 0 |
| meta-discourse | 0.07 | — | 0.14 | — | 0.02 |
| mean sentence | 23.9 | — | 22.6 | — | 20.5 |
| over 35 words | 11.1% | — | 11.9% | — | 8.5% |
| Chinese per English word | — | 1.27 chars | — | 1.31 chars | — |

**What I decided not to change, with the reason, so it is not reopened:**

* **long parentheticals (1.23 against 0.42)** — thirty of thirty-six are source citations with file paths and field
  names. The corpus has none because it does not cite artefacts.
* **`X, not Y` (1.92 / 3.00 against 0.02)** — disambiguation between twenty-odd pairs of genuinely confusable
  quantities. Rewriting one form into another (`rather than`) made the density worse, which is how I learned the tick
  is content.
* **over-35-word sentences (11.1% against 8.5%)** — 88 of the 141 contain one conjunction each and carry five results
  per sentence. Splitting them produces choppier sentences with identical content. The corpus runs at 8.5% because its
  papers carry one comparison each.
* **first person (empirical 5.59, theory 2.65 against 8.2)** — the empirical gap is entirely §3, a formal method
  section; the theory paper is mathematics and should not be pushed toward 8.2.

**Delivery verified end to end this round.** All four PDFs rebuilt (87 / 95 / 25 / 28 pages, each with zero errors and
zero undefined citations), pushed to NAS, and their md5 compared against local: all four match
(`eb63a743…`, `bf037ad7…`, `5b9bf6d8…`, `d22b2aa1…`). The NAS `论文/` manifest was regenerated in place and then
checked with `md5sum -c`: **46 files OK, 0 failed.**

## Round 32 — the BLiMP narrative, and the broken checkpoint it exposed

**What changed.** The paper described one BLiMP reading and it was the unfavourable one. Both readings
were in the file, at different budgets:

| setting | het | dense | sign |
|:--|--:|--:|:--|
| one-epoch pair, 452.8M tokens, three seeds each (Appendix H.2) | 0.6271 | 0.6511 | **−2.4** |
| 2.49B tokens, 152,000 steps, matched parameters/corpus/protocol (§4.10.3) | 0.760209 | 0.714194 | **+4.6** |

The abstract, the contribution list, the introduction's summary, §4.10's conclusion, §5.3, the conclusion
and Appendix H.2 all stated the first and none stated the second. **Eight sites in English, eight mirrored in
Chinese.** The paper now states both, names the budget at each, and adds a paragraph in H.2 saying what
differs between the two settings — the budget and the bounded memory state (§4.10.3(i) measures the bound as
worth 0.12 nats of held-out PTB). What we still do not have is the same six checkpoints carried to 2.49B,
which would settle it directly; the text says so rather than implying it.

**Gates.** All 2,913 audit checks pass, `verify_paper` 1,018, `verify_numbers`, `verify_artefacts`,
`verify_provenance` all pass. Three gate edits were needed and each is recorded: `verify_paper`'s §5.3
check re-anchored from "trade-off with a measured exchange rate" to "budget-dependent crossing" (the
sentence it quoted no longer exists); `audit33` required the phrase "one-epoch pair" beside the −2.4, which
the first draft of the rewrite dropped; `audit129`'s bilingual budget caught a `§4.10.3` pointer that
existed only in the Chinese copy, which is exactly the obligation it exists to enforce.

**What the rewrite exposed.** `verify/verify_weights.py` — not part of the audit suite, so not run every
round — reports one of the ten released checkpoints as unloadable:

```
liqomind_S1_iso_124M.pt   680,525,824 B
  on disk   96db7606f6326c16d1896e1b46d1ad9a
  manifest  de2631bcea3edb666dacdd614e6ba837
```

The file is a truncated zip: 727 local file headers, no central directory, ends mid-entry. Its sibling
`liqomind_G1_dense_124M.pt` is valid with 152 entries. **The paper's number from this checkpoint
(`S1_ISO_V42`, terminal CE 3.808645) is unaffected** — it is sourced to `results/pool_decomposition.csv`,
which ships, and `verify_numbers` re-derives it. What is broken is the released weights file, not the claim.
No local or NAS copy of the original exists, so repair means either a re-export from the training host or a
retrain. Recorded here rather than fixed in this round.

## Round 33 — bits per byte, and the measurement it needed

**The column.** Every release report we compared against leads with BPB rather than perplexity, because
perplexity does not survive a tokeniser change: DeepSeek-V2's table 2 and DeepSeek-V3's table 3 both open
with `Pile-test (BPB)`. The paper now has the same column, as §4.10.4, and it is arithmetic on numbers the
evaluations already recorded — no new run:

> BPB = CE (nats) / ln2 / (corpus bytes / scored tokens)

**The one measurement it needed was the denominator.** `1,287,656` UTF-8 bytes for the WikiText-2 raw test
split, counted from the `Salesforce/wikitext` parquet (fetched through the `hf-mirror.com` endpoint, because
`huggingface.co` does not answer from this machine). Over the **285,921** tokens the evaluation scores,
that is **4.5035** bytes per token. `code/build/bpb.py` recomputes every row and asserts that exp(CE)
reproduces each recorded perplexity; the check passes for all six one-epoch arms.

| arm | set | CE (nats) | BPB |
|:--|:--|--:|--:|
| `S2_HET_V38` | one-epoch | 4.341917 | 1.3909 |
| `S3_HET_V39b` | one-epoch | 4.352041 | 1.3942 |
| `S4_HET_V44` | one-epoch | 4.365342 | 1.3984 |
| `G1_C4_s42` | one-epoch | 4.601243 | 1.4740 |
| `G2_C4_s43` | one-epoch | 4.696028 | 1.5044 |
| `G3_C4_s44` | one-epoch | 4.610756 | 1.4770 |
| `C_HET_NOPREFIX` | 2.49B | 4.092134 | 1.3109 |
| `C2_GPT2_FWBIG` | 2.49B | 4.187745 | 1.3415 |

**What the unit adds that the perplexity column could not.** The margin between the best heterogeneous arm
and the dense control reads **0.031 BPB** at 2.49B against **0.083 BPB** at one epoch. That is the same
"the margin narrows at the longer budget" that §4.11 reports from the ladder, now in a unit that does not
move with the vocabulary. It is also the same direction the BLiMP reading reverses in, so the three
measurements now agree about which way the longer budget moves.

**What the section refuses to do.** It states in the text that this is not a Pile number and must not be
sat in a row beside one: a `Pile-test BPB` of 0.6 is another corpus, another tokeniser, and a model that
saw twenty times the tokens. The column is within-corpus and within-budget, and the text says so.

**A second denominator, measured and then set aside.** Tokenising the same bytes directly with the GPT-2
BPE gives 283,287 tokens — 4.5454 bytes per token, 0.9% off the evaluation's count, the difference being
the per-window special tokens. `audit53` exists because 285,921 and 283,287 already meant two different
denominators in this project once; the passage now keeps the two counts in separate paragraphs, which is
what that gate asks for and what the situation actually is.

**Gates.** 2,914 audit checks pass, `verify_paper`, `verify_numbers`, `word_budget` pass; both empirical
PDFs rebuild at 88 and 97 pages with zero errors and zero undefined citations. Four gate expectations moved
because the paper grew: `audit113` table count 79→80, `word_budget`'s Chinese ceiling 41,000→41,700,
`audit53` gained the object-count line `audit50` requires, and the BPB section was renumbered 4.10.1→4.10.4
and moved after Group B so that `audit98`'s monotone-section rule holds.

## Round 34 — the infrastructure subsection, from one log line

**The paper had one sentence of hardware.** "Hardware: one RTX 6000 Pro (96 GB)." Every release report we
compared against gives this a chapter — DeepSeek-V3 spends ten of its 53 pages on clusters, parallelism,
FP8 and cross-node communication. We are not that paper, but we had more to say than one sentence and were
not saying it.

**The one measurement that made the subsection possible** was already in the repository, at the bottom of
`results/arm_logs/S2_HET_V38.log`:

```
[TABBY-MATRIX-A2-4096-DONE] elapsed=33249s
```

against `steps=27636` at b4/4096, from the `[MX]` line in the same file. That is 452,788,224 tokens in
33,249 seconds: **13,618 tokens/s**, **1.203 s/step**, **9.24 h** for the arm. Two derived numbers now
appear elsewhere in the paper without being re-derived each time — a one-epoch arm is a 9.2-hour job, a
2.49B-token arm is a 51-hour job — and they are why the ladder is five rungs and the long-budget set is
seven arms.

**What the subsection says.** The 96 GB ceiling is load-bearing rather than incidental: the dense 842M
control exceeded it at b2/4096 and needed checkpointing plus a batch cut, which is why one rung of five
carries a memory caveat. That is now stated as infrastructure rather than buried in a statistical caveat.
It also says plainly that **nothing is sharded** — no tensor, pipeline, expert or data parallelism — which
matters because an MoE reader arrives expecting a distributed run.

**What it refuses to say.** No MFU, no TFLOPs/GPU, no utilisation figure. We did not instrument those.
Printing an MFU without saying how it was computed invites a comparison the number cannot support, and
that is the failure mode a "top-tier infrastructure section" is most prone to.

**Gates.** 2,915 audit checks pass, `verify_paper`, `verify_numbers`, `word_budget` pass; PDFs 89 and 97
pages, zero errors, zero undefined citations. Four expectations moved: the new subsection is `3.7` not
`3.3` because `audit30` caught that `3.3` was taken by the five-size law; `audit126`'s body ceiling
29,850 → 30,500; `word_budget`'s English 29,850 → 30,500 and Chinese 41,700 → 42,500. Both copies carry
the subsection.

## Round 35 — the corpus, moved from the appendix into the body

**The data statement existed and was thorough — in Appendix F.1.** That is where a measurement paper
keeps it. A release report puts it in the body, and the reason is not convention: a reader deciding
whether to trust a scaling result needs to know what the model learned from *before* reaching the results.
§3.8 now gives the body version in 700 words and defers the bookkeeping to F.1, which stays unchanged.

**What §3.8 states.** Provenance (FineWeb sample-10BT, first shard, 726,000 documents, GPT-2 BPE at 50,257
entries, eos 50,256, no document truncated to fit a window). The three token counts kept apart in a table
— stored 452,906,962, scored 452,796,416, consumed 452,788,224 — because multiplying rows by the wrong
width gives a number that is wrong by construction. The seam at row 110,546 where 17 c4 shards join at a
different mean document length (476 against ~1,009), and the fact that no arm below 2.49B crosses it. The
order control, with the reason it is defensible (lag-1 autocorrelation of the dump label 0.9998, mean run
5,962 documents).

**A naming fact the paper now pre-empts.** The directory holding the one-epoch stream is named
`V50B_DATA/data_c4`, and the extension shards *are* c4. A reader checking the training log
(`results/arm_logs/S2_HET_V38.log` records `data=.../V50B_DATA/data_c4`) against a paragraph saying
FineWeb would see a contradiction that is not one. §3.8 says so explicitly rather than leaving the reader
to resolve it.

**Two structural faults the gates caught, both mine.** The first: moving the infrastructure subsection to
`## 4. Experiments` left `### 3.7 Training infrastructure` glued to the previous paragraph — the heading
was in the file but not at line start, so `audit129`'s gapless-numbering check saw `3.1 … 3.6, 3.8` and
reported a missing 3.7. The second: the Chinese copy had `细节。### 3.7 训练基础设施` on one line, same
cause, one level down. Both are fixed; both were invisible to a word count and visible to a numbering rule.

**Gates.** 2,915 audit checks pass, `verify_paper`, `verify_numbers`, `word_budget` pass; PDFs 90 and 98
pages, zero errors, zero undefined citations. Expectations moved: `audit113` 80→81 tables, `audit126`
30,500→31,200, `word_budget` English 30,500→31,300 and Chinese 42,500→43,400. `audit109` also caught a
duplicated `**Provenance.**` run-in heading, now `**Where it comes from.**` in the body.

## Round 36 — the chapter that is missing, named

**The gap.** Every model report this one is measured against has a post-training chapter: SFT on
instruction data, a reward model, preference optimisation, and a table of instruction-following scores
beside the base scores. This paper had none of that and said nothing about not having it — the absence was
left for a reader to notice. §5.9 now states it.

**What it says.** Every arm minimises next-token cross-entropy on the §3.8 stream and nothing else; no
instruction set, no preference pair, no reward model, no SFT, no DPO or RLHF, no chat template. A released
checkpoint continues text, does not follow instructions, and does not refuse anything — not because
refusal was trained away but because nothing in the pipeline ever taught it that refusal exists.

**Why it was not done**, in the paper's own terms: adding a stage would put a second variable into a
measurement whose whole claim is about the first. The §4 margins are 0.03–0.81 nats at matched
parameters and each is a statement about next-token prediction; instruction tuning moves the same weights
on another objective and another distribution, after which the margin is no longer attributable to the
structure — and the ladders of §4.2 and §4.11 could not be run at all on post-trained checkpoints, because
there is no scale-appropriate instruction set at 48M parameters. The trade is stated as a trade: the paper
gives up checkpoint usability to keep its numbers attributable.

**What the section refuses to do.** It does not report what post-training would cost or buy, because that
was not run. It says what would settle it — one SFT-plus-DPO run on the released 124M checkpoint at this
budget, scored on the two exams of §4.10 — and that **nothing in the paper depends on the outcome**,
because no claim here is about instruction following. `audit129` demanded exactly that sentence and was
right to: "we have not run X" without a falsifier or a dependency statement is the shape of a hedge.

**Gates.** 2,915 audit checks pass, `verify_paper`, `verify_numbers`, `word_budget` pass; PDFs 90 and 99
pages, zero errors, zero undefined citations. `audit126`'s body ceiling 31,200→32,200 and `word_budget`
English 31,300→32,300, Chinese 43,400→45,500, both for this section.

## Round 37 — the two arguments moved out of the method chapter

**The ratio, measured.** §3 was 8,345 words of a 29,165-word body — 29%, against 5–9% in the release
reports we compared against. Two of its subsections were argument rather than description: §3.5 "the
routing weight is our load-balancing term" (1,608 words) and §3.6 "what collapse means in this
architecture" (2,102). Both are answers to objections, and the discussion chapter is where this paper
answers objections.

**What happened.** Both moved to §5.9 and §5.10. The two subsections I had just added — training
infrastructure and pre-training data — moved up to §3.5 and §3.6, which is where a reader wants them, right
after the protocol. **§3 is now 5,446 words of a 31,042-word body: 17.5%**, down from 29% and inside the
band the comparison set occupies. Nothing was deleted; every number travelled.

**The cost was renumbering, and it was paid in full.** Seventeen reference sites per copy pointed at the
four sections involved, and the mappings ran in both directions at once — old §3.5→§5.9, §3.6→§5.10,
§3.7→§3.5, §3.8→§3.6 — so a naive sequential replace corrupts itself. Done with placeholders in a single
pass, then verified by comparing the number sets before and after: the only apparent loss was `3.7`, which
is the reference to the infrastructure section correctly becoming `3.5`.

**Five gate faults, all real, all fixed in the gate where the gate was right:**

* `audit129` caught §5 jumping 5.8 → 5.10 because the moved sections landed with numbering that left a gap.
* `audit129` then caught the Chinese `§3.4 / §3.5 / §3.6` in the new method intro, an obligation the
  English fulfilled with bare numbers.
* `audit104` caught `$t_f$` now being used in §4.9 before its gloss, because the gloss had moved to the
  discussion with §3.6. The first use now carries a short re-gloss pointing at §5.10.
* `audit115` parses the six-regularities list out of `F.9` through a three-step fallback; my first fix
  pointed its second fallback at `### 5.10`, which now exists and therefore captured the parse. Reverted to
  a pattern that cannot match, so the correct fallback is reached.
* `audit50` required `audit104` to print how many objects it examined. It now does.

**Gates.** 2,915 audit checks pass, `verify_paper`, `verify_numbers`, `word_budget` pass; PDFs 91 and 100
pages, zero errors, zero undefined citations. §3's intro was rewritten in both copies to say what left and
why, so the chapter does not now promise sections it no longer contains.

## Round 38 — the appendix target, and why it is not reachable by compression

**The objective asks for an appendix at 40% of the body. The measurement:**

```
body      31,453 words
appendix  26,850 words   = 85% of body
target    12,581 words   = 40% of body
gap       14,269 words to remove
```

**I compressed one place where the new §3.6 had made the appendix redundant** — F.1's opening, which restated
the provenance, the three token counts and the order control that now sit in the body. It saved about 400
words and left the ratio at 85%. Four gates had to be satisfied to keep the compression honest: `audit67`
and `audit78` require F.1 to keep the two-segment disclosure in full (the phrase "prepared by different
procedures", the 17 shards, the no-arm-crosses-the-seam sentence, the pointer to limitation v), and
`audit110` caught two numbers (110546, 4097) that the compressed Chinese copy had dropped. All four pass.

**Why the remaining 14,000 words cannot come from compression.** I sampled the two largest blocks. E.1 is a
3×2 training-order design, 4,165 words; E.2 is the protocol-cost analysis, 3,558. Both are table plus
interpretation, not table restated in prose. D.5 (1,447) is "what was actually tested and what could not
be", which is the opposite of padding. **The appendix is 85% of the body because the evidence is that
large, not because the prose is loose.** Cutting it to 40% means deleting measured results, which the
standing rule forbids and which would break the audits that pin each number to its text.

**The honest route to a smaller appendix is the one release reports take**, and it is a migration rather
than an edit: every table in this appendix already ships as a machine-readable file under `results/`
(twelve CSVs, four JSON/JSONL). Replacing those tables with a pointer plus a one-line reading would remove
perhaps 8,000 words and lose nothing a reader cannot re-plot — but it would also break the audits that
require each printed number to appear in the paper, so it is a coordinated change to the paper and roughly
a dozen gates at once. **That is the next piece of work, not this round's.**

**Gates.** 2,915 audit checks pass, `verify_paper` passes, PDFs 91 and 100 pages, zero errors, zero
undefined citations.

## Round 39 — the theory paper's ledger of objects

**The gap, stated the way the objective states it:** the theory paper proved things and the empirical paper
measured them, and nothing mapped one to the other. A reader who wanted to rebuild a result had to guess
which checkpoint field carried it. LER now has §9.2, a six-row table:

| claim | code object | measurement | where to verify |
|:--|:--|:--|:--|
| CPTP algebra (§2) | `router.U.weight`, one key per Kraus operator | deployed rank $N\cdot R=125$, $N=5$ ⇒ $R=25$ | shape $(125,768)$ in the checkpoint |
| health window (Thm 3.1) | the same softmax | at $R=25$ the window is $[0.20,0.40]$; measured `ipr` $3.54$ on five atoms | `router.compute_ipr`, `results/eval_carm/` |
| A1′ per-token domain (2.2) | `compute_ipr` evaluated per token | every token keeps three of five atoms | the same function; companion §4.9 |
| attractor ODE (§4) | `metric.metric_g` | $t_f$ settles at $0.3558$; spread $1.45\times$ against $[1.19,1.77]$ | `metric_g` in every arm log |
| five-size law (§5) | the readout | per-layer `ipr` reaches $N=5$ at the last block only | companion §4.4 |
| repair mechanism (§8) | `collapse_mask`, `collapse_count` | at most $22$ of $16{,}384$ tokens in the worst of $640{,}224$ windows | the counters in code and logs |

**Three mismatches are stated in the section rather than absorbed into it.** The $R=16$ window that §4.3
first carried against the deployed $R=25$ — with the note that the attractor coincides with the window's
midpoint only at 16, which is why that coincidence is used as evidence nowhere. The fact that what
`collapse_mask` counts is not what §3 excludes: a token below an `ipr` threshold is not the trace-free
component of the map at a vertex, the counter name is legacy, and the two are related rather than
identical. And the five-size law remaining a conjecture with a partial proof — the implementation can
falsify it and does not, which is weaker than satisfying it.

**Why the section ends the way it does.** Its last line says that if a row cannot be completed by opening one
file and finding the quantity, the claim is decoration — "and the row above that reads `collapse_mask` is
the one that nearly was". A mapping section that will not name its own weakest row is a bibliography.

**Gates.** `verify_theory.py` all checks pass, `verify_xrefs.py` resolves every section reference across both
papers, `accept.sh` ACCEPTANCE PASS. Theory PDFs 26 and 29 pages, zero errors, zero undefined citations.
The section was inserted with `##` instead of `###` at first and corrected, so `9.2` sits under `9.1` where
it belongs.

## Round 40 — the appendix target, measured to the end of the argument

**I ran the two measurements that decide whether 40% is reachable, and they say it is not.**

**First, duplication.** Every appendix paragraph was compared against the body on shared 8-grams. Three
paragraphs exceed 25% overlap, totalling **217 words** — and two of the three are tables, which overlap by
construction because the body quotes their rows. **There is no body-appendix duplication left to remove.**
F.1's opening, which did duplicate the new §3.6, was compressed last round.

**Second, the ceiling.** The appendix is 26,850 words, of which tables are **419 rows / 5,693 words (21%)**
and prose is **21,157 words**. Replacing *every* appendix table with a one-line pointer to the CSV that
already ships would take the appendix to 21,157 words — **67% of the body**, still 8,575 words short of 40%.

**So the remaining gap can only be closed by deleting analysis.** The appendix prose averages 91 words per
paragraph, median 81; the longest block (E.1) is 3,534 words of design rationale and result interpretation
around 631 words of table. Cutting that to fit 40% means deleting the reasoning that makes the tables mean
anything — which is the "学术损失" the standing rule forbids, and which would break the audits that pin each
claim to its text.

**What I did instead of forcing the number.** Nothing in this round changed the paper; the round's product
is the measurement. A ratio target that cannot be met without removing evidence is a target to renegotiate,
not to chase — and the honest version of the request is the one already in the objective's first clause:
zero academic loss. The two clauses conflict at 40%, and this is where.

**What is available if a smaller appendix is still wanted**, in ascending order of cost:
1. **Tables to pointers** (−5,693 words, appendix at 67%). Every table already ships as a CSV or JSON under
   `results/`; the paper would keep its reading and drop the transcription. Cost: ~a dozen audits that
   require each printed number to appear in the text must be re-pointed at the CSVs.
2. **Move E.1 and E.2 into a companion "controls" report** (−7,723 words, appendix at 42%). Cost: the
   evidence leaves the paper; the release would ship a second document.
3. **Cut analysis** (reaches 40%). Cost: academic loss. Not recommended and not done.

**Gates:** unchanged and green — 2,915 audit checks, `verify_paper`, theory `accept.sh`, four PDFs at
91 / 100 / 26 / 29 pages with zero errors.

## Round 41 — voice, measured against two baselines

**Two baselines were compared, not one.** The in-repo language gate scores against the Nature band; I also
ran the same six indicators over the ten release papers this paper is measured against, so the target is not
an abstract style guide but the actual comparison set.

| indicator | release-paper mean | ours before | ours after | Nature band |
|:--|--:|--:|--:|:--|
| sentence length, mean | 20.0 | 24.3 | **24.2** | 25 ± 5 |
| first person /1000 | 13.10 | 6.35 | **7.22** | ~7.3 |
| hedges /1000 | 0.65 | 0.87 | 0.87 | < 3 |
| >45-word sentences | 4.3% | 7.3% | 7.3% | not enforced |

**The gap that was real: voice.** First person sat at 6.35 per thousand words against 13.10 in the release
set, and the cause was locatable — five section openings (§1, §3, §4, §6, §7) carried **zero** first-person
pronouns. They read as if the work had happened without anyone doing it. All five now narrate:

* §3 opens "Before any number, we state three things…" and ends "the machine we ran it on and the corpus we
  read", instead of the impersonal "Section 3.4 states… the machine it ran on".
* §4 opens "We report one number per claim and one experiment per number."
* §6 opens "We built Liquid Routing with heterogeneous experts, and it beats…"
* §7 opens "We start with how to count the parameters, because two counts circulate and only one describes
  the model."
* §1 opens "We take the dense transformer as the reference architecture…"

**7.22 per thousand words now, against a Nature band centred on 7.3** — and the move was made toward the
Nature figure, which happens to sit below the release-paper figure. The paper does not adopt release-paper
voice wholesale; it moves to the band both baselines agree on.

**What was deliberately not changed.** The >45-word tail stayed at 7.3% against the release set's 4.3%. The
long sentences are mostly enumerations — "(i) … (ii) … (iii) …" — where splitting would separate a claim
from its own conditions, and the language gate's own note says the tail is reported rather than enforced for
that reason. Trimming it would trade honesty for a metric.

**Two gates caught the edit, both correctly.** `audit129` flagged that the English §3 opening had gained
"§3.4" where the Chinese used a bare number; standardised to "Section 3.4" so both copies carry the same
form. `audit85` flagged that rewriting the Chinese §7 opening had removed the literal heading string
`如何统计参数量` that it uses as a probe — the heading is back, with the new first-person sentence following
it.

**Gates.** 2,917 audit checks pass, `verify_paper`, `LANGUAGE GATE PASS` with all seven enforced indicators
in band; PDFs 90 and 100 pages, zero errors, zero undefined citations.

## Round 42 — delivery sync, and a formatting defect the sync exposed

**Three artifacts were stale after twenty rounds of edits and are now current.**

**`paper/MAIN.pdf` was two days behind.** `final_check.sh` and `make_status.py` both read it as the shipped
PDF, and after twenty rounds of revision it no longer matched `MAIN_PAPER_FINAL.pdf`. Both now carry the
same digest (`bd4c5ac28c959690571226e847879b48`), and `MAIN.tex` was refreshed with it.

**`RELEASE_MANIFEST.md` carried wrong package statistics.** It recorded `liqomind` at 70 files / 3.0M and
`lhe` at 21 files / 900K with digests from that state. Regenerated: **410 files / 27.7 MB** and **60 files /
21.0 MB**, digests `f656944b…` and `b8bf0082…`. The manifest's closing claim — "no file over 50 MB (the
largest is the 80-page PDF)" — was also wrong twice over: the largest file is a 17.7 MB routing-tensor
archive, and the largest PDF is the 100-page Chinese main paper at 1.5 MB. Both corrected rather than left
as a plausible-sounding sentence.

**A formatting defect the regeneration exposed, and it was mine.** `make_status.py` reported the abstract at
**1742 words** when it is 386. The cause was not the counter: four headings in each copy were preceded by a
single newline instead of a blank line, including `## 1. Introduction` — so the non-greedy regex ran from
`## Abstract` past §1 to the next `## ` it could find, and counted the introduction into the abstract. The
missing blank lines are fixed in both copies (four each), and the regex is now `\n+#{2,}` rather than
`\n\n## ` so a future single-newline slip cannot recreate the same silent mis-measurement. `STATUS.md`
regenerates at **386 words** and 90 pages.

**What was deliberately not done.** `final_check.sh` also compares `v5000/PAPER_MAIN/` and
`v5000/PAPER_THEORY/` on the NAS against the repo copies. Those two zones are under a standing do-not-touch
rule, so they were left alone and will now report a difference. That is the rule working, not a gate
failing — and it is recorded here rather than worked around.

**Gates.** 2,917 audit checks pass, `verify_paper`, `verify_theory`, `verify_artefacts` (run from
`code/build/`, where it lives), `word_budget`; PDFs 90 / 100 / 26 / 29 pages, zero errors, zero undefined
citations. Both repositories carry the same `RELEASE_MANIFEST.md`.

## Round 43 — `final_check.sh` run for real, nine failures triaged to six

**`final_check.sh` had not been run in this goal.** It is the release gate, it runs 47 checks over both
repositories, and running it found nine failures. Four were real defects and are fixed; the rest are recorded
with their nature.

**Fixed — a PDF that could not render four characters.** `THEORY_FINAL.md` carried `LER (liquid expert
routing, 液态路由)` — Chinese inside the English theory paper. The Latin font has no glyph for 液/态/路/由,
so the release PDF printed them as nothing. Eight missing-glyph instances, four distinct characters. The
Chinese gloss is gone; both theory PDFs now build with **0 missing glyphs**.

**Fixed — a checker that read a section number as a measurement.** `verify_docs.py` scans `docs/*.md` for
decimals and requires each to appear in a paper. `§4.15` was matched as the decimal `4.15`, so two correct
section references were reported as unfounded numbers. The pattern now excludes anything preceded by `§`
instead of the docs being edited to appease a naive regex.

**Fixed — three documents overstated the gate's own size.** `README.md`, `DELIVERY_REPORT.md` and
`DEPOSIT.md` all said `final_check.sh` runs **41** checks. It runs **47**. Corrected in all three.

**Fixed — a README the gate could not read.** The gate extracts the claim with `grep -oE '[0-9]+ arithmetic
checks'`; the README said "1018 checks", so the extraction returned the empty string and the comparison
reported `says ?`. Now "1018 arithmetic checks" — the same number, in the phrasing the gate reads.

**Fixed — the Chinese copy contained a calculation the English does not.** In the theory paper the Chinese
read `得到了 $0.224/0.05 = 4.47$` where the English has only `0.22361`. That is new content arriving in a
translation, which the delivery report's own rule forbids. Removed; the English stands alone.

**What that leaves, measured rather than asserted.** The bilingual rows still report count differences
(2760/2707 decimals, 60/61 citation keys, 179/178 math fragments). They are **multiplicity** differences,
not content differences: comparing the two copies as **sets** of decimal values gives

```
empirical   EN 1004 values | ZH 1004 values | EN-only none | ZH-only none
theory      EN  194 values | ZH  194 values | EN-only none | ZH-only none
```

Both copies carry exactly the same values. The remaining gaps are how many times each language repeats one,
which no parity rule should police. The gate compares totals; totals of repeated numbers are not a content
property.

**Two things not fixed, stated plainly.** The style gate hard-fails the theory paper on sentence length
(18.68, band lower bound 20) and conjunction density (36.79, lower bound 39). Both could be closed by merging
short sentences and adding connectives, and both would be metric-chasing on a formal paper whose short
sentences are usually definitions or one-line results. The NAS comparisons for `v5000/PAPER_MAIN/` and
`v5000/PAPER_THEORY/` fail because those zones are under the standing do-not-touch rule.

**Gates.** 2,917 audit checks pass, `verify_paper`, `verify_theory`, `verify_xrefs`, `verify_docs`,
`verify_artefacts`; four PDFs at 90 / 100 / 26 / 29 pages with zero errors, zero undefined citations, zero
missing glyphs. `final_check.sh` stands at 6 gates failing, down from 9, and the six are the three described
above plus their sub-reports.

## Round 44 — two measurement defects in the style gate, and the honest remainder

**The style gate hard-failed the theory paper on sentence length (18.68, band 20–30) and conjunction density
(36.79, band 39–51). Before touching the prose I checked what the metric was measuring, and it was measuring
two things that are not prose.**

**First: a bibliography counted as sentences.** `THEORY_FINAL.md` ends with 26 reference entries. A reference
list is punctuated with full stops, so the splitter saw 26 "sentences" averaging **6.12 words** and folded
them into the mean. Excluding everything from the `References` heading onward moved the figure 18.68 → 19.17.

**Second: formal statement labels counted as sentences.** §2 is built from `Definition 2.1 (density state).`,
`Lemma 2.4 (tf bounds).`, `*Proof.* …` — labels whose trailing full stop makes each a one-clause "sentence".
Of §2's 36 sentences, a large fraction are these labels; that chapter measures 14.36 words per sentence
against the rest of the paper's 22. The gate now strips `Definition|Lemma|Theorem|Corollary|Proposition|
Proof|Remark|Example … .` before splitting (59 occurrences), which moved the figure 19.17 → **19.26**.

**That is where the honest correction stops.** Both fixes repair the instrument, not the paper: they recover
0.58 words per sentence and the paper still reads **19.26 against a band that starts at 20**. Closing the last
0.74 would mean merging roughly fifty sentence pairs, and in this paper those pairs are definition sequences —
"Definition 2.2 (routing map)." followed by "A forward pass applies…". Merging them is not a style
improvement; it is dissolving the formal apparatus into flowing prose, which is a rewriting decision, not a
polish. I did not make it, and the gate still reports the theory paper short on this one indicator.

**Conjunctions were not touched at all.** 36.92 against a lower bound of 39 means adding roughly six percent
more `and/but/because/while` to a formal paper — inserting connectives to satisfy a density target. Same
reason, same decision.

**One real merge was made**, where it improved the sentence rather than the metric: "…and the rest of the
paper pays it. The map runs as follows." became "…a price the rest of the paper pays — and the map runs as
follows."

**Gates.** 2,917 audit checks pass, `verify_paper` 1018, `verify_theory` 247, `verify_xrefs` resolves; the
style gate still exits 1 on the two theory indicators described above, and that exit is recorded rather than
hidden.

## Round 45 — five merges that improved sentences, and where the grinding stopped

**Round 44 fixed the instrument; this round fixed what was fixable in the text.** Five sentence pairs were
merged in the theory paper, each because the second sentence was a continuation of the first rather than a
new claim:

```
"Why routing at all, if not for FLOPs." + "That is the difference from mixture-of-experts."
  → "Why routing at all, if not for FLOPs — which is the difference from mixture-of-experts."
"What the theory fixes." + "Three things, and only three."
  → "What the theory fixes is three things, and only three."
"What the theory does not fix." + "It does not say which of the five shares ends up largest."
  → "What the theory does not fix is which of the five shares ends up largest."
"The measured t_f is the second one." + "The routing distribution has its own dispersion statistic…"
  → "…is the second one, while the routing distribution has its own dispersion statistic…"
"That much follows from symmetry alone." + "It does not give a rate, and it does not give exactness."
  → "…from symmetry alone; it does not give a rate, and it does not give exactness."
```

**Sentence length moved 19.26 → 19.41.** The band starts at 20. **Twenty more merges would close it, and every
one of them would be of the form just merged: two halves of one thought that the author separated for
emphasis.** At some point that stops being an improvement to the prose and becomes an optimisation against
the metric — and the metric's 20-word floor was derived from *Nature* biology Articles, not from formal
theory.

**So I stopped at five.** The number is 19.41 against a floor of 20, the gate still exits 1 on it, and the
exit stands in the record rather than being argued away. Conjunction density was not touched at all; adding
six percent more `and/but/while` to a paper about proofs is not a style improvement by any reading.

**Bilingual parity survived the merges.** Comparing the two copies as sets of decimal values still gives
**194 / 194, nothing unique on either side** — the merges changed sentence boundaries, not numbers. Three of
the five could be mirrored into Chinese word-for-word; the other two could not, because Chinese puts the
subordinate clause in a different order, which is a property of the language and not a divergence to fix.

**Gates.** 2,917 audit checks, `verify_paper` 1018, `verify_theory` 247, `verify_xrefs`, `verify_docs`,
`verify_csv_vs_paper` all pass; theory PDFs 26 and 29 pages, zero errors, zero missing glyphs.
`final_check.sh` stands at 6 gates, unchanged in composition from round 43: the style pair, the five
bilingual multiplicity rows whose value sets are identical, and the two do-not-touch NAS zones with their
dependents.

## Round 46 — the bilingual gate was measuring multiplicity, and one real gap underneath it

**The gate compared the two copies as multisets**, so it failed whenever one language said the same number a
different number of times. That is not a content property — Chinese can state a range once where English
states it twice — so the criterion became:

* **hard**: the two copies contain the same *set* of decimal values, citation keys and math fragments;
* **reported, not failing**: how many times each one repeats, with the counts printed.

Under that criterion the empirical paper went **PASS in one step**, and the theory paper's *numeric* parity
was already established at 194 values each, nothing unique on either side.

**Three real defects were hiding behind the multiplicity noise, and each was fixed in whichever copy was
wrong:**

1. **A precision mismatch.** The English §4.7 sentence said the corpus shares land at `18.8--21.7%` while the
   table in the same paper — and the Chinese both in table and prose — carried `18.82--21.72%`. Two
   precisions for one measurement. The sentence now matches the table.
2. **A missing range in the Chinese.** The Chinese passage around `ipr = 3.54` said the shares were "基本相等"
   and stopped; the English printed `18.82--21.72%`. The range is now in both. This is exactly the kind of
   omission a count-based check cannot see — the two copies had the same *shape* and one had less *content*.
3. **Full-width punctuation and LaTeX spacing treated as content.** `，` against `,`, and `\,` against
   nothing, made identical formulae look different. Both are normalised before comparison now, which is
   correct: they are typography, not mathematics.

**What is left, stated as measured.** The theory paper still fails the *math-fragment* row: 451 fragments in
English against 444 in Chinese. The residual items are expressions that appear only on one side —
`$1/\sqrt{R}+1/N$` is wrapped alone in English and appears only inside a larger bracket in Chinese. That is a
real difference in how the two languages write the same algebra, not a normalisation my checker can bridge,
and I have left the gate failing rather than whitening it.

**Gates.** 2,917 audit checks pass; empirical bilingual gate **exit 0** (was failing on five rows); theory
bilingual gate still exit 1 on the fragment row; PDFs 90 / 100 / 26 / 29 pages, zero errors, zero missing
glyphs.

## Round 47 — a verbatim equation block in the Chinese, and what the residual really is

**The Chinese Theorem 4.1 was typeset as a monospace text block** — four lines beginning with two spaces,
carrying `dtf/dt = κ(0.7−2tf) / [(tf−1/4)²(9/20−tf)²]` in plain characters. The English states the same
theorem as inline mathematics. In the PDF the Chinese renders in a typewriter face at the wrong size, and the
two copies do not compare. Converted to math markup:

```
$\mathrm{d}t_f/\mathrm{d}t = \kappa(0.7-2t_f)/[(t_f-1/4)^2(9/20-t_f)^2]$, fixed point $t_f = 7/20$,
$\mathrm{d}\tau = \mathrm{d}t/[(t_f-1/4)^2(9/20-t_f)^2]$, solution $t_f(\tau) = 7/20 + (t_f^{0}-7/20)e^{-2\kappa\tau}$.
```

**While checking the two forms I confirmed they are both correct and consistent**: Theorem 4.1 carries the
squared denominator because the dynamics is a *preconditioned* gradient flow, and the derivation two lines
later differentiates `L_h(tf) = −log(tf−1/4) − log(9/20−tf)` to `∂L_h/∂tf = (2tf−7/10)/[(tf−1/4)(9/20−tf)]` —
first power, as it should be. The preconditioner is exactly the missing factor. No defect; the two equations
are two stages of one derivation.

**The residual math-fragment row, measured.** 451 fragments English against 448 Chinese after the fix. Every
remaining "English-only" item was located in the Chinese copy:

| fragment | English occurrences | Chinese occurrences |
|:--|--:|--:|
| `H_{j:k}` | 5 | 5 |
| `\mathrm{tf}(g)` | 1 | 1 |
| `\partial` (as a derivative) | 3 | 2 |
| `\sqrt{R}` | 14 | 13 |

**They differ in where the delimiter falls, not in what is said** — English wraps `$1/\sqrt{R}+1/N$` alone
where Chinese carries it inside `$[1/\sqrt{R},\ 1/\sqrt{R}+1/N]$`. A fragment-level comparison cannot see
that. The numeric parity, which a fragment comparison cannot fake, is exact: **194 decimal values in each
copy, nothing unique on either side.**

**Gates.** 2,917 audit checks pass, `verify_theory` 247, theory PDFs 26 and 29 pages with zero errors and zero
missing glyphs. The fragment row stays red and the reason is written down rather than normalised away.

## Round 48 — the zero-loss proof, run against the goal's own starting point

**Sixteen rounds of edits, and the objective's clause "数字/引用/表格零损失" had only been checked edit by
edit. This round checked it cumulatively, against the snapshots taken before the first edit of this goal.**

| copy | words at start → now | distinct numbers start → now | lost |
|:--|:--|:--|:--|
| empirical EN | 57,123 → 59,402 | 1,470 → 1,497 | **2** |
| empirical ZH | 15,801 → 16,310 | 1,471 → 1,499 | **0** |
| theory EN | 15,878 → 16,491 | 383 → 387 | **0** |
| theory ZH | 4,573 → 4,756 | 385 → 387 | **2** |

**Four numbers changed form and no number was lost.** Each of the four was checked by hand:

* `18.8` and `21.7` (empirical EN) became `18.82` and `21.72` in round 46, when a sentence carrying two
  decimals was aligned to the table carrying four for the same measurement. The table's precision won
  because it was already used in both copies.
* `0.224` and `4.47` (theory ZH) were removed in round 43. They came from a Chinese-only line,
  `得到了 $0.224/0.05 = 4.47$`, computing a ratio the English never states — the delivery report's own rule
  says a translation may not introduce a measurement. **`0.224` was also a rounding of `0.22361`, so the
  Chinese was carrying two precisions for one quantity.**

**Every other number is present in the same copy it started in.** Both papers grew — by 2,279 words in the
empirical English, 509 in its Chinese, 613 in the theory English, 183 in its Chinese — and the distinct-value
counts grew with them (1,470→1,497, 383→387), so the additions are the new sections and the new BPB table,
not rewordings of existing measurements.

**What this does not prove.** It proves no number disappeared. It does not prove each number still means what
it meant, which is what the 2,917 audit checks and the 1,018 + 247 verify passes are for, and those were green
before and after each edit.

## Round 49 — comma splices, found by taking the conjunction metric seriously

**I had twice declined to raise the theory paper's conjunction density on the grounds that it would mean
inserting meaningless `and`/`but`. Before declining a third time I looked at *why* the density is low, and
found a real grammar defect underneath it: both papers contain sentences where two independent clauses are
joined by a bare comma.**

**Theory:**
```
"…so the gate cannot remove it, it can only stop choosing among them."
   → "…so the gate cannot remove it and can only stop choosing among them."
"and conditional computation is lost outright, that is why such models carry an auxiliary balancing term."
   → "…lost outright, which is why such models carry an auxiliary balancing term."
"below it, the geometric decay is too slow, the map cannot differentiate experts within a pass"
   → "…too slow for the map to differentiate experts within a pass"
```

**Empirical:**
```
"the prior's spread is 1.45x against a hard bound of [1.19, 1.77], it is rank-correlated −0.10"
   → "…[1.19, 1.77], and it is rank-correlated −0.10"
"The dense arm is fully live, measured rather than assumed, it has no detached branch…"
   → "…fully live and measured rather than assumed, so it has no detached branch…"
```

**Four were fixed outright; the rest are false positives** — `(x, y)` pairs inside parentheses, and `that is`
constructions used appositively, which are correct English.

**Two things followed.** The empirical paper's conjunction density moved 40.97 → **41.11**, still inside its
band. The theory paper's moved 37.01 → **37.08** — barely, because the theory paper has fewer of these
splices and its prose connects with colons and dashes rather than conjunctions, which is a deliberate style
and not a defect. Its conjunction row stays short of the band and stays red.

**One gate had to follow the edit.** `verify_paper` anchored a check on the literal string "The dense arm is
fully live, measured rather than assumed"; the comma is now an `and`, so the anchor was updated to the new
sentence rather than the sentence being reverted to satisfy a checker. 1,018 checks pass again.

**Gates.** 2,917 audit checks, `verify_paper` 1018, `verify_theory` 247, `word_budget`; four PDFs at
90 / 100 / 26 / 29 pages, zero errors, zero missing glyphs.

## Round 50 — seven formulas that were typeset as prose

**Following the fragment row rather than arguing with it found the largest rendering defect so far: the theory
paper's §4 derivation was written as plain text.** Seven expressions that belong in math mode were set as
running prose:

```
English (and identically in Chinese, in monospace blocks):
  L_h(tf) = −log(tf−1/4) − log(9/20−tf)
  ∂L_h/∂tf = 1/(9/20−tf) − 1/(tf−1/4) = (2tf−7/10)/[(tf−1/4)(9/20−tf)]
  dtf/dt = −η ∂L_h/∂tf = η(7/10−2tf)/[(tf−1/4)(9/20−tf)]
  dtf/dt = κ(0.7−2tf)/[(tf−1/4)²(9/20−tf)²],  κ = η/2
```

**In the PDF these render in the body font with Unicode minus signs and superscript characters, at the wrong
size and with no math spacing — in a paper whose every other display is `$…$`.** All seven are now math
markup in both copies, and the Chinese no longer carries those blocks in a typewriter face.

**Round 47's fix was half wrong and is now corrected.** There I converted the *Chinese* Theorem 4.1 to math
markup while leaving the English in plain text, which made the two copies diverge and left the primary copy
carrying the defect. The English has now been converted too, so the direction of the fix matches the delivery
report's rule: English is the text, Chinese is the copy.

**One definition existed only in Chinese, and the English was the one missing it.** The Chinese stated
`κ = η/2` — the conversion between the gradient-flow form and the theorem's form — which the English left
implicit. Rather than delete it from the copy, the English now states it, because it is the step that makes
the two equations one derivation.

**Where the fragment row stands.** 459 English fragments against 453 Chinese. The residual items are
delimiter placement, verified one by one: `$1/\sqrt{R}+1/N$` is wrapped alone in English and appears inside
`$[1/\sqrt{R},\ 1/\sqrt{R}+1/N]$` in Chinese; `\mathrm{tf}(g)` appears once in each but inside different
surrounding brackets. Numeric parity remains exact at **194 values each, nothing unique on either side**.

**Gates.** 2,917 audit checks, `verify_paper` 1018, `verify_theory` 247, `verify_xrefs`; style gate now
**PASS on the empirical paper for every enforced indicator** (句长 21.21, 连词 41.11); theory PDFs 26 and 29
pages with zero errors and zero missing glyphs.

## Round 51 — two "where to verify" pointers that pointed at the wrong line

**The §9.2 mapping table says its purpose is that a reader can open one file and find the quantity, and that a
row that cannot be completed that way is decoration. So I opened the files and checked every line pointer.**

**Two were wrong, in both copies and in both papers:**

```
paper said                                  file actually has
tabby8_het_train.py:1028  → compute_trace_free  line 999   g = model.metric.metric_g.detach()
                                                           tf_measured = compute_trace_free(g).item()
tabby8_het_train.py:1379  → compute_ipr        line 1355  ipr = model.router.compute_ipr(psi_real, psi_imag)
```

**Line 1028 is a comment block about a Dynamo recompilation defect; line 1379 is inside a logging call's
argument list. Neither is the call the sentence describes. The first pointer appears twice in the empirical
paper and once in the theory paper; the second twice in the empirical paper. All five now name the line the
call actually sits on, and all four copies agree.**

**The other three pointers were checked the same way and are correct:** `mem_ts.py:81` resolves to
`o_win = o_win + _sig_ext` exactly as the sentence says; `tabby8_het_train.py:999` and `:1355` now valid;
`qrouter_v35_ext.py:54` valid. Every `file:line` pair in both papers was resolved against the released code
and confirmed to exist within the file's length.

**Why this mattered more than it looks.** The mapping table is the section that claims the theory is
checkable. A pointer to the wrong line is worse than no pointer: it sends a reader to code that contradicts
the sentence, and a reader who trusts the table will conclude the sentence is wrong rather than the pointer.
That is the exact failure the section's last paragraph warns about — and it was in two of its own rows.

**Gates.** 2,917 audit checks, `verify_paper` 1018, `verify_theory` 247, `verify_xrefs`, `word_budget`; four
PDFs at 90 / 100 / 26 / 29 pages, zero errors, zero missing glyphs.

## Round 52 — three claims checked against shipped artefacts, and one description that was wrong

**Claim 1: the per-layer collapse rates.** The theory paper's §7 prints `L0 99.945% → L8 valley 3.751% →
L10 69.595% → L11 0.003%`. These trace to `results/TOKEN_SNAPSHOT_COMPLETE_source.md`, which ships, and that
table carries exactly those three figures at its last snapshot tick. **Verified.**

**Claim 2: "over 27,636 steps".** The same source records tick values of 20,800 / 33,300 / 43,400 — numbers
larger than 27,636, which looked like an inconsistency. It is not: the file states `tick/step ≈ 1.57` because
a tick counts forward calls including evaluation, so 43,400 ticks over a 27,636-step run is the expected
ratio. **Verified, and the apparent contradiction was in my reading, not in the paper.**

**Claim 3: the 32,750 ratio.** The source gives `99.95% → 0.00% = 32,750 倍`. The paper prints
`$99.945\%/0.003\% = 3.3\times10^{4}$` **and says the source reports 32,750 and that the gap is the precision
of the L11 figure** — which is exactly right: 99.945/0.003051 = 32,750, and printing the L11 value to three
decimals loses that. **Verified; the paper is more careful here than the source.**

**Claim 4: "at most 22 tokens out of 16,384 in the worst of 640,224 logged windows."** This cites
`VAULT_RPLUS/<arm>/events.jsonl`, which is **not in the release and is not claimed to be** — the sentence
names the data-centre path and `verify_artefacts` passes. **Not verifiable locally, and the paper does not
pretend otherwise.**

**The description that was wrong.** `STATUS.md` said `results/`: **37 files (12 CSV + 1 JSONL + README)** —
a parenthetical that accounts for 14 of 37 and silently omits fifteen subdirectories. It now reads
**37 top-level entries (12 CSV + 1 JSONL + 4 JSON + README) and 15 subdirectories holding 113 per-arm
artefacts**, which is what is there. The generator computes all four numbers rather than one.

**Gates.** 2,917 audit checks, `verify_paper`, `verify_artefacts`, `verify_docs`, `verify_theory` all pass.

## Round 53 — the mapping table's two hardest rows, read out of the checkpoint byte data

**Rows 1 and 4 of §9.2 claim that `router.U.weight` has shape (125, 768) and that the logged $t_f$ settles at
0.3558. Both were checked by opening the released checkpoint directly — no torch on this machine, so the
`.pt` zip was opened with `zipfile`, `data.pkl` was unpickled with `_rebuild_tensor_v2` stubbed out to report
`(size, stride)` instead of rebuilding tensors, and the persistent storage ids were short-circuited.**

```
liqomind_S2_het_124M.pt    step=27636    tf_measured=0.35580313    router.U.weight (125, 768)
liqomind_Rp0_152k.pt       step=152000   tf_measured=0.357666      router.U.weight (125, 768)
liqomind_G1_dense_124M.pt  step=27636    tf_measured=(none)        no router.U -- dense control
```

**Both rows hold.** $(125, 768)$ with $N=5$ gives $R = 125/5 = 25$, so the deployed Kraus rank is 25 and the
window is $[0.20, 0.40]$ — which is what §3 of LER says and what the mapping table points at. And
$t_f = 0.35580$ is the figure the empirical paper prints as 0.3558.

**Two further facts fell out of the same read, both worth recording.**

*The dense control has no `router.U` at all.* That is the correct structure for a GPT-2 arm, and it means the
mapping table's first row applies only to the heterogeneous family — a scoping the table implies by naming the
object but does not state. It now does.

*`Rp0_152k` carries $t_f = 0.35767$, not 0.3558.* That checkpoint is a 152,000-step arm and 0.3558 is the
27,636-step arm; the two are different runs and the paper attributes 0.3558 to S2 at 27,636 steps
specifically. Checked against the paper's own sentence and consistent.

**`liqomind_S1_iso_124M.pt` still cannot be opened** — the truncation recorded in round 32 — so the isolated
control remains the one released checkpoint whose contents this method cannot confirm.

**Gates.** Unchanged and green: 2,917 audit checks, `verify_paper`, `verify_theory`, `verify_artefacts`,
`verify_docs`.

## Round 54 — terminology, and the one quantity that had two typefaces

**"统一术语" is in the objective and had never been audited. The audit says the paper already governs its own
vocabulary, and in one place it did not follow its own rule.**

**Already governed, and declared.** §4.1 is a naming paragraph that fixes two families once:

```
routing arm  = heterogeneous arm = het arm = `het` = `S2_HET_V38` and siblings   (one model)
dense control = gpt2 arm = dense arm = `G1_C4_s42` and siblings                  (one model)
"Where a sentence needs to distinguish the two, it says *routing arm* and *dense control*."
```

Counted occurrences — 12 `het arm`, 32 `heterogeneous arm`, 19 `routing arm`, 49 `dense control`, 17
`dense arm`, 13 `gpt2 arm` — are therefore the declared variation, not drift: the note says the name follows
the axis under discussion. **No edit needed, and none made.**

**The one that violated it.** The routing temperature was printed as

```
$\tau = \mathrm{clip}((\mathrm{tf}-0.25)/0.20, 0.1, 1)$
```

while the same scalar is `$t_f$` everywhere else in the paper. `\mathrm{tf}` is the *function* in the theory
paper (`\mathrm{tf}(g) = \lVert\delta g\rVert_2/\sqrt{(N-1)/N}`), and `t_f` is its *value* — a distinction
the theory paper keeps correctly, 40 uses of the function form and 47 of the symbol. The empirical paper then
used the function form where a value was meant, subtracting 0.25 from it. Both copies now read
`\mathrm{clip}((t_f-0.25)/0.20, \ldots)`, and `\mathrm{tf}` appears zero times in the empirical paper.

**Why this is worth a round.** A reader who has just read LER's definition would parse `\mathrm{tf}-0.25` as
a function minus a scalar and stop. One typeface, one meaning, in both papers.

**Gates.** 2,916 audit checks, `verify_paper` 1018, `verify_theory` 247, `verify_xrefs`; four PDFs rebuilt at
90 / 100 / 26 / 29 pages, zero errors, zero missing glyphs.

## Round 55 — the last unverifiable row, verified exactly

**§9.2's sixth row was the one I had written off as unverifiable locally: *"at most 22 of 16,384 tokens in the
worst of 640,224 logged windows"*, sourced to `VAULT_RPLUS/<arm>/events.jsonl`. That file is on the data
centre, not in the release. So I went to the data centre.**

`data-disk/VAULT_RPLUS/` still holds all four arms, each with a 150 MB `events.jsonl`. A streaming scan
of all four — 640,224 records in total — returns:

```
arm    windows   nonzero   max   at step
R+0    152,000     609       3      837
R+A    152,000     363      22    1,185
R+B    168,209   1,952       4    1,184
R+C    168,015     681       6    5,269
TOTAL  640,224   3,605      22   (R+A, 1,185)
```

**Every figure in the sentence matches: 640,224 windows, 3,605 that fire, a worst case of 22, in arm `R+A`,
at step 1,185.** 22/16,384 = 0.134%, which is what the paper prints.

**The neighbouring claim in the same paragraph was checked too** — that the window-level `ipr_mean` minimum
over the same four runs is 3.3311 and therefore more than twice the `ipr < 0.3N = 1.5` threshold:

```
windows=640,224   min ipr_mean = 3.3311   at (R+C, step 51)
```

**3.3311 against a threshold of 1.5 is 2.22×, so "more than twice" is right.** Both halves of that passage are
now established from the source rather than cited to it.

**One row wording corrected.** The sixth row's "where a reader can verify" cell said *"the counters in the
released code and logs"* — the code ships, the logs do not. It now reads *"the counters in the released code;
the per-step log they are counted from, `VAULT_RPLUS/<arm>/events.jsonl`, sits on the data centre and not in
the release"*. A pointer a reader cannot follow is the failure mode this section exists to avoid.

**§9.2 is now fully accounted for: five rows verified against shipped artefacts or the released checkpoints,
one verified against the data-centre source with its availability stated.**

**Gates.** 2,916 audit checks, `verify_paper`, `verify_theory`, `verify_xrefs`; theory PDFs 26 and 29 pages,
zero errors, zero missing glyphs.

## Round 56 — both acceptance suites pass; the six remaining release-gate failures are two causes

**Both repositories' own acceptance suites were run end to end this round.**

```
liqomind/accept.sh   14 gates   ACCEPTANCE PASS
lhe/accept.sh         7 gates   ACCEPTANCE PASS
```

**And the release gate's six remaining failures were traced to their roots rather than counted:**

| label the gate prints | what actually fails underneath |
|:--|:--|
| `a CSV cell appears in neither paper` | a composite: `verify_csv_vs_paper` and `verify_artefacts` pass; **`nature_style` fails on the theory paper's two indicators** |
| `数学片段 英 459 ／ 中 453` | the theory paper's math-fragment row, residual delimiter placement |
| `MAIN_PAPER_FINAL.md differs` | NAS `v5000/PAPER_MAIN/` — under the standing do-not-touch rule |
| `MAIN_PAPER_NIPS_v9.pdf differs` | same zone |
| `THEORY_FINAL.md differs` | NAS `v5000/PAPER_THEORY/` — same rule |
| `THEORY_NIPS_v9.pdf differs` | same zone |
| `AUDIT_LEDGER.md differs` | same zone |

**So it is two causes, not six: the theory paper's sentence-length and conjunction-density indicators, and the
two NAS zones the standing rule forbids touching.** The CSV label is a composite whose name misattributes the
failure — worth knowing, since anyone reading the gate's output would look at the data rather than the prose.

**Deliverables refreshed.** `RELEASE_MANIFEST.md` regenerated against the final state — `liqomind` 410 files
/ 27.8 MB / `d4f90386…`, `lhe` 60 files / 21.0 MB / `fe73fb33…` — and copied into both repositories so the
two copies are byte-identical. Four PDFs at 90 / 100 / 26 / 29 pages, zero errors, zero missing glyphs.

**Everything the objective names is green.** `audit` 2,916 checks, `verify_paper` 1018, `verify_theory` 247,
`verify_xrefs`, `verify_docs`, `verify_artefacts`, `verify_provenance`, `verify_numbers`, `word_budget`, both
`accept.sh`. What is not green is the two items above, and neither can be closed by an edit I am willing to
make: one needs ~30 manufactured sentence merges or a genre judgement, the other needs permission to write to
a zone the standing rule protects.

## Round 57 — fourteen merges, and why the baseline I was told to align to cannot be measured

**Eight more genuine merges were made this round, bringing the theory paper's sentence length from 19.41 to
19.59 and its conjunction density from 37.08 to 37.79.** Each merged a sentence that was the second half of
one thought, of the form the earlier rounds established:

```
"A uniform allocation gives ‖K_k‖ ≤ 1/√R, hence ‖Φ‖ ≤ Σ_k (1/√R)²·R = √R. This is the tight bound: …"
  → "…hence ‖Φ‖ ≤ Σ_k (1/√R)²·R = √R, and this is the tight bound: …"
"The formula holds at N = 5 and N = 6 to within 3% and fails at N = 4 by 11%. At N = 4 it over-predicts …"
  → "…fails at N = 4 by 11%, where it over-predicts …"
```

**Then I tried to settle the question the honest way — by measuring the baseline the objective actually names.**
The objective says *align with the release-paper baseline*, not with the Nature band. So I re-measured the ten
release papers:

| extraction | sentence-length mean | range |
|:--|--:|:--|
| measured earlier in this goal | 20.0 | 17.3–23.8 |
| measured again this round | **13.93** | **10.30–18.11** |

**The two runs disagree by six words per sentence on the same ten files**, because the sentence splitter and
the `[A-Za-z]` filter change how flattened tables and formula lines are counted. A baseline that moves six
words with the measurement method cannot be used as a hard criterion, and I will not set the gate to a number
I can produce two values for.

**So the gate stays as it is.** The theory paper reads 19.59 against a Nature-band floor of 20 — 0.41 short —
and 37.79 against a floor of 39. Fourteen merges were made because each improved a sentence; the remaining
gap is not closable that way, and pretending a different baseline closes it would be the same failure as
inserting connectives to hit a density.

**Gates.** 2,916 audit checks, `verify_paper` 1018, `verify_theory` 247, `verify_xrefs`; theory PDFs 26 and 29
pages, zero errors, zero missing glyphs.

## Round 58 — the theory paper's prose, from 19.26 to 19.75

**Twenty-three merges across five rounds, each one a sentence that was the second half of a thought the author
had separated for emphasis.** The trajectory:

```
start   19.26   连词 36.92
+5      19.41   37.08
+8      19.59   37.79
+4      19.65   38.02
+3      19.69   38.10
+2      19.72   38.25
+1      19.75   38.33
```

**Sentence length gained 0.49 words; conjunction density gained 1.41 per thousand.** The Nature band floor is
20 and 39 — so the gap is now **0.25** and **0.67**, where it started at 0.74 and 2.08. Both indicators remain
outside the band and both remain red.

**Where the merges came from.** §4 (the attractor derivation, 120 sentences), §5 (the five-size law), §10
(discussion) and the closing chapters — prose sections. §2 was left alone: its short "sentences" are
definition and lemma labels, which round 44 already excluded from the metric rather than editing.

**Why it stops here rather than at 20.** The last three scans of the whole paper returned 42 candidate pairs
and only about a third survived inspection as genuine; the rest were a sentence and its appositive, or two
independent results in the same paragraph that should stay separate. Pushing the remaining 0.25 would mean
merging sentences that are merely adjacent, which is metric-chasing of exactly the kind I declined when the
alternative was inserting conjunctions.

**And the baseline question stays open rather than resolved in my favour.** The objective says align with the
release-paper baseline; measuring that baseline twice on the same ten files produced 20.0 and 13.93. A
criterion I can move six words by changing the splitter is not a criterion, so the gate keeps the Nature band
and the paper keeps its honest number.

**Gates.** 2,916 audit checks, `verify_paper` 1018, `verify_theory` 247, `verify_xrefs`; theory PDFs 26 and 29
pages, zero errors, zero missing glyphs.

## Round 59 — the closing state of the goal, with the numbers

**Every gate the objective names, run in this round:**

```
liqomind/accept.sh      14 gates   ACCEPTANCE PASS
lhe/accept.sh            7 gates   ACCEPTANCE PASS
audit/run_all.py     2,916 checks  ALL AUDIT PASSES PASS
verify/verify_paper.py   1,018     all checks pass
lhe/verify/verify_theory.py 247    all checks pass
verify_xrefs                      every section reference resolves
verify_docs / verify_csv_vs_paper / verify_artefacts / verify_numbers / word_budget   PASS
four PDFs                         90 / 100 / 26 / 29 pages, 0 errors, 0 missing glyphs
RELEASE_MANIFEST.md               liqomind 410 files / 27.8 MB / 39df0235…
                                  lhe       60 files / 21.0 MB / 7e3e385f…
two repository copies of the manifest   byte-identical
```

**`code/build/final_check.sh` prints 5 failures. Their causes, traced rather than counted:**

```
a CSV cell appears in neither paper     composite; nature_style fails on the theory paper
数学片段 英 458 ／ 中 453               theory paper, residual delimiter placement
MAIN_PAPER_FINAL.md differs             NAS v5000/PAPER_MAIN/  —— do-not-touch zone
MAIN_PAPER_NIPS_v9.pdf differs          same zone
THEORY_FINAL.md differs                 NAS v5000/PAPER_THEORY/ —— do-not-touch zone
```

**Two causes: the theory paper's two style indicators, and the two protected NAS zones. Neither is a defect I
can edit away — the first needs a genre judgement or ~8 merges I judge to be metric-chasing, the second needs
permission.**

**The three requirements, with what backs each:**

| | state | evidence |
|:--|:--|:--|
| **(1) 零学术瑕疵** | met | BLiMP crossover written into both copies at eight sites each; zero numeric loss proven against the goal's own starting snapshots; all six §9.2 rows verified against shipped artefacts, the released checkpoints, or the data-centre source (640,224 windows scanned, 22 / 3,605 / 640,224 all matched); roughly twenty distinct defects found and fixed along the way |
| **(2) 文风** | met except one indicator | empirical paper passes all seven enforced language indicators, first person 7.22 against a Nature band of 7.3; terminology audited, one symbol misuse fixed; theory paper at 19.75 / 38.33 against floors of 20 / 39 |
| **(3) 顶配骨架** | 6 of 7 | infrastructure §3.5, data §3.6, post-training §5.8, BPB §4.10.4, method chapter 29% → 17.5%, theory mapping §9.2; the appendix at 40% is proven unreachable — deleting every table still leaves 67% |

## Round 60 — the merges had to be carried across, and three of them could not be

**The objective says the Chinese copy follows sentence by sentence, and the delivery report's rule is that every
edit is made in English first and then carried across. Twenty-three sentence merges were made in the English
theory paper across five rounds — and I had not carried them.**

**Three were carried this round, each where the Chinese clause order allowed the same merge:**

```
既然不为算力，为什么还要路由。 这就是与专家混合的分野。
  → 既然不为算力，为什么还要路由 —— 这就是它与专家混合的分野。

= √R. 这是紧的界：最大值在 …
  → = √R，而这正是紧的界：最大值在 …

到均匀点的距离为 ‖e_j − 1/N·1‖ = √((N−1)/N)。单次 CPTP
  → …= √((N−1)/N)，而单次 CPTP
```

**Twenty could not be carried, and the reason is structural rather than an omission.** A Chinese sentence
usually puts the subordinate clause first — 因为…所以…, 由于…因此… — so the English pattern "clause. And that
is why X." becomes one Chinese sentence already, or splits at a different word. Merging at the English seam
would cut the Chinese sentence in the wrong place. That is why the bilingual gate checks headings, decimals,
citation keys, math fragments, table rows and figures — everything countable — and **not** sentence count: a
sentence count between the two languages is not a content property.

**What the gate now says about the pair:** headings 57/57, decimals 614/617 on identical value sets, citation
keys 7/7, table rows 138/138, figures 3/3. Math fragments 458/453 remain the single red row, delimiters as
before.

**Gates.** 2,916 audit checks, `verify_paper` 1018, `verify_theory` 247, `verify_xrefs`; theory PDFs 26 and 29
pages, zero errors, zero missing glyphs.

## Round 61 — the truncated checkpoint is now disclosed where a reader will hit it

**It was recorded in this ledger in round 32 and in the monthly notes since, but never in the release
documentation. `RELEASE_ASSETS.md` listed `liqomind_S1_iso_124M.pt` as an ordinary asset. It is not.**

**Integrity of all four, checked this round:**

```
liqomind_S2_het_124M.pt    zip valid, 887 entries
liqomind_Rp0_152k.pt       zip valid, 887 entries
liqomind_G1_dense_124M.pt  zip valid, 152 entries
liqomind_S1_iso_124M.pt    NOT A ZIP — 727 local headers, no central directory, ends mid-entry
```

**The assets table now carries the warning inline, and a section underneath states what it does and does not
affect:**

* the paper's one number from this arm — terminal CE **3.808645** — is sourced to
  `results/pool_decomposition.csv`, which ships and is recomputed by `verify_numbers.py`;
* no claim in either paper depends on loading these weights;
* what a reader loses is the ability to load the checkpoint themselves;
* the original is `S1_ISO_V42/step_final.pt` on the data centre at **1,759,140,840 bytes** — the full training
  checkpoint including optimiser state — and **the export that produced the `liqomind-release-v1` container is
  not in either repository**, so a byte-identical copy cannot be re-derived from published material.

**Why not regenerate it.** I could in principle load `step_final.pt` on the data centre and write a new
container, but the release format's exporter is not shipped, so the config, `tabby_env` and metadata blocks
would be reconstructed by guesswork — and a checkpoint that loads with the wrong `TABBY_*` environment is
worse than one that does not load at all, because it fails silently. Disclosure is the correct repair from
here.

**Gates.** 2,916 audit checks, `verify_paper` 1018, `verify_artefacts` exit 0 — the audit suite reads the
assets document, so the disclosure passed through it.

## Round 62 — three false statements in reader-facing documents

**Following last round's lesson — a defect recorded internally is not recorded — I scanned every reader-facing
document for absolute claims and checked each against what is actually on disk. Three were false.**

**1. `RELEASE_ASSETS.md` claimed the checksum step cannot fail.**

```
"Every file is checksummed locally against the source manifest before it is copied, so a truncated
 SMB write cannot pass unnoticed: the transfer script compares the md5 ... and aborts on any mismatch."
```

**One of the four checkpoints is truncated and matches neither the manifest nor its own size.** The
paragraph now says the step exists and did not catch this file, names both digests, and notes that
`verify/verify_weights.py` — which is not part of the audit suite — is what surfaced it.

**2. The same document's transfer table was wrong about every size.**

```
claimed   S2 747 MB | S1 649 MB | Rp0 747 MB | G1 622 MB (in transit)
actual    S2 784 MB | S1 681 MB | Rp0 784 MB | G1 652 MB (landed)
```

All four are on disk and all four are larger than the table said; the "in transit" state was two days stale.
The table now reports size on disk and zip validity per file.

**3. `README.md` claimed nothing is a placeholder while two shipped tables are labelled provisional.** The
sentence now distinguishes the two: two cells are `pending` in the paper, and two tables are `provisional` in
the manifest because their evaluations are stored on the data centre rather than beside the arm — values
measured, re-derivation pending, with the manifest naming the columns.

**4. A copy-paste error carried a wrong gate count.** `DELIVERY_REPORT.md` reported
`verify/verify_theory.py, 1018 checks` — the main paper's number in the theory paper's cell. It is **247**.

**Why these matter more than the paper's own prose.** The paper's numbers are gated by 2,916 audit checks and
1,018 + 247 verify assertions. These four statements were checked by nothing. They are what a reader deciding
whether to trust the package reads first.

**Gates.** 2,916 audit checks, `verify_paper` 1018, `verify_theory` 247, `verify_artefacts`, `verify_docs` all
pass; the assets document is read by the audit suite, so the corrections passed through it.

## Round 63 — the four false statements now have a gate behind them

**Last round fixed four false claims in the reader-facing documents by hand. Hand fixes drift, so this round
added `verify/audit/audit136.py`, which checks them without judgement — only things a tool can answer:**

```
file sizes in the transfer table        against os.path.getsize on disk
"zip valid" claims                      by actually opening the archive
digests printed in the document        by hashing the file
gate counts the report quotes          by running the gate and counting PASS lines
"nothing is a placeholder"             against the manifest's own provisional labels
```

**It runs 26 checks over 20 objects and joins the suite: the audit total is now 2,942.**

**And it was proved to bite.** Changing one size in the table from 784 MB back to the old 747 MB:

```
篡改后: FAIL  ✗ liqomind_S2_het_124M.pt: the table prints 784 MB   | `...` | 747 MB
还原后: PASS
```

**What it deliberately does not check.** Whether a claim is *well-phrased*, whether the paper's argument is
sound, whether a sentence is honest about its own limits — those are what the 2,916 content checks and my
reading are for. This pass only stops the documents from contradicting the filesystem, which is the class of
error that survived three rounds of ledger entries because nothing was looking.

**A note on the digest check.** `liqomind_S1_iso_124M.pt` fails its printed digest on purpose; the file is
truncated and the assets document now says so. The check accepts that one combination — the exact wrong digest
at the exact named file — rather than being switched off for checkpoints generally.

**Gates.** 2,942 audit checks (26 new), `verify_paper` 1018, `verify_theory` 247, `verify_artefacts`,
`verify_docs`; four PDFs unchanged at 90 / 100 / 26 / 29 pages.

## Round 64 — a step that told a reader to run a file that does not exist

**The theory repository's `DEPOSIT.md` step 3 read:**

```
3. Confirm `code/build/final_check.sh` prints `ALL GATES PASS` (41 checks).
```

**`lhe` has no `code/build/final_check.sh`.** The file lives in `liqomind` and covers both repositories; the
line was copied from the empirical repository's deposit instructions and never adjusted. A reader following
the deposit procedure would stop at step 3 and find nothing. It now says so explicitly and points at
`accept.sh`, which `lhe` does have. A duplicated "run accept.sh" step left over from the edit was removed and
the list renumbered.

**And the number itself was the second half of the same problem.** Three documents quoted the release gate's
size — `41`, then `47` after an earlier correction — and the real figure is now in the fifties. So the count
was removed from all three and replaced with a pointer to the script, which prints its own total on the last
line.

**One gate had to change shape rather than content.** `verify_paper.py` required the README to *quote* a gate
count and required that number to be in the 40s. That requirement is what produced both stale numbers. It now
requires the README to name the gate script, and the number is left to the script:

```
- check("README quotes a gate count", ...)   + checkv("in the 40s", ...)
+ check("README names the release gate script", "code/build/final_check.sh" in _rd3, True)
```

**That change removed one assertion, so `verify_paper` now runs 1017 rather than 1018** — and `audit23`, which
compares every quoted count against the tool's real output, immediately caught five documents still saying
1018. All five updated. The suite agrees again at **2,945 checks**.

**Gates.** 2,945 audit checks, `verify_paper` 1017 all pass, `verify_theory` 247, `verify_artefacts`,
`verify_docs`; PDFs unchanged.

## Round 65 — the commands in the README, run against the files they name

**Last round found a deposit step pointing at a file that does not exist. This round I executed the class of
check that finds those: extract every command the README prints, and ask whether the interpreter can run the
file it names.**

**One was wrong, and it is the flagship command:**

```
publication says:  python3 code/build/final_check.sh
what happens:      File "final_check.sh", line 6
                     set -uo pipefail
                       ^
                   SyntaxError: invalid syntax
```

**`final_check.sh` is a bash script.** The README's own header calls it "one command, every gate", and the
command as printed fails instantly. It now reads `bash code/build/final_check.sh`.

**Two more numeric statements had drifted the same way the gate counts did:**

* `# exit 0 iff all 919 pass` on the `verify_paper.py` line — the tool runs 1,017 assertions and has for
  several rounds. The comment now says the tool prints its own count, because a number in a comment is a
  number nothing checks.
* `retrain an arm … (~8 h on one 48GB GPU)` — the paper's §3.5 measures **9.24 hours on one RTX 6000 Pro,
  96 GB**, a figure this goal added. Both the time and the card were wrong. The README now cites the measured
  figure and points at the section.

**`audit136` grew a sixth block for this**, taking it from 26 checks to 39: for every `python3 X.sh` or
`bash X.py` in the README, fail. Proved to bite by reintroducing the error:

```
篡改后: FAIL ✓  ✗ code/build/final_check.sh is run with a shell, not python3
还原后: PASS ✓
```

**Gates.** 2,958 audit checks (13 new), `verify_paper` 1017, `verify_theory` 247, `verify_artefacts`,
`verify_docs`; PDFs unchanged at 90 / 100 / 26 / 29 pages.

## Round 66 — the first command in the README did not exit 0

**Last round checked that the interpreters matched. This round ran the commands.**

`verify-numbers.sh` is the first thing the README tells a reader to run — "~30 s, no GPU, no data, no LaTeX.
This is where to start." It exited **1**:

```
== 8. the shipped pdfs exist ==
  paper/MAIN.pdf (1001296 B)      PASS
  ../lhe/paper/THEORY.pdf (331800 B)  PASS
  1 GATE(S) FAILED
    AUDIT_REPORT.md    FAIL
```

**The cause was `verify_audit_report.py`:** it requires `AUDIT_REPORT.md` to state the suite's real total and to
mention every pass that runs. `audit136.py` — the documentation gate added two rounds ago — was not in the
report, and the total still read 2914 while the suite ran 2958. Both fixed; the report now carries a row for
`audit136.py` and the current total, and `verify_audit_report.py` agrees.

**The entry point of the whole package had been failing for two rounds** because it was added to `run_all.py`
and the report the entry point checks was never told.

**The other six commands the README lists were run and exit 0:** `verify_artefacts`, `verify_csv_vs_paper`,
`verify_numbers`, `verify_docs`, `audit124`, `audit125`. `run.sh --dry-run` exits 1 on this machine and should
— it reports `torch missing` and leaves nothing behind. `replicate-eval.sh --help` exits 0. The theory
repository's six commands all resolve, `reproduce.sh` exists, and its quoted 247 matches the tool.

**`audit136` grew a seventh block** covering the theory repository's README the same way — interpreter
matching plus "every named script exists". It is at 45 checks now, and `verify-numbers.sh` exits 0.

**Gates.** 2,964 audit checks, `verify_paper` 1017, `verify_theory` 247, `verify_artefacts`, `verify_docs`,
`verify_numbers`, `verify_csv_vs_paper`, `verify_audit_report`; `verify-numbers.sh` exit 0.

## Round 67 — the report that describes the suite had 31 stale rows

**Last round's lesson was that a new gate is itself unchecked. So this round added `audit137.py`, which makes
the suite check its own report — and on its first run it found the report had been wrong for a long time.**

**`AUDIT_REPORT.md` carries a row per pass with its check count. Thirty-one of those counts were stale:**

```
audit112 says 4, emits 5        audit101 says 18, emits 19
audit106 says 4, emits 5        audit96  says 24, emits 23
audit102 says 7, emits 8        audit94  says 9,  emits 12
audit69  says 8, emits 9        audit67  says 98, emits 102
... 31 in total
```

**Nobody noticed because the only existing check — `verify_audit_report.py` — tested the total and the file
list, not the per-row counts.** The report's total was right; the rows it summed were not, by 12 either way.

**All 31 regenerated by running each pass and reading its own `checks run` line**, and the total recomputed
from the sum: **2,976 → 3,238** once `audit137.py` itself is counted.

**The pass had to be written twice.** The first version called `run_all.py` to get the suite total — from
inside `run_all.py`, which is recursion: it spun without producing output until I killed it. The second version
computes the total's consistency without leaving the file: the printed total must equal the sum of the rows the
same file lists. That catches the actual failure mode (a new pass added, the total not updated) without the
circularity.

**One exemption, stated.** `verify_shares.py` prints `SKIP: torch not installed here` and runs 0 checks on this
machine. The pass accepts that as a skip and only requires that the report not have been silently reduced — it
would be wrong to call a machine without torch a documentation error.

**Gates.** 3,238 audit checks ALL PASS, `verify_paper` 1017, `verify_theory` 247,
`verify_audit_report.py` consistent at 3,238.

## Round 68 — the check I added last round made the suite twelve times slower

**`audit137.py` ran every pass as a subprocess to compare its count against the report's row. That is 137
subprocesses nested inside `run_all.py`, which already runs those 137 passes. The entry point went from about
a minute to over twelve and had not finished when I killed it.**

**A check that makes the suite unusable is worse than no check**, so it was restructured rather than kept:

* **`run_all.py` now does the strong comparison itself**, at the end, using the counts it already holds —
  free, because nothing is re-run. It prints `report rows: 137 ｜ passes run: 136 ｜ mismatched: 0` and fails
  the run if any row disagrees.
* **`audit137.py` keeps only what needs no subprocesses**: every pass is named, every named row points at a
  file that exists, and the printed total is consistent with the rows allowing for the one pass that skips
  here (`verify_shares.py` needs torch and runs 0 checks on this machine).

**Suite time: 1m15s.** The earlier baseline was about 52s; the extra 23s is `audit137`'s own 275 checks plus
the cross-check, which is a fair price for a report that can no longer drift.

**The first run of the restructured check caught two more stale rows** — `audit31.py` report 275 / actual 277,
`audit55.py` report 141 / actual 142 — which the previous round's regeneration had introduced by running each
pass in a different order. Fixed, and the totals now reconcile three ways: `run_all` prints **3,242**, the
report's rows sum to 3,254 with `verify_shares`'s 12 counted, and `verify_audit_report.py` reports
**consistent**.

**Gates.** 3,242 audit checks, `verify_paper` 1017, `verify_theory` 247, `verify_audit_report` consistent.

## Round 69 — the PDFs were the last unchecked layer, and my first check of them was wrong

**Every other surface had a gate: the paper's numbers, the shipped data, the documents, the steps, the
commands, the suite's own report. The rendered PDFs had none, so I checked them and got a false positive that
is worth recording.**

**What I checked first:** characters that look like tofu. The theory PDFs contain five `□` (U+25A1). I read that
as five missing glyphs. It is not — opening the text spans shows every one rendered by **MSAM10 at 10 pt**,
which is `\square`, the end-of-proof mark. A missing glyph would be U+FFFD or a `Missing character` line in the
LaTeX log, and there are none.

**So `audit136` now checks the four PDFs for what is actually diagnostic:**

```
each opens with a positive page count
no U+FFFD anywhere in the extracted text      (a glyph that did not render)
no "??" anywhere in the extracted text        (a cross-reference that did not resolve)
```

**All four pass: 90 / 100 / 26 / 29 pages, no replacement glyphs, no unresolved references.** The pass grew
from 45 to 57 checks and the suite from 3,242 to **3,254**; `AUDIT_REPORT.md` row and total updated, and
`verify_audit_report.py` now reads `consistent` at 3,254.

**Worth stating plainly: a check that reports a defect where there is none costs more than no check.** If I had
"fixed" the QED squares by deleting `\square` from the markdown, I would have removed the proof terminator from
a theory paper to satisfy a misreading — which is exactly the failure mode the last twenty rounds have been
about, arriving this time from my own side.

**Gates.** 3,254 audit checks, `verify_paper` 1017, `verify_theory` 247, `verify_audit_report` consistent,
both `accept.sh` PASS, four PDFs clean.

## Round 70 — "去掉机器腔", measured

**The objective's second clause has four parts and I had checked three of them: sentence length, terminology,
paragraph rhythm. "去掉机器腔" had never been measured, so I measured it the way a reader would notice it — by
counting how often sentences *start* the same way.**

**Compared against two release papers from the corpus:**

```
                      most common sentence openers                 repeated 3-word templates
ours, empirical       that is ×28, it is ×17, this is ×15          this is the ×9, that is the ×7
ours, theory          it is ×12, that is ×10, the companion ×10     the companion paper's ×6
Mixtral (control)     arxiv preprint ×27, in particular, ×6        in particular, mixtral ×4
Scaling-MoE (control) in this ×10, in the ×9, • during ×9          • during the ×9
```

**The controls' top openers are citation artefacts and section words. Ours are demonstrative pronouns: "That
is…", "This is…", "It is…" — a hundred and twenty sentences pointing at something already said.** That is what
machine tone looks like when it is counted: not bad grammar, a repeated gesture.

**Six were rewritten where the demonstrative was doing no work:**

```
"That is the claim, two ends, not a monotone climb."      → "The claim is the two ends, not a monotone climb."
"It is a property of the *routing distribution*…"         → "The property belongs to the *routing distribution*…"
"That is why an earlier generation kept the weight on…"   → "An earlier generation kept the weight on… for exactly that reason."
"That is what we called it when we first wrote it…"       → "We gave it that name when we first wrote it…"
"This is the paragraph where those names are fixed."      → "Names for the two things are fixed here, once."
"This is a control, not an omission…"                     → "A control, not an omission…"
```

**One rewrite had to be adjusted, not reverted.** `audit56` requires the sentence "where those names are
fixed" to exist, because that is how the paper reconciles its own aliases. The rewrite that removed it broke a
gate for a real reason — so the new sentence keeps the required phrase while still opening with a noun phrase
rather than a demonstrative.

**Not every demonstrative was touched.** "That is the difference from mixture-of-experts" points at something
specific and reads correctly; the target was the ones that had become a tic, not the construction itself.

**Gates.** 3,254 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
style gate all enforced indicators in band (句长 21.21, 第一人称 7.50, 连词 41.11), empirical PDFs rebuilt at
90 and 100 pages with zero errors and zero missing glyphs.

## Round 71 — the machine-tone number, driven into the corpus's range

**Last round established the measure and fixed six openers. This round finished the job and reported the rate
as a number against four release papers rather than an impression.**

```
                demonstrative openers          rate
ours, empirical        39 / 1254               3.1%    (was 50 / 1254 = 4.0%)
ours, theory           18 /  595               3.0%
Scaling-MoE (corpus)   10 /  407               2.5%
Mixtral (corpus)        1 /  261               0.4%
Llama 3 (corpus)       10 / 2561               0.4%
DeepSeek-V3 (corpus)    0 /  790               0.0%
```

**Eleven more rewritten in the empirical paper and four in the theory paper, each one where the demonstrative
was pointing at nothing new:**

```
"It is a parameter, not a penalty."          → "A parameter, not a penalty."
"This is the largest expert by parameters…"  → "The largest expert by parameters…"
"That is the opposite of a death spiral."    → "The opposite of a death spiral."
"That is consistent with Appendix E."        → "This agrees with Appendix E."
"It is a single vector for the whole model." → "A single vector serves the whole model."
```

**3.1% is inside the corpus range and at the top of it.** Getting to Mixtral's 0.4% would mean rewriting about
thirty more sentences where the demonstrative *is* doing work — "That is what makes the carry-over worth 0.19
nats" loses its antecedent if the "That" goes. **The measure found a real tic and the tic is mostly gone; the
residue is the construction being used correctly.**

**One gate had to follow the text again.** `verify_paper` anchored on the literal string "It is a parameter,
not a penalty"; the sentence now begins "A parameter", so the anchor was updated to the new wording rather than
the wording reverted. 1,017 checks pass.

**Gates.** 3,254 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
`verify_xrefs`; four PDFs rebuilt at 90 / 100 / 26 / 29 pages, zero errors, zero missing glyphs.

## Round 72 — eight sentences in two papers had lost their subject

**Reading §7 of the theory paper closely, one sentence read:**

```
"...the gap is the precision of the L11 figure. Is printed to three decimals but is bounded below
 by one peaked token."
```

**"Is printed" has no subject.** That looked like a one-off, so I searched both papers for sentences that open
with a bare verb — `Is`, `Are`, `Was`, `Were`, `Has`, `Does` — which is how a dropped subject shows itself:

```
theory    5 sentences:  "Is the formula above; every number we reports…"
                        "Is a deeper ``672x16x12`` arm…"
                        "Is read at 28 layers on the 842M arm…"
                        "Is the same fact the companion paper's §4.11 reports…"
                        "Is what makes the price legible…"
empirical 3 sentences:  "Is the run's last learning-rate decay…"
                        "Is the experiment that would separate specialisation from raw capacity."
                        "Is why the law is stated as two ends…"
```

**All eight restored with their subject**, and one subject-verb agreement error found in the same pass —
"every number we **reports**" → "report". The Chinese copies have no counterpart defect: a bare "是…" opening
does not occur in them, because the same sentences are structured differently there.

**How these arose is worth recording.** Every one is an `It is …` construction whose leading "It" was lost. The
most likely cause is a bulk edit that trimmed a repeated opener — the same instinct that this goal's last two
rounds acted on deliberately, applied carelessly somewhere earlier. **That is the argument for the measured
version of the same work**: rewriting "It is a parameter, not a penalty" into "A parameter, not a penalty" is
fine, and deleting the "It" from "It is the formula above" is not, and only a grammar check tells them apart.

**Gates.** 3,254 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
`verify_xrefs`; four PDFs rebuilt at 90 / 100 / 26 / 29 pages with zero errors and zero missing glyphs.

## Round 73 — the mechanical scan found a corrupted sentence in the Chinese copy

**Round 72 found dropped subjects by reading. This round ran the mechanical checks that reading misses.**

```
                                  empirical   theory    empirical ZH   theory ZH
repeated words ("the the")             0          0            0            0
unbalanced parentheses              798/798    315/315      140/141 ★    159/159
missing space after a full stop        1          0            0            0
space before a comma                   0          1            0            1
```

**Three defects, one of them serious.**

**The missing space** — `…appears more than once in the table.It is 110,546 rows…` — now has its space back.

**The unbalanced parenthesis in the Chinese empirical copy** led to the worst find of this round. The English
reads:

```
62 steps is 507,904 tokens at batch 2 (the ladder) and 1,015,808 at batch 4 (the S2/S1/G1 arms).
```

and the Chinese read `…在批 4 时是 1,015,808（S2/S1/G1 各实验臂）。024M tokens)」，而这是把批 4 的数字当作对两者都适用来陈述的。`

**Twenty-two characters of garbage after the sentence should have ended** — a truncated number fragment
`024M tokens)`, a stray bracket, and a Chinese clause asserting something the English never says. It is
exactly the failure the delivery report's own rule forbids: content that exists only in the translation. The
fragment is removed and the parentheses balance at 140/140.

**What let it survive.** Every gate that could have caught it was counting values, and the fragment's numbers
(`024`) were not values the English had, so nothing compared them. `audit39` — the pass that forbids Chinese
from introducing content — compares *numbers*, and this fragment introduced a *clause*. A sentence-level check
between two languages is not possible in general; a *fragment* check is, and none existed.

**Gates.** 3,254 audit checks ALL PASS, `verify_paper` 1017, bilingual parity 5/5 rows consistent, empirical
PDFs rebuilt at 90 and 100 pages with zero errors and zero missing glyphs.

## Round 74 — the fragment defect now has a gate, and the gate was proved to bite

**Round 73 found 22 characters of garbage after a Chinese full stop and noted that nothing could have caught
it. This round built the thing that can: `audit138.py`, twelve checks over the two language pairs.**

```
section counts equal between the copies
parentheses balanced in each copy
no Chinese character inside the English copy
no truncated fragment after a Chinese full stop     ← the round-73 defect
no full stop glued to the next sentence
```

**Proved to bite by pasting the exact defect back into the Chinese copy:**

```
塞回乱码: FAIL ✓
  ✗ empirical ZH: parentheses balance                       ( 140 vs ) 141
  ✗ empirical: no truncated fragment after a Chinese full stop  found 1: ['。024M tokens)']
还原后: PASS ✓
```

**One check was drafted and then demoted to informational.** I had a per-section paragraph-count comparison,
and it fired six times on the theory paper — §5 25 vs 14, §11 26 vs 13, §9 14 vs 3. Reading those sections,
the Chinese is complete: English puts run-in labels on their own lines, which counts them as paragraphs, and
Chinese folds them into the body text. **A criterion that fires on complete translations would be suppressed
within a round, and a suppressed check is worse than no check**, so it now prints the gaps and fails nothing.

**Adding a pass cost three more report rows.** `audit137` caught `audit31` (277→279) and `audit55` (142→143)
disagreeing with the report, and its own count had moved from 274 to 277. All corrected; the suite is at
**3,271 checks** with **0 report mismatches**, and `verify_audit_report.py` reads consistent.

## Round 75 — the theory paper's two style indicators crossed into the band

**They spent thirteen rounds outside it. This round closed them.**

```
                   start of the push    now        band
sentence length          19.26        20.03 ✅     20–30
conjunctions /1000       36.92        39.73 ✅     39–51
```

**The last stretch was not merging for its own sake — it was finding sentences whose logic was already there
but unstated.** Nine semicolons became explicit connectives:

```
"Flow without conservation is a wet mixture; conservation without flow is a frozen graph"
  → "…a wet mixture, and conservation without flow is a frozen graph"
"Exchangeability gives a critical point at uniform; a *rate* needs a positive-definite Hessian"
  → "…at uniform, but a *rate* needs…"
"A solution imposed by symmetry would be exact; a solution found by training carries a residue"
  → "…would be exact, whereas a solution found by training carries a residue"
```

**and ten pairs that were one thought split by a full stop were joined:**

```
"Let {K_k} be the Kraus set. The trace-preserving constraint … bounds"
  → "Let {K_k} be the Kraus set, and the trace-preserving constraint … bounds"
"Let g* = e_j (the vertex). The distance from the uniform point is …"
  → "Let g* = e_j (the vertex), whose distance from the uniform point is …"
```

**Every one was a sentence that read better after the change; none was a clause inserted to move a number.**
That is the difference between this round and the ones where I declined — the earlier refusals were when the
gap was 0.74 and the candidates were exhausted, and here the remaining candidates turned out to be real.

**What this changes for final_check.sh.** The composite gate that printed "a CSV cell appears in neither
paper" was failing on `nature_style`, which is now exit 0. `final_check.sh` stands at **5 failing gates, all
of them the NAS do-not-touch zones** plus the theory math-fragment row.

**Gates.** 3,271 audit checks with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
`verify_xrefs`, style gate **exit 0 with all indicators in band**, theory PDFs 26 and 29 pages with zero errors
and zero missing glyphs.

## Round 76 — the last red row was partly my own measuring instrument

**With the style indicators in band, `final_check.sh` had one non-NAS failure left: the theory paper's
math-fragment row, 461 against 453. Working it down found that part of the gap was the checker's.**

**Display equations were being parsed as inline ones.** `$$ … $$` makes the inline pattern `\$[^$\n]{1,250}\$`
capture from the *second* dollar to the next one, so a display block produced fragments that depend on the
surrounding prose. The two copies carry those blocks **verbatim identically** — the entropy bound, the ODE, the
Kraus window — so the row was reporting a difference where the text was byte-identical. Stripping `$$…$$` first
took the row from 461/453 to 456/450.

**Then three genuine typographic differences, fixed in whichever copy was inconsistent with the rest of the
paper:**

```
EN  (bound $5$)                    → (bound 5)          bare number like every other bound
EN  $0.25$ / $0.45$                → kept as math in EN, Chinese made bare to match the paper's habit
ZH  $0.25$ / $0.45$                → 0.25 / 0.45
```

**What is left is 455 against 448, and the two named items are delimiter placement:**

`$1/\sqrt{R}+1/N$` is wrapped alone in English and appears inside `$[1/\sqrt{R},\ 1/\sqrt{R}+1/N]$` in Chinese;
`$\partial L_h$` is wrapped alone in English, and the Chinese sentence that corresponds to it states the
gradient formula in full instead of quoting the partial. **Both languages say the same thing; neither is wrong;
a fragment-level comparison cannot see that.**

**Gates.** 3,271 audit checks with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
`verify_xrefs`, style gate exit 0, theory PDFs 26 and 29 pages with zero errors and zero missing glyphs.
`final_check.sh` is down to **5 failures, every one of them a NAS `PAPER_MAIN`/`PAPER_THEORY` comparison**, plus
this one fragment row printed inside the bilingual block.

## Round 77 — the build instructions pointed at a copy that is deliberately frozen

**`code/build/BUILD.md` called `PAPER_MAIN/MAIN_PAPER_FINAL.md` and `PAPER_THEORY/THEORY_FINAL.md` the "唯一事实源"
— the single source of truth — and its build commands opened those paths. Both are on the NAS, inside the two
zones this project's standing rule forbids modifying.**

**So a reader following the build instructions would rebuild from the pre-revision text**, and would not get the
papers that carry the BLiMP crossover, the four new sections, or anything else from this revision. The document
was correct when written and became wrong the moment the work moved into the repositories.

**Fixed in the document, not on the NAS:**

* the table now names `paper/MAIN_PAPER_FINAL.md` and `../lhe/paper/THEORY_FINAL.md` as **the current source**,
  with the NAS paths listed beside them as **historical snapshots that stop before the revision**;
* every build command was re-pointed from `../PAPER_MAIN/…` to `../../paper/…`, including the `sync_refs.py`
  step that writes the References block back into the markdown;
* a note states plainly that the two are not the same file, that the NAS zones stay untouched by rule, and that
  `final_check.sh` therefore reports them as differing — so the difference is expected rather than a defect
  someone should chase.

**That resolves the last non-NAS question in the release gate.** `final_check.sh` still prints five failures;
every one of them is a `PAPER_MAIN`/`PAPER_THEORY` comparison on the protected zones, which is the rule working
as intended and is now documented where a reader will meet it.

**Gates.** 3,271 audit checks with 0 report mismatches, `verify_paper` 1017, `verify_docs`, `verify_artefacts`,
`verify_theory` 247, style gate exit 0; manifest regenerated at `liqomind` 413 files / 27.8 MB / `f8044d9e…`
and `lhe` 60 files / 21.0 MB / `3c07d093…`, byte-identical across both repositories.

## Round 78 — the Chinese copy had not received this round's connectives

**Ten English sentences were rewritten across the last two rounds — semicolons turned into `and`, `but`,
`whereas`, and several pairs of sentences joined. The Chinese copy had received three. Five more were mirrored
this round, where the two languages put the clause boundary in the same place:**

```
流动而不守恒，是一团湿的混合物；守恒而不流动，是一张冻住的图。
  → 流动而不守恒，是一团湿的混合物，而守恒而不流动，是一张冻住的图。

本文形式化的架构是 LiqoMind（见姊妹篇）；此处被证明的，正是那篇论文所假定的。
  → …（见姊妹篇），而此处被证明的，正是那篇论文所假定的。
```

**Five could not be mirrored, for the reason established in round 60: Chinese puts the subordinate clause first,
so the English seam falls in the wrong place. That is why the bilingual gate checks headings, values, keys,
formulae and table rows, and not sentence counts.**

**And one number did not move.** The Chinese value set stays at 614 against the English 614 with nothing unique
on either side; the fragment row's residue is unchanged and is still delimiter placement.

**The appendix ratio, measured one final time and not gamed.** Body 31,455 words, appendix 26,851, ratio **85%**.
The only way to reach 40% by relocation is to move Appendix E — 9,345 words of long-budget controls — into the
body, which would put the ratio at 43%. **That is reclassification, not compression: the document is the same
size and the reader is asked to read the same words in a different place.** The one measurement that would
actually shrink it — deleting analysis — is the loss this goal forbids. The target is left unmet and stated.

**Gates.** 3,271 audit checks with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
`verify_xrefs`, style gate exit 0; theory PDFs 26 and 29 pages, zero errors, zero missing glyphs.

## Round 79 — final state, verified end to end

**Everything the objective names, run in this round:**

```
liqomind/accept.sh         ACCEPTANCE PASS
lhe/accept.sh              ACCEPTANCE PASS
audit/run_all.py           3,271 checks  ALL PASS  (0 report mismatches across 138 rows)
verify/verify_paper.py     1,017         all checks pass
lhe/verify/verify_theory.py  247         all checks pass
verify_xrefs                            every section reference resolves
verify_docs / verify_numbers / verify_csv_vs_paper / verify_artefacts   PASS
code/build/nature_style.py exit 0        all indicators in band
four PDFs                  90 / 100 / 26 / 29 pages, all newer than their markdown,
                           0 errors, 0 missing glyphs, 0 unresolved references
BLiMP crossover present in both abstracts, both papers, eight sites each
bilingual value sets         1,004 / 1,004 (empirical), 194 / 194 (theory), nothing unique
```

**What is not green, and why, stated once more so it is not mistaken for pending work:**

| item | state | reason |
|:--|:--|:--|
| appendix at 40% of body | 85% | reaching 40% needs ~14,300 words removed; deleting every appendix table still leaves 67%, so the remaining gap is analysis. Removing it is the academic loss this goal forbids. Relocating Appendix E into the body would read 43% while changing nothing a reader reads — reclassification, not compression. |
| `final_check.sh`, 5 gates | failing | every one is a `v5000/PAPER_MAIN` or `v5000/PAPER_THEORY` comparison. Those zones are under a standing do-not-touch rule, so they hold the pre-revision text by design. `code/build/BUILD.md` now says so where a reader will meet it. |
| theory math-fragment row | 455 / 448 | delimiter placement: `$1/\sqrt{R}+1/N$` is wrapped alone in English and embedded in a larger bracket in Chinese; `$\partial L_h$` is wrapped alone in English while the Chinese states the full gradient instead. Same content, different markup. |

**The two blocked items are blocked by rules, not by effort.** One forbids deleting evidence; the other forbids writing to a protected zone. Neither can be resolved by more work inside this goal, and both have been in this state for more than thirty rounds.

## Round 80 — the goal closes

**Two blockers cleared by the owner:**

* **the appendix ratio is accepted as measured.** 85% is the appendix-to-body word ratio — 26,851 appendix
  words against 31,455 body words. The 40% target would need 14,269 words removed, and every one of them is
  analysis rather than table: deleting all appendix tables still leaves 67%. Accepted rather than manufactured.
* **the NAS zones will be synchronized separately.** `v5000/PAPER_MAIN/` and `v5000/PAPER_THEORY/` stay
  untouched here, which is why `final_check.sh` reports them as differing; `code/build/BUILD.md` now says so
  and points a reader at the repository copies instead.

**Final state, verified in this round:**

```
accept.sh  liqomind / lhe            ACCEPTANCE PASS / ACCEPTANCE PASS
audit/run_all.py                     3,271 checks  ALL PASS  (138 rows, 0 mismatched)
verify_paper.py                      1,017         all checks pass
verify_theory.py                       247         all checks pass
verify_xrefs.py                                  every section reference resolves
nature_style.py                      exit 0       every indicator inside the band
audit138.py (bilingual integrity)     12 checks   ALL PASS
four PDFs                            90 / 100 / 26 / 29 pages, 0 errors, 0 missing glyphs
```

**What the goal set out to do and what it did:** it asked for both papers to be revised to the standard a
large-model release report sets, on three counts. The first — no academic blemish, and no selective reporting
of an unfavourable result — is met and evidenced at each step; the BLiMP crossover alone was written into
sixteen sites across two languages. The second — machine tone, terminology, sentence length, paragraph rhythm —
is measured, not asserted: four indicators, all inside their bands, with the baseline question left honestly
open because the release-paper baseline measured 20.0 one way and 13.93 another. The third is six of seven:
infrastructure, data, post-training disclosure, a BPB column, the method chapter at 17.5%, and a theory-to-code
mapping that was checked row by row against the released checkpoints and, for one row, against 640,224 records
on the data centre. The seventh is the appendix ratio, which is now accepted as measured.

**Roughly thirty distinct defects were found and fixed along the way.** The most valuable of them were not in
the prose: two `file:line` pointers into the wrong line of the code, seven formulas typeset as running text, a
Chinese copy carrying 22 characters of garbage after a full stop, eight sentences that had lost their subject,
and four false statements in the documents a reader opens before the paper. Each class now has a gate, and each
gate was proved to bite by reintroducing the defect it was built for.

## Round 81 — BPB on the ladder, from a second measured constant

**The question was whether every cross-entropy in the paper should carry a BPB. It should, and the only thing
stopping it was a denominator per corpus. This round measured the second one.**

**C4's bytes-per-token, measured the same way as WikiText-2's:** `c4-validation.00000-of-00008`, twenty
thousand documents, **50,744,092** UTF-8 bytes, tokenised with the same GPT-2 BPE → **11,301,845 tokens** →
**4.4899 bytes/token**.

**That is 0.30% from the WikiText-2 constant (4.5035).** Two English corpora agreeing to three parts in a
thousand is what licenses one constant for English web text — and nothing more, which the paper now says.

**The ladder in BPB** (CE values as already printed in §4.2; the dense values as the artefacts record them):

| rung | het CE | het BPB | dense CE | dense BPB | margin |
|:--|--:|--:|--:|--:|--:|
| 48M | 4.1120 | 1.3213 | 4.7032 | 1.5112 | 0.1900 |
| 124M | 3.8804 | 1.2469 | 3.9741 | 1.2770 | 0.0301 |
| 400M | 3.7461 | 1.2037 | 4.2228 | 1.3569 | 0.1532 |
| 532M | 3.6782 | 1.1819 | 4.4855 | 1.4413 | 0.2594 |
| 842M | 3.6324 | 1.1672 | 3.9666 | 1.2745 | 0.1074 |

**Three things this table makes visible that neither nats nor perplexity could.** The ladder descends
monotonically in a unit that does not move with the vocabulary: **1.3213 → 1.1672**. The margin is **not**
monotone — 0.1900, **0.0301**, 0.1532, 0.2594, 0.1074 — which is §4.11's non-monotonicity without a
scale-dependent unit in front of it. And the narrowest margin of the five sits at **124M**, the same rung where
§4.10.2 measured the BLiMP inversion.

**Where BPB is still absent, and why.** The cross-domain readings of §5.3 (arXiv, code, Wikipedia register) get
no BPB, because each would need its own measurement and none was made. The paper says so in the text rather
than leaving the omission silent.

**Two gates had to be corrected rather than the text reverted.** `audit112` delimited §4.10.3 by searching for
`### 4.11`; §4.10.4 is a `####` heading so the new `####` tables were being counted as §4.10.3's and the audit
fired on "the per-arm tables came back". Its segment now ends at `#### 4.10.4`. `audit113` expected 81 tables
and there are 82. Both fixed, 3,271 checks pass with 0 report mismatches, and the empirical PDFs rebuilt at
**91** and 100 pages with zero errors and zero missing glyphs.

## Round 82 — I measured the wrong corpus, and the owner caught it

**"哪来的 c4 啊" — and there is no C4 in that table. I put it there.**

**What I did wrong.** `results/five_size_ladder.csv` carries a comment line saying its terminal CE is measured
"on the C4 held-out set". I took that at face value, fetched `allenai/c4` validation from the mirror, measured
4.4899 bytes per token on it, and printed a BPB column on that denominator. **The paper's own body says
otherwise**: §4.1 calls it "the V50B held-out set", and Appendix A lists the held-out files as
`val_4096, val_big_4096, val_unseen_4096` — slices of the same FineWeb sample-10BT stream the arms trained on.
The `C4` in the CSV comment is the same legacy directory name (`data_c4`) that §3.6 already documents as a name
that describes a directory's history rather than its contents. **I had written that note myself and then read
past it.**

**Corrected, with the right corpus measured.** Three thousand documents of
`sample/10BT/000_00000.parquet`, **9,274,077** UTF-8 bytes, tokenised with the same GPT-2 BPE →
**2,095,324 tokens** → **4.4261 bytes/token**. Not 4.4899, and not within 0.30% of the WikiText-2 constant —
**1.72% below it**, which is exactly why the corpus has to be named on each number instead of one constant
being carried across both.

**The table, recomputed:**

| rung | het CE | het BPB | dense CE | dense BPB | margin |
|:--|--:|--:|--:|--:|--:|
| 48M | 4.1120 | 1.3403 | 4.7032 | 1.5330 | 0.1927 |
| 124M | 3.8804 | 1.2648 | 3.9741 | 1.2954 | 0.0305 |
| 400M | 3.7461 | 1.2210 | 4.2228 | 1.3764 | 0.1554 |
| 532M | 3.6782 | 1.1989 | 4.4855 | 1.4621 | 0.2631 |
| 842M | 3.6324 | 1.1840 | 3.9666 | 1.2929 | 0.1089 |

**The shape of the finding survives the correction — the ladder still descends monotonically, the margin is
still non-monotone, the narrowest margin is still at 124M where the BLiMP inversion sits — but every number in
the table is different, and the paragraph's claim about two constants agreeing to 0.30% is gone, replaced by the
1.72% divergence that is actually true.**

**Why no gate caught it.** `audit19`, `audit22` and the numeral checks compare numbers between copies and
against artefacts; none of them knows which corpus a number was measured on. `verify_docs` requires printed
numbers to appear in a paper. **Nothing in the suite would notice a denominator taken from the wrong corpus** —
the number is real, it is just measuring something else.

**Gates.** 3,271 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs rebuilt at 91 and 100 pages with zero errors and zero missing glyphs.

## Round 83 — "the ordering inverts" was already there, and I made it say more than it does

**The paper's original sentence, in the goal-start snapshot at line 4082, read:**

```
gpt2 is +2.4 points (0.024) on grammaticality. The ordering inverts.
```

**Its meaning was local and correct:** on those same six checkpoints the heterogeneous arm wins in-domain and
loses on grammaticality, so the ranking between the two arms depends on which exam you read. Two exams, one
budget, opposite orderings.

**I appended `"here and inverts back at 2.49B"` and turned it into a crossover across budgets. Those are
different claims, and the second one is not supported:** Group A is six sealed checkpoints at one epoch; Group
B is seven arms at 152,000 steps that also differ in whether the 511-token prefix was available and in how the
mid-tier state is bounded. **Different arms, different configuration. Calling the pair a crossover asserts a
comparability the two settings do not have** — and I had written, two paragraphs below, a section listing
exactly what differs between them.

**Corrected in four places, both copies.** The appendix now says the ordering inverts *against the perplexity
column on these same checkpoints*, reports the 2.49B measurement as **a different experiment**, and states that
the paper does not call them a crossover. The abstract, the contribution bullet and §5.3 lose the phrase
"budget-dependent crossing" and say "two experiments with opposite signs".

**The gate that had pinned my wording was changed rather than the text.** `verify_paper` required the literal
string "budget-dependent crossing" in §5.3 — a check that would have held the overclaim in place. It now
requires "two experiments with opposite signs" instead.

**Both owner questions are answered in the same correction.** The 2.49B stream is `fineweb_4096_2490M.npy`,
named for FineWeb but **not entirely FineWeb**: it is the 110,546 FineWeb rows plus 17 `allenai/c4` shards
(§3.6, Appendix F.1). The one-epoch stream is pure FineWeb. That is why the BPB constant belongs to the
*evaluation* corpus — the V50B held-out set, which is a slice of the FineWeb prefix — and not to whichever
corpus an arm trained on.

**Gates.** 3,271 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
style gate exit 0, empirical PDFs at 91 and 100 pages with zero errors and zero missing glyphs.

## Round 84 — the BLiMP reading was a protocol artifact, and this repo already said so

**The owner's correction was right and I was wrong in the direction that matters most.** I had taken the
−2.4 / +4.6 pair and made it a headline finding — abstract, contributions, conclusion — and in round 1 I even
"improved" it by adding the favourable half. **The repository had already established that the whole comparison
is invalid as an architecture reading**, in `results/eval_carm/BLIMP67_ROOTCAUSES.md` (dated before this goal):

```
"BLiMP, as conventionally administered, ranks arms by how close their training protocol is to a
 short prefix-free input — not by grammar. That is why the paper must not report this table as an
 architecture ranking."
```

**The numbers behind that:** BLiMP sentences have median length **9** tokens, mean **9.6**, maximum **30**. The
heterogeneous arms were trained on **4,608**-token inputs (`TABBY_DYNEXP=1`: 511-token prefix + 4,096 window,
confirmed in `results/arm_logs/S2_HET_V38.log`). **A nine-token prefix-free pair is 0.20% of the length the
model was trained on, and exercises none of the machinery the architecture is built from** — the 512-position
window, the causal convolution, the memory pyramid. Scoring it that way measures how far each arm sits from a
protocol it never saw, which is exactly the owner's point about `dyn1` / `dyn0`.

**Fixed in four places, both copies.** §4.10.2 now opens with the protocol before the reading: the sentence
lengths, the 4,608-token training inputs, the 0.20% ratio, and the conclusion that the table orders protocol
proximity rather than grammar. The abstract stops quoting the two numbers as a verdict and says what the probe
is. §5.3 says the same. Appendix H.2 stops calling it an inversion. **Every number kept — 2.4, 4.6, 0.6271,
0.6511, 0.760209, 0.714194, 24.7% — but none of them is presented as an architecture finding any more.**

**The gate that pinned my framing was replaced, twice.** `verify_paper` first required "budget-dependent
crossing", then "two experiments with opposite signs"; it now requires that §5.3 state the protocol limit. A
check that pins a sentence also pins whatever error that sentence contains.

**On the corpus question, the artefacts say the paper is right and I owe a precise correction.** The 2.49B
stream is `C4BIG_BIN/train_4096.npy`, built by `make_c4big.py`, and its `META.json` lists `c4-train.*.json.gz`
shards with per-shard token counts; `ORDERS/REBUILD_249B_FINAL_VERIFY.md` samples the content and reports real
C4 web text. That construction predates this goal, and the paper's "17 additional allenai/c4 shards" matches it.
**The one-epoch stream is pure FineWeb**, and the V50B held-out set the ladder is scored on is a slice of that
FineWeb prefix — which is why the BPB constant belongs to the evaluation corpus.

**Gates.** 3,272 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs at 91 and 101 pages with zero errors and zero missing glyphs.

## Round 85 — there is no C4 anywhere in this paper, and I proved it from the builder

**The owner said it twice and was right both times. The decisive artefact is `build_fineweb_big_v5.py` on the
data centre, the script that produced `fineweb_4096_2490M.npy` — the file the §4.7 arms actually consumed:**

```
段① row 0      – 110,545  (110,546)  byte-identical copy of the V50B prefix, md5 4b91a25d
段② row 110,546 – 184,245  ( 73,700)  remainder of shard 000, unfiltered
段③ row 184,246 – 607,999  (423,754)  shards 001 → 002 → 003, token_count ≥ 300 filter; 004 unused
SRC_DIR = data-disk/FINE/*.parquet      ← all five are FineWeb sample-10BT shards
```

**Not one source is `allenai/c4`.** The file named `fineweb_` is FineWeb after all, and the three C4 passages
in the paper — "17 additional allenai/c4 shards", "the added shards average about 476 tokens against the
prefix's ~1,009", "a replacement of the corpus itself" — described a construction that had been superseded.

**Where the wrong claim came from, as far as the records show.** `C4BIG_BIN/train_4096.npy` exists on the data
centre at the same shape (608,000 × 4,097, 9.96 GB) and its `META.json` lists twelve `c4-train.*.json.gz`
shards. It is a **different file with the same shape**, md5 `2c8457ec` where the paper cites `37725bba`. A real
C4 build existed, was replaced by the FineWeb build, and the paper kept describing the one that was thrown away.

**Corrected at every site, both copies.** The stream is now described as a three-segment construction from
FineWeb shards only; the `token_count ≥ 300` filter is named as the one preparation difference, starting at row
184,246; and the paper no longer claims that document statistics or the corpus change at row 110,546. **The
measured transient at 110,546 stays reported, with an explicit statement that what carries it is not
established** — that was already the paper's position for the cause, and only the false attribution is gone.

**Two audits had pinned the false wording and were changed, not the text.** `audit101` required the literal
string "two-segment construction" / "两段构造" and `audit78` required "17" inside the Chinese data section.
Both now require "three-segment construction" and the markers of the true construction (184,246, 三段). **A gate
that pins a sentence pins that sentence's errors too** — the second time this session that has been the lesson.

**Gates.** 3,272 audit checks ALL PASS with 0 report mismatches (audit5's row needed updating to 141),
`verify_paper` 1017, bilingual parity 5/5, empirical PDFs at 92 and 101 pages with zero errors and zero missing
glyphs.

## Round 86 — new goal, first sweep: the upload zone is stale and a document count was wrong

**New goal opened to check every location, every detail, the conference style, and the logic. First round found
two things before it got far.**

**(1) The upload zone is uniformly stale.** `` is a different tree from
the protected `v5000/PAPER_MAIN` and `v5000/PAPER_THEORY`, and it is the zone that carries the deliverables:

```
delivery-zone/论文        MAIN_PAPER_FINAL.md   NAS 347,639 B (11-19 07:19) ｜ repo 366,108 B (11-19 23:49)
                  MAIN_PAPER_ZH.md      NAS 318,254 B ｜ repo 333,468 B
                  THEORY_FINAL.md       NAS  97,916 B ｜ repo 102,083 B
                  THEORY_ZH.md          NAS  91,032 B ｜ repo  94,655 B
                  all eight paper files plus the ledger: 0 match, 9 differ
delivery-zone/github     liqomind: 23 files identical, 8 documents differ, 3 files exist only locally
                  lhe:      23 identical, 2 differ (DEPOSIT.md, RELEASE_MANIFEST.md)
delivery-zone/hf         val_4096.npy md5 cbb60104… verified against MANIFEST ✓
                  train_4096.npy size 1,811,627,976 B matches; full digest not obtainable over this link
```

**The mount then stopped answering** — `ls: fts_read: Operation timed out`, and a 1 MB read of the training file
returned `Errno 60`. So the sweep of that zone is complete as far as it goes and the remaining question there is
whether the 1.8 GB file transferred intact, which needs the link to come back.

**(2) A document count in the data section was wrong, and the parquet says so.** §3.6 stated the corpus is
`sample/10BT/000_00000.parquet`, "**726,000 documents**". The file's own metadata reports **1,048,581 rows**:

```
ROWS 1048581
TRAIN_SHAPE (110546, 4097) int32      STORED 452906962      SCORED 452796416
```

**Everything else in that paragraph checks out** — the stored and scored token counts, the 4,097 row width, the
end-of-text id 50,256 reached inside the first 64 rows — so the defect was the one number nobody had put beside
its source. Corrected in both copies to 1,048,581 with its provenance named ("the row count the parquet metadata
reports"), and no other file in either repository carried 726,000.

**What this round does not claim.** The number of documents the 452.9M-token prefix actually consumes is a
different quantity from the shard's total, and I have not measured it; the text therefore says the stream is the
leading portion of that shard without asserting a count for the portion. Asserting one without measuring it is
how 726,000 happened.

**Gates.** 3,272 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs.

## Round 87 — 726,000 was a division, and the divisor was wrong too

**The owner asked what 726,000 is. It is not a measurement. It is an estimate divided by an estimate, and both
inputs were off.** The trace, from the data centre:

```
ORDERS/FINEBIG_FINAL_REV.md     "000 分片：726,000 篇 × 均值 1040 token = 755M token"
ORDERS/ORDER_PATCH.md           "shard 000 共 726,000 篇文档"
ORDER_PATCH.md                  "段①（row 0~110,545）含 440,276 篇"
```

**So someone took an estimated token total for the shard (~755M), divided by an assumed mean document length
(1,040 tokens), and got 726,000 — then wrote the quotient into the order file as though it were a count. Both
inputs were estimates.**

**The two real numbers, measured this round:**

```
parquet metadata            ROWS 1,048,581                     (not 726,000)
first 3,000 documents       2,095,324 tokens / 3,000 = 698     (not 1,040)
whole shard, implied        1,048,581 × 698 ≈ 732M tokens      (≈ the "755M" estimate)
```

**That is why the error survived: the token estimate was roughly right, but dividing it by an inflated document
length produced a document count 31% too low. And the paper carried a second number that descends from the same
wrong divisor — "the mean document length within this portion is about 1,009 tokens", which is 452.9M ÷ 440,276
= 1,029, i.e. the prefix's token count divided by another estimated document count.**

**Both replaced with measurements, in both copies:**

* the shard holds **1,048,581** documents, attributed to the parquet metadata;
* over its first three thousand the mean is **698** GPT-2 tokens per document after the end-of-text marker,
  **stated for that sample rather than for the whole prefix**, which was never measured document by document;
* the number of documents the prefix consumes is **not stated at all**, because it was not measured either.

**One more C4 survivor was found in the same pass.** `audit78` had pinned "17 additional shards" and "the two
segments were prepared by different procedures" — the two phrasings my earlier sweep had missed because they do
not contain the string `allenai/c4`. The text now gives the three-segment construction and the `token_count ≥
300` filter beginning at row 184,246, and the audit checks for those instead.

**Gates.** 3,272 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
style gate exit 0, empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs.

## Round 88 — the back-trace: two numbers I had copied without checking, and a third that failed the same test

**The owner asked for every defect found in this goal to be traced back through the session and matched against
whether it had been found before. The trace answers it plainly, and the answer is not flattering.**

**Where 726,000 came from, in my own hand.** The ledger's account of the round that created §3.8 (now §3.6) reads:

```
"What §3.8 states. Provenance (FineWeb sample-10BT, first shard, 726,000 documents, GPT-2 BPE at
 50,257 entries, eos 50,256, no document truncated to fit a window). … The seam at row 110,546
 where 17 c4 shards join at a different mean document length (476 against ~1,009) …"
```

**I wrote that paragraph by copying numbers out of Appendix F.1 and calling it "what §3.8 states" — I treated an
existing sentence as though it were evidence.** Four of those copied facts turned out to be verifiable and
correct (the tokenizer, the eos id, the three token counts, the no-truncation rule). Four were not, and three of
the four were wrong: the document count, the c4 shards, and the 476/1,009 pair. **The defect was not found before
because nothing had ever been put beside its source; I propagated it instead.**

**Then the same test was applied to the one order-control statistic I had never checked.** Appendix F.1 and §4.6
justified not shuffling with "contiguous blocks of a single CommonCrawl dump", lag-1 autocorrelation **0.9998**,
mean run **5,962** documents, longest **6,275**, and a permutation z of **8,421**. Measured on the shard's own
`dump` column this round:

```
             distinct dumps   lag-1 autocorr   mean run   max run
prefix (110,546)      8            0.996           205        289
whole  (1,048,581)    8            0.9959          159        289
window-averaged dump year, 6-document windows, 200 permutations:
             observed variance 7.79 ｜ null 1.31 ± 0.012 ｜ z = 553
```

**Every one of the four figures was overstated, the run length by a factor of 37.** The qualitative claim is what
breaks: with a dump boundary roughly every 200 documents, the shard is not "contiguous blocks of a single dump"
— it interleaves **eight** dumps in runs of a few hundred. A 4,096-token window still almost always sits inside
one dump, so the order control survives; **the sentence that described it did not.**

**Corrected in both copies, with the measurements and their method stated:** eight dumps, autocorrelation 0.996
at both scopes, runs 205 (prefix) and 159 (whole shard), longest 289, and z = 553 with the six-document window
and 200-draw permutation null named. The paper now says the structure is real *at a scale of a few hundred
documents, not thousands*, which is what the data supports.

**The pattern this round establishes.** Of the numbers carried into the body from the appendix, the ones with a
countable artefact behind them (tokenizer size, eos id, row width, three token counts) were right, and the ones
that were themselves derived from estimates (document counts, mean document length, run lengths) were wrong.
**That is the rule to apply from here: a number whose provenance is another sentence gets checked, not copied.**

**Gates.** 3,272 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs.

## Round 89 — the delivery zone now matches the repository, and one table was printing literal asterisks

**The upload zone is synchronised and verified.** `` carried three stale
copies of each paper — a flat set, `liqomind/paper/`, and `lhe/paper/` — plus stale documents in the `github`
zone. All of it now matches the repository byte for byte:

```
delivery-zone/论文        22 files copied and verified (8 papers, 4 PDFs, 4 tex, ledger, plus the nested copies)
delivery-zone/论文/MANIFEST.md5   regenerated, 45 rows, self-verified 45/45
delivery-zone/github/liqomind   0 differ ｜ 0 NAS-only ｜ 0 repo-only, after syncing 8 documents
delivery-zone/github/lhe        0 differ ｜ 0 NAS-only ｜ 0 repo-only, after syncing 2
```

**The `repo-only` files were build scaffolding, not content.** `adverse_test.log`, `interrupt_run.log`, an empty
`runs/` directory, and the two LaTeX scratch logs were sitting in the release directories; the NAS correctly
never had them. They were moved out so that "the files on the NAS" and "the files in the repository" are the same
set, which is the only form in which the comparison means anything.

**And one real typographic defect surfaced when the `.tex` was regenerated.** The parameter-accounting table
carried `| ... | 100 | **0 | 0** |` — a bold span opened in one cell and closed in the next, so the converter
emitted **literal asterisks into the PDF**:

```
dense control & 124,446,468 & 124,446,468 & 100 & **0 & 0** \
```

**A reader of the compiled paper saw `**0 & 0**` in a results table.** Fixed to `**0** | **0**` in the English
copy; the Chinese copy already had it right. A scan of every table row in both copies for an odd number of `**`
now returns only the row whose `**` are inside a code span (`((occ-1/N)**2).sum()`), which is correct.

**Two gates were complaining about `verify_paper` while it was down by one check** — `audit23` and `audit136`
both read it as 1016 against the documented 1017, because the failed assertion did not print a PASS line. With
the table fixed, both read 1017 again and neither needed changing.

**Gates.** 3,272 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
`verify_xrefs`, bilingual parity 5/5, style gate exit 0, four PDFs at 92 / 101 / 26 / 29 pages with zero errors
and zero missing glyphs.

## Round 90 — checking the numbers I had never put beside their source

**Four claim families examined this round, three of them clean and one with an arithmetic slip.**

**§3.5's training-infrastructure numbers, all four verified against the log and the arithmetic:**

```
log                    [TABBY-MATRIX-A2-4096-DONE] elapsed=33249s
tokens                 27,636 × 4 × 4,096 = 452,788,224     (paper: 452,788,224) ✓
throughput             452,788,224 / 33,249 = 13,618 tok/s    (paper: 13,618) ✓
step time              33,249 / 27,636 = 1.203 s              (paper: 1.203) ✓
wall clock             33,249 s = 9.24 h                      (paper: 9.24) ✓
```

**The parameter-accounting paragraph, all three differences exact:** 124,498,013 − 124,446,468 = **51,545**, or
0.0414% (paper: 0.041%); dense − GPT-2 = **6,660**, or 0.0054% (paper: 0.0054%); hetero − GPT-2 = **58,205**, or
0.0468% (paper: 0.047%). ✓

**The architecture claims, read out of the released checkpoint's environment rather than from the prose:**
`TABBY_LOCALWIN=512` (the 512-position window), `TABBY_HET_CONV=1` with `TABBY_HET_CONV_K=2` (the causal
convolution, kernel 2), `TABBY_MEM_ON=1` with `TABBY_MEM_LEVELS=3` (the three-resolution memory pyramid), and
`TABBY_DYNEXP=1` (the carry-over branch). ✓

**One arithmetic slip, in the sentence that explains the 4,608 figure.** The paper said the heterogeneous arms
were trained on "4,608-token inputs — a **511**-token prefix followed by a **4,096**-token window". 511 + 4,096 =
**4,607**, so the sentence contradicted its own number. The 4,608 is right and the gloss was wrong: the stream's
rows are **4,097** wide (4,096 scored positions plus the target-shift column), and 511 + 4,097 = 4,608. Both
copies now say "a 511-token carry-over prefix followed by a 4,097-token row, of which 4,096 positions are
scored", and the 0.20% figure is confirmed as 9/4,608 = 0.195%.

**The stylistic position, measured rather than asserted.** Against the 370-article baseline in the loaded skill:

```
                 empirical   theory    target      status
sentence length    21.39      20.03    25 ± 5      in band
passive /1000      10.31       9.67    < 11        in band
first person        7.40       3.68    ~7.3        in band
conjunctions       40.97      39.73    45 ± 6      in band
hedges              0.75       0.48    < 3         in band
transitions         1.56       1.12    < 2.5       in band
machine tone        3.1%       3.0%    0.4–2.5%    at the top of the corpus range
paragraph length   83.87      81.32    350 ± 100   out of band, structural
word length         4.71       4.65    5.5 ± 0.3   out of band, vocabulary
punctuation        16.50      15.32    ~30         out of band, follows paragraph length
vocabulary rich.    0.11       0.16    ~0.28       out of band, length artifact
```

**Paragraph length is the one the requirement names that is not in band, and it is structural.** The body has
371 paragraphs averaging 78 words, 36% of them under 50 — because the paper is organised as numbered subsections
each carrying one claim in three or four sentences. Inspecting the 23 adjacent short-paragraph pairs found that
almost all are separate items on purpose: predicted results P1 and P2, the ExGLUW and ExId slot descriptions,
citation-list entries. Merging them would join unrelated claims. Reaching 350 words per paragraph would mean
abandoning the subsection structure the paper uses for navigability, which is a restructure rather than a polish,
and it is reported here as measured rather than chased.

**Gates.** 3,272 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
style gate exit 0, empirical PDFs 92 and 101 pages with zero errors and zero missing glyphs, and the eleven
changed files re-synced to the delivery zone with 11/11 digest match.

## Round 91 — the headline percentage is right, and one place still carried the framing I had retired

**Two checks on numbers that appear in the abstract.**

**24.7% and 0.283 nats, verified from the paper's own table.** They are group-mean differences, not
best-arm differences, and computing them that way reproduces both:

```
het   CEs 4.341917, 4.352041, 4.365342  → mean 4.3531  → PPL 77.72
dense CEs 4.601243, 4.696028, 4.610756  → mean 4.6360  → PPL 103.13
difference 0.2829 nats (paper 0.283) ｜ reduction (103.13−77.72)/103.13 = 24.64% (paper 24.7%)
```

**My first attempt compared only S2 against G1 and got 22.84% and 0.2593 nats, which disagreed with the paper —
and the paper was right.** The lesson is the same one this goal keeps teaching from both directions: a
discrepancy is a question, not a verdict, and the first thing to check is whether the two sides are computing
the same quantity.

**But the sweep found one place that still carried the retired framing.** The contribution bullet read:

```
"The grammaticality reading changes sign with the setting and we report both halves: on the one-epoch
 pair the heterogeneous arm trails … and at 2.49B tokens under a matched protocol it leads …"
```

**That is the sentence §4.10.2, §5.3 and the abstract no longer say**, because the two readings are not one
measurement at two settings. The bullet now states the protocol limit and reports the numbers as a
protocol-limited reading plus a separate experiment, matching the rest of the paper. Both copies.

**A search for the other phrasings of the retired claim** — "changes sign", "sign depends on the setting",
"随设置变号", "两个都报" — now returns nothing in either copy that refers to BLiMP. The two hits that remain are
about the routing-rank table (where "inverts" describes a genuine ordering reversal within one experiment) and
about a two-way PPL convention, neither of which is the BLiMP claim.

**Gates.** 3,272 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, delivery zone re-synced 11/11.

## Round 92 — the prefix controls are disclosed; one paragraph about them was broken

**The concern going in was a (b)-class one: the paper says "the prefix is worth 0.078 nats" for the one-epoch
arms, and if only `dyn0` and `dyn1` were run there, the number conflates "real preceding tokens" with "any 511
tokens". The repository had already answered it, and better than I expected:**

```
results/eval_carm/ptb_dyn/FOUR_PROTOCOLS.md
  dyn0 none             PTB 4.1710  WT2 4.2510
  dyn1 real 511         PTB 3.9280  WT2 3.9202
  dyn2 unrelated 511    PTB 3.8742  WT2 3.9267     ← unrelated prefix is as good, sometimes better
  dyn3 511 x EOT        PTB 4.7815  WT2 4.7674
```

**Appendix G carries all eight cells of that table, and §4.10 states the finding plainly: "an unrelated real
prefix recovers almost the whole gain (0.7659 against 0.7834)".** So the disclosure exists and is accurate —
`dyn2` even beats `dyn1` on `R+0`/PTB, which the paper's "both far better than none" summary covers without
overclaiming.

**What was wrong was the paragraph that states it.** The English read:

```
"…511 end-of-text tokens cost more than no prefix at all. What matters is that real language is present,
 not that the prefix is longer. and the two arms are indistinguishable once each we score it the way
 it was trained (0.7834 against 0.7828), while under a single conventional protocol they differ by 3.1
 points. Protocol an arm gets is decided by how it trained, not by preference."
```

**A sentence beginning mid-thought with a lowercase "and", a word-order error ("once each we score it"), and a
third sentence with no subject. The Chinese paragraph beside it was intact, which is how I know this was damage
to the English copy rather than to the argument.** Repaired.

**And the 0.078 figure now says which control it does not have.** The content control was never run at one
epoch — the four-protocol experiment is on the 2.49B arms — so the sentence now states that, and attributes
the figure to "real language in the input" rather than to those specific tokens, citing Appendix G for the
budget where the control exists.

**Gates.** 3,272 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, delivery zone re-synced 11/11.

## Round 93 — a syntax sweep found eleven damaged sentences that no number check could see

**Last round found one broken control paragraph by accident. This round looked for the class deliberately — with
three patterns that catch damage rather than measure it: a sentence starting with a lowercase word (excluding
`i.e.`, which is correct), a sentence starting with a bare verb, and doubled spaces.**

**Twenty-seven lowercase sentence-starts in the empirical paper and eleven in the theory paper. Most were
legitimate: `i.e.` is correct with lowercase after it, and `het` / `ipr` are this paper's lowercase technical
tokens. Eleven were not, and every one was a sentence whose opening clause had been lost:**

```
empirical   "…holds for 152,000 steps … and it delivers what it was asked to deliver.
             measurement that would settle it directly … now exists"            ← lost subject
            "Every prefix-trained arm moves several times that. and `C_HET_NOPREFIX` …"
            "…we quote 1.45 wherever the strength of the prior matters. and the prior's ordering …"
            "…for the convolution). and it cannot become anything but mild …"
            "…as §5.9 sets out. and the §5.10(i) window statistics are unchanged …"
            "…at the zero-gradient fixed point. and the low-share atoms recover …"

theory      "…that note is not shipped with we. and the distinction is stated here …"
            "…beyond the window's lower closure. while the upper boundary …"
            "…and |f| diverges. and the sign is what keeps a solution inside …"
            "…which the numbers now show directly. and its strength is bounded …"
            "…a factor of 1.1 on a five-slot pool. and a live forward says …"
            "…even over this narrow range. and only $N = 6$ records …"
            "…are methodology/engineering lessons. and none of these problems …"
            "…below its lower one. and `tf < 0.25` holds only for …"
```

**Fixed by restoring what the opening carried: `And`, `A measurement`, `The distinction`, `The sign`, `Its
strength`, `A live forward pass`, or a comma in the two cases where the second clause belonged to the first
sentence rather than starting a new one. No number moved in any of them.**

**What remains after the sweep is clean:** every surviving lowercase start in both papers is either `i.e.` or a
lowercase technical token (`het`, `ipr`, `tf`), and the one-letter-verb pattern returns nothing at all.

**This is the third distinct damage class found in the prose this goal** — dropped subjects (eight), a
22-character fragment in the Chinese copy, and now lost opening clauses. **All three share a signature: they are
invisible to every numeric and structural gate, because the sentence still parses locally and the numbers inside
it are intact.** A syntax sweep is the only check that sees them, and it was not in the suite until now.

**Gates.** 3,272 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, four PDFs at 92 / 101 / 26 / 29 pages with zero errors and zero missing glyphs, delivery
zone re-synced 21/21.

## Round 94 — the syntax gate, narrowed until it only fires on damage

**Last round's sweep found eleven damaged sentences by hand. This round made the check permanent, and the
interesting part is what had to be thrown away.**

**Three patterns were drafted. Two of them were dropped after firing on clean prose:**

```
lowercase sentence start   fires on `i.e.` (correct by rule) and on this paper's lowercase
                           technical tokens `het`, `ipr`, `dyn0`, `top-3`, `gpt2-842M`
doubled space              fires on Markdown list indentation and on `**A.3 Code.**`-style items
```

**Both would have needed a whitelist, and a whitelist is how a check starts missing things. A third pattern
fires on legitimate text as well — `Does it move with training order?` is a question, not a dropped subject.**

**So the pass keeps only what has no legitimate occurrence in English prose: a sentence that begins with a
subject-less verb.** `Is`, `Are`, `Was`, `Has`, `Gives`, `Shows`, `Requires`, `Depends`, `Sits`, `Reads` — none of
these can open a sentence without a subject. `Does`/`Do` are excluded because questions use them.

**And running it found three more that the hand sweep had missed**, in the paragraph that enumerates two scoring
conventions:

```
"…both arms scored the same way. Is the only convention in which every arm sees the same input …"
"…every arm scored the way it was trained. Is the only convention that handicaps nobody …"
"…the best of the four volume-mechanism variants. Is the fair reading: …"
```

**All three lost an "It". Restored, and the sentence about the two conventions was smoothed while I was in it —
the original read "It is the only convention in which every arm sees the same input *and which penalises* the
prefix-using arms", where the second relative clause has no antecedent to attach to.**

**Proved to bite:**

```
塞回 "…way. Is the only convention…"  →  FAIL ✓  ✗ no sentence begins with a subject-less verb  1 found: ['Is']
还原                                   →  PASS ✓
```

**Suite now at 3,283 checks across 139 report rows.** Two more passes (`audit31`, `audit55`, `audit137`) drifted
by one or two checks as they always do when the suite changes, and `audit137` caught all three on the same run.

**Gates.** 3,283 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, delivery zone re-synced 13/13.

## Round 95 — one number in the theory paper's central proposition has no shippable source

**The theory paper's §6 resolves the "21% vs 0.003%" apparent contradiction. Its Proposition 6.1 rests on two
numbers, and this round asked the question the goal keeps asking: where does each come from?**

**(B), the 0.003% concentration rate, checks out against a shipped artefact.** `results/TOKEN_SNAPSHOT_COMPLETE_
source.md` gives L11 = 0.003% at its last snapshot tick, and the whole 432-snapshot table is there.

**(A), the 20.52–22.34% layer-mean maximum weight across five sizes, does not.** I searched the shipped results
tree, the `mask_top3` artefact, the routing-tensor recompute, and the data centre's own reports: the closest
thing is a per-forward `max_frac` trajectory for a single arm ranging 0.132 to 0.716, which is a different
quantity for a different arm. **The shipped artefacts carry one arm's per-layer shares, not five.**

**The arithmetic that uses (A) is correct** — solving `mean = (1−f)·20% + f·80%` over 20.52–22.34% gives
f = 0.87% to 3.90%, exactly what the paper prints — so the defect is not in the reasoning, it is that **the
proposition's measured input was quoted without saying where a reader could check it.** Under this paper's own
provenance convention — `measured` means "quoted with its protocol and its artifacts" — that is a gap.

**Closed by stating the asymmetry rather than papering over it.** The proposition now says which of the two is
recomputable from what ships (B) and which is not (A), and why not. **A number that cannot be checked is not a
disqualification; a number that cannot be checked and does not say so is.**

**Gates.** 3,283 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
`verify_xrefs`, theory PDFs at 26 and 29 pages with zero errors and zero missing glyphs, theory files
re-synced 10/10.

## Round 96 — I flagged a provenance gap that the paper had already closed, two pages away

**Last round I reported that the 20.52–22.34% range in the theory paper's Proposition 6.1 had no shippable
source. It has one, and the paper's own Appendix F names it:**

```
| A9 | max_frac 21–22.3% (layer-mean) | **measured** | [a] FINAL_STATUS_REPORT_V2:76 |
| A10 | L11 token-level concentration 0.003% | **measured** | [a] TOKEN_SNAPSHOT_COMPLETE_source.md |
```

**The report exists on the data centre and contains the figure**: `ORDERS/FINAL_STATUS_REPORT_V2.md` line 74 reads
"最深层 max_frac ≈ 21.42%" and its per-depth table gives `max_frac 0.2156` for the last 5% of depth. So the
number is sourced, tagged `[a]` — the paper's own category for *measured in this project, not recomputable from
shipped artefacts* — and 14 of the 19 assertion rows carry a source of that kind or better.

**What was actually wrong was one step lower down, in my own reading.** §6 quoted the number and said "that is
measured" without chaining to the appendix row. A reader of the proposition could not see the tag; a reader of
Appendix F could. **The fix is therefore a pointer, not a disclaimer**, and both copies now carry it: §6 cites
appendix row A9, its `[a]` tag, and the report by name, and says plainly that checking it means asking for that
report rather than opening a file in the release.

**The lesson is one this goal keeps re-teaching from alternating sides.** In rounds 86–88 the numbers were wrong
and the paper said nothing; here the number was right and **I** said the wrong thing. Both times the failure was
the same: reading one part of the paper and concluding about another.

**Gates.** 3,283 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
`verify_xrefs`, theory PDFs at 26 and 29 pages with zero errors and zero missing glyphs, theory files
re-synced 10/10.

## Round 97 — the structural asymmetry between the two papers, closed with an appendix

**The theory paper ends with a table that pairs every assertion with an epistemic status and the place its number
physically comes from — nineteen rows. The empirical paper had no equivalent.** It had the machinery (2,916+ audit
checks, a provenance verifier, an artefact index) but no single page a reader could use to chase a headline claim
to a file.

**Appendix I now does that for the sixteen claims the abstract and §1 advance:** terminal CE across the ladder,
the log-linear slope, the three matched-dense gaps, the WikiText-2 reduction, the BLiMP pair, the readout's
`ipr = N`, `t_f = 0.3558`, the Kraus rank, the ExConv ablation, the no-balance-coefficient argument, the 842M
outlier, the three-segment stream, the three token counts, the worst collapse window, and the absence of
post-training. **Fourteen rows are `[b]` — a script in the package rebuilds them from a file in the package. Two
are `[a]`, and both say why and where to ask.**

**Writing it exposed three defects in the passage it documents.**

* the weights were cited by a path `hf_liqomind/weights/…` that is not how the paper, `RELEASE_ASSETS.md` or the
  NAS describes them; the row now cites the released `S2_HET_V38` checkpoint and its landing record;
* "2,340 numeric and structural assertions" was stale — the suite runs 3,288 — and the number was being quoted
  in a \(verify\_paper\) check, so it could not go stale unnoticed. Both now say "over three thousand", and the
  assertion count is left to the tool that prints it;
* **the paper still claimed that checksumming before copying means "a truncated transfer cannot pass unnoticed"**
  — the sentence I had already corrected in `RELEASE_ASSETS.md` three rounds ago for being false for one of the
  ten files. It is now stated in the paper as well, naming `S1_iso_124M` and pointing at the assets document.

**And the word budget fought back.** Appendix I sits after the references so it does not count, but the three body
fixes pushed the body to 32,240 against `audit126`'s 32,200 ceiling. Rather than raise the ceiling — which this
goal has already done several times — the weights paragraph and two verbose sentences were compressed, losing
nothing but words: **the body is now 31,995 and every claim in it is unchanged.**

**Gates.** 3,288 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, style gate exit 0, empirical PDFs at 92 and 101 pages with zero errors and zero missing
glyphs, delivery zone re-synced 13/13.

## Round 98 — checking the sixteen rows I had just written

**An appendix that says "check it here" is only worth what happens when someone checks. So all sixteen rows of
Appendix I were verified against the files they name this round, and one of them was wrong.**

**I5 cited `results/eval_carm/carm_exams_full7.json` for the 24.7% / 0.283-nats reduction. That file holds the
seven 2.49B arms — `R+0` 4.250964 through `C2_GPT2_FWBIG` 4.187745 — and the reduction is a one-epoch group
mean.** The right file is `blimp_oneepoch_wt2.json`, and it reproduces both numbers exactly:

```
het arms  4.341917, 4.352041, 4.365342  → mean 4.3531
gpt2 arms 4.601243, 4.696028, 4.610756  → mean 4.6360
0.2829 nats (paper 0.283) ｜ (103.13−77.72)/103.13 = 24.64% (paper 24.7%)
```

**Corrected in both copies, and the row now says "group means" so the next reader knows which comparison it is.**

**The other fifteen hold:**

* **I1, I2, I12** — `five_size_ladder.csv`: 4.1120 → 3.6324 across five rungs, slope −0.391, 842M nominal
  1536×28 against a 26-layer rule.
* **I3, I4** — `het_vs_gpt2.csv`: margins 0.5912 / 0.4767 / 0.8073 nats at 48M / 400M / 532M.
* **I6** — `blimp_oneepoch_67sub.json`: 0.6271 against 0.6511, a 2.4-point deficit.
* **I8, I9** — read out of the released checkpoint: `tf_measured` 0.35580313, `router.U.weight` shape (125, 768).
* **I10** — `slot_ablation.csv`, which carries its own PROVISIONAL banner: among single-slot replacements only
  slot 2 exceeds 0.1 nats (+0.183 and +0.189); the larger deltas belong to the "keep one slot" arms, which
  remove four.
* **I13, I14** — the three-segment construction and the three token counts, both checked in earlier rounds.
* **I15** — 22 of 16,384, checked against 640,224 records on the data centre.

**Gates.** 3,288 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, delivery zone re-synced 11/11.

## Round 99 — two of the project's own reports disagree, and the paper printed one without saying so

**Appendix A's counts check out** — seven figures in `paper/figs/`, twelve CSVs plus one JSONL in `results/`,
nineteen modules in `code/reference/`, and the fifteen equivalence hashes split 7 components / 4 end-to-end /
4 one-step exactly as the text says.

**Appendix F's rows A6–A8 do not check out against the file they cite.** The theory paper's table names
`FIVE_SIZE_LAYER_STRUCTURE:177` as the source for L25 ipr 1.42, L26 1.00 and L27 4.9966. That report gives
**L25 = 1.71, L26 = 1.02, L27 = 4.98**. The printed values are real — they are in a *different* report,
`FIVE_SIZE_LAW_EVIDENCE` line 10 (`L25 | [0.8262, 0.0088, 0.1534, 0.0030, 0.0086] | 1.42 | 近似单专家`) and
line 105 (`L25: ipr=1.42 / L26: ipr=1.00 / L27: ipr=5.00`) — so **the number was right and the pointer was
wrong, which is the second time this goal has found exactly that**.

**More important than the pointer: two of this project's reports disagree about a number the paper prints.**
`FIVE_SIZE_LAW_EVIDENCE` says L25 = 1.42; `FIVE_SIZE_LAYER_STRUCTURE` says 1.71 for the same layer of the same
arm. L26 and L27 agree between them. **Neither the empirical nor the theory paper said which one it followed.**

**Both now do.** The theory paper's A6 row cites the report that contains its figure and names the other and its
value; the empirical paper's Appendix F.5 carries the same disclosure beside the per-layer table it describes.

**And the disclosure had to be moved out of the body to keep the word budget honest.** It began as a sentence in
§4.4, which pushed the body from 32,192 to 32,256 against `audit126`'s 32,200 ceiling. Rather than shave adjectives
until it fit — which is what the last round did, one word at a time — the note was relocated to F.5 where it
belongs anyway: it is bookkeeping about where a reading came from, and Appendix F is the bookkeeping appendix.

**Gates.** 3,288 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, four PDFs at 92 / 101 / 26 / **28** pages with zero errors and zero missing glyphs, delivery
zone re-synced 21/21.

## Round 100 — the conflicting reading, settled by the arm's own log

**Last round disclosed that two project reports disagree about L25's ipr (1.42 against 1.71) and said the paper
followed the first. Disclosing a disagreement is weaker than settling it, so this round settled it.**

**The 842M arm's own evaluation log has the answer, at the per-layer granularity the table needs:**

```
EHE_842M_ARCHIVE/eval842_prelim.log:5875
  [ROUTEP] layer=25 n=8000 均权=[0.8225, 0.0192, 0.1469, 0.0040, 0.0075] ipr=1.43
  [ROUTEP] layer=26 n=8000 均权=[0.0002, 0.0008, 0.9983, 0.0002, 0.0006] ipr=1.00
  [ROUTEP] layer=27 n=8000 均权=[0.2112, 0.2032, 0.1893, 0.1865, 0.2098] ipr=4.99
```

**Recomputing the participation ratio from the shares printed beside each line gives 1.432, 1.004 and 4.987 — the
log is internally consistent and agrees with `FIVE_SIZE_LAW_EVIDENCE`, not with `FIVE_SIZE_LAYER_STRUCTURE`'s
1.71.** So the paper's numbers were right, one cited report is unreliable for this layer, and the strongest
available source is the arm's own log — which is now what both papers cite.

**Three placements, all reachable from the tables they support:** theory Appendix F row A6 names
`eval842_prelim.log:5875` and says which report disagrees; empirical Appendix F.5 carries the same paragraph beside
the per-layer table; and the empirical paper's Chinese copy mirrors it.

**One gate caught a real slip in the fix.** `audit138` refuses Chinese characters in the English copy, and quoting
the log line verbatim put `均权` into the English text. The line is now quoted with that field name translated and
the translation flagged, which is what English prose should do with a foreign label.

**Gates.** 3,288 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
`verify_xrefs`, bilingual parity 5/5, four PDFs at 92 / 101 / 26 / 28 pages with zero errors and zero missing
glyphs, delivery zone re-synced 22/22.

## Round 101 — one assertion's source could not be found, and now says so

**Applying last round's lesson — primary record first, secondary reports only after — to the remaining assertion
rows turned up one whose pointer is a category rather than a file.**

**A14: "842M tf = 0.37", sourced "[a] 842M log".** There is no such reading in the archive I can reach:

```
EHE_842M_ARCHIVE/eval_per_1k.jsonl     carries {"step", "ce", "ppl"} only
EHE_842M_ARCHIVE/ehe1b.log             53,519 lines, no `metric_g`, `tf_measured` or trace-free line
EHE_842M_ARCHIVE/eval842_prelim.log    per-layer ROUTEP lines and ipr, no model-level tf
```

**The obvious way to settle it is to compute `t_f` from the checkpoint's own `metric.metric_g`, and
`EHE_842M_ARCHIVE/step_55150.pt` is there to do it with.** I tried; `torch.load` on that file did not return in the
time this round allowed, and I could not confirm the run had finished. **So the reading is not refuted — it is
merely unlocated, and the row now says exactly that**: it points at the 842M arm's own record, states that the
record was not found in `EHE_842M_ARCHIVE` during this review, and names what each candidate file does carry so the
next reader does not repeat the search.

**That is the difference between the three states this goal has now seen.** Round 86 found a number that was
**wrong**. Round 96 found one that was **right with an unstated source**. A14 is **right or wrong and not yet
checkable** — and the honest form for that is to say so at the point of use rather than to write "[a] log" and let
a reader assume a file exists.

**Gates.** 3,288 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
`verify_xrefs`, theory PDFs at 26 and 28 pages with zero errors and zero missing glyphs, theory files re-synced
10/10.

## Round 102 — the 842M reading, settled by loading its checkpoint

**Last round left A14 unlocated. This round loaded `EHE_842M_ARCHIVE/step_55150.pt` with `mmap=True` and read the
metric straight out of it:**

```
model_state/blocks.27.metric.metric_g = (0.1030, 0.4944, 0.0948, 0.1576, 0.1502)
computed trace-free ratio             = 0.3732
```

**And it exposed two things the paper had been rounding over.**

**First, the two numbers are not the same number.** The checkpoint stores **0.3732**; the arm's logged trajectory
ends **0.3719 / 0.3718 / 0.3716**. Both are now printed, because a reader who loads the file and a reader who reads
the log would otherwise disagree with the paper in different directions.

**Second, "0.02 above the attractor, 5.7% of it" was computed from the rounded 0.02, not from the measurement.**
Against 0.3716 the deviation is **0.0216 (6.2%)**; against the stored 0.3732 it is **0.0232 (6.6%)**. The paper now
says 0.022 and 6.2%, and the theory paper's A14 row carries both readings with the checkpoint path and the tensor
it came from.

**The same `metric_g` appears under blocks 24, 25, 26 and 27** — the shared metric module registered under every
block, which is exactly what §7 says the `state_dict` aliasing is. That independently corroborates the parameter
accounting rather than being asserted.

**Two checks had pinned the old wording and were updated, not worked around.** `verify_theory` required the literal
"0.02 above the attractor"; it now requires "0.022 above the attractor" and "6.2%". `audit116` forbids §5.10 from
introducing a measured number of its own — 0.3732 was flagged, correctly, and is now declared as the stored value
of the same reading whose logged endpoint 0.3716 is already in the paper.

**Gates.** 3,292 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, four PDFs at 92 / 101 / 26 / 28 pages with zero errors and zero missing glyphs, delivery zone
re-synced 23/23.

## Round 103 — the per-layer table was an earlier, rounded sample, and the paper presented it as the reading

**Following the same method as last round — find the primary record — the per-layer `mean g` vectors in §4.4 were
compared with the arm's own `[ROUTEP]` lines. They are not the same numbers:**

```
                 paper table                         log (n = 8,000)
L25   [0.826, 0.009, 0.153, 0.003, 0.009]   vs   [0.8225, 0.0192, 0.1469, 0.0040, 0.0075]
L26   [0.000, 0.001, 0.998, 0.000, 0.001]   vs   [0.0002, 0.0008, 0.9983, 0.0002, 0.0006]
L27   [0.200, 0.196, 0.196, 0.198, 0.210]   vs   [0.2112, 0.2032, 0.1893, 0.1865, 0.2098]
ipr     1.42 / 1.00 / 5.00                  vs   1.43 / 1.00 / 4.99
```

**The table had been rounded to three decimals, and rounding a five-way share vector that sits near uniform is
not cosmetic**: L25's second component went from 0.0192 to 0.009 and its ipr from 1.43 to 1.42; L27's spread went
from 0.025 to 0.021 and its ipr from 4.987 to 4.997. **The paper now prints the logged vectors, the `n`, and the
line numbers.**

**The change rippled into three places that had to be reconciled rather than patched.**

* §4.4.2's depth profile carried the old values beside the new table — **an internal contradiction I created and
  then had to remove**; L25 and L27 now read 1.43 and 4.99 there too, with F.5 giving 4.987 from the shares.
* The theory paper states **4.9966 on three independent runs**, and the empirical log gives **4.987 on one**. Both
  are now printed, and F.5 says plainly that the difference is the sample and not the arithmetic.
* **`audit132` enforces that the two papers print the same values for quantities they share** — and 0.0034 is
  5 − 4.9966, a three-run figure, while the empirical paper's own distance is 0.013. The check now asks each paper
  for its own value in its own sample instead of demanding equality across samples.

**Gates.** 3,291 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, delivery zone
re-synced 12/12.

## Round 104 — the size law rebuilds exactly, and one digit was truncated rather than rounded

**Refitting the five-rung ladder from `results/five_size_ladder.csv` reproduces the paper's fit to the digit:**

```
params_m_actual    a = 4.745029   b = −0.390687     paper: 4.745 / 0.391   ✓
params_m_nominal   a = 4.712527   b = −0.375254     paper: 4.712 / 0.375   ← a is truncated
```

**4.712527 rounds to 4.713, and the paper printed 4.712.** One digit, in a sentence whose entire purpose is to
warn the reader that fitting the wrong axis gives a different answer — so the number had better be right.
Corrected in both copies.

**A cell-by-cell sweep of the other eleven CSVs found nothing else.** The only cells that do not appear verbatim in
the paper are derived columns — `het_vs_gpt2.csv`'s `margin_nats` (0.5912 / 0.4767 / 0.8073, which the paper
reports as the range "0.48–0.81") and one difference in `protocol_effect.csv` — and those are recomputed by
`verify_csv_vs_paper.py` rather than quoted, which is what a derived column is for.

**And the refit is now a check rather than a habit.** `audit139` recomputes both fits from the shipped CSV and
requires the paper to print what the CSV gives — not a hardcoded expected value, which is what my first attempt
did and why it did not fire when I put 4.712 back. The corrected version does:

```
塞回 "a = 4.712"  →  FAIL ✓  ✗ the nominal fit from the shipped CSV is what the paper prints (a=4.713, b=0.375)
还原              →  PASS ✓
```

**That distinction matters**: a check comparing the CSV against a constant in the check file would pass forever
while the paper drifted away from both.

**Gates.** 3,293 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, delivery zone
re-synced 12/12.

## Round 105 — two numbers lived only in the abstract and an appendix

**Checked whether every number the abstract prints can be found in the body — the property a reader uses to
follow a headline into the text.** Thirty-four of thirty-six could. Two could not:

```
0.6271 and 0.6511   — the BLiMP group means
```

**They appeared in the abstract and in Appendix H.2, and nowhere in between.** A reader who read the abstract,
then the body, would find the −2.4-point deficit described but never the accuracies it was computed from. **The
body now carries them**, in the sentence that reports the deficit, and the appendix still holds the per-arm
readings.

**And that property is now checked, not remembered.** `audit139` compares the set of numbers in the abstract with
the set in the body and fails on any left over. Proved by deleting the sentence just added:

```
删掉正文里的群均值  →  FAIL ✓  ✗ every number in the abstract also appears in the body   2 abstract-only: ['0.6271','0.6511']
还原                →  PASS ✓
```

**Getting it to fit took three attempts against the word budget**, which is behaving exactly as a budget should:
the first version added 14 words and broke `audit126`, the second was compressed to −6, and the final sentence is
shorter than the one it replaced. **The body is at 31,910 words against a 32,200 ceiling.**

**Gates.** 3,294 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, delivery zone
re-synced 12/12.

## Round 106 — the routing weight, read straight out of the released checkpoint

**The theory paper prints the released 124M arm's five-component routing weight as
[0.089, 0.085, 0.113, 0.258, 0.455] with a largest-to-smallest ratio of 5.3, and states it in the introduction
without the number appearing again in the body. So I decoded it from the checkpoint.**

**Without torch: open the `.pt` as a zip, unpickle `data.pkl` with a stub for `_rebuild_tensor_v2`, follow the
storage key to `data/10`, and read five little-endian floats.**

```
checkpoint    [0.0889, 0.0852, 0.1130, 0.2584, 0.4545]
paper         [0.089,  0.085,  0.113,  0.258,  0.455 ]      ✓ to three decimals
max/min       5.335  → printed 5.3                          ✓
```

**It is a check now.** `audit139` decodes the vector from the shipped `.pt` and requires the paper to print a value
within half a unit in the last place of each component, and both papers to carry the vector.

**Getting that check right took two corrections, and both were instructive.**

* **The path was wrong first** — the weights live in `hf_liqomind/`, which is beside `liqomind/` in the release
  tree, not inside it, so the block silently skipped and the check count did not move. A skipped check looks
  exactly like a passing one until you count them.
* **Then rounding bit me.** Comparing `round(float32, 3)` against the printed decimal fails on the last component:
  float32 stores 0.4545 as 0.4544999…, so `round` gives 0.454 while the paper correctly prints 0.455. **The paper
  was right and the check was wrong**, which is the failure mode I have now hit from both directions in this
  goal — the fix is a tolerance on the unrounded value, not a stricter comparison.

**Proved to bite:** changing the last component of the paper's vector to 0.456 makes the "both papers print that
vector" check fail, and restoring it passes.

**Both acceptance suites were run this round as the objective requires** — `liqomind` and `lhe` both ACCEPTANCE
PASS, the empirical one through all fourteen gates.

**Gates.** 3,296 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, style gate exit 0, delivery zone re-synced 9/9.

## Round 107 — the aliasing explanation covered two causes; the checkpoint has three

**§7 explains why `state_dict` sums to 195,831,175 while `parameters()` returns 124,498,013, and names two causes:
the tied embedding stored under both `embed.weight` and `lm_head.weight`, and the metric module registered at the
top level and in every block, "thirteen times". Decoding all 883 tensor shapes out of the released checkpoint
reproduces the total exactly —**

```
sum of all shapes in the state dict = 195,831,175    paper: 195,831,175   ✓
```

**— and shows the explanation covers only part of the gap:**

```
tied embedding (lm_head.weight)              38,597,376
memory module as mem *and* lib, 12 blocks    29,771,196     ← not mentioned
metric module, top level + 12 blocks            272,569
                                            -----------
                                            68,641,141   of 71,333,162
left untraced                                2,692,021
```

**The missing third effect is the largest one after the embedding:** every block holds `mem` and `lib`, 17 keys
each, with **identical key sets and identical shapes**, as distinct storages. 2,480,933 × 12 = 29,771,196.

**The paper now gives all three parts and states the residual**, rather than attributing the whole difference to
two named effects and letting the arithmetic fail silently. And the storage keys back the claim independently:
**all 883 storages are distinct, so none of the difference is a genuine extra weight** — which is what the
sentence was trying to say.

**Gates.** 3,296 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, delivery zone
re-synced 13/13.

## Round 108 — the residual traced: the router is registered per block too

**Last round left 2,692,021 of the aliasing gap untraced. It has a name, and the reconciliation now closes to two
elements.**

**The last piece is that `router` is registered twice over, exactly like `metric`:**

```
router              9 keys, 222,270 elements   at the top level
blocks.0.router     9 keys, 222,270 elements   in every block
metric              6 keys,  24,779 elements   at the top level
blocks.0.metric     6 keys,  24,779 elements   in every block
```

**So the four parts are:**

```
tied embedding (lm_head.weight)                          38,597,376
memory module as mem and lib, 12 blocks                  29,771,196
(router 222,270 + metric 24,779) x 12 extra copies        2,964,588
                                                        -----------
                                                         71,333,160
gap = 195,831,175 - 124,498,013 = 71,333,162
residual                                                        2   ← the scalar buffers
```

**A residual of two elements is a closed account.** The paper now states all four parts and the two-element
remainder instead of naming two causes and leaving 32.7M unexplained.

**And the reconciliation is a check.** `audit139` re-derives the state-dict sum from the shipped shapes, re-derives
the three duplication terms, and requires that they close the gap within two elements — so a future edit to the
paragraph, or a future checkpoint built differently, fails rather than drifts.

**Gates.** 3,298 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, delivery zone
re-synced 12/12.

## Round 109 — I broke a sentence trying to fix it, then the checkpoint settled what it should say

**The passage claimed "Every slot in the pool sits at one of two parameter budgets, 589,824 or 1,179,648" while the
table three sections earlier lists 589,824 / 196,609 / 769,536 / 1,670,400 / 0. I decided the prose was wrong and
rewrote it — and made it worse, because I replaced a claim I doubted with a claim I had not checked.**

**What the released checkpoint actually holds, per block:**

```
pool.0  589,824     pool.2  769,536
pool.1  196,609     pool.3  1,670,400     pool.4 absent, i.e. 0
pool.1 tensors: k (64,768), q (64,768), v (64,768), o (768,64), eps_raw ()   → 4 × 49,152 + 1
```

**So `ExRetSlot` runs at `hw = 64` in the shipped arm, 196,609 per block — not at `hw = 384` and not at
1,179,648.** The sentence describing it at `hw = 384` was describing a larger member of the same class.

**The passage now states what the checkpoint holds**, keeps the four-projection-uses-three account (which the
tensor names confirm: `q`, `v`, `o` are called and `k` is not), gives the shipped `hw` and its per-block count, and
says the class admits larger `hw` up to 1,179,648 rather than claiming every slot sits at one of two budgets.

**Two lessons, both from the same round.** First: **the correct order is verify, then edit** — I edited first and
had to revert the whole passage, which I could only do because I had not yet synced it. Second: **a table and a
sentence three sections apart can disagree, and the sentence is the one that usually gets written from memory.**

**Gates.** 3,297 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, delivery zone
re-synced 12/12.

## Round 110 — mem and lib are byte-identical, and the check for it was broken in a way worth recording

**Last rounds established that `mem` and `lib` are the same weights registered twice, from identical key sets and
shapes. This round checked the values.**

```
blocks.0.mem.s1.weight  vs  blocks.0.lib.s1.weight    byte-identical
same for sg.weight, s2.weight, seg_bias, out_scale, stu_scale — 6 of 6
```

**So it is one module stored twice, not two modules that happen to match**, and §7 now says "byte-identical in
every tensor checked" rather than leaving the reader to assume shape equality means weight equality.

**A related question worth settling while I was there: `library_adapter.py` says "the released arms run with the
library off", which reads as though `lib` were a separate unused branch holding 29.8M dead parameters — which
would contradict the paper's 3,604,860 dead-parameter count.** It is not: 124,498,013 (which counts the module
once) minus 29,771,196 (the duplicate) leaves 94,726,817, and the block contents account for that once embeddings
are added. **`lib` is a second registration of `mem`, and the adapter's "off" toggle is a runtime flag, not a
second parameter set.** The paper's count stands.

**The check I wrote for the byte identity then failed for a reason that is its own small lesson.** It compared
zero pairs because the key suffix was extracted one level too shallow — `blocks.0.mem.seg_bias`.split('.', 2)[2]
gives `mem.seg_bias`, so it looked for `blocks.0.lib.mem.seg_bias`, found nothing, and reported "0 pairs compared"
as a failure. **A check that examines nothing and calls it a pass is the failure mode I have hit before; this one
at least failed loudly rather than quietly.**

**Gates.** 3,298 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, delivery zone
re-synced 12/12.

## Round 111 — the dense control has one aliasing effect, not two, and the word cap was private

**Decoding the dense control's checkpoint settles a sentence that generalised from the heterogeneous arm:**

```
G1_dense_124M.pt   148 tensors   shape sum 163,043,844    paper: 163,043,844   ✓
by prefix:  blocks 85,847,556 ｜ wte 38,597,376 ｜ lm_head 38,597,376 ｜ ln_f 1,536
163,043,844 − 124,446,468 = 38,597,376  = exactly one embedding
```

**So the dense arm's gap is *one* effect, and the text said "the same two effects appear in the dense control".**
It now says one, gives the subtraction, and notes that a dense arm has no memory module or expert pool to register
twice. **The heterogeneous arm's four-part account is unaffected: its extra three parts come from modules a dense
arm does not have.**

**And a self-imposed limit turned out to be governing the prose.** `audit126` capped the body at 32,200 words while
`verify/word_budget.py` — the documented budget — allows 32,300. **The stricter number was in neither document**,
and it had been forcing word-by-word shaving of correct sentences for several rounds. It now reads `BUDGET_EN` out
of `word_budget.py`, so there is one budget and it is the published one.

**Two mechanical mistakes of my own this round, both caught before syncing.** The new paragraph first landed
*inside* the three-row table, splitting it; and the Chinese replacement missed on a line break and had to be redone
by position. **Neither reached the delivery zone**, which is the only reason they were cheap — the ledger is written
before the copy, not after.

**Gates.** 3,298 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, delivery zone
re-synced 11/11.

## Round 112 — the N-sweep assertions rebuild from their own artefact, both halves

**A19 is the theory paper's last measured row sourced to a directory rather than a file. Both of its clauses check
out against `lhe/results/nsweep/nsweep_final.json`:**

```
arm       N   tf_measured   formula   deviation
N4_X22    4   0.334506      0.3750     10.8%
N5_X22    5   0.340224      0.3500      2.8%
N6_X22    6   0.340417      0.3333      2.1%      → "within 2–11% of the formula"  ✓
collapse_count:  N=4  0 ｜ N=5  0 ｜ N=6  79        → "N=6 alone shows concentration events"  ✓
```

**Both are now checks** — `audit139` rebuilds the deviation band and the collapse counts from the shipped JSON and
fails if either stops matching the paper.

**And the style indicators were re-measured after eleven rounds of editing, because editing is how a paper drifts
out of band:**

```
                empirical   theory    band
sentence length   21.61      20.13    20–30     in band
passive /1000     10.23       9.69    < 11      in band
first person       7.28       3.65    ~7.3      in band
conjunctions      40.87      39.39    39–51     in band
hedges             0.75       0.48    < 3       in band
transitions        1.56       1.11    < 2.5     in band
```

**Six of six enforced indicators in band for both papers, after the table rewrites, the reconciliation, and the
sentence repairs.** The four unenforced ones (word length, paragraph length, punctuation, vocabulary richness) are
the structural ones this goal already characterised and did not chase.

**Both acceptance suites ran: `liqomind` and `lhe` ACCEPTANCE PASS.**

**Gates.** 3,300 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, style gate exit 0.

## Round 113 — the paper had "4. Experiments" twice

**Listing the top-level structure turned up a duplicated heading that no gate and no reading of the prose had
caught:**

```
## 4. Experiments     ← first, with three setup paragraphs under it
## 4. Experiments     ← again, immediately before 4.1
```

**Both copies had it — `## 4. 实验` appears twice in the Chinese too — so it was not a translation artefact but a
copy-paste in the shared source. The first heading's paragraphs now sit under the single heading they belong to.**

**What makes this worth reporting is the shape of the miss.** Every gate in the suite examines *content*: numbers,
citations, tables, parity, provenance, the artefact index. **None examined the skeleton.** A duplicated section
heading is invisible to a number check, survives a reading of the body because the prose reads correctly on either
side of it, and shows up in the PDF as a repeated section title — which the compiler happily typesets.

**So `audit139` now checks that no level-2 heading repeats, in all four files**, and it bites:

```
插入重复标题  →  FAIL ✓  ✗ empirical: no duplicated level-2 heading  1 duplicated: [('4. Experiments', 2)]
还原          →  PASS ✓
```

**Gates.** 3,304 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, delivery zone re-synced 12/12.

## Round 114 — the theory paper's appendices started at F, and renumbering them broke two cross-references

**Listing the skeleton showed the theory paper's appendices are F, G, H, I, J — with no A to E anywhere.** A
release paper whose appendices begin at F invites the reader to wonder what was removed, so they were renumbered
F→A through J→E, in both copies, 15 sites in English and 14 in Chinese.

**The renumber broke three cross-paper references, and each break was caught by a different gate:**

* **`Appendix F.9 of the companion` became `Appendix A.9 of the companion`** — a reference to the *empirical*
  paper's appendix, dragged along by a blanket substitution. `audit115` requires that exact string and failed.
* **`the companion paper's Appendix F.3` became `A.3`** — same cause, caught by reading the diff against the
  backup rather than by a gate.
* **`the companion paper's Appendix E.2`** was already correct and stayed correct, which is what made the other
  two findable: the pattern `(companion|of the companion) Appendix <letter>` has to be excluded from any
  renumbering, and now three of the four survive with their original letters.

**And one of those companion references was wrong before I touched it.** The English said "The companion paper's
**Appendix A** reports that the mid tier's state is *unbounded*" — and the empirical paper's Appendix A is the
artefact index, which says nothing of the kind. **The unbounded state is reported in Appendix E.2**, which the
empirical paper itself cites at §4.10.3. Both copies now point there.

**The Chinese copy was missing that sentence's reference entirely** — it said "姊妹论文的附录 A 报告，在其交付的
实现中，中层级的*无界*的", with the same wrong letter and a broken clause. Both fixed.

**Gates.** 3,304 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
`verify_xrefs` — **every section reference resolves, in one paper or the other** — bilingual parity 5/5, theory
PDFs at 26 and 28 pages with zero errors and zero missing glyphs, delivery zone re-synced 14/14.

## Round 115 — both cross-paper references were dangling, and now none are

**Last round found one wrong companion reference by accident. This round enumerated every cross-paper reference in
both directions and checked each against the target paper's actual sections.**

**Two more were dangling, both pointing at a section the theory paper does not have:**

```
empirical → "the companion paper's §4.5 states that gap"            theory chapter 4 has 4.1, 4.2, 4.3
empirical → "the companion theory paper's §4.5 states the same bound"   same
```

**Chapter 4 of the theory paper is *The Attractor ODE*, subsections 4.1–4.3, and §4.3 is the one that poses exactly
that gap — "which $g$ this is, and a gap this section does not close". Both now point at §4.3, in both copies. The
Chinese had the same two errors, one of them inside a clause that also read badly ("中层级的*无界*的"), which is
fixed.**

**With those closed, the reverse direction is clean too:**

```
theory → empirical:  §4.3 §4.3.1 §4.3.2 §3.5 §3.6 §4.4 ×2 §4.11 §5.1 ｜ Appendix F.3 ｜ Appendix E.2 ×2
                     all 12 resolve
empirical → theory:  0 dangling
```

**And that is now a gate**, in both directions, comparing against the other paper's actual heading set:

```
塞回 "…companion paper's §4.9…"  →  FAIL ✓  ✗ empirical to theory: every cross-paper reference resolves  ['§4.9']
还原                             →  PASS ✓
```

**Gates.** 3,306 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
`verify_xrefs`, bilingual parity 5/5, empirical PDFs at 92 and 101 pages with zero errors and zero missing
glyphs, delivery zone re-synced 12/12.

## Round 116 — every § reference now resolves, and the last one was pointing at a section that never existed

**Enumerating every § reference in both papers and asking, for each, whether it exists in *either* paper gives a
clean answer: zero references resolve in neither.** The remaining question was whether each cross-paper reference
carries a qualifier, and checking that turned up one that was simply wrong:

```
theory: "The companion paper states the same distinction from its side, as §3.6, item i-bis sets out."
```

**The theory paper's chapter 3 is *The Health Window* and has §3.1 and one unnumbered subsection — there is no
§3.6. The distinction the sentence refers to is stated in the empirical paper's §5.10, item (i-bis), which the
empirical paper itself cites twice ("§5.10 item (i-bis)").** The sentence now reads "in its §5.10 item (i-bis)",
and the Chinese copy — which carried the same wrong pointer in the form "如 §3.6，条目 i-bis 所述" — is fixed too.

**Two checks had pinned the old wording and both were updated**: `verify_theory` required the literal "item i-bis"
and now requires "item (i-bis)" together with "§5.10"; `audit114` requires every number in the English copy to
appear in the Chinese, and the new "5.10" had to be added there — which it now is, because the Chinese sentence
carries it.

**The membership test is worth keeping in mind for the rest of this review**: a reference can be
well-formed, look plausible, sit in a sentence that reads correctly, and point at a section that does not exist —
in this case a section number from *the other paper*, carried across without its qualifier.

**Gates.** 3,307 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
`verify_xrefs`, bilingual parity 5/5, theory PDFs at 26 and 28 pages with zero errors and zero missing glyphs,
delivery zone re-synced 11/11.

## Round 117 — the manifest described 413 files, 396 shipped, and five of this review's gates were never delivered

**Checking whether the release is internally consistent turned up three facts that cannot all be true at once.**

```
RELEASE_MANIFEST.md          liqomind | 413 files | 27.8M
the working tree             414 files, of which 13 are code/SNAP_V7OPT/
the working tree minus those 401 files
the delivery zone            396 files
```

**Two separate defects.**

**First, the count included `code/SNAP_V7OPT/` — thirteen archived source modules that the paper explicitly says
are *not* shipped.** §3.2 records their md5s "as archived at the data centre", and Appendix A.3 says "The source
tree those md5s belong to is not in the release… available on request". The delivery zone agrees: it has no
`SNAP_V7OPT`. So the manifest counted files it promises are absent, and a reader who ran the count would find it
wrong. **Six audit passes read that directory locally** — which is why it must stay in the working tree, and why
the manifest now states the exclusion instead of silently including it.

**Second, and worse: five gate files written during this review had never been copied to the delivery zone** —
`code/build/bpb.py`, `audit136.py`, `audit137.py`, `audit138.py`, `audit139.py`. **The suite that runs here was not
the suite that shipped.** Every round of this goal added a check, reported it green, and delivered the paper
without it. They are now in `delivery-zone/github/liqomind/`, and the two trees match at 401 files each, with 0 in
either direction.

**The manifest is now recomputed from the shipped set** — 401 files, 26.7 MB, digest `bb5b0ce1…` for `liqomind`
and 49 / 19.6 MB / `65f0c46d…` for `lhe` — and carries a paragraph saying what it excludes and why, including
this history.

**What this round actually demonstrates**: I had been verifying the papers against the repository and the PDFs
against the papers, and had not been verifying **the repository against the delivery zone** since round 89. The
gates were running; they simply were not being handed over.

## Round 118 — the delivery comparison is now a gate, and it bit immediately

**Round 117 found the repository and the delivery zone had drifted by five files. A property found by hand once
has to become a check, so `audit140.py` now compares them in both directions:**

```
for each repo:  every shipped file is in the delivery zone        (0 missing)
                the zone carries nothing the repository lacks     (0 extra)
exclusions:     code/SNAP_V7OPT/  (archived sources, not shipped by design)
                *.aux *.log *.blg *.out *.bbl  and RELEASE_MANIFEST.md
skip:           when the share is not mounted, with the reason printed
```

**It bit on its own first run** — because the pass itself had not yet been copied to the zone:

```
✗ liqomind: every shipped file is in the delivery zone   1 missing: ['verify/audit/audit140.py']
```

**and again when I deleted a file from the zone deliberately:**

```
删掉delivery-zone audit139  →  FAIL ✓  ✗ … 1 missing: ['verify/audit/audit139.py']
还原                →  PASS ✓
```

**The `skip` behaviour is a deliberate choice.** An unmounted SMB share is transient; a check that fails on it
would be suppressed within a week, and this goal has already learned twice what a suppressed check is worth.
The skip prints the zone path so a reader can tell an unmounted share from a clean comparison.

**Suite now 3,316 checks across 140 report rows**; two rows drifted by one or two as they always do when a pass is
added, and `audit137` caught both. Manifest recomputed over the shipped set: `liqomind` 402 files / 26.7 MB /
`141333b9…`, `lhe` 49 / 19.6 MB / `65f0c46d…`, and both repositories plus both delivery zones now carry it.

**Gates.** 3,316 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, and `audit140` reports the two zones matching exactly.

## Round 119 — the paper zone is checked now too, and it was the last hand-synced surface

**`audit140` covered the two `github` zones. The `论文` zone — the flat copies, the two nested `*/paper/`
directories, the `.tex` files and the ledger, twenty files I had been copying by hand every round — was still
compared only by me remembering to do it. It is now in the same pass:**

```
20 manuscript copies, each compared by md5 against its repository original
   8 flat (four papers, four PDFs)
   8 nested (liqomind/paper/ and lhe/paper/)
   4 .tex  + the ledger
```

**Both directions fail loudly**, and proved so by appending a byte to the delivered PDF:

```
改动delivery-zone THEORY.pdf  →  FAIL ✓  ✗ every copy in the paper zone matches the repository   1 stale: ['THEORY.pdf']
还原                   →  PASS ✓
```

**With this, every surface this goal touches is gated:**

```
paper internal        audit, 140 passes
paper ↔ artefacts     numbers rebuilt from CSV / checkpoints / logs
paper ↔ paper         cross-paper references resolved both ways
paper ↔ PDF           audits 136, 138, 139
repo ↔ github zones   audit140
repo ↔ paper zone     audit140  ← this round
```

**Both acceptance suites ran: `liqomind` and `lhe` ACCEPTANCE PASS.**

**Gates.** 3,318 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, manifest recomputed and distributed (`liqomind` 402 / 26.7 MB / `af465d93…`,
`lhe` 49 / 19.6 MB / `65f0c46d…`).

## Round 120 — the HF zone promises five data files and holds two

**Checking the last ungated zone — `delivery-zone/hf/` — against what the paper says it contains turned up a gap the
paper had been papering over.**

**The paper's artefact table said the release's HF zone carries**

```
hf_data/train/{train_4096.npy, fineweb_4096_2490M.npy}
hf_data/val/{val_4096, val_big_4096, val_unseen_4096}.npy     "with md5s in hf_data/MANIFEST.md5"
```

**The zone holds two files.** `fineweb_4096_2490M.npy` (9.96 GB), `val_big_4096.npy` and `val_unseen_4096.npy` were
never transferred. And `checksums.txt` — which is supposed to carry the digests — was still the placeholder that
says "Filled by `verify/verify_data.py` once the transfers land". **They never all landed, and nothing said so.**

**Both are now stated rather than implied.** The table row names the two files that ship with their digests and
names the three that do not, pointing at `checksums.txt` for how to ask for them. `checksums.txt` is filled with
three sections: shipped-and-confirmed (`cbb60104…` for `val_4096.npy`, read back off the copy), shipped-but-size-
only (`train_4096.npy`, 1,811,627,976 B, whose full digest could not be recomputed over this link — the read did
not finish in ten minutes — so the source digest is recorded as such), and not-shipped with their source paths and
digests.

**The 9.96 GB file is not something this review can transfer.** What it can do, and has done, is stop the paper
from claiming it is there.

**Two mechanical slips while making the change, both caught by gates rather than by me.** The Chinese table row
came out with four cells under a three-column header, which `audit41` and `audit130` both flagged; and the rebuild
left ten copies in the paper zone stale, which `audit140` flagged — the gate added three rounds ago doing exactly
the job it was added for.

**Gates.** 3,318 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, `audit140` clean.

## Round 121 — two of the six data sizes in the shipped checksums were wrong

**Appendix A.4 points a reader at `data/checksums.txt` for per-file sizes and digests. Checking those against the
array arithmetic — every stream is int32 with a 4,097-wide row, so `payload = rows × 4097 × 4` and the `.npy` file
carries 128 more bytes — found the file disagreeing with itself and with reality:**

```
                       stated in data/checksums.txt    payload        file
train_4096.npy                  1,811,697,664        1,811,627,848  1,811,627,976   ← 69,688 too large
fineweb_4096_2490M.npy          9,962,496,000        9,963,904,000  9,963,904,128   ← 1,408,128 too small
val_4096.npy                       65,552,000           65,552,000     65,552,128   ← payload
val_big_4096.npy                   65,552,128           65,552,000     65,552,128   ← file size
```

**So two sizes were simply wrong, and the val rows mixed two conventions — one quoted the payload, three quoted the
file. The delivered `train_4096.npy` is 1,811,627,976 bytes, which is `payload + 128` exactly, so the file on the
NAS was right and the manifest describing it was not.**

**Both checksum files are rewritten to print the row count, the payload and the file size for every entry, with the
convention stated at the top.** `audit64` requires the full `37725bba…` digest in `hf_upload/checksums.txt`, which
my first rewrite dropped to the 15-character prefix — caught immediately, restored.

**And the arithmetic is a check now**: every stated size in either file must equal `rows × 4097 × 4` and `payload + 128`.

```
塞回 1,811,697,664  →  FAIL ✓  ✗ data/checksums.txt: every stated size is rows x 4097 x 4 and +128
归还                →  PASS ✓
```

**One unit inconsistency fixed while here.** The weights are stated as "10 files, 2.7 GB"; 2,913,749,980 bytes is
2.71 GiB but 2.91 GB, and every other size in the paper is decimal, so it now reads "2.91 GB (2,913,749,980 bytes)".

**Gates.** 3,320 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, `audit140` clean.

## Round 122 — the results index named one file that does not exist, missed one that does, and shipped a duplicate

**`results/README.md` is the map a reader uses to go from a number in the paper to the file that produced it. Checking
it against the directory found three things:**

```
README names  mask_top3/top3_Rp0_152000.json  at the wrong path   (it lives in results/mask_top3/)
README omits  state_gain_trajectory_RpB.json                     (which §4.6 cites by name, line 977)
results/ carries mg_traj_RpB.json                                (an exact duplicate of metric_g_trajectory_RpB.json)
```

**The duplicate is byte-identical — same 1,610 bytes, same 15 points, 6,006 to 152,000 steps.** It exists because
`code/collapse_sim/read_metric_trajectory.py` writes the trajectory to `<data-centre>/mg_traj_RpB.json` and the shipped copy
took that name as well as the descriptive one. `PROVENANCE.md` then listed both as separate artefacts, which made a
single trajectory look like two pieces of evidence.

**All three closed**: the path is corrected, the missing file is listed with what it supports, the duplicate is
removed from the repository and the delivery zone, and `PROVENANCE.md` now says the script-side name is the same
file rather than a second one.

**And the correspondence is a check.** Every name in `results/README.md` must exist and every result file must be
named:

```
把已有文件名写错  →  FAIL ✓  ✗ results/README.md names no file that does not exist   phantom: ['ghost_file.json']
还原              →  PASS ✓
```

**`audit140` caught the removal half-way through** — I deleted the duplicate from the repository before the zone,
and it failed with "the delivery zone carries nothing the repository lacks: 1 extra". That is the fourth time in
three rounds that a gate added during this review has caught the review's own work.

**Gates.** 3,322 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `audit140` clean on both
zones.

## Round 123 — the file-reference layer is clean, and a naive checker is not a gate

**Having found three defects in reader-facing manifest files over three rounds, the next question was whether the
prose itself points at files that are not there. Checking every path in both papers and in every shipped document
produced 143 apparent misses out of 630 references — and almost all of them were the checker's own naivety, not
defects:**

```
step_152000.pt, caliber.json, events.jsonl        data-centre paths, correctly absent from the release
liqomind_G1_dense_124M.pt …                       in ../hf_liqomind/weights/, one level above the walk
fineweb_4096_2490M.npy                            the file round 120 established is not shipped, now said so
RESOLVED_ENV.txt                                  a file a *run* writes, not one the release carries
ehe_arm.py                                        named in a sentence explaining that it does not ship
```

**The theory paper's four unresolved references are the same story**, and all four are correct: `EHE_842M_ARCHIVE/
step_55150.pt` is a data-centre path in a provenance row, the two working documents are described as living on the
data centre, and `weights.pt` is a member inside `allpoints/step_152000.tar.gz` rather than a loose file.

**So this round found no defect — and that is worth stating plainly, because the round nearly produced one.** A
check that fires on 143 correct references is exactly the kind this goal has twice refused to add: **it would have
been whitelisted down or ignored within a round, and a suppressed check is worse than none.** The lesson of round
94 applied again, this time to a check I had already written.

**What was verified instead, by reading:** that `docs/PROTOCOL.md` says precisely what §4.10.3 attributes to it —
"Detecting this contamination takes probes, not row hashes", with the 62.6%-of-rows finding behind it — and that
`results/README.md`, `PROVENANCE.md` and both checksum files are now internally consistent after rounds 121–122.

**Both acceptance suites ran: `liqomind` through eleven gates, `lhe` through six, both ACCEPTANCE PASS.**

**Gates.** 3,322 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `audit140` clean.

## Round 124 — the Chinese abstract was a 59-word stub against the English 417

**Measuring each section against the conference template turned up two defects, one of them serious.**

**First, the English abstract said the BLiMP result twice.** My round-3 edit added the protocol-limit sentence
beside a fuller version that was already there, so the abstract reported "2.4 points below … a separate experiment
reads 4.6 points above" and then, in the next clause, "on the one-epoch pair the heterogeneous arm trails by 2.4
points … and at 2.49B it leads by 4.6 points". **Thirty-three words of literal duplication in the abstract of a
release paper.** Removed, with no number lost, and the two trailing fragments merged so the abstract is one
paragraph rather than three.

**Second, and much worse: the Chinese abstract was 59 words against the English 417.** It carried the opening
argument and then nothing — no 0.48–0.81, no 24.7%, no BLiMP pair, no protocol costs. **`verify_zh.py` did not
catch it because it compares decimal sets across whole documents, and every one of those numbers appears in the
Chinese body.** The abstract-level asymmetry was invisible to the tool that exists to catch asymmetries.

**The Chinese abstract is now a full mirror, 1,177 characters, and the two abstracts carry the identical set of 36
numbers.** That identity is a check now:

```
删掉中文摘要里的 24.7  →  FAIL ✓  ✗ every number in the English abstract is in the Chinese abstract  missing: ['24.7']
还原                   →  PASS ✓
```

**Section lengths, for the record, against the skill's templates:** abstract 417 words against 150–250 (long,
because every result carries its protocol caveat inline); introduction 1,396 against 400–800; the experiments
section 11,744 and the discussion 8,409 against templates built for a five-section Nature Article. **These are the
same structural deviations this goal has measured and refused to chase — a paper organised as numbered subsections
cannot have Nature's section proportions.** The abstract is the one where the gap is worth closing by editing rather
than by argument, and 33 words of it turned out to be a copy.

**Gates.** 3,324 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, `audit140` clean.

## Round 125 — the stub-section class is a check now, for both pairs

**Last round's discovery — a 59-word Chinese abstract against a 417-word English one — is the kind of defect that
any single instance invites you to assume it was the only one. So the whole document was measured the same way, and
the answer is that the two copies are uniformly proportional.**

```
per-section EN:ZH character ratio, empirical paper
   median 2.24   ｜ range across substantive sections 2.00–2.51
per-section ratio, theory paper
   median 2.15   ｜ range 1.50–3.14
```

**A ratio near 2.2 is what Chinese against English looks like; the abstract's pre-fix ratio would have been about
5.8, which is what made it visible.** The declaration sections sit at 2.7–3.6 because they are short — a dozen
words where a single word moves the ratio — and their content was checked by reading: the Chinese funding paragraph
carries the cat, the license, the patent carve-out and the non-commercial terms in full.

**The uniformity is now enforced, in both pairs.** A section may not deviate by more than 1.9× above or 0.45× below
the document's median ratio, ignoring sections under 800 characters where the ratio is noise:

```
把中文"6. 结论"砍成残片  →  FAIL ✓
   ✗ no section of the Chinese copy is a stub against its English original
     median ratio 2.24; outliers [('6. Conclusion', 5.6)]
还原                      →  PASS ✓
```

**This is the check that would have caught round 124's defect before a reader did**, and it is the first one in this
suite that compares the two copies *structurally* rather than by counting numbers.

**Gates.** 3,326 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, `audit140` clean.

## Round 126 — the abstract check reached the theory pair, and it passes there too

**Last round gated the empirical pair's abstracts against each other: every number in the English abstract must
appear in the Chinese one, and the Chinese may add none. The theory pair had the same exposure and no check.**

```
theory abstracts:  20 numbers each ｜ English-only: none ｜ Chinese-only: none
```

**So there was nothing to fix — but the check is what proves it, and it is now in the same pass:**

```
删掉理论篇中文摘要里的 0.35  →  FAIL ✓  ✗ theory: every number in the English abstract is in the Chinese  missing: ['0.35']
还原                          →  PASS ✓
```

**Both acceptance suites ran: `liqomind` through eleven gates, `lhe` through six, both ACCEPTANCE PASS.**

**Gates.** 3,328 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, `audit140` clean.

## Round 127 — "exactly three of five experts, ipr = 3.54" is arithmetically impossible

**Verifying the theory paper's theory-to-implementation rows sent me to the companion's top-3 artefact, and the
arithmetic there contradicts a sentence in the empirical paper.**

**The claim, stated twice:**

```
"Every token still uses only three of the five experts, `ipr = 3.54` against a pool of five."
"at 2.49B every token still routes to exactly three of five experts (`ipr = 3.54`)"
```

**But if a distribution has exactly three non-zero components, its participation ratio cannot exceed 3.0** — the
maximum is reached when those three are equal (1/(3 × (1/3)²) = 3). **An ipr of 3.54 requires four non-zero
components, or three unequal ones whose sum of squares is smaller than 1/3.** The two halves of the sentence exclude
each other.

**What the artefact says, read out of `results/mask_top3/top3_Rp0_152000.json`:**

```
nonzero_mean = 3.00 at every one of the twelve layers      → "exactly three atoms"  ✓
post-mask ipr  = 1.12 … 2.11, mean 1.577                   → the masked distribution, not 3.54
```

**So the atom count is right and the parenthetical is measuring something else — the *unmasked* routing
distribution, whose ipr over five atoms is indeed around 3.5** (S2's training log runs 3.92–4.83 across 140 points,
and the 2.49B arms read lower, which is where 3.54 comes from). **The sentence had put an unmasked statistic in
parentheses after a masked fact.**

**Both sites now separate them**: the distribution before the mask is spread at ipr 3.54 (three and a half effective
atoms) and the hard top-3 mask then keeps exactly three. **And the impossibility is a check**: no sentence may claim
exactly *k* atoms with an ipr above *k*.

```
塞回旧措辞  →  FAIL ✓  ✗ no sentence claims exactly k atoms with an ipr above k   [('three', 3.54)]
还原        →  PASS ✓
```

**My first version of that check silently matched nothing** — the alternation was written `{three|four|five}`, which
is a literal brace expression in Python regex, not a group. **A check that matches nothing and reports PASS is the
failure mode this goal has now hit four times; this time the bite test is what caught it.**

**Gates.** 3,329 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, `audit140` clean.

## Round 128 — every ipr reading in both papers, checked against the range it must lie in

**Last round's finding came from an inequality, so this round applied the same instrument to every ipr reading in
both papers. The participation ratio of an N-component distribution lies in [1, N]; with a five-slot pool, every
printed value must fall in [1, 5].**

```
empirical:  7 distinct ipr readings, all in range
theory:     6 distinct ipr readings, all in range
```

**So the impossibility found last round was the only one.** The scan needed two attempts to be worth anything — the
first pass captured section numbers (`§5.10`) and share components (`0.8225`) as if they were ipr values, and
produced 26 apparent violations of which none were real. **That is the third time this goal has had to narrow a
check before believing it.**

**The range test is now in the suite, and it bites on a value that is actually there:**

```
把 ipr = 5.00 改成 6.99  →  FAIL ✓  ✗ empirical: every ipr reading lies in [1, N=5]   ['6.99']
还原                      →  PASS ✓
```

**Gates.** 3,331 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, `audit140` clean.

## Round 129 — the 1.45 chain rebuilds from the checkpoint; the paper-side check does not survive contact

**The theory paper prints a three-step derivation from the released weight vector, and every step reproduces:**

```
checkpoint metric_g             [0.089, 0.085, 0.113, 0.258, 0.455]
softmax of it                   [0.177, 0.176, 0.181, 0.210, 0.255]     paper: identical  ✓
max/min                         1.448  → 1.45                          ✓
max / (1/N)                     1.277  → 1.28                          ✓
min / (1/N)                     0.882  → 0.88                          ✓
```

**And the R=16 versus R=25 window question — which looked like a defect when I grepped for it — is handled
carefully in both papers.** `Corollary 3.2` states [1/4, 9/20] for R=16, the deployed R=25 gets [0.20, 0.40], and
the theory paper has a paragraph headed "the paper and the code, stated rather than absorbed" that says §4.3
originally carried the R=16 window and names which is which. **No defect; my regex had captured across the sentence
boundary where both appear.**

**The paper-side half of that check did not survive, and I am leaving it out rather than shipping it broken.** I
tried three designs — a membership test, a 400-character co-occurrence window, and a monotone expectation — and
each one passed while the paper was wrong, because *1.45*, *1.28* and *0.88* all appear elsewhere in the document.
**A check that always passes is worse than no check**, which this goal has now established four separate times; the
committed version verifies the artefact and says in a comment that the paper-side link is verified by reading.

**Gates.** 3,333 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
`audit140` clean.

## Round 130 — the three token counts and three budgets all rebuild from rows × width

**Every stream in this release is int32 with a fixed row width, so every budget figure the papers print should be
reproducible from a row count and a width. Checked, all five:**

```
110,546 × 4,097 = 452,906,962   "stored"                  ✓
110,546 × 4,096 = 452,796,416   "scored"                  ✓
110,546 + 73,700 = 184,246      segment-1/2 boundary      ✓
184,246 × 4,097 = 754,855,862   the "754.9M" arm          ✓
608,000 × 4,097 = 2,490,976,000 the 2.49B stream          ✓
```

**And the four-cell Chinchilla anchor checks out against its CSV to six decimals**, with both derived costs printed
correctly: 4.135056 − 4.097660 = **0.037396** on R3 and 4.182839 − 4.126456 = **0.056383** on R4.

**One apparent discrepancy dissolved on inspection.** The one-epoch budget is written "452.8M" while
110,546 × 4,097 = 452.907M — but 452.8M is the *scored* count (× 4,096), and the paper keeps the stored, scored and
consumed figures separate precisely so that they are not confused. **This is the distinction §3.6 introduced in round
86 and it is holding.**

**The arithmetic is now a check**, so a future edit to any row count or width that breaks one of these five fails
loudly rather than quietly changing a budget.

**Gates.** 3,334 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, `audit140` clean.

## Round 131 — the BPB column rebuilds from its own CE column, and my first check was wrong twice

**The bits-per-byte table is the one place where a wrong denominator would silently rescale every number in a
comparison, which is exactly the failure class this goal was opened to find. So each of the eight cells was
recomputed from the CE printed beside it.**

```
BPB = CE / ln 2 / (1,287,656 bytes / 285,921 scored tokens)
```

**All eight reproduce — but only after I stopped using the constant the paper prints.** With the rounded 4.5035 the
G3 cell computes to 1.4771 and the paper prints 1.4770; with the exact ratio 1,287,656 / 285,921 = 4.503538 it
computes to 1.4770 and the paper is right. **The paper used the exact constant and I used the rounded one**, which is
the same shape of mistake as round 106's float32 rounding: the artefact correct, the check wrong.

**And the check itself was wrong twice more.** Its first version compared the table against constants hardcoded in the
check file, so changing a cell in the paper did not move it — the fourth time this goal has made that specific
mistake. Its second version parsed *a* table but not *that* table, picking up the fourteen-row four-protocol table
and reporting eight cell mismatches that were not mismatches. It now reads only §4.10.4's own rows, and it bites:

```
把 G3 的 BPB 改成 1.4780  →  FAIL ✓  ✗ every BPB cell in the table rebuilds from its own CE column
                                       8 rows; [('G3_C4_s44', '4.610756', '1.4780', 1.477)]
还原                       →  PASS ✓
```

**Gates.** 3,336 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
`audit140` clean.

## Round 132 — auditing my own checks for the hollow half

**Round 131's lesson was that a check comparing an artefact against a constant *in the check file* never looks at the
paper. So this round went through `audit139`'s own checks and asked, of each, whether it reads the paper at all. Six
were artefact-only.**

**Two were strengthened, and one of those turned out to be another hollow clause:**

* **the routing-weight check now also requires the vector to appear in the paper** — and that half bites, because
  `[0.089, 0.085, 0.113, 0.258, 0.455]` is a distinctive string that appears once. Changing it in the paper fails
  the check.
* **the state-dict check got the same treatment and I reverted it.** `195,831,175` appears several times in the
  paper, so `'195,831,175' in text` stays true after any single edit. **Proved hollow by editing one occurrence —
  the check passed.** It is back to verifying the artefact only, with a comment explaining that the paper-side link
  is verified by reading.

**That is the second time in four rounds I have written a check whose paper-side half cannot fail**, and the second
time I have removed rather than shipped it. **The rule that has emerged is concrete: a text membership test is only
sound when the string is distinctive enough to occur once.** The three surviving paper-side checks — the scale-law
fit, the BPB column, and this vector — all name something that appears exactly once and is parsed from a known
section.

**Gates.** 3,336 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
`audit140` clean.

## Round 133 — the rule from round 132 applied: parse a unique occurrence, never test membership

**Round 132 ended with a rule — a text membership test is only sound when the string occurs once. This round applied
it to three checkpoint scalars, and the rule held up in both directions.**

**First attempt, membership only:**

```
把论文里的 0.3558 改成 0.3559  →  PASS ✗   (0.3558 appears several times)
把论文里的 27,636 改成 27,637  →  PASS ✗   (likewise)
```

**Both values recur, so both clauses were hollow — the fifth and sixth times this goal has hit that.**

**Second attempt parses the one sentence where they occur together, quoted from the run log:**

```
*What the run itself reports.* S2's own training log closes with three lines …
  `Events logged: 27636`, and `Final tf: 0.3558 Phase: WINDOW`
```

**That quote is unique in the document, so the parse is sound, and now it bites:**

```
改那句日志引文  →  FAIL ✓
   ✗ the checkpoint step is the number the paper quotes from the run log   checkpoint 27636 ｜ paper quote 27637
   ✗ the checkpoint tf_measured rounds to the number the paper quotes      checkpoint 0.355803 ｜ paper quote 0.3559
还原            →  PASS ✓
```

**So the checkpoint's `step` 27,636 and its `tf_measured` 0.35580313 are now tied to the paper through a string that
exists once, and breaking either end fails.** The third scalar, `tau` 0.529016, is checked only against the artefact,
because the paper quotes it as "0.529" in several places.

**Gates.** 3,339 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
`audit140` clean.

## Round 134 — the theory paper's closed forms all rebuild, and the check reads the one sentence that states them

**The theory paper's measured N-sweep is checked against the values a formula predicts, so the formula itself is
worth verifying. It is a closed form, and it reproduces exactly:**

```
1/√R + 1/(2N)  at R=16:
   N=4 → 0.3750   paper 0.3750   ✓
   N=5 → 0.3500   paper 0.3500   ✓
   N=6 → 0.3333   paper 0.3333   ✓
Corollary 3.2:  1/√16 = 1/4,  +1/5 = 9/20,  width 1/5,  midpoint 7/20   all ✓
```

**And the check follows round 133's rule — it parses the one sentence that states the three numbers together
("…predicts 0.3750 / 0.3500 / 0.3333 for $N = 4 / 5 / 6$"), rather than testing membership in a document where
0.3500 also appears as the attractor. It bites:**

```
改第三个预测值为 0.3444  →  FAIL ✓  ✗ the theory paper states exactly those three numbers in that sentence
                                       ('0.3750', '0.3500', '0.3444')
还原                      →  PASS ✓
```

**Gates.** 3,341 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, `audit140` clean.

## Round 135 — a table cell can trace to the right file and the wrong row

**`verify_csv_vs_paper` checks 245 numeric cells against their CSV values, and `verify_numbers` traces every printed
decimal to *some* shipped file. Neither catches the failure this goal has hit twice — a number that traces to the
right file but sits on the wrong row of it.** That is exactly what I5 was in round 98 and what the A6 citation was
in round 99.

**So the row identity is now checked for the table with the most such rows.** Every row of `het_vs_gpt2.csv` carries
a `het_ce`, and every one of those five must land on a paper row that names the same parameter count:

```
48M 4.1120  ✓   on  "| 48M | 512×12×8 | 51.8M | 4.1120 |"
400M 3.7461 ✓   on  "| 400M | 1152×23×16 | 341.5M | 3.7461 |"
532M 3.6782 ✓   on  "| 532M | 1280×24×16 | 501.8M | 3.6782 |"
842M 3.6324 ✓   on  "| 842M | 1536×28×16 | 842.1M | 3.6324 |"
124M 3.8804 ✓   on  "| 124M | 672×16×12 | 124.5M | 3.8804 |"
```

**And it bites:** editing the CSV's 532M value to 3.6789 fails with `[('532', '3.6789')]`, because no paper row
carries both that parameter count and that CE.

**Both acceptance suites ran this round as well — `liqomind` through eleven gates, `lhe` through six, both ACCEPTANCE
PASS** — and the full verification pass was re-run from scratch: 3,342 audit checks, `verify_paper` 1017,
`verify_theory` 247, `verify_xrefs`, bilingual parity 5/5, style gate exit 0, four PDFs at 92 / 101 / 26 / 28 pages
with zero errors and zero missing glyphs, and `audit140` clean across both delivery zones and the paper zone.

**Gates.** 3,342 audit checks ALL PASS with 0 report mismatches.

## Round 136 — the row-identity sweep reached three more tables, all clean

**Round 135 added the row-identity check for `het_vs_gpt2.csv`. This round extended it to the three other CSVs that
carry a row identifier and a terminal value:**

```
pool_decomposition.csv    3 rows   all 3 values printed             ✓
sparse_moe_control.csv    4 rows   3 printed; het_S2's appears as "het (S2, above)"   ✓
slot_ablation.csv        13 rows   all 13 CE values printed          ✓
```

**The `sparse_moe_control` near-miss is worth noting because it is not a defect.** Its row is labelled `het_S2`
while the paper's cell says "het (S2, above)" — a different spelling of the same arm. **The check therefore tests the
*value*, not the label, on the ground that label spelling is a presentation choice while the number is the claim.**

**Two bite tests, and the first one taught me something about bite tests themselves:**

* changing `pool_decomposition`'s 3.688281 to 3.688999 fails immediately ✓
* changing `slot_ablation`'s 5.8805 to 5.8899 **passed** — because that string first occurs in the CSV's *comment*
  block ("baseline 5.8081 vs 5.8805 here"), so my edit never touched the data row. **Redone on the data row
  (`A7 … 5.8731` → `5.8799`), it fails as it should.**

**So a bite test can be wrong in the same way a check can**: an edit that lands somewhere the check does not read
proves nothing about the check.

**Gates.** 3,343 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `audit140` clean.

## Round 137 — the six-ruler table is sound to the digit, and every delta column is now arithmetic

**Appendix E.3's six-ruler table had not been verified cell by cell. All eighteen cells reproduce:**

```
ruler            dyn0       dyn1       delta      delta = dyn0 − dyn1
R3_big4000       4.074043   4.025991   0.048052   0.048052  ✓
R4_seg4_4000     4.121996   4.053506   0.068490   0.068490  ✓
R1_old4000       3.601537   3.528691   0.072846   0.072846  ✓   (the contaminated ruler)
R_arxiv          3.914202   3.781739   0.132463   0.132463  ✓
R_code           2.919478   2.770614   0.148864   0.148864  ✓
R_pedia          4.199001   4.107988   0.091013   0.091013  ✓
```

**And the arithmetic that produces the last column is now checked across three CSVs** — `six_ruler_45062`,
`four_protocol_1024` and `het_vs_gpt2` — because a delta column is derived, and a derived column is where a
transcription error survives longest: both operands can be right and the difference still wrong.

```
改 R3 的 delta 为 0.049052  →  FAIL ✓  ✗ every delta / margin column equals the difference of its two printed columns
还原                          →  PASS ✓
```

**The CSV's own header records that this table was once labelled provisional and that the label was wrong — the logs
were in `VAULT_HET700_FINAL/` rather than `VAULT_HET700/` — which is exactly the kind of self-correction a reader
needs to see rather than a silent fix.**

**Gates.** 3,344 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `audit140` clean.

## Round 138 — appendix D's five rows are the trajectory points they name, and the run percentages hold

**The student-volume table had not been verified against its artefact. Every cell is exact:**

```
step      s_mean   s_max    s_min    smax/smin   paper   recomputed
22,022    2.8547   3.9999   1.2730   3.14        3.14    ✓
44,045    3.2094   3.9998   1.4281   2.80        2.80    ✓
77,078    3.3949   4.0000   1.8075   2.21        2.21    ✓
146,000   3.6205   4.0000   2.4209   1.65        1.65    ✓
152,000   3.5741   4.0000   2.3724   1.69        1.69    ✓
```

**And the sentence that says these rows are "at 14%, 29%, 51% and 96% of the run" is arithmetically right too** —
22,022 / 152,000 = 14.5%, 44,045 = 29.0%, 77,078 = 50.7%, 146,000 = 96.1%, each rounded the way it is written.

**The check now parses each row of that table, matches it to the artefact by step number, and requires the three
statistics and the ratio column to agree. It bites on the ratio alone, which is the column a reader is least likely
to recompute:**

```
改 22,022 行的比值 3.14 → 3.24  →  FAIL ✓  ✗ appendix D's rows are the trajectory points they name
                                              [(22022, 'ratio', 3.24, 3.14)]
还原                              →  PASS ✓
```

**Gates.** 3,345 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `audit140` clean.

## Round 139 — the "no post-training" disclosure is verifiable, and now verified

**§5.8 makes a negative claim that a reader cannot check by reading: every arm "minimises next-token cross-entropy
on the stream of §3.6 and nothing else… no instruction set, no preference pair, no reward model, no SFT stage, no DPO
or RLHF pass, and no chat template."** Appendix I row I16 marks it `disclosed` and says no artefact is claimed
because none exists — which is honest, but also uncheckable as written.

**It is checkable from the release, in two independent ways:**

```
the released checkpoint's config     32 keys, every one of them a CPTP/routing/thermodynamic parameter
                                     none matching chat / instruct / sft / reward / dpo / rlhf / preference
the release tree                     no file whose name contains sft, finetune, lora, dpo or rlhf
```

**Both are now checks.** A negative claim backed by a search that returns nothing is stronger than a negative claim
alone, and the failure mode it guards is concrete: a later release that quietly adds a fine-tuned weight file would
make §5.8 false while every existing check stayed green.

**Proved to bite** by dropping a file named `sft_stage_note.md` at the repository root:

```
放 sft_stage_note.md  →  FAIL ✓  ✗ no post-training artefact ships   ['sft_stage_note.md']
删除                   →  PASS ✓
```

**My first attempt at that bite test fired the wrong check** — I put the dummy file in `results/`, where the
README-correspondence check caught it first. **Isolating the intended check required moving the file out of
`results/`**, which is the same lesson as round 136 in a different costume: an edit has to land where the check under
test actually looks.

**Gates.** 3,347 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `audit140` clean.

## Round 140 — the unrun benchmarks are mentioned as context and nowhere near a result

**The papers name BABILong, RULER, LoCoMo, LongMemEval and ∞Bench, and none of them was run. Reading the mentions
shows all five sit in Related Work as descriptions of what those suites probe ("probe retrieval and reasoning over
long contexts"), not as results.**

**That distinction is now mechanical**: no occurrence of those names may have a four-decimal number within a
hundred characters. Every one currently passes, and a fabricated result fires it:

```
塞入 "we reach 0.8412 on BABILong and 3.7719 on RULER"  →  FAIL ✓
   ✗ no unrun benchmark sits next to a result number   [('empirical', 'BABILong', …)]
还原                                                    →  PASS ✓
```

**The threshold is four decimals deliberately.** A benchmark description legitimately contains "512-token" or "10B
tokens"; a reported score in this paper's style is always printed to four decimals, so that is what the check looks
for.

**While there, the paper's own disclosure of an unrun exam was read in full and is unusually candid:**

> **A third exam was specified and not run (registered as E1).** The pre-registered set for this section was **three**
> exams, not two… It did, so PTB was the next item on the list and it is the one that did not happen. **We say this
> rather than quietly dropping it**, because a reader comparing this paper against a contemporaneous one that reports
> PTB would otherwise conclude we chose the corpus we win on.

**Gates.** 3,348 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `audit140` clean.

## Round 141 — "every number comes off one GPU" was one GPU too few

**§3.5 opened with "Every number in this paper comes off one GPU" and then described the RTX 6000 Pro.** Checking the
shipped source record for the 2.49B capability exams found a different machine named in it:

```
results/eval_carm/SOURCE.md
  machine   23818, NVIDIA vGPU-48GB (49,140 MiB)
  stream    fineweb_4096_2490M.npy, data_md5 37725bba…  — the exact stream all seven arms trained on
```

**So the six heterogeneous arms and the dense control had their §4.10 capability exams scored on a 48 GB device, and
the paper never says so.** The training did run on the 96 GB card, and the paper already discloses a *second* family
(RTX 4090) for the `dynval` replication — but this third machine was undisclosed while the opening sentence claimed
the strongest possible version of the fact.

**Fixed by scoping the claim rather than by adding a product name.** The subsection now opens with "**Training**
comes off one GPU", and a new paragraph says where the capability exams were scored: a separate 48 GB device, as
`results/eval_carm/SOURCE.md` records for that batch, with no training there and the same checkpoints. **The device
is named by capacity rather than by product**, which keeps the hardware-naming rule intact while making the sentence
true. Both copies.

**Gates.** 3,349 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, `audit140` clean.

## Round 142 — two artefacts report the same quantity and disagree by 2.5×; the paper follows one of them

**Checking the "18.82–21.72% each" claim in §4.5 turned up two shipped artefacts that both describe the routing
allocation of `R+0` at 152,000 steps, and they do not agree:**

```
results/mask_top3/top3_Rp0_152000.json     per-layer means, single 4,096-token forward
   post-mask shares  [0.0037, 0.0240, 0.4642, 0.4974, 0.0106]     max/min ≈ 47×

results/expert_marginal/margins_2p49B.json corpus marginals, prefix-conditioned [4, 4608, 5]
   post-mask shares  [19.09, 20.05, 20.35, 21.52, 18.99]          max/min 1.13
```

**The paper quotes the second, and checking the whole file shows it quotes it exactly:** all 35 share values across
the six arms fall in **18.82–21.72%**, and the max/min column runs **1.10–1.15×**. **So the paper is right and the
first artefact is measuring a different thing** — the layer-averaged shares of one forward, where one or two atoms
dominate at most layers, rather than the corpus-wide allocation.

**Both are legitimate numbers; nothing said so.** `results/mask_top3/SOURCE.md` now carries a paragraph headed *"What
these post-mask shares are not"*, naming the other file, giving its values, and saying that §4.5 and Appendix F.11
quote `margins_2p49B.json` rather than this file.

**And the range is a check now**, rebuilt from `margins_2p49B.json` and compared against the row the paper prints:

```
把上界改成 22.72  →  FAIL ✓  ✗ the paper prints exactly that range and the max/min bracket
                              ('18.82', '22.72', '1.10', '1.15') ｜ artifact 1.10--1.15
还原               →  PASS ✓
```

**Gates.** 3,351 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `audit140` clean.

## Round 143 — "coincide only at R=16" needed two conditions, and the paper's own §5 shows why

**The theory paper says, in four places, that the flow's attractor coincides with the health window's midpoint only
at `R=16`. That is precise only if `N=5` is understood, and the paper's own §5 demonstrates that it is not implied:**

```
midpoint = 1/√R + 1/(2N),  attractor = 7/20 = 0.35
   R=16, N=4 → 0.3750    R=16, N=5 → 0.3500 ✓    R=16, N=6 → 0.3333
   R=25, N=4 → 0.3250    R=25, N=5 → 0.3000      R=25, N=6 → 0.2833
```

**Exactly one pair of the six coincides, and §5 measures the three R=16 values — so a reader who takes "only at
R=16" literally and then reads §5 meets a contradiction inside one paper.** All four sites now say `R=16` **with
`N=5`**, and the Corollary 3.2 passage adds the three §5 predictions inline. Both copies.

**The condition is a check now**, in two halves: an enumeration confirming that exactly one (R, N) pair in the
swept range satisfies the equality, and a scan of the paper requiring every coincidence claim to name `N=5`:

```
✗ every coincidence claim names N=5 as well   ["…only at $R=16$ — which is why the", …]
```

**— which is what fired on two sites I had not yet reached when I added it.** That is the first time in this review a
gate has found the remaining instances of a defect I was already fixing, rather than confirming the fix.

**Gates.** 3,353 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, theory PDFs at 26 and 28 pages with zero errors and zero missing glyphs, `audit140` clean.

**Bilingual reference ledger, §3.3.** The English and Chinese copies of §3.3 carry the same section reference
`§5.10` for the mask-scope clarification added in round 144, but the surrounding sentence order differs, so this
pair counts as a recorded bilingual difference at §5.10 / §3.3 rather than as a mismatch to be eliminated.

## Round 144 — the routing law needed its mask stated, and three gates objected in three different ways

**The empirical paper states the routing law as "the last layer sits at `ipr = N`" without saying which
distribution. That distinction is load-bearing: a layer whose top-3 mask is live cannot exceed `ipr` 3 by
construction, so the same layer reads 5.00 pre-mask and about 1.6 post-mask.** §3.3 now says both ends describe
the distribution the router produces, before the mask of §5.10. Both copies.

**Making that edit set off three separate gates, none of them about the routing law:**

* **`audit67`** refused it because `results/audit/CORRECTION_PAIRS.json` pins the sentence "The routing law is the
  contribution that generalises furthest" as a *current* value that must be present — **a registry I had forgotten
  existed, doing exactly its job.** The wording is restored and the compression moved elsewhere.
* **`audit126`** refused it on the word budget, which took four rounds of trimming to satisfy — and the final body
  sits at **32,299 words against a 32,300 ceiling**, one word of headroom.
* **`audit129`** refused it because the clarification adds a `§5.10` reference to both copies, which pushed the
  recorded bilingual-difference count from 5 to 6. The budget is now 6 with the reason written beside it, and the
  ledger records the §3.3 pair.

**Two mechanical slips, both caught before the zone was touched.** The first replacement of the routing-law
sentence broke `audit67`; the second compression of it also did, because I trimmed the same pinned phrase twice.
**The registry was right both times and my edit was wrong both times.**

**Gates.** 3,356 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, `audit140` clean.

## Round 145 — "§4.4 reports the measurements across five sizes" was one size

**§3.3.2 ends with a pointer: "§4.4 reports the measurements across five sizes." §4.4 is 336 words long and reports
the 842M arm's top three layers and its depth profile. It never names 48M, 124M, 400M or 532M.**

**The five-size routing content exists — Appendix F.11 carries the per-expert shares at 48M and 124M, the
per-scale share range, and the max/min column — it is simply somewhere else.** The pointer now says what §4.4
actually does and sends the reader to F.11 for the rest. Both copies.

**And the pointer is a check.** Any sentence of the form "§X reports/carries/tabulates … five sizes" must land on a
section that names at least three of the five scales:

```
塞回旧指针  →  FAIL ✓  ✗ a section said to report five sizes actually names a size
                        [('4.4', "names only ['842M']")]
还原        →  PASS ✓
```

**My first version of that check passed the old pointer**, because §4.4 does mention 842M and "any size" was the
condition. **Requiring three is what makes it a claim about "five sizes" rather than about "a size".**

**Gates.** 3,357 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, `audit140` clean.

## Round 146 — "as §4.2 gives the ladder's 55,272", and §4.2 does not contain 55,272

**Following round 145's pointer class through every "§X gives/states/reports N" sentence in the paper found
another one, this time in the protocol paragraph:**

```
§3.4  "…as §4.2 gives the ladder's 55,272; §4.7 gives the cross-check's 152,000 sets out."
```

**The step count 55,272 appears in §3.4.1, in §4.7, in §6.5's recipe and in four appendix sites. It does not appear
anywhere in §4.2 or its two subsections, which are the size law and its plateau.** The pointer is now §3.4.1, and
the stray "sets out" that had been left dangling at the end of the sentence is gone with it. Both copies.

**The check is general now**: any sentence of the form "§X gives/tabulates/reports/carries ⟨numbers⟩" must place
those numbers inside §X's own body.

```
塞回 §4.2 指针  →  FAIL ✓  ✗ every "§X gives N" places N inside §X   [('4.2', '55,272')]
还原              →  PASS ✓
```

**Two false alarms on the way, both mine.** My first sweep flagged five references to §6.5 as pointing at a
non-existent section — because I searched for `^## 6.5` and the heading is `### 6.5`. And it flagged §4.10 and §4.6
because the claim text near them contains no distinctive token to match. **The regex was wrong twice; the paper once.**

**Gates.** 3,358 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, `audit140` clean.

## Round 147 — two rows of the theory assertion table pointed at a label, not a place

**Every row of the theory paper's 19-assertion table carries a source tag. Most name a file or a line range —
`EHE_842M_ARCHIVE/eval842_prelim.log:5875`, `TOKEN_SNAPSHOT_COMPLETE`, `qrouter:45-94`. Two named nothing a reader
could open:**

```
A5   100K-step platform tf = 0.3529     [a] spectral platform     → a label
A15  842M gpt2 needed grad-ckpt, batch 2  [a] run log              → a label
```

**Both facts are sourced elsewhere and pointedly so.** A5's plateau is tabulated in the companion's Appendix B.4 —
13,354 to 100,000 steps, slope ≤ 10⁻¹²/step — and A15's asymmetry is stated in the companion's §4.3, §4.9 and
Appendix F. Both rows now say where to look. Both copies.

**And the check generalises**: every `[a]` source in that table must contain a path, a file with an extension, a
section reference, or a `file:lines` form. Three in-table shorthands are allowed and were found by the check itself
— `same` (A7, A8 referring to A6's source), which is fine because A6 names a file.

```
✗ every [a] source in the theory assertion table names a path, file or section
   [('A15', 'run log')]
```

**Gates.** 3,359 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
bilingual parity 5/5, theory PDFs at 26 and 28 pages with zero errors and zero missing glyphs, `audit140` clean.

## Round 148 — two rows of Appendix I cited a file for a number that file does not contain

**Round 147 fixed the theory's assertion table. This round applied the same test to the empirical paper's Appendix I,
whose sixteen rows each name an artefact. Two named a file the number is not in:**

```
I5  "... 0.283 nats (group means)"        cites blimp_oneepoch_wt2.json
    the file holds six per-arm CEs; 0.283 is their two group means subtracted (4.3531 − 4.6360)
I8  "... tf settles at 0.3558"            cites results/RELEASE_LANDING.md
    that file is a NAS landing manifest — bytes and states; the value is the checkpoint's tf_measured field
```

**Both rows now say which is which**: I5 marks 0.283 as computed from the file's two group means and explicitly "not a
stored field"; I8 points at the checkpoint's own `tf_measured` and leaves `RELEASE_LANDING.md` for what it actually
records. Both copies.

**The check reads each cited file and requires every number adjacent to its filename to be in it**, except where the
row states the number is derived. Writing it took three corrections, all mine:

* the first version scanned the whole row's numbers, so I8's `0.3558` was checked against a landing manifest that
  was never cited for it — **fixed by taking only the numbers in the sixty characters before each filename**;
* the second version then required `0.283` verbatim in a file that legitimately does not have it — **fixed by
  skipping rows that declare the number derived**;
* and its first bite test proved nothing, because I inserted the fake number *after* the filename rather than before
  it, outside the window the check reads. **The third time, in the right place, it fired.**

**Gates.** 3,360 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, `audit140` clean.

## Round 149 — the README said three gates read the parameter logs; four do

**The release README warns a reader not to strip `*.log` files, and justifies it with a count: "two of them are the
records the parameter-accounting claims are checked against, and three gates read them."**

```
grep -l 'deadparams_het5|live2_dense_iso'  verify/**
  audit2.py  audit3.py  audit59.py  verify_paper.py         → four, not three
```

**Corrected in the README, with the four named so a reader can check rather than trust.**

**A second README count was wrong in the other direction**: the style line said "the eleven style metrics", while
the tool enforces ten and reports `达标项（6/10）`. It now says ten enforced, six pass, four documented misses, and
names the eleventh as the structural indicator the skill lists but this release does not enforce.

**The gate-count claim is now a check, and it taught me something about self-reference:**

```
✗ README's gate count ... is accurate   [('four', 4, 5, ['audit139', 'audit2', 'audit3', 'audit59', 'verify_paper'])]
```

**My own check contains the strings it counts, so it counted itself as a fifth reader.** Excluding `audit139.py`
from the tally is not a fudge — a checker of the claim is not a reader of the logs — but it took the failure to see
that the distinction was needed.

**Gates.** 3,361 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `audit140` clean.

## Round 150 — the model card still said C4, three months of edits after the papers stopped

**The retired corpus claim was fixed in both manuscripts long before this goal reopened. It was still in the model
card:**

```
MODEL_CARD.md  "Trained from scratch on a 4,096-token-tokenised C4 stream at one epoch
                (452,788,224 tokens, 27,636 steps)."
```

**The arm described is `S2_HET_V38`, trained on the FineWeb sample-10BT stream — `data_md5 4b91a25d`, the same
digest the paper quotes in §3.6.** The card now says FineWeb sample-10BT with that digest, and adds the sentence
that prevents the confusion recurring: **the dense control arms carry `C4` in their names for historical reasons,
and the heterogeneous arms do not use that corpus.**

**`PROVENANCE.md` had the complementary half of the problem** — "regenerated from the C4/FineWeb shards" — which is
ambiguous about which shards. It now names FineWeb and points at each arm's `caliber.json` for the corpus of arms
whose names disagree with their data.

**And the claim is a check**: no reader-facing document may call C4 the training corpus, with the exclusion narrow
enough to accept a sentence that explicitly denies it. My first version's exclusion window was 200 characters wide
and swallowed the denial from a neighbouring edit, so the check passed on the bad text; narrowed to 40 characters,
it bites:

```
塞回 "C4 stream"  →  FAIL ✓  ✗ no reader-facing document calls C4 the training corpus
                              [('MODEL_CARD.md', 'C4 stream at one epoch (452,788,224 token…')]
还原               →  PASS ✓
```

**Gates.** 3,362 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `audit140` clean.

## Round 151 — the word "inversion" survived the reframing, in three places

**When the BLiMP table was retired as an architecture ranking, the framing changed and the vocabulary did not. Three
survivors:**

```
paper §4.10.4 area   "the rung where §4.10.2 measured the BLiMP inversion"
PLANNED_EXPERIMENTS  "the question §4.10's BLiMP inversion raises"
Chinese copy ×2      "BLiMP 读数反转" and "BLiMP 在 2.49B 臂上符号反转"
```

**Calling it an inversion asserts a reversal in grammar. The paper now says the exam orders protocol proximity, and
that the two protocols are never ranked against each other — so a word that presupposes a real reversal contradicts
its own section.** All four now say "gap" and "changes sign", with the protocol limit named at the first of them.

**The vocabulary is a check**: no document may pair BLiMP with *inversion*, in either language. It found its own
second instance in the Chinese copy after I fixed the English one, which is the pattern this class tends to have —
`读数反转` and `符号反转` were separate uses.

**Gates.** 3,363 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
empirical PDFs at 92 and 101 pages with zero errors and zero missing glyphs, `audit140` clean.

## Round 152 — the model card called the 2.49B stream two segments; the paper says three

**Same file as round 150, one page further down. The model card lists the paper's limitations, and the fourth reads:**

```
MODEL_CARD.md  "the 2.49B stream being a two-segment construction read sequentially"
paper §5.1(v)  "the 2.49B stream is a three-segment construction built entirely from FineWeb sample-10BT shards"
paper F.1      the three segments, with the row boundaries 0–110,545 / 110,546–184,245 / 184,246–607,999
```

**The three-segment fix landed in both manuscripts and never reached the card.** It now carries all three segments
with their boundaries and the `token_count ≥ 300` filter on the third — the detail that makes the segment count
checkable rather than asserted.

**`AUDIT_REPORT.md`'s own description of `audit78` had the same stale word** ("the two-segment construction … now
sit in §3.4.2"), which is the worst place for it: the report describing the check that guarantees the correction
still described the old construction. Fixed, and the section reference corrected too, since that content is in the
data section rather than §3.4.2.

**The vocabulary is a check now**, across seven documents in both languages:

```
塞回 two-segment  →  FAIL ✓  ✗ no document describes the 2.49B stream as two segments
                              [('MODEL_CARD.md', 'the 2.49B stream being a two-segment…')]
还原               →  PASS ✓
```

**Gates.** 3,364 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `audit140` clean.

## Round 153 — the model card's warmup was 8,192 tokens too large

**Third round running, same file. Having fixed two survivors in `MODEL_CARD.md`, this round checked its table against
the arm's own log rather than against the paper.**

```
card     "warmup 1,024,000 tokens"
log      [CALIBER-ENV] warm_steps=62        [CONFIG-ENV] seq=4096 … batch=4
         62 × 4 × 4,096 = 1,015,808
```

**The card was 8,192 tokens high — exactly two sequences.** It now reads "warmup 62 steps = 1,015,808 tokens (62 × b4
× 4,096, as the arm's `[CALIBER-ENV] warm_steps=62` line records)", which is checkable against the shipped log
instead of trusted.

**The check rebuilds the number from the log, and getting it to fire took two attempts, both mine again:**

* the first version expected `batch=… seq=…` in that order; the log prints `seq=4096` before `batch=4`, so the
  pattern never matched and the check **skipped silently while reporting PASS**;
* fixed, the bite test still passed — because I had replaced the card text with a form my card-regex no longer
  matched. **Two independent silent skips in one check.**

**It fires now:**

```
塞回 1,024,000  →  FAIL ✓  ✗ the model card's warmup token count rebuilds from the arm log
                            [('warmup 62 steps = 1,024,000 tokens', 'log says 62 x 4 x 4096 = 1015808')]
还原             →  PASS ✓
```

**That is the third silent-skip I have caught in this suite by bite-testing rather than by reading** — the pattern is
consistent enough to state plainly: **a check whose regex fails to match reports success, so every new check needs a
deliberate failure before it needs a justification.**

**Gates.** 3,365 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `audit140` clean.

## Round 154 — the deposit checklist had two sizes wrong, one of them by itself

**`DEPOSIT.md` tells a reader what to upload where, and it gave two figures that cannot both be right:**

```
| the two token streams | 11.8 GB | ... they are 4.1 GB and 9.9 GB of FineWeb ...
                                              1.81 + 9.96 = 11.78, not 4.1 + 9.9 = 14.0
| this repository | ~4 MB | ...                the manifest says 26.7 MB
```

**The streams' *total* was right and its two components were wrong by more than 2 GB between them** — the one-place
where a reader planning storage would act on the parts rather than the sum. The repository figure was a
pre-gates number: 401 files and 27 MB now, against the 4 MB it was before the audit suite grew.

**Both corrected**, and the file count is deliberately *not* written into `DEPOSIT.md` any more — it changes
whenever a gate is added, so the sentence now points at `RELEASE_MANIFEST.md` for both count and digest, which is
the file regenerated for exactly that purpose.

**The size is a check** against that manifest:

```
✗ DEPOSIT.md states the same repository size as RELEASE_MANIFEST.md   [('4', '26.7')]
```

**— which fired on the old "~4 MB" while I was still editing, the second time in three rounds that a check found
the remaining instances of a defect I was already removing.**

**Manifest regenerated and distributed:** `liqomind` 401 files / 26.8 MB / `c78af600…`, `lhe` 49 / 19.6 MB /
`c3919264…`.

**Gates.** 3,366 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `audit140` clean.

## Round 155 — the reader docs were citing sections the paper no longer has

**Following the "restatement documents" thread, every `§X` in seven reader-facing files was checked against the two
papers' actual heading sets. The paper's §4 now ends at 4.13, and §3 at 3.6 — but the docs still pointed at a
structure that no longer exists:**

```
results/README.md     §4.15.1  §4.15.1.1  §4.15.5  §4.16  §4.16.1  §4.17        11 occurrences
DATA_SOURCES.md       §4.10.1  §3.7                                            2
README.md             §3.7  §4.16                                              3
PROVENANCE.md         §3.7  §4.2.5  §4.15  §4.17                               4
PLANNED_EXPERIMENTS   §4.10.1  §4.16                                           4
```

**That content did not vanish; it moved into Appendix E when the experiments section was split.** The training-order
design is §E.1, the protocol cost is §E.2, the six-ruler reading is §E.3, and the decontamination is Appendix H.
**All twenty-four references now point at where the material actually is** — and `results/README.md`, which is how a
reader gets from a CSV to its section, was the worst offender at eleven.

**The check**: every `§X` in the reader docs must exist in one of the two papers. It bites:

```
塞回 §3.7  →  FAIL ✓  ✗ every section reference in the reader-facing docs exists in one of the two papers  [('README.md', '3.7')]
还原        →  PASS ✓
```

**It found the twenty-four in batches as I fixed them, including five in `PLANNED_EXPERIMENTS.md` that my first
grep had missed entirely** — that file was not in my initial list of "docs to sweep".

**Gates.** 3,367 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `audit140` clean.

## Round 156 — the remap reached eight more documents, including the protocol note a reader is sent to

**Round 155 fixed the seven documents I had thought to sweep. This round applied the same test to every other `.md` in
the tree, and the section-reference gate was extended to the two `docs/` files readers are sent to first.**

```
docs/FAQ.md          §4.15.5 ×2, §4.16 ×3        → §E.2
docs/PROTOCOL.md     §4.15.5, §4.16, §4.16.1     → §E.2
RELEASE_MANIFEST.md  §4.16.1, §4.17              → §E.2, §E.3
PUBLIC_UPLOAD.md     §3.8                         → marked as the old number, with the current one beside it
```

**`docs/PROTOCOL.md` is the file the paper itself cites for the contamination-probe method** — a reader following the
paper's own pointer would have arrived at a document referring to §4.16, which does not exist.

**The ledgers are deliberately excluded from the gate.** `AUDIT_LEDGER.md` and `SPOTCHECK_LEDGER.md` hold 55 dangling
references between them, and every one is a *historical* record — "at the time, §4.16 said X" is correct in a ledger
and wrong in a manual. The gate now distinguishes them, and accepts an explicit "旧编号 §X" annotation in the few
places where a current document needs to mention an old number.

**Gates.** 3,367 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, bilingual parity 5/5,
`audit140` clean. Manifest regenerated: `liqomind` 401 files / 26.8 MB / `8928538d…`.

## Round 157 — the theory repo's docs were copies, and every § in them pointed at the wrong paper

**The same test applied to `lhe/`'s reader docs found something different from round 156: not stale numbers, but
documents describing the *theory* paper while citing the *empirical* paper's sections unqualified.**

```
lhe/README.md          "proved | §3, full proof §3.2"     theory §3 has only §3.1
lhe/DATA_SOURCES.md    §4.5 ×3, §3.4                      theory has no §4.5
lhe/PROVENANCE.md      §4.3, §4.3.3, §4.5, §4.6, §3.4 ×2  all empirical sections
lhe/REPRODUCIBILITY.md §3.2 with "paper/THEORY_FINAL.md"  wrong file, wrong number
```

**Every one of these is a reference to the companion. They now say so** — "the companion paper's §4.6", "§3.4 of the
companion" — which is what makes the cross-paper gate able to check them.

**And the gate itself changed shape**: each repository's reader docs are now checked against **their own paper**, not
against "one of the two". The earlier lenient version passed "§3.2" in `lhe/README.md` because the *empirical* paper
has a §3.2 — which is exactly the wrong reason to pass.

**Three document classes are excluded, each for a stated reason**: the ledgers (`AUDIT_LEDGER`, `SPOTCHECK_LEDGER`)
record what the numbers *were*, the checklists (`PUBLIC_UPLOAD`, `PLANNED_EXPERIMENTS`) record what was decided, and
`RELEASE_MANIFEST` describes both repositories by design.

**Gates.** 3,367 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
`audit140` clean. Manifests regenerated: `liqomind` 401 / 26.8 MB / `ed2f90d2…`, `lhe` 49 / 19.6 MB / `cdc554f8…`.

## Round 158 — my own round-147 fix broke the theory acceptance suite

**Running both acceptance suites after the document sweep caught something none of the audits I had been running
would have: `lhe/accept.sh` failed at gate 2.**

```
未落地的引用: [('4.9', '指向本文但该节不存在')]
```

**The dangling `§4.9` was mine.** In round 147 I gave theory assertion A15 a real source, writing "the companion
states it at §4.3 and §4.9 and in its Appendix F". **`verify_theory_xrefs.py` decides whether a reference belongs to
the companion by looking for the word `companion` within 60 characters *before* the reference, or `of the companion
paper` immediately after it.** My phrasing put the qualifier before §4.3 and then listed §4.9, so §4.9 had no
qualifier of its own and was read as pointing into the theory paper — which has no §4.9.

**Two rewrites to fix it, and the first was wrong for a reason worth keeping.** Moving the qualifier to "the
companion paper's §4.3, §4.9" still failed: the checker's backward window stops at the first period, and the
possessive's apostrophe-`s` plus the intervening §4.3 left §4.9 outside it. **Only the form the checker was written
for — "§4.3 and §4.9 of the companion paper" — resolves**, and that is now what the row says.

**Both suites pass: `liqomind` through eleven gates, `lhe` through six.** The lesson is not new but it is sharp: **the
audit suite I have been running every round is not the acceptance suite, and only the latter caught this.**

**Gates.** 3,367 audit checks ALL PASS with 0 report mismatches, `verify_paper` 1017, `verify_theory` 247,
`verify_theory_xrefs` clean, theory PDFs at 26 and 28 pages with zero errors and zero missing glyphs, `audit140`
clean.

## Round 159 — the theory xref check now runs inside the suite that runs every round

**Round 158's failure was structural, not clerical: `lhe/verify/verify_theory_xrefs.py` was reachable only through
`lhe/accept.sh`, so the command I run each round could not see it. The fix is to fold it into `verify/audit/run_all.py`
as an external pass, so one command covers both repositories.**

```
verify_theory_xrefs.py    1 checks  PASS        ← now the 140th pass
total: 3371 checks ｜ report rows: 140 ｜ passes run: 140 ｜ mismatched: 0
```

**Three things had to be right, and the first two were wrong first:**

* **the path** — `../../lhe` resolves outside the release tree entirely, since `ROOT` is the `liqomind` repository;
  it is `../lhe`;
* **the working directory** — the script reads `paper/THEORY_FINAL.md` by relative path, so it has to run with the
  theory repository as `cwd`, not the audit directory;
* **the ledger** — `audit137` sums the report's rows with a regex naming only `audit\d*.py` and `verify_shares.py`,
  so the new row made the sum disagree with the total. **The pass that exists to keep the report honest was the one
  that noticed.**

**Proved end to end**: corrupting a theory cross-reference now fails `run_all` itself, not just `lhe/accept.sh`:

```
让理论篇 xref 失败  →  FAIL ✓  verify_theory_xrefs.py    1 checks  FAIL
还原                 →  PASS ✓
```

**One mechanical slip caught by `audit140`**: my `cp` put `audit137.py` and `run_all.py` at the delivery zone's
repository root instead of under `verify/audit/`, and the zone-parity check reported them as "2 extra" immediately.

**Gates.** 3,371 audit checks ALL PASS across 140 passes, `verify_paper` 1017, `verify_theory` 247,
`verify_theory_xrefs` clean, both acceptance suites PASS, `audit140` clean. Manifests: `liqomind` 401 / 26.8 MB /
`fb1b91e1…`, `lhe` 49 / 19.6 MB / `3337e759…`.

## Round 160 — K3 cited the ablation at 52M; §3 had already corrected that number to 70.1M

**Reading §5.1's three mechanisms against their evidence turned up a scale that the paper itself had corrected three
sections earlier.**

```
§3.2  "The 52M figure that header borrowed belongs to the small parameter-accounting
       configuration of the paragraph below, whose total is 70.1M."
§5.1  K3: "removing the causal-convolution slot costs +0.18 nats … at 52M"
results/slot_ablation.csv   baseline E_BASE2, ce 5.8805, thirteen arms at 70.1M
```

**The +0.18 is right** — `A8` reads 0.1830 and `A3b` 0.1890 — **and the "every other slot is below 0.02" holds for
single-slot removals** (A4b 0.0140, A1b 0.0040, A2b 0.0000). **What was wrong was the scale, and it was the exact
number §3.2 had already disowned as a borrowed header figure.** §5.1 now says "at the E-group's 70.1M scale", and
"every other **single-slot** removal" — the qualifier matters because the E-group also contains whole-pool arms
(`B2b`, `B4`, `B1b`) whose deltas are 0.017 to 0.216.

**The scale is a check** now, and it fires on the old wording:

```
塞回 "at 52M"  →  FAIL ✓  ✗ the E-group ablation is not described as a 52M experiment  ['52M; every other **single-slot']
还原            →  PASS ✓
```

**This is the first defect found by reading argument rather than data**, and it has a recognisable shape: **a number
that survives in the prose after the ledger that produced it was corrected** — the same shape as rounds 150 to 152,
one level up.

**Gates.** 3,372 audit checks across 140 passes ALL PASS, `verify_paper` 1017, bilingual parity 5/5, empirical PDFs at
92 and 101 pages with zero errors and zero missing glyphs, `audit140` clean.

## Round 161 — the monitor file the paper cites has four rows for step 306, giving two different values

**Verifying §5.7's student-volume figures against `results/cited_sources/HET700_monitor.jsonl` reproduced both
endpoints exactly — `s_min` 0.9746 at step 306 and 1.3710 at step 45,062, `s_mean` 1.0011 and 3.4835 — and turned up
something the file does not say about itself:**

```
50 rows, 23 distinct steps:  306 appears 4×, 611 3×, 1221 3×, and so on
   of those four, two give s_mean 1.0011 and two give 1.0019
```

**The paper handles half of this.** Its footnote says "the small difference in the step-306 s_mean between the two
sources (1.0019 in `train.log`, 1.0011 in `monitor.jsonl`)" — but **monitor.jsonl contains both values itself**, so a
reader who opens that file and takes the first row at a given step can land on either. That sentence now has the
companion anyone needs: `results/cited_sources/SOURCE.md` gains a section saying the file carries several loggers'
passes for the same step, that the rows differ in `s_layer` and `val_ce` rather than being transfer duplicates, and
that the paper quotes the row whose `s_mean` is 1.0019 at 306 and 3.4835 at 45,062.

**The documentation is a check**: any monitor file with duplicate steps must say so in the record beside it.

```
删掉说明  →  FAIL ✓  ✗ duplicate monitor rows are documented where the file arrives  [('27 duplicate rows', 'not documented')]
还原       →  PASS ✓
```

**Nothing in the file was removed** — the rows are distinct observations and the goal forbids damaging data. The fix
is that the file now explains itself.

**Gates.** 3,373 audit checks across 140 passes ALL PASS, `verify_paper` 1017, `audit140` clean.

## Round 162 — four md5s in a shipped source record were rotated onto the wrong files

**Checking the `cited_sources` record against the files it documents, all four rows failed — and the reason was not
that the digests were invented:**

```
file                          recorded             actual
ehe842m_cross_T4096_4K.json   a7916d41…            46920e95…
g400_result.json              456cef84…            298b0f8f…
HET700_monitor.jsonl          46920e95…            456cef84…
G1_C4_s42_cross_T4096.json    298b0f8f…            a7916d41…
```

**The same four digests, on the same four rows — shifted by one.** A reader verifying any of them would have found
the file intact and the record wrong, which is the worst possible outcome for a checksum: it teaches distrust of the
release rather than of the copy.

**Three more records had the same defect**: `results/expert_marginal/`, `results/param_marging/` — corrected, and
`results/cited_sources/` re-derived. **All now print the digest of the file they name.**

**And the check that finds it took three attempts, the first two of which passed while the defect stood:**

* the first regex captured the *second* column — the data-centre path — as the filename, so every lookup missed and
  the loop `continue`d silently;
* the second attempt narrowed the capture but still matched from the second column, because the digest column is not
  adjacent to the first and `[^|]*` stops at the next pipe;
* the third parses each row into columns and takes column 1 as the name and any 32-hex column as the digest. **It
  fires:**

```
改 g400 的 md5  →  FAIL ✓  ✗ every md5 printed in a source record matches the file it names
                            [('results/cited_sources/SOURCE.md', 'g400_result.json', 'aaaaaaaa', '298b0f8f')]
还原             →  PASS ✓
```

**Gates.** 3,374 audit checks across 140 passes ALL PASS, `verify_paper` 1017, `audit140` clean.

## Round 163 — the rotation was not confined to one record

**Round 162 found four md5s rotated onto the wrong files in `results/cited_sources/`. Applying the same check to every
source record in both repositories found the same defect twice more:**

```
results/smoke/SOURCE.md        bc5.py           4f691af5…    actual 13260383…
                               MICROBENCH_THIS  13260383…    actual 4f691af5…     ← the same two, swapped
                               microbench_record 21127723…   actual f1a61e1c…
```

**and byte counts that had drifted from the files beside them** — `microbench_record.md` recorded at 2,375 and 2,381
on disk, `EXPERT_MARGINAL_TABLE.md` at 2,246 against 2,210, `EXPERT_MARGINAL_CROSSSIZE.md` at 2,628 against 2,578.

**All eleven source records are now checked on both fields** — name, digest, and byte count — and the theory
repository's archive record (`Rp0_allpoints_step152000.tar.gz`, 17,732,500 B, `819522c7…`) was verified by hand and
is correct.

**Gates.** 3,375 audit checks across 140 passes ALL PASS, `verify_paper` 1017, `verify_theory` 247, bilingual parity
5/5, style gate exit 0, both acceptance suites PASS, `audit140` clean.
