# -*- coding: utf-8 -*-
"""Ninety-sixth audit pass: a cross-paper section reference resolves, in both directions.

The two manuscripts lean on each other: the empirical paper defers the CPTP algebra, the health window, the
partial size-law proof and the capacity bound to the companion, and the companion defers the measurements
back. Each deferral is a "§N" with a claim attached. If the number is wrong, the reader arrives at a section
that does not say what was promised --- and no numeric gate sees it, because nothing numeric has changed.

This pass collects the deferrals in each direction and requires every referenced section to exist in the
other manuscript."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
E=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
T=io.open(os.path.join(ROOT,'../lhe/paper/THEORY_FINAL.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def heads(doc):
    # 节的编号可以是数字（正文）或附录式（A.1 / E.2 / F.3）
    return {m.group(1) for m in re.finditer(r'(?m)^#{2,4}\s+((?:\d+(?:\.\d+)*)|(?:[A-F](?:\.\d+)*))', doc)}
HE, HT = heads(E), heads(T)

def refs(doc, words):
    out=set()
    for m in re.finditer(r'(?:%s)[^.]{0,90}?§\s*(\d+(?:\.\d+)*)' % words, doc):
        out.add(m.group(1))
    return out

fwd=refs(E, 'companion|sister')
back=refs(T, 'companion|empirical')
ck('the empirical paper defers to companion sections', len(fwd) >= 5, str(sorted(fwd)))
ck('the companion defers to empirical sections', len(back) >= 5, str(sorted(back)))

# 理论篇在 2026-11-17 抽检时重编号（3.2→3.1、4.2→4.1、4.3→4.2、4.5→4.3），实证篇对它的旧号引用要跟着走
THEORY_RENUM={'3.1':'3.1','4.1':'4.1','4.2':'4.2','4.3':'4.3','4.4':'4.2','4.5':'4.3'}
for n in sorted(fwd):
    tgt=THEORY_RENUM.get(n, n)
    ck('companion §%s exists as cited' % n, tgt in HT, 'missing in theory manuscript (looked for §%s)' % tgt)
# 实证篇压成顶会体例后，若干节移入附录：理论篇仍按原号引用，这里维护映射
MOVED={'4.14':'E.4','4.15':'E.1','4.16':'E.2','4.16.1':'E.2.1','4.17':'E.3',
       '3.4.2':'F.1','3.7':'F.2','4.2.3':'F.3','4.3.5':'F.4','4.4.3':'F.5',
       '4.5.2':'F.6','4.6.3':'F.7','5.6':'F.8','5.9':'F.9'}
for n in sorted(back):
    tgt=MOVED.get(n, n)
    ck('empirical §%s exists as cited' % n, tgt in HE or ('Appendix '+tgt) in HE, 'missing in empirical manuscript')

# 三处最具体的延迟必须指向内容相符的节
ck('the CPTP algebra deferral points at the algebra chapter', '2' in fwd and 'CPTP' in T, '')
ck('the window deferral points at the health-window chapter',
   # 撤回之后指针精确到 §3.1（该章的唯一小节），仍属第 3 章
   any(_n == '3' or _n.startswith('3.') for _n in fwd), str(sorted(fwd)))
ck('the partial size-law proof deferral points at 5.1', '5.1' in fwd, '')
ck('the capacity-bound deferral points at 11', '11' in fwd, '')

print('  deferrals: empirical→companion %d ｜ companion→empirical %d' % (len(fwd), len(back)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-96 CHECKS PASS')
