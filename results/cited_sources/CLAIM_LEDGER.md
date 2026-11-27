# What each citation is asked to support, and whether the source supports it

Every sentence in the paper that attributes a claim to another work, checked against that work's
abstract or its own headline contribution. Where the attribution was wrong it was changed, and the
change is recorded here rather than quietly made.

| the paper's claim | cited to | supported? |
|:--|:--|:--|
| MoE trades in-distribution fit for capacity and loses to dense at matched parameters | `shazeer2017outrageously`, `fedus2022switch`, `lepikhin2021gshard`, `du2022glam` | yes — this is the stated motivation of the sparse-MoE line |
| the field's remedy is a load-balancing auxiliary loss | `fedus2022switch`, `lepikhin2021gshard`, `zoph2022stmoe` | yes — all three add an auxiliary balancing term |
| Switch uses top-1 routing with a balancing loss | `fedus2022switch` | yes — that is Switch's design |
| GShard scales the expert count | `lepikhin2021gshard` | yes — GShard's contribution |
| a retrieval slot in the sense of a learned cache | `grave2017ec` | yes — "continuous cache" stored past hidden activations and read by dot product |
| memory-reduction and model-parallelism techniques for large models | `rajbhandari2020zero`, `shoeybi2019megatron` | yes — ZeRO is memory partitioning; Megatron is model parallelism |
| Kaplan and Hoffmann establish the dense scaling laws | `kaplan2020scaling`, `hoffmann2022chinchilla` | yes |
| ~~"establish the dense scaling laws [`shoeybi2019megatron`]"~~ | `shoeybi2019megatron` | NO — fixed. Megatron-LM is about model parallelism for large models, not scaling laws. **The citation was removed from that sentence and moved to the memory/parallelism sentence**, where it is correct. |
| ~~"`zoph2022stmoe` study expert specialization post hoc"~~ | `zoph2022stmoe` | PARTLY — reworded. ST-MoE's stated contribution is training stability and transferable quality; it does analyse specialization, but the original wording implied specialization was its central subject. **Now reads "analyses expert specialization empirically after training, alongside training stability and transfer".** |
| routing entropy analysed empirically | `lewis2021base` | yes — Base Layers analyses routing balance |
| BLiMP is 67 subtasks × 1000 pairs each | `warstadt2019blimp` | yes — verified against the released corpus this paper itself scores |
| WikiText-2 is the in-domain Wikipedia-register exam | `merity2016wikitext` | yes |
| attention sinks / massive activations are prior names for single-token transients | `xiao2023streaming`, `sun2024massive` | yes — both name the phenomenon |

Two attributions were wrong and were corrected (Megatron for scaling laws; ST-MoE's subject).
The rest were checked and hold. The check is reproducible: `verify/audit/audit14.py` validates that
every arXiv id resolves and that each bibliography title matches the live title, and the fifteen
abstracts behind this ledger were fetched from arxiv.org in the same session.

## The remaining citations: what each is used for

These are method, dataset and architecture references rather than claims, so a one-line
justification each is enough. Every key in the bibliography appears in one of the two tables.

| key | used in this paper for |
|:--|:--|
| `borgeaud2022retro` | precedent for retrieval from a large corpus |
| `brown2020gpt3` | dense reference architecture / few-shot framing |
| `choi1975completely` | Choi's theorem, which the CPTP routing argument rests on |
| `chowdhery2022palm` | scale of dense/MoE pretraining at the frontier |
| `clark2022unified` | scaling laws specifically for routed models |
| `dai2019transformerxl` | bounded-context precedent |
| `dehghani2022efficiency` | the efficiency-metric critique the multi-axis table answers |
| `du2022glam` | sparse MoE at scale with a balancing term |
| `hoffmann2022chinchilla` | the 20-tokens-per-parameter protocol the gpt2 arms follow |
| `hsieh2024ruler` | long-context suite named as out of scope |
| `kaplan2020scaling` | dense scaling laws |
| `kraus1983states` | Kraus operators, the algebra of the routing map |
| `kuratov2024babilong` | long-context suite named as out of scope |
| `lample2019pkm` | product-key memory, an alternative memory design |
| `lepikhin2021gshard` | expert-count scaling and the balancing loss |
| `lewis2021base` | routing-balance analysis, an alternative to a learned router |
| `lou2026lhe` | the companion theory paper that derives the algebra |
| `lou2026liqomind` | this paper's own series entry |
| `lou2026reacher` | this paper's own series entry |
| `maharana2024locomo` | long-context suite named as out of scope |
| `merity2016wikitext` | WikiText-2, one of the three exams |
| `penedo2024fineweb` | FineWeb, the training stream |
| `radford2019gpt2` | GPT-2, the dense baseline recipe |
| `rae2020compressive` | compressed memory precedent |
| `rajbhandari2020zero` | memory partitioning for large models |
| `roller2021hash` | hash routing, an alternative to a learned router |
| `fedus2022review` | the review of sparse expert models behind the opening background claim |
| `shazeer2017outrageously` | the sparsely-gated MoE layer this line descends from |
| `shoeybi2019megatron` | model parallelism for large dense models |
| `sun2024massive` | prior name for the single-token transient we re-name |
| `warstadt2019blimp` | BLiMP, one of the three exams |
| `wu2024longmemeval` | long-context suite named as out of scope |
| `xiao2023streaming` | prior name for the single-token transient we re-name |
| `zhang2024infinitebench` | long-context suite named as out of scope |
| `zoph2022stmoe` | training stability of sparse experts, and empirical specialization analysis |

| the library layer is reported in its own paper, which this paper cites as primary | Shi (none — `lou2026stelline`) | yes: Stelline's own abstract claims the four-channel causal index and the matched-protocol result; this paper cites it for the layer and re-reports none of its numbers |
| a ceiling bounds what any retriever on these exams can reach | Shi (none — `lou2026vmi`) | yes: VMI's own abstract defines the ceiling and the three-term decomposition; this paper cites it for the bound only |
| the 2×2 tiering experiment is shared, not owned here | Shi (none — `lou2026stelline` for the library half) | yes, and stated as shared: the arm-versus-control half is this paper's, the library half is theirs, and no result here depends on it |
