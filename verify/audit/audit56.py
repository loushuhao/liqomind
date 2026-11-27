# -*- coding: utf-8 -*-
"""Fifty-sixth audit pass: the two models under comparison have several names, and the paper says so.

Over ninety pages a model accumulates aliases: "routing arm", "heterogeneous arm", "het arm", `het`.
A reader who has not been told these are one thing will look for a second architecture. This pass counts
the aliases the text actually uses, and requires the manuscript to reconcile them once."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

ALIASES = {
  'routing arm':   [r'routing arm', r'heterogeneous arm', r'het arm'],
  'dense control': [r'dense control', r'dense arm', r'gpt2 arm', r'GPT-2 arm', r'dense baseline'],
}
counts={}
t=re.sub(r'`[^`]*`','',EN)
for grp, pats in ALIASES.items():
    counts[grp]={p: len(re.findall(p, t, re.I)) for p in pats}

# 1. 每一组都真的用了不止一个名字（否则无需声明）
for grp, c in counts.items():
    ck('%s is actually called more than one thing' % grp, sum(1 for v in c.values() if v>0) >= 2, str(c))

# 2. 论文必须有一处把它们统一
ck('the English paper reconciles the aliases',
   ('Names for the two things' in EN or 'where those names are fixed' in EN), 'no reconciliation paragraph')
for grp in counts:
    pass
for phrase in ('also called *the heterogeneous arm*', 'also called *the gpt2 arm*'):
    ck('the reconciliation names %r' % phrase[:34], phrase in EN, 'not named')
ck('the reconciliation says the dense model is not OpenAI\'s checkpoint',
   "not OpenAI's released checkpoint" in EN, 'not said')

# 3. 中文副本同样声明
ck('the Chinese copy reconciles the aliases', '被比较的两样东西' in ZH, 'no reconciliation')
ck('the Chinese copy says it is not OpenAI\'s checkpoint',
   '不是 OpenAI 发布的那个检查点' in ZH, 'not said')

print('  aliases: %s' % {k: {p: v for p, v in c.items() if v} for k, c in counts.items()})
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-56 CHECKS PASS')
