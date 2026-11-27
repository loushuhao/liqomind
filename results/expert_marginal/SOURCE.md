# Expert marginal usage at two scales

How the routing mass is divided across the five atomic experts, measured at 48M and 124M. This is
the measurement that makes "each expert does its own kind of work" checkable rather than asserted.

| file | bytes | md5 | what it is |
|:--|--:|:--|:--|
| `EXPERT_MARGINAL_TABLE.md` | 2,234 | `30017f6bb2c19ab8d437d384cda238de` | the per-expert table with the two measurement conventions side by side |
| `EXPERT_MARGINAL_CROSSSIZE.md` | 2,610 | `06d32eee5a88d0b2e5660e3cc3a07777` | the same quantity at 48M, set against 124M |
| `margins.csv` | --- | --- | machine-readable form of the same numbers |

Source: `ORDERS/EXPERT_MARGINAL_{TABLE,CROSSSIZE}.md` on the data centre, copied 2026-11-14.

## The numbers

| expert | 48M (8 layers) | 124M (12 layers) | dead (<1%)? |
|:--|--:|--:|:--|
| exp0 — window | 7.54% | 3.57% | no |
| exp1 — retrieval | 6.05% | 5.65% | no |
| exp2 — causal convolution | 66.67% | 85.89% | no (dominant) |
| exp3 — GLU | 16.93% | 3.09% | no |
| exp4 — identity | 2.82% | 1.79% | no, but the smallest |
| max / min | 23.7x | 47.8x | --- |

## Two conventions, both reported

The 124M row exists under two measurements: averaging each layer's mean then averaging the layers
gives exp2 = 85.89%; summing over all tokens gives 73.10%. They differ because layer 11 is
the one near-uniform layer and the two conventions weight it differently. **Both put exp2 first
and both put exp4 smallest**, and neither puts any expert below the 1% death line.

## What this licenses

Every expert is doing work. The smallest at 124M keeps 1.79% of the mass, which is above the
1% line by a factor of 1.8; at 48M it is 2.82%. That is division of labour with an uneven share,
not a winner taking everything and not experts that have stopped receiving tokens.

**The share follows competence on this corpus, and the concentration rises with scale** --- 23.7x
to 47.8x. A reader who wants to know whether the routing "gives up" on scale has the answer here:
it concentrates further, without starving anyone.

## What it does not license

Which expert *should* dominate. The measurement says where the mass goes; it does not say the
allocation is optimal, and nothing here is a claim that the conv slot would dominate on a
different corpus. The §4.6 ablation prices each slot's removal; this table shows the share each
slot actually receives. The two are different quantities and the paper keeps them apart.

| `margins_2p49B.json` | the same four-arm sweep as the CSV in machine-readable form, per arm and per cell |

| `margins_2p49B.log` | the console log of that sweep: each arm's four cells as printed, which is what the CSV was transcribed from |
