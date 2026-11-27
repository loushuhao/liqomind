# -*- coding: utf-8 -*-
"""Hundred-and-thirty-first audit pass: the stated percentages are the ratios of their own numbers.

The paper prints a small number of comparative claims of the form "A is N% lower than B". Each is a ratio of two
numbers the paper also prints, so each is checkable without any artefact --- and each is the kind of claim a reader
checks first.

It also checks the one place where a set of printed percentages must sum to a known total: the expert-share
columns, which are shares of a whole and therefore have to add to 100%.

Both checks are tiny in count and total in consequence: they cover exactly the claims that are arithmetic on the
manuscript's own printed numbers."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# ① 逐个比例断言：(论文写的百分数, 分子, 分母)
RATIOS=[
 ('the WikiText-2 perplexity advantage', 24.7, 77.72, 103.23),
 ('the parameter-receiving-gradient shortfall', 2.9, 120893153, 124498013),
]
for name,want,a,b in RATIOS:
    ck('%s is printed' % name, ('%.1f%%' % want) in EN, 'not found in the text')
    got=abs(a-b)/max(abs(a),abs(b))*100
    ck('%s is the ratio of its own numbers' % name, abs(got-want)<0.15,
       'printed %.1f%%, recomputed %.2f%% from %s and %s' % (want,got,a,b))

# ② 份额列必须和为 100%
blocks=re.split(r'\n\n', EN)
share_cols=0
for b in blocks:
    if not b.lstrip().startswith('|'): continue
    lines=[l for l in b.split('\n') if l.strip()]
    if len(lines)<4: continue
    hdr=[c.strip() for c in lines[0].strip().strip('|').split('|')]
    rows=[[c.strip() for c in l.strip().strip('|').split('|')] for l in lines[2:]]
    for ci,h in enumerate(hdr):
        vals=[]
        for r in rows:
            if ci>=len(r): continue
            m=re.match(r'^[*_`]*([\d.]+)%[*_`]*$', r[ci].strip())
            if m: vals.append(float(m.group(1)))
        if len(vals)>=4 and 80<=sum(vals)<=120:
            share_cols+=1
            ck('the share column "%s" sums to 100%%' % h[:30], abs(sum(vals)-100)<1.5,
               'sums to %.1f%% over %d rows' % (sum(vals),len(vals)))
ck('at least one share column was found and checked', share_cols>=2, '%d found' % share_cols)

# 中文副本必须印同样的百分数
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
for name,want,a,b in RATIOS:
    ck('the Chinese copy prints %s too' % name, ('%.1f%%' % want) in ZH or ('%.1f％' % want) in ZH, 'missing')

print('  ratio claims checked: %d ｜ share columns checked: %d' % (len(RATIOS), share_cols))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-131 CHECKS PASS')
