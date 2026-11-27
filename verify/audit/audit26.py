# -*- coding: utf-8 -*-
"""Twenty-sixth audit pass: a limitation that has quietly become false.

Every "we have not done X" is paired with a test for *evidence that X has now been done*. A pair
that fires in both directions is a stale honesty statement, which is worse than an inflated claim
because it reads as candour."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# (label, "still says it is not done", "evidence that it was done")
PAIRS = [
 ('the size-law re-fit',
  r'(re-?fit[^.]{0,80}(not (been )?(run|done)|尚未|未做|未完成))',
  r'b = 0\.391 to b = 0\.389'),
 ('a second seed at the 2.49B rung',
  r'(two more seeds[^.]{0,90}(not|未))',
  r'(seed ?43|seed ?44|s43|s44)\b.*0\.7\d{3}'),
 ('training above 842M',
  r'(((scale|beyond|above)[^.]{0,40}(842M|1B|2B))[^.]{0,60}(not (been )?run|未跑|没有跑))',
  r'(1B|2B)[^.]{0,40}(reported|measured|table|result)'),
 ('a cross-budget BLiMP comparison',
  r'No cross-budget BLiMP comparison',
  r'Nothing'),   # 只要出现了两个不同预算的 BLiMP 宏平均，就算做了；下面单独判
 ('the third exam',
  r'(third exam[^.]{0,40}(not run|specified and not run)|第三个考试[^。]{0,20}(没有跑|未跑))',
  r'(third exam|第三个考试)[^.]{0,80}\d\.\d{3}'),
 ('the guardrail-removal ablation',
  r'(did not run the ablation[^.]{0,80}(remove|them))',
  r'(ablation[^.]{0,60}(remov|without)[^.]{0,60}(guardrail|_STUVOL|_PYR))'),
]
for label, neg, pos in PAIRS:
    has_neg = bool(re.search(neg, EN, re.I) or (re.search(r'[\u4e00-\u9fff]', neg) and re.search(neg, ZH)))
    has_pos = bool(re.search(pos, EN)) if pos != 'Nothing' else False
    ck('the limitation on %s still holds' % label, not (has_neg and has_pos),
       'says not done AND shows it done')

# the cross-budget claim needs a different test: count how many distinct budgets the BLiMP numbers
# are reported at, by checking whether any 0.7xxx arm value is attributed to a budget other than 2.49B
budgets=set(re.findall(r'BLiMP[^.]{0,120}?(2\.49B|452\.8M|754\.9M|1\.08B|152,000)', EN))
ck('BLiMP is reported at one budget only', len(budgets)<=1,
   'budgets found near BLiMP: %s' % sorted(budgets))

# every limitation item in §6.6 must still be a live claim: search for the keyword of each item and
# require that the paper does not elsewhere give the answer
ITEMS = {
 '(i) beyond 842M':      r'hold[s]? at scales beyond 842M',
 '(ii) models outside this family': r'(non-EHE architectures|models outside this architecture family)',
 '(iii) beyond 1,000 steps': r'beyond 1,000-step',   # 千位分隔符已按全文约定统一
 '(iv) tf=0.35 universal': r'tf=0\.35 attractor is universal',
 '(v) one-mechanism':    r'attributable to any one mechanism',
 '(vi) protocol cost fixed': r"protocol's cost is a fixed number|cost is a fixed number",
}
for label, pat in ITEMS.items():
    ck('the scope item %s is still stated' % label, re.search(pat, EN, re.I) is not None, 'missing from §6.6')

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-26 CHECKS PASS')
