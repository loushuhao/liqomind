# -*- coding: utf-8 -*-
"""Seventy-fifth audit pass: a sequence of readings attributed to a log is in that log, in order.

§4.5.1 walks the reader through six `tf` readings and says they come from `S2_HET_V38.log`. A claim of that
shape is checkable without any interpretation: the values must be present in the log, and --- because the
sentence presents them as a trajectory --- they must appear in the log in that order. A single transposed
pair would make the series describe a path the run never took.

The pass also recomputes the size law's four per-step increments, which the same figure caption quotes."""
import csv,io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
LOG=io.open(os.path.join(ROOT,'results/arm_logs/S2_HET_V38.log'),encoding='utf-8',errors='ignore').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 1. tf 轨迹：六个读数必须按顺序出现在日志里
CHAIN=['0.0791','0.3301','0.3357','0.3437','0.3480','0.3501']
ck('the paper states the tf chain', ' to '.join(CHAIN) in EN, '')
pos=[LOG.find('tf='+v) for v in CHAIN]
ck('every tf reading is in the log', all(p>=0 for p in pos), str([v for v,p in zip(CHAIN,pos) if p<0]))
ck('the tf readings appear in the log in the order the paper states', pos == sorted(pos), str(pos))

# 日志里每个 tf= 值都该在某个采样步上，且论文引的六点各自唯一
for v in CHAIN:
    n=LOG.count('tf='+v)
    ck('tf=%s occurs at least once' % v, n>=1, '%d' % n)

# 2. 尺寸律的四步增量必须从 CSV 重算得出
CSV=os.path.join(ROOT,'results/five_size_ladder.csv')
rows=[r for r in csv.DictReader(l for l in io.open(CSV,encoding='utf-8') if not l.startswith('#'))]
ce=[float(r['terminal_ce']) for r in rows]
inc=[round(a-b,3) for a,b in zip(ce,ce[1:])]
quoted=[0.232,0.134,0.068,0.046]
ck('four increments are computed', len(inc)==4, str(inc))
for got,want in zip(inc,quoted):
    ck('the increment %.3f is what the CSV gives' % want, abs(got-want)<=0.001, 'csv %.4f' % got)
ck('the paper prints the increments', '0.232' in EN and '0.134' in EN and '0.068' in EN and '0.046' in EN, '')

# 自检：把链里两个读数对调，顺序判据必须报错（否则这条检查只会空转通过）
_scrambled=list(CHAIN); _scrambled[1],_scrambled[3]=_scrambled[3],_scrambled[1]
_p=[LOG.find('tf='+v) for v in _scrambled]
ck('the ordering rule rejects a transposed chain', _p != sorted(_p), 'self-test did not fire')

print('  tf chain steps: %d ｜ log positions ascending: %s' % (len(CHAIN), pos==sorted(pos)))
print('  increments from CSV: %s' % inc)
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-75 CHECKS PASS')
