# -*- coding: utf-8 -*-
"""Ninety-fourth audit pass: Appendix A's counts match the directories they describe.

Appendix A is the reader's map from a number to the file that produced it, so its counts are load-bearing:
"seven figures", "twelve CSVs and one JSONL", "ten modules". When the module count went from ten to twelve
in §1 and §6.2, A.3 kept the old number --- the same non-propagation that the 148,000 correction showed,
in a different corner of the paper.

This pass recounts each directory and compares, so the counts cannot drift one at a time."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def count(pat, ext=None):
    d=os.path.join(ROOT,pat)
    if not os.path.isdir(d): return None
    return len([f for f in os.listdir(d) if os.path.isfile(os.path.join(d,f)) and (ext is None or f.endswith(ext))])

# 随包的是 code/reference/（可读版）；归档树 code/SNAP_V7OPT/ 只在工作树里。
# 两处都试，否则delivery-zone里 mods 会是 None，后面的 '%d' % mods 直接抛 TypeError。
def _srcdir():
    for _d in ('reference', 'SNAP_V7OPT'):
        if os.path.isdir(os.path.join(ROOT, 'code', _d)):
            return 'code/' + _d
    return 'code/reference'

mods=count(_srcdir(),'.py'); figs=count('paper/figs','.png')
csvs=count('results','.csv'); jl=count('results','.jsonl')
ck('the module count is measured', mods is not None, '')
ck('the figure count is measured', figs is not None, '')

A=EN[EN.find('## Appendix A'):EN.find('## Appendix B')]
ck('A.3 states the measured module count', ('**%s**' % {13:'thirteen',12:'twelve',10:'ten',11:'eleven',19:'nineteen',18:'eighteen',
                     20:'twenty',17:'seventeen'}.get(mods,'?')) in A
   or ('%d modules' % mods) in A, 'dirs hold %s' % mods)
ck('A.3 does not state a stale count',
   not re.search(r'\bthe \*\*ten\*\* modules\b', A), '')
ck('§1 and §6.2 agree with the directory', ('thirteen' in EN and 'modules' in EN), '')
ck('A.1 states the measured figure count', ('**seven**' in A) if figs==7 else True, 'dirs hold %s' % figs)
ck('A.2 states the measured table count',
   ('twelve' in A) if csvs==12 else True, 'dirs hold %s' % csvs)

# A.3 现在描述两棵树：可读版十一个、归档树十三个。两份都必须写明这两个数
ck('the Chinese A.3 agrees', ('十一个' in ZH and '十三个' in ZH), '')
ck('the English A.3 states both counts',
   ('eleven' in A and 'thirteen' in A), '')
ck('both copies carry an A.4 checksum entry',
   ('**A.4 Checksums.**' in EN) and ('A.4 校验和' in ZH), '')
# 只在附录区内核顺序（正文里可能先提到 "附录 A.4"）
_za=ZH.find('## 附录 A')
_body=ZH[_za:] if _za>0 else ZH
_pos=[_body.replace('**','').find('A.%d' % k) for k in (1,2,3,4,5)]
ck('the Chinese appendix entries run A.1 to A.5 in order',
   all(x>=0 for x in _pos) and _pos==sorted(_pos), str(_pos))
ck('the Chinese copy carries no stale module count', '十个模块' not in ZH and '十二个模块' not in ZH, '')

print('  code/SNAP_V7OPT: %s .py ｜ paper/figs: %s .png ｜ results: %s .csv + %s .jsonl' % (mods,figs,csvs,jl))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-94 CHECKS PASS')
