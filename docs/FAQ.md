# FAQ

**Why does the paper compare an architecture with a carry-over against one without, using a protocol that removes the carry-over?**

Because at the time the ladder was built that was the only protocol both
architectures could be scored under — a dense transformer has no prefix to supply.
We keep it as the primary reading for exactly that reason (it is the *unflattering*
one, and an unflattering protocol is worth more than a flattering number) and we
report the protocol-matched reading alongside it everywhere it changes a
conclusion. §E.2 and §E.2 carry the measurements; `docs/PROTOCOL.md` carries
the summary.

So does the advantage survive at 2.49B or not?

It does not reverse. With the arms matched and the state bounded, het is
3.685596 against gpt2's 3.868164 on the prefix-free protocol (a 0.183 lead) and
3.607553 against 3.868164 best-conditioned (a 0.261 lead).
The measured cost of that protocol at this budget is 0.29–0.33 nats for the het
arm and +0.011 for the dense control, so the handicap is larger than the reversal;
protocol-matched, the same pair gives het 3.59–3.63 against gpt2 3.73. We report
both, and we mark the direct matched-step measurement as pending rather than
promote the derived one. The honest one-line answer is: **the published reversal
is smaller than the evaluation handicap that produced it, so it is not evidence
that the size law stops at one epoch — and we have not yet published the direct
matched measurement that would settle it.**

Two follow-ups on that answer, both measured after the FAQ was first written.

*First, the protocol-matched margin.* Applying §E.2's correction to the same pair gives
a measured lead of 0.183 nats prefix-free and 0.261 best-conditioned (the paper prints
het minus gpt2), i.e. roughly a sixth of the one-epoch margin. Read that figure as the
bound it is: it is *derived* from a measured protocol cost, not measured at matched step
counts, and §E.2 marks the direct measurement as pending.

*Second, the cost is not only a function of the budget.* Capping the mid-tier memory state
at 4.0 returns the protocol cost to 0.075--0.096 at the same 2.49B budget, while the
native-protocol reading moves by at most 0.008. So "the prefix costs 0.29--0.33 at
2.49B" is true of the *unbounded* implementation; the cost is a property of the pair
(protocol, state bound), which is why §E.2 states it that way rather than as a constant.

Is the volume drift in Appendix F a bug?

It is an unconstrained degree of freedom, not a defect in the results. The
student's output is `normalize(s_raw)·e^α`, so `α` has nothing opposing it; over a
754.9M-token run it grows from 1.0019 to 3.4835 (×3.48) while cross-entropy falls
monotonically. Three guardrails existed in the source and none were on the
backward path (Appendix F.3). We report it because a scalar that grows without
bound is something an adopter should know, not because it damaged this run.

Why is the 400M gpt2 comparison flagged?

Its gpt2 reading comes from a 1024×28 arm that is 28 layers deep, while the het
arm is 1024×23 — an extra-depth arm that helps the control. The paper says so
inline. The matched 1024×23 control was still training when that section was
written.

Can I use `val_4096`?

Only for arms trained on the 452.8M prefix. It is 100% contained in the 2.49B
stream (at row 183,304, packed with a 2,009-token offset), so any arm that trained
past that row is being evaluated on its own training data. Use `val_big_4096` or
`val_unseen_4096` instead; both are clean for every arm in this repository.

Why one token of overlap between adjacent rows?

Because the stream is one concatenated token sequence sliced into 4,096-token
chunks, not a set of independent documents. Row *i+1* starts where row *i* ends, so
the "last 511 tokens of the previous row" are the 511 tokens immediately before
the current row — which is what makes the carry-over real text rather than a
sampled neighbour. Taking 512 instead of 511 would duplicate the current row's
first token.

Where is the theory?

In the companion paper (`lhe/`), which carries the CPTP algebra, the health-window
theorem, the attractor ODE and the proof grading. Neither paper re-derives the
other's claims; this one cites, that one proves.
