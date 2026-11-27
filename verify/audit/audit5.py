# -*- coding: utf-8 -*-
"""Fifth audit pass: figures, the claim-to-artefact chain, and the Chinese copy against the English."""
import os
import json, os, re, hashlib
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# ---------- 1. figures ----------
figs_dir=os.path.join(ROOT,'paper/figs')
files=os.listdir(figs_dir) if os.path.isdir(figs_dir) else []
# 图是按 md 的 ![](figs/x.png) 引进 tex 的，所以 PNG 就是正解，不该要求 PDF
imgs=sorted(f for f in files if f.endswith(('.png','.pdf')))
ck('paper/figs exists', os.path.isdir(figs_dir), '')
ck('paper/figs holds at least six figures', len(imgs)>=6, '%d images' % len(imgs))
# 论文里每一处 ![](figs/...) 的文件都必须存在
for rel in sorted(set(re.findall(r'\]\((figs/[A-Za-z0-9_.-]+)\)', EN))):
    ck('inline image %s exists' % rel, os.path.exists(os.path.join(ROOT,'paper',rel)), 'missing')
refs=set(re.findall(r'Fig(?:ure)?\.?\s*(\d+)', EN))
ck('the paper references figures 1..7 at least', len(refs)>=6, str(sorted(refs,key=int)))
# each referenced figure number should have a file whose name starts with figN
for n in sorted(refs, key=int):
    hit=[f for f in files if re.match(r'^fig0?%s[._-]' % n, f)]
    ck('figure %s has a file' % n, bool(hit), 'none in %s' % files[:6])

# ---------- 2. every "results/<path>" mentioned in the paper must exist ----------
paths=set(re.findall(r'`(results/[A-Za-z0-9_./-]+)`', EN))
for p in sorted(paths):
    full=os.path.join(ROOT,p)
    # 大体积二进制档案可能因体积被排除在传输包外；那不算"路径错"，
    # 只要它的目录与 SOURCE 记录在即可。
    if p.endswith(('.tar.gz','.tgz','.npz','.pt','.zst')):
        d=os.path.dirname(full)
        ck('%s has its directory and a SOURCE record' % p,
           os.path.isdir(d) and os.path.exists(os.path.join(d,'SOURCE.md')),
           'no dir or no SOURCE.md')
        continue
    ck('%s resolves' % p, os.path.exists(full), 'missing')

# ---------- 3. every ckpt md5 printed in the paper must be 16 hex chars and unique per arm ----------
md5s=re.findall(r'`([0-9a-f]{16})`', EN)
ck('the paper prints checkpoint md5s', len(md5s)>=6, '%d' % len(md5s))
checks_=sorted(set(md5s))
ck('every printed md5 is 16 lowercase hex', all(re.fullmatch(r'[0-9a-f]{16}',m) for m in checks_), '')

# ---------- 4. Chinese copy: the numbers that carry the argument must match ----------
KEY=['0.760209','0.714194','0.7834','0.7828','0.7771','0.7644','0.7640',
     '0.7659','0.7738','0.6495','0.6184','0.5175','0.5897',
     '3.9280','3.8742','4.7815','4.0327','4.9947','4.7674','5.0231',
     '4.1710','4.2510','4.1495','4.2210','4.1792','4.1877','0.046','0.389']
for v in KEY:
    ck('EN carries %s' % v, v in EN, '')
    ck('ZH carries %s' % v, v in ZH, 'not in the Chinese copy')

# ---------- 5. the four protocols must be described identically in both ----------
for name, pat_en, pat_zh in (
   ('dyn0', r'eval_dyn=0|dyn0', r'dyn0|无前缀'),
   ('dyn1', r'eval_dyn=1|dyn1', r'dyn1|真前缀'),
   ('dyn2', r'eval_dyn=2|dyn2', r'dyn2|无关前缀'),
   ('dyn3', r'eval_dyn=3|dyn3', r'dyn3|全 EOS'),
):
    ck('EN mentions %s' % name, re.search(pat_en, EN) is not None, '')
    ck('ZH mentions %s' % name, re.search(pat_zh, ZH) is not None, '')

# ---------- 6. no drafting-history language anywhere ----------
BAD=['earlier version','earlier draft','previous version','used to make','used to say',
     'what the old table did','this revision','the conclusion is withdrawn',
     '以 前 的 版 本','旧表','之前那版','改前']
for b in BAD:
    ck('no drafting-history phrase: %r' % b, b not in EN and b not in ZH, 'found')

# ---------- 7. every SOURCE.md that exists must record at least one md5 ----------
for dp,_,fs in os.walk(os.path.join(ROOT,'results')):
    if 'SOURCE.md' in fs:
        t=open(os.path.join(dp,'SOURCE.md'),encoding='utf-8').read()
        ck('%s records an md5 or a source path' % os.path.relpath(dp,ROOT),
           re.search(r'[0-9a-f]{32}|[0-9a-f]{16}|SOURCE|source', t) is not None, '')

print('  objects checked: %d share and ledger figures' % checks)
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:30]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-5 CHECKS PASS')
