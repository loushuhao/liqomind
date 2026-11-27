# -*- coding: utf-8 -*-
"""Seventy-second audit pass: the abstract may not assert what the body calls unsettled.

The defect this catches appeared in its purest form in the 2.49B claim: the abstract said the advantage
"grows with budget rather than reversing", while §4.13 said of the same measurement "we have not run it …
the measurement that settles the headline is pending". Both sentences are grammatical; only together are
they a contradiction.

The rule implemented here is narrow on purpose. For each number that appears in both the abstract and the
body, look at the words in a small window around it. If the abstract uses an **asserting** word there and
the body uses a **hedging** word near the same number, the two are saying different things about the same
quantity and the pass fails."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

i=EN.find('## Abstract'); j=EN.find('\n## ', i+5)
ABS=EN[i:j]; BODY=EN[j:]
# §4.13 这类是章节号，不是测量值；先整段去掉再取数
_strip=lambda t: re.sub(r'§\s*\d+(?:\.\d+)*', '', re.sub(r'\bSection\s+\d+(?:\.\d+)*', '', t))
ABS=_strip(ABS); BODY=_strip(BODY)
NUM=re.compile(r'(?<![\d.])\d+\.\d{2,}(?![\d])')

ASSERT=re.compile(r'\b(grows?|grew|larger|increases?|does not (?:shrink|reverse)|settles?|establishes?|shown?|demonstrates?)\b', re.I)
# "we do not claim" 在本文里用来约束别的量（E 组更长运行、one-epoch 等价性），
# 它离某个数只有一百多字并不表示那个数未定。真正表示"同一量未定"的是下面这几种。
HEDGE =re.compile(r'\b(pending|has not been run|not been run|not yet run|not settled|unsettled|unresolved|remains? open)\b', re.I)

# 窗口收窄到 150 字：260 字会把隔壁句子的保留语算进来（实测把"E 组更长运行可能重排"
# 和"R+A 与 R+B 之间缺分辨"都算到了 0.18 / 2.49 头上）
def near(text, num, rx, win=100):
    out=[]
    for m in re.finditer(r'(?<![\d.])'+re.escape(num)+r'(?![\d])', text):
        if rx.search(text[max(0,m.start()-win):m.start()+win]): out.append(m.start())
    return out

nums=sorted(set(NUM.findall(ABS)))
ck('the abstract carries quantitative claims', len(nums) >= 5, '%d values' % len(nums))

conflicts=[]
for v in nums:
    if not near(ABS, v, ASSERT): continue          # 摘要在该数附近没有断言
    if not near(BODY, v, HEDGE):  continue          # 正文在该数附近没有保留
    conflicts.append(v)

ck('no number is asserted in the abstract and hedged in the body', not conflicts, str(conflicts))

# 反向也要检查：摘要不得把正文里"已推翻"的说法再讲一遍
WITHDRAWN=['apparent reversal','the reversal','grows with budget rather','does not shrink with budget',
           'advantage does not shrink']
for w in WITHDRAWN:
    ck('the abstract does not restate %r' % w, w not in ABS, 'present in the abstract')

# 自检：把上一轮那个真实的矛盾做成本地样本，确认本判据能抓到它。
# 一条只能通过、不能失败的门禁，和没有门禁是一回事（audit50 的原则）。
_FIX_ABS = "At 2490 tokens the margin is 0.18 nats and the advantage grows with budget rather than reversing."
_FIX_BODY = "The measurement that would settle this has not been run; it is pending. The margin is 0.18 nats."
_fa = _strip(_FIX_ABS); _fb = _strip(_FIX_BODY)
_detected = [v for v in set(NUM.findall(_fa))
             if near(_fa, v, ASSERT) and near(_fb, v, HEDGE)]
ck('the rule catches a planted contradiction', bool(_detected), 'self-test did not fire')

print('  abstract numbers: %d ｜ asserted-and-hedged: %d' % (len(nums), len(conflicts)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-72 CHECKS PASS')
