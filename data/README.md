# Data

No corpus text is redistributed here. Both streams are rebuilt from public
sources by the recipe below; the checksums let you verify you have the same bytes
we measured on.

## The two streams

Each array is `(rows, 4097)` `int32`, not `(rows, 4096)`: the extra column holds the token
*before* the window, which is what makes the 511-token prefix available without re-reading
the stream. The scored width is 4,096; the stored width is 4,097; the byte count is
`rows × 4097 × 4`.

| stream | rows | stored width | bytes | md5 | built from |
|:--|--:|--:|--:|:--|:--|
| 1-epoch prefix (`train_4096.npy`) | 110,546 | 4,097 | 1,811,627,848 | `4b91a25d66ac7d0aba6306d145704e78` | FineWeb, first shard, first 110,546 packed rows |
| 2.49B extension (`fineweb_4096_2490M.npy`) | 608,000 | 4,097 | 9,963,904,000 | `37725bba1d7396b5…` | the same prefix plus three further shards |
| held-out `val_4096.npy` | 4,000 | 4,097 | 65,552,000 | `cbb6010471a466827ed718b2b0bc0419` | carved from the prefix shard |

## Packing convention (this is the part that matters)

Rows are contiguous 4,096-token chunks of one concatenated token stream, not
independent documents. Adjacent rows therefore overlap by one token in the sense
that row *i+1* begins exactly where row *i* ends. That convention is what makes
the carry-over meaningful: the "previous 511 tokens" are real text, not a
sampled neighbour.

Consequence for anyone re-packing data: repacking with document-aligned rows
or with a random shuffle changes the meaning of every carry-over number in the
paper. `docs/PROTOCOL.md` §4 explains how the paper's own control arms quantify
that (document shuffle: 0.031 nats; row shuffle: 0.268 nats).

## Rebuilding

```bash
# 1. fetch FineWeb sample/10BT specifically --- not the full 1.3 TB dump, not
#    another sample. The subset matters more than the tokeniser: a different sample
#    gives a different stream and every CE moves.
#    https://huggingface.co/datasets/HuggingFaceFW/fineweb  (config: sample/10BT)

# 2. tokenize with the GPT-2 BPE and concatenate into one stream
#    (vocab size 50,257; EOS = 50,256 separates documents)

# 3. slice into 4,096-token rows, no overlap, no padding
#    row r = ids[r*4096 : (r+1)*4096]

# 4. verify
md5sum train_4096.npy   # expect 4b91a25d66ac7d0aba6306d145704e78
```

The full md5s, not prefixes. `train_4096.npy` = `4b91a25d66ac7d0aba6306d145704e78`;
`fineweb_4096_2490M.npy` = `37725bba1d7396b5195fad67ec6bb5b1`.

If your md5 differs, one of these differs: the FineWeb subset (`sample/10BT` vs another
sample), the tokeniser version, or the EOS policy. Any of the three changes the CE by more
than the effects this paper reports, so please do not compare across them.

`train_4096.npy` is the first 110,546 rows of `fineweb_4096_2490M.npy` --- it is not a
separately constructed stream. Rebuild the big one and slice it; do not rebuild twice.

## What is deliberately not shipped

- Corpus text. FineWeb is public but large; shipping it here would duplicate
  a dataset that has its own distribution terms.
- Model weights. Available on request; the launch scripts reproduce them.
- The contaminated rulers. `val_4096` is shipped in checksum form only, with
  its contamination flagged, so that a reader who finds a stray copy of it knows
  what it is. See `docs/PROTOCOL.md` §4.

## Checksums

```
4b91a25d66ac7d0aba6306d145704e78  train_4096.npy          (110,546 rows)
cbb6010471a466827ed718b2b0bc0419  val_4096.npy            ( 4,000 rows, NOTE: contaminated for 2.49B arms)
eae966706ea2c19d8f24f4599319bcee  val_big_4096.npy        ( 4,000 rows, clean)
4f8c9bd62784652b946404b0aff70e87  val_unseen_4096.npy     ( 4,000 rows, clean)
c6bfa23946636db3cc09ce08dfb796e7  val_700_4096.npy        ( 4,000 rows, NOTE: subset of the 700-set training file)
```

## Where the arrays actually are

The two training streams are not in this package. They are published as a dataset:

```
hf_upload/          <- the upload area: two .npy files and a dataset card
```

`hf_upload/README.md` is the dataset card — source subset, tokeniser, packing convention, checksums, and
nothing else. It deliberately says nothing about models or training, so that it can be published as a
dataset without carrying paper content into it.

Sizes and format. `fineweb_4096_2490M.npy` is 9.96 GB and `train_4096.npy` is 1.81 GB, both `int32` —
the format the arrays were read in, published unmodified. The first is the first 110,546 rows of the
second. GitHub's 100 MB per-file limit rules out either repository; the dataset belongs on HuggingFace
Datasets (where FineWeb, Dolma and the Pile live), with a citable snapshot on Zenodo.

Until the upload is live, `data/README.md` above is the only route: rebuild from `sample/10BT` by the
recipe, then check the md5. If your md5 differs, the subset, the tokeniser or the EOS policy differs.
