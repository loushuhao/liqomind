# -*- coding: utf-8 -*-
"""Eighty-first audit pass: the two copies carry the same evidence, not just the same conclusions.

The Chinese copy was missing two code blocks that the English uses as evidence: the retrieval slot's
`forward` line, which shows that `k` is never used and therefore accounts for 589,824 dead parameters; and
the two-line `V60` / `V50C` gate diff, which is what makes the 0.12-nat implementation floor traceable to a
single parameterisation choice. The conclusions were present in both copies; the **evidence** was not.

This pass compares structure rather than prose: block counts, the specific blocks, and the identifiers that
only those blocks contain."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
E=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
Z=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

ck('both copies carry the same number of code blocks',
   E.count('```')//2 == Z.count('```')//2,
   'EN %d ｜ ZH %d' % (E.count('```')//2, Z.count('```')//2))
ck('both carry the same number of figures', E.count('![') == Z.count('!['), '')
ck('both carry the same number of table separators', E.count('\n|--') == Z.count('\n|--'), '')

# 这两个代码块各自独有的标识符，必须在两份里都出现
EVIDENCE={
 'the retrieval slot forward line': ['ExRetSlot.forward', 'q, v, o are used'],
 'the two-implementation gate diff': ['wskip', 'FUSECE', '9.8433', '36,864'],
 'the parameters line': ['124,498,013'],
}
for name, ids in EVIDENCE.items():
    for i in ids:
        ck('both copies carry %r (%s)' % (i, name), i in E and i in Z,
           'EN=%s ZH=%s' % (i in E, i in Z))

# 那个 0.12 的界线主张必须两份都有
ck('both copies state the implementation floor as a bound',
   ('0.12' in E) and ('0.12' in Z), '')
ck('both say no claim rests below it',
   'No claim in this paper rests on a difference smaller than 0.12' in E
   and '本文没有任何主张依赖小于 0.12' in Z, '')

print('  code blocks: EN %d ｜ ZH %d ｜ identifiers checked: %d'
      % (E.count('```')//2, Z.count('```')//2, sum(len(v) for v in EVIDENCE.values())))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-81 CHECKS PASS')
