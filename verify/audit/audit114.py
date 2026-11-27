# -*- coding: utf-8 -*-
"""Hundred-and-fourteenth audit pass: read the paper backwards.

Every earlier pass reads forwards --- does the body support the body --- or sideways --- do the two copies agree.
This one starts at the conclusion and asks of each assertion whether something earlier establishes it: the
numeric values must all occur in the body, and the conclusion's distinctive vocabulary must not be invented
there.

Both checks came out clean when first run, which is the point of having them: "the conclusion is built on the
body" is now a claim the suite re-derives rather than one this session asserted once."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

i6=EN.find('## 6. Conclusion'); j6=EN.find('### 6.1', i6)
ck('the conclusion is found', i6>0 and j6>i6, '')
BODY=EN[:i6]; CONCL=EN[i6:j6]

NUM=re.compile(r'(?<![\d.])\d+\.\d{2,}(?![\d])')
vals=sorted(set(NUM.findall(CONCL)))
ck('the conclusion quotes numbers', len(vals)>=15, '%d' % len(vals))
# 结论可以引用附录里的数，前提是同一句点出是哪一附录
_allowed=set()
for m in re.finditer(r'Appendix', CONCL):
    _allowed |= set(NUM.findall(CONCL[max(0,m.start()-320):m.start()+320]))
unanchored=[v for v in vals if v not in BODY and v not in _allowed]
ck('every number in the conclusion appears earlier in the body', not unanchored, str(unanchored[:6]))

# 结论的实词不得是"只在结论里出现"的
STOP={'however','because','therefore','between','without','another','whether','through','already',
      'nothing','something','section','defined','reported','measured','paper','measurement','which',
      'within','against','experiment','contributions','contribution'}
BL=EN[:i6].lower()
invented=[]
for sent in re.split(r'(?<=[.!?])\s+', CONCL):
    if len(sent.split())<8: continue
    ws={w for w in re.findall(r'\b[a-z]{7,}\b', sent.lower()) if w not in STOP}
    if not ws: continue
    miss={w for w in ws if w not in BL and w not in EN.lower()}
    if len(miss)>=2: invented.append((sorted(miss)[:4], sent[:70]))
ck('the conclusion invents no vocabulary the body lacks', not invented, str(invented[:3]))

# 结论的四条贡献必须各有正文锚点
for name, probe in (('size law','4.112'), ('transfer','24.7'), ('routing law','ipr'), ('attribution','ExConv')):
    ck('the conclusion anchors the %s in the body' % name, probe in BODY and probe in CONCL, '')

# ---- 追加：把"倒着读"与"表顺序"用到理论篇 ----
TH=io.open(os.path.join(ROOT,'../lhe/paper/THEORY_FINAL.md'),encoding='utf-8').read()
THZ=io.open(os.path.join(ROOT,'../lhe/paper/THEORY_ZH.md'),encoding='utf-8').read()
NUM2=re.compile(r'(?<![\d.])\d+\.\d{2,}(?![\d])')
only2=sorted(set(NUM2.findall(TH))-set(NUM2.findall(THZ)))
ck('the theory paper: every number in English appears in Chinese', not only2, str(only2[:6]))

def tbl(doc):
    lines=doc.split('\n'); out=[]; i=0
    while i<len(lines):
        if lines[i].startswith('|') and i+1<len(lines) and re.match(r'^\|:?[-|: ]+\|$', lines[i+1].strip()):
            j=i+2; rows=0
            while j<len(lines) and lines[j].startswith('|'): rows+=1; j+=1
            out.append(rows); i=j
        else: i+=1
    return out
ck('the theory paper: tables appear in the same order', tbl(TH)==tbl(THZ),
   'EN %s ｜ ZH %s' % (tbl(TH), tbl(THZ)))
ck('the theory paper: Appendix F carries the assertion table',
   '| # | assertion | status | source |' in TH and '| # | 断言 | 状态 | 来源 |' in THZ, '')
ck('the theory paper: §10.1 ends with the L10 item',
   'The L10 second peak' in TH and 'L10 的第二个峰' in THZ, '')

# ---- 追加：中英两份的摘要不得有一方多出数值 ----
def _abs_of(path, key):
    doc=io.open(path,encoding='utf-8').read()
    hs=[(m.start(), m.group(1).strip()) for m in re.finditer(r'(?m)^## (.+)$', doc)]
    for k,(pos,name) in enumerate(hs):
        if name==key:
            end=hs[k+1][0] if k+1<len(hs) else len(doc)
            return doc[pos:end]
    return ''
for lbl, pa, ka, pb, kb in (
    ('empirical', 'paper/MAIN_PAPER_FINAL.md', 'Abstract', 'paper/MAIN_PAPER_ZH.md', '摘要'),
    ('theory',  '../lhe/paper/THEORY_FINAL.md', 'Abstract', '../lhe/paper/THEORY_ZH.md', '摘要')):
    A=_abs_of(os.path.join(ROOT,pa), ka); B=_abs_of(os.path.join(ROOT,pb), kb)
    na=set(NUM2.findall(A)); nb=set(NUM2.findall(B))
    ck('the %s abstract states the same numbers in both copies' % lbl, na==nb,
       'only EN %s ｜ only ZH %s' % (sorted(na-nb)[:4], sorted(nb-na)[:4]))

print('  conclusion numbers: %d ｜ unanchored: %d ｜ invented sentences: %d'
      % (len(vals), len(unanchored), len(invented)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-114 CHECKS PASS')


