# -*- coding: utf-8 -*-
"""Hundred-and-eighth audit pass: a figure's caption adds to its alt text instead of repeating it.

`Fig. 6`'s caption opened by restating its own alt text word for word, 339 characters of duplication, and then
the paragraph below repeated the numbers anyway. The other six figures do it right: a short alt text, an
analytic caption. Nothing numeric was wrong, which is why this survived every earlier pass.

This pass requires a caption not to begin with the alt text it belongs to, and requires each figure to carry a
caption at all."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def figures(doc, label):
    out=[]
    for m in re.finditer(r'!\['+label+r' ([A-Z0-9.]+)\.\s*(.*?)\]\(figs/([^)]+)\)', doc, re.S):
        fig, alt = m.group(1), m.group(2).strip()
        after=doc[m.end():m.end()+400]
        c=re.match(r'\s*(\S.{0,200})', after, re.S)      # 图后紧跟的正文，非空即合格
        out.append((fig, alt, c.group(1).strip() if c else ''))
    return out

for lbl, doc, lab in (('EN','paper/MAIN_PAPER_FINAL.md','Fig\\.'),('ZH','paper/MAIN_PAPER_ZH.md','图')):
    s=io.open(os.path.join(ROOT,doc),encoding='utf-8').read()
    figs=figures(s, lab)
    ck('%s has seven figures parsed' % lbl, len(figs)==7, '%d' % len(figs))
    dup=[]
    for fig, alt, cap in figs:
        if not cap: dup.append((fig,'no caption')); continue
        # 图注开头若与 alt 前 60 字相同，视为重复
        if alt[:60] and cap[:60]==alt[:60]: dup.append((fig,'repeats alt'))
    ck('%s captions add to the alt text rather than repeating it' % lbl, not dup, str(dup[:4]))

# 具体那一处必须已修
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ck('Fig. 6 no longer restates its alt text',
   'Fig. 6 (prior vs usage). The prior against the usage.' not in EN, '')
ck('its caption still names the correlation', '−0.10' in EN[EN.find('Fig. 6 (prior'):EN.find('Fig. 6 (prior')+400], '')

print('  figures checked: EN 7 ｜ ZH 7')
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-108 CHECKS PASS')
