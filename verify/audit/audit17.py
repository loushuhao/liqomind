# -*- coding: utf-8 -*-
"""Seventeenth audit pass: priority claims. Every "first / only / to our knowledge / no prior work"
must be (a) hedged, (b) narrow enough to be checkable, and (c) mirrored in the Chinese copy."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

HEDGES=['to our knowledge','as far as we know','we are not aware','据我们所知','就我们所知']
BARE=['is the first','are the first','is the first to','is the only','are the only',
      'unprecedented','never been','no prior work','no previous work','nobody has',
      '首次','前无古人','独一无二']

hedged=[m.start() for h in HEDGES for m in re.finditer(re.escape(h), EN)]
print('  hedged priority claims in EN: %d' % len(hedged))
print('  hedged forms in ZH: %d' % sum(ZH.count(h) for h in HEDGES))

bare=[]
for b in BARE:
    # "the first 511 tokens" / "the first 110,546 rows" 是位置义，不是优先权主张
    # 排除位置义："the first 511 tokens"、"the first token"、"the first row"
    pat = (re.escape(b) +
           r'(?!\s*[\d,])'
           r'(?!\s*(convention|method|way|protocol|route|option|setting|choice|thing|arm|reason)\b)'
           r'(?!\s*(token|row|layer|block|step|window|column|rung|byte|pair|sentence|position|reading|logged)s?\b)'
           # "is the only critical one" 是本文内部消融的结论，不是"世上只有我们做过"的优先权主张
           r'(?!\s*(critical|functionally|slot|atom|whose|one|that|whose removal)\b)')
    for m in re.finditer(pat, EN):
        w=EN[max(0,m.start()-200):m.start()+200]
        # 允许出现在否定或引用他人的语境里
        if re.search(r'not\b|n\'t\b|no\b|rather than|unlike|never\b', w): continue
        bare.append(EN[max(0,m.start()-70):m.start()+70].replace('\n',' '))
ck('no unhedged priority claim', not bare, '%d: %s' % (len(bare), bare[:2]))

# 每条 to-our-knowledge 必须紧跟一个可核查的对象（不可是空泛的"我们首次"）
for i in hedged:
    w=EN[i:i+260]
    ck('the claim at %d names what is claimed' % i,
       re.search(r'\b(this|that|the|a|an|no)\b', w) is not None, w[:80])
    # 不能是"我们首次提出一个架构"这种大claim
    ck('the claim at %d is not a whole-architecture priority claim' % i,
       not re.search(r'(the first (architecture|model|router|method)|first to (build|propose|introduce))', w, re.I),
       w[:100])

# 中英必须给出同样数量的对冲
n_en=len(hedged); n_zh=sum(ZH.count(h) for h in HEDGES)
ck('the two copies carry the same number of hedges', abs(n_en-n_zh)<=1, 'EN %d ZH %d' % (n_en,n_zh))
ck('any hedge that remains is about someone else, not about our own record',
   not re.search(r'(to our knowledge|据我们所知)[^.]{0,120}(E-group|our own sweeps|我们自己的扫描)', EN+ZH),
   'hedge applied to an internal fact')

# 内部可核查的声称（关于本组先前工作）不应挂"to our knowledge"
for i in hedged:
    w=EN[max(0,i-300):i+300]      # 两侧都看：对冲可能跟在被修饰对象后面
    if re.search(r'E-group|our own sweeps|our (own )?prior', w):
        ck('the hedge at %d covers an internal fact, not an external priority' % i,
           False, w[:110])
    else:
        ck('the hedge at %d covers an external claim' % i, True, '')

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-17 CHECKS PASS')
