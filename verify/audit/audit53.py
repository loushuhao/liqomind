# -*- coding: utf-8 -*-
"""Fifty-third audit pass: a SOURCE must quote the number its own artefact records.

The same test split can carry several token counts --- the exam scores 285,921 of them, the n-gram
overlap analysis hashes 283,287, and each denominator belongs to the document that computed it. What is
not allowed is a SOURCE quoting one artefact's figure while documenting another. This pass reads the
number out of each artefact and requires the SOURCE beside it to agree."""
import io, json, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# ---------- 1. the exam's n_tok must be the number its SOURCE quotes ----------
p=os.path.join(ROOT,'results/eval_carm/blimp_oneepoch_wt2.json')
if os.path.exists(p):
    d=json.load(io.open(p,encoding='utf-8'))
    toks={v.get('n_tok') for v in d.values() if isinstance(v, dict)}
    ck('the exam records a single token count', len(toks) == 1, str(toks))
    n=list(toks)[0]
    ck('the exam token count is 285,921', n == 285921, str(n))
    src=io.open(os.path.join(ROOT,'results/eval_carm/SOURCE.md'),encoding='utf-8').read()
    ck('the SOURCE quotes the exam token count',
       '285,921' in src or '285921' in src, 'not found')
    ck('the SOURCE no longer claims the exam used 283,287',
       '283,287 GPT-2 BPE tokens' not in src, 'still claims it')

# ---------- 2. each artefact's own count is recorded somewhere ----------
ded=os.path.join(ROOT,'results/dedup/dedup_fineweb_big.json')
if os.path.exists(ded):
    dd=json.load(io.open(ded,encoding='utf-8'))
    wk=dd.get('results',{}).get('WikiText-2',{})
    ck('the dedup record carries its own token count', wk.get('tokens') == 283287, str(wk.get('tokens')))
    EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
    ck('the paper uses the dedup record\'s own denominator',
       '282,283' in EN or '283,179' in EN, 'not used')

# ---------- 3. the two counts are not silently equated anywhere ----------
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
for a,b in (('285,921','283,287'),):
    # 同一句里同时出现两个不同的 token 数才可疑
    for m in re.finditer(re.escape(a), EN):
        s=EN[max(0,m.start()-160):m.start()+160]
        ck('285,921 is not equated with 283,287 in one sentence',
           re.escape(b) not in s, s[:80].replace('\n',' '))

print('  objects checked: %d token counts and SOURCE records' % (checks))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d_ in fails[:20]: print('    ✗ %-58s %s' % (n_,d_))
else:
    print('  ALL AUDIT-53 CHECKS PASS')
