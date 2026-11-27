# -*- coding: utf-8 -*-
"""Hundred-and-seventh audit pass: a section carries the same tables as its counterpart, subsection by subsection.

Round 18 compared chapter-level table shapes and round 19 compared paragraph placement. Neither looked at the
*subsections* of §E.2, where the Chinese held two of the section's five tables one level down in §E.2.1. The
chapter totals matched exactly, which is why nothing fired.

This pass compares table counts per subsection for the sections that carry more than one table, and requires
them to agree. It also pins the stray-parenthesis defect found in the same pass."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

SEP=re.compile(r'(?m)^\|:?[-|: ]+\|$')
def subsections(doc):
    parts=re.split(r'(?m)^(#{3,4})\s+([\dA-Z][^\n]*)$', doc)
    out=[]; i=1
    while i+2<=len(parts):
        out.append((parts[i+1].strip(), len(SEP.findall(parts[i+2])))); i+=3
    return out
SE_, SZ_ = subsections(EN), subsections(ZH)
ck('both copies have the same subsection count', len(SE_)==len(SZ_), '%d vs %d' % (len(SE_),len(SZ_)))
bad=[(a[0][:34],a[1],b[1]) for a,b in zip(SE_,SZ_) if a[1]!=b[1]]
ck('every subsection carries the same number of tables', not bad, str(bad[:4]))

# 具体两处必须已对
def sec(doc,a,b):
    i=doc.find(a); j=doc.find(b,i); return doc[i:j] if i>=0 and j>i else ''
ck('§E.2 has five tables in Chinese', len(SEP.findall(sec(ZH,'### E.2 ','### E.2.1')))==5, '')
ck('§E.2.1 has four tables in Chinese', len(SEP.findall(sec(ZH,'### E.2.1','### E.3')))==4, '')

# 段末孤立右括号
for label, doc in (('EN', EN), ('ZH', ZH)):
    # 只查"句号 + 空格 + 右括号"这种明确的孤立括号；
    # 紧跟句号的 ) 可能是在收一个跨句的括号，属正常。
    stray=re.findall(r'[.\u3002] +\)\s*$', doc, re.M)
    ck('%s has no stray closing parenthesis after a space' % label, not stray, str(stray[:3]))

print('  subsections: %d ｜ table-count mismatches: %d' % (len(SE_), len(bad)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-107 CHECKS PASS')
