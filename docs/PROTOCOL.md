# The evaluation protocol, and why it decides the paper's headline

> Read this before comparing any two numbers from this repository.

## 1. Two protocols, one letter

The memory branch's student reads the last 511 tokens of the previous window
across each 4,096-token boundary. Call that the *carry-over*.

| protocol | input width | what is scored | who it favours |
|:--|--:|:--|:--|
| prefix-free (`dyn0`) | 4,096 | all 4,096 positions | an architecture with no carry-over |
| prefix-restored (`dyn1`) | 4,608 = 511 + 4,096 (+1) | the last 4,096 positions only | an architecture that was *trained* with a carry-over |

Two further controls exist and are not evaluation protocols. They appear only in the
paper's §E.2 decomposition of the `dyn1 - dyn0` gap into "more context" and "the right
context", and no headline number uses them:

| control | what fills the 511 positions | what it isolates |
|:--|:--|:--|
| `dyn2` | 511 tokens from row `(i+1024) mod N` | the count of prefix tokens, with unrelated content |
| `dyn3` | 511 end-of-text ids (50256) | a prefix-shaped input with no lexical content at all |

A reader reproducing the paper's headline numbers needs `dyn0` and `dyn1` only.

`dyn1` is not a bonus: the 511 prefix tokens are real text that physically
precedes the window in the stream. Withholding them at evaluation time hands the
model a distribution it never saw in training.

## 2. The cost is not constant — this is the paper's §E.2

Measured on held-out sets that no arm in the paper trained on, 4,000 windows each,
two independent clean rulers:

| training steps | tokens | protocol cost (nats) | source |
|--:|--:|--:|:--|
| 6,006 | 98M | 0.006 -- 0.029 | C-group probe, 500 windows |
| 27,636 | 452.8M | 0.033 -- 0.077 | §E.2, 16 checkpoints |
| 66,067 | 1.08B | 0.0525 | R0 checkpoint |
| 132,134 | 2.17B | 0.310 -- 0.331 | clean rulers |
| 152,000 | 2.49B | 0.287 -- 0.306 | clean rulers |

By contrast the dense control's reading changes by +0.011 when a prefix is
restored, it never had one to miss.

**⇒ A protocol-cost number measured at one budget is the wrong number at every
other budget.** Re-measure it at the budget you are comparing at.

## 3. The trap this creates

The paper's §4.7 originally reported:

```
gpt2, 152,000 steps, prefix-free:  3.868164   (C2_GPT2_FWBIG, FineWeb, matched stream)
het,  148,000 steps, prefix-free:  3.923      → "the advantage reverses"
```

Both numbers are prefix-free, so the het arm is being scored on input its
mechanism exists to supply, at a budget where that input is worth 0.29--0.33 nats.
There is no reversal to explain: that pairing was withdrawn (wrong arm, wrong corpus).
het leads by 0.183 prefix-free and 0.261 best-conditioned.
Applying the measured correction to the same pair gives het 3.59--3.63 against
gpt2 3.73, i.e. the routing arm ahead by 0.10--0.14.

The paper reports both readings and marks the direct protocol-matched,
step-matched measurement as pending. It does not promote the derived row,
because a derived correction is not a measurement.

## 4. The ruler matters independently of the protocol

Four held-out sets exist in this project. Two are contaminated for some arms and
are flagged here so nobody re-derives a wrong number:

| set | md5 | status |
|:--|:--|:--|
| `val_4096` (V50, 4,000 rows) | `cbb6010471a4` | 100% inside the 2.49B stream — content sits at row 183,304 with a 2,009-token packing offset. Usable only for arms trained on the 452.8M prefix. |
| `val_big_4096` (4,000 rows) | `eae966706ea2c19d` | clean: drawn from shards the stream never consumed |
| `val_unseen_4096` (4,000 rows) | `4f8c9bd62784652b` | clean: a fourth shard never read |
| `val_700_4096` (4,000 rows) | `c6bfa2394663` | ⊂ the 700-set training file (4,000/4,000 rows identical) — never use |

### Detecting this contamination takes probes, not row hashes

Row-level hashing reports 0/4,000 overlaps between `val_4096` and the 2.49B
stream, because the same documents are packed at a different byte offset. A
64-token probe scan finds 62.6% of the val rows inside a 6,246-row window of
the stream. **Any overlap audit that only compares complete rows will pass a
contaminated set.**

## 5. A fourth axis: the mid-tier state bound

The 2.49B rows of section 3 were all measured on arms whose student state was
unbounded. That matters, and the paper's Appendix F.5 measures how much:

| arm | state bound | protocol cost, R3 / R4 |
|:--|:--|--:|
| `R+0` | none | 0.287 / 0.306 |
| `R+A` | softcap 4.0 | 0.075 / 0.096 |

The prefix-restored readings differ by only +0.007, so capping the state costs almost
nothing in the native protocol and removes three quarters of the protocol cost. The
paper's conclusion is that **the protocol cost is a property of the pair (protocol,
state bound), not of the protocol alone** --- which means a protocol-cost number quoted
without its state bound is not comparable either. Raw cells:
[`../results/f5_results.jsonl`](../results/f5_results.jsonl).

## 6. The ledger every table in the paper carries

Each reported number is annotated with four things. Reproduce them or the number is
not comparable:

1. training protocol --- 4,096 (`TABBY_DYNEXP=0`) or 4,608 (`=1`)
2. evaluation protocol --- `dyn0` or `dyn1`
3. ruler --- one of the four md5s above
4. mid-tier state bound --- unbounded, or the cap value if one was set

A table that compares across those axes without saying so is measuring the protocol,
not the architecture.
