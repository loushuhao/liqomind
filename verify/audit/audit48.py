# -*- coding: utf-8 -*-
"""Forty-eighth audit pass: the bibliography, end to end.

Three things must line up: every key the text cites exists in refs.bib, every entry in refs.bib that the
text should cite is cited, and the printed reference list has exactly as many numbered entries as there
are cited keys, numbered without gaps. The last of those is what a reader actually sees."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
BIB=io.open(os.path.join(ROOT,'paper/refs.bib'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

cited=set(re.findall(r'@([A-Za-z0-9_:\-]+)', EN))
keyed=set(re.findall(r'@\w+\{([A-Za-z0-9_:\-]+),', BIB))
ck('the bibliography ships', len(keyed) >= 30, '%d entries' % len(keyed))
ck('every cited key exists in refs.bib', not (cited-keyed), str(sorted(cited-keyed)[:5]))

# 只有本篇自身与姊妹理论篇可以不被引用
SELF = {'lou2026liqomind','lou2026reacher','lou2026lhe'}
unc = sorted(keyed - cited - SELF)
ck('every other bib entry is cited', not unc, str(unc[:6]))

def refs_items(txt):
    i=txt.find('## References')
    if i < 0: i = txt.find('## 参考文献')
    j=txt.find('\n## ', i+5)
    seg=txt[i:j if j>0 else len(txt)]
    return [int(n) for n in re.findall(r'(?m)^(\d+)\.\s', seg)]

for label, doc in (('EN', EN), ('ZH', ZH)):
    nums=refs_items(doc)
    ck('%s: the printed reference list exists' % label, len(nums) >= 30, '%d' % len(nums))
    ck('%s: the list is numbered without gaps' % label, nums == list(range(1, len(nums)+1)), '')
    ck('%s: the list has one entry per cited key' % label, len(nums) == len(cited),
       'list %d ｜ cited %d' % (len(nums), len(cited)))

ck('the two copies print the same number of references',
   len(refs_items(EN)) == len(refs_items(ZH)), '')

print('  bib keys: %d ｜ cited: %d ｜ printed: %d' % (len(keyed), len(cited), len(refs_items(EN))))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-48 CHECKS PASS')
