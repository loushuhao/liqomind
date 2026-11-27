# -*- coding: utf-8 -*-
"""Hundred-and-eleventh audit pass: the translation-invariant content of the two copies is identical.

Round 49 established the principle: compare quantities a translation cannot change. Numbers were the first;
this pass adds the other three classes the manuscript is dense in --- md5 prefixes, environment-variable and
constant names, and LaTeX math macros. A reader of either copy must be able to grep the same tokens, and a
value that silently disappears from one copy is exactly the failure this whole goal is about.

All three sets came out equal when first measured, which is the point of having the gate: equality is now a
claim the suite checks rather than something noticed once."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

CASES=[
 ('md5 prefixes', re.compile(r'\b[0-9a-f]{12,32}\b')),
 ('environment and constant names',
  re.compile(r'\b(?:TABBY|HET|WIN_|NU_|FFN_|MU2|ALPHA|CN_|DYNEXP|TF_|SIGMA|ETA|N_EXPERTS|L_OCC|_STUVOL|FUSECE)[A-Z0-9_]*\b')),
 ('LaTeX math macros',
  re.compile(r'\\(?:alpha|beta|gamma|delta|epsilon|eta|lambda|mu|nu|rho|sigma|tau|phi|psi|chi|omega|Phi|Psi|sum|prod|exp|log|sqrt|text\{[^}]*\})')),
]
for name, pat in CASES:
    a, b = set(pat.findall(EN)), set(pat.findall(ZH))
    ck('%s: the two copies carry the same set' % name, a==b,
       'only EN %s ｜ only ZH %s' % (sorted(a-b)[:5], sorted(b-a)[:5]))
    ck('%s: the set is non-trivial' % name, len(a) >= 10, '%d entries' % len(a))

print('  invariant classes compared: %d (%s)' % (len(CASES), ', '.join(n for n,_ in CASES)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-111 CHECKS PASS')
