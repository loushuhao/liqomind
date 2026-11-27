# -*- coding: utf-8 -*-
"""Forty-seventh audit pass: what the paper says it read from a raw log, read from that log.

The ruler table claims its values are re-derivable from `EVAL_45062_R3.log` and `EVAL_45062_R4.log`
"which print the same values as `CE=` lines". That is checkable: extract the `CE=` lines, and the table
must match them to the digit, including the deltas."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

LOGS=os.path.join(ROOT,'results/arm_logs')

def ce_values(name):
    p=os.path.join(LOGS,name)
    if not os.path.exists(p): return None
    return [float(x) for x in re.findall(r'CE=([0-9.]+)', io.open(p,encoding='utf-8',errors='ignore').read())]

r3, r4 = ce_values('EVAL_45062_R3.log'), ce_values('EVAL_45062_R4.log')
ck('the R3 raw log ships', r3 is not None, 'missing')
ck('the R4 raw log ships', r4 is not None, 'missing')
if r3 and r4:
    ck('R3 prints two CE lines', len(r3) == 2, str(r3))
    ck('R4 prints two CE lines', len(r4) == 2, str(r4))
    # 论文表里 R3/R4 两行
    for label, vals, row in (('R3', r3, '**R3 big4000**'), ('R4', r4, '**R4 seg4-4000**')):
        m = re.search(r'\| ' + re.escape(row) + r'[^|]*\| ([0-9.]+) \| ([0-9.]+) \| \*\*([−\-]?[0-9.]+)\*\*', EN)
        ck('the ruler table has a %s row' % label, m is not None, '')
        if m:
            f=lambda x: float(x.replace('\u2212','-'))
            d0, d1, delta = f(m.group(1)), f(m.group(2)), f(m.group(3))
            ck('%s dyn0 matches the log' % label, abs(d0 - vals[0]) < 5e-7, '%.6f vs %.6f' % (d0, vals[0]))
            ck('%s dyn1 matches the log' % label, abs(d1 - vals[1]) < 5e-7, '%.6f vs %.6f' % (d1, vals[1]))
            ck('%s delta re-derives' % label, abs(abs(delta) - abs(vals[0]-vals[1])) < 5e-7,
               '%.6f vs %.6f' % (abs(delta), abs(vals[0]-vals[1])))
    # 中文副本必须印同样的四个读数
    for v in (r3[0], r3[1], r4[0], r4[1]):
        s = '%.6f' % v
        ck('the Chinese copy prints %s' % s, s.rstrip('0').rstrip('.') in ZH or s in ZH, 'missing')

# 论文对这两个日志的用途声明必须与内容一致
ck('the paper says the logs print CE= lines', 'as `CE=` lines' in EN, '')

print('  R3 CE: %s ｜ R4 CE: %s' % (r3, r4))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-47 CHECKS PASS')
