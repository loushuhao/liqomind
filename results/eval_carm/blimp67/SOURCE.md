# BLiMP, 67 subtasks, one protocol per arm

An arm is examined the way it was trained. Five of the six 2.49B heterogeneous arms are
`DYNEXP=1`: they were trained on a 511-token prefix followed by a 4,096-token window, and a BLiMP
minimal pair is nine tokens. Scoring them alone asks a question they were never trained to answer.

| protocol | what it is | which arms |
|:--|:--|:--|
| prefix-adapted | the same 511-token neutral prefix on *both* members of every pair, only the sentence's own positions scored; the prefix is identical within a pair and therefore cancels | `R+0`, `R+A`, `R+B`, `R+C`, `C_HET_S2ENV` (`DYNEXP=1`) |
| standard | each sentence scored alone, no prefix — the conventional BLiMP protocol | `C_HET_NOPREFIX` (`DYNEXP=0`) and the dense control `C2_GPT2_FWBIG`, neither of which has a prefix branch |

The two protocols are never ranked against each other.

## Prefix source

The first 511 GPT-2 BPE tokens of the WikiText-2 train split (`<data-centre>/ptrain.txt` on 51247).
Fixed, natural English, identical for every pair and every arm, and neither the exam (test split)
nor the training corpus (FineWeb). `blimp_pfx.py` recomputes it on every run.

## Results

| arm | protocol | macro | subtasks | ckpt md5 | tau |
|:--|:--|--:|--:|:--|--:|
| `R+0` | prefix-adapted | 0.783403 | 67 | `d11137caaca22ae2` | 0.538333 |
| `R+A` | prefix-adapted | 0.782836 | 67 | `4fe8473e5afd342d` | 0.544672 |
| `R+B` | prefix-adapted | 0.764418 | 67 | `7a5310faf1323d1b` | 0.539737 |
| `R+0` | standard | 0.649478 | 67 | `d11137caaca22ae2` | 0.538333 |
| `R+A` | standard | 0.618388 | 67 | `4fe8473e5afd342d` | 0.544672 |
| `R+C` | prefix-adapted | 0.777090 | 67 | `9d5e01bf24537faf` | --- |
| `C_HET_S2ENV` | prefix-adapted | 0.764015 | 67 | `e4d29f8fedb4944a` | --- |
| `C_HET_NOPREFIX` | standard | **0.760209** | 67 | `2040e3cd9a4e25a0` | --- |
| `C2_GPT2_FWBIG` | standard | **0.714194** | 67 | `238fbd935f5f85d6` | --- |

**The three prefix-variant rows are the same checkpoints again under a different 511-token prefix, and they
are what makes the "which prefix matters" claim measurable rather than assumed:**

| file | arm | prefix | macro |
|:--|:--|:--|--:|
| `pfx_Rp0_unrel.json` | `R+0` | irrelevant 511 tokens | 0.765866 |
| `pfx_Rp0_eos.json` | `R+0` | 511 end-of-text tokens | 0.517522 |
| `pfx_RpA_unrel.json` | `R+A` | irrelevant 511 tokens | 0.773776 |
| `pfx_RpA_eos.json` | `R+A` | 511 end-of-text tokens | 0.589687 |

The two `_eos` rows are the reason the prefix column is reported at all: a prefix of the wrong *kind* costs
`R+0` 0.266 and `R+A` 0.193 relative to the neutral one, so the gain is not "having 511 tokens of context".

Files: `pfx_<ARM>.json` and `std_<ARM>.json`, each carrying `macro_acc`, `per_task`, `ckpt_md5`,
`tau`, and a `protocol` field. Refresh with one command: `bash /tmp/collect_pfx.sh <this dir>`.

## The two findings

1. The input shape is worth more than the difference between arms. `R+0` gains 0.1339 from
being asked properly and `R+A` gains 0.1644.

2. The gap between the two arms was the protocol.

| | `R+0` | `R+A` | gap |
|:--|--:|--:|--:|
| standard | 0.6495 | 0.6184 | 0.0311 |
| prefix-adapted | 0.7834 | 0.7828 | 0.0006 |

But macro-equality is a cancellation, not an equivalence: eight subtasks differ by more than
0.07 in both directions (`superlative_quantifiers_2` 0.750 vs 0.945; `irregular_past_participle_
adjectives` 0.939 vs 0.805). Neither arm is uniformly better.

## Ordering that does not transfer between exams

`R+B` has the best prefix-free perplexity of the three (PTB `dyn0` 4.0558 against `R+A` 4.1495
and `R+0` 4.1710) and the lowest adapted BLiMP of the three (0.7644). **The paper records this
and draws no conclusion from it** — two exams, two orderings, and no measurement that says which
is the capability axis.

## What this does not license

- Ranking a prefix-adapted arm against a standard-protocol arm — they differ by 13.4 points on
  identical weights.
- Calling 0.7834 "the BLiMP score" — natural-prose prefixes may favour the more fluent member
  of a pair. It measures grammaticality *given 511 tokens of context*.
- Any cross-budget comparison against the one-epoch arms. The script that produced those
  numbers is not on the data centre, so their protocol is unverified.

## Provenance notes that a reader should not have to infer

`std_C2.json` was rebuilt from the run log, not written by the scorer. The dense arm's run
completed all 67 subtasks and printed the macro, but `blimp_g2.py` still wrote its JSON to a
`<data-centre>/EXAM/` path that does not exist on this machine, so the file was lost. It was rebuilt by
parsing the 67 per-subtask lines out of `<data-centre>/g2blimp.log`; **the checkpoint md5 was then computed
at source on the data centre** (`238fbd935f5f85d6b56db07d9f9a78f5`, `step_final.pt` of
`VAULT_C2/40747_C2_GPT2_FWBIG`) and written into the file. The macro it yields, 0.714194, is the
one the run itself printed, so the loss was of the file, not of the number. The writer path is now
fixed.

Two checkpoints appear under both protocols and that is correct. `pfx_Rp0` and `std_Rp0` share
`d11137caaca22ae2`; `pfx_RpA` and `std_RpA` share `4fe8473e5afd342d`. Those are the same two arms
scored twice, which is exactly what makes the protocol comparison possible. **Six distinct
checkpoints, nine result files.**

## The four-prefix ladder, measured

Same checkpoint, same 67 subtasks, four prefixes. `R+0`:

| prefix (511 tokens) | macro | what it isolates |
|:--|--:|:--|
| real WikiText-2 prose | 0.7834 | language present |
| unrelated real prose | 0.7659 | language present, also unrelated to the pair |
| none | 0.6495 | the conventional protocol |
| 511 x end-of-text | 0.5175 | same length, same positions, no language |

Unrelated prose recovers almost the whole gain (0.7659 against 0.7834, a difference of 0.018),
so the effect is not that the prefix is *about* the sentence --- a BLiMP pair is self-contained and
no prefix could be. Removing the 511 positions costs 0.117; **filling them with a token that
carries no language costs 0.132 more than removing them**, so the arm is actively disrupted rather
than merely unaided. Neither the gain nor the loss is a length effect.

Files: `pfx_Rp0.json` (real), `pfx_Rp0_unrel.json` (unrelated), `pfx_Rp0_eos.json` (end-of-text),
`std_Rp0.json` (none). The same four are queued for `R+A`.

## What the controls do not settle

They do not separate "English" from "language-shaped" in general. Unrelated English prose
recovers the gain, end-of-text tokens destroy it, and nothing here tests a *different* natural
language or a structured non-English sequence. The strongest supported claim is that the 511
positions must carry real language tokens, not that they must carry English specifically.

## What this does not license

- Ranking a prefix-adapted arm against a standard-protocol arm — they differ by 13.4 points on
  identical weights.
- Calling 0.7834 "the BLiMP score" — natural-prose prefixes may favour the more fluent member
  of a pair. It measures grammaticality *given 511 tokens of context*.
- Any cross-budget comparison against the one-epoch arms. The script that produced those
  numbers is not on the data centre, so their protocol is unverified.

## Provenance notes that a reader should not have to infer

`std_C2.json` was rebuilt from the run log, not written by the scorer. The dense arm's run
completed all 67 subtasks and printed the macro, but `blimp_g2.py` still wrote its JSON to a
`<data-centre>/EXAM/` path that does not exist on this machine, so the file was lost. It was rebuilt by
parsing the 67 per-subtask lines out of `<data-centre>/g2blimp.log`; **the checkpoint md5 was then computed
at source on the data centre** (`238fbd935f5f85d6b56db07d9f9a78f5`, `step_final.pt` of
`VAULT_C2/40747_C2_GPT2_FWBIG`) and written into the file. The macro it yields, 0.714194, is the
one the run itself printed, so the loss was of the file, not of the number. The writer path is now
fixed.

Two checkpoints appear under both protocols and that is correct. `pfx_Rp0` and `std_Rp0` share
`d11137caaca22ae2`; `pfx_RpA` and `std_RpA` share `4fe8473e5afd342d`. Those are the same two arms
scored twice, which is exactly what makes the protocol comparison possible. **Six distinct
checkpoints, nine result files.**

## The bias controls, running

Three prefix modes exist in `blimp_pfx3.py` and only one is reported above:

| mode | prefix | counterpart in the perplexity code |
|:--|:--|:--|
| `real` | first 511 tokens of WikiText-2 train | `eval_dyn=1` |
| `eos` | 511 × token 50256 (zero semantics) | `eval_dyn=3` |
| `unrel` | 511 tokens from a different part of the same text | `eval_dyn=2` |

`real` is the only one reported so far. `eos` and `unrel` are queued on `R+0` and `R+A`; they
decide whether the 0.13--0.16 point gain comes from context (real > unrel > eos) or from
shape alone (real ≈ unrel ≈ eos). Until they land, the gain is not attributed to context.

**Every file in this directory, named.** `pfx_Rp0.json`, `pfx_Rp0_eos.json`, `pfx_Rp0_unrel.json`, `pfx_RpA.json`, `pfx_RpA_eos.json`, `pfx_RpA_unrel.json`, `pfx_RpB.json`, `pfx_RpC.json`, `pfx_CHETS2ENV.json`, `std_Rp0.json`, `std_RpA.json`, `std_CHETNOPREFIX.json`, `std_C2.json` — thirteen files, one per arm-and-protocol cell, each carrying `macro_acc`, `per_task` (67 entries), `ckpt`, `ckpt_md5`, `tau`, `prefix_tokens`, `protocol`, `subtasks_used` and `subtasks_total`.
