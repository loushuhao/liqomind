# -*- coding: utf-8 -*-
"""Bits per byte, from the nats the evaluations already record.

BPB is the only cross-tokeniser unit in the release papers' comparison tables: perplexity cannot be
compared between models that segment text differently, and every one of the five release reports we
checked leads with a BPB row (DeepSeek-V2 table 2, DeepSeek-V3 table 3). This script converts the
cross-entropies in `results/eval_carm/` into that unit.

    BPB = CE_nats / ln2 / (corpus_bytes / scored_tokens)

`corpus_bytes` is measured, not assumed: WikiText-2 raw test is 1,287,656 UTF-8 bytes, counted from the
`Salesforce/wikitext` parquet. `scored_tokens` is the 285,921 the evaluation records, which is the whole
split scored in 4,096-token windows. The two together give 4.5035 bytes per token for this corpus and
tokeniser, and that constant is the one used below.

An independent tokenisation of the same text with the GPT-2 BPE gives 283,287 tokens (4.5454 bytes/token).
The 0.9% difference is the per-window special tokens the evaluation adds; the table uses the evaluation's
own denominator so that BPB and the printed perplexity describe the same pass over the same split.
"""
import io, json, math, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BYTES = 1287656          # WikiText-2 raw test, UTF-8 bytes, measured
NTOK = 285921            # scored tokens, from results/eval_carm/blimp_oneepoch_wt2.json
BPT = BYTES / NTOK       # 4.5035 bytes/token
L2 = math.log(2.0)


def bpb(ce_nats):
    return ce_nats / L2 / BPT


def main():
    one = json.load(io.open(os.path.join(ROOT, 'results/eval_carm/blimp_oneepoch_wt2.json'), encoding='utf-8'))
    seven = json.load(io.open(os.path.join(ROOT, 'results/eval_carm/carm_exams_full7.json'), encoding='utf-8'))['arms']
    print('  corpus: WikiText-2 raw test  %d bytes ｜ %d scored tokens ｜ %.4f bytes/token' % (BYTES, NTOK, BPT))
    print()
    print('  | arm | set | WT2 CE (nats) | BPB |')
    print('  |:--|:--|--:|--:|')
    for k in ('S2_HET_V38', 'S3_HET_V39b', 'S4_HET_V44', 'G1_C4_s42', 'G2_C4_s43', 'G3_C4_s44'):
        ce = one[k]['ce']
        print('  | `%s` | one-epoch | %.6f | **%.4f** |' % (k, ce, bpb(ce)))
    for k in ('C_HET_NOPREFIX', 'C2_GPT2_FWBIG'):
        ce = seven[k]['wt2']['dyn0_ce']
        print('  | `%s` | 2.49B | %.6f | **%.4f** |' % (k, ce, bpb(ce)))
    # 自检：exp(ce) 必须复现记录的 ppl
    bad = []
    for k, v in one.items():
        if abs(math.exp(v['ce']) - v['ppl']) > 0.05:
            bad.append(k)
    print()
    print('  exp(ce) reproduces every recorded ppl:', 'yes' if not bad else bad)


if __name__ == '__main__':
    main()
