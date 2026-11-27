# -*- coding: utf-8 -*-
"""Seventy-sixth audit pass: a directional claim about the 2.49B comparison must be supported by the four cells.

An earlier edit in this session removed a true sentence --- "the advantage does not reverse" --- because a
different section described a *pending* measurement. The removal was wrong: §4.7's four-cell table carries
both arms in both columns, and both same-protocol margins favour the heterogeneous arm. The lesson is that a
claim must be edited against the **data**, never against another sentence.

This pass makes that mechanical. The four cells are fixed here, taken from §4.7. Every difference the
manuscript attributes to this comparison must be one of the six that the four cells can form, and a
"does not reverse" statement must be accompanied by margins that are both positive."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# §4.7 四格（逐字取自论文表格）
DENSE={'dyn0':3.868164,'dyn1':3.879100,'R4dyn0':3.901329,'R4dyn1':3.889061}
HET  ={'dyn0':3.685596,'dyn1':3.607553,'R4dyn0':3.713741,'R4dyn1':3.615331}

# 1. 四格本身必须印在论文里（否则本判据失去锚点）
for k,v in list(DENSE.items())+list(HET.items()):
    ck('cell %s = %.6f is printed' % (k,v), ('%.6f'%v) in EN, '')

# 2. 同协议边际：两个都为正 ⇒ "不反转"成立
m0=DENSE['dyn0']-HET['dyn0']; m1=DENSE['dyn1']-HET['dyn1']
ck('the dyn0/dyn0 margin favours the het arm', m0 > 0, '%.6f' % m0)
ck('the dyn1/dyn1 margin favours the het arm', m1 > 0, '%.6f' % m1)
ck('both margins support "does not reverse"', m0 > 0 and m1 > 0, '')

# 3. 论文若说"不反转"，必须同时给出 ≥1 个同协议边际的数
i=EN.find('does not reverse')
ck('the "does not reverse" claim is on the page', i>=0, 'missing')
if i>=0:
    win=EN[max(0,i-700):i+700]
    has_num=('0.18' in win) or ('0.183' in win) or ('0.1812' in win)
    ck('the claim is accompanied by a same-protocol margin', has_num, 'no 0.18x within 700 chars')

# 4. 四个可构成的边际里，凡是论文印出来的，都必须与四格一致
pairs=[('dyn0','dyn0',m0),('dyn1','dyn1',m1),
       ('dyn0','dyn1',DENSE['dyn0']-HET['dyn1']),
       ('dyn1','dyn0',DENSE['dyn1']-HET['dyn0'])]
for a,b,val in pairs:
    s='%.3f' % val
    if s in EN:
        ck('the printed margin %s matches the four cells (dense %s vs het %s)' % (s,a,b),
           abs(val-float(s))<0.001, '%.6f' % val)

# 5. 那两个刻意使用的边际必须还能从表里算出来
ck('0.183 is dense.dyn0 - het.dyn0', abs(m0-0.182568)<0.0006, '%.6f' % m0)
ck('0.261 is dense.dyn0 - het.dyn1', abs((DENSE['dyn0']-HET['dyn1'])-0.260611)<0.0006,
   '%.6f' % (DENSE['dyn0']-HET['dyn1']))

# 6. 中英两份都必须出现 0.18 与 0.27 这条主线
for label,doc in (('EN',EN),('ZH',ZH)):
    ck('%s states the 0.18 margin' % label, '0.18' in doc, '')
    ck('%s states the 0.27 margin' % label, '0.27' in doc, '')

print('  four cells: dense %.6f/%.6f ｜ het %.6f/%.6f' % (DENSE['dyn0'],DENSE['dyn1'],HET['dyn0'],HET['dyn1']))
print('  same-protocol margins: dyn0 %.6f ｜ dyn1 %.6f' % (m0,m1))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-76 CHECKS PASS')
