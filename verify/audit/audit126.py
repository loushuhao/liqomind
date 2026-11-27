# -*- coding: utf-8 -*-
"""Hundred-and-twenty-sixth audit pass: the body reports every experiment, and does not grow.

The body was compressed for a while with a 12,000-word ceiling in mind. On 2026-11-17 the author ruled that
**deleting experiments is an unacceptable academic loss**, so the ceiling was withdrawn: the remaining length
is what the experiment list costs, not what the prose wastes.

What is checkable is therefore two things, and this pass checks both:

  1. the body has not grown past the level the compression reached (no new material sneaks in);
  2. no section that reports an experiment has been emptied --- a section that reports a numbered result must
     still state its number, so "compression" cannot silently become "deletion"."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

i=EN.find('## Abstract'); j=EN.find('## References')
if j<0: j=EN.find('## Appendix A')
body=EN[i:j]; n=len(body.split())
# 上限与 word_budget.py 的 BUDGET_EN 必须一致。此前这里是 32,200 而官方预算 32,300，
# 于是一道更严的私设上限在悄悄决定正文长度，而它并不在任何文档里 —— 两个数意味着两个都不可信。
import re as _re126
_BUD = 33304
_wb = os.path.join(ROOT, 'verify', 'word_budget.py')
if os.path.exists(_wb):
    _m = _re126.search(r'BUDGET_EN\s*=\s*(\d+)', io.open(_wb, encoding='utf-8').read())
    if _m:
        _BUD = int(_m.group(1))
ck('the body has not grown past the documented budget', n <= _BUD, '%d words > %d' % (n, _BUD))

# 每个实验小节必须仍然给出它自己的数
EXPERIMENTS={
 '§4.2 five-size ladder':      ('### 4.2', ['4.112', '3.632']),
 '§4.3 het vs gpt2':           ('### 4.3', ['0.591', '0.807']),
 '§4.6 slot ablation':         ('### 4.6', ['5.8805']),
 '§4.7 2.49B cross-check':     ('### 4.7', ['0.18']),
 '§4.10 transfer':             ('### 4.10', ['24.7', '2.4']),
 '§4.15/4.16 protocol cost':   ('### E.2', ['0.29', '0.33']),
}
for name,(head,needles) in EXPERIMENTS.items():
    k=EN.find(head)
    ck('%s is still present' % name, k>0, head)
    if k<0: continue
    lvl=len(head)-len(head.lstrip('#'))
    nxt=re.search(r'(?m)^#{2,%d} ' % lvl, EN[k+4:])
    seg=EN[k:k+4+ (nxt.start() if nxt else len(EN))]
    for v in needles:
        ck('%s still states %s' % (name,v), v in seg, '')

# 中文副本同样不得丢结果
for name,(head,needles) in EXPERIMENTS.items():
    k=ZH.find(head)
    if k<0:
        ck('Chinese copy carries %s' % name, False, head); continue
    lvl=len(head)-len(head.lstrip('#'))
    nxt=re.search(r'(?m)^#{2,%d} ' % lvl, ZH[k+4:])
    seg=ZH[k:k+4+(nxt.start() if nxt else len(ZH))]
    ck('Chinese %s still states its numbers' % name,
       any(v in seg for v in needles), str(needles[:2]))

# 曾经写成"我们不知道"的两处，必须已注册为可证伪实验
_PL=io.open(os.path.join(ROOT,'PLANNED_EXPERIMENTS.md'),encoding='utf-8').read()
for tag,needle in (('E11','## E11.'),('E12','## E12.')):
    ck('the register carries %s' % tag, needle in _PL, '')
    ck('%s states a falsifiable prediction' % tag, 'falsify' in _PL.split(needle)[1][:2000].lower(), '')
ck('the body cites E11 rather than leaving the 842M narrowing open', 'E11' in body, '')
ck('the body cites E12 rather than calling the attribution open', 'E12' in body, '')
ck('neither place still says "open question we flag rather than settle"',
   'open question we flag rather than settle' not in body, '')
ck('the Chinese copy cites both registrations', 'E11' in ZH and 'E12' in ZH, '')

print('  body %d words ｜ experiment sections checked: %d' % (n, len(EXPERIMENTS)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-126 CHECKS PASS')
