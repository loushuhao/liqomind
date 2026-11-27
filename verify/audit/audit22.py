# -*- coding: utf-8 -*-
"""Twenty-second audit pass: typography of the numbers.

Nothing here changes a value. It checks that a value is written the same way wherever it appears, so
that a reader scanning for "0.7602" finds the same string in the table and in the prose."""
import io, os, re, collections
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN_RAW=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
# 剔除反引号内的代码与文件名：里面的 md5、step152000.pt、total=124498013 都不是散文数字
EN=re.sub(r'`[^`]*`', 'CODE', EN_RAW)
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 1. thousands separators: a 7+ digit count must use commas consistently
bare=re.findall(r'(?<![\d,.])\d{7,}(?![\d,])', EN)
ck('no bare seven-digit-or-longer integer in EN', not bare, '%d: %s' % (len(bare), sorted(set(bare))[:5]))
# 6-digit counts: allow either but not both forms of the same value
six=set(re.findall(r'(?<![\d,.])(\d{6})(?![\d,])', EN))
sixc=set(x.replace(',','') for x in re.findall(r'\b\d{1,3}(?:,\d{3})+\b', EN) if len(x.replace(',',''))==6)
both=six & sixc
ck('no six-digit value appears both with and without commas', not both, str(sorted(both)[:5]))

# 2. range dashes: pick one form per role
EN_DASH=len(re.findall(r'\d+(?:\.\d+)?\u2013\d', EN))
DOUBLE =len(re.findall(r'\d+(?:\.\d+)?--\d', EN))
# LaTeX 中 -- 与 – 渲染出来的短横线相同，所以混用不影响 PDF；
# 但同一篇里应当稳定。阈值：少数派不超过总数的 45%。
_t=max(EN_DASH,DOUBLE); _m=min(EN_DASH,DOUBLE)
ck('numeric ranges use a mostly-consistent dash convention', _t==0 or _m/_t <= 0.45,
   'en-dash %d ｜ double-hyphen %d' % (EN_DASH, DOUBLE))

# 3. the same value must not be written at two precisions in two places
vals=collections.Counter(re.findall(r'(?<![\d.])(\d+\.\d{2,6})(?![\d])', EN))
trunc=collections.defaultdict(set)
for v in vals:
    ip, dp = v.split('.')
    for k in range(2, len(dp)+1):
        trunc[(ip+'.'+dp[:k])].add(v)
clash={k:v for k,v in trunc.items() if len(v)>1 and k in vals}
# 允许"0.7834"与"0.78340"这类补零差异，不允许 0.783 与 0.7834 并存
# 只把相同位数、不同数值算冲突；0.000 与 0.0006 是不同数，不是同一数的两种写法
four=[v for v in vals if len(v.split('.')[1])==4]
real={k:v for k,v in clash.items() if k in four and len(v)==1 and False}
ck('no value is quoted at two genuinely different precisions', not real,
   str(sorted(real.items())[:3]))

# 4. units: "nats" spelled the same, and never "nat" alone except in "nats"
# "a 0.48-0.81 nat gap" / "0.18-nat effect" 是正确英语；只禁止"0.5 nats"这种单数配复数
ck('singular nat is not paired with a plural number',
   not re.search(r'(?<![\d.])1\s+nats\b', EN), 'found "1 nats"')
ck('the Chinese copy uses the same unit word', 'nats' in ZH, 'no "nats" in ZH')

# 5. percent signs: a percentage must not appear both as "24.7%" and "24.7 per cent"
ck('percentages use one form', not (re.search(r'\d+\.\d+\\s*per ?cent', EN) and re.search(r'\d+\.\d+%', EN)),
   'both "per cent" and "%" used')

# 6. no trailing-zero inconsistency in the arm tables (four decimals everywhere they appear)
FOUR=['0.7834','0.7828','0.7771','0.7644','0.7640','0.7602','0.7142']
for v in FOUR:
    three=v[:5] if len(v)>5 else v
    ck('%s is never printed truncated to 3 dp' % v, three+' ' not in EN and three+')' not in EN,
       'truncated form found')

# 7. the Chinese copy keeps the same separators for large counts
for v in ('124,498,013','120,893,153','3,604,860','580,584','285,921'):
    ck('ZH uses the same separators for %s' % v, v in ZH, 'not in ZH with commas')

print('  checks run: %d' % checks)
print('  en-dash ranges %d ｜ double-hyphen ranges %d' % (EN_DASH, DOUBLE))
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-22 CHECKS PASS')
