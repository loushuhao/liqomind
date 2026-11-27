# -*- coding: utf-8 -*-
"""Seventy-ninth audit pass: a prediction the companion has already decided is not left open here.

§4.13's P3 offered the midpoint formula's N-dependence as something to be tested, and said "only N = 5 has
been tested at scale" --- as though N = 4 and N = 6 had not been run. They had: three arms at 3,000 steps
each, and the companion paper's §10.1 states the verdict plainly, "the formula is not N-universal even over
this narrow range", because N = 4 misses by 11%.

The two papers disagreed about whether a prediction was open. This pass keeps them agreed: the empirical
paper must report the three measurements, their deviations, and the N = 4 failure, wherever it discusses
P3 or the formula's reach."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
TH=io.open(os.path.join(ROOT,'../lhe/paper/THEORY_FINAL.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 三个实测值与公式值
MEAS=['0.334506','0.340224','0.340417']
FORM=['0.3750','0.3500','0.3333']

# 1. 理论篇必须仍把它们并列且给出结论
for v in MEAS+FORM:
    ck('the companion prints %s' % v, v in TH, '')
ck('the companion states the N=4 failure', '10.8%' in TH or '11%' in TH, '')
ck('the companion says the formula is not N-universal', 'not $N$-universal' in TH or 'not N-universal' in TH, '')

# 2. 实证篇的两处（§4.13 的 P3 与附录）都必须报三值并承认 N=4 的失配
for i,lab in ((EN.find('P3.'),'the P3 entry'),):
    ck('%s is found' % lab, i >= 0, '')
ck('P3 reports all three measurements', all(v in EN[EN.find('P3.'):EN.find('P4.')] for v in MEAS), '')
ck('P3 reports the N=4 failure', '11%' in EN[EN.find('P3.'):EN.find('P4.')], '')
ck('the appendix admits the non-uniform fit', 'do not fit the formula uniformly' in EN, '')
ck('the Chinese P3 does too', all(v in ZH for v in MEAS), '')

# 3. 禁止再说"只有 N=5 被测"
for bad in ('only N = 5 has been tested at scale','只有 N = 5 在大规模上被测试过'):
    ck('%r is gone' % bad, bad not in EN and bad not in ZH, 'still present')

# 4. 姊妹篇的节号引用必须对得上（原先指 §9，实际在 §10.1）
ck('the empirical paper points at the companion section that has the table',
   '§10.1' in EN, 'no reference to §10.1')

print('  measurements %s ｜ formula %s' % (MEAS, FORM))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-79 CHECKS PASS')
