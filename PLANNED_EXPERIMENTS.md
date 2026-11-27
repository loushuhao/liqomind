# Planned experiments

Every experiment this paper names as future work or records as not-run, gathered in one
place so that the design decisions are on record rather than scattered through the text.
Each entry states: what would be run, on which checkpoints, roughly what it costs, and what
it would settle. None of these has been run. Where the paper already carries a
results-shaped table for one, the table is empty by design and says so.

Ordering is by cost, cheapest first.

---

## E1. PTB perplexity (the third exam)

Status. RUN at 2.49B; still not run at one epoch. Seven arms were measured on 2026-11-13
(§4.10.3): six heterogeneous arms in both protocols and the dense control at its
best-conditioned one. The one-epoch ladder still has no PTB column, and that is the remaining
gap rather than the exam itself.

What was measured. PTB test split, word-level, GPT-2 BPE, one pass, no truncation, no
shuffling — the protocol registered on 2026-11-01, unchanged. Results live in
`results/eval_carm/` with `SOURCE.md`; the stream was decontaminated against the training
corpus first (Appendix H, zero 50-token overlap).

What. Standard PTB test split, word-level perplexity, GPT-2 BPE (50,257), one pass over
the full split, no truncation, no shuffling. GPT-2's published 65.85 is an anchor and is
explicitly not comparable (different data budget).

On which checkpoints. The six sealed 124M arms already used for WikiText-2 and BLiMP:
`S2_HET_V38`, `S3_HET_V39b`, `S4_HET_V44` against `G1_C4_s42`, `G2_C4_s43`, `G3_C4_s44`.

Cost. WikiText-2 took 15.3 s per arm on one GPU; PTB is about a sixth of the tokens, so
the whole set is under a minute of GPU time.

What it settles. Whether the WikiText-2 result is a corpus effect. WikiText-2 favours the
routing arm by 22.9 PPL; BLiMP favours the dense arm by 2.4 points. A third corpus decides
whether the capability picture is "one win, one loss" or something else.

---

## E2. The same two exams on the 2.49B arms

Status. WikiText-2 and PTB: DONE, seven arms. BLiMP: **8 of 67 subtasks on all six
heterogeneous arms, and the subset is arbitrary** --- those eight were the first eight
downloaded, not a designed selection. **A subset that arbitrary cannot carry a published
number**, which is why §4.10.3 reports it as a demonstration of a protocol confound and not as
a BLiMP result.

What remains, and the two ways to close it. Either run all 67 subtasks on the six arms and
the dense control (roughly 13 GPU-hours on one device), or run the *same eight* subtasks on the
six one-epoch arms (roughly 1.5 hours) --- the second makes the two budgets comparable on an
identical set but confines any conclusion to those eight. **Both are recorded in
`OPEN_ITEMS.md` T4 and neither has been run.**

## E2b. Multi-batch confirmation of the 2.49B expert shares

Status. One batch. §4.6's 2.49B share measurement reads a single archived dump of 18,432
tokens. Six arms agree with each other to within 0.05 of a percentage point, which is strong,
but they are six arms each measured on one batch rather than one arm measured on several.
**Re-running a forward without touching the weights would settle it in about twenty minutes**,
and has not been done.

## E2c. Slot ablation at 2.49B

Status. Not run, and it needs new arms. §4.6's finding that the causal-convolution slot
carries the pool's measurable benefit is a 124M result. At 2.49B the shares are near-even
(1.10--1.15x), so the two rungs may not even be the same phenomenon. Separating them requires
eight 152,000-step arms --- the most expensive item on this list, and not authorised.

What. WikiText-2 perplexity and BLiMP macro-accuracy, same protocol as §4.10.

On which checkpoints. `R+B` (or `C_HET_NOPREFIX`) against `C2_GPT2_FWBIG` — the same pair
§4.7 uses for the cross-entropy comparison, so the two readings sit in one table.

Cost. Minutes. Both arms are already archived at 152,000 steps.

What it settles. Whether the 2.49B cross-entropy lead (0.18 prefix-free, 0.27
best-conditioned) survives a change of metric, or is confined to the register the model was
trained on. This is the cheap version of the question §4.10's one-epoch BLiMP gap raises.

---

## E3. The slot-replacement ablation under domain shift

Status. Not run. §4.10 says explicitly that this is what would separate *specialisation*
from *raw capacity*; §4.13 records the same gap.

What. The 14-arm §4.6 ablation re-measured on the three off-domain rulers (arXiv, code,
pedia) rather than on C4.

On which checkpoints. The 14 E-group arms the ablation already uses — no new training.

Cost. Evaluation only: 14 arms × 3 rulers.

What it settles. Whether the routing arm's BLiMP loss comes from experts having
*specialised* (in which case removing the convolution should hurt it more off-domain) or from
having *less positional capacity* (in which case the ablation matrix should look the same
off-domain as on). Those two predict different ablation patterns, and the paper currently
cannot tell them apart.

---

## E4. Four one-epoch volume-constraint arms

Status. Not run, for a bookkeeping reason §E.2 records: the runs that exist for these
configurations are on the 2.49B stream, so their step-27,636 checkpoints belong to a
different training run and comparing them to 3.6882812 would confound the constraint with
the stream.

What. Constraints off, softcap, projection cap, and cap-plus-spring — each trained to one
epoch on the same 452.8M-token stream as the ladder.

Cost. Four one-epoch runs. On the hardware §6.5 describes, this is the cheapest of the
multi-run items here.

What it settles. Whether the volume constraint is a no-op at one epoch, which would let
the 2.49B constraint findings be carried back to the ladder. §E.2 currently answers the
narrower question (whether the constraint moves the 2.49B endpoint) and says so.

---

## E5. A size above 842M

Status. Not run. §4.13's prediction P2 and §5's limitations both record it.

What. One heterogeneous arm and one dense arm at 1.2B or above, same schedule, same token
budget, same protocol.

Cost. The largest item on this list; §6.5 puts the 842M rung alone at roughly four days
per arm on a single 96 GB device.

What it settles. Whether the five-size law continues past its ceiling, and — more
importantly for §4.2.2 — whether the 842M plateau means *saturation* or *failure at scale*.
The paper states both readings are compatible with one point and does not pick one.

---

## E6. The attractor at N ≠ 5

Status. Not run at scale. §4.13's prediction P3 and §2 record it.

What. Pools of N = 4 and N = 6, trained as far as the N = 5 arms.

Cost. Two pools, geometry held fixed.

What it settles. Whether the fixed point really is 7/20 = 0.35, or whether 0.35 is a
special case. The midpoint formula predicts 0.3750 and 0.3333 for N = 4 and 6; only N = 5 has
been tested.

---

## E7. A fixed-seed permutation of the training stream

Status. Not run. §4.13's prediction P4 and §5's limitation (vi) record it.

What. The same 110,546 rows, permuted with a fixed seed, so the training set is
byte-identical and only the order changes.

Cost. One arm to one epoch, plus the off-domain rulers.

What it settles. Whether the stream-splice transient of §4.7 moves with training order.
P4 was originally framed as a two-way test of the 2.49B comparison; §E.2 then showed that
most of that gap is the protocol's cost, so what P4 still tests is narrower: whether any
residual remains once the protocol is matched.

---

## E8. A quality-stratified curriculum

Status. Designed, not run. §5.4 describes it.

What. Use FineWeb's per-document quality score to build a stratified stream and ask
whether the routing arm's advantage concentrates in one quality band.

Cost. One new stream plus arms.

What it settles. Whether "structure beats scale" is a claim about fit on a particular
register. The paper states the corpus composition qualitatively rather than as percentages a
reader cannot check; this experiment is what would replace that with a number.

---

## E9. A guardrail-fires experiment

Status. Designed, not run. §5 says so directly.

What. Train one arm on a corpus with short documents, where the segment-purity guard
should fire, and measure what it costs.

Cost. One arm plus a purpose-built stream.

What it settles. What the guard does when it is not dormant. The paper reports the guard
as measured-and-dormant and says the blind spots are a property of the architecture rather
than of the corpora; this is the experiment that would put a number on the cost.

---

## E10. Whether an attached library restores what the bounded window loses

Status. Planned, not started. Depends on the library line. Written down here so that the
paper can say an experiment exists rather than leave a blank, and so that the design is fixed
before the data rather than after it. **If the library line does not land, this item is dropped
and nothing else in the paper changes.**

Why this is not just another benchmark. The paper's two context-related weaknesses have
different causes and only one of them is a protocol artefact:

| | cause | fixable? |
|:--|:--|:--|
| a BLiMP arm scored on nine tokens | protocol mismatch — not the shape it was trained on | yes, by adding the 511-token prefix (§4.10.3) |
| LAMBADA's target word sitting outside the 512-token window | structural — the window cannot reach it | only by a larger window or by retrieval |

The library is the retrieval route, so this experiment asks whether attaching it recovers the
structural loss rather than papering over it.

Three arms, one exam.

| arm | window | retrieval |
|:--|:--|:--|
| `LiqoMind` bare | 512 | none |
| `LiqoMind` + library | 512 | evidence injected into the prompt |
| dense GPT-2, matched parameters | full attention | none |

**Four conditions that make the comparison fair, fixed now so they cannot be chosen later to
suit the outcome.**

1. One exam. Same items, same scorer, same tokenizer, official full split, no sampling, no
   per-arm tuning of the prompt format.
2. One scale. 124M against 124M against 124M. A 124M result is not compared with a 7B one.
3. One visible-evidence budget. The library injects a bounded number of chunks, and **the
   dense arm sees exactly those same chunks** --- not the whole document. Without this the
   experiment measures whether one arm was handed the answer.
4. One scoring convention. Macro-average over the official items, reported with its item
   count.

Two exams, because they answer different questions.

- LAMBADA --- natural narrative, standard protocol. Answers *does this matter on real text*.
  Its weakness is that the distance between the target word and the evidence is uncontrolled.
- A needle-in-a-haystack distance sweep --- the fact is planted at 512, 1k, 2k, 4k. Answers
  *where the boundary is*. This one has a controlled variable, which LAMBADA does not.

What would count as a result either way. If the library closes the gap to the dense arm, the
bounded window is a cost that retrieval repays. If it does not, the paper reports that attaching
a library did not recover the structural loss --- which is also a finding, and one the paper would
rather have than not know.

What is not part of this. No new training, no larger model, no long-context suite at 8K-128K
(HELMET, RULER, ∞Bench, LongBench): this model trains at 4,608 tokens and those suites are
designed two to twenty-eight times beyond it. §5 states that limit.

## E11. What makes the margin narrow from 532M to 842M

Status. Planned, not started. Registered because §4.11 reports the narrowing and does not explain it, and an
unexplained observation is worth less than a registered one.

**The prediction, stated so that it can fail.** The narrowing is attributed in the text to one of two candidates:
saturation of the ladder itself (§4.2.2 documents that the 842M rung is over-depth for its size), or the memory
branch's asymmetry at that width (§4.8). A fourth arm at 842M whose memory state is bounded the way the
`R+A` arms bound theirs decides between them:

| arm | size | memory state | predicted margin vs matched dense |
|:--|:--|:--|:--|
| the existing rung | 842M | unbounded | **0.334** (measured) |
| the new arm | 842M | bounded as in `R+A` | **> 0.45** if saturation; **≈ 0.334** if the asymmetry is the cause |

**What would falsify the prediction.** A margin between 0.40 and 0.45, or one that moves the ladder's slope
rather than the single rung, would mean neither candidate is the explanation and the section's framing is wrong.
That outcome is worth recording, not hiding: it would say the 532M→842M narrowing is a third thing.

**Cost.** One 842M arm at the ladder's budget. ~4 GPU-days on the hardware of §6.5.

## E12. Whether the visible mechanism is what moves the cross-check

Status. Planned, not started. Registered because §4.7 names a mechanism, cannot rule out that the difference
comes from something else, and says so.

**The prediction.** The claim is that the memory branch's read-out, not the expert pool, carries the 2.49B
cross-check difference. The separating arm keeps the architecture and the budget and replaces **only** the
read-out with a fixed identity read-out:

| arm | read-out | predicted `dyn0` CE |
|:--|:--|:--|
| `R+A` (existing) | learned student read-out | 3.86 |
| the new arm | fixed identity read-out | **≈ dense control's 4.17** if the read-out carries it; **≈ 3.86** if the pool does |

**What would falsify it.** A number near 3.86 would say the pool carries the difference and the section's
attribution is wrong. Either way the experiment is decisive, which is why it is registered rather than described.

**Cost.** One 2.49B arm. ~9 GPU-days.

## E13. Resume training from `checkpoints/step_latest.pt`

Status. Planned, not started. `run.sh` refuses `--resume` and says why, rather than pretending.

**What already exists.** `tabby8_het_train.py` writes `checkpoints/step_<NNNNN>.pt` with `model_state`,
`optimizer_state`, `scheduler_state`, `monitor_state`, `numpy_rng_state`, `data_pos`, `input_batch` and `step`,
plus a `step_latest.pt` symlink. Verified by loading one: all eight keys present. So the *state* a resume needs is
already being saved; what is missing is a path that reads it and continues the loop from that step.

**Why it is not a one-line change.** Three things have to line up, and getting any of them wrong produces a run
that looks like it resumed and is silently a different experiment: the step counter (so the WSD schedule lands at
the same learning rate), the data position (`data_pos`, or the run restarts the stream and trains twice on the
same tokens), and the RNG states (so a resumed run is comparable to an uninterrupted one at all).

**The falsifiable test.** Run 200 steps, interrupt, resume, run 200 more; compare the loss trajectory against an
uninterrupted 400-step run from the same seed. If resume is correct the two trajectories coincide to fp32 noise
after the resume point. If only the model state is restored and the schedule or stream are not, the resumed run
diverges and the test says so.

**Cost.** One working day of implementation, and two 400-step runs of the cheapest arm to check it.

**Until then.** `run.sh --into-existing` starts inside a directory that already has output (useful when a run
failed after writing logs you want to keep); `--fresh` clears it. Neither of them resumes training, and neither
claims to.

## What this list is not

It is not a promise about ordering or timing. It exists so that a reader can tell a
*deliberate scope decision* from an *oversight*.

**How each entry connects to the paper.** Nine of the fifteen are described in the paper's own prose at the point
where their absence matters, but only four carry their register ID there (E1, E10, E11, E12); the rest are
described without the label. The remaining six are listed here only, and saying otherwise would be a claim this
file cannot support:

| in the paper, with its ID | E1 (the third exam), E10 (the library), E11 (the 842M narrowing), E12 (the cross-check) |
|:--|:--|
| described in the paper, no ID attached | E3 (domain shift), E7 (a fixed-seed permutation), E8 (curriculum), E9 (guardrail), E2 family (the 2.49B extensions) |
| listed here only | E4 (four one-epoch volume arms), E5 (a size above 842M), E6 (the attractor at N ≠ 5), E13 (resume training) |

A spot check on 2026-11-17 found this file claiming that *every* entry is named in the paper. Only four are, and the
sentence is corrected here rather than left as an aspiration.
