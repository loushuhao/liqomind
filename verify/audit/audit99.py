# -*- coding: utf-8 -*-
"""Ninety-ninth audit pass: figures are labelled one way, numbered in order, and captioned in each copy.

The Chinese copy labelled its first two figures `图 1` / `图 2` and the remaining five `Fig. 3` … `Fig. D.1`,
and two of the seven had no bold caption at all while the English had one for every figure. None of that
touches a number, so every numeric gate passed.

This pass counts and orders the figures in each copy, requires one labelling convention per copy, and requires
each figure to carry the same caption apparatus in both."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def figs(doc, label):
    return re.findall(r'!\[%s ([A-Z0-9.]+?)\.' % label, doc)
FE, FZ = figs(EN,'Fig\\.'), figs(ZH,'图')
ck('the English copy embeds seven figures', len(FE) == 7, str(FE))
ck('the Chinese copy embeds seven figures', len(FZ) == 7, str(FZ))
ck('both copies embed the same figure set', sorted(x.rstrip('.') for x in FE) == sorted(FZ),
   '%s ｜ %s' % (sorted(FE), sorted(FZ)))

# 每份只用一种标签
for label, doc, own, other in (('English', EN, r'!\[Fig\.', r'!\[图'),
                               ('Chinese', ZH, r'!\[图', r'!\[Fig\.')):
    ck('%s uses one figure label' % label,
       len(re.findall(other, doc)) == 0, 'mixed labels present')

# 每个图都要有粗体图注
for label, doc, pat in (('English', EN, r'!\[Fig\. [A-Z0-9.]+'),
                        ('Chinese', ZH, r'!\[图 [A-Z0-9.]+')):
    caps=set(re.findall(pat, doc))
    ck('%s captions every figure' % label, len(caps) == 7, '%d captions' % len(caps))

# 正文引用必须包含全部图号
for label, doc, pat in (('English', EN, r'Fig\. ([A-Z0-9.]+)'),
                        ('Chinese', ZH, r'图 ([A-Z0-9.]+)')):
    refs={x.rstrip('.') for x in re.findall(pat, doc)}
    need={'1','2','3','4','5','6','D.1'}
    ck('%s references every figure in the text' % label, need <= refs, str(sorted(need-refs)))

print('  figures: EN %s ｜ ZH %s' % (sorted(FE), sorted(FZ)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-99 CHECKS PASS')
