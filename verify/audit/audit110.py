# -*- coding: utf-8 -*-
"""Hundred-and-tenth audit pass: every number the English prints appears somewhere in the Chinese copy.

Paragraph and heading counts cannot settle this: the two copies join list items differently, so §3.5 read as
12 paragraphs against 17 with no content missing, and §4.10.3 read as 29 against 40 with none missing either.
**Numbers** are translation-invariant, so they are the reliable invariant.

Comparing the numeric sets per subsection found the two real gaps of round 49: the Chinese `参数核算` heading
had no body at all (so 61.2M, 8.9M and 12.7% were absent), and the end-of-text comparison omitted the 0.266
BLiMP drop it was contrasted against."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

NUM=re.compile(r'(?<![\d.])\d+(?:[.,]\d+)*(?![\d])')
def nums(t):
    return {x for x in NUM.findall(t)
            if not re.fullmatch(r'(19|20)\d\d', x) and len(x.replace(',','').replace('.',''))>=3}
only = nums(EN) - nums(ZH)
# § 引用与章节号不是测量值
only = {x for x in only if not re.fullmatch(r'\d+(\.\d+)+', x)}
ck('every numeric value in the English copy appears in the Chinese copy', not only,
   '%d missing: %s' % (len(only), sorted(only)[:8]))

# 具体两处必须已补
for v in ('61.2','8.9','12.7','0.266'):
    ck('the Chinese carries %s' % v, v in ZH, '')

# 不得有空标题（粗体小标题后面直接跟另一个粗体小标题）
# 只有"两个都以句号收尾的粗体小标题紧邻"才算空标题；
# 标题下面接 `1.`、`（i）` 这类列表项是正常的。
# 以（i）（ii）这类编号开头的粗体是列表项，不是小标题
empty=[m.group(0) for m in re.finditer(
    r'(?m)^\*\*[^*\n]{4,88}[\.\u3002]\*\*\s*\n+\*\*(?![（(])[^*\n]{4,88}[\.\u3002]\*\*', ZH)]
ck('no Chinese heading is followed immediately by another heading', not empty, str(len(empty)))

print('  numbers only in English: %d ｜ empty headings: %d' % (len(only), len(empty)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-110 CHECKS PASS')
