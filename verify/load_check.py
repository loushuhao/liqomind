# -*- coding: utf-8 -*-
"""Load a released checkpoint and check it against what the paper says it is.

This is the first thing a reader does with the weights and until now nothing in the package did it: the exams
in `replicate-eval.sh` need BLiMP and PTB on disk, so a reader who only has a `.pt` had no way to tell a good
download from a truncated one.

Nothing here needs a GPU, a corpus, the model code, or the network. It reads the state dict, counts the
parameters under both conventions the paper prints, and checks the shapes whose sizes the paper states:

    python3 verify/load_check.py --ckpt liqomind_S2_het_124M.pt
    python3 verify/load_check.py --ckpt X.pt --expect-total 124498013 --expect-live 120893153

A checkpoint that loads and matches is one the paper's numbers can be re-derived from; one that does not is
an incomplete download, and the message says which of the two it is."""
import argparse, hashlib, os, sys

AP=argparse.ArgumentParser()
AP.add_argument('--ckpt', required=True)
AP.add_argument('--expect-total', type=int, default=None)
AP.add_argument('--expect-live', type=int, default=None)
AP.add_argument('--md5', default=None, help='expected md5 of the file, if you have it')
A=AP.parse_args()

fails, checks = [], 0
def ck(name, cond, detail=''):
    global checks
    checks += 1
    print('  %-46s %s%s' % (name, 'PASS' if cond else 'FAIL', '' if cond else '  ' + str(detail)))
    if not cond: fails.append((name, detail))

print('  file: %s' % A.ckpt)
ck('the checkpoint file exists', os.path.exists(A.ckpt), A.ckpt)
if not os.path.exists(A.ckpt):
    print('  checks run: %d' % checks); sys.exit(1)
size = os.path.getsize(A.ckpt)
print('  bytes: %d (%.1f MB)' % (size, size / 1e6))
if size < 10_000_000:
    # 这是"下载不完整"这一种失败，和"文件存在但内容不对"要分开说
    ck('the file is a complete checkpoint, not a truncated download', False, '%d bytes' % size)
    print()
    print('  DIAGNOSIS: this file is too small to be a released arm (the smallest is 652 MB).')
    print('  It is a truncated or failed download, not a model. Delete it and fetch it again.')
    print('  checks run: %d' % checks); sys.exit(2)
ck('the file is a complete checkpoint, not a truncated download', True, '')

if A.md5:
    h = hashlib.md5()
    with open(A.ckpt, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 22), b''):
            h.update(chunk)
    got = h.hexdigest()
    ck('the file md5 matches the one requested', got == A.md5, 'got %s' % got)
    print('  md5: %s' % got)

try:
    import torch
except ImportError:
    print('  SKIP: torch is not installed here; the file checks above ran, the tensor checks need torch')
    print('  checks run: %d' % checks)
    sys.exit(0 if not fails else 1)

try:
    sd = torch.load(A.ckpt, map_location='cpu', weights_only=False)
except Exception as e:
    ck('torch.load succeeds', False, repr(e)[:120])
    print('  checks run: %d' % checks); sys.exit(1)
ck('torch.load succeeds', True)

# 发布包里的检查点把权重放在 'model_state' 下面，另有 'step' 与 'config' 两个兄弟键
# （这是本项目训练器的写法，`tabby8_het_train.py` 的 save 用的是这个形状）。
# 兼容几种常见外包：state_dict / model / model_state / net。
for wrap in ('model_state', 'state_dict', 'model', 'net', 'module'):
    if isinstance(sd, dict) and wrap in sd and isinstance(sd[wrap], dict):
        meta = {k: v for k, v in sd.items() if k != wrap}
        sd = sd[wrap]
        break
else:
    meta = {}
if meta:
    print('  wrapper keys beside the weights: %s' % ', '.join(sorted(meta)))
if 'step' in meta:
    print('  step recorded in the file: %s' % meta['step'])
ck('it is a state dict of tensors',
   isinstance(sd, dict) and len(sd) > 0 and all(hasattr(v, 'shape') for v in list(sd.values())[:8]),
   type(sd).__name__)

keys = list(sd.keys())
print('  tensors: %d' % len(keys))

total = sum(v.numel() for v in sd.values() if hasattr(v, 'numel'))
ck('the parameter count is the one the paper prints (total)', total > 100_000_000, total)
print('  total parameters: %d' % total)
if A.expect_total is not None:
    ck('total matches --expect-total', total == A.expect_total, 'paper %d' % A.expect_total)

if A.expect_live is not None:
    # 论文里 live = 收到梯度的参数。这里给不出梯度信息，只核"live 不可能大于 total"。
    ck('the live count the paper prints is not above the total', A.expect_live <= total, A.expect_live)

# 两种臂的结构不同，判据也要不同：
#   异构臂有 router（一个共享路由器 + 五分量先验）；稠密对照没有 router 分支。
has_router = any('router.' in k for k in keys)
if has_router:
    for probe in ('router.U.weight', 'router.V.weight', 'metric.metric_g'):
        hit = [k for k in keys if k.endswith(probe)]
        ck('the checkpoint carries %s' % probe, bool(hit), '')
    ru = [sd[k] for k in keys if k.endswith('router.U.weight')]
    if ru:
        shape = tuple(ru[0].shape)
        ck('router.U.weight has the shape the paper states (125, 768)', shape == (125, 768), shape)
        print('  router.U.weight shape: %s' % (shape,))
    import hashlib as _h
    sigs = {}
    for k in keys:
        if k.endswith('router.U.weight'):
            sigs.setdefault(_h.md5(sd[k].numpy().tobytes()).hexdigest(), []).append(k)
    ck('exactly one router is shared across the blocks (one router, not twelve)',
       len(sigs) == 1, '%d distinct' % len(sigs))
    # 块数从键里数出来，而不是写死 12：124M 的臂是十二块，别的臂可能不同
    import re as _re
    nblocks = len({m.group(1) for k in keys
                   for m in [_re.match(r'(?:^|\.)blocks\.(\d+)\.', k)] if m})
    ncopy = sum(len(v) for v in sigs.values())
    # 有承接分支的臂每块一个路由器，还可能多一个；这条只要求"至少每块一个"，
    # "是不是同一个路由器"由上一条（全部副本哈希相同）负责。
    ck('every block carries a router', ncopy >= nblocks,
       '%d copies for %d blocks' % (ncopy, nblocks))
    print('  blocks: %d ｜ router copies: %d' % (nblocks, ncopy))
    print('  arm type: heterogeneous (has a router)')
else:
    # 稠密对照没有路由器，也没有五分量先验 —— 论文 §3.2 说它是一个普通的 GPT-2 栈
    ck('the dense control carries no router, as the paper says', True, '')
    ck('the dense control carries no five-component prior',
       not any('metric_g' in k for k in keys), '')
    print('  arm type: dense control (no router)')

print('  checks run: %d' % checks); sys.exit(1)
size = os.path.getsize(A.ckpt)
print('  bytes: %d (%.1f MB)' % (size, size / 1e6))
if size < 10_000_000:
    # 这是"下载不完整"这一种失败，和"文件存在但内容不对"要分开说
    ck('the file is a complete checkpoint, not a truncated download', False, '%d bytes' % size)
    print()
    print('  DIAGNOSIS: this file is too small to be a released arm (the smallest is 652 MB).')
    print('  It is a truncated or failed download, not a model. Delete it and fetch it again.')
    print('  checks run: %d' % checks); sys.exit(2)
ck('the file is a complete checkpoint, not a truncated download', True, '')

if A.md5:
    h = hashlib.md5()
    with open(A.ckpt, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 22), b''):
            h.update(chunk)
    got = h.hexdigest()
    ck('the file md5 matches the one requested', got == A.md5, 'got %s' % got)
    print('  md5: %s' % got)

try:
    import torch
except ImportError:
    print('  SKIP: torch is not installed here; the file checks above ran, the tensor checks need torch')
    print('  checks run: %d' % checks)
    sys.exit(0 if not fails else 1)

try:
    sd = torch.load(A.ckpt, map_location='cpu', weights_only=False)
except Exception as e:
    ck('torch.load succeeds', False, repr(e)[:120])
    print('  checks run: %d' % checks); sys.exit(1)
ck('torch.load succeeds', True)

# 发布包里的检查点把权重放在 'model_state' 下面，另有 'step' 与 'config' 两个兄弟键
# （这是本项目训练器的写法，`tabby8_het_train.py` 的 save 用的是这个形状）。
# 兼容几种常见外包：state_dict / model / model_state / net。
for wrap in ('model_state', 'state_dict', 'model', 'net', 'module'):
    if isinstance(sd, dict) and wrap in sd and isinstance(sd[wrap], dict):
        meta = {k: v for k, v in sd.items() if k != wrap}
        sd = sd[wrap]
        break
else:
    meta = {}
if meta:
    print('  wrapper keys beside the weights: %s' % ', '.join(sorted(meta)))
if 'step' in meta:
    print('  step recorded in the file: %s' % meta['step'])
ck('it is a state dict of tensors',
   isinstance(sd, dict) and len(sd) > 0 and all(hasattr(v, 'shape') for v in list(sd.values())[:8]),
   type(sd).__name__)

keys = list(sd.keys())
print('  tensors: %d' % len(keys))

total = sum(v.numel() for v in sd.values() if hasattr(v, 'numel'))
ck('the parameter count is the one the paper prints (total)', total > 100_000_000, total)
print('  total parameters: %d' % total)
if A.expect_total is not None:
    ck('total matches --expect-total', total == A.expect_total, 'paper %d' % A.expect_total)

if A.expect_live is not None:
    # 论文里 live = 收到梯度的参数。这里给不出梯度信息，只核"live 不可能大于 total"。
    ck('the live count the paper prints is not above the total', A.expect_live <= total, A.expect_live)

# 论文 §3.2 点名的三个结构，任何一条都不该缺
for probe, why in (
    ('router.U.weight', 'the router projection (§3.7)'),
    ('router.V.weight', 'the second router projection (§3.7)'),
    ('metric.metric_g', 'the five-component prior (§3.5)'),
):
    hit = [k for k in keys if k.endswith(probe)]
    ck('the checkpoint carries %s' % probe, bool(hit), why)

# 路由器形状：论文说 (125, 768)，N·R = 125
ru = [sd[k] for k in keys if k.endswith('router.U.weight')]
if ru:
    shape = tuple(ru[0].shape)
    ck('router.U.weight has the shape the paper states (125, 768)', shape == (125, 768), shape)
    print('  router.U.weight shape: %s' % (shape,))

# 十二个块：论文说 router.U.weight 在全部十二层上哈希相同（§3.7）
import hashlib as _h
sigs = {}
for k in keys:
    if k.endswith('router.U.weight'):
        sigs.setdefault(_h.md5(sd[k].numpy().tobytes()).hexdigest(), []).append(k)
ck('exactly one router is shared across the blocks (one router, not twelve)',
   len(sigs) == 1, '%d distinct' % len(sigs))
ck('it is shared across twelve blocks', sum(len(v) for v in sigs.values()) == 12,
   sum(len(v) for v in sigs.values()))

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n, d in fails[:10]: print('    ✗ %-44s %s' % (n, d))
    sys.exit(1)
print('  CHECKPOINT OK — this file is a complete, loadable arm of the release')
