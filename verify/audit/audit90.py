# -*- coding: utf-8 -*-
"""Ninetieth audit pass: "four" and "six" count different things, and the paper says so.

§4.17 opens by saying every cross-entropy is read on one of **four** 4,000-row held-out sets, then reports a
**six**-ruler reading of one checkpoint. Both numbers are right --- the six add `R1_old4000` and three
domain rulers to R3 and R4 --- but the opening sentence, as written, made the six look like a superset of a
list that actually contains a different fourth member (`val_700_4096`).

Two counts of different collections in adjacent paragraphs is the kind of thing a careful reader stops on
and a hurried one mis-cites. This pass requires the distinction to be stated, and requires both lists to be
present with the names that make the difference checkable."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 四把尺子的四个成员
FOUR=['val_big_4096','val_unseen_4096','val_4096','val_700_4096']
# 六把尺子的六个成员
SIX=['R3_big4000','R4_seg4','R1_old4000','R_arxiv','R_code','R_pedia']

for v in FOUR:
    ck('the four-ruler list names %s' % v, v in EN, '')
for v in SIX:
    ck('the six-ruler list names %s' % v, v in EN, '')

ck('the paper states that "four" and "six" count different sets',
   'count different things' in EN or 'a different, wider set' in EN, 'no distinction stated')
ck('the six are named as R3/R4 plus R1 and three domain rulers',
   'R1_old4000' in EN and 'R_arxiv' in EN, '')
ck('the fourth member of the four-list is not claimed to be in the six',
   'val_700_4096' in EN and 'banned as a ruler' in EN, '')

ck('the Chinese copy states the distinction too', '数的是不同东西' in ZH, '')
ck('the Chinese copy names the six', all(v in ZH for v in ('R1_old4000','R_arxiv','R_code','R_pedia')), '')

print('  four-ruler list: %d names ｜ six-ruler list: %d names' % (len(FOUR), len(SIX)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-90 CHECKS PASS')
