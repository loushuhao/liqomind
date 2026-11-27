# -*- coding: utf-8 -*-
"""Hundred-and-thirty-second audit pass: every artefact the text names can be found.

The paper names 63 files by path. A reader who wants to check a number needs to know, for each, either where it
ships or where it lives at the data centre. Appendix A.5 is that index.

This pass closes the loop: for every path in the body, `results/` or the release must contain it, or Appendix A
must name it — directly, or in the brace shorthand the index uses (`step_{45062,152000}.pt`,
`_evdyn_{0,1,3}.log`). It found two classes of gap: the data streams and the per-arm files (`caliber.json`,
`config.txt`, `run.log`) were named in the text and nowhere in the index, and the cross-hardware logs were
likewise unindexed."""
import glob,io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def expand(s):
    """把 a{x,y}b 展开成 axb, ayb —— 索引用的简写。"""
    out={s}
    for _ in range(4):
        new=set()
        for t in out:
            m=re.search(r'\{([^{}]+)\}', t)
            if not m: new.add(t); continue
            for part in m.group(1).split(','):
                new.add(t[:m.start()]+part+t[m.end():])
        if new==out: break
        out=new
    return out

apex=EN[EN.find('## Appendix A'):EN.find('## Appendix B')]
apex_tokens=set()
for tok in re.findall(r'`([^`]+)`', apex):
    apex_tokens |= expand(tok)
apex_flat=' '.join(apex_tokens)

named=sorted(set(m.group(1) for m in re.finditer(
    r'`([A-Za-z0-9_./*<>-]+\.(?:csv|json|jsonl|log|md|py|npy|pt|txt|tgz))`', EN)))
unresolved=[]
for c in named:
    base=os.path.basename(c)
    if glob.glob(os.path.join(ROOT,'**',base), recursive=True): continue
    # 索引直接点名，或索引里的某条展开后包含它的目录
    if base in apex_flat or c.split('/')[0] in apex_flat: continue
    if any(base in t for t in apex_tokens): continue
    unresolved.append(c)

ck('every artefact the text names is shipped or indexed', not unresolved, str(unresolved[:6]))
ck('the index covers the data streams', 'data streams' in apex or 'hf_data' in apex, '')
ck('the index covers the per-arm files', 'per-arm files' in apex, '')
ck('the index covers the cross-hardware logs', '_evdyn' in apex_flat, '')
# ── 两篇论文都报告的量，数值必须一致 ──────────────────────────────────────
# 抽检时逐个对读过：这几个量在两篇里描述同一件事，措辞几乎相同，数值一致。
# 列在这里是为了让"将来改了一篇忘了另一篇"能立刻被发现。
THEORY=os.path.join(ROOT,'..','lhe','paper','THEORY_FINAL.md')
if os.path.exists(THEORY):
    TH=io.open(THEORY,encoding='utf-8').read()
    SHARED=[
        # 0.0034 是 5 − 4.9966，属于理论篇"三次独立运行"那一读数；实证篇的主记录（该臂自己的
        # ROUTEP 行）给出 4.987，对应距离 0.013。两个值来自不同样本，所以各查各的，不强行相等。
        ('the theory paper, three-run sample, distance from uniform', '0.0034'),
        ('the spread across the three constrained arms, ruler 3', '0.0066'),
        ('the same spread, ruler 4', '0.0077'),
        ('the spread of the dispersion across seeds', '0.0121'),
        ('the readout layer\'s ipr against the bound', '4.9966'),
    ]
    for name,val in SHARED:
        if 'theory paper' in name:
            ck('the theory paper prints %s (%s)' % (val,name), val in TH, 'missing in the theory paper')
            continue
        ck('the empirical paper prints %s (%s)' % (val,name), val in EN, '')
        ck('the theory paper prints %s (%s)' % (val,name), val in TH, 'missing in the theory paper')
    print('  shared quantities checked across the two papers: %d' % len(SHARED))

print('  artefacts named in the text: %d ｜ unresolved: %d' % (len(named), len(unresolved)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-132 CHECKS PASS')
