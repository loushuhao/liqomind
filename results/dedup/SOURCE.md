# Decontamination of the two capability exams against the training stream

Question. Can WikiText-2 and PTB be used as capability exams for the C-arm models, or
have those models already seen them?

Answer. They have not. **Zero 50-token sequences from either exam occur anywhere in the
2.49-billion-token training stream.**

## The stream

```
data-disk/FINE/fineweb_4096_2490M.npy
  shape      (608000, 4097)   = 2,490,368,000 tokens
  data_md5   37725bba1d7396b5195fad67ec6bb5b1
  corpus     FineWeb sample-10BT
```

This is the exact stream every 2.49B arm was trained on — not a sibling, not a prefix.

## The method

Rolling polynomial hash (base 1315423911, masked to 63 bits) computed on the GPU, matched
with `torch.searchsorted` against a sorted reference set that also lives on the GPU. Three
granularities are reported, because they answer different questions:

| granularity | what a hit means |
|:--|:--|
| 13-gram | the GPT-3 decontamination criterion: 13 consecutive BPE tokens shared with training |
| 50-token | much stricter; a hit means a ~50-token string was reproduced, which is memorisation rather than phrase reuse |
| sentence | fraction of exam sentences containing at least one 13-gram hit |

## The results

| corpus | 13-gram hits | 50-token hits | sentences with a hit |
|:--|--:|--:|--:|
| WikiText-2 | 412 / 282,283 = 0.1460% | 0 / 283,179 = 0.0000% | 79 / 8,919 = 0.886% |
| PTB | 0 / 105,045 = 0.0000% | 0 / 105,194 = 0.0000% | 0 / 1,050 = 0.000% |

## Reading the one non-zero cell

WikiText-2's 0.146% is 412 distinct 13-word strings spread over 79 sentences out of 8,919
(0.886%). Two facts fix its interpretation:

1. None of the 412 extends to 50 tokens. A 13-word coincidence is a common English
   construction; a 50-token coincidence would be a memorised passage. There are none.
2. The hits are scattered, not concentrated. If the stream contained WT2 documents, whole
   sentences would light up; instead 0.886% of sentences contain any hit at all, and those
   sentences are the ones built from stock phrasing.

PTB is zero on all three granularities — it is 1989 Wall Street Journal text and appears
nowhere in a 2024–2026 web crawl.

## What this licenses, and what it does not

Licensed: both corpora can be reported as out-of-domain capability exams for these models,
with the numbers above stated beside them. Contamination is not the reason any margin in
§4.10 exists.

Not licensed: the claim that no contamination exists under *any* metric. These are exact
n-gram tests; a paraphrased or reformatted reproduction would not be caught. That is the
standard limitation of the 13-gram criterion and it is why the 50-token column is reported
next to it — the two disagree here in the reassuring direction, which is the useful check.

One historical caveat worth recording. GPT-2 removed Wikipedia documents from WebText
before release, so its own WikiText-2 perplexity is measured against a model that never saw
the register. Our stream is FineWeb, which does not make that exclusion. The decontamination
above is what replaces that guarantee here: whatever Wikipedia content FineWeb carries, none
of it is WikiText-2's test split.

## Reproduction

Script `<data-centre>/EXAM/dedup_full.py` on machine 23818; log `<data-centre>/EXAM/dedup_full.log`.
Runtime ~2 minutes on one 48 GB vGPU. Exam texts: `<data-centre>/EXAM/wt2.test.txt` (from
`wikitext-2-raw-v1`, test split, 4,358 rows) and `<data-centre>/EXAM/ptb.test.txt`
(`raw.githubusercontent.com/wojzaremba/lstm/master/data/ptb.test.txt`, 449,945 B).

| `dedup_fineweb_big.json` | the n-gram decontamination of the exam sets against the training stream: overlap counts per ruler before and after, the file `§4.10.1` quotes |
