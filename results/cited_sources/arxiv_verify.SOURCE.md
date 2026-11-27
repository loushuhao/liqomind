# Live verification of every arXiv identifier the bibliography cites

Fifteen arXiv IDs appear in `paper/refs.bib`. Each was queried against `arxiv.org/abs/<id>` and the
returned title recorded in `arxiv_verify.json`. **All fifteen resolve, and all fifteen titles agree
with the title given in the bibliography** — checked by a word-overlap test in
`verify/audit/audit14.py`, which fails if a bib title shares fewer than half its long words with
the live title.

| arXiv | key | live title |
|:--|:--|:--|
| 1609.07843 | `merity2016wikitext` | Pointer Sentinel Mixture Models |
| 1612.04426 | `grave2017ec` | Improving Neural Language Models with a Continuous Cache |
| 1909.08053 | `shoeybi2019megatron` | Megatron-LM |
| 2001.08361 | `kaplan2020scaling` | Scaling Laws for Neural Language Models |
| 2202.08906 | `zoph2022stmoe` | ST-MoE |
| 2204.02311 | `chowdhery2022palm` | PaLM |
| 2209.01667 | `fedus2022review` | A Review of Sparse Expert Models |
| 2309.17453 | `xiao2023streaming` | Efficient Streaming Language Models with Attention Sinks |
| 2402.13718 | `zhang2024infinitebench` | ∞Bench |
| 2402.17753 | `maharana2024locomo` | Evaluating Very Long-Term Conversational Memory |
| 2402.17762 | `sun2024massive` | Massive Activations in Large Language Models |
| 2404.06654 | `hsieh2024ruler` | RULER |
| 2406.10149 | `kuratov2024babilong` | BABILong |
| 2406.17557 | `penedo2024fineweb` | The FineWeb Datasets |
| 2410.10813 | `wu2024longmemeval` | LongMemEval |

Refresh with `LIQO_ONLINE=1 python3 verify/audit/audit14.py`. Without that variable the check runs
offline against this record, so the gate works on a machine with no network.
