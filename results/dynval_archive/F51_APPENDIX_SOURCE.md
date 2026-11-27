
### F.5.1 Cross-hardware replication of the prefix effect (appendix only)

> Status: complete, numbers final. Source: RTX PRO 6000 Blackwell (96 GB), 2026-11-10.

To rule out the possibility that the protocol effect documented in F.5 is specific to one accelerator,
the same three-way evaluation was repeated on a different GPU family and a different arm set
(EHE / TOKEN_SNAP family, all trained with `TABBY_DYNEXP=1`).

| arm | geometry | dyn=0 | dyn=1 | dyn=3 (all-EOS prefix) |
|:--|:--|--:|--:|--:|
| TOKEN_SNAP | het5 / d768 / L12 | 3.7986 | 3.7335 | 3.8622 |
| EHE_PLAN2_124M | het5 / d672 / L16 | 3.8396 | 3.7402 | 4.3101 |
| GPT2_124M (dense control) | d768 / L12 | 4.3567 | 4.3495 | — |

with $\Delta(\text{dyn1}-\text{dyn0}) = -0.0651$, $-0.0994$, and $-0.0071$ respectively,
and $\Delta(\text{dyn3}-\text{dyn0}) = +0.0637$ and $+0.4705$.

Three readings follow.

1. A real prefix helps, a meaningless one hurts. Replacing the true 511-token prefix with 511 EOS
   tokens raises the loss by $+0.064$ and $+0.471$ on the two het arms, while the true prefix lowers it
   by $-0.065$ and $-0.099$. The gain is therefore semantic, not a throughput effect of a longer window.
2. The dense control barely uses it. The matched dense model gains $0.007$ — an order of magnitude
   less than either het arm — so the prefix benefit is a property of the memory branch, not of any model
   fed a longer sequence.
3. It is not an accelerator artefact. The direction and the magnitude are reproduced on a second
   GPU family, so the effect is a property of the training protocol, not of the hardware.

Two arms of the EHE family could not be re-evaluated and are recorded here rather than omitted:
EHE_PLAN2_400M (the archived environment records only five of its variables, and reconstruction yields
loss 10.23, i.e. chance level --- we discarded it rather than report a number we cannot defend);
EHE-48M (checkpoint absent from the archive); EHE-532M (weights lost when the host container was reset).
Archived artefacts: `ORDERS/RTX6000_DYNVAL_ARCHIVE/` (README, `MD5SUMS`, raw logs, evaluation scripts).
