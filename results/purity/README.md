# Segment purity, per corpus

The numbers in §3.4.3's table come from `all_dom_purity.py` in this directory. Run it against the four corpus
streams and it prints exactly the columns the paper reports.

```
$ python3 all_dom_purity.py
=== 四个域语料的段纯度（滑动窗 200 必须全部 ≥0.65 才满足要求3）===
          语料 |     单窗均值 | rolling min |  rolling均值 |   <0.65占比
    c4(V50B) |   0.7685 |      0.7481 |     0.7725 |      0.0%
       arxiv |   0.9712 |      0.9684 |     0.9715 |      0.0%
        code |   0.9459 |      0.9356 |     0.9459 |      0.0%
       pedia |   0.7533 |      0.7134 |     0.7426 |      0.0%
```

`purity_probe.txt` records that run. The paper prints these to three decimals: 0.748 / 0.773, 0.968 / 0.970,
0.936 / 0.946, 0.713 / 0.743.

**What the statistic is.** For each of 4096 tokens, split into sixteen 256-token segments and count how many contain
no end-of-text token; divide by sixteen. A value of 1.0 means no segment straddles a document boundary. The rolling
figure is that series averaged over a 200-window window, which is the window §3.4.3 describes.

**The fifth row** (`§4.7 extension shards`, 0.587 / 0.604) comes from the same statistic on the extension shards; it
requires `C4BIG_BIN/train_4096.npy`, which is not on the machine this was re-run on, so that row is quoted from the
original run rather than regenerated here.
