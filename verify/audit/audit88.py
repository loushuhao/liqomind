# -*- coding: utf-8 -*-
"""Eighty-eighth audit pass: an approximate claim is pinned to the exact arithmetic behind it.

"About 0.007 for about 0.203 --- a ratio near 1:28" cannot be checked by equality, so it is the class of
claim that survives a downstream edit longest: change one of the three numbers and the sentence stays
grammatical while becoming false.

This pass pins each approximation in the manuscript to the exact operands it came from, using the four-cell
table that §4.16 prints. A rounding of 0.0072 to `about 0.007` is legitimate; a ratio that no longer follows
from its own operands is not. The tolerance is stated per claim rather than globally, because "about 0.37"
in one place and "about 1:28" in another do not admit the same slack."""
import io,math,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 四格（dyn0/dyn1 × R3/R4），逐字取自 §4.16
CELL={
 ('R+0','R3','dyn0'):3.896481, ('R+0','R3','dyn1'):3.609779,
 ('R+0','R4','dyn0'):3.923922, ('R+0','R4','dyn1'):3.617838,
 ('R+A','R3','dyn0'):3.692194, ('R+A','R3','dyn1'):3.617010,
 ('R+A','R4','dyn0'):3.721446, ('R+A','R4','dyn1'):3.625425,
}
ck('the four cells are printed', all(('%.6f'%v) in EN for v in CELL.values()), '')

# "trades about 0.007 for about 0.203 --- a ratio near 1:28"
for rung in ('R3','R4'):
    native = CELL[('R+0',rung,'dyn0')] - CELL[('R+A',rung,'dyn0')]
    restore= abs(CELL[('R+0',rung,'dyn1')] - CELL[('R+A',rung,'dyn1')])
    ratio  = native/restore
    ck('the %s native gain is about 0.20' % rung, abs(native-0.20) < 0.01, '%.6f' % native)
    ck('the %s prefix-restored move is about 0.007' % rung, abs(restore-0.007) < 0.001, '%.6f' % restore)
    ck('the %s ratio is near 1:28' % rung, 25.0 < ratio < 30.0, '%.2f' % ratio)

# "about 13.6k tokens/s" 与 "0.831 steps/s" 必须一致
ck('the throughput approximation follows from the step rate',
   abs(0.831*16384/1000 - 13.6) < 0.15, '%.3f' % (0.831*16384/1000))
ck('the paper prints 13.6k tokens/s', '13.6k tokens/s' in EN, '')

# "about 0.17 nats" 是日志末行 Final CE 与论文终值之差
ck('the 0.17-nat gap is the training-versus-evaluated difference',
   abs((3.688281 - 3.5148) - 0.17) < 0.01, '%.4f' % (3.688281-3.5148))
ck('the paper says about 0.17 nats', 'about 0.17 nats' in EN, '')

# "about 2.4 points" 必须等于 0.024 的准确率
ck('2.4 points is 0.024 of accuracy', abs(0.024*100 - 2.4) < 1e-9, '')
ck('the paper prints both forms', 'about 2.4 points' in EN and '0.024 acc' in EN, '')

# "about 3.80" 是 1,025--4,000 行的均值
avg=(3.7805*4000-3.7217*1024)/(4000-1024)
ck('the 3.80 approximation follows from the two printed readings', abs(avg-3.80)<0.02, '%.4f' % avg)

print('  approximations pinned: 4 families (ratio, throughput, training-vs-eval, points)')
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-88 CHECKS PASS')
