# -*- coding: utf-8 -*-
"""Sixty-ninth audit pass: a step number the paper names must be a step that exists.

`145,477` was cited four times as a sampling point and once in an appendix, and no checkpoint at that step
exists: the arm's 15 checkpoints are 6,006 through 152,000 in fixed intervals, and the nearest to the
claimed figure are 146,000 and 152,000. `146,714` was cited as the step of a "best reading" and exists
nowhere either. Both survived every numeric gate, because those gates check values against artefacts and
never check that a *coordinate* exists.

This pass collects the step numbers the manuscripts present as measured points and requires each to appear
in a shipped artefact. Quoted history and declared plans are allowlisted, with the reason."""
import io,os,re,glob
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 已落盘的步号全集
blob=[]
for f in glob.glob(os.path.join(ROOT,'results/**/*'),recursive=True):
    if f.endswith(('.jsonl','.json','.csv','.txt','.log','.md')):
        try: blob.append(io.open(f,encoding='utf-8',errors='ignore').read())
        except Exception: pass
BLOB=''.join(blob).replace(',','')

# 论文里"NNN,NNN steps/步"的步号
def cited(doc):
    return {int(x.replace(',','')) for x in re.findall(r'(?<![\d.,])([\d]{1,3},\d{3})(?=\s*(?:steps|步))', doc)}

# 允许：被引用的历史原话 / 明确声明的计划 / 预算长度
ALLOW={
 34700:'a quoted remark about a run that was still training when written',
  35000:'a declared target for a resumed run',
  46061:'the 754.9M-token arm\'s scheduled length; its last sampled checkpoint is 45,062',
  36000:'a window boundary in the transient description, not a sampled checkpoint',
  134000:'a derived span (152,000 minus 18,018), not a sampled coordinate',
  12978:'a derived span (35,000 minus 22,022) — the seam arm\'s NEW steps, not a sampled coordinate',
}
E=cited(EN); Z=cited(ZH)
print('  step numbers cited as measured: %s' % sorted(E))
missing=sorted(n for n in E if str(n) not in BLOB and n not in ALLOW)
ck('every step number the English paper presents exists in a shipped artefact', not missing, str(missing))
missingz=sorted(n for n in Z if str(n) not in BLOB and n not in ALLOW)
ck('the same holds for the Chinese copy', not missingz, str(missingz))

# allowlist 自身必须仍然成立：那些数确实不在落盘产物里
for n,why in ALLOW.items():
    ck('allowlisted %d is still absent from artefacts (%s)' % (n, why[:26]), str(n) not in BLOB, 'now present; remove from allowlist')

# 明确禁止的两个坐标
for bad in ('145,477','146,714'):
    ck('%r is gone from both manuscripts' % bad, bad not in EN and bad not in ZH, 'still cited')

print('  artefacts scanned: %d files' % len(blob))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-69 CHECKS PASS')
