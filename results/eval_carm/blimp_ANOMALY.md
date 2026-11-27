# The BLiMP anomaly, explained: a protocol confound, not a result

## What happened

`C_HET_NOPREFIX` scored 0.8901 macro-accuracy on the 8-subtask BLiMP subset, against
0.6536–0.7120 for the five prefix-trained arms and 0.6271 / 0.6511 for the one-epoch group.
Every one of its eight subtask scores is high, including `wh_questions_object_gap` at 0.811
where the other arms sit at 0.35–0.46.

The file identity checks all passed: source md5, transferred md5 and loaded md5 are all
`2040e3cd9a4e25a0a6fe3d9682909827`, `missing=0 unexpected=0`, and its restored
`tau = 0.5346` is unique among the arms. So this is not a mis-loaded checkpoint.

## Why it is high

The one env variable that separates this arm from the other five is `TABBY_DYNEXP`:

```
C_HET_NOPREFIX   TABBY_DYNEXP=0    trained with NO prefix
R+A/R+B/R+C/R+0  TABBY_DYNEXP=1    trained WITH the 511-token prefix
```

BLiMP cannot supply that prefix. A minimal pair is two standalone sentences; there is no
511-token preceding context to restore, so every arm is necessarily scored on a short,
prefix-free input. That is precisely the input the five `DYNEXP=1` arms were not trained
on, and precisely the input the `DYNEXP=0` arm was trained on.

This is the same confound as `dyn0` in §4.7, in a stronger form. There, prefix-free
scoring cost the prefix-trained arms 0.078–0.098 nats of perplexity; here, the same mismatch is
applied to a *classification* task where the whole score depends on a two-way comparison of
short sequences, and the penalty is 0.18–0.24 macro-accuracy.

The corroboration is independent: `C_HET_NOPREFIX` is also the best arm on prefix-free
perplexity (PTB 4.0336, WT2 4.0921 — best or tied-best of six). **One arm winning on every
prefix-free measurement is what a protocol confound looks like**, not what a better model looks
like.

## What this means for the paper

The BLiMP table must not be reported as an architecture comparison. Under this harness it
compares *how comfortable each arm is with short prefix-free input*, which is determined by its
training protocol, not by its grammar. Two options, and the paper should take the second:

1. Report the numbers with the caveat — still misleading, because a reader compares rows.
2. Report the confound itself as a finding: BLiMP, as conventionally scored, cannot be run
   under the protocol these arms were trained for, and therefore cannot be used to rank a
   prefix-trained arm against a prefix-free one.

## What would fix it

Score the minimal pairs with a neutral prefix of the full 511 tokens — the same filler for
both members of a pair, so the comparison stays fair while the input matches what the
prefix-trained arms expect. That variant has not been run.

## Data

`blimp_verified_CHETNOPREFIX.json` and `blimp_verified_Rp{A,B,C,0}.json` each carry the
`ckpt_md5` and `tau` of the run that produced them.
