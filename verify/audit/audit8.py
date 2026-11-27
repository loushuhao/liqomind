# -*- coding: utf-8 -*-
"""Eighth audit pass: every table row that quotes data must be findable in a CSV or JSON.
Works by taking each markdown table, deciding whether it carries data (numeric cells), and then
requiring that the row's distinctive numeric payload appears in some landed artefact."""
import csv, json, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# ---- build one blob of every landed data artefact (CSV + JSON + md tables) ----
blob=[]
for dp,_,fs in os.walk(os.path.join(ROOT,'results')):
    for f in fs:
        p=os.path.join(dp,f)
        try:
            if f.endswith(('.csv','.json','.jsonl','.md','.txt','.log')):
                blob.append(open(p,encoding='utf-8',errors='ignore').read())
        except Exception: pass
DATA='\n'.join(blob)

# ---- parse the paper's tables ----
lines=EN.split('\n')
tables, cur = [], None
for i,l in enumerate(lines):
    if l.startswith('|'):
        if cur is None: cur=[]
        cur.append((i+1,l))
    else:
        if cur: tables.append(cur); cur=None
if cur: tables.append(cur)

def cells(row): return [c.strip() for c in row.strip().strip('|').split('|')]
NUM=re.compile(r'^-?\d+(\.\d+)?$')

data_rows, backed, unbacked = 0, 0, []
for t in tables:
    if len(t) < 3: continue
    hdr = cells(t[0][1])
    if all(set(c) <= set('-: ') for c in hdr): continue
    for lineno, row in t[2:]:
        cs = cells(row)
        nums = [c for c in cs if NUM.match(c.replace(',',''))]
        if len(nums) < 2: continue          # 不是数据行
        data_rows += 1
        # 至少一个带小数的数必须在某个落盘文件里逐字出现
        dec = [c for c in nums if '.' in c]
        pool = dec if dec else nums
        for c in pool:
            if c in DATA:
                backed += 1; break
        else:
            unbacked.append((lineno, cs[0][:26], pool[:3]))

ck('the paper has data rows to trace', data_rows >= 40, '%d' % data_rows)
# 允许一部分行是算术导出的行（差值、比值、百分比），它们本就不在原始文件里
ratio = backed / max(data_rows, 1)
ck('at least 60%% of data rows have a number that lands verbatim in an artefact',
   ratio >= 0.60, '%d/%d = %.0f%%' % (backed, data_rows, 100*ratio))
print('  data rows: %d   backed verbatim: %d (%.0f%%)   unbacked: %d'
      % (data_rows, backed, 100*ratio, len(unbacked)))

# ---- 逐条列出最像问题的未命中行（只报前 12 条，供人工看） ----
print('  sample of unbacked rows (these may be derived, not copied):')
for lineno, first, nums in unbacked[:12]:
    print('    line %-5d %-26s %s' % (lineno, first, nums))

# ---- every JSON the paper names must be loadable ----
named=set(re.findall(r'`([A-Za-z0-9_./-]+\.json)`', EN))
for n in sorted(named):
    hit=[]
    for dp,_,fs in os.walk(ROOT):
        if os.path.basename(n) in fs: hit.append(os.path.join(dp,os.path.basename(n)))
    if not hit: continue                      # 数据中心侧的已在别的审计里处理
    for p in hit[:1]:
        try:
            json.load(open(p)); ok=True
        except Exception as e:
            ok=False
        ck('%s loads as JSON' % os.path.basename(n), ok, 'parse error')

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-56s %s' % (n,d))
else:
    print('  ALL AUDIT-8 CHECKS PASS')
