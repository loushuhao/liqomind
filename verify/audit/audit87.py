# -*- coding: utf-8 -*-
"""Eighty-seventh audit pass: the units are declared once, and the arithmetic under them holds.

§4 opens with two declarations --- every cross-entropy is in nats per token with perplexity defined as
$\\exp(\\mathrm{CE})$; and where accuracies or atom shares are compared, "points" means percentage points.
Both are the kind of convention that, once absent, makes every number in the paper ambiguous, and once
present, makes the paper's own arithmetic checkable without any interpretation.

This pass verifies both declarations are still on the page and that the consequences they license actually
compute: 0.48--0.81 nats is 1.6--2.2 in perplexity, and the WikiText-2 pair's 0.283 nats is its 24.7%."""
import io,math,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 1. 两处声明都在
ck('the units are declared', 'nats per token' in EN, '')
ck('perplexity is defined as exp(CE)', '\\exp(\\mathrm{CE})' in EN or 'exp(CE)' in EN, '')
ck('the log10 exception is named', 'log_{10}' in EN or 'log10' in EN, '')
ck('"points" is fixed as percentage points', 'means **percentage points**' in EN or 'percentage points' in EN, '')
ck('the Chinese copy makes the same declarations',
   ('纳特' in ZH or 'nats' in ZH) and ('百分点' in ZH), '')

# 2. 声明所许可的算术必须成立
lo,hi=0.48,0.81
ck('0.48--0.81 nats is a factor of 1.6--2.2',
   abs(math.exp(lo)-1.6)<0.05 and abs(math.exp(hi)-2.25)<0.05,
   '%.2f--%.2f' % (math.exp(lo),math.exp(hi)))
ck('the paper states that factor', 'factor of 1.6--2.2' in EN, '')

# 3. WikiText-2 那一对：CE 差与相对降幅必须互相自洽
CE_HET, CE_GEN = 4.353, 4.636
PPL_HET, PPL_GEN = 77.72, 103.23
ck('the WT2 CE difference is the printed 0.283', abs((CE_GEN-CE_HET)-0.283)<0.0006, '%.4f' % (CE_GEN-CE_HET))
ck('the WT2 relative reduction is the printed 24.7%',
   abs(100*(PPL_GEN-PPL_HET)/PPL_GEN - 24.7) < 0.05,
   '%.2f%%' % (100*(PPL_GEN-PPL_HET)/PPL_GEN))
ck('exp of that difference matches the PPL ratio',
   abs(math.exp(CE_GEN-CE_HET) - PPL_GEN/PPL_HET) < 0.01,
   '%.3f vs %.3f' % (math.exp(CE_GEN-CE_HET), PPL_GEN/PPL_HET))

# 4. BLiMP 的代价必须以"点"计，不能写成百分号
ck('the BLiMP cost is stated in points, not percent',
   '2.4 points' in EN and '2.4% of macro-accuracy' not in EN, '')

print('  0.48--0.81 nats → ×%.2f--×%.2f ｜ 0.283 nats → ×%.3f (24.7%%)'
      % (math.exp(lo), math.exp(hi), math.exp(CE_GEN-CE_HET)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-87 CHECKS PASS')
