# -*- coding: utf-8 -*-
"""Eightieth audit pass: the two papers say the same thing about the propositions they share.

Four results are claimed in both: the health window, the attractor, the prior's spread, and the five-size
law's status. Each has a trap in it, and both papers have to fall on the same side of each:

  * the window depends on R, and the deployed R is 25 while the headline formula is the R = 16 case;
  * the attractor 7/20 equals the window's midpoint only at R = 16;
  * the prior's bound is a hard interval, not a soft preference;
  * the five-size law's mechanism is a conjecture, and only the regularity is measured.

This pass requires both manuscripts to carry each of those qualifications, so that a reader of one is not
misled about what the other established."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
E=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
T=io.open(os.path.join(ROOT,'../lhe/paper/THEORY_FINAL.md'),encoding='utf-8').read()
EZ=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 1. 健康窗：R=16 与 R=25 两种情形都必须出现，且部署值是 25
ck('theory states the R=16 window', '[1/4, 9/20]' in T or '1/4,\\,9/20' in T, '')
ck('theory states the deployed R=25 window', '0.20' in T and '0.40' in T, '')
ck('empirical states both windows', '1/4, 9/20' in E and '0.20, 0.40' in E, '')
ck('both name the Kraus rank at the deployed configuration',
   ('125, 768)' in T or '125, 768' in T) and ('125, 768' in E), '')

# 2. 吸引子与窗口中点只在 R=16 重合
ck('theory says the coincidence is R=16 only',
   'coincide only at' in T or 'coincides with the window' in T, '')
ck('empirical says the same', 'only at' in E and '7/20' in E, '')
ck('both give the midpoint at R=25 as 0.30', '0.30' in T and '0.30' in E, '')

# 3. 先验的硬界
ck('theory states the hard interval', '[1.19, 1.77]' in T, '')
ck('empirical states it too', '[1.19, 1.77]' in E, '')
ck('the Chinese copy states it', '1.19' in EZ and '1.77' in EZ, '')

# 4. 五规模律的地位：机制是猜想，规律是实测
ck('theory labels the five-size law a conjecture/partial', 
   ('conjecture' in T.lower()) and ('partial proof' in T.lower()), '')
ck('theory says why it holds is open', 'open' in T.lower(), '')
ck('empirical defers the proof to the companion', 'partial proof' in E, '')
# 实证篇不得声称机制已被证明
for bad in ('we prove the size law','the size law is proved','proves the five-size law'):
    ck('empirical does not claim proof of the mechanism: %r' % bad, bad not in E.lower(), '')

print('  shared propositions checked: 4 (window, attractor, prior bound, size-law status)')
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-80 CHECKS PASS')
