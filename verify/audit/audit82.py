# -*- coding: utf-8 -*-
"""Eighty-second audit pass: the availability section is as long in both copies.

The Chinese "数据与代码可用性" was 151 characters against the English section's 3,253. It said the material
was archived and mentioned a Zenodo deposit that the English never mentions; it gave no gate count, no
checkpoint inventory, no `MD5SUMS`, no corpus md5, and no statement of what is deliberately withheld.

An availability section is the part of a paper a reader acts on. A short one is not a summary --- it is a
different claim about what was released. This pass compares the two by the concrete facts each must carry,
not by word count."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
E=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
Z=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def sect(doc, a, b):
    i=doc.find(a); j=doc.find(b, i)
    return doc[i:j] if i>=0 and j>i else ''

SE=sect(E,'## Data and code availability','## References')
SZ=sect(Z,'## 数据与代码可用性','## 参考文献')
ck('the English availability section is found', len(SE) > 2000, '%d chars' % len(SE))
ck('the Chinese one is found', len(SZ) > 800, '%d chars' % len(SZ))
ck('the two are within a factor of three in length',
   max(len(SE),len(SZ)) / max(1,min(len(SE),len(SZ))) < 3.0, 'EN %d ｜ ZH %d' % (len(SE),len(SZ)))

# 两份都必须携带的具体事实
FACTS=['MD5SUMS','supernova','accept.sh','SOURCE.md','37725bba','4b91a25d']
for f in FACTS:
    ck('both copies name %r in the availability section' % f, f in SE and f in SZ,
       'EN=%s ZH=%s' % (f in SE, f in SZ))

# 必须说明"刻意不公开什么"与"从未公开什么"
# 第 4 轮把「刻意扣留两项」改成「一项都没有」，并写明内部根路径已消毒。
# 判据改为要求"交代扣留状态 + 内部信息如何处理"，不钉旧措辞。
ck('English states the withholding status and how internal detail is handled',
   ('Nothing is withheld' in SE or 'deliberately withheld' in SE) and '<DATA_ROOT>' in SE, '')
ck('Chinese states it too',
   ('没有任何东西被扣留' in SZ or '刻意不公开' in SZ) and '<DATA_ROOT>' in SZ, '')
ck('English says nothing private ever shipped', 'never public' in SE or 'No hostname' in SE, '')
ck('Chinese says it too', '从未公开过的东西' in SZ, '')

# 不得出现只有一份才有的存放处说法
ck('the Zenodo claim is not left standing alone in one copy',
   ('Zenodo' in SZ) == ('Zenodo' in SE), 'EN=%s ZH=%s' % ('Zenodo' in SE, 'Zenodo' in SZ))

print('  availability: EN %d chars ｜ ZH %d chars' % (len(SE),len(SZ)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d_ in fails[:20]: print('    ✗ %-58s %s' % (n_,d_))
else:
    print('  ALL AUDIT-82 CHECKS PASS')
