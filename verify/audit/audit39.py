# -*- coding: utf-8 -*-
"""Thirty-ninth audit pass: the Chinese copy is a copy, and the English manuscript is authoritative.

English is the primary manuscript; the Chinese file is a derivative of it. So the direction of the
check is not symmetric: a measurement may exist in English and be expressed in words in Chinese, but the
Chinese copy may not carry a measurement the English does not have --- that is reach into new content,
not a translation. The allowlist below records the English-only values that the Chinese deliberately
renders in words, and it is re-validated on every run so it cannot quietly grow."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def nums(t):
    t=re.sub(r'`[^`]*`','',t)          # 代码片段里的数字不算正文测量值
    return set(re.findall(r'(?<![\d.])\d+\.\d{3,}(?![\d])', t))

A, B = nums(EN), nums(ZH)
only_en, only_zh = A - B, B - A
ck('the Chinese copy adds no measurement the English manuscript lacks', not only_zh, str(sorted(only_zh)))
# 英文独有是允许的：中文可以用"约 0.02""九成八"之类的写法表达同一个量，
# 但每一项都必须在允许清单里，否则就是中文漏了一处测量
# 0.022 与 9.8433 原先英语独有（中文用别的写法）；补上 §3.7 的实现方差段后两份都有，
# 因此从允许清单移除——本门禁的第二条检查正是为此而设。
# 0.266 已在中文本轮补入（BLiMP 的 0.266 下降对照），故允许清单清空。
ALLOW_EN_ONLY = set()
unexplained = sorted(only_en - ALLOW_EN_ONLY)
ck('every English-only number is a reviewed translation choice', not unexplained, str(unexplained))
print('  objects checked: %d English-only ｜ %d Chinese-only' % (len(only_en), len(only_zh)))
print('  EN-only: %s ｜ ZH-only: %s' % (sorted(only_en), sorted(only_zh)))

# 允许清单本身要仍然成立：那三个数确实还在英文里、确实不在中文里
for v in sorted(ALLOW_EN_ONLY):
    ck('allowlisted %s is still English-only' % v, (v in A) and (v not in B), 'changed; review it')

# 反过来，中文里的每个三位小数也都该在英文里（上面已查）；这里再确认规模相称
ck('the two copies carry a comparable number of measurements', abs(len(A)-len(B)) <= 6,
   'EN %d ｜ ZH %d' % (len(A), len(B)))

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-39 CHECKS PASS')
