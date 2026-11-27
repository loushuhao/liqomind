# -*- coding: utf-8 -*-
"""Eighty-third audit pass: a path, module or flag named in one copy is named in the other.

The evidence-parity failures found in the last two rounds were all of one shape: the two copies agreed on
the conclusions and differed on the **citations of artefacts**. Round 15 found two code blocks missing from
the Chinese; round 16 found an entire availability section at 151 characters against 3,253, and two
artefact names (`config.txt`, `tabby_env`) that only the English mentioned.

This pass makes the general statement: every backticked identifier that looks like a file, a module or an
environment key must appear in both manuscripts. Translation choices are allowed --- the Chinese may name a
concept rather than a file --- so the allowlist below is explicit and each entry says why."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
E=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
Z=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 允许的差异：中文用两段代码标注同一路径、或按译法处理
ALLOW={
 'allpoints/step_152000/psi_batch.pt':
   'the Chinese splits this into two code spans, `allpoints/step_152000/` and `psi_batch.pt`, '
   'both of which are present',
}
ids=set(re.findall(r'`([A-Za-z_][\w./\-]{3,60})`', E)) | set(re.findall(r'\b([a-z0-9_]+\.py)\b', E))
only=sorted(x for x in ids if x in E and x not in Z and x not in ALLOW)
ck('every artefact identifier in the English copy is named in the Chinese copy', not only,
   str(only[:8]))

# 反向：中文不得凭空引入英文没有的路径
zids=set(re.findall(r'`([A-Za-z_][\w./\-]{3,60})`', Z)) | set(re.findall(r'\b([a-z0-9_]+\.py)\b', Z))
only_z=sorted(x for x in zids if x in Z and x not in E)
ck('the Chinese copy invents no artefact the English lacks', not only_z, str(only_z[:8]))

# 允许清单自身必须仍然必要
for k,v in ALLOW.items():
    ck('allowlisted %r is still English-only as described' % k[:34], k not in Z, 'now present; drop it')

print('  identifiers: EN %d ｜ ZH %d ｜ allowlisted %d' % (len(ids), len(zids), len(ALLOW)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-83 CHECKS PASS')
