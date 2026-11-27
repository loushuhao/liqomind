# -*- coding: utf-8 -*-
"""Forty-ninth audit pass: a number attributed to the companion paper must be that paper's number.

When this paper writes "the companion theory paper's §6 makes the arithmetic close --- the flagged 0.003%
…", or quotes the three N-arms' readings, those values have to appear in the theory manuscript. Otherwise
the cross-reference is decorative."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
GH=os.path.dirname(ROOT)
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
THE=os.path.join(GH,'lhe','paper','THEORY_FINAL.md')
THEZ=os.path.join(GH,'lhe','paper','THEORY_ZH.md')
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

if not (os.path.exists(THE) and os.path.exists(THEZ)):
    print('  SKIP: companion theory package not present beside this one')
    print('  checks run: 0'); raise SystemExit(0)
T=io.open(THE,encoding='utf-8').read()
TZ=io.open(THEZ,encoding='utf-8').read()

# 找出"引用姊妹篇 + 带三位小数"的句子，逐个把数拿去那篇里核
def check(doc, other, other_zh, label):
    # 英文按"句点 + 空白 + 大写/括号"切（否则 0.003 会被切成两句）；中文按 。！？ 切
    sents=re.split(r'(?<=\.)\s+(?=[A-Z$(\[])|(?<=[。！？])', doc)
    hits=[s for s in sents if ('@lou2026lhe' in s or 'companion' in s or '姊妹论文' in s)
          and re.search(r'\d+\.\d{3,}', s)]
    ck('%s has statements that attribute numbers to the companion' % label, len(hits) >= 1, '%d' % len(hits))
    for s in hits:
        for n in re.findall(r'\d+\.\d{3,}', s):
            ck('%s: %s exists in the companion paper' % (label, n),
               (n in other) or (n in other_zh), s[:60].replace('\n',' '))

check(EN, T, TZ, 'EN')
check(ZH, T, TZ, 'ZH')

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-49 CHECKS PASS')
