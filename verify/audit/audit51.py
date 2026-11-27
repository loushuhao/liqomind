# -*- coding: utf-8 -*-
"""Fifty-first audit pass: a derived table must be the difference of the table it derives from.

§4.10.3 prints the six arms' four readings, then a second table of their margins against the dense
control. Every margin is exactly dense − arm on the matching ruler; this pass re-derives all ten and
compares them with the printed values. It is the cleanest arithmetic in the paper, and it is the one a
reader will check first."""
import io, os
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 上面那张四读数表（PTB dyn0 / PTB dyn1 / WT2 dyn0 / WT2 dyn1）
READINGS={'R+C':(4.0499,3.9184,4.0926,3.9372),
          'R+B':(4.0558,3.9233,4.1033,3.9542),
          'R+A':(4.1495,4.0327,4.2210,4.0847),
          'R+0':(4.1710,3.9280,4.2510,3.9202),
          'C_HET_S2ENV':(4.1927,4.0408,4.2337,4.0497)}
DENSE=(4.1792,4.1877)
MARGINS={'R+C':(0.1293,0.0951),'R+B':(0.1234,0.0844),'R+A':(0.0297,-0.0333),
         'R+0':(0.0082,-0.0633),'C_HET_S2ENV':(-0.0135,-0.0460)}

for arm,(mp,mw) in MARGINS.items():
    rp=round(DENSE[0]-READINGS[arm][0],4)
    rw=round(DENSE[1]-READINGS[arm][2],4)
    ck('%s PTB margin re-derives to %+.4f' % (arm,mp), abs(rp-mp)<1e-9, '%+.4f' % rp)
    ck('%s WT2 margin re-derives to %+.4f' % (arm,mw), abs(rw-mw)<1e-9, '%+.4f' % rw)

# 表里的读数与边际必须真的印在论文里（中英都要）
# 论文用 U+2212 打印负号，比较前必须归一化
def norm(t): return t.replace('\u2212','-').replace('\u2013','-')
ENn, ZNn = norm(EN), norm(ZH)
for arm,(mp,mw) in MARGINS.items():
    ck('%s: the printed margin appears in EN' % arm,
       ('%+.4f' % mp).lstrip('+') in ENn and ('%+.4f' % mw).lstrip('+') in ENn, '')
    ck('%s: the printed margin appears in ZH' % arm,
       ('%.4f' % abs(mp)) in ZNn and ('%.4f' % abs(mw)) in ZNn, '')

# 两个稠密对照读数也必须与它自己的行一致
ck('the dense PTB reading is printed', '4.1792' in EN, '')
ck('the dense WT2 reading is printed', '4.1877' in EN, '')

print('  arms: %d ｜ margins re-derived: %d' % (len(MARGINS), 2*len(MARGINS)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-51 CHECKS PASS')
