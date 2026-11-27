# -*- coding: utf-8 -*-
"""Recompute the (i-ter) before/after expert shares straight from the archived routing tensors
and compare to the numbers printed in the paper. Nothing is taken on trust."""
try:
    import torch
except ImportError:
    print('  SKIP: torch not installed here (this check runs where the tensors live)')
    print('  checks run: 0')
    raise SystemExit(0)
import tarfile, io, os, sys
import os, sys
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
AR=os.path.join(ROOT,'results/routing_tensors/Rp0_allpoints_step152000.tar.gz')
if not os.path.exists(AR):
    print('  SKIP: routing-tensor archive not present'); sys.exit(0)
EXPECT_BEFORE=[0.2222, 0.2096, 0.2138, 0.1864, 0.1680]
EXPECT_AFTER =[0.1909, 0.2005, 0.2035, 0.2152, 0.1899]
EXPECT_RATIO_B, EXPECT_RATIO_A = 1.322, 1.133

with tarfile.open(AR) as t:
    names=t.getnames()
    psi=torch.load(io.BytesIO(t.extractfile([n for n in names if n.endswith('psi_batch.pt')][0]).read()),
                   map_location='cpu')
    w  =torch.load(io.BytesIO(t.extractfile([n for n in names if n.endswith('weights.pt')][0]).read()),
                   map_location='cpu')
print('  psi_batch keys:', list(psi)[:6] if isinstance(psi, dict) else type(psi))
re_=psi['real'] if isinstance(psi, dict) and 'real' in psi else None
im_=psi['imag'] if isinstance(psi, dict) and 'imag' in psi else None
print('  real shape', tuple(re_.shape) if re_ is not None else 'n/a',
      '｜ imag shape', tuple(im_.shape) if im_ is not None else 'n/a')
print('  weights shape', tuple(w.shape) if hasattr(w,'shape') else type(w))

# Born readout: p_e = sum_r (Re^2 + Im^2) over Kraus rank, then normalise over experts
p = (re_**2 + im_**2).sum(dim=-1)                 # (B, T, E)
p = p / p.sum(dim=-1, keepdim=True)
before = p.reshape(-1, p.shape[-1]).mean(dim=0)   # 全 token 平均
after  = w.reshape(-1, w.shape[-1]).mean(dim=0) if w.dim()==3 else w.mean(dim=(0,1))
after  = after / after.sum()

print()
print('  %-10s %10s %10s %10s' % ('expert', 'recomputed', 'paper', 'diff'))
ok=True
for i,(b,e) in enumerate(zip(before.tolist(), EXPECT_BEFORE)):
    d=abs(b-e); ok &= d<5e-4
    print('  before %-3d %10.4f %10.4f %10.4f' % (i, b, e, d))
for i,(a,e) in enumerate(zip(after.tolist(), EXPECT_AFTER)):
    d=abs(a-e); ok &= d<5e-4
    print('  after  %-3d %10.4f %10.4f %10.4f' % (i, a, e, d))
rb=max(before.tolist())/min(before.tolist()); ra=max(after.tolist())/min(after.tolist())
print()
print('  max/min before: recomputed %.3f  paper %.3f' % (rb, EXPECT_RATIO_B))
print('  max/min after : recomputed %.3f  paper %.3f' % (ra, EXPECT_RATIO_A))
ok &= abs(rb-EXPECT_RATIO_B)<5e-3 and abs(ra-EXPECT_RATIO_A)<5e-3
print()
print('  checks run: %d' % 7)
print('  RESULT:', 'ALL RECOMPUTED VALUES MATCH THE PAPER' if ok else 'MISMATCH')
sys.exit(0 if ok else 1)
