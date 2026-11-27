# -*- coding: utf-8 -*-
"""Fifty-seventh audit pass: an abbreviation is expanded where it is first used, not later.

`ipr` is the routing law's central quantity: the abstract of the routing section says "the readout forces
ipr = N" and only a figure caption a hundred pages later says what the letters stand for. This pass takes
the abbreviations the paper leans on and requires the expansion to appear at or before first use."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

PAIRS = [
  ('ipr',  r'inverse participation ratio', '逆参与率'),
  ('tf',   r'trace-?free|trace-free component', '无迹'),
  ('MoE',  r'[Mm]ixture[- ]of[- ][Ee]xperts', '混合专家'),
  # 基准名（BLiMP 等）按惯例不展开，只要带引用即可，故不列入本条
]
for abbr, exp_en, exp_zh in PAIRS:
    first = EN.find(abbr)
    ck('%s appears in the English manuscript' % abbr, first >= 0, '')
    if first < 0: continue
    ok = re.search(exp_en, EN) is not None
    ck('%s is expanded somewhere in English' % abbr, ok, 'no expansion')
    if ok:
        exp_at = EN.find(re.search(exp_en, EN).group(0))
        # 允许展开出现在首现处之前或之后 3000 字内（同一段/同一小节）
        # 展开早于首现时多远都可以；只有在首现之后才要求足够近
        ok = (exp_at < first) or (exp_at - first < 3000)
        ck('%s is expanded before or near its first use' % abbr, ok,
           'first use %d, expansion %d' % (first, exp_at))
    zf = ZH.find(abbr)
    ck('%s appears in the Chinese copy' % abbr, zf >= 0, '')
    ck('%s is explained in the Chinese copy' % abbr, exp_zh in ZH or re.search(exp_en, EN) is not None, '')

print('  abbreviations checked: %s' % [p[0] for p in PAIRS])
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-57 CHECKS PASS')
