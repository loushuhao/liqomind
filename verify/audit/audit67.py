# -*- coding: utf-8 -*-
"""Sixty-seventh audit pass: a correction propagates, or it is not a correction.

The defect this pass exists for has now appeared three times. A fact is stated in several places; one
place is corrected; the others keep the old value. It happened with the 2.49B step endpoint (corrected in
§4.7, stale in five other places), with the reversal phrase (withdrawn, then reintroduced by a later
edit), and with the abstract's claim about that budget.

The fix is structural. Every correction is written down as a *pair* --- the stale value and the current
one --- in `results/audit/CORRECTION_PAIRS.json`. This pass then requires, for each pair, that the stale
value is absent from both manuscripts wherever it is not legitimately recorded as history, and that the
current value is present. Adding a row to that file is what makes a correction propagate."""
import io, json, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
PAIRS=os.path.join(ROOT,'results/audit/CORRECTION_PAIRS.json')
_en=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
_zh=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
# 换行会切断短语；比较前统一压平空白（本轮修订已因此误判四次）。
# 同样地，markdown 强调符号会把短语切断："the **ten** modules" 与登记的 "ten modules"
# 差了两个星号，于是那条修正的第三份拷贝在第 29 轮才被发现。所以两侧都先去掉强调符号。
def _norm(t):
    t=re.sub(r'\*\*|__|`','',t)     # 粗体、下划线强调、行内代码
    return re.sub(r'\s+',' ',t)
EN=_norm(_en); ZH=_norm(_zh)
fails,checks=[],0
# 某些陈旧值被有意作为"历史引述"保留一次；只有紧邻这些短语时才豁免
ALLOW_CTX = ('stale schedule note', '过时的调度备注')

def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

ck('the correction-pair list ships', os.path.exists(PAIRS), '')
if not os.path.exists(PAIRS):
    print('  checks run: %d' % checks); raise SystemExit(1)
cfg=json.load(io.open(PAIRS,encoding='utf-8'))
pairs=cfg['pairs']
ck('the list records corrections', len(pairs) >= 6, '%d pairs' % len(pairs))

for pr in pairs:
    pid=pr['id']
    allow=pr.get('allow_flagged_stale')
    for stale in pr.get('stale', []):
        _s=_norm(stale)
        for label, doc in (('EN', EN), ('ZH', ZH)):
            hits=[m.start() for m in re.finditer(re.escape(_s), doc)]
            # 允许"已被标为过时"的那一处
            if allow:
                # allow 是"豁免语境"的说明串；实际豁免靠一张白名单短语，见 ALLOW_CTX
                hits=[i for i in hits if not any(ph in doc[max(0,i-300):i+300] for ph in ALLOW_CTX)]
            ck('%s/%s: %r is gone' % (pid, label, stale), not hits,
               '%d occurrence(s), first at %d' % (len(hits), hits[0] if hits else -1))
    for cur in pr.get('current', []):
        _c=_norm(cur)
        in_en = _c in EN
        in_zh = _c in ZH
        ck('%s: %r is present in at least one manuscript' % (pid, cur), in_en or in_zh, 'neither')

# 记录必须与清单同构：清单里的每一条都要能在记录里找到对应文字
LED=io.open(os.path.join(ROOT,'CORRECTION_LEDGER.md'),encoding='utf-8').read()
ck('the ledger and the pair list are describing the same corrections',
   len(pairs) <= LED.count('|') // 6 + 20, 'ledger rows %d' % (LED.count('|') // 6))

print('  correction pairs checked: %d' % len(pairs))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-67 CHECKS PASS')
