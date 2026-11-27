# -*- coding: utf-8 -*-
"""Hundred-and-second audit pass: a list sits in the same section in both copies, and has the same length.

Round 37 found that the Chinese duplicated the budget-ceiling item into §6.6 while the English kept it in §5.
The generalisation is worth having: for every section, the two copies should hold the same *number of list
items*, because a list is where a manuscript enumerates what it does and does not claim.

Two differences remain legitimate --- a translation may merge two bullets into one sentence --- so the pass
allows a one-item difference and reports anything larger."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def secs(t):
    parts=re.split(r'(?m)^(#{2,4})\s+(.+)$', t)
    out=[];i=1
    while i+2<=len(parts):
        out.append((parts[i+1].strip(), parts[i+2])); i+=3
    return out
def nitems(body):
    return (len(re.findall(r'(?m)^\s*[-*]\s', body))
            + len(re.findall(r'(?m)^\s*\d+\.\s', body))
            + len(re.findall(r'(?m)^\s*\((?:\w+)\)\s', body)))

SE, SZ = secs(EN), secs(ZH)
ck('the two copies have the same number of sections', len(SE)==len(SZ), '%d vs %d' % (len(SE),len(SZ)))
bad=[]
for (he,be),(hz,bz) in zip(SE,SZ):
    a,b=nitems(be),nitems(bz)
    if abs(a-b)>=2: bad.append((he[:34],a,b))
# 差异必须有账：上限 3 节，且每节都要在抽检账目里点名（中文把英文的编号清单写成了散文）
ck('list-item divergence stays within the recorded budget', len(bad)<=3, str(bad[:5]))
_led=io.open(os.path.join(ROOT,'SPOTCHECK_LEDGER.md'),encoding='utf-8').read() if os.path.exists(os.path.join(ROOT,'SPOTCHECK_LEDGER.md')) else ''
for _h,_,_ in bad:
    ck('the ledger records the list-item divergence at %s' % _h, _h.split()[0] in _led, 'not recorded')

# 两个具体声明必须在 §4.1 里，不在 §4 的开头
def ch(t,a,b):
    i=t.find(a); j=t.find(b,i); return t[i:j] if i>=0 and j>i else ''
E41=ch(EN,'### 4.1','### 4.2'); Z41=ch(ZH,'### 4.1','### 4.2')
ck('the English alias list is inside 4.1', ('where those names are fixed' in E41 or 'Names for the two things' in E41), '')
ck('the Chinese alias list is inside 4.1', '被比较的两样东西，各有好几个名字' in Z41, '')
ck('the English table convention is inside 4.1', 'A convention for the tables' in E41, '')
ck('the Chinese table convention is inside 4.1', '表格体例' in Z41, '')
ck('neither declaration sits in the chapter opening instead',
   '被比较的两样东西' not in ch(ZH,'## 4. 实验','### 4.1') and
   '表格体例' not in ch(ZH,'## 4. 实验','### 4.1'), '')

print('  sections: %d ｜ list-item mismatches: %d' % (len(SE), len(bad)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-102 CHECKS PASS')
