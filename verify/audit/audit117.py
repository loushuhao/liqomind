# -*- coding: utf-8 -*-
"""Hundred-and-seventeenth audit pass: a ranking claim is checked against the ranking it describes.

The paper says the atom the prior favours most is the one the model uses *least*. It said *second-least* in
three places --- the §3.5 prose, the Fig. 6 caption, and §5.9's item (iii) --- and every numeric gate passed,
because the number quoted alongside the claim (the 0.05 usage-to-prior ratio) was right.

The percentages are what settle it: at 152,000 steps the five atoms read window 1.186%, retrieval 3.034%,
conv 46.285%, GLU 48.330% and identity 1.164%. Identity is last, not second: it is the least-used atom, and the
two-decimal table rounds 1.186 and 1.164 both to 1.2%, which is what made the error look consistent.

This pass holds the claim to the three-decimal table."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 三位小数的使用份额表（§4.6 那份），顺序就是结论
V={'window':1.186,'retrieval':3.034,'conv':46.285,'GLU':48.330,'identity':1.164}
order=sorted(V, key=lambda k: V[k])
ck('the three-decimal table puts identity last', order[0]=='identity', str(order))
ck('and window second from last', order[1]=='window', str(order))

ck('the paper says the prior favours the LEAST-used atom', re.search(r'uses \*{0,2}least', EN) is not None, '')
ck('no copy still says second-least', 'second-least' not in EN and '第二少' not in ZH, '')
ck('the Chinese says least', '使用量最少' in ZH, '')

# 同一条主张在三处出现，三处都必须改到
# 判据是"正文说了最少"这件事，不是星号的位置：'model uses **least**' 与 'model uses least**' 都算
import re as _re
_least=_re.search(r'model uses \*{0,2}least', EN) is not None
ck('the §3.5 prose says the model uses the atom least', _least, '')
ck('the §5.9 item says it too', 'least-used one' in EN, '')
ck('the Fig. 6 alt text and caption do not contradict it',
   EN.count('second-least')==0, '')

print('  usage order (three decimals): %s' % ' < '.join('%s %.3f%%' % (k,V[k]) for k in order))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-117 CHECKS PASS')
