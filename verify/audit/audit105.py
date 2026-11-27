# -*- coding: utf-8 -*-
"""Hundred-and-fifth audit pass: the code blocks appear in the same order in both copies.

Every other parity check has compared *presence*: the same blocks, the same identifiers, the same tables in the
same chapter. None compared **order within a section**. The Chinese held the parameter-count block before the
`ExRetSlot.forward` block while the English held them the other way round, and the Chinese had also split them
across §3.2 and §3.2.2.

Order matters here because the second block is evidence for the first: the retrieving slot's `forward` line is
what makes "589,824 parameters receive no gradient" checkable, and it reads as an aside if it arrives after the
totals it explains."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def blocks(doc):
    lines=doc.split('\n'); out=[]; i=0
    while i<len(lines):
        if lines[i].startswith('```'):
            j=i+1
            while j<len(lines) and not lines[j].startswith('```'): j+=1
            body=[l for l in lines[i+1:j] if l.strip()]
            out.append((i+1, body[0] if body else ''))
            i=j+1
        else: i+=1
    return out
BE, BZ = blocks(EN), blocks(ZH)
ck('both copies carry seven code blocks', len(BE)==7 and len(BZ)==7, 'EN %d ｜ ZH %d' % (len(BE),len(BZ)))

# 用每块首行归类：同一类的先后次序必须一致
def kind(first):
    if 'z = W_r' in first or 'router logits' in first or '路由' in first: return 'loop'
    if 'ExRetSlot.forward' in first: return 'retrieval'
    if 'total 124,498,013' in first: return 'params'
    if 'EVAL-ONLY' in first: return 'eval'
    if '"arm":"HET700"' in first: return 'json'
    if 'softcap' in first: return 'caps'
    return 'other'
KE=[kind(b[1]) for b in BE]; KZ=[kind(b[1]) for b in BZ]
ck('the code blocks appear in the same order', KE==KZ, 'EN %s ｜ ZH %s' % (KE,KZ))

lines_of = lambda b, k: [x[0] for x in b if kind(x[1])==k]
pr_e, pr_z = lines_of(BE,'retrieval'), lines_of(BZ,'retrieval')
pa_e, pa_z = lines_of(BE,'params'), lines_of(BZ,'params')
ck('the retrieval line precedes the parameter totals in English', pr_e < pa_e, '')
ck('and in Chinese', pr_z < pa_z, '%s vs %s' % (pr_z, pa_z))

# 两个块都必须在 §3.2 里
def sect_of(doc, needle):
    i=doc.find(needle)
    if i<0: return ''
    prior=[m.group(1) for m in re.finditer(r'(?m)^(#{2,4} .+)$', doc[:i])]
    return prior[-1] if prior else ''
ck('the retrieval block is in the Chinese §3.2', sect_of(ZH,'ExRetSlot.forward').startswith('### 3.2 异构专家'), '')
ck('the parameter block is in the Chinese §3.2',
   # 对齐空格数会变（第 174 轮把两臂标签的间距拉开过），只锚定内容不锚定空格
   sect_of(ZH, 'total 124,498,013').startswith('### 3.2 异构专家'), '')

print('  block order EN %s ｜ ZH %s' % (KE, KZ))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-105 CHECKS PASS')
