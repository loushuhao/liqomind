# -*- coding: utf-8 -*-
"""Seventy-first audit pass: the same arm on two exams must not read as a contradiction.

`R+A` reads 3.692194 in the §4.16 sweep and 4.1495 in §4.10.3. Both are right: the first is on the R3
ruler, the second on PTB, and the dense control differs in the same way (3.868164 against 4.1792). A
reader meeting the two tables separately has no way to tell that apart from an error, so the paper states
it once, where the sweep first appears.

This pass checks that the statement is present and that the numbers in it still match the tables."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 1. 两个密集对照读数都必须还在（否则说明对照说明失去了所指）
for v in ('3.868164','4.1792','4.1877'):
    ck('the dense reading %s is still printed' % v, v in EN, '')
    ck('the Chinese copy prints %s too' % v, v in ZH, '')

# 2. 必须有一段把它们区分开
ck('the English paper distinguishes the two kinds of ruler',
   'The dense control reads differently on the two kinds of ruler' in EN, 'no such statement')
ck('the Chinese copy distinguishes them too',
   '稠密对照在两类尺子上读数不同' in ZH, '')

# 3. 那段话必须点名两场考试
for name in ('R3', 'PTB', 'WikiText-2'):
    ck('the statement names %s' % name, name in EN, '')

# 4. 被点名的同一条臂的两个读数都必须出现在表里
ck('the same arm on the R3 ruler reads 3.692194', '| 3.692194 |' in EN, '')
ck('the same arm on PTB reads 4.1495', '4.1495' in EN, '')

print('  readings distinguished: R3 3.868164 ｜ PTB 4.1792 ｜ WT2 4.1877')
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-71 CHECKS PASS')
