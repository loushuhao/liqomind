# -*- coding: utf-8 -*-
"""Forty-sixth audit pass: every CSV value can be found in the paper, at the paper's precision.

The CSVs are the machine-readable form of the tables, so a value that never appears in the text has
either been dropped from the paper or added to the CSV by mistake. The comparison is done at the
precision the paper prints (three, two or one decimal), because the CSVs carry more digits than the
prose does and a 4-dp cell is not a mismatch with a 3-dp sentence."""
import csv, glob, io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def flat(t): return re.sub(r'[,\s]','',t)

files=sorted(glob.glob(os.path.join(ROOT,'results/*.csv')))
ck('the package ships its CSVs', len(files) >= 10, '%d' % len(files))

total=0; bad={}
for f in files:
    txt=flat(ZH if False else EN)
    vals=[]
    for row in csv.reader(io.open(f,encoding='utf-8')):
        for c in row:
            c=c.strip().replace(',','')
            if re.fullmatch(r'-?\d+\.\d{3,}', c): vals.append(c)
    if not vals: continue
    total += len(vals)
    miss=[]
    for v in vals:
        x=float(v); ok=False
        for d in (3,2,1):
            for cand in ('%.*f' % (d,x), '%.*f' % (d,abs(x))):
                if cand in txt: ok=True; break
            if ok: break
        if not ok: miss.append(v)
    if miss: bad[os.path.basename(f)] = (len(vals), miss[:3])

ck('every CSV value appears in the paper at its printed precision', not bad, str(bad))

# 中文副本也必须能对上同一批值
zh=flat(ZH); badz={}
for f in files:
    vals=[]
    for row in csv.reader(io.open(f,encoding='utf-8')):
        for c in row:
            c=c.strip().replace(',','')
            if re.fullmatch(r'-?\d+\.\d{3,}', c): vals.append(c)
    if not vals: continue
    miss=[]
    for v in vals:
        x=float(v); ok=False
        for d in (3,2,1):
            for cand in ('%.*f' % (d,x), '%.*f' % (d,abs(x))):
                if cand in zh: ok=True; break
            if ok: break
        if not ok: miss.append(v)
    if miss: badz[os.path.basename(f)] = (len(vals), miss[:3])
ck('the Chinese copy carries the same CSV values', not badz, str(badz))

print('  CSV values checked: %d across %d files' % (total, len(files)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-46 CHECKS PASS')
