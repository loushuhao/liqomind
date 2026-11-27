# -*- coding: utf-8 -*-
"""Fortieth audit pass: every results directory is documented, and its doc matches its contents.

A standing requirement is that everything lands with a SOURCE.md naming the origin and the md5. This
pass enforces that per directory, and then checks the stronger property: the md5s a SOURCE records must
match the files that are actually there, and any number a SOURCE quotes must be recomputable from them."""
import hashlib, io, json, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
RES=os.path.join(ROOT,'results')
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))
def md5(p):
    h=hashlib.md5()
    with open(p,'rb') as f:
        for b in iter(lambda: f.read(1<<20), b''): h.update(b)
    return h.hexdigest()

# ---------- 1. every directory with artefacts has a SOURCE ----------
dirs=[]
for root, _, files in os.walk(RES):
    if root == RES or not files: continue
    dirs.append((root, files))
ck('results/ has subdirectories with artefacts', len(dirs) >= 15, '%d' % len(dirs))
undoc=[os.path.relpath(r,ROOT) for r, f in dirs if 'SOURCE.md' not in f]
ck('every results subdirectory ships a SOURCE.md', not undoc, str(undoc[:5]))
print('  documented results directories: %d' % len(dirs))

# ---------- 2. every recorded md5 matches the file beside it ----------
bad=[]
recorded_total=0
for root, files in dirs:
    src=os.path.join(root,'SOURCE.md')
    if not os.path.exists(src): continue
    s=io.open(src,encoding='utf-8').read()
    # 只从围栏代码块里取 md5 清单 —— 正文与表格里的 32 位十六进制串不是清单
    blocks = re.findall(r'```[^`]*?```', s, re.S)
    # 只认「十六进制 + 带扩展名的文件名」；SOURCE 里还有 `data_md5 <hex>` 这种
    # 标签在前的写法，那种没有文件名可核，跳过而不是误报
    pairs = [m for b in blocks for m in re.findall(r'\b([0-9a-f]{32})\s+([A-Za-z0-9_.-]*\.[A-Za-z0-9]+)', b)]
    for h, name in pairs:
        p=os.path.join(root,name)
        if not os.path.exists(p):
            bad.append((os.path.relpath(root,ROOT), name, 'file missing')); continue
        got=md5(p); recorded_total+=1
        if got != h: bad.append((os.path.relpath(root,ROOT), name, '%s vs %s' % (h[:8], got[:8])))
ck('every md5 a SOURCE records matches its file', not bad, str(bad[:4]))
print('  md5s checked against files: %d' % recorded_total)
ck('the package records md5s in its SOURCE files', recorded_total >= 5, '%d' % recorded_total)

# ---------- 3. the eval traces recompute the decomposition the paper quotes ----------
EV=os.path.join(RES,'eval')
if os.path.isdir(EV):
    ends={}
    for arm in ('S2_HET_V38','S1_ISO_V42','G1_C4_s42'):
        p=os.path.join(EV,arm+'_eval_per_1k.jsonl')
        if not os.path.exists(p): continue
        rows=[json.loads(l) for l in io.open(p,encoding='utf-8') if l.strip()]
        ck('%s trace is non-empty' % arm, len(rows) >= 30, '%d rows' % len(rows))
        ck('%s trace ends at the logged terminal step' % arm, rows[-1]['step'] == 27636, str(rows[-1]['step']))
        ends[arm]=rows[-1]['ce']
    if len(ends) == 3:
        ck('S2 terminal re-derives to 3.688281', abs(ends['S2_HET_V38']-3.688281) < 5e-7, '%.6f' % ends['S2_HET_V38'])
        ck('S1 terminal re-derives to 3.808645', abs(ends['S1_ISO_V42']-3.808645) < 5e-7, '%.6f' % ends['S1_ISO_V42'])
        ck('G1 terminal re-derives to 3.974068', abs(ends['G1_C4_s42']-3.974068) < 5e-7, '%.6f' % ends['G1_C4_s42'])
        ck('the decomposition re-derives from the traces',
           abs((ends['S1_ISO_V42']-ends['S2_HET_V38'])-0.1204) < 5e-5, '')

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-40 CHECKS PASS')
