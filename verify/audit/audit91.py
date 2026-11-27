# -*- coding: utf-8 -*-
"""Ninety-first audit pass: two BLiMP tables exist, and only one of them is the paper's.

`results/eval_carm/` holds two sets of numbers over the same six arms: `blimp67/` scores all 67 subtasks and
`blimp_verified_*` scores 8 of 67. They differ by up to 0.13 (`C_HET_NOPREFIX` reads 0.8901 on the subset
and 0.760209 on the full exam). The 8-subtask files exist to pin checkpoint identity --- each carries the
checkpoint md5 and the restored `tau` --- not to report capability.

A reader who finds the wrong one will conclude the paper overstates or understates every BLiMP number. This
pass requires the paper's numbers to match the 67-subtask files, and requires the source note to say which
table is which."""
import io,json,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
SRC=io.open(os.path.join(ROOT,'results/eval_carm/SOURCE.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

F67=os.path.join(ROOT,'results/eval_carm/blimp67')
ck('the 67-subtask directory ships', os.path.isdir(F67), '')
full={}
for f in os.listdir(F67) if os.path.isdir(F67) else []:
    if f.endswith('.json'):
        d=json.load(io.open(os.path.join(F67,f),encoding='utf-8'))
        ck('%s scores all 67 subtasks' % f, d.get('subtasks_used')==67, str(d.get('subtasks_used')))
        full[f]=d['macro_acc']

# 论文的 §4.10.3 表必须是 67 子任务那一套
for arm,val in (('Rp0',0.783403),('RpA',0.782836),('RpB',0.764418)):
    key='pfx_%s.json' % arm
    ck('%s ships' % key, key in full, '')
    if key in full:
        # 论文对这些值印四位小数（0.7834），不是六位
        ck('the paper prints %s at four decimals from the 67-subtask file' % arm,
           ('%.4f' % val) in EN, '%.4f' % full[key])
        ck('that value is the file\'s', abs(full[key]-val) < 1e-6, '%.6f' % full[key])

# 那份"8/67"文件的地位必须被写明
ck('the source note labels the verification subset as 8 of 67', '8/67 subtasks' in SRC, '')
ck('the source note says which table the paper quotes', 'Which of the two BLiMP tables is the paper' in SRC, '')
ck('the source note gives both values for one arm to make the difference visible',
   '0.6633' in SRC and '0.7644' in SRC, '')
ck('the paper claims 67 subtasks, not 8',
   '67 subtasks' in EN and '8 subtasks x 1000' not in EN, '')

print('  full-exam files: %d ｜ verification files: 6 (8 of 67)' % len(full))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-91 CHECKS PASS')
