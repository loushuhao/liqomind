# -*- coding: utf-8 -*-
"""Ninety-fifth audit pass: the correction gate itself is tested against markdown.

`audit67` compares registered stale strings against the manuscripts. It collapsed whitespace after a line
break fooled it four times; in round 29 a fifth form of the same failure appeared --- the module-count
correction's third copy read `the **ten** modules`, which differs from the registered `ten modules` by two
asterisks. The gate passed, and the copy survived.

This pass does not re-check the corrections; it checks the *checker*. A registered stale string, a bolded
variant of it, and a code-spanned variant of it must all be found by the same normalisation, and a string
that is genuinely absent must remain absent."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def norm(t):
    t=re.sub(r'\*\*|__|`','',t)
    return re.sub(r'\s+',' ',t)

# 同一个短语的三种写法必须归一化到同一个串
base='the ten modules'
variants=['the **ten** modules','the `ten` modules','the **ten**\nmodules','the  ten   modules']
for v in variants:
    ck('normalisation unifies %r' % v[:26], norm(v)==norm(base), repr(norm(v)))

# 反向：不同短语不得被归一化成相同
ck('normalisation does not conflate different phrases',
   norm('the ten modules') != norm('the twelve modules'), '')

# 真实回归：论文里不得再出现未加引号的十模块说法
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
ck('no stale module-count claim survives in either copy',
   'ten modules' not in norm(EN) and 'twelve modules' not in norm(EN)
   and '十个模块' not in norm(ZH) and '十二个模块' not in norm(ZH), '')
ck('the thirteen-module form is present in both',
   'thirteen modules' in norm(EN) and '十三' in norm(ZH), '')

# 清单必须记录这条教训
import json
d=json.load(io.open(os.path.join(ROOT,'results/audit/CORRECTION_PAIRS.json'),encoding='utf-8'))
ck('the pair list records the emphasis lesson', 'strips markdown emphasis' in d.get('_doc',''), '')

print('  normalisation tested on %d variants ｜ corrections registered: %d' % (len(variants), len(d['pairs'])))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d_ in fails[:20]: print('    ✗ %-58s %s' % (n_,d_))
else:
    print('  ALL AUDIT-95 CHECKS PASS')
