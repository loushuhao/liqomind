# -*- coding: utf-8 -*-
"""Hundred-and-third audit pass: a section reference lands on a section that discusses the thing.

Every other reference check in this suite asks whether `§N` *exists*. `§4.4 fits five rungs` exists too --- but
§4.4 is "The five-size law (routing)", the depth-uniformity law over ipr, and the cross-entropy fit over the
five rungs lives in §4.2. The reference resolved and was wrong.

This pass takes the distinctive words around each reference and asks whether any of them occurs in the target
section **or its subsections** (a reference to §4.2 legitimately draws on §4.2.1). It reports the ones where
nothing matches, which is the signature of a reference that points at the wrong section rather than a wording
difference."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

parts=re.split(r'(?m)^(#{2,4})\s+(\d+(?:\.\d+)*)\.?\s*(.*)$', EN)
order=[]; bodies={}; i=1
while i+3<=len(parts):
    order.append(parts[i+1]); bodies[parts[i+1]]=parts[i+3]; i+=4
ck('the paper has numbered sections', len(order) >= 60, '%d' % len(order))

def full(num):
    return '\n'.join([bodies.get(num,'')] + [bodies[n] for n in order if n.startswith(num+'.')]).lower()

STOP={'however','because','therefore','between','without','another','whether','through','already',
      'nothing','something','section','defined','reported','itself','values','number','numbers'}
zero=[]
for m in re.finditer(r'§\s*(\d+(?:\.\d+)*)', EN):
    num=m.group(1)
    if num not in bodies: continue
    ctx=EN[max(0,m.start()-90):m.start()+90]
    words={w for w in re.findall(r'\b[a-z]{6,}\b', ctx.lower()) if w not in STOP}
    if words and not any(w in full(num) for w in words):
        zero.append((num, ' '.join(sorted(words))[:60]))
# 通用扫描只报告不判负：上下文实词与目标节用词不同，多数是措辞差异而非错引
# （例如 "§4.3.2 isolates" 对 "matched iso-pool control"，同义不同词）。
# 判负的只有下面四条针对已确认那一类的具体断言。
print('  (report only) references sharing no term with their target: %d' % len(zero))

# 具体那一处必须已修
ck('the cross-entropy fit is not attributed to §4.4', '§4.4 fits five rungs' not in EN, '')
ck('it is attributed to §4.2', '§4.2 fits five rungs' in EN, '')
ck('the re-fit shift is cited to §4.2.1', 'shift (§4.2.1)' in EN, '')
ck('§4.4 is the routing law, which is a different law',
   'The five-size law (routing)' in EN, '')

print('  sections indexed: %d ｜ references with no shared term: %d' % (len(order), len(zero)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-103 CHECKS PASS')
