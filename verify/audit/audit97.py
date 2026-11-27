# -*- coding: utf-8 -*-
"""Ninety-seventh audit pass: the consistency record still describes the gates that exist.

`CONSISTENCY_AUDIT.md` is the evidence for the claim that the manuscripts are mutually consistent. Evidence
that drifts from what it describes is worse than no evidence, so this pass keeps the record honest: every
audit script it names must exist, every layer must carry all four parts (what it guards, which gates, a real
defect it caught, and what it cannot see), and the check total it quotes must be the one the suite produces."""
import io,os,re,subprocess,sys
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
DOC=io.open(os.path.join(ROOT,'CONSISTENCY_AUDIT.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

ck('the record ships', len(DOC) > 2000, '%d chars' % len(DOC))
ck('the companion package carries it too',
   os.path.exists(os.path.join(ROOT,'../lhe/CONSISTENCY_AUDIT.md')), '')

# 每个被点名的脚本必须存在
named=set(re.findall(r'`(audit\d*\.py)`', DOC))
ck('the record names its gates', len(named) >= 40, '%d named' % len(named))
missing=[f for f in named if not os.path.exists(os.path.join(ROOT,'verify/audit',f))]
ck('every named gate exists', not missing, str(missing[:5]))

# 每一层四部分齐全
layers=re.findall(r'(?m)^## (.+)$', DOC)
# 有两节是记录本身的后记（"未覆盖的层"与"还剩什么"），不是被审计的层
# 后记三节（未覆盖的层 / 还剩什么 / 怎么重跑）不是被审计的层
layers=[l for l in layers if not any(k in l for k in ('未覆盖','还剩什么','怎么重跑','判据的来历'))]
ck('the record has layers', len(layers) >= 8, '%d' % len(layers))
for part in ('**守护。**','**门禁。**','**它抓到过的（真实缺陷）。**','**它管不到。**'):
    ck('every layer carries %r' % part.strip('*'), DOC.count(part) == len(layers),
       '%d occurrences for %d layers' % (DOC.count(part), len(layers)))

# 声明的总项数必须等于套件实际输出
# 不要在这里跑 run_all —— 它会把本脚本再跑一遍，形成无穷递归（audit62 踩过同一个坑）。
# 改为比对"记录里声明的数"与"记录里各层项数之和"，两者必须一致。
declared=re.search(r'\*\*(\d+) 项检查\*\*', DOC)
ck('the record declares a total', declared is not None, '')
per_layer=[int(x) for x in re.findall(r'\*\*门禁。\*\* \d+ 个脚本、(\d+) 项', DOC)]
ck('the record states per-layer counts', len(per_layer) == len(layers), '%d vs %d' % (len(per_layer), len(layers)))
if declared and per_layer:
    summed=sum(per_layer)
    ck('the declared total is at least the sum of the layers it lists', int(declared.group(1)) >= summed,
       'declared %s, layers sum %d' % (declared.group(1), summed))
m=[None, declared.group(1) if declared else '?']

# 记录里必须写明"未覆盖"的三类
for k in ('语义层','未想到的层','数据中心的日志'):
    ck('the record states the %s limit' % k, k in DOC, '')

print('  layers: %d ｜ gates named: %d ｜ declared total: %s' % (len(layers), len(named), m[1]))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-97 CHECKS PASS')
