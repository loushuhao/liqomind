# -*- coding: utf-8 -*-
"""Hundred-and-ninth audit pass: no block of prose appears twice in one manuscript.

§3.6's last 5,711 characters appeared a second time between §3.7 and Chapter 4 --- 14,207 characters apart,
verbatim, with no marker. The paragraph-count comparison in round 18 had shown the asymmetry (§3.6 held 42
paragraphs against the Chinese copy's 30) and it was read as prose divergence rather than investigated.

Nothing numeric was wrong: the duplicated block was internally consistent with itself. Only a comparison of
the manuscript *against itself* finds this, which is what this pass does."""
import io,os,re,collections
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

for label, path in (('EN','paper/MAIN_PAPER_FINAL.md'),('ZH','paper/MAIN_PAPER_ZH.md')):
    doc=io.open(os.path.join(ROOT,path),encoding='utf-8').read()
    paras=[p.strip() for p in doc.split('\n\n') if len(p.split())>=35 and not p.strip().startswith(('|','```','!['))]
    norm=[set(re.findall(r'[\w\u4e00-\u9fff]{2,}', p.lower())) for p in paras]
    buckets=collections.defaultdict(list)
    for i,w in enumerate(norm):
        if w: buckets[tuple(sorted(w))[:5]].append(i)
    dups=[]
    for key,idx in buckets.items():
        if len(idx)<2: continue
        for a in range(len(idx)):
            for b in range(a+1,len(idx)):
                i,j=idx[a],idx[b]; A,B=norm[i],norm[j]
                if not A or not B: continue
                if len(A&B)/len(A|B) > 0.85:
                    dups.append(paras[i][:50])
    ck('%s has no paragraph repeated at above 0.85 similarity' % label, not dups, str(dups[:3]))

# 具体那一处必须只有一份
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ck('the §3.6 passage appears exactly once',
   EN.count('*What this mechanism actually does in the reported runs*')==1,
   '%d occurrences' % EN.count('*What this mechanism actually does in the reported runs*'))
# §3.7 已移入附录 F.2，其正文位置由附录标题接续；这里只要求"§3.6 之后正文没有断点"
ck('the §3.6 passage is followed by material, not by a dangling section',
   EN.find('### 3.6 ') < EN.find('### F.1') < len(EN), '')

# ---- 追加：同一份文稿里不得有重复的粗体小标题 ----
import collections as _c
for label, path in (('EN','paper/MAIN_PAPER_FINAL.md'),('ZH','paper/MAIN_PAPER_ZH.md')):
    doc=io.open(os.path.join(ROOT,path),encoding='utf-8').read()
    # 只把"以句号收尾、独占行首"的粗体当作小标题；`**0.0488**` 这类正文加粗不算
    hs=[m.group(1).strip() for m in re.finditer(r'(?m)^\*\*([^*\n]{6,88}[\.\u3002])\*\*', doc)]
    dup=[k for k,v in _c.Counter(hs).items() if v>1]
    ck('%s has no duplicated bold heading' % label, not dup, str([x[:40] for x in dup[:4]]))

print('  paragraphs compared per copy ｜ duplication threshold 0.85')
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-109 CHECKS PASS')

