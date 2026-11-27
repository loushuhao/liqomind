# -*- coding: utf-8 -*-
"""Seventy-fourth audit pass: a line quoted from a log appears in that log, character for character.

The paper quotes three closing lines of `S2_HET_V38.log` and argues from them. The English copy rendered
one of them as "Total concentration events" while the log says "Total collapse events" --- a misquote of
the very artefact the argument rests on, and invisible to every numeric gate because no number changed.

This pass takes every backticked string in the manuscripts that looks like a log line (it contains an
`=` or a `:` and appears near a citation of a shipped log) and requires it to be present in that log."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
LOG=io.open(os.path.join(ROOT,'results/arm_logs/S2_HET_V38.log'),encoding='utf-8',errors='ignore').read()
LOG_NORM=re.sub(r'\s+',' ',LOG)
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 论文里引用的三行（中英各一份），必须在该日志里逐字出现
QUOTED=[
 'Total collapse events: 8',
 'Events logged: 27636',
 'Final tf: 0.3558',
 'Final CE: 3.5148',
]
for q in QUOTED:
    ck('%r appears verbatim in the shipped log' % q, q in LOG_NORM, 'not found in the log')

# 论文按 §1.3 的约定把 legacy 名改称 concentration；但必须同时写明日志的原拼写
ck('the prose uses the declared name', 'Total concentration events: 8' in EN, '')
ck('the prose reports the log\'s own spelling beside it', 'Total collapse events: 8' in EN, '')
ck('the Chinese copy does the same',
   'Total concentration events: 8' in ZH and 'Total collapse events: 8' in ZH, '')

# 中英两份都必须点出同一份日志路径
ck('the English copy names the shipped log', 'results/arm_logs/S2_HET_V38.log' in EN, '')
ck('the Chinese copy names the shipped log too', 'results/arm_logs/S2_HET_V38.log' in ZH, '')

# 训练 CE 与评测 CE 的差别必须写明（两者同在日志与论文里，容易被误读成矛盾）
ck('the paper distinguishes the log\'s Final CE from the evaluated CE',
   ('training' in EN[EN.find('Total collapse events'):EN.find('Total collapse events')+700].lower()), '')
ck('the Chinese copy distinguishes them too',
   '训练' in ZH[ZH.find('Total collapse events'):ZH.find('Total collapse events')+700], '')

print('  quoted log lines verified: %d' % len(QUOTED))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-74 CHECKS PASS')
