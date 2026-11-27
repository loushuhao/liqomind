# -*- coding: utf-8 -*-
"""Sixty-first audit pass: the end-of-text penalty, and which column it is a penalty against.

The paper says the end-of-text penalty is "+0.85 to +0.96 nats". Computed against `dyn0` the four archived
exams give 0.52---0.85, which does not match; computed against the real-prefix column (`dyn1`) they give
0.85---0.96, which does. The sentence now names its baseline, because a reader who picks the wrong column
gets a different range and no way to tell which was meant."""
import io, math, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
A=os.path.join(ROOT,'results/eval_carm/_archive')
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def ces(name):
    p=os.path.join(A,name+'.txt')
    if not os.path.exists(p): return {}
    t=io.open(p,encoding='utf-8',errors='ignore').read()
    return {int(m.group(1)): float(m.group(2)) for m in re.finditer(r'eval_dyn=(\d)[^\n]*?CE=([0-9.]+)', t)}

ARMS={}
for arm in ('Rp0','RpA'):
    for exam in ('ptb','wt2'):
        v={}
        for i in (1,2,3): v.update(ces('ev_%s_%s_%d'%(arm,exam,i)))
        if v: ARMS['%s %s'%(arm,exam.upper())]=v
ck('the four archived exams are readable', len(ARMS) == 4, str(sorted(ARMS)))
ck('each exam carries all four protocols', all(set(v) >= {0,1,2,3} for v in ARMS.values()), '')

against_d1=[v[3]-v[1] for v in ARMS.values()]
against_d0=[v[3]-v[0] for v in ARMS.values()]
print('  vs dyn1: %.3f -- %.3f ｜ vs dyn0: %.3f -- %.3f'
      % (min(against_d1), max(against_d1), min(against_d0), max(against_d0)))

ck('against the real prefix the penalty is 0.85--0.96', 
   abs(min(against_d1)-0.85) < 0.01 and abs(max(against_d1)-0.96) < 0.01,
   '%.3f--%.3f' % (min(against_d1), max(against_d1)))
ck('against dyn0 it is a different range, so the baseline matters',
   abs(min(against_d0)-0.52) < 0.01 and abs(max(against_d0)-0.85) < 0.02,
   '%.3f--%.3f' % (min(against_d0), max(against_d0)))

# 论文必须点名基准
ck('the English paper names the baseline', 'measured against the real-prefix column' in EN, '')
ck('the Chinese copy names it too', '相对真前缀那一列' in ZH, '')
ck('the paper still prints the range', '0.85 to +0.96' in EN, '')
ck('the Chinese copy still prints the range', '0.85 至 +0.96' in ZH, '')

# 四协议的值本身必须与论文表格一致（四位）
for label, v in ARMS.items():
    for k, x in v.items():
        s='%.4f' % x
        ck('%s dyn%d = %s is printed' % (label, k, s), s in EN, '')

print('  exams: %d ｜ protocols each: 4' % len(ARMS))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-61 CHECKS PASS')
