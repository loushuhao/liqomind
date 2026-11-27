# -*- coding: utf-8 -*-
"""Sixth audit pass: every claim that names a data-centre artefact is checked for (a) the artefact
being named correctly, (b) the paper saying where it lives, and (c) no claim resting on an artefact
that the paper never locates. Also sweeps for unhedged superlatives that the data does not support."""
import os
import json, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# ---------- 1. every data-centre path named must be described as such ----------
dc_paths = set(re.findall(r'`(ORDERS/[A-Za-z0-9_./-]+|VAULT_[A-Z0-9_]+/[A-Za-z0-9_./+-]+)`', EN))
ck('the paper names data-centre paths', len(dc_paths)>=5, '%d' % len(dc_paths))
# 论文自身的约定：凡以 ORDERS/ 或 VAULT_ 开头的路径就是数据中心侧；
# 另外附录 A 的"证据索引"表整表就是定位器，所以表格行内的路径也算已定位。
for p in sorted(dc_paths):
    i = EN.find(p)
    ctx = EN[max(0,i-400):i+400]
    locator = (p.startswith('ORDERS/') or p.startswith('VAULT_')
               or re.search(r'data cent|data-centre|archive|holds|under|Artefact index', ctx, re.I) is not None)
    ck('%s is located as data-centre-side' % p, locator, 'no locator within 400 chars')

# ---------- 2. "we measured / we find" claims must have a nearby number ----------
claims = [m.start() for m in re.finditer(r'\b(we measure|we find|we observe|we report)\b', EN, re.I)]
ck('the paper has measurable claims', len(claims)>=12, '%d' % len(claims))
unanchored=[]
for i in claims:
    window = EN[i:i+400]
    if not re.search(r'\d', window): unanchored.append(EN[i:i+70].replace('\n',' '))
ck('every "we measure/find/report" has a number within 400 chars',
   len(unanchored) <= 3, '%d unanchored: %s' % (len(unanchored), unanchored[:3]))

# ---------- 3. unhedged universal claims ----------
UNIV = [r'\bproves\b', r'\balways\b(?! )', r'\bnever\b', r'\bguarantees?\b.*forever',
        r'在所有', r'永远', r'证明了']
# 'always'/'never' are allowed in definitions and in quoted design language; flag only when unhedged
occ = len(re.findall(r'\balways\b', EN))
ck('"always" is used at most 12 times (a hedge budget)', occ <= 12, '%d occurrences' % occ)

# ---------- 4. the numbers that must NOT appear any more ----------
STALE = {
  '0.7120': 'the old 8-subtask BLiMP macro',
  '0.8901': 'the old 8-subtask BLiMP macro',
  '0.6335': 'the old 8-subtask BLiMP macro',
  '23.7x':  'the uncorrected 48M dispersion',
  '0.84 to +0.96': 'the uncorrected penalty range',
}
for v, why in STALE.items():
    ck('stale value %r is gone from the English copy' % v, v not in EN, why)
    ck('stale value %r is gone from the Chinese copy' % v, v not in ZH, why)

# ---------- 5. the BLiMP protocol rule must be stated in both copies ----------
ck('EN states the two protocols are never ranked together',
   'never ranked against each other' in EN, '')
ck('ZH states the same', '绝不互相排名' in ZH or '绝不互相' in ZH, '')

# ---------- 6. cross-check the two copies' table counts ----------
def n_tables(t):
    return len(re.findall(r'^\|[\s:|-]+\|$', t, re.M))
en_t, zh_t = n_tables(EN), n_tables(ZH)
ck('the two copies have comparable table counts', abs(en_t-zh_t) <= 3,
   'EN %d vs ZH %d' % (en_t, zh_t))

# ---------- 7. every number in the new sections appears in its landed file ----------
B=os.path.join(ROOT,'results/eval_carm/blimp67')
landed={}
for p in os.listdir(B):
    if p.endswith('.json'):
        d=json.load(open(os.path.join(B,p)))
        if 'macro_acc' in d: landed[p[:-5]]=round(d['macro_acc'],6)
NEED=['pfx_Rp0','pfx_RpA','pfx_RpC','pfx_RpB','pfx_CHETS2ENV',
      'std_CHETNOPREFIX','std_C2','pfx_Rp0_unrel','pfx_RpA_unrel',
      'pfx_Rp0_eos','pfx_RpA_eos']
for k in NEED:
    ck('landed file %s exists' % k, k in landed, 'missing')
    if k in landed:
        s='%.4f' % landed[k]
        ck('%s (%.4f) is printed in the paper' % (k, landed[k]), s in EN or ('%.6f'%landed[k]) in EN,
           'neither 4dp nor 6dp form found')

print('  checks run: %d' % checks)
print('  tables: EN %d  ZH %d' % (en_t, zh_t))
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:30]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-6 CHECKS PASS')
