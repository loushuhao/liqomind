# -*- coding: utf-8 -*-
"""Tenth audit pass: citations. Every [@key] must exist in the .bib, every .bib entry should be
cited, and the Chinese copy must cite the same set."""
import os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# locate the bib
bib=None
for cand in ('paper/refs.bib','paper/references.bib','refs.bib','paper/MAIN.bib'):
    p=os.path.join(ROOT,cand)
    if os.path.exists(p): bib=p; break
ck('a .bib file ships', bib is not None, 'none found')
if bib:
    B=open(bib,encoding='utf-8').read()
    keys=set(re.findall(r'@\w+\{([^,]+),', B))
    ck('the bib has entries', len(keys)>=10, '%d' % len(keys))
    # 引用写成 [@a, @b, @c] —— 逗号或分号分隔，每个前面带 @
    cited=set(re.findall(r'@([A-Za-z0-9_:.-]+)', EN))
    missing=sorted(cited-keys)
    ck('every cited key exists in the bib', not missing, '%d missing: %s' % (len(missing), missing[:6]))
    uncited=sorted(keys-cited)
    ck('at most 2 bib entries are uncited', len(uncited)<=2, '%d uncited: %s' % (len(uncited), uncited[:5]))
    print('  bib: %d entries, %d cited' % (len(keys), len(cited)))
    # the Chinese copy must cite the same keys
    cited_zh=set(re.findall(r'@([A-Za-z0-9_:.-]+)', ZH))
    only_en=sorted(cited-cited_zh); only_zh=sorted(cited_zh-cited)
    ck('ZH cites every key EN cites', not only_en, '%d missing in ZH: %s' % (len(only_en), only_en[:5]))
    ck('ZH introduces no key EN lacks', not only_zh, '%d extra in ZH: %s' % (len(only_zh), only_zh[:5]))

# DOIs / arXiv ids, if present, must look like DOIs / arXiv ids
for doi in set(re.findall(r'\b(10\.\d{4,9}/[^\s,;}]+)', EN)):
    ck('DOI %s looks well-formed' % doi[:30], re.fullmatch(r'10\.\d{4,9}/[-._;()/:A-Za-z0-9]+', doi) is not None, doi)
for ax in set(re.findall(r'arXiv:\s*(\d{4}\.\d{4,5})', EN)):
    ck('arXiv id %s looks well-formed' % ax, re.fullmatch(r'\d{4}\.\d{4,5}', ax) is not None, ax)

# every year cited in the text must be plausible for a bibliography entry
years=set(re.findall(r'\((?:19|20)\d{2}\)', EN))
ck('citation years are in range', all(1950 <= int(y[1:5]) <= 2026 for y in years),
   str([y for y in years if not (1950 <= int(y[1:5]) <= 2026)]))

# 7. 渲染出来的参考文献表必须覆盖所有被引键，否则 PDF 会出现 undefined citation
def rendered(txt, heads=('## References','## 参考文献')):
    for h in heads:
        if h in txt:
            m=re.search(re.escape(h)+r'\n(.*?)(?=\n## )', txt, re.S)
            if m:
                return set(re.findall(r'<!--\s*([A-Za-z0-9_:-]+)\s*-->', m.group(1)))
    return set()
r_en=rendered(EN); r_zh=rendered(ZH)
ck('the English rendered list carries keys', len(r_en)>=30, '%d' % len(r_en))
ck('the Chinese rendered list carries keys', len(r_zh)>=30, '%d' % len(r_zh))
c_en=set(re.findall(r'@([A-Za-z0-9_:.-]+)', EN))
c_zh=set(re.findall(r'@([A-Za-z0-9_:.-]+)', ZH))
ck('every cited key is in the English rendered list', not (c_en-r_en),
   'missing %d: %s' % (len(c_en-r_en), sorted(c_en-r_en)[:5]))
ck('every cited key is in the Chinese rendered list', not (c_zh-r_zh),
   'missing %d: %s' % (len(c_zh-r_zh), sorted(c_zh-r_zh)[:5]))

# 8. 参考文献表不得吞进附录条目：条目数必须等于 References 段里的编号行数
def n_refs(txt, heads=('## References','## 参考文献')):
    for h in heads:
        if h in txt:
            m=re.search(re.escape(h)+r'\n(.*?)(?=\n## )', txt, re.S)
            if m: return len(re.findall(r'(?m)^\d+\.\s', m.group(1)))
    return 0
for label, txt in (('EN', EN), ('ZH', ZH)):
    n=n_refs(txt); k=len(rendered(txt))
    ck('%s bibliography has one entry per numbered line' % label, n==k,
       'numbered lines %d vs keys %d' % (n, k))

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-56s %s' % (n,d))
else:
    print('  ALL AUDIT-10 CHECKS PASS')
