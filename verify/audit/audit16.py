# -*- coding: utf-8 -*-
"""Sixteenth audit pass: the companion theory package gets the same three checks the empirical one
gets —— numbers that reproduce, references that resolve, and a Chinese copy that does not drift."""
import io, json, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
THE=os.path.join(os.path.dirname(ROOT),'lhe')
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

if not os.path.isdir(THE):
    print('  SKIP: companion package not present beside this one')
    print('  checks run: 0'); raise SystemExit(0)

ENP=os.path.join(THE,'paper/THEORY_FINAL.md')
ZHP=os.path.join(THE,'paper/THEORY_ZH.md')
ck('theory English source ships', os.path.exists(ENP), ENP)
ck('theory Chinese source ships', os.path.exists(ZHP), ZHP)
if not (os.path.exists(ENP) and os.path.exists(ZHP)):
    print('  checks run: %d' % checks); raise SystemExit(1)
EN=io.open(ENP,encoding='utf-8').read()
ZH=io.open(ZHP,encoding='utf-8').read()

# 1. every worked number in the English copy must be recomputable or at least self-consistent
#    spot-check the ones the paper derives: sqrt(0.05) and 0.22361/0.89443
import math
ck('sqrt(0.05) = 0.22361 as printed', abs(math.sqrt(0.05)-0.22361) < 5e-6,
   '%.6f' % math.sqrt(0.05))
ck('0.22361/0.89443 = 0.2500 as printed', abs(0.22361/0.89443-0.2500) < 5e-5,
   '%.6f' % (0.22361/0.89443))
ck('the paper prints those two derivations', '0.22361' in EN and '0.89443' in EN, '')

# 2. the two copies must carry the same 4dp numbers, with a tight allowance for rounding display
en=set(re.findall(r'\b\d+\.\d{3,4}\b', EN)); zh=set(re.findall(r'\b\d+\.\d{3,4}\b', ZH))
only_zh=sorted(zh-en); only_en=sorted(en-zh)
ck('ZH introduces at most 3 numbers EN lacks', len(only_zh)<=3, '%d: %s' % (len(only_zh), only_zh[:5]))
ck('EN introduces at most 3 numbers ZH lacks', len(only_en)<=3, '%d: %s' % (len(only_en), only_en[:5]))
print('  4dp numbers: EN %d ｜ ZH %d ｜ ZH-only %d ｜ EN-only %d'
      % (len(en), len(zh), len(only_zh), len(only_en)))

# 3. references must resolve, and the rendered list must cover them
for label, txt in (('EN', EN), ('ZH', ZH)):
    cited=set(re.findall(r'@([A-Za-z0-9_:.-]+)', txt))
    hdr='## References' if '## References' in txt else ('## 参考文献' if '## 参考文献' in txt else None)
    rendered=set()
    if hdr:
        m=re.search(re.escape(hdr)+r'\n(.*?)(?=\n## )', txt, re.S)
        if m: rendered=set(re.findall(r'<!--\s*([A-Za-z0-9_:-]+)\s*-->', m.group(1)))
    ck('%s theory cites keys' % label, len(cited)>=5, '%d' % len(cited))
    ck('%s theory rendered list covers its citations' % label, not (cited-rendered),
       'missing %s' % sorted(cited-rendered)[:4])

# 4. no drafting-history language
for bad in ('earlier draft','previous version','之前那版','改前'):
    ck('no drafting-history phrase %r in theory' % bad, bad not in EN and bad not in ZH, 'found')

# 5. the two copies must agree on the central quantity
for v in ('0.35','0.2500','0.22361'):
    ck('theory quotes %s in both copies' % v, v in EN and v in ZH, 'EN %s ZH %s' % (v in EN, v in ZH))

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-56s %s' % (n,d))
else:
    print('  ALL AUDIT-16 CHECKS PASS')
