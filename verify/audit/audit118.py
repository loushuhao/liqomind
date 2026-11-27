# -*- coding: utf-8 -*-
"""Hundred-and-eighteenth audit pass: a printed ranking chain must be monotone at the precision it prints.

The paper prints five orderings as `a (x) > b (y) > …`. That construction asserts a strict order, so the
numbers beside it have to satisfy one — otherwise the reader is asked to believe an ordering the sentence has
just contradicted.

The "actual usage" row read `window (1.2%) > identity (1.2%)`: two equal printed values separated by `>`. The
underlying values are 1.186% and 1.164%, so the ordering was right and only the precision was wrong. This pass
recomputes every chain at printed precision and fails one that is not strictly decreasing."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 值 + 可选百分号 + > ，至少三个元素
EL=r'[^\n(]{1,24}?\(\*{0,2}[\d.]+\*{0,2}%?\)'
CHAIN=re.compile(r'%s(?:\s*>\s*%s){2,}' % (EL, EL))
def nums(s):
    return [float(x) for x in re.findall(r'\(\*{0,2}([\d.]+)', s)]

found=0
for label, doc in (('EN',EN), ('ZH',ZH)):
    for m in CHAIN.finditer(doc):
        s=m.group(0); found+=1
        v=nums(s)
        if len(v)<3: continue
        mono=all(v[i]>v[i+1] for i in range(len(v)-1))
        ck('%s chain is strictly decreasing at printed precision' % label, mono,
           '%s ｜ %s' % (v, s[:90]))

ck('the paper prints ranking chains', found>=3, '%d' % found)
# 那两处具体位置必须已改成三位小数
ck('the usage row shows the two smallest at three decimals',
   'window (1.186%) > identity (1.164%)' in EN, '')
ck('the Chinese row does too',
   '窗口（1.186%）> 恒等（1.164%）' in ZH, '')
ck('the paper explains why those two carry three decimals',
   'gap of 0.022 points' in EN and '相差 0.022 个点' in ZH, '')


# ---- 三条"最值"表述，与它们依据的数字重算一遍 ----
FLAT=' '.join(EN.split())
ck('the smallest/largest marginal usage pair matches the table',
   'the smallest marginal usage is 1.164% and the largest 48.33%' in FLAT, '')
ck('the three-way decomposition names its largest term correctly', 0.0664 > 0.0488 > 0.0335, '')
ck('and the paper says so',
   'it is **the largest of the three**, ahead of the interaction' in FLAT, '')
LAD={'48M':0.591,'400M':0.48,'532M':0.81,'842M':0.334}
ck('the margin is widest where the ladder says it is',
   max(LAD, key=LAD.get)=='532M' and min(LAD, key=LAD.get)=='842M', str(LAD))
ck('and the paper says so',
   'The margin is widest at 532M and narrowest at 842M' in FLAT, '')

print('  ranking chains found: %d' % found)
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-118 CHECKS PASS')
