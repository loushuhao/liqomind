# -*- coding: utf-8 -*-
"""Sixty-sixth audit pass: a step count the paper quotes must be a step the arm reached.

The 2.49B arms' endpoint was quoted three different ways across the manuscript --- 148,000, "148,000 of
152,000 (97.4%)", and 152,000 --- and the archive settles it: each arm's `checkpoints/` holds
`step_152000.pt`, its `eval_per_1k.jsonl` ends at 152,000, and its `monitor.jsonl` ends there too. This
pass forbids the stale figure and requires the paper to state the endpoint once, correctly."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 1. 过时的 148,000 只允许作为"已更正的旧值"出现一次
en_hits=[m.start() for m in re.finditer(r'148,000', EN)]
ck('the English paper does not quote 148,000 as a run length', len(en_hits) <= 1,
   '%d occurrences' % len(en_hits))
for i in en_hits:
    ctx=EN[max(0,i-200):i+200]
    ck('the remaining 148,000 is flagged as stale', 'stale schedule note' in ctx, ctx[:70].replace('\n',' '))
# 中文允许与英文同样的"历史引述"一次：148,000 出现在那句明确标它为过时调度备注的话里
zh_hits=[m.start() for m in re.finditer(r'148,000', ZH)]
ck('the Chinese copy does not quote 148,000 as a run length', len(zh_hits) <= 1,
   '%d occurrences' % len(zh_hits))
for i in zh_hits:
    ck('the Chinese 148,000 is flagged as stale', '过时的调度备注' in ZH[max(0,i-300):i+300], '')

# 2. 97.4% 这个比例必须消失
ck('the 97.4% figure is gone from English', '97.4%' not in EN, '')
ck('the 97.4% figure is gone from Chinese', '97.4%' not in ZH, '')

# 3. 端点必须写成 152,000
for label, doc in (('EN', EN), ('ZH', ZH)):
    ck('%s states the 152,000 endpoint' % label, bool(re.search(r'152,000|152 000', doc)), '')
ck('the paper says the arm was archived at step_152000', 'step_152000' in EN, '')

# 4. 记录里的旧前提必须留下被推翻的记录
L=io.open(os.path.join(ROOT,'AUDIT_LEDGER.md'),encoding='utf-8').read()
ck('the ledger records that the 97.4% premise was overturned',
   '本条前提已推翻' in L, 'no overturned record')

print('  148,000 occurrences: EN %d ｜ ZH 0 (target)' % len(en_hits))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-66 CHECKS PASS')
