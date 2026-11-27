# -*- coding: utf-8 -*-
"""Thirty-second audit pass: the numbers the two papers exchange.

When one paper quotes a number from the other, that number must still be in the other paper, and it
must be the one the other paper's own decomposition supports. This pass re-derives the shared numbers
from the arms' terminal cross-entropies rather than trusting either manuscript."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
GH=os.path.dirname(ROOT); LHE=os.path.join(GH,'lhe')
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# ---------- 1. re-derive the three-way decomposition from the arm readings ----------
S2, S1, G1 = 3.688281, 3.808645, 3.974068
g_het   = round(S1-S2, 4)
g_arch  = round(G1-S1, 4)
g_total = round(G1-S2, 4)
ck('the heterogeneity gap re-derives to 0.1204', g_het == 0.1204, '%.4f' % g_het)
ck('the architecture gap re-derives to 0.1654', g_arch == 0.1654, '%.4f' % g_arch)
ck('the total gap re-derives to 0.2858', g_total == 0.2858, '%.4f' % g_total)
share_het = round(100.0*g_het/g_total)
share_arch = 100 - share_het
ck('heterogeneity is 42% of the total', share_het == 42, '%d%%' % share_het)
ck('the architecture is the remaining 58%', share_arch == 58, '%d%%' % share_arch)

# ---------- 2. both manuscripts must print those exact values ----------
for v in ('0.1204','0.1654','0.2858'):
    ck('the empirical paper prints %s' % v, v in EN, 'missing')
for v in ('3.688281','3.808645','3.974068'):
    ck('the empirical paper prints the arm reading %s' % v, v in EN, 'missing')

# ---------- 3. the theory paper's quotation of the same fact ----------
THE=os.path.join(LHE,'paper/THEORY_FINAL.md'); THEZ=os.path.join(LHE,'paper/THEORY_ZH.md')
if os.path.exists(THE):
    T=io.open(THE,encoding='utf-8').read(); TZ=io.open(THEZ,encoding='utf-8').read()
    ck('the theory paper quotes the heterogeneity gap', '0.1204' in T, 'missing')
    ck('the theory paper quotes the 42% share', '42%' in T, 'missing')
    ck('the Chinese theory quotes both', ('0.1204' in TZ) and ('42%' in TZ), 'missing')
    # and it must point at the section that holds the decomposition
    ck('the theory paper cites §4.3.2 for it', "§4.3.2" in T, 'missing')
    ck('the Chinese theory cites §4.3.2 for it', "§4.3.2" in TZ, 'missing')

# ---------- 4. the two empirical copies agree on the decomposition row ----------
for v in ('0.1204','0.1654','0.2858'):
    ck('the Chinese empirical paper prints %s' % v, v in ZH, 'missing')

# ---------- 5. the implementation-count caveat is stated wherever the five atoms appear ----------
ck('the theory paper says five is an implementation choice',
   re.search(r"Five operators is this implementation's choice", T) is not None, 'not stated')
ck('the Chinese theory says the same',
   re.search(r'五个算子是本实现的取法', TZ) is not None, 'not stated')
ck('the empirical paper carries the N-in-general caveat',
   re.search(r"Five is this implementation's choice", EN) is not None, 'not stated')

print('  checks run: %d' % checks)
print('  decomposition: %.4f (42%%) + %.4f (58%%) = %.4f' % (g_het, g_arch, g_total))
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-32 CHECKS PASS')
