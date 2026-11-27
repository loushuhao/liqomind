# -*- coding: utf-8 -*-
"""Hundred-and-thirtieth audit pass: the prose has no splice debris.

Several of this spot check's findings were not wrong numbers but **damaged sentences** — the residue of edits that
removed one thing and left the tail of another. Two examples, both fixed:

    "…for a single epsilon constant are the seven its `[CALIBER-JSON]` line records"
    "…(the S2/S1/G1 arms). 024M tokens)", which is the batch-4 figure stated as if it applied to both."

Neither is findable by reading for meaning — you have to be looking at that paragraph — and no consistency gate
could see them, because both halves were individually well-formed words. What they break is *punctuation*:

  * an unbalanced bracket in a paragraph;
  * an orphaned `)"` or `",` with no opening partner;
  * a sentence that begins with a lowercase fragment joined to a number;
  * a doubled word.

This pass checks those four, on both copies. It is cheap, it is crude, and it found the second example."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

THEORY=os.path.join(ROOT,'..','lhe','paper')
for label,fname in (('English','MAIN_PAPER_FINAL.md'),('Chinese','MAIN_PAPER_ZH.md'),
                    ('Theory-EN','THEORY_FINAL.md'),('Theory-ZH','THEORY_ZH.md')):
    _base = THEORY if fname.startswith('THEORY') else os.path.join(ROOT,'paper')
    T=io.open(os.path.join(_base,fname),encoding='utf-8').read()
    body=T[:T.find('## Appendix A')] if '## Appendix A' in T else T
    paras=[p for p in body.split('\n\n') if p.strip() and not p.lstrip().startswith(('|','#','!'))]

    # 按语言取括号对：中文用全角，英文用半角。中文里的半角括号出现在 $...$ 数学里，不能同尺子量
    if label=='Chinese':
        unbal=[p for p in paras if p.count('（')!=p.count('）')]
        what='full-width parentheses'
    else:
        unbal=[p for p in paras if p.count('(')!=p.count(')')]
        what='parentheses'
    ck('%s: no paragraph has unbalanced %s' % (label, what), not unbal,
       str([' '.join(p.split())[:70] for p in unbal[:2]]))

    orphan=[]
    for p in paras:
        for m in re.finditer(r'\)",|\)"|",\s|）"', p):
            # 合法情形：整段引号成对出现，说明括号在引文里面
            if p.count('"') % 2 == 0 and p.count('"') > 0: continue
            if p.count('“') == p.count('”') and p.count('“') > 0: continue
            orphan.append(' '.join(p[max(0,m.start()-50):m.start()+30].split()))
    ck('%s: no orphaned quote-and-bracket debris' % label, not orphan, str(orphan[:2]))

    frag=[m.group(0) for m in re.finditer(r'(?m)(?<=[.!?] )[a-z]{1,3}\d+[A-Za-z]*\b', body)]
    ck('%s: no sentence starts with a lowercase fragment joined to a number' % label, not frag, str(frag[:3]))

    dbl=[m.group(0) for m in re.finditer(r'\b(\w{3,})\s+\1\b', body, re.I)
         if m.group(1).lower() not in ('that','had','is')]
    ck('%s: no doubled words' % label, not dbl, str(dbl[:3]))

    print('  %-8s paragraphs %d ｜ unbalanced %d ｜ orphan debris %d ｜ fragments %d ｜ doubled %d'
          % (label, len(paras), len(unbal), len(orphan), len(frag), len(dbl)))

# ── 表格与公式的结构完整性 ────────────────────────────────────────────────
# 同一类损伤在表格里表现为"行少一格"、分隔行与表头不等宽；在公式里表现为 $ 不成对或
# \big( 没有 \big)。这些都不是内容问题，是编辑损伤，和句子残骸是同一种东西。
THEORY=os.path.join(ROOT,'..','lhe','paper')
for label,fname in (('English','MAIN_PAPER_FINAL.md'),('Chinese','MAIN_PAPER_ZH.md'),
                    ('Theory-EN','THEORY_FINAL.md'),('Theory-ZH','THEORY_ZH.md')):
    _b2 = THEORY if fname.startswith('THEORY') else os.path.join(ROOT,'paper')
    T=io.open(os.path.join(_b2,fname),encoding='utf-8').read()
    L=T.split('\n')
    ragged=[]; sepdiff=[]
    i=0
    while i<len(L):
        if L[i].lstrip().startswith('|') and i+1<len(L) and re.match(r'^\s*\|[\s:|-]+\|\s*$', L[i+1]):
            ncol=L[i].count('|')-1
            if L[i+1].count('|')-1 != ncol: sepdiff.append(i+2)
            j=i+2
            while j<len(L) and L[j].lstrip().startswith('|'):
                if L[j].count('|')-1 != ncol: ragged.append(j+1)
                j+=1
            i=j
        else: i+=1
    ck('%s: every table row has the header\'s column count' % label, not ragged, str(ragged[:5]))
    ck('%s: every separator row matches its header width' % label, not sepdiff, str(sepdiff[:5]))

    # 公式定界符
    dbl=[k for k,p in enumerate(T.split('\n\n'))
         if not p.lstrip().startswith('|') and (p.count('$') - 2*p.count('$$')) % 2 == 1]
    ck('%s: dollar signs are paired within each paragraph' % label, not dbl, str(dbl[:5]))
    for a,b in (('\\big(','\\big)'),('\\Big(','\\Big)'),('\\left(','\\right)')):
        ck('%s: %s is balanced with %s' % (label,a,b), T.count(a)==T.count(b), '%d vs %d' % (T.count(a),T.count(b)))
    print('  %-8s tables ragged %d ｜ separator mismatch %d ｜ odd dollars %d'
          % (label, len(ragged), len(sepdiff), len(dbl)))

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-130 CHECKS PASS')
