# -*- coding: utf-8 -*-
"""Hundred-and-fourth audit pass: a symbol is glossed where it is first used.

`ipr` is defined fourteen characters after it first appears, and `t_f` is defined in the same clause that
introduces it. `$R$` was not: it first appeared inside `$1/\\sqrt{R}$` in §1's precision argument and was only
identified 1,376 characters later as "the Kraus rank". A reader who did not already know the paper met an
undefined symbol in the sentence that carries its central contrast.

This pass checks the three symbols the argument leans on, at their first occurrence rather than anywhere."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def first_gloss(doc, use, gloss, window=260):
    i=doc.find(use)
    if i<0: return None
    return gloss in doc[max(0,i-window):i+window]

for label, doc in (('EN', EN), ('ZH', ZH)):
    ck('%s glosses ipr at first use' % label,
       first_gloss(doc, 'ipr', 'inverse participation') or first_gloss(doc,'ipr','逆参与率'), '')
    ck('%s glosses t_f at first use' % label,
       first_gloss(doc, 't_f', 'dispersion of the') or first_gloss(doc,'t_f','离散'), '')

ck('English glosses R at its first use',
   first_gloss(EN, r'$1/\sqrt{R}$', 'Kraus rank', 400), '')
ck('Chinese glosses R at its first use',
   first_gloss(ZH, r'$1/\sqrt{R}$', 'Kraus 秩', 400), '')
# §3.2 是 Heterogeneous experts，整节没有 Kraus/rank/R；Kraus 族在 §3.1.2。
# 这条原先钉的是错节号，等于把错误锁成正确 —— 改成钉正确的那一节。
ck('the gloss names the section that builds it out',
   'built out in §3.1.2' in EN or '§3.1.2 展开' in ZH, '')

print('  symbols checked: ipr, t_f, R (both copies)')
print('  objects checked: %d symbols × 2 copies' % 3)
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-104 CHECKS PASS')
