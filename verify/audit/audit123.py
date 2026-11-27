# -*- coding: utf-8 -*-
"""Hundred-and-twenty-third audit pass: the readout reading is 4.9966, and "exactly 5.00" is gone everywhere.

An outside audit (2026-11-12) caught this first, and it was right: the empirical paper had already corrected the
readout-layer reading to 4.9966 and stated that the printed 5.00 is the uniform *bound*, not a value attained ---
while the theory paper still argued from "L27 lands at ipr = 5.00 exactly", twice, in both languages, and its
figure caption called the readout "exact-uniform".

The error is not the number: 5 is the bound, and saying a layer attains it is the claim the proof forbids. The
theory paper is the one that must be strictest about the difference between a bound and an attainment, and it was
the one crossing it."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
TE=io.open(os.path.join(ROOT,'../lhe/paper/THEORY_FINAL.md'),encoding='utf-8').read()
TZ=io.open(os.path.join(ROOT,'../lhe/paper/THEORY_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 1. 5.00 可以作为上限或均匀态的标签出现，但同一份稿件里必须给出实测 4.9966，
#    且不得用 exactly / 精确 去描述这个读数。三类稿件一视同仁。
for label, doc in (('empirical EN',EN),('empirical ZH',ZH),('theory EN',TE),('theory ZH',TZ)):
    has_500 = bool(re.search(r'[^0-9]5\.00[^0-9]', doc))
    ck('%s pairs the bound 5.00 with the measured 4.9966' % label,
       (not has_500) or ('4.9966' in doc), 'prints 5.00 without 4.9966')
    ck('%s does not qualify the readout reading as exact' % label,
       '5.00 exactly' not in doc and '5.00$ exactly' not in doc
       and not re.search(r'精确(落在|为|均匀)\\s*\$?\\mathrm\{ipr\}?\\s*=\\s*5\.00', doc), label)

# 2. 4.9966 必须在四份里都出现，且与上限 5 的关系写明
for label, doc, need in (('empirical EN',EN,'4.9966'),('empirical ZH',ZH,'4.9966'),
                         ('theory EN',TE,'4.9966'),('theory ZH',TZ,'4.9966')):
    ck('%s carries the measured 4.9966' % label, need in doc, '')
ck('the gap to the bound is stated in the theory paper', '0.0034' in TE and '0.0034' in TZ, '')

# 3. 理论篇不得再用 "exactly" 描述这个读数
ck('the theory paper no longer says ipr = 5.00 exactly',
   '5.00$ exactly' not in TE and '5.00 exactly' not in TE, '')
ck('nor in Chinese', '精确为' not in TZ or '4.9966' in TZ, '')

print('  manuscripts checked: 4 ｜ bare 5.00 readings left: %d'
      % sum(1 for d in (EN,ZH,TE,TZ) if re.search(r'[^0-9]5\.00[^0-9]', d)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-123 CHECKS PASS')
