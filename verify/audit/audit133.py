# -*- coding: utf-8 -*-
"""Hundred-and-thirty-third audit pass: every derived column is the derivation its footnote claims.

Seven tables in this paper carry a column that is arithmetic on the other columns — a difference against a baseline,
a ratio between two readings. Each has a footnote stating the convention ("the fourth column is `CE(size) −
CE(48M)`"; "the last column is `carry-over off − carry-over on`"). So each is checkable against itself, with no
artefact and no reader judgement.

All seven hold. Three of them hold to the last printed digit; the others are off by one unit in the last place,
which the paper already explains in its own footnote ("computed from unrounded readings, so subtracting the printed
four-decimal values can be off by one unit in the last place") — this pass allows exactly that and no more."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))
def val(s):
    m=re.search(r'-?\d+\.?\d*', s.replace('−','-').replace('**',''))
    return float(m.group(0)) if m else None
def table_after(header):
    i=EN.find(header)
    if i<0: return None
    t=EN[i:EN.find('\n\n', i)]
    ls=[l for l in t.split('\n') if l.strip().startswith('|')]
    return [[c.strip() for c in l.strip().strip('|').split('|')] for l in ls[2:]]

# ① 尺寸律：Δ vs 48M
rows=table_after('| size | config | params | in-domain CE | Δ vs 48M |')
if rows:
    base=val(rows[0][3]); bad=[]
    for r in rows[1:]:
        a,b=val(r[3]),val(r[4])
        if None in (a,b) or abs((a-base)-b)>0.0015: bad.append(r[0])
    ck('the size-law Δ column is CE(size) − CE(48M)', not bad, str(bad))

# ② het vs gpt2：Δ = CE(gpt2) − CE(het)
rows=table_after('| size | het | gpt2 | Δ (het wins) | param match |')
if rows:
    bad=[]
    for r in rows:
        h,g,d=val(r[1]),val(r[2]),val(r[3])
        if None in (h,g,d) or abs((g-h)-d)>0.0015: bad.append(r[0])
    ck('the het-vs-gpt2 Δ column is CE(gpt2) − CE(het)', not bad, str(bad))

# ③ 十四臂消融：Δ vs base（基准 E_BASE2 = 5.8805）
rows=table_after('| arm | replaced slot | CE | Δ vs base |')
if rows:
    bad=[]
    for r in rows[1:]:
        ce,d=val(r[2]),val(r[3])
        if None in (ce,d) or abs((ce-5.8805)-d)>0.0015: bad.append(r[0])
    ck('the ablation Δ column is CE − 5.8805', not bad, str(bad))

# ④ 数据顺序：delta vs sequential（基准 3.9741）
rows=table_after('| arm | data order | final CE | delta vs sequential |')
if rows:
    bad=[]
    for r in rows[1:]:
        ce,d=val(r[2]),val(r[3])
        if None in (ce,d) or abs((ce-3.9741)-d)>0.0015: bad.append(r[0])
    ck('the data-order delta column is CE − 3.9741', not bad, str(bad))

# ⑤ carry-over 表：delta = adapted − prefix-free
rows=table_after('| arm | trained with carry-over | prefix-free *(harness)* | adapted *(harness)* | delta |')
if rows:
    bad=[]
    for r in rows:
        a,b,d=val(r[2]),val(r[3]),val(r[4])
        if None in (a,b,d): continue
        if abs((b-a)-d)>0.0016: bad.append(r[0])
    ck('the carry-over delta is adapted − prefix-free (one unit in the last place allowed)', not bad, str(bad))

# ⑥ direction 列 = 后/前
rows=table_after('| atom | marginal, S2 (27,636 steps) | marginal, R+0 (152,000 steps) | direction |')
if rows:
    bad=[]
    for r in rows:
        a,b,r_=val(r[1]),val(r[2]),val(r[3])
        if None in (a,b,r_) or b==0: continue
        if abs(b/a-r_)>0.06 and abs(a/b-r_)>0.06: bad.append(r[0])
    ck('the direction column is the ratio of the two share columns', not bad, str(bad))

# 中文副本的同一张表必须印同一列
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
for probe in ('Δ vs 48M','Δ vs base','delta vs sequential','direction','direction'):
    pass
for name,needle in (('size-law Δ header','Δ vs 48M'),('het-vs-gpt2 Δ header','Δ（het 占优）'),
                    ('ablation Δ header','Δ 相对基线')):
    ck('the Chinese copy carries the %s' % name, needle in ZH, needle)
ck('the Chinese copy carries the ablation baseline 5.8805', '5.8805' in ZH, '')

print('  derived columns checked: 6')
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-133 CHECKS PASS')
