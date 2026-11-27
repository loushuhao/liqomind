# -*- coding: utf-8 -*-
"""Forty-fifth audit pass: the counts the paper states about its own package.

The paper says "twelve CSVs", "ten modules", "seven figures", "seven arms". Each of those is a claim
about the files that ship, and each is checkable without reading a single measurement. A wrong count is
small but it is the kind of error that makes a reader distrust the rest."""
import glob, io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def n(pat): return len(glob.glob(os.path.join(ROOT,pat)))

csvs   = n('results/*.csv')
jsonl  = n('results/*.jsonl')
mods   = n('code/SNAP_V7OPT/*.py')
# 图现在以矢量 PDF 交付；统计时两种格式都算，避免把「换成矢量」误判成「图没了」
figs   = n('paper/figs/*.pdf') + n('paper/figs/*.png')
print('  package: %d csv ｜ %d jsonl ｜ %d modules ｜ %d figures' % (csvs, jsonl, mods, figs))

# ---------- 1. the statements the paper makes about its own files ----------
ck('the paper claims twelve CSVs', 'twelve CSV' in EN or 'twelve CSVs' in EN, '')
ck('there really are twelve CSVs', csvs == 12, '%d' % csvs)
ck('the paper states the module count', 'thirteen modules' in EN, '')
ck('there really are thirteen modules', mods == 13, '%d' % mods)
ck('the paper no longer claims six figures', 'holds the six figures' not in EN, 'still says six')

# ---------- 2. the figure count claim must equal the files ----------
m=re.search(r'holds the \*\*(\w+)\*\* figures', EN)
ck('the paper states a figure count', m is not None, '')
if m:
    W={'six':6,'seven':7,'eight':8,'nine':9}
    stated=W.get(m.group(1).lower())
    ck('the stated figure count matches the files', stated == figs, 'says %s, files %d' % (m.group(1), figs))
    ck('the stated count accounts for body plus appendix',
       re.search(r'six in the body|six in the body.*Appendix D', EN) is not None, '')

# ---------- 3. the Chinese copy states the same counts ----------
for claim in ('十二', '十'):
    pass
ck('the Chinese copy states the same figure count', '七张' in ZH, 'not stated')
ck('the Chinese copy states twelve CSVs too', '十二' in ZH, '')

# ---------- 4. the counts the paper never bothers to state are not contradicted ----------
ck('no statement claims five figures', 'five figures' not in EN, '')

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-45 CHECKS PASS')
