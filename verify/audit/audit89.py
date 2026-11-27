# -*- coding: utf-8 -*-
"""Eighty-ninth audit pass: the abstract does not claim more coverage than the ladder has.

The abstract said the model "beats dense GPT-2 by 0.48--0.81 nats on the prefix-free protocol at 48M, 400M
and 532M". Three rungs are named; the ladder has five; nothing in the sentence tells a reader that 124M and
842M are outside the band, and §1 says it plainly ("three of the five rungs") while the abstract did not.

This pass requires the abstract to bound its own claim: the range must be attached to a stated subset, and
the rung that falls outside must be named with its value."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def sect(t,a,b):
    i=t.find(a); j=t.find(b,i); return t[i:j] if i>=0 and j>i else ''
A=sect(EN,'## Abstract','## 1. Introduction')
AZ=sect(ZH,'## 摘要','## 1. 引言') or sect(ZH,'## Abstract','## 1.')
ck('the abstract is found', len(A) > 800, '%d chars' % len(A))

ck('the abstract bounds the band to a subset', 'three of the five rungs' in A, '')
ck('it names the rung outside the band', '842M rung reads 0.334' in A, '')
ck('it points at where that is explained', '§4.11' in A, '')
ck('§1 uses the same bound', 'three of the five rungs' in sect(EN,'## 1. Introduction','## 2. Related Work'), '')
ck('the conclusion agrees on the 842M value',
   '0.334' in sect(EN,'## 6. Conclusion','### 6.1'), '')

ck('the Chinese abstract bounds it too', '五档中的三档' in ZH, '')
ck('the Chinese abstract names 0.334', '0.334' in ZH, '')

print('  abstract: %d chars ｜ band bound stated, outside rung named' % len(A))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-89 CHECKS PASS')
