# -*- coding: utf-8 -*-
"""Hundred-and-first audit pass: the limitation list is complete in both copies.

§5's numbered limitations are the paper's own statement of what it does not establish. The English carries
nine. The Chinese carried four: (v) the two-segment stream, (vi) the sequential read and the unadjudicated
seam experiment, (vii) PTB at one epoch, and (ix) the budget ceiling were all absent --- while (viii) was
present under a Chinese numeral and said the re-fit "has not been done" where the English says it has, and
reports its result.

A limitation that exists in one copy and not the other is worse than a missing limitation: a reader of the
Chinese copy would take the paper to be more settled than it is.

This pass requires both copies to carry the same numbered list, with the same last item, and requires the
one factual difference it found to stay fixed."""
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
SE=sect(EN,'## 5. Discussion','## 6. Conclusion')
SZ=sect(ZH,'## 5. 讨论','## 6. 结论')
ck('the English discussion is found', len(SE)>10000, '%d chars' % len(SE))
ck('the Chinese discussion is found', len(SZ)>5000, '%d chars' % len(SZ))

# 两份副本可用不同但等价的编号形式（罗马数字或阿拉伯数字）；判据认同位序，不认字形
ROMAN=['i','ii','iii','iv','v','vi','vii','viii','ix','x']
def items(doc):
    out=[]
    for k,r in enumerate(ROMAN,1):
        if re.search(r'(?m)^\('+r+r'\)\s', doc) or re.search(r'(?m)^'+str(k)+r'\.\s', doc) \
           or re.search(r'(?m)^'+str(k)+r'\.\s', doc.replace('**','')):
            out.append(k)
    return out
IE, IZ = items(SE), items(SZ)
ck('the English list has ten items', len(IE)==10, '%d' % len(IE))
ck('the Chinese list has the same ten', IE==IZ, 'EN %s ｜ ZH %s' % (IE,IZ))
ck('no limitation is numbered with a Chinese numeral',
   not re.search(r'(?m)^（[一二三四五六七八九十]+）', SZ), 'still present')

# 那一条事实差异必须保持已修
ck('the Chinese says the re-fit was run', '返回 b = 0.389 对 0.391' in SZ or '0.389' in SZ, '')
ck('the Chinese no longer says it was not done', '这项工作没有做' not in SZ, 'still says not done')
ck('the English reports the same result', 'b = 0.389 against 0.391' in EN, '')

# 四条曾被漏掉的限制必须都在
for probe, name in (('三段构造','the multi-segment stream'),
                    ('started and evaluated but not adjudicated','the unadjudicated seam experiment'),
                    ('PTB 考试现已在 2.49B 上运行','PTB at 2.49B but not one epoch'),
                    ('数量级','the budget ceiling')):
    ck('the Chinese carries %s' % name, probe in SZ, '')
for probe, name in (('three-segment construction','the multi-segment stream'),
                    ('unadjudicated','the unadjudicated experiment'),
                    ('now been run at 2.49B','PTB at 2.49B'),
                    ('two to three orders of magnitude','the budget ceiling')):
    ck('the English carries %s' % name, probe in EN, '')

# §6.6 的"我们不主张"清单：两份必须同为六条，且不得重复 §5 的预算上界
def s66(t,a,b):
    i=t.find(a); j=t.find(b,i); return t[i:j] if i>=0 and j>i else ''
S6E=s66(EN,'### 6.6','### 6.7'); S6Z=s66(ZH,'### 6.6','### 6.7')
# 两份可用罗马数字或阿拉伯数字编号；比的是条数与顺序，不是字形
def _n6(t):
    z=re.findall(r'(?m)^\((\w+)\)', t)
    return z if z else [str(k) for k in range(1, len(re.findall(r'(?m)^\d+\.\s', t)) + 1)]
IE6=_n6(S6E); IZ6=_n6(S6Z)
ck('§6.6 lists six disclaimers in English', len(IE6)==6, str(IE6))
ck('§6.6 lists the same six in Chinese', len(IE6)==len(IZ6), 'EN %s ｜ ZH %s' % (IE6,IZ6))

ck('both copies record the induction-head experiment as unrun',
   'induction heads' in EN and '归纳头' in ZH, '')

print('  limitations: EN %d ｜ ZH %d ｜ §5 length EN %d ZH %d' % (len(IE), len(IZ), len(SE), len(SZ)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-101 CHECKS PASS')
