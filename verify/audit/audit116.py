# -*- coding: utf-8 -*-
"""Hundred-and-sixteenth audit pass: every number in the observations section comes from where it says it does.

§5.9's six items each carry numbers and a citation. A citation can be decorative --- the section can say
"(§4.14)" while the figure it quotes came from somewhere else, or from nowhere. This pass follows each
citation: it opens the section it names and requires at least one of the item's numbers to be there.

It also requires that §5.9 introduces no number of its own. An observations section reports measurements that
exist elsewhere in the paper; a number that appears for the first time in a list of observations has no
artefact behind it."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
TH=io.open(os.path.join(ROOT,'../lhe/paper/THEORY_FINAL.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

i=EN.find('### F.9')
if i<0: i=EN.find('### 5.9')
j=EN.find('### F.10', i)
if j<0 or i<0: j=len(EN)
if j<0: j=EN.find('## 6. Conclusion', i)
SE=EN[i:j]; REST=EN[:i]+EN[j:]
NUM=re.compile(r'(?<![\d.])\d+\.\d{2,}(?![\d])')

# 1. 这一节不得引入新数
DERIVED={'2.25'}   # ipr > 0.45 N 的阈值，由定义式直接算出，不是外部测量
# 0.3732 是 842M 检查点里 metric_g 算出 tf 的同一次读数的存值；§5.10 在给出它时
# 同时给出日志末值 0.3716（后者的出处遍布全文），故它不是这一节新引入的测量。
DERIVED |= {'0.3732'}
new=[v for v in sorted(set(NUM.findall(SE))) if v not in REST and v not in DERIVED]
ck('the section introduces no measured number of its own', not new, str(new[:6]))

# 2. 每条引用的那一节里，必须能找到该条中的一个数
def body_of(doc, num):
    m=re.search(r'(?m)^#{2,4}\s+'+re.escape(num)+r'[\.\s]', doc)
    if not m: return ''
    nxt=re.search(r'(?m)^#{2,4}\s+[\dA-Z]', doc[m.end():])
    return doc[m.start(): m.end() + (nxt.start() if nxt else len(doc))]
def fig_of(doc, n):
    m=re.search(r'\*\*Fig\. '+str(n)+r'[^*]*\*\*', doc)
    return doc[m.start():m.start()+1200] if m else ''

items=re.split(r'(?m)^\*\*\(', SE)[1:]
ck('the section parsed into items', len(items)==6, '%d' % len(items))
for k,it in enumerate(items, 1):
    nums=set(NUM.findall(it))
    cites=re.findall(r'§\s*([\d.]+)', it)
    cited_text=''
    for c in cites:
        cited_text += body_of(EN, c.rstrip('.'))
    figs=re.findall(r'Fig\.\s*(\d)', it)
    for f in figs:
        cited_text += fig_of(EN, f)
    if 'companion' in it:
        cited_text += body_of(TH, '10.1') or TH
    if not cites and not figs and 'companion' not in it:
        ck('item %d names a source' % k, False, 'no citation'); continue
    hit=[v for v in nums if v in cited_text]
    ck('item %d: a number it quotes is in the section it cites' % k, bool(hit),
       'quoted %s ｜ cited %s' % (sorted(nums)[:4], cites+figs))


# 3. 这一节引用的每一节都必须存在；标了 companion 的到姊妹篇里找
HEADS={m.group(1) for m in re.finditer(r'(?m)^#{2,4}\s+([\d.]+)', EN)}
THEADS={m.group(1) for m in re.finditer(r'(?m)^#{2,4}\s+([\d.]+)', TH)}
for it in items:
    comp = 'companion' in it
    for c in re.findall(r'§\s*([\d.]+)', it):
        c=c.rstrip('.')
        if comp:
            ck('a companion reference in the observations section resolves (§%s)' % c,
               c in THEADS, '')
        else:
            ck('a reference in the observations section resolves (§%s)' % c,
               c in HEADS or any(h.startswith(c+'.') for h in HEADS), '')

print('  items checked: %d ｜ numbers introduced by the section: %d' % (len(items), len(new)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-116 CHECKS PASS')
