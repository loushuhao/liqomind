# -*- coding: utf-8 -*-
"""Hundred-and-twentieth audit pass: the table convention is stated, completely, in both copies.

§4 declares the convention once: bold marks the reading the surrounding text relies on, not the largest number;
where the text makes the opposite point the bold goes on the losing or attained value; and "bold = best" is
explicitly denied, with "largest"/"smallest" written out where it matters. Three clauses, and a translation can
drop one without any number changing.

**A count-based version of this check was tried and rejected.** Requiring at most one bold data cell per row
fires on 57 rows --- summary rows that bold all five atoms, and rows whose prose cell is emphasised. The stated
convention is about *reliance*, not about how many cells a row bolds, so the count is not the invariant. What
is checkable is that the declaration itself is complete in both copies."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=' '.join(io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read().split())
ZH=' '.join(io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read().split())
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

EN_PTS=[('bold marks the reading the text relies on', 'the reading the surrounding text relies on' in EN),
        ('it is not the largest number', 'not the largest number' in EN),
        ('it can fall on the losing or attained value',
         'the bold goes on the losing or attained value' in EN),
        ('"bold = best" is denied', 'bold = best' in EN),
        ('largest/smallest are written out where they matter',
         'says "largest" or "smallest" in words' in EN)]
ZH_PTS=[('bold marks the reading the text relies on', '表中的粗体标记' in ZH),
        ('it is not the largest number', '不是最大的数' in ZH),
        ('it can fall on the losing or attained value', '粗体就落在输的那个值' in ZH),
        ('"bold = best" is denied', '粗体=最好' in ZH),
        ('largest/smallest are written out where they matter',
         '"最大"' in ZH and '"最小"' in ZH)]
for (name, ok_e), (_, ok_z) in zip(EN_PTS, ZH_PTS):
    ck('English states the convention: %s' % name, ok_e, '')
    ck('Chinese states the convention: %s' % name, ok_z, '')

# 声明必须放在 §4 的开头附近，而不是散落在正文里
i=EN.find('the reading the surrounding text relies on')
ck('the statement sits in chapter 4 opening', 0 < i < EN.find('### 4.2') if '### 4.2' in EN else True, '')

print('  convention clauses checked: %d ｜ both copies complete: %s'
      % (len(EN_PTS), 'yes' if all(e and z for (_,e),(_,z) in zip(EN_PTS,ZH_PTS)) else 'no'))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-120 CHECKS PASS')
