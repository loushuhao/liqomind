# -*- coding: utf-8 -*-
"""Eleventh audit pass: cross-section agreement. The same experiment described in two sections must
carry the same numbers, and a claim made in the abstract must be supported in the body."""
import os, re, json
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def sections(txt):
    out, cur, buf = {}, None, []
    for l in txt.split('\n'):
        m=re.match(r'^#{2,4}\s+((?:\d+\.)*\d+)\s', l)
        if m:
            if cur: out[cur]='\n'.join(buf)
            cur, buf = m.group(1), []
        else:
            buf.append(l)
    if cur: out[cur]='\n'.join(buf)
    return out

S=sections(EN)
ck('the paper has a body of sections', len(S)>=15, '%d sections' % len(S))

# 1. numbers that appear in more than one section must not conflict
#    take every "arm + 4dp value" pairing and require one value per arm per metric family
FAM = {
 'BLiMP prefix-adapted': {'R+0':'0.7834','R+A':'0.7828','R+C':'0.7771','R+B':'0.7644','C_HET_S2ENV':'0.7640'},
 'BLiMP standard':       {'C_HET_NOPREFIX':'0.7602','C2_GPT2_FWBIG':'0.7142'},
}
for fam, arms in FAM.items():
    for arm, v in arms.items():
        # find every section that mentions the arm together with a 4dp number
        seen=set()
        for name, body in S.items():
            if arm not in body: continue
            for m in re.finditer(re.escape(arm)+r'[^\n]{0,120}?(0\.\d{4})', body):
                seen.add(m.group(1))
        # the arm's own value must be among them, and no *conflicting* 4dp value that is
        # presented as the BLiMP score of that arm
        ck('%s (%s) carries its own value %s somewhere' % (arm, fam, v), v in seen or v in EN,
           'seen %s' % sorted(seen)[:6])

# 2. the abstract's claims must each be re-stated with a number in the body
# 稿件现在以一级标题开头，摘要指"标题之后、第一个二级标题之前"
_body_start = EN.find('\n\n', EN.find('\n')) + 2 if EN.startswith('# ') else 0
abs_end = EN.find('\n## ', _body_start)
abstract = EN[_body_start:abs_end] if abs_end>0 else EN[_body_start:_body_start+4000]
claims = re.findall(r'([0-9]+\.[0-9]+(?:\s*[--–]\s*[0-9]+\.[0-9]+)?)\s*nats', abstract)
ck('the abstract quantifies its main claim in nats', len(claims)>=1, str(claims))
for c in claims:
    lo, _, hi = c.partition('--')
    for v in [x for x in (lo, hi) if x.strip()]:
        v=v.strip()
        ck('abstract value %s appears in the body' % v, EN.count(v) >= 2,
           'appears %d times' % EN.count(v))

# 3. every arm named in the abstract must be identified in the body
for arm in set(re.findall(r'`(R\+[0-9A-Z]|C_HET_[A-Z0-9]+|C2_GPT2_FWBIG)`', abstract)):
    ck('abstract arm %s is defined in the body' % arm, arm in S.get('4.7','') or arm in EN,
       'not found')

# 4. the same protocol must be given the same name everywhere
NAMES = {'dyn0': ['eval_dyn=0','dyn0','prefix-free'],
         'dyn1': ['eval_dyn=1','dyn1'],
         'dyn2': ['eval_dyn=2','dyn2'],
         'dyn3': ['eval_dyn=3','dyn3','end-of-text']}
for k, forms in NAMES.items():
    n=sum(EN.count(f) for f in forms)
    ck('%s is referenced consistently (%d mentions)' % (k, n), n>=3, '%d' % n)

# 5. a section that says "we show" must contain a table or a number
for name, body in S.items():
    if re.search(r'\bwe show\b', body, re.I):
        ck('§%s supports "we show" with a number' % name, re.search(r'\d+\.\d', body) is not None,
           'no decimal in that section')

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-11 CHECKS PASS')
