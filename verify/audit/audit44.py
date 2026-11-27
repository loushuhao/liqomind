# -*- coding: utf-8 -*-
"""Forty-fourth audit pass: appendix references resolve, whatever form the subsection takes.

The empirical appendix labels its first four subsections as bold bullets (`- A.4 Checksums.`) and the
fifth as a heading. A reference checker that only looks at headings therefore reports A.4 as dangling
when it is not. This pass collects both forms before deciding whether a reference resolves."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
GH=os.path.dirname(ROOT)
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def labels(txt, prefix='Appendix'):
    out=set()
    out |= set(re.findall(r'(?m)^#{2,5}\s+(?:Appendix\s+)?([A-Z](?:\.\d+)?)[\.\s]', txt))          # 标题式
    out |= set(re.findall(r'\*\*([A-Z]\.\d+)\s+[^*]{0,40}\*\*', txt))                              # 粗体条目式
    for top in re.findall(r'(?m)^#{2,5}\s+Appendix\s+([A-Z])[\.\s]', txt):
        out.add(top)
    return out

# ---------- 1. every reference resolves ----------
E_LABELS = labels(EN)
refs = set(re.findall(r'Appendix\s+([A-Z](?:\.\d+)?)', EN))
# 指向姊妹论文的附录不在本篇解析，单独在第 3 组里查
comp_refs = set(re.findall(r"companion(?: theory)? paper'?s?\s+Appendix\s+([A-Z](?:\.\d+)?)", EN))
dangling = sorted(r for r in refs - comp_refs if r not in E_LABELS)
ck('every appendix reference resolves', not dangling, str(dangling))
print('  appendix labels: %s' % sorted(E_LABELS))
print('  appendix refs:   %s' % sorted(refs))

# ---------- 2. the bold-bullet subsections are really there ----------
for sub in ('A.1','A.2','A.3','A.4'):
    ck('%s exists as a labelled subsection' % sub, sub in E_LABELS, 'missing')

# ---------- 3. a reference into the companion paper resolves there ----------
comp = sorted(set(re.findall(r"companion(?: theory)? paper'?s?\s+Appendix\s+([A-Z])", EN)))
THE=os.path.join(GH,'lhe','paper','THEORY_FINAL.md')
if comp and os.path.exists(THE):
    T=io.open(THE,encoding='utf-8').read()
    T_LABELS=labels(T)
    for a in comp:
        ck('the companion paper really has Appendix %s' % a, a in T_LABELS, str(sorted(T_LABELS)))
    print('  companion appendix refs: %s ｜ present there: %s' % (comp, sorted(T_LABELS)))

# ---------- 4. both copies reference the same appendices ----------
zh_refs = set(re.findall(r'附录\s*([A-Z](?:\.\d+)?)', ZH))
ck('both copies cite the same appendices', refs == zh_refs,
   'EN-only %s ｜ ZH-only %s' % (sorted(refs-zh_refs), sorted(zh_refs-refs)))

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-44 CHECKS PASS')
