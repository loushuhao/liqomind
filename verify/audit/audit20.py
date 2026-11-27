# -*- coding: utf-8 -*-
"""Twentieth audit pass: the numbers in the abstract and conclusion.

Every quantitative claim in the abstract and the conclusion must appear in the body with the same
value, and the body must say which protocol produced it."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 摘要：一级标题之后、第一个 ## 之前
_start = EN.find('\n\n', EN.find('\n')) + 2 if EN.startswith('# ') else 0
abs_end=EN.find('\n## ', _start)
ABS=EN[_start:abs_end] if abs_end>0 else EN[_start:_start+5000]
# 结论：## 6. Conclusion 到下一个 ##
m=re.search(r'(?m)^## 6\. Conclusion\n(.*?)(?=\n## )', EN, re.S)
CON=m.group(1) if m else ''
ck('the paper has a conclusion section', bool(CON), 'not found')

# 1. 摘要里的每个 2 位以上小数必须在正文出现
nums=set(re.findall(r'(?<![\d.])\d+\.\d{2,4}(?![\d])', ABS))
missing=[n for n in sorted(nums) if EN.count(n) < 2]
ck('every abstract number reappears in the body', not missing,
   '%d not repeated: %s' % (len(missing), missing[:6]))
print('  abstract numbers: %d ｜ repeated in body: %d' % (len(nums), len(nums)-len(missing)))

# 2. 摘要里的每个 nats 声称必须在正文有协议上下文
# 摘要里的每个 nats 声称：数值（含 A--B 区间）必须在正文某处有协议上下文
RANGE=re.compile(r'(\d+\.\d+)\s*(?:--|\u2013)\s*(\d+\.\d+)\s*nats')
SINGLE=re.compile(r'(?<![\d.\u2212-])(\d+\.\d+)\s*nats')
probes=[m.group(1) for m in RANGE.finditer(ABS)] + [m.group(1) for m in SINGLE.finditer(ABS)]
for v in sorted(set(probes)):
    hits=[m.start() for m in re.finditer(re.escape(v), EN)]
    ok=any(re.search(r'dyn[0-3]|protocol|prefix|as it was trained|matched',
                     EN[max(0,i-400):i+400], re.I) for i in hits)
    ck('the abstract margin %s has protocol context somewhere' % v, ok,
       'no protocol within 400 chars of %d occurrence(s)' % len(hits))

# 3. 结论里不得出现正文没有的新数
con_nums=set(re.findall(r'\b\d+\.\d{2,4}\b', CON))
_BODY=EN[:EN.find('## 6. Conclusion')]
# 结论可以引用附录里的数，前提是同一行点出是哪个附录；否则就要求它在正文里出现过
_allowed=set()
for m in re.finditer(r'Appendix', CON):
    _allowed |= set(re.findall(r'\b\d+\.\d{2,4}\b', CON[max(0,m.start()-320):m.start()+320]))
new_in_con=[n for n in sorted(con_nums) if n not in _BODY and n not in _allowed]
ck('the conclusion introduces no number absent from the body or from a cited appendix',
   not new_in_con, '%s' % new_in_con[:5])

# 4. 中英摘要必须给出同一批数字
m2=re.search(r'(?m)^## .*?\n', ZH)
_zs = ZH.find('\n\n', ZH.find('\n')) + 2 if ZH.startswith('# ') else 0
zh_abs=ZH[_zs:ZH.find('\n## ', _zs)] if ZH.find('\n## ', _zs)>0 else ZH[_zs:_zs+5000]
en_abs_nums=set(re.findall(r'(?<![\d.])\d+\.\d{2,4}(?![\d])', ABS))
zh_abs_nums=set(re.findall(r'(?<![\d.])\d+\.\d{2,4}(?![\d])', zh_abs))
ck('the two abstracts carry the same numbers', not (en_abs_nums ^ zh_abs_nums),
   'EN-only %s ｜ ZH-only %s' % (sorted(en_abs_nums-zh_abs_nums)[:4], sorted(zh_abs_nums-en_abs_nums)[:4]))
ck('the abstracts are substantively the same length',
   0.9 <= len(zh_abs)/max(len(ABS.split())*1.6,1) <= 2.2,
   'EN %d words ｜ ZH %d chars' % (len(ABS.split()), len(zh_abs)))

# 5. 摘要必须给出至少一个效应量与一个协议
ck('the abstract states an effect size', re.search(r'\d+\.\d+\s*nats', ABS) is not None, '')
ck('the abstract names a protocol', re.search(r'dyn[0-3]|prefix|protocol', ABS, re.I) is not None, '')

# 声明类文字不得落在摘要内（本轮踩过：中文声明被插进了摘要）
for label, txt in (('EN', EN), ('ZH', ZH)):
    ab_end = txt.find('\n## ', 10)
    for marker in ('A formalism, not a platform', '这是形式，不是平台',
                   'MoE uses routing to save compute', 'MoE 用路由去省算力'):
        pos = txt.find(marker)
        if pos > 0:
            ck('%s %r sits in the body, not the abstract' % (label, marker[:20]), pos > ab_end,
               'at %d, abstract ends %d' % (pos, ab_end))

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-20 CHECKS PASS')
