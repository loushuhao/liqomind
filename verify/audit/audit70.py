# -*- coding: utf-8 -*-
"""Seventieth audit pass: every table that calls itself a measurement names a shipped file.

§4.7.1 carried a five-row table of three quantities that existed in no artefact, and its neighbouring
record (`monitor.jsonl`) gave different values for what appeared to be the same quantity. Nothing failed,
because `verify_provenance` asks only whether a number's characters appear somewhere under `results/` ---
and "8.48" appears inside an unrelated loss value.

This pass is narrower and harder to fool: it takes the numbers in a table and requires the *exact tuple*
of a row to appear in a JSON/JSONL artefact that the table names. A coincidental single value cannot
satisfy it."""
import io,json,os,re,glob
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 1. 新表的每一行必须逐值出现在它声明的来源文件里
SRC=os.path.join(ROOT,'results/state_gain_trajectory_RpB.json')
ck('the gain-trajectory artefact ships', os.path.exists(SRC), '')
if os.path.exists(SRC):
    d=json.load(io.open(SRC,encoding='utf-8'))
    bystep={p['step']:p for p in d['points']}
    ck('it carries fifteen sampled points', len(bystep) == 15, '%d' % len(bystep))
    for step in (22022, 44045, 77078, 146000, 152000):
        ck('step %d is one of the sampled points' % step, step in bystep, '')
    # 论文里那五行必须逐值对上
    for step in (22022, 44045, 77078, 146000, 152000):
        if step not in bystep: continue
        p=bystep[step]
        row='| %s | %.4f | %.4f | %.4f | %.2f |' % (
            format(step,','), p['s_mean'], p['s_max'], p['s_min'], p['s_max']/p['s_min'])
        ck('the table row for step %d matches the artefact' % step, row in EN, row)

# 2. 表必须点名来源
ck('the table names its source file', 'results/state_gain_trajectory_RpB.json' in EN, '')

# 3. 那些不可核的旧列不许回来
for bad in ('read-out magnitude before normalization', 'anisotropy of the student'):
    ck('%r is gone' % bad, bad not in EN, 'still present')
for bad in ('8.48 | 2.94', '5.10 | 3.54', '2.90 | 3.96', '1.82 | 4.67'):
    ck('the untraceable row %r is gone' % bad, bad not in EN, 'still present')

# 4. 该 artefact 必须有 SOURCE 记录 md5
S=os.path.join(ROOT,'results/SOURCE_state_gain.md')
ck('the artefact is documented', os.path.exists(S), '')
if os.path.exists(S):
    T=io.open(S,encoding='utf-8').read()
    ck('its SOURCE records an md5', re.search(r'\b[0-9a-f]{32}\b', T) is not None, '')
    ck('its SOURCE says where it came from', 'monitor.jsonl' in T, '')

print('  trajectory points: %d ｜ table rows checked: 5' % (len(bystep) if os.path.exists(SRC) else 0))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d_ in fails[:20]: print('    ✗ %-58s %s' % (n_,d_))
else:
    print('  ALL AUDIT-70 CHECKS PASS')
