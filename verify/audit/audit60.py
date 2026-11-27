# -*- coding: utf-8 -*-
"""Sixtieth audit pass: the five-size law, refitted from its own CSV.

§4.2.1 reports `CE = a - b*log10(P/1M)` with a = 4.745, b = 0.391, R^2 = 0.969, and the CSV beside it
carries the five points plus the actual parameter counts each was measured at. This pass refits the line
from those five points and compares. It also checks that fitting the nominal labels instead --- the trap
the CSV's header warns about --- gives the other pair of coefficients, so the warning is not decorative."""
import csv, io, math, os
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
CSV=os.path.join(ROOT,'results/five_size_ladder.csv')
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

ck('the ladder CSV ships', os.path.exists(CSV), '')
rows=[r for r in csv.DictReader(l for l in io.open(CSV,encoding='utf-8') if not l.startswith('#'))]
ck('the ladder has five rungs', len(rows) == 5, '%d' % len(rows))

for r in rows:
    ce='%.4f' % float(r['terminal_ce'])
    ck('CE %s of the %s rung is printed' % (ce, r['params_m_nominal']), ce in EN, '')

def fit(xs, ys):
    n=len(xs); mx=sum(xs)/n; my=sum(ys)/n
    b=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/sum((x-mx)**2 for x in xs)
    a=my-b*mx
    ss_t=sum((y-my)**2 for y in ys); ss_r=sum((y-(a+b*x))**2 for x,y in zip(xs,ys))
    return a, b, 1-ss_r/ss_t

act=[(float(r['params_m_actual']), float(r['terminal_ce'])) for r in rows]
nom=[(float(r['params_m_nominal']), float(r['terminal_ce'])) for r in rows]
a1,b1,r1 = fit([math.log10(x) for x,_ in act], [y for _,y in act])
a2,b2,r2 = fit([math.log10(x) for x,_ in nom], [y for _,y in nom])

ck('the refit on actual parameters gives a = 4.745', abs(a1-4.745) < 0.001, '%.3f' % a1)
ck('the refit on actual parameters gives |b| = 0.391', abs(abs(b1)-0.391) < 0.001, '%.3f' % b1)
ck('the refit gives R^2 = 0.969', abs(r1-0.969) < 0.001, '%.3f' % r1)
ck('the nominal-label fit gives the warned-about pair', abs(a2-4.712) < 0.002 and abs(abs(b2)-0.375) < 0.002,
   'a=%.3f b=%.3f' % (a2, abs(b2)))

# 论文与中文副本必须印这三个数
for v in ('4.745','0.391','0.969'):
    ck('the English paper prints %s' % v, v in EN, '')
    ck('the Chinese copy prints %s' % v, v in ZH, '')

# 斜率符号与 §4.2.1 的定义式一致：CE = a - b*log10(P)，故 b>0 而拟合斜率 <0
ck('the slope sign matches the stated form', b1 < 0, '%.3f' % b1)
ck('the paper states the form', 'a - b*log10' in EN or 'a - b\\,log' in EN or 'a - b' in EN, '')

print('  fitted on actual: a=%.3f b=%.3f R2=%.3f ｜ on nominal: a=%.3f b=%.3f R2=%.3f'
      % (a1, abs(b1), r1, a2, abs(b2), r2))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-60 CHECKS PASS')
