# top-3 mask decomposition: source record

One forward-pass decomposition of the routing at the 152,000-step checkpoint of `R+0`,
masking to top-3 and reading the allocation before and after the mask at every one of the
twelve layers.

| file | what it is |
|:--|:--|
| `top3_Rp0_152000.json` | 12 layers; per layer `pre` / `post` five-component shares, `pre_maxmin`, `sel_pct` per slot, and the retained-atom counts |

## Provenance

Source: the 34540 host, `<data-centre>/top3_Rp0_152000.json` (md5 `263afc3dff00020b1c78becae2e3475f`),
produced against `<data-centre>/Rp0_152000.pt`. `k = 3`, `n_calls = 12`.

## What it shows

Every token keeps exactly three atoms, at every layer. `nonzero_min = nonzero_mean =
nonzero_max = 3.0` on all twelve layers — not "about three", exactly three, because the
mask is a hard top-3.

The mask is nearly a no-op on the shares it keeps. Layer 0's largest component moves
0.942541 → 0.942781; layer 5's 0.443314 → 0.446473. The mass outside the top three is
what changes, and it was already small: the pre-mask max/min ratio runs from
13,994× at layer 0 down to 5.79× at layer 11.

Layer 11 is the readout, and it is visibly different from the other eleven. Its largest
share is 0.132449 — against 0.217593 or more everywhere else — and its max/min ratio is
5.79× against 159×–13,994× elsewhere. That is the layer-level signature of the forced-uniform
readout that §4.2's five-size law depends on, measured here on a 152,000-step checkpoint
rather than on the one-epoch ladder.

## What this record does not support

It is one checkpoint, one forward pass, twelve calls. It says nothing about whether the three
retained atoms are the *right* three, and nothing about the cross-entropy cost of forcing a
different k. The layer-11 uniformity it shows is consistent with the five-size law; it is not
an independent test of it.

## Layer-11 detail (the readout)

| quantity | value |
|:--|--:|
| `pre` shares | 0.097512 / 0.096604 / 0.132449 / 0.559771 / 0.113660 |
| `post` shares | 0.038610 / 0.019721 / 0.137949 / 0.681967 / 0.121752 |
| `pre_maxmin` | 5.79 |
| `sel_pct` | 19.97 / 15.89 / 85.33 / 99.90 / 78.91 |

## What these post-mask shares are not

**They are per-layer shares averaged over the twelve layers of a single 4,096-token forward, not the corpus-wide
marginal allocation.** For `R+0` at the same checkpoint, `results/expert_marginal/margins_2p49B.json` reports the
marginal post-mask allocation as `[19.09, 20.05, 20.35, 21.52, 18.99]` (max/min 1.13), measured on the
prefix-conditioned shape `[4, 4608, 5]`. **The two numbers answer different questions** — this file's layer means
are dominated by the layers where one or two atoms take most of the mass, and they must not be read as the
corpus-level allocation §4.5 reports. §4.5 and Appendix F.11 quote `margins_2p49B.json`, not this file.
