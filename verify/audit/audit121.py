# -*- coding: utf-8 -*-
"""Hundred-and-twenty-first audit pass: a delta column equals the difference of its own row values.

Appendix D.5 prints a table of constrained arms against the unconstrained one, with a `vs constraints off`
column. That column is arithmetic: each entry must be the baseline row minus its own row, at the precision
printed. A table like this is where an edit to one cell leaves the delta behind, and nothing numeric would
notice because both numbers still exist somewhere.

This pass recomputes every delta in that table from the two endpoints on the same line."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def d5(doc):
    i=doc.find('### D.5'); j=doc.find('### D.6', i)
    return doc[i:j] if i>0 and j>i else ''
SE, SZ = d5(EN), d5(ZH)
ck('Appendix D.5 is present in English', len(SE)>1000, '%d chars' % len(SE))
ck('Appendix D.5 is present in Chinese', len(SZ)>400, '%d chars' % len(SZ))

def rows(seg):
    out={}
    for l in seg.split('\n'):
        if not l.startswith('|'): continue
        cells=[c.strip() for c in l.split('|')[1:-1]]
        if len(cells)<3: continue
        nums=re.findall(r'([\d.]+)\s*/\s*([\d.]+)', cells[1])
        d=re.findall(r'−\s*([\d.]+)\s*/\s*−\s*([\d.]+)', cells[2])
        if nums:
            # 基线行没有 delta 列（写作 ---），用 None 标记
            dv=(float(d[0][0]), float(d[0][1])) if d else None
            out[cells[0]]=(float(nums[0][0]), float(nums[0][1]), dv)
    return out

for label, seg in (('EN',SE), ('ZH',SZ)):
    R=rows(seg)
    base=[v for v in R.values() if v[2] is None]
    ck('%s: exactly one row carries no delta, and it is the baseline' % label, len(base)==1, str(list(R)))
    if not base: continue
    b=base[0]
    others={k:v for k,v in R.items() if v[2] is not None}
    ck('%s: the table has three constrained rows' % label, len(others)==3, '%d' % len(others))
    for k,(a1,a2,dv) in others.items():
        d1,d2=dv
        c1, c2 = b[0]-a1, b[1]-a2
        ck('%s: %s delta matches its own endpoints' % (label, k[:34]),
           abs(c1-d1)<0.0006 and abs(c2-d2)<0.0006,
           'printed −%.3f/−%.3f  computed −%.6f/−%.6f' % (d1,d2,c1,c2))


# ---- 正文引用的 D.5 数值必须在表里 ----
# 只看那条具体主张：三臂相对"关闭约束"的差，必须与 D.5 表的 delta 列逐位相符
i58=EN.find('### 5.8')
j58=EN.find('### F.8', i58)
if j58<0: j58=EN.find('### 5.9', i58)
S58=EN[i58:j58] if i58>0 else ''
tbl=set(re.findall(r'−\s*(0\.2\d\d)', SE))
_sent=[x for x in re.split(r'(?<=\.)\s+', S58) if re.search(r'constrained arms|constraints off', x)]
quoted=set()
for x in _sent:
    quoted |= set(re.findall(r'(0\.2\d\d)', x))
ck('the claim §5.8 makes about the constrained arms uses D.5 table values',
   quoted <= tbl, 'body %s ｜ table %s' % (sorted(quoted), sorted(tbl)))

print('  D.5 rows with a delta column: %d (EN) ｜ %d (ZH)' % (len(rows(SE)), len(rows(SZ))))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-121 CHECKS PASS')
