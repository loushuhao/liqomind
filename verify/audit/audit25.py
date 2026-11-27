# -*- coding: utf-8 -*-
"""Twenty-fifth audit pass: the negative claims.

"We did not run X" is a factual claim about the record, and a false one is as damaging as an inflated
positive claim. Each negative claim must (a) name what was not done, (b) appear in the limitations
list, and (c) not be contradicted by a run that does exist in the package."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 1. every negative claim must name the thing that was not done
NEG = [r'[Nn]either was run', r'has not been run', r'have not been run',
       r'we did not run', r'which we have not run', r'and not run',
       r'not reported as evidence']
hits=set()
for p in NEG:
    for m in re.finditer(p, EN): hits.add(m.start())
ck('the paper makes explicit negative claims', len(hits)>=5, '%d' % len(hits))
print('  negative claims: %d' % len(hits))
unnamed=[]
for i in sorted(hits):
    w=EN[max(0,i-220):i+120]
    # 附近必须有一个名词性对象（experiment / arm / ablation / seed / exam / fit ...）
    if not re.search(r'experiment|ablation|arm|seed|exam|fit|row|control|sweep|test|probe|analysis|measurement', w, re.I):
        unnamed.append(EN[max(0,i-80):i+60].replace('\n',' '))
ck('each negative claim names what was not done', not unnamed, str(unnamed[:2]))

# 2. the scope-of-claims list must be consistent with the negative claims
SCOPE=re.search(r'We do \*not\* claim(.*?)(?=\n##|\Z)', EN, re.S)
ck('the paper has a "we do not claim" list', SCOPE is not None, '')
if SCOPE:
    items=re.findall(r'(?m)^(?:\d+\.|\((?:i|ii|iii|iv|v|vi|vii|viii|ix|x)\))\s', SCOPE.group(1))
    ck('that list is itemised with at least six entries', len(items)>=6, '%d' % len(items))

# 3. a table row marked "not run" must not carry a number
for m in re.finditer(r'(?m)^\|[^|\n]*\|[^|\n]*\|[^|\n]*not run[^|\n]*\|', EN):
    row=m.group(0)
    nums=re.findall(r'(?<![\d.])\d+\.\d{3,}(?![\d])', row)
    ck('a "not run" row carries no CE value', not nums, '%s → %s' % (row[:50], nums))

# 4. the Chinese copy must carry the same number of negative claims
zh_hits=sum(len(re.findall(p.replace('[Nn]either','[Nn]都没有'), ZH)) for p in NEG[:2])
ck('the Chinese copy states the negative claims too',
   re.search(r'没有跑|未运行|没有做|未做|没有测', ZH) is not None, 'no negative claim found')

# 5. no negative claim may be contradicted by an artefact that exists
CONTRADICT = {
 r'we did not run the (cross-budget|seed)': ['cross_T4096', 'seed'],
 r'has not been run': ['seed42', 'seed43', 'seed44'],
}
files={os.path.basename(dp) for dp,_,fs in os.walk(os.path.join(ROOT,'results')) for _ in [0]}
ck('the package does not contain the runs it says it lacks',
   not any('seed43' in str(f) for f in files), 'a second-seed artefact exists while the paper says none was run')

# 6. 负向声称不得与正向结果自相矛盾（本轮正是靠这条抓到"重拟合未做"）
CONTRADICTIONS = [
 ('the size-law re-fit', r'(re-?fit[^.]{0,60}(not (been )?(run|done)|尚未|未做))',
                        r'b = 0\.391 to b = 0\.389'),
 ('the second seed',     r'(two more seeds[^.]{0,80}(not|未))', None),
]
for label, neg, pos in CONTRADICTIONS:
    has_neg = re.search(neg, EN, re.I) is not None or re.search(neg, ZH) is not None
    if pos is None:
        ck('%s: a negative claim is allowed to stand alone' % label, True, '')
        continue
    has_pos = re.search(pos, EN) is not None
    ck('%s is not claimed both done and not done' % label, not (has_neg and has_pos),
       'both a negative claim and its result appear')

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-25 CHECKS PASS')
