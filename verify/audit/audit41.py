# -*- coding: utf-8 -*-
"""Forty-first audit pass: the Chinese copy carries the same tables as the English manuscript.

English is the paper; Chinese is a copy of it. A table that exists in one and not the other is either a
translator's omission or an untranslated addition, and both are defects. This pass compares the
multiset of table shapes (columns × body rows) rather than the text, because the text is translated but
the structure is not."""
import io, os, re
from collections import Counter
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def shapes(t):
    out=[]; lines=t.split('\n'); i=0
    while i < len(lines):
        if lines[i].startswith('|') and i+1 < len(lines) and re.match(r'^\|[\s:|-]+\|$', lines[i+1].strip()):
            cols=len(lines[i].strip().strip('|').split('|'))
            j=i+2; rows=0; ragged=0
            while j < len(lines) and lines[j].startswith('|'):
                if len(lines[j].strip().strip('|').split('|')) != cols: ragged+=1
                rows+=1; j+=1
            out.append((cols, rows, ragged)); i=j
        else: i+=1
    return out

E, Z = shapes(EN), shapes(ZH)
ck('the English manuscript has tables', len(E) >= 70, '%d' % len(E))
ck('the Chinese copy has tables', len(Z) >= 70, '%d' % len(Z))
ck('the two copies carry the same number of tables', len(E) == len(Z), 'EN %d ｜ ZH %d' % (len(E), len(Z)))

# 每一张表内部的行列数必须自洽（本轮抓到过中文少一列）
e_rag=[i+1 for i,(_,_,r) in enumerate(E) if r]
z_rag=[i+1 for i,(_,_,r) in enumerate(Z) if r]
ck('no English table has a row wider or narrower than its header', not e_rag, str(e_rag[:4]))
ck('no Chinese table has a row wider or narrower than its header', not z_rag, str(z_rag[:4]))

# 形状的多重集必须一致
ce, cz = Counter((c,r) for c,r,_ in E), Counter((c,r) for c,r,_ in Z)
diff={k:(ce[k], cz.get(k,0)) for k in ce if ce[k] != cz.get(k,0)}
ck('the two copies distribute table shapes identically', not diff, str(diff))
print('  tables: EN %d ｜ ZH %d ｜ shapes: %s' %
      (len(E), len(Z), sorted(ce.items())[:4]))

# ---------- 附录：兄弟理论包的副本也必须同构 ----------
GH=os.path.dirname(ROOT)
TE=os.path.join(GH,'lhe','paper','THEORY_FINAL.md')
TZ=os.path.join(GH,'lhe','paper','THEORY_ZH.md')
if os.path.exists(TE) and os.path.exists(TZ):
    E2=shapes(io.open(TE,encoding='utf-8').read())
    Z2=shapes(io.open(TZ,encoding='utf-8').read())
    ck('the theory copies carry the same number of tables', len(E2)==len(Z2),
       'EN %d ｜ ZH %d' % (len(E2), len(Z2)))
    c2e, c2z = Counter((c,r) for c,r,_ in E2), Counter((c,r) for c,r,_ in Z2)
    d2={k:(c2e[k], c2z.get(k,0)) for k in c2e if c2e[k]!=c2z.get(k,0)}
    ck('the theory copies distribute table shapes identically', not d2, str(d2))
    print('  theory tables: EN %d ｜ ZH %d' % (len(E2), len(Z2)))
    # 七张图必须有同一种图注形式；此前两张只有图片 alt 文本，verify_paper 的两条检查因此静默失跑
_E=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
# 图注现在写在图片 alt 文本里（正文不再用粗体），判据跟着改形态而不是要求排版
fig_caps=set(re.findall(r'!\[Fig\. ([0-9A-Z.]+)', _E))
ck('every figure carries a caption',
   {x.rstrip('.') for x in fig_caps} == {'1','2','3','4','5','6','D.1'}, str(sorted(fig_caps)))

print('  checks run: %d' % checks)
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-41 CHECKS PASS')
