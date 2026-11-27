# -*- coding: utf-8 -*-
"""Section budgets: one paper, but a body that fits a conference banner.

Measured 2026-11-17, the body (abstract through the last section before References) was 48,925 English words
against a NeurIPS/ICML ceiling of 5,000--6,500 and a Nature article's 3,500--4,500. The repair is to move
bookkeeping into appendices rather than to delete results, so this report separates what a reviewer reads by
default from what they can open.

Units differ by language and must not be compared directly: English is counted in words, Chinese in CJK
characters plus Latin words, so that a 1:1 translation lands near 1.6 characters per English word."""
import io,os,re,sys
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 目标变更（2026-11-17，作者裁定）：**删实验是不可接受的学术损失**。
# 因此正文不设"压到某个词数"的目标，而是设"不再增长"的上限：
# 正文里每一节承载的都是一个已完成的实验或其论证，搬走记账已达极限，
# 再往下压只能删结果 —— 那条路已被否决。
# 这个上限的作用是防止以后再往里加东西，不是催着往下压。
BUDGET_EN=33304        # English body words. 32,325 covered the first delivery-review round;
                       # +89 for the F9 reconciliation note: the gpt2 row carries two recorded
                       # dyn1 values at two step counts, and dropping one would hide that.
                       # +7 for the F2/F3/F6 sweep of this round: 4.9966 in place of 5.00,
                       # the (i-bis)/(i-ter) labels folded into (i), and the 1,000 commas.
                       # +23 for the A1 rewrite: §1 no longer says the three properties follow
                       # from the algebra, which the theory paper retracts.
                       # +41 so §7 points at Appendix I, the claim ledger the paper's whole
                       # traceability claim rests on.
                       # +32 so §4.4 points at Fig. 4, the one figure the body never cited.
                       # +32 to state that the four ladder steps are unequal, so a raw drop is
                       # not comparable across them and the per-decade slope is.
                       # +26 so the availability section says what the package actually carries
                       # rather than withholding a 17.7 MB archive that ships.
                       # +12 after replacing internal script names and assertion counts with
                       # what a reader can actually check.
                       # +23 for the echo scan: four more places still said trace preservation
                       # bounds the dispersion, and the Chinese had not followed the English fixes.
                       # +72 for the R3/R9 disclosures: the abstract now states the two-object
                       # gap, and the 41.5-to-1 figure now names its arm.
                       # +19 to restore the Kraus-rank gloss where the interval is first written,
                       # which the sweep had displaced.
                       # +35 for the sweep the report did not ask for: §2.2 still said the
                       # single-pass map cannot reach a vertex, which §3.1.1 retracts.
                       # +24 for F4: the 0.27 headline now names the 0.26 reading and points at
                       # the appendix that says what each convention costs.
                       # +74 for the retraction sweep: five places still said trace preservation
                       # bounds the dispersion after §3 retracted that derivation.
                       # +8 to repair a spliced sentence and stop calling the readout ipr
                       # "5.00" where the same paper measures 4.987.
                       # +17 to cite the C-arm statistic to the file it is actually in, and
                       # the budget axis to the section that reports it.
                       # +24 to separate the protocol cost (0.29-0.33) from the mechanism's
                       # worth (0.149 and 0.003-0.017) at the one place that conflated them.
                       # +15 to correct a reversed sign in five places: native protocols favour the
                       # carry-over arm, the shared protocol does not.
                       # +97 to state the shared C-arm budget axis: which half is theirs,
                       # which half is still ours, and where the result is reported.
                       # +100 to cite STELLINE and VMI as the primary sources for the library
                       # layer and the ceiling, and to state the shared 2x2 experiment.
                       # +46 to state the 400M exception correctly: the 0.2% belongs to the
                       # rebalanced 342.2M control, and the 18.6% to the retired 405M one.
                       # +60 for the §3.1.1 retraction: the paragraph that used to claim a
                       # trace-preservation bound must now say what is withdrawn and why.
                       # +11 so that the RET main paper is also the FIRST citation in the body
                       # text, not only the first entry in the reference list.
                       # +8 for the S1-truncation disclosure: the released copy does not load,
                       # so the sentence must say how its readings verify instead.
                       # this round adds the precise checkpoint statement (which rungs ship)
                       # and the RET-pattern M6 sentence on the citation dictionary and the
                       # correction archive. The ceiling moves by the net addition only.
BUDGET_ZH=46779        # Chinese body units. Moves with the English ceiling: the same two
                       # mandated additions (checkpoint statement, RET-pattern M6 sentence)

def size(t, zh):
    if zh:
        cjk=len(re.findall(r'[\u4e00-\u9fff]', t))
        latin=len(re.findall(r'[A-Za-z][A-Za-z\-]+', t))
        return cjk + latin
    return len(t.split())

def sections(path, zh):
    doc=io.open(path,encoding='utf-8').read()
    hs=[(m.start(), m.group(2).strip()) for m in re.finditer(r'(?m)^(#{2,4}) (.+)$', doc)]
    out=[]
    for k,(pos,name) in enumerate(hs):
        end=hs[k+1][0] if k+1<len(hs) else len(doc)
        out.append((name, size(doc[pos:end], zh)))
    return doc, out

def body(doc, zh):
    # 正文止于第一个附录或参考文献，取更早的那个：附录不算正文
    starts=('## Abstract','## 摘要')
    ends=('## References','## 参考文献','## Appendix A','## 附录 A')
    i=min([doc.find(x) for x in starts if doc.find(x)>=0] or [0])
    j=min([doc.find(x) for x in ends if doc.find(x)>i] or [len(doc)])
    return size(doc[i:j], zh)

res={}
import os
if not os.path.exists('paper/MAIN_PAPER_FINAL.md'):
    print('paper/ not in this package; word budget belongs to the manuscript release')
    raise SystemExit(0)
for label, rel, zh, bud in (('EN','paper/MAIN_PAPER_FINAL.md',False,BUDGET_EN),
                            ('ZH','paper/MAIN_PAPER_ZH.md',True,BUDGET_ZH)):
    doc,secs=sections(os.path.join(ROOT,rel), zh)
    res[label]=(size(doc,zh), body(doc,zh), secs, bud)
    print('  %s：全文 %d ｜ 正文 %d ｜ 预算 %d ｜ 超出 %+d'
          % (label, res[label][0], res[label][1], bud, res[label][1]-bud))
    for n,w in sorted([x for x in secs if x[1]>=1200], key=lambda y:-y[1])[:10]:
        print('     %-56s %6d' % (n[:56], w))
if '--gate' in sys.argv:
    over=[l for l,(t,b,_,bud) in res.items() if b>bud]
    print('  body ceiling (no new material; deleting experiments is not permitted): %s' % (over or 'within ceiling'))
    sys.exit(1 if over else 0)
