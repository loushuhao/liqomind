# -*- coding: utf-8 -*-
"""Eighty-sixth audit pass: one quantity, one precision.

The `S2` terminal cross-entropy appears six times in each manuscript: four times as `3.688281` and twice, in
Appendix D.5, as `3.6882812`. Both are honest roundings of the shipped `3.6882812361717225` --- neither is
invented --- but a reader who meets the seven-digit form has no way to know it is the same number as the
six-digit one, and the paper offers no precision convention that would explain the difference.

The other seven-digit values in the paper are labelled "unrounded" or quote a log line verbatim; those are
exempt by design. This pass requires every repeated measurement to be printed at one precision, and records
the two kinds of exemption that remain."""
import io,os,re,collections
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

NUM=re.compile(r'(?<![\d.])(\d+\.\d{4,})(?![\d])')
def by_prefix(doc):
    """同一个数的不同精度写法（前 6 位相同即视为同一个量）"""
    out=collections.defaultdict(set)
    for m in NUM.findall(doc): out[m[:8]].add(len(m.split('.')[1]))
    return {k:v for k,v in out.items() if len(v)>1}

# 允许：被明确标为未取整的，或逐字引用日志行的
EXEMPT_LABELS=('Unrounded','unrounded','未取整')
for label,doc in (('EN',EN),('ZH',ZH)):
    multi=by_prefix(doc)
    bad=[]
    for head,lens in multi.items():
        # 找到每一种写法的位置，若其邻域出现豁免标注则跳过
        keep=False
        for m in re.finditer(re.escape(head)[:-2] if False else r'(?<![\d.])'+re.escape(head)+r'\d*(?![\d])', doc):
            win=doc[max(0,m.start()-260):m.start()+260]
            if any(x in win for x in EXEMPT_LABELS) or 'log' in win.lower() and '`' in win:
                keep=True; break
        if not keep: bad.append((head,sorted(lens)))
    ck('%s prints each repeated quantity at one precision' % label, not bad, str(bad[:5]))

# 具体钉住这一处
ck('the terminal CE is printed at six decimals only',
   '3.6882812' not in EN and '3.6882812' not in ZH, 'still seven-digit somewhere')
ck('the six-decimal form survives', '3.688281' in EN and '3.688281' in ZH, '')

print('  repeated-at-two-precisions quantities: %d (EN) ｜ %d (ZH)'
      % (len(by_prefix(EN)), len(by_prefix(ZH))))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-86 CHECKS PASS')
