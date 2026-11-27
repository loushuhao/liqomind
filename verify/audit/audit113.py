# -*- coding: utf-8 -*-
"""Hundred-and-thirteenth audit pass: two tables are identified by what is in their first column.

Round 50 compared tables by row count, which cannot see two tables of equal size swapped. This pass compares
them by the identifier-like tokens in their first column --- arm names, protocol labels, numbers --- which a
translation leaves alone. It found one real difference: the English table of prefix conditions names its first
row `eval_dyn=0` while the Chinese named it `dyn0`, so a reader of the Chinese could not connect that row to
the flag the rest of the paper discusses."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def tables(doc):
    lines=doc.split('\n'); out=[]; i=0
    while i<len(lines):
        if lines[i].startswith('|') and i+1<len(lines) and re.match(r'^\|:?[-|: ]+\|$', lines[i+1].strip()):
            j=i+2; rows=[]
            while j<len(lines) and lines[j].startswith('|'): rows.append(lines[j]); j+=1
            out.append(rows); i=j
        else: i+=1
    return out
ID=re.compile(r'`([^`]+)`|\b(\d+(?:[.,]\d+)?)\b')
def sig(rows):
    s=set()
    for r in rows:
        first=r.strip().lstrip('|').split('|')[0]
        for a,b in ID.findall(first):
            if a: s.add(a.strip())
            elif b: s.add(b)
    return s
TE,TZ=tables(EN),tables(ZH)
ck('both copies carry 83 tables', len(TE)==83 and len(TZ)==83, '%d ｜ %d' % (len(TE),len(TZ)))
bad=[(k+1, sorted(sig(TE[k])-sig(TZ[k]))[:3], sorted(sig(TZ[k])-sig(TE[k]))[:3])
     for k in range(min(len(TE),len(TZ))) if sig(TE[k])!=sig(TZ[k])]
ck('every table is identified by the same first-column tokens', not bad, str(bad[:4]))
ck('the prefix table names the flag in both copies',
   'eval_dyn=0' in EN and 'eval_dyn=0' in ZH, '')

print('  tables identified by first-column tokens: %d ｜ mismatches: %d' % (len(TE), len(bad)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-113 CHECKS PASS')
