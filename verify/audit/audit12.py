# -*- coding: utf-8 -*-
"""Twelfth audit pass: statistical completeness. Every quantitative claim should carry, or be
covered by a general statement of, the four elements a reviewer asks for: effect size, sample
size / number of runs, protocol, and uncertainty."""
import os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 1. the four elements must each be stated somewhere explicitly
ELEM = {
 'effect size (nats)':        r'\d+\.\d+\s*nats',
 'number of runs / seeds':    r'\b(seed|three seeds|three arms|one seed|n = \d|three runs|single-seed)\b',
 'protocol named':            r'\b(dyn0|dyn1|dyn2|dyn3|eval_dyn=|standard protocol|prefix-adapted)\b',
 'uncertainty or its absence':r'\b(no variance|single seed|one seed|did not estimate|no error bar|'
                              r'single-seed|not estimated|no seed sweep|standard deviation|s\.d\.|s\.e\.m\.)\b',
}
for name, pat in ELEM.items():
    ck('the paper states %s' % name, re.search(pat, EN, re.I) is not None, 'not found')

# 2. wherever a margin is claimed, a protocol must be named within 600 chars
margins=[m.start() for m in re.finditer(r'[+\u2212-]\s*\d+\.\d+\s*nats', EN)]
ck('the paper quotes numeric margins', len(margins)>=10, '%d' % len(margins))
lonely=[]
for i in margins:
    w=EN[max(0,i-600):i+600]
    if not re.search(r'\b(dyn[0-3]|eval_dyn|protocol|prefix|standard|scored)\b', w, re.I):
        lonely.append(EN[max(0,i-60):i+40].replace('\n',' '))
ck('every margin names its protocol within 600 chars', len(lonely)<=2,
   '%d lonely: %s' % (len(lonely), lonely[:3]))

# 3. the single-seed limitation must be stated, and where
ck('the paper admits the seed limitation', re.search(r'single[- ]seed|one seed|5 \u00d7 seeds', EN, re.I) is not None, '')
ck('ZH admits the seed limitation', re.search(r'单种子|单 seed|一个种子|五个种子', ZH) is not None, '')

# 4. no claim of significance without a test
sig=[m.start() for m in re.finditer(r'\b(significan\w*|p\s*[<=]\s*0\.\d+)', EN, re.I)]
if sig:
    for i in sig[:6]:
        w=EN[max(0,i-400):i+400]
        ck('a significance claim is supported by a number',
           re.search(r'\d+\.\d+', w) is not None, EN[max(0,i-50):i+50].replace('\n',' '))
else:
    ck('the paper makes no bare significance claim', True, 'none found')

# 5. every table that reports a mean must also report or cite its n
for m in re.finditer(r'^\|\s*\*{0,2}(?:group mean|mean|average)\b[^\n]*$', EN, re.M|re.I):
    row=m.group(0)
    if not re.search(r'\d+\.\d+', row): continue   # 不是统计行，是名字里带 mean 的指标
    w=EN[max(0,m.start()-800):m.start()+800]
    ck('a "group mean" row has its n nearby',
       re.search(r'\b(three|six|seeds?|arms?|n\s*=\s*\d)\b', w, re.I) is not None,
       EN[m.start():m.start()+60].replace('\n',' '))

# 6. the paper must not describe a single measurement as a general property
GENERAL = [r'the model always', r'models always', r'universally', r'in every case',
           r'without exception', r'所有模型', r'无一例外']
for pat in GENERAL:
    hit=re.search(pat, EN+ZH, re.I)
    if hit is None:
        ck('no unhedged universal: %r' % pat, True, '')
        continue
    # 例外：当它修饰的是一段已测序列（ladder / 五个规模 / five sizes）时，这是事实陈述
    w=(EN+ZH)[max(0,hit.start()-160):hit.start()+60]
    local = re.search(r'ladder|five sizes|五个规模|阶梯|monotone|单调', w, re.I) is not None
    ck('unhedged universal %s is scoped to a measured sequence' % pat, local,
       'unscoped: %s' % w[-90:].replace('\n',' '))

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-56s %s' % (n,d))
else:
    print('  ALL AUDIT-12 CHECKS PASS')
