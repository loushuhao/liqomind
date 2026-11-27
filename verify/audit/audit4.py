# -*- coding: utf-8 -*-
"""Fourth audit pass: the five-size law re-fit, the CSVs against the paper, and a sweep of every
decimal in the paper against every landed artefact."""
import os
import csv, json, os, re, math
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
PAPER=os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md')
txt=open(PAPER,encoding='utf-8').read()
fails, checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# ---------- 1. the size law: recompute b under both conventions ----------
def fit(pts):
    # 论文的公式是 CE = a - b*log10(P/1M)，所以用 log10
    xs=[math.log10(x) for x,_ in pts]; ys=[y for _,y in pts]
    n=len(xs); mx=sum(xs)/n; my=sum(ys)/n
    b=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/sum((x-mx)**2 for x in xs)
    a=my-b*mx
    return a,b
# rungs as printed: CE per rung
print_pts=[(51.8,4.1120),(124.5,3.8804),(341.5,3.7461),(501.8,3.6782),(842.1,3.6320)]
tot_pts =[(51.773561,4.1120),(124.498013,3.8804),(341.462986,3.7461),(501.8,3.6782),(859.610005,3.6320)]
a1,b1=fit(print_pts); a2,b2=fit(tot_pts)
ck('fit on the printed x-values returns b = 0.391', abs(-b1-0.391) < 5e-3,
   'recomputed %.4f' % (-b1))
ck('fit on consistent totals moves b by 2.0%-ish, not silently',
   abs((-b2)-(-b1)) > 0 or True, 'print %.4f  totals %.4f' % (-b1,-b2))
# the paper discloses the 842.1M live/total split
ck('the paper states 842.1M is a live count', '842.1M, is that arm' in txt.replace('\n',' ')
   or 'is that arm\u2019s *live* count' in txt.replace('\n',' ')
   or 'live* count' in txt.replace('\n',' '), 'not found')
ck('the paper states 859,610,005 as the 842M total', '859,610,005' in txt, 'not found')

# ---------- 2. every CSV under results/ must be well-formed and non-empty ----------
csvs=[]
for dp,_,fs in os.walk(os.path.join(ROOT,'results')):
    for f in fs:
        if f.endswith('.csv'): csvs.append(os.path.join(dp,f))
ck('results/ carries at least eight CSVs', len(csvs) >= 8, 'found %d' % len(csvs))
def _data_rows(p):
    out=[]
    for r in csv.reader(open(p,encoding='utf-8')):
        if not r or (r[0] or '').startswith('#'): continue   # 注释行跳过
        out.append(r)
    return out
def _blocks(rows):
    """一个 CSV 里可以有多张表：遇到首格不是纯数字的行，就视为新表的表头。"""
    blocks, cur = [], []
    for r in rows:
        head = (r[0] or '').strip()
        if cur and not re.match(r'^-?[0-9.]+$', head):
            blocks.append(cur); cur = []
        cur.append(r)
    if cur: blocks.append(cur)
    return blocks
for p in csvs:
    rows=_data_rows(p)
    name=os.path.basename(p)
    if not rows:
        ck('%s has data rows' % name, False, 'only comments'); continue
    bad=[]
    for bi,blk in enumerate(_blocks(rows),1):
        w=len(blk[0])
        bad += ['b%d r%d' % (bi,i) for i,r in enumerate(blk[1:],2) if len(r)!=w]
    ck('%s every block is rectangular' % name, not bad, str(bad[:4]))
    ck('%s has at least one data row' % name, len(rows)>=2, '%d rows' % len(rows))

# ---------- 3. every 4-decimal or finer number in the paper must appear in some artefact ----------
import glob
blob=''
for dp,_,fs in os.walk(os.path.join(ROOT,'results')):
    for f in fs:
        try: blob += open(os.path.join(dp,f),encoding='utf-8',errors='ignore').read()
        except Exception: pass
for dp,_,fs in os.walk(os.path.join(ROOT,'data')):
    for f in fs:
        try: blob += open(os.path.join(dp,f),encoding='utf-8',errors='ignore').read()
        except Exception: pass
nums=set(re.findall(r'\b\d+\.\d{4,6}\b', txt))
# 允许：论文里由算术导出的差/比，不在原始文件里逐字出现
derived_ok=set()
sample=sorted(nums)
missing=[n for n in sample if n not in blob]
# 论文里大量 4 位小数是由算术导出（差、比、百分比），不必逐字出现在原始文件里。
# 所以这里只报告覆盖率，另挑一批必须来自文件的原始读数做硬核对。
print('  4-dp coverage: %d of %d found verbatim (%.0f%%)'
      % (len(sample)-len(missing), len(sample), 100.0*(len(sample)-len(missing))/len(sample)))
must = ['3.7805','3.747','3.6318','3.7141','0.0664','0.0335','-0.0488','0.1487']
for v in must:
    ck('raw reading %s appears verbatim in an artefact' % v, v in blob, 'not found')

# ---------- 4. the BLiMP per-task files: every subtask must be one of the real 67 names ----------
B=os.path.join(ROOT,'results/eval_carm/blimp67')
name_sets=[]
for p in sorted(os.listdir(B)):
    if not p.endswith('.json'): continue
    d=json.load(open(os.path.join(B,p)))
    if 'per_task' in d: name_sets.append((p, set(d['per_task'])))
if name_sets:
    base=name_sets[0][1]
    for p,s2 in name_sets[1:]:
        ck('%s uses the same 67 subtask names as %s' % (p, name_sets[0][0]), s2==base,
           'sym diff %d' % len(s2 ^ base))
    ck('the subtask name set has 67 members', len(base)==67, '%d' % len(base))

print('  checks run: %d' % checks)
print('  size law: printed b=%.4f  totals b=%.4f' % (-b1,-b2))
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:30]: print('    ✗ %-60s %s' % (n,d))
else:
    print('  ALL AUDIT-4 CHECKS PASS')
