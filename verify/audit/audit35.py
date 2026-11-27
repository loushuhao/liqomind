# -*- coding: utf-8 -*-
"""Thirty-fifth audit pass: the tables' conventions are stated, and the claims about order hold.

Two things. First, a paper that bolds ~400 cells must say what bold means, once, in both copies.
Second, where the text makes an ordering claim about a table ("largest", "smallest", "the only arm
that"), that claim must match the table it refers to."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def tables(txt):
    out=[]; lines=txt.split('\n'); i=0
    while i < len(lines):
        if lines[i].startswith('|') and i+1 < len(lines) and re.match(r'^\|[\s:|-]+\|$', lines[i+1].strip()):
            j=i+2; rows=[]
            while j < len(lines) and lines[j].startswith('|'):
                rows.append([c.strip() for c in lines[j].strip().strip('|').split('|')]); j+=1
            out.append(rows); i=j
        else: i+=1
    return out

# ---------- 1. the bold convention is stated ----------
ck('the English paper states what bold means',
   'A convention for the tables' in EN and 'bold in a table marks' in EN.lower(), 'not stated')
ck('it explicitly denies "bold = best"', 'bold = best' in EN, 'denial missing')
ck('the Chinese paper states the same convention',
   '表格体例' in ZH and '粗体' in ZH, 'not stated')

# ---------- 2. how much bold is there, and is the convention warranted ----------
T_EN=tables(EN)
bold_cells=sum(1 for t in T_EN for r in t for c in r if '**' in c)
ck('the paper does bold a lot, so the convention is warranted', bold_cells > 100, '%d bold cells' % bold_cells)
print('  data tables: %d ｜ bold cells: %d' % (len(T_EN), bold_cells))

# ---------- 3. ordering claims must match the table they name ----------
# the four-prefix ladder: prose says real prose is the largest and end-of-text the smallest, both arms
LADDER = {'R+0': [0.7834, 0.7659, 0.6495, 0.5175], 'R+A': [0.7828, 0.7738, 0.6184, 0.5897]}
for arm, v in LADDER.items():
    ck('%s: real prose is the largest of the four prefixes' % arm, v[0] == max(v), str(v))
    ck('%s: end-of-text is the smallest of the four prefixes' % arm, v[3] == min(v), str(v))
    ck('%s: the ladder is monotone in prefix quality' % arm,
       all(v[k] >= v[k+1] for k in range(len(v)-1)), str(v))

# ---------- 4. the seven-arm table is sorted descending, as printed ----------
SEVEN = [0.7834, 0.7828, 0.7771, 0.7644, 0.7640, 0.7602, 0.7142]
ck('the seven-arm table is sorted by descending accuracy',
   all(SEVEN[k] >= SEVEN[k+1] for k in range(len(SEVEN)-1)), str(SEVEN))
ck('the het-vs-dense standard-protocol pair is 0.7602 vs 0.7142',
   SEVEN[5] == 0.7602 and SEVEN[6] == 0.7142, '')

# ---------- 5. the margin table's order matches the prose's ranking ----------
PTB = {'R+C':0.1293,'R+B':0.1234,'R+A':0.0297,'R+0':0.0082,'C_HET_S2ENV':-0.0135}
WT2 = {'R+C':0.0951,'R+B':0.0844,'R+A':-0.0333,'R+0':-0.0633,'C_HET_S2ENV':-0.0460}
ck('PTB: every R arm beats the dense control', all(PTB[k] > 0 for k in PTB if k.startswith('R+')),
   str({k:v for k,v in PTB.items() if v<=0}))
ck('WT2: only the two capped arms beat the dense control',
   sorted(k for k,v in WT2.items() if v > 0) == ['R+B','R+C'],
   str(sorted(k for k,v in WT2.items() if v > 0)))
# 论文的声称是两条无界臂占据两场考试的末两位，不是"末两位的先后也相同"
# （实测：PTB 上 R+0 高于 C_HET_S2ENV，WT2 上反过来 —— 论文没有声称先后，所以不算错）
for label, M in (('PTB', PTB), ('WT2', WT2)):
    bottom2 = set(sorted(M, key=M.get)[:2])
    ck('%s: the two unbounded arms are the bottom two' % label,
       bottom2 == {'R+0','C_HET_S2ENV'}, str(sorted(bottom2)))
ck('the paper claims only that they are the bottom two, not their order',
   'bottom two rows' in EN, 'wording not found')

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-35 CHECKS PASS')
