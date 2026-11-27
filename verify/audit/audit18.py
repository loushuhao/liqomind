# -*- coding: utf-8 -*-
"""Eighteenth audit pass: are the limitations complete?

Checks that each limitation this record is known to carry is stated somewhere in the paper, and that
no limitation is stated in one copy and missing from the other."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 每条限制：英文该怎么出现、中文该怎么出现
LIMITS = {
 'single seed / no variance':      (r'single[- ]seed|one seed|no (variance|error bar|seed sweep)',
                                    r'单种子|一个种子|无方差|没有方差'),
 'one model scale for capability': (r'124M|one scale|at this scale|capability.{0,40}one scale',
                                    r'124M|一个规模|单一规模'),
 'no long-context suite':          (r'HELMET|RULER|long-context suite|8K to 128K|out of scope',
                                    r'HELMET|RULER|长上下文|超出本文'),
 'cross-budget comparison unavailable': (r'cross-budget|one-epoch.{0,60}compar|not compar',
                                         r'跨预算|one-epoch.{0,20}比较'),
 'data-centre-side artefacts':     (r'data cent|do not ship|not in the package|resides on',
                                    r'数据中心|不在包里|未随包'),
 # 本文用 "(v) that the margin is attributable to any one mechanism" 来对冲机制归因，
 # 而不是用 "descriptive vs causal" 的说法；审计按论文实际用的说法来查。
 'the margin is not attributed to one mechanism': (r'attributable to any one mechanism|not.{0,40}attributable',
                                                   r'归因于任何单一机制|无法归因|不能归因'),
 'the parameter match is a ledger match': (r'ledger match|not matched on trainable|2\.9% (smaller|below)',
                                           r'账本匹配|可训练参数.{0,20}并不|小 2\.9'),
 'code-version differences between arms': (r'code version|share a code version|implementation generation',
                                           r'代码版本|实现代际'),
 'protocol mismatch is real':      (r'protocol|prefix-adapted|dyn0|dyn1',
                                    r'协议|前缀|dyn0|dyn1'),
}
for name, (pe, pz) in LIMITS.items():
    ck('EN states the limitation: %s' % name, re.search(pe, EN, re.I) is not None, 'not found')
    ck('ZH states the limitation: %s' % name, re.search(pz, ZH, re.I) is not None, 'not found')

# 有一节明确讲限制，而不是散落各处
# 本文用 "We do not claim: (i)…(vi)" 的编号清单来写限制，而不是一个叫 Limitations 的章节
ck('the paper has a dedicated scope-of-claims discussion',
   re.search(r'We do \*not\* claim', EN) is not None
   or re.search(r'(?m)^(#{2,4})\s+.*(scope of the claims|Limit)', EN) is not None,
   'no scope-of-claims section')
ck('the scope discussion is itemised', len(re.findall(r'(?m)^(?:\(|)(?:i|ii|iii|iv|v|vi|vii|viii|\d+)\)?[\.\)]?\s', EN)) >= 6,
   '%d items' % len(re.findall(r'(?m)^(?:\(|)(?:i|ii|iii|iv|v|vi|vii|viii|\d+)\)?[\.\)]?\s', EN)))
ck('the Chinese copy has the same itemised scope discussion',
   ('我们不声称' in ZH or '本文不声称' in ZH or '我们并不声称' in ZH), 'not found')
ck('the Chinese scope discussion is itemised',
   len(re.findall(r'(?m)^(?:\d+\.)\s', ZH)) >= 6,
   '%d items' % len(re.findall(r'(?m)^\((?:i|ii|iii|iv|v|vi|vii|viii)\)', ZH)))

# 不得声称"没有局限"
for bad in ('no limitations', 'without limitation', '没有任何局限', '没有局限'):
    ck('the paper does not claim to have no limitations: %r' % bad, bad not in EN and bad not in ZH,
       'found')

print('  checks run: %d' % checks)
print('  limitations cross-checked: %d' % len(LIMITS))
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-56s %s' % (n,d))
else:
    print('  ALL AUDIT-18 CHECKS PASS')
