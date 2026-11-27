# -*- coding: utf-8 -*-
"""Ninety-eighth audit pass: the section numbers run in order, and every section has a title.

Two defects of the same shape sat in §4 for the whole project. A subsection numbered **4.2.5** appeared between
**4.3.2** and **4.3.3** --- its content follows the iso-pool argument, so the *number* was wrong, not the
placement --- and a **`### 4.5`** heading carried no title at all, so the reader met an untitled section in
the middle of the experiments chapter.

Neither breaks a number, which is why eighteen audit passes over §4 did not see them. This pass reads the
heading sequence itself."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def seq(doc):
    out=[]
    for m in re.finditer(r'(?m)^#{3,4}\s+(\d+(?:\.\d+)*)\.?\s*(.*)$', doc):
        out.append((m.group(1), m.group(2).strip()))
    return out

for label,doc in (('EN',EN),('ZH',ZH)):
    s=seq(doc)
    ck('%s section headings are found' % label, len(s) > 50, '%d' % len(s))
    # 每个标题必须有题名
    untitled=[n for n,t in s if not t]
    ck('%s has no untitled section' % label, not untitled, str(untitled[:6]))
    # 同级编号必须单调
    bad=[]
    for a,b in zip(s, s[1:]):
        na, nb = a[0], b[0]
        if na.count('.')==nb.count('.')==1:      # 二级之间
            if [int(x) for x in nb.split('.')] < [int(x) for x in na.split('.')]:
                bad.append((na,nb))
        elif na.count('.')==nb.count('.')==2:    # 三级之间
            pa=[int(x) for x in na.split('.')]; pb=[int(x) for x in nb.split('.')]
            if pb[0:2]==pa[0:2] and pb[2]<pa[2]: bad.append((na,nb))
    ck('%s section numbers never go backwards within a parent' % label, not bad, str(bad[:5]))

# 具体的两处必须已修
ck('§4.2.5 is gone', '### 4.2.5' not in EN and '### 4.2.5' not in ZH, '')
ck('the sparse-MoE control is now 4.3.3', '### 4.3.3' in EN and '### 4.3.3' in ZH, '')
ck('§4.5 has a title', not re.search(r'(?m)^### 4\.5\s*$', EN), '')
ck('the Chinese §4.5 has one too', not re.search(r'(?m)^### 4\.5\s*$', ZH), '')

print('  sections: EN %d ｜ ZH %d' % (len(seq(EN)), len(seq(ZH))))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-98 CHECKS PASS')
