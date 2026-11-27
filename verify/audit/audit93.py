# -*- coding: utf-8 -*-
"""Ninety-third audit pass: a directory's SOURCE.md accounts for the files in it.

The availability section promises that "each directory carries its own `SOURCE.md` giving the source machine,
the original path, the md5, the byte count, the sentences of this paper it supports". That promise is what
makes a shipped `results/` tree navigable rather than a pile of files.

`results/eval_carm/blimp67/` held thirteen result files and its SOURCE.md tabulated five of them --- omitting
the two the paper's headline comparison rests on (`C_HET_NOPREFIX` 0.760209 and `C2_GPT2_FWBIG` 0.714194)
and the `R+C` row. The rest were covered only by a filename *pattern*, which is not an inventory.

This pass requires every result file in a directory that ships a SOURCE.md to be named there."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
RESULTS=os.path.join(ROOT,'results')
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

dirs=[d for d,_,fs in os.walk(RESULTS) if 'SOURCE.md' in fs]
ck('directories shipping a SOURCE.md', len(dirs) >= 15, '%d' % len(dirs))

# 数据文件必须被 SOURCE.md 点名；SOURE.md 自身、嵌套的 *.SOURCE.md、以及 _archive/ 例外
DATA=re.compile(r'\.(json|jsonl|csv|log|txt|npy|gz|png)$')
unlisted=[]
for d in sorted(dirs):
    src=io.open(os.path.join(d,'SOURCE.md'),encoding='utf-8').read()
    for f in sorted(os.listdir(d)):
        p=os.path.join(d,f)
        if not os.path.isfile(p) or f=='SOURCE.md': continue
        if not DATA.search(f): continue
        if f.endswith('.SOURCE.md'): continue
        if '_archive' in d: continue
        if f not in src: unlisted.append((os.path.relpath(d,RESULTS), f))
ck('every data file in a documented directory is named in its SOURCE.md',
   not unlisted, str(unlisted[:6]))

# blimp67 的具体四行必须在
SRC=io.open(os.path.join(RESULTS,'eval_carm/blimp67/SOURCE.md'),encoding='utf-8').read()
for v in ('0.760209','0.714194','0.777090','0.764015'):
    ck('the blimp67 note tabulates %s' % v, v in SRC, '')
for f in ('pfx_Rp0_eos','pfx_Rp0_unrel','pfx_RpA_eos','pfx_RpA_unrel'):
    ck('the blimp67 note accounts for %s' % f, f in SRC, '')
ck('it explains what the _eos prefix costs', 'wrong *kind*' in SRC or 'wrong kind' in SRC, '')

print('  documented directories: %d ｜ unlisted data files: %d' % (len(dirs), len(unlisted)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-93 CHECKS PASS')
