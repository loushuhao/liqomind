# -*- coding: utf-8 -*-
"""Twenty-seventh audit pass: the archive mirrors.

The two tarballs that hold the raw exam artefacts exist on the compute host, on the data centre and
in this package. Their md5s are recorded; this pass checks the local copies still hash to the
recorded value, and that the record states where the other two copies live."""
import hashlib, io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
D=os.path.join(ROOT,'results/eval_carm/_archive')
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))
def md5(p):
    h=hashlib.md5()
    with open(p,'rb') as f:
        for b in iter(lambda: f.read(1<<20), b''): h.update(b)
    return h.hexdigest()

ck('the archive directory ships', os.path.isdir(D), D)
src=os.path.join(D,'SOURCE.md')
ck('the archive has a SOURCE record', os.path.exists(src), '')
if not (os.path.isdir(D) and os.path.exists(src)):
    print('  checks run: %d' % checks); raise SystemExit(1)
S=io.open(src,encoding='utf-8').read()

# 1. each recorded md5 must match the local file
recorded=dict(re.findall(r'\|\s*`([A-Za-z0-9_.-]+\.tgz)`\s*\|\s*[\d,]+\s*\|\s*`([0-9a-f]{32})`', S))
ck('the record lists both archives', len(recorded)>=2, str(list(recorded)))
for name, want in recorded.items():
    p=os.path.join(D,name)
    ck('%s exists locally' % name, os.path.exists(p), '')
    if os.path.exists(p):
        got=md5(p)
        ck('%s hashes to its recorded md5' % name, got==want, '%s vs %s' % (got[:12], want[:12]))

# 2. the record must say where the other two copies are
for where in ('51247', 'data centre', 'data-disk'):
    ck('the record names the %s copy' % where, where.lower() in S.lower(), 'not named')

# 3. the unpacked evidence must be present and non-empty
ev=[f for f in os.listdir(D) if f.startswith('ev_') and f.endswith('.txt')]
ck('the twelve evaluation outputs are unpacked', len(ev)>=12, '%d' % len(ev))
for f in sorted(ev)[:3]:
    p=os.path.join(D,f)
    ck('%s is non-empty' % f, os.path.getsize(p)>1000, '%d B' % os.path.getsize(p))

# 4. every unpacked evaluation must contain a dyn= line
for f in sorted(ev):
    t=io.open(os.path.join(D,f),encoding='utf-8',errors='ignore').read()
    ck('%s records its protocol' % f, 'eval_dyn=' in t, 'no eval_dyn line')

print('  checks run: %d' % checks)
print('  archives: %d ｜ unpacked evaluations: %d' % (len(recorded), len(ev)))
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-27 CHECKS PASS')
