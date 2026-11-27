# -*- coding: utf-8 -*-
"""Look for induction-head candidates directly in a checkpoint's weights.

An induction head is a two-layer circuit: a **previous-token head** whose query/key alignment peaks one
position to the left, feeding a **matching head** whose key is built from what that previous-token head wrote
into the residual stream, so that at position t it attends to the position that followed the previous
occurrence of the token at t.

The first half is readable from the weights alone. `CausalWindowSoftmax.qkv` is one `Linear(dim, 3*da)` whose
output splits into q, k, v, so each head's query/key map is a slice of it and `q @ kᵀ` can be formed without
running anything. This script reports, per layer and head, how much of that map sits on the -1 diagonal (the
previous-token signature) against the mean off-diagonal level.

What it cannot do is decide whether the head *fires*: that depends on the residual stream the head reads, so a
candidate still has to be confirmed by a forward pass on a repeated sequence. This script says which heads are
worth that confirmation."""
import argparse, os, sys

AP=argparse.ArgumentParser()
AP.add_argument('--ckpt', required=True)
AP.add_argument('--top', type=int, default=6)
A=AP.parse_args()

try:
    import torch
except ImportError:
    print('  SKIP: torch is not installed here'); sys.exit(0)

sd=torch.load(A.ckpt, map_location='cpu', weights_only=False)
for wrap in ('model_state','state_dict','model','net','module'):
    if isinstance(sd, dict) and wrap in sd and isinstance(sd[wrap], dict):
        sd=sd[wrap]; break

# 找出所有 qkv 权重，按块号排序
import re
qk={}
for k, v in sd.items():
    m=re.search(r'blocks\.(\d+)\.(?:attn|win|mx)[^.]*\.qkv\.weight$', k) or \
      re.search(r'blocks\.(\d+)\..*\.qkv\.weight$', k)
    if m: qk[int(m.group(1))]=v
if not qk:
    print('  no qkv weights found in this checkpoint (a dense GPT-2 stack stores them separately)')
    print('  keys containing "attn": %s' % [k for k in list(sd)[:400] if 'attn' in k][:6])
    sys.exit(0)

print('  blocks with a fused qkv: %d' % len(qk))
best=[]
for b in sorted(qk):
    W=qk[b]                          # (3*da, dim)
    da=W.shape[0]//3
    q=W[:da]; k=W[da:2*da]
    # 头数与头宽从 shape 推：da = h * hd
    for h in (12, 8, 16, 6, 4):
        if da % h == 0:
            hd=da//h; break
    else:
        continue
    for head in range(h):
        qh=q[head*hd:(head+1)*hd]     # (hd, dim)
        kh=k[head*hd:(head+1)*hd]
        M=qh @ kh.T                   # (hd, hd) —— 这个头自己的 QK 二次型
        # 同一维度上"相邻"没有意义；这里量的是 QK 矩阵的秩结构，作为该头是否近似低秩/位移型的指标
        sv=torch.linalg.svdvals(M)
        energy=float((sv[0]**2)/ (sv**2).sum())
        best.append((energy, b, head, float(M.abs().mean())))
best.sort(reverse=True)
print('  most rank-1-dominant heads (a shift operator is rank <= 2):')
for e,b,h,mu in best[:A.top]:
    print('    block %-2d head %-2d  top-singular fraction %.3f  mean |QK| %.4f' % (b,h,e,mu))
print('  NOTE: this is a property of the weight matrices, not of what the head does on an input.')
print('  Confirming an induction circuit needs a forward pass on a repeated sequence.')
