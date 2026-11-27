# -*- coding: utf-8 -*-
"""Forty-third audit pass: every path the paper points at either ships or is named as an archive.

Two classes of citation. A `results/...` path must exist beside the paper, because that is where the
package keeps its evidence. Anything else --- `ORDERS/...`, `VAULT_.../`, a bare archive member --- is
by construction on the data centre, and the requirement is only that the text says so rather than
implying the reader can open it."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# ---------- 1. every results/ path exists ----------
paths=sorted(set(re.findall(r'`(results/[A-Za-z0-9_./\-]+)`', EN)))
ck('the paper cites paths inside results/', len(paths) >= 15, '%d' % len(paths))
missing=[p for p in paths if not os.path.exists(os.path.join(ROOT,p))]
ck('every cited results/ path exists', not missing, str(missing[:5]))

# ---------- 2. archive-side references are presented as archive-side ----------
ARCHIVE = ('ORDERS/', 'VAULT_', 'allpoints/', 'RTX6000_DYNVAL', 'ORDERS/RTX6000')
arch_refs=[p for p in sorted(set(re.findall(r'`([A-Za-z0-9_./\-]+\.(?:json|jsonl|log|csv|pt|tgz))`', EN)))
           if any(a in p for a in ARCHIVE)]
ck('the paper does reference archive-side artefacts', len(arch_refs) >= 4, '%d' % len(arch_refs))
unannounced=[]
for p in arch_refs:
    ok=False
    for m in re.finditer(re.escape(p), EN):
        # 窗口内的换行必须压平：'data\ncentre' 曾让这条检查误报过
        w=re.sub(r'\s+', ' ', EN[max(0,m.start()-400):m.start()])
        if re.search(r'data cent(re|er)|DC1|archive|holds|archived|ORDERS|VAULT', w, re.I): ok=True; break
    if not ok: unannounced.append(p)
ck('no archive reference pretends to be a local file', not unannounced, str(unannounced[:4]))

# ---------- 3. the Chinese copy cites the same results/ paths ----------
zh_paths=sorted(set(re.findall(r'`(results/[A-Za-z0-9_./\-]+)`', ZH)))
ck('the Chinese copy cites the same results/ paths', set(paths) == set(zh_paths),
   'EN-only %s ｜ ZH-only %s' % (sorted(set(paths)-set(zh_paths))[:3], sorted(set(zh_paths)-set(paths))[:3]))

# ---------- 4. the md5 prefixes still resolve (kept here so the two travel together) ----------
full=set()
for root,_,files in os.walk(os.path.join(ROOT,'results')):
    for f in files:
        try: t=io.open(os.path.join(root,f),encoding='utf-8').read()
        except Exception: continue
        full |= set(re.findall(r'\b[0-9a-f]{32}\b', t))
shorts=sorted(set(re.findall(r'\b([0-9a-f]{16})\b', EN)))
ck('every printed md5 prefix resolves', not [x for x in shorts if not any(h.startswith(x) for h in full)], '')

print('  results paths: %d ｜ archive refs: %d ｜ md5 prefixes: %d' % (len(paths), len(arch_refs), len(shorts)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-43 CHECKS PASS')
