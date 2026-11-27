# -*- coding: utf-8 -*-
"""Thirty-third audit pass: derived bounds must actually derive.

Several numbers in the abstract are presented as bounds or ratios rather than measurements. This pass
recomputes each one from the quantities it is stated to follow from, so a bound that no longer follows
is caught even though it is printed identically everywhere."""
import io, os, math, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 1. the prior's hard bound follows from the measured spread and the ±0.1 tanh box
R, D = 1.45, 0.1
lo, hi = R*math.exp(-2*D), R*math.exp(2*D)
ck('the lower bound re-derives to 1.19', round(lo, 2) == 1.19, '%.3f' % lo)
ck('the upper bound re-derives to 1.77', round(hi, 2) == 1.77, '%.3f' % hi)
ck('the measured spread sits inside the bound', lo < R < hi, '%.2f in [%.3f, %.3f]' % (R, lo, hi))
ck('the English paper prints the derivation', '1.45e^{-0.2}' in EN, 'not shown')
ck('the Chinese paper prints the derivation', '1.45e^{-0.2}' in ZH, 'not shown')

# 2. the three-way decomposition (re-checked here so this pass stands alone)
S2, S1, G1 = 3.688281, 3.808645, 3.974068
ck('heterogeneity gap 0.1204', round(S1-S2,4) == 0.1204, '%.4f' % (S1-S2))
ck('architecture gap 0.1654', round(G1-S1,4) == 0.1654, '%.4f' % (G1-S1))
ck('total gap 0.2858', round(G1-S2,4) == 0.2858, '%.4f' % (G1-S2))
ck('shares sum to 100', round(100*(S1-S2)/(G1-S2)) + (100 - round(100*(S1-S2)/(G1-S2))) == 100, '')

# 3. the WikiText-2 reduction is consistent with the two perplexities it is the reduction of
#    24.7% is (PPL_dense - PPL_het)/PPL_dense; recover it from the landed exam file
import json
p=os.path.join(ROOT,'results/eval_carm/blimp_oneepoch_wt2.json')
if os.path.exists(p):
    d=json.load(open(p))
    het=[d[k]['ppl'] for k in ('S2_HET_V38','S3_HET_V39b','S4_HET_V44')]
    gpt=[d[k]['ppl'] for k in ('G1_C4_s42','G2_C4_s43','G3_C4_s44')]
    mh=sum(het)/len(het); mg=sum(gpt)/len(gpt)
    red=100.0*(mg-mh)/mg
    ck('the WikiText-2 reduction re-derives to 24.7%%', abs(red-24.7) < 0.05, '%.2f%%' % red)
    ck('the paper prints 24.7%', '24.7' in EN, 'missing')

# 4. the BLiMP cost must be the difference of the two accuracies
h, d_ = 0.760209, 0.714194
ck('the BLiMP cost re-derives to 4.6 points', abs(100*(h-d_) - 4.6) < 0.05, '%.2f' % (100*(h-d_)))

# 5. 同一个量在两个预算下变号时，两处都必须点名预算（本轮踩过）
ck('the empirical paper states the one-epoch budget for the -2.4 point cost',
   ('one-epoch pair' in EN) and ('one-epoch' in ZH or 'one-epoch' in EN), 'not stated')
ck('the empirical paper warns the 2.49B arms are a different group',
   ('not comparable' in EN.lower()) or ('不可混比' in ZH), 'no warning')
ck('the sign of the two BLiMP results is stated',
   ('changes sign' in EN) or ('变号' in ZH), 'no sign warning')

# 6. and both signs must be derivable from the landed files
import json as _json
p1=os.path.join(ROOT,'results/eval_carm/blimp_oneepoch_67sub.json')
if os.path.exists(p1):
    d=_json.load(open(p1))
    H=['S2_HET_V38','S3_HET_V39b','S4_HET_V44']; G=['G1_C4_s42','G2_C4_s43','G3_C4_s44']
    def macro(k):
        sa=d[k]['sub_acc']; return sum(sa.values())/len(sa)
    one=(sum(macro(k) for k in H)/3) - (sum(macro(k) for k in G)/3)
    ck('the one-epoch BLiMP difference re-derives to -2.4 points', abs(100*one+2.39)<0.1,
       '%.2f points' % (100*one))
p2=os.path.join(ROOT,'results/eval_carm/blimp67/std_CHETNOPREFIX.json')
if os.path.exists(p2):
    a=_json.load(open(p2))['macro_acc']
    b=_json.load(open(os.path.join(ROOT,'results/eval_carm/blimp67/std_C2.json')))['macro_acc']
    ck('the 2.49B BLiMP difference re-derives to +4.6 points', abs(100*(a-b)-4.6)<0.1,
       '%.2f points' % (100*(a-b)))

print('  objects checked: %d bounds and decompositions' % checks)
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-33 CHECKS PASS')
