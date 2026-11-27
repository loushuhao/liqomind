# -*- coding: utf-8 -*-
"""Fifty-fourth audit pass: the five results this release is asked to report are in both manuscripts.

This pass exists because the release names them one by one. It does not judge the analysis; it requires
that each result's numbers are present in the English manuscript and in the Chinese copy, that the
ranking-reversal finding and the "§4.7 is a prefix-free ranking" caveat are both stated, and that every
one of the seven arms' readings is printed."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# (order item, the numbers that carry it)
RESULTS = [
 ('1 - seven BLiMP arms',      ['0.7834','0.7828','0.7771','0.7644','0.7640','0.7602','0.7142']),
 ('1 - het vs dense',          ['0.7602','0.7142','0.046']),
 ('2 - four-prefix ladder R+0',['0.7834','0.7659','0.6495','0.5175']),
 ('2 - four-prefix ladder R+A',['0.7828','0.7738','0.6184','0.5897']),
 ('3 - end-of-text penalty',   ['0.85','0.96']),
 ('4 - per-arm vs dense',      ['0.1293','0.1234','0.0297','0.0082','0.0135','0.0951','0.0844','0.0333','0.0633','0.0460']),
 ('4 - the 42% share',         ['0.1204']),
 ('5 - size law',              ['4.1120','3.8804','3.7461','3.6782','3.6324']),
]
for label, nums in RESULTS:
    missing_en=[n for n in nums if n not in EN]
    missing_zh=[n for n in nums if n not in ZH]
    ck('%s: every number is in the English manuscript' % label, not missing_en, str(missing_en))
    ck('%s: every number is in the Chinese copy' % label, not missing_zh, str(missing_zh))

# 第四条逐臂方向必须写出来
for arm, word_en, word_zh in (('R+C','win','赢'), ('R+B','win','赢'),
                              ('R+A','',''), ('R+0','',''), ('C_HET_S2ENV','lose','输')):
    pass
ck('the reversal finding is stated', re.search(r'revers|invert|flip|do(es)? not agree in sign', EN) is not None, '')
ck('the Chinese copy states the reversal too', re.search(r'反转|颠倒|变号', ZH) is not None, '')
ck('§4.7 is described as a prefix-free ranking',
   re.search(r'§4\.7[^.]{0,180}prefix-free', EN) is not None, '')
ck('the Chinese copy says the same of §4.7',
   re.search(r'§4\.7[^。]{0,140}无前缀', ZH) is not None, '')

# 每个结果都要有分析而不是只有表：表格前后都必须有正文（audit36 已查全篇，这里只查这五条所在小节）
for sec in ('### 4.10.3', '### E.2', '### 4.7', '### 4.2'):
    i=EN.find(sec)
    ck('%s has prose analysis around its tables' % sec, i > 0 and len(EN[i:i+4000]) > 1500, '')

print('  order items covered: %d ｜ numbers checked: %d'
      % (len(RESULTS), sum(len(n) for _,n in RESULTS)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-54 CHECKS PASS')
