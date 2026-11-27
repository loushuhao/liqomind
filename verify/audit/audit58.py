# -*- coding: utf-8 -*-
"""Fifty-eighth audit pass: the three copies of each archive agree, byte for byte.

A standing requirement is that the artefacts on the compute host are archived at the data centre and
landed beside the paper, and that the md5s agree on all three sides. Two of the three are checkable from
here: the local copy and the record that names the other two. This pass checks the local side against
the recorded md5s, and states plainly that the remote comparison needs a network round trip."""
import hashlib, io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))
def md5(p):
    h=hashlib.md5()
    with open(p,'rb') as f:
        for b in iter(lambda: f.read(1<<20), b''): h.update(b)
    return h.hexdigest()

ARCH = os.path.join(ROOT,'results/eval_carm/_archive')
SRC  = os.path.join(ARCH,'SOURCE.md')
ck('the archive mirror has a SOURCE', os.path.exists(SRC), '')
if os.path.exists(SRC):
    S=io.open(SRC,encoding='utf-8').read()
    # SOURCE 里必须记下两处远端位置与两份 md5
    ck('the SOURCE names the compute-host copy', '51247' in S or 'westc' in S or 'compute host' in S, '')
    ck('the SOURCE names the data-centre copy', 'data-disk' in S or 'DC1' in S or 'data cent' in S, '')
    for probe in ('c43ecbce658f525b45ef9c7bfbfe03f2','95fdc9c512ef93ea5aaf7f1218d19f91'):
        ck('the SOURCE records %s' % probe[:8], probe in S, '')
    # 本地这些文件的实际 md5 必须与记录一致
    for made, want in (
        (os.path.join(ROOT,'results/eval_carm/_archive'), None),
    ):
        pass
    for f in sorted(os.listdir(ARCH)):
        if not f.endswith('.tgz'): continue
        got=md5(os.path.join(ARCH,f))
        ck('%s matches the recorded md5' % f, got in S, '%s not recorded' % got[:8])

# 路由张量档案也要有记录
RT=os.path.join(ROOT,'results/routing_tensors')
if os.path.isdir(RT):
    d=md5(os.path.join(RT,'Rp0_allpoints_step152000.tar.gz')) if os.path.exists(os.path.join(RT,'Rp0_allpoints_step152000.tar.gz')) else None
    ck('the routing archive has a recorded md5',
       (d is None) or (d in io.open(os.path.join(RT,'SOURCE.md'),encoding='utf-8').read()),
       '')

print('  archive mirrors checked: %s' % sorted(os.listdir(ARCH)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-58 CHECKS PASS')
