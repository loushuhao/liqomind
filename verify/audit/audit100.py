# -*- coding: utf-8 -*-
"""Hundredth audit pass: the Chinese copy is written in Chinese.

Three defects of one kind surfaced in a row: the Chinese copy labelled five figures `Fig. 3` … `Fig. D.1`
while labelling two `图 1` / `图 2`; one italic caption still read `*Fig. D.1.`; and a bold section heading
survived verbatim as `**How to read any dyn0 / dyn1 number in this paper.**` followed immediately by Chinese
prose. Each is a fragment of English left in a translation --- invisible to every gate that reads numbers.

This pass finds sentence-style English bold headings in the Chinese copy, and requires that every table be
introduced by a sentence rather than following another table with only a blank line between."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 1. 句子式英文粗体标题
leftover=[]
for m in re.finditer(r'\*\*([A-Z][^*\n]{10,100})\*\*', ZH):
    t=m.group(1)
    if re.search(r'[A-Za-z]{3}', t) and not re.search(r'[\u4e00-\u9fff]', t) and len(t.split())>=5:
        leftover.append(t[:60])
ck('no sentence-style English heading is left untranslated', not leftover, str(leftover[:4]))

# 2. 图的标签与图注
ck('the Chinese copy uses one figure label', len(re.findall(r'!\[Fig\.', ZH)) == 0, '')
ck('its captions use the same label', len(re.findall(r'\*\*Fig\.', ZH)) == 0, '')
ck('its italic figure captions use it too', len(re.findall(r'\*Fig\.', ZH)) == 0, '')

# 3. 每张表都有引导句（上一非空行不能是另一张表的数据行）
def orphans(doc):
    lines=doc.split('\n'); out=[]
    for i,l in enumerate(lines):
        if l.startswith('|') and i+1<len(lines) and re.match(r'^\|:?[-|: ]+\|$', lines[i+1].strip()):
            k=i-1
            while k>=0 and not lines[k].strip(): k-=1
            lead=lines[k].strip() if k>=0 else ''
            if lead.startswith('|'): out.append(i+1)
    return out
oe, oz = orphans(EN), orphans(ZH)
ck('no English table follows another with only a blank line', not oe, str(oe[:5]))
ck('no Chinese table does either', not oz, str(oz[:5]))

# 4. 两份表格总数一致
def ntables(doc):
    return len(re.findall(r'(?m)^\|:?[-|: ]+\|$', doc))
ck('both copies carry the same number of tables', ntables(EN)==ntables(ZH),
   'EN %d ｜ ZH %d' % (ntables(EN), ntables(ZH)))

print('  tables: EN %d ｜ ZH %d ｜ orphan tables: EN %d ZH %d' % (ntables(EN), ntables(ZH), len(oe), len(oz)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-100 CHECKS PASS')
