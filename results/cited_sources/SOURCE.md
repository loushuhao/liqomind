# Small source files the manuscript cites, copied in

Repository status. This directory is part of the data area, not of the public
repository; `PUBLIC_RELEASE.md` states the split.

Every file here was cited by the manuscript as the place a number came from, and every one is
small enough to ship. They are copied verbatim under a name that says which arm they belong to,
so the paper's reference and this directory's file are not two different names for one thing.

| file here | original path on the data centre | bytes | md5 | cited for |
|:--|:--|--:|:--|:--|
| `ehe842m_cross_T4096_4K.json` | `ORDERS/EHE_842M_ARCHIVE/cross_T4096_4K.json` | 69 | `46920e951ca38284dabac101838453ce` | §4.2.2 — the 842M rung's cross-domain reading |
| `g400_result.json` | `ORDERS/GPT2_V60_400M_ARCHIVE/g400_result.json` | 613 | `298b0f8ff6bf7bdd6e151efd068dcfc4` | §4.2 — the dense 400M rung |
| `HET700_monitor.jsonl` | `VAULT_HET700/monitor.jsonl` | 21,212 | `456cef845a450c596744abd1aa477b99` | §4.17 — the 754.9M arm's per-step monitor |
| `G1_C4_s42_cross_T4096.json` | `VAULT_V50B/G1_C4_s42/cross_T4096.json` | 164 | `a7916d41c1abb53cc0e7e552585a168d` | §4.2.3 — one of the three dense seed-42 readings |

| `ehe124m_cross_domain_4000.json` | `ORDERS/V60_ARMS/EHE-124M/cross_domain_4000.json` | 114 | fcb4c04685ef4b00979ba04e5671c6e6 | §4.3 — the 124M arm's four-domain reading, including the 3.9574 quoted there |

## Why the names differ from the originals

The originals live at four different paths and two of them are literally called
`cross_T4096.json`. Shipping four files under one name would recreate exactly the ambiguity this
directory exists to remove, so each copy carries its arm in its name. The mapping table above is
the authority: any paper reference can be resolved to one row here.

## What these files support and what they do not

Support: the specific cross-entropy readings the paper attributes to them, and — for
`HET700_monitor.jsonl` — the per-step `ipr`, `tf` and `metric_g` series that §4.17 and Fig. 6
summarise.

Do not support: any claim about *why* a reading has the value it has, and nothing about arms
other than the one in the file's name. In particular `g400_result.json` is one dense arm's
result, not a statement about dense models in general.

| `arxiv_verify.json` | the arXiv metadata check for the bibliography: per-entry status and the resolver response, feeding `code/build/verify_bib.py` |

## `HET700_monitor.jsonl` carries several loggers' rows for the same step

Fifty rows, twenty-three distinct steps: **each step appears two to four times**, with `s_mean` differing in the
third decimal and `train_ce` in the third. They are not duplicates in the file-transfer sense — different `s_layer`
arrays, different `val_ce` — but several monitoring passes writing to the same log.

**The paper quotes `train.log` for this quantity and says so** (§D.1 notes 1.0019 against 1.0011 at step 306).
A reader who opens *this* file and takes the first row at a given step will get a different third decimal than the
paper. The row the paper matches is the one whose `s_mean` is 1.0019 at step 306 and 3.4835 at step 45,062; the
duplication is why that sentence exists.
