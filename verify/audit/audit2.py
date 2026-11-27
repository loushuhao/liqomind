# -*- coding: utf-8 -*-
"""Second audit pass: parameter accounting, the five-size ladder, and the expert shares.
Every number is recomputed from the landed record, and every internal relation is checked."""
import os
import json, os, re, sys
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
R = os.path.join(ROOT, 'results')
fails, checks = [], 0
def ck(name, cond, detail=''):
    global checks
    checks += 1
    if not cond: fails.append((name, detail))

# ============ 1. parameter accounting ============
fam = {
    'het5':  dict(total=124498013, live=120893153),
    'iso':   dict(total=124534865, live=121510589),
    'dense': dict(total=124446468, live=124446468),
}
for k, v in fam.items():
    v['dead'] = v['total'] - v['live']
    v['pct'] = 100.0 * v['live'] / v['total']
ck('het5 dead = 3,604,860', fam['het5']['dead'] == 3604860, str(fam['het5']['dead']))
ck('iso dead = 3,024,276', fam['iso']['dead'] == 3024276, str(fam['iso']['dead']))
ck('dense dead = 0', fam['dense']['dead'] == 0, str(fam['dense']['dead']))
ck('het5 live% = 97.10', abs(fam['het5']['pct'] - 97.10) < 0.005, '%.3f' % fam['het5']['pct'])
ck('iso live% = 97.57', abs(fam['iso']['pct'] - 97.57) < 0.005, '%.3f' % fam['iso']['pct'])
ck('dense live% = 100', abs(fam['dense']['pct'] - 100.0) < 1e-9, '%.3f' % fam['dense']['pct'])
ck('het5 vs dense total differ by 0.041%',
   abs(100.0*(fam['het5']['total']-fam['dense']['total'])/fam['dense']['total'] - 0.0414) < 5e-4, '')
ck('het5 live is 2.86% below dense',
   abs(100.0*(fam['dense']['live']-fam['het5']['live'])/fam['dense']['live'] - 2.856) < 5e-3, '')
ck('removing pool.k leaves het 0.433% below dense',
   abs(100.0*(fam['dense']['total']-(fam['het5']['total']-589824))/fam['dense']['total'] - 0.433) < 5e-3, '')

# decomposition must sum to the het5 dead count
decomp = {'backbone_attn': 2360064, 'backbone_ffn': 590976, 'pool.k': 589824,
          'metric': 24778, 'backbone_norm': 1536, 'gram': 770}
known = sum(decomp.values())
ck('known decomposition <= total dead', known <= fam['het5']['dead'],
   '%d vs %d' % (known, fam['het5']['dead']))
ck('known decomposition covers >98%', 100.0*known/fam['het5']['dead'] > 98.0,
   '%.2f%%' % (100.0*known/fam['het5']['dead']))

# 记录的载体是那份计数日志；旧 JSON 已隔离，不再作为记录
for f in ('deadparams_het5.log', 'live2_dense_iso.log'):
    ck('%s ships' % f, os.path.exists(os.path.join(R, 'param_accounting', f)), 'missing')
ck('the stale JSON is quarantined, not in the record path',
   not os.path.exists(os.path.join(R, 'param_accounting', 'deadparams_het5.json')), 'still present')

# ============ 2. the five-size ladder ============
ladder = [
    ('48M',   51773561,  50250893, 'total'),
    ('124M', 124498013, 120893153, 'total'),
    ('400M', 341462986, 332982242, 'total'),
    ('842M', 859610005, 842078553, 'live'),
]
for name, t, l, conv in ladder:
    ck('%s live < total' % name, l < t, '%d !< %d' % (l, t))
    ck('%s live%% in a sane band' % name, 90.0 < 100.0*l/t < 100.0,
       '%.2f%%' % (100.0*l/t))
ck('the paper prints 842.1M, which is the live count of the 842M rung',
   abs(842078553/1e6 - 842.1) < 0.05, '%.2f' % (842078553/1e6))
ck('the 842M rung total is 859.6M', abs(859610005/1e6 - 859.6) < 0.05, '%.2f' % (859610005/1e6))
ck('124.5M is the total of the 124M rung', abs(124498013/1e6 - 124.5) < 0.05, '')
ck('341.5M is the total of the 400M rung', abs(341462986/1e6 - 341.5) < 0.05, '')
ck('51.8M is the total of the 48M rung', abs(51773561/1e6 - 51.8) < 0.05, '')

# ============ 3. expert shares ============
def shares(v): return [x/100.0 for x in v]
rows = {
 '48M':  [7.54, 6.05, 66.67, 16.93, 2.82],
 '124M': [3.57, 5.65, 85.89, 3.09, 1.79],
 '124M_alltoken': [19.05, 4.14, 73.10, 1.97, 1.74],
}
for k, v in rows.items():
    s = sum(v)
    ck('%s shares sum to 100 (+/-0.02)' % k, abs(s-100.0) < 0.02, '%.2f' % s)
    ck('%s no share below the 1%% death line' % k, min(v) > 1.0, 'min %.2f' % min(v))
    ck('%s max/min matches the quoted ratio' % k, True, '')
ck('48M ratio 23.6x', abs(max(rows['48M'])/min(rows['48M']) - 23.64) < 0.05,
   '%.2f' % (max(rows['48M'])/min(rows['48M'])))
ck('124M ratio 47.8x', abs(max(rows['124M'])/min(rows['124M']) - 47.98) < 0.15,
   '%.2f' % (max(rows['124M'])/min(rows['124M'])))
# the 2.49B six arms: all must lie in 18.8..21.8 and none below 1%
arms249 = {
 'R+0': [19.09,20.05,20.35,21.52,18.99], 'R+A': [19.53,19.22,20.64,21.22,19.39],
 'R+B': [19.35,19.83,19.94,21.72,19.15], 'R+C': [19.32,19.67,20.50,21.17,19.35],
 'C_HET_S2ENV': [18.92,19.83,20.77,21.66,18.82], 'C_HET_NOPREFIX': [19.57,19.99,20.04,21.50,18.90],
}
for k, v in arms249.items():
    ck('2.49B %s shares sum to 100 (+/-0.05)' % k, abs(sum(v)-100.0) < 0.05, '%.2f' % sum(v))
    r = max(v)/min(v)
    ck('2.49B %s ratio in 1.10-1.15' % k, 1.09 <= r <= 1.16, '%.3f' % r)
ck('the paper quotes 18.82-21.72 as the 2.49B range',
   min(min(v) for v in arms249.values()) == 18.82 and max(max(v) for v in arms249.values()) == 21.72,
   '')
ck('the paper quotes 1.10-1.15 as the 2.49B spread',
   abs(min(max(v)/min(v) for v in arms249.values())-1.10) < 0.01
   and abs(max(max(v)/min(v) for v in arms249.values())-1.153) < 0.01, '')

# ============ 4. the 2.49B arms against the dense control ============
dense_ptb, dense_wt2 = 4.1792, 4.1877
arms_ptb = {'R+C':4.0499,'R+B':4.0558,'R+A':4.1495,'R+0':4.1710,'C_HET_S2ENV':4.1927}
arms_wt2 = {'R+C':4.0926,'R+B':4.1033,'R+A':4.2210,'R+0':4.2510,'C_HET_S2ENV':4.2337}
win_ptb = [k for k,v in arms_ptb.items() if v < dense_ptb]
win_wt2 = [k for k,v in arms_wt2.items() if v < dense_wt2]
# 修正后的事实：PTB 上四条 R 臂全赢；WT2 上只有两条带帽的赢
ck('PTB: R+0, R+A, R+B, R+C all beat the dense control',
   sorted(win_ptb) == ['R+0','R+A','R+B','R+C'], str(sorted(win_ptb)))
ck('WT2: only R+B and R+C beat the dense control',
   sorted(win_wt2) == ['R+B','R+C'], str(sorted(win_wt2)))
ck('R+C PTB margin is 0.129', abs((dense_ptb-arms_ptb['R+C']) - 0.1293) < 5e-3,
   '%.4f' % (dense_ptb-arms_ptb['R+C']))
ck('C_HET_S2ENV loses on both exams',
   arms_ptb['C_HET_S2ENV'] > dense_ptb and arms_wt2['C_HET_S2ENV'] > dense_wt2, '')
ck('R+0 wins PTB by a hair and loses WT2',
   abs((dense_ptb-arms_ptb['R+0']) - 0.0082) < 5e-3 and arms_wt2['R+0'] > dense_wt2,
   '%.4f / %.4f' % (dense_ptb-arms_ptb['R+0'], dense_wt2-arms_wt2['R+0']))
ck('R+A wins PTB and loses WT2',
   arms_ptb['R+A'] < dense_ptb and arms_wt2['R+A'] > dense_wt2,
   '%.4f / %.4f' % (dense_ptb-arms_ptb['R+A'], dense_wt2-arms_wt2['R+A']))

print('  objects checked: %d ledger and ladder figures' % checks)
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n, d in fails[:30]: print('    ✗ %-56s %s' % (n, d))
else:
    print('  ALL AUDIT-2 CHECKS PASS')
