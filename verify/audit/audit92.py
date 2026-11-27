# -*- coding: utf-8 -*-
"""Ninety-second audit pass: a filename is not a model.

The BLiMP records name the checkpoint file each run loaded: `cur_Rp0.pt`, `cur_Rp0_eos.pt`,
`cur_Rp0_unrel.pt`, `cur_pfx.pt`, `cur_np.pt`, `cur_C_HET_S2ENV.pt`. Four of those names carry the same md5,
which means the "difference" between their rows is a difference of 511-token prefix, not of weights. A
reader who treats the name as the identity will read the four R+0 rows as four models.

The inverse error is worse and is what this pass primarily guards: one name with two md5s would mean a
result file was produced by a checkpoint other than the one it names."""
import io,json,glob,os,collections
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

byfile=collections.defaultdict(set); bymd=collections.defaultdict(set); n=0
for f in glob.glob(os.path.join(ROOT,'results/**/*.json'),recursive=True):
    try: d=json.load(io.open(f,encoding='utf-8'))
    except Exception: continue
    if not isinstance(d,dict): continue
    ck_=str(d.get('ckpt') or ''); md=d.get('ckpt_md5')
    if not (ck_ and md): continue
    n+=1
    byfile[ck_.split('/')[-1]].add(md[:16]); bymd[md[:16]].add(ck_.split('/')[-1])

ck('the records carry checkpoint identities', n >= 10, '%d records' % n)
one= [k for k,v in byfile.items() if len(v)>1]
ck('no filename carries two different checkpoints', not one, str(one[:4]))

# 别名组必须被文档说明
SRC=io.open(os.path.join(ROOT,'results/eval_carm/SOURCE.md'),encoding='utf-8').read()
aliases={m:sorted(v) for m,v in bymd.items() if len(v)>1}
ck('the aliases are documented', 'Four file names, one set of weights' in SRC, '')
ck('the documentation names the largest alias group',
   'cur_Rp0.pt' in SRC and 'cur_pfx.pt' in SRC and 'd11137caaca22ae2' in SRC, '')
ck('it says a shared md5 means a protocol difference, not a model difference',
   'never of model' in SRC, '')

# 论文不得把两个同 md5 的臂当成两个模型来比较
ck('the paper does not treat the prefix variants as separate models',
   'cur_Rp0_eos' not in io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read(), '')

print('  records with identity: %d ｜ alias groups: %d ｜ filenames with two md5s: %d'
      % (n, len(aliases), len(one)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-92 CHECKS PASS')
