# Why R+0 scores 0.6495 on the full BLiMP, and which of these are experiment problems

Five things could depress a score here. Only some of them are defects. This file separates them.

## 1. The sentences are 0.2% of the length the arms were trained on

Measured over all 67,000 pairs: **median sentence length 9 tokens, mean 9.6, 90th percentile 15,
maximum 30. Every 2.49B arm was trained on 4,608-token** inputs (511-token prefix + 4,096
window). A 9-token sentence is 0.20% of that.

The architecture being tested is built out of long-context machinery: a 512-position window, a
causal convolution with kernel 2, a multi-resolution memory pyramid. **Scoring it on nine tokens
per input does not exercise any of that.** This is the largest single factor and it is a
protocol mismatch, not a defect in the model.

## 2. The two arms are scored under a protocol only one of them was trained for

`DYNEXP=1` arms expect a 511-token prefix before whatever they are asked to predict. BLiMP gives
them nine tokens and no prefix. `C_HET_NOPREFIX` (`DYNEXP=0`) is the only arm whose training
input looked like that, and it is the one that scored 0.8901 on the eight-subtask subset.

**So BLiMP, as conventionally administered, ranks arms by how close their training protocol is to
a short prefix-free input** --- not by grammar. That is why the paper must not report this table as
an architecture ranking.

## 3. 11.9% of pairs differ in their first token, where the model has no context

7971 of 67,000 pairs start with a different token in the good sentence than in the bad one. For
those pairs the comparison includes a term computed from a single token of context, which carries
no grammatical information and can dominate on a nine-token sentence. They are 11.9% of pairs, so
they can move a subtask by a couple of points -- but they cannot explain six.

## 4. The eight-subtask subset was arbitrary, and this is now measured

Eight subtasks gave `R+0` 0.7120; all sixty-seven give 0.6495 -- 6.25 points lower.
The subset happened to be high-scoring ones. This is exactly the risk that made the eight-subtask
table unpublishable, and it is now a measured quantity rather than a suspicion.

## 5. The cross-budget comparison cannot be verified

`ORDERS/exam_blimp_results.json` holds the one-epoch 67-subtask results (het mean 0.6271, dense
mean 0.6511), but the script that produced them is not on the data centre -- an exhaustive
search under `/root` finds only the scorer written for this run. So the two sets share the BLiMP
data and the subtask names, and almost certainly share the protocol, but **that is an inference,
not a check.**

**Consequence: comparing the 2.49B arms against the one-epoch arms on BLiMP is not verified.**
Comparing the seven 2.49B arms against each other is verified, because one scorer produced
all of them.

## What follows for the paper

- The seven-arm 2.49B table is usable as an internal comparison, with the `DYNEXP` column
  read before the accuracy column.
- The cross-budget statement (0.6495 against 0.6271/0.6511) is not usable until either the
  one-epoch harness is found or those six arms are re-scored with this one.
- The fix that would make BLiMP a fair instrument here is to give each minimal pair the same
  neutral 511-token prefix that the arms were trained with. Not run.
