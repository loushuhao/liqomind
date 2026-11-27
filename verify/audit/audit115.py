# -*- coding: utf-8 -*-
"""Hundred-and-fifteenth audit pass: the observations section is observations, in both copies.

§5.9 lists six regularities that no loss term asked for. A section like that is easy to write and easy to
corrupt: one confident sentence ("this happens because the window is 512") turns an observation into an
unproved claim, and one omitted item makes the list look exhaustive when it was chosen.

This pass holds the section to its own contract. Every item must carry a measured number, a place it was
recorded, and a test that would settle it; both copies must carry the same six; and both must say in terms that
the cause is unknown and that no attention tensor was archived, which is the boundary of the list."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
TE=io.open(os.path.join(ROOT,'../lhe/paper/THEORY_FINAL.md'),encoding='utf-8').read()
TZ=io.open(os.path.join(ROOT,'../lhe/paper/THEORY_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def sec(doc, start, stop):
    i=doc.find(start); j=doc.find(stop, i)
    return doc[i:j] if i>=0 and j>i else ''
SE=sec(EN,'### F.9','\x00') or sec(EN,'### 5.999','## 6. Conclusion')
if not SE:
    i=EN.find('### F.9'); j=EN.find('### F.10', i)
    SE=EN[i:j if j>i else len(EN)] if i>=0 else ''
SZ=sec(ZH,'### F.9','\x00')
if not SZ:
    _i=ZH.find('### F.9'); _j=ZH.find('### F.10', _i)
    SZ=ZH[_i:_j if _j>_i else len(ZH)] if _i>=0 else ''
ck('the observations section exists in English', len(SE)>2000, '%d chars' % len(SE))
ck('the observations section exists in Chinese', len(SZ)>800, '%d chars' % len(SZ))

IE=[x for x in re.findall(r'\(([ivx]+)\)', SE.replace('**',''))]; IZ=[x for x in re.findall(r'（([ivx]+)）', SZ.replace('**',''))]
ck('English lists six items', len(IE)==6, str(IE))
ck('Chinese lists the same six', len(IZ)==6, str(IZ))

# 每条必须带数值、出处、检验方式
NUM=re.compile(r'\d+\.\d+')
parts=re.split(r'(?m)^\*\*\(', SE)[1:]
ck('the section parsed into six items', len(parts)==6, '%d' % len(parts))
for k,p in enumerate(parts, 1):
    ck('item %d carries a measured number' % k, bool(NUM.search(p)), '')
    ck('item %d names where it was recorded' % k, '§' in p or 'Fig.' in p, '')
    ck('item %d names a test' % k, 'What would test it' in p, '')

# 边界必须写明
ck('the section says the cause is unknown', 'we do not know why' in SE, '')
ck('the Chinese says it too', '我们不知道为什么' in SZ, '')
ck('the section states that no attention tensor was archived',
   'no attention tensor' in SE or 'archived no attention tensor' in SE, '')
ck('the Chinese states it too', '没有归档任何注意力张量' in SZ, '')

# 姊妹篇必须指过来
# 六项观察已搬到姊妹篇附录 F.9；理论篇的指针要跟着走
ck('the theory paper points at where the six observations live now',
   'Appendix F.9 of the companion' in TE, '')
ck('the Chinese theory copy points at it too', '姊妹篇的附录 F.9' in TZ, '')
ck('the theory paper denies that its theorems imply them',
   'are not a claim that they follow from it' in TE or 'not a claim' in TE, '')

# 不得出现"设计导致"这类因果断言
BAD=('because the window', 'because the design', 'because of the design', 'as a consequence of the design')
ck('the section makes no design-causal claim', not any(b in SE for b in BAD), '')

print('  items: EN %d ｜ ZH %d ｜ section EN %d chars ZH %d chars' % (len(IE), len(IZ), len(SE), len(SZ)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-115 CHECKS PASS')
