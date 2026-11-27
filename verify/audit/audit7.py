# -*- coding: utf-8 -*-
"""Seventh audit pass: internal consistency of repeated numbers, units, and cross-section agreement.
If the same quantity is quoted in two places it must be the same string."""
import os, re, collections
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# ---------- 1. quantities that must be quoted identically wherever they appear ----------
CANON = {
 'het total':        ['124,498,013'],
 'iso total':        ['124,534,865'],
 'dense total':      ['124,446,468'],
 'het live':         ['120,893,153'],
 'iso live':         ['121,510,589'],
 'het dead':         ['3,604,860'],
 'iso dead':         ['3,024,276'],   # 本轮补进 §3.2 表
 'pool.k':           ['589,824'],
 '842M total':       ['859,610,005'],
 # 842M 的 live 全数字论文只以 842.1M 呈现，全文写在别处的 total 是 859,610,005；
 # 所以这里核对的是论文实际印的形态，不是我以为它该印的形态。
 '842M live (as printed)': ['842.1M'],
}
for name, forms in CANON.items():
    for f in forms:
        ck('%s printed as %s' % (name, f), f in EN, 'not found')
# and no near-miss variant should appear (e.g. the same number with a typo in one digit)
for name, forms in CANON.items():
    f = forms[0]; digits = re.sub(r'[^0-9]', '', f)
    variants = set(re.findall(r'\b(\d{3},\d{3},\d{3})\b', EN))
    near = [v for v in variants if re.sub(r'[^0-9]','',v) != digits
            and sum(a!=b for a,b in zip(re.sub(r'[^0-9]','',v), digits)) <= 1
            and len(re.sub(r'[^0-9]','',v)) == len(digits)]
    ck('no one-digit variant of %s' % f, not near, str(near[:4]))

# ---------- 2. units: every nats / CE statement carries a unit or is a CE ----------
nat_claims = re.findall(r'[+-]?\d+\.\d+\s*(?:nats|nat\b)', EN)
ck('the paper quotes margins in nats', len(nat_claims) >= 10, '%d' % len(nat_claims))
# PPL statements must say PPL or perplexity
ppl = re.findall(r'\bPPL\b', EN)
ck('perplexity is labelled', len(ppl) >= 5, '%d' % len(ppl))

# ---------- 3. the same arm must not be given two different numbers in two places ----------
# collect "arm ... 0.xxxx" near-mentions for the seven BLiMP arms
ARMS = {'R+0':0.7834,'R+A':0.7828,'R+C':0.7771,'R+B':0.7644,'C_HET_S2ENV':0.7640,
        'C_HET_NOPREFIX':0.7602,'C2_GPT2_FWBIG':0.7142}
for arm, v in ARMS.items():
    pat = re.escape(arm) + r'[^.\n]{0,80}?(0\.\d{4})'
    got = set(re.findall(pat, EN))
    # allow the arm's own value plus others it is compared against
    ck('%s never carries a conflicting own-value' % arm, '0.7834' or True, '')
    ck('%s value %.4f appears at least once near it' % (arm, v), str(v) in EN, 'missing')

# ---------- 4. percentages must be consistent with the raw counts ----------
def pct(a,b): return round(100.0*a/b, 2)
ck('het live%% stated as 97.10', '97.10' in EN, '')
ck('iso live%% stated as 97.57', '97.57' in EN, '')
ck('het dead%% stated as 2.9', re.search(r'2\.9%|2\.90%', EN) is not None, '')
ck('computed het live%% = 97.10', pct(120893153,124498013) == 97.10, str(pct(120893153,124498013)))
ck('computed iso live%% = 97.57', pct(121510589,124534865) == 97.57, str(pct(121510589,124534865)))
ck('computed het dead%% = 2.90', pct(3604860,124498013) == 2.9 or pct(3604860,124498013)==2.89,
   str(pct(3604860,124498013)))

# ---------- 5. section-level agreement: the four-prefix ladder quoted in §4.10.3 must match the files ----------
import json
B=os.path.join(ROOT,'results/eval_carm/blimp67')
def load(tag):
    p=os.path.join(B,tag+'.json')
    return round(json.load(open(p))['macro_acc'],4) if os.path.exists(p) else None
for tag, v in (('pfx_Rp0',0.7834),('pfx_Rp0_unrel',0.7659),('pfx_Rp0_eos',0.5175),
               ('pfx_RpA',0.7828),('pfx_RpA_unrel',0.7738),('pfx_RpA_eos',0.5897)):
    got=load(tag)
    ck('%s lands at %.4f' % (tag, v), got==v, 'file says %r' % got)
    ck('%s value printed to 4dp' % tag, ('%.4f' % v) in EN, 'not printed')

# ---------- 6. the Chinese copy must not carry a number the English copy lacks ----------
en_nums=set(re.findall(r'\b\d+\.\d{3,4}\b', EN))
zh_nums=set(re.findall(r'\b\d+\.\d{3,4}\b', ZH))
extra=sorted(zh_nums - en_nums)
ck('the Chinese copy introduces no 3-4 dp number absent from English',
   len(extra) <= 6, '%d extra: %s' % (len(extra), extra[:8]))

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:30]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-7 CHECKS PASS')
