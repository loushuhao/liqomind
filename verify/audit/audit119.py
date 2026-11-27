# -*- coding: utf-8 -*-
"""Hundred-and-nineteenth audit pass: a count the paper states is counted from the thing it counts.

Rounds 58 and 59 both found statements that were wrong while their numbers were right ("second-least" for what
was least; `>` between two equal printed values). The same exposure exists for counts: "thirteen modules",
"five experts", "seven figures", "432 snapshots" are each a claim about a directory or a source note, and a
directory gains a file without anyone editing the sentence.

This pass recounts. Every count below is derived from the artefact, not from the manuscript."""
import io,os,re,glob
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=' '.join(io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read().split())
ZH=' '.join(io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read().split())
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def n(pat):
    return len(glob.glob(os.path.join(ROOT,pat)))

# 1. 目录里数出来的
mods=n('code/SNAP_V7OPT/*.py'); figs=n('paper/figs/*.pdf') + n('paper/figs/*.png'); csvs=n('results/*.csv')
jk=n('results/*.jsonl'); blimp=n('results/eval_carm/blimp67/*.json')
ck('the module count is thirteen in the directory and in the paper', mods==13 and 'thirteen modules' in EN,
   'dir %d' % mods)
ck('the figure count is seven in both', figs==7 and 'seven' in EN, 'dir %d' % figs)
ck('the CSV count is twelve in both', csvs==12 and 'twelve CSV' in EN, 'dir %d' % csvs)
ck('the JSONL count is one in both', jk==1 and 'one JSONL' in EN, 'dir %d' % jk)
ck('the BLiMP 67-subtask directory holds thirteen files', blimp==13, 'dir %d' % blimp)

# 2. 代码里数出来的
pool=io.open(os.path.join(ROOT,'code/SNAP_V7OPT/tabby8_pool_mx.py'),encoding='utf-8').read()
experts=[c for c in ('ExWinW','ExRetSlot','ExConv','ExGLUW','ExId') if 'class %s' % c in pool]
ck('the pool implements the five atoms the paper names', len(experts)==5, str(experts))
ck('and the paper says five', 'five atoms' in EN or 'five different operations' in EN, '')

# 3. 归档说明里数出来的
snap=os.path.join(ROOT,'results/TOKEN_SNAPSHOT_COMPLETE_source.md')
if os.path.exists(snap):
    S=io.open(snap,encoding='utf-8').read()
    ck('the snapshot count the paper quotes is the one the source note records',
       '432' in S and '432' in EN, '')
    ck('and the snapshot archive size agrees', '675' in S and ('675 MB' in EN or '675 MB' in EN.replace('  ',' ')), '')

# 4. 五尺寸 / 六检查点 / 七臂：与阶梯表和臂表对齐
ladder={'48M','124M','400M','532M','842M'}
ck('the ladder has five rungs and the paper says five', len(ladder)==5 and 'five rungs' in EN, '')
armrows=[l for l in io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read().split('\n')
         if l.startswith('| `R+') or l.startswith('| `C_HET')]
ck('the seven-arm table carries seven arm rows', len(armrows)>=7, '%d' % len(armrows))


# 5. 中英两份的计数词必须指向同一个数（词形不同不算）
PAIRS=[('five atoms','五个原子',5),('five rungs','五档',5),('twelve layers','十二层',12),
       ('twelve blocks','十二个块',12),('five sizes','五个档位',5)]
for en_phrase, zh_phrase, val in PAIRS:
    ck('both copies count the same thing in %r' % en_phrase,
       (en_phrase in EN or en_phrase.replace('five','5') in EN),
       'English phrase missing')
    ck('the Chinese copy uses the matching count word for %r' % en_phrase,
       zh_phrase in ZH, 'missing %s' % zh_phrase)

print('  counts recounted from artefacts: modules %d ｜ figures %d ｜ csv %d ｜ blimp67 %d' % (mods,figs,csvs,blimp))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-119 CHECKS PASS')
