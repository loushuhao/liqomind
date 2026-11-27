# -*- coding: utf-8 -*-
"""论文 §3.6(i-ter) 那张十二层表的来源：S2 在 4090 上的真实前向。

跑在哪：一块 RTX 4090（49 GB）租用实例
跑什么：12 层、4096 个真实训练 token、883/883 张量
输出：每层 topk_mask 之前/之后的五槽份额、选中率、非零槽数，并写 top3_s2_T4096.json

用法（在该服务器上）：
    cd data-disk/V8_PKG/code/SNAP_V7OPT
    python3 top3_live_4090.py

六个开关必须同时设对，错一个就会静默建错模型、份额全错：
    TABBY_HET_RET=1 / TABBY_HET_RET_HW=64     槽1 = ExRetSlot
    TABBY_HET_CONV=1 / TABBY_HET_CONV_HW=500  槽2 = ExConv
    TABBY_HET_CONV_K=2                        卷积核长度（从参数量反解）
    TABBY_READ=mem+win                        否则 blocks.*.mx_win 整条不挂
    TABBY_NU_W=384,0,0,725,0                  逐槽宽度
    TABBY_TOPK=3                              掩码
"""
import os, sys, json, gc, torch
D = 'data-disk/V8_PKG/code/SNAP_V7OPT'
sys.path.insert(0, D)
ENV = {'TABBY_ARCH':'tabby-matrix','TABBY_DIM':'768','TABBY_LAYERS':'12',
       'TABBY_HEADS':'12','TABBY_SEQ':'4096','TABBY_POOL':'het5',
       'TABBY_TOPK':'3','TABBY_DYNEXP':'1','TABBY_FFN_H':'376',
       'TABBY_NU_W':'384,0,0,725,0','TABBY_HET_RET':'1','TABBY_HET_RET_HW':'64',
       'TABBY_HET_CONV':'1','TABBY_HET_CONV_HW':'500','TABBY_HET_CONV_K':'2',
       'TABBY_WIN_DA':'384','TABBY_READ':'mem+win','TABBY_LOCALWIN':'512'}
for k, v in ENV.items(): os.environ.setdefault(k, v)
dev = 'cuda'
import tabby8_het_train as T, tabby8_pool_mx as P
print("  code:", P.__file__, flush=True)
print("  device:", torch.cuda.get_device_name(0), flush=True)

Cls = P.make_tabby8(T.V492Model, pool_kind='het5', ring=1, layers=12,
                    dyn_iso=True, tree_full=False, phase_on=False, pos_on=False, skip_gate=False)
m = Cls(vocab_size=50257, dim=768, num_heads=12, num_experts=5, kraus_rank=25)
sd = set(m.state_dict().keys())
ck = torch.load('data-disk/VAULT_V50B/S2_HET_V38/step_final.pt',
                map_location='cpu', weights_only=False)
ms = ck['model_state']
nm = {k: v for k, v in ms.items() if k in sd and tuple(v.shape) == tuple(m.state_dict()[k].shape)}
miss = [k for k in ms if k not in nm]
print("  ckpt %d 张量，装入 %d，装不进 %d %s" % (len(ms), len(nm), len(miss), miss[:4]), flush=True)
m.load_state_dict(nm, strict=False)
del ck, ms, nm; gc.collect()
m = m.to(dev).eval()
print("  参数量 %.1fM" % (sum(p.numel() for p in m.parameters())/1e6), flush=True)

REC = {}
_o = P.topk_mask
def patched(w, k, *a, **kw):
    REC.setdefault('pre', []).append(w.detach().float().cpu())
    out = _o(w, k, *a, **kw)
    REC.setdefault('post', []).append((out.detach().float().cpu() if torch.is_tensor(out) else out))
    REC['k'] = k
    return out
P.topk_mask = patched
if hasattr(T, 'topk_mask'): T.topk_mask = patched

# 真实训练流
ids = None
for cand in ('data-disk/V50_DATA/train_4096.npy',
             'data-disk/C4_SMOKE_train_4096.npy',
             'data-disk/V50B/S2_HET_V38_T4096/train_4096.npy'):
    if os.path.exists(cand):
        import numpy as np
        arr = np.load(cand, mmap_mode='r')
        ids = torch.from_numpy(np.asarray(arr[0, :4096]).astype('int64')).unsqueeze(0)
        print("  输入:", cand, tuple(ids.shape), flush=True); break
if ids is None:
    ids = torch.randint(0, 50256, (1, 4096)); print("  输入: 随机", flush=True)
ids = ids.to(dev)

with torch.no_grad():
    _ = m(ids)

print("  mask 调用次数 =", len(REC['pre']), flush=True)
out = {'k': int(REC['k']), 'n_calls': len(REC['pre']), 'layers': []}
for li, (a0, b0) in enumerate(zip(REC['pre'], REC['post'])):
    a = a0.reshape(-1, 5); b = b0.reshape(-1, 5)
    pa, pb = a.mean(0), b.mean(0)
    nz = (b > 0).float().sum(1)
    row = {'layer': li,
           'pre': [round(float(v), 6) for v in pa],
           'post': [round(float(v), 6) for v in pb],
           'pre_maxmin': round(float(pa.max())/float(pa.min()), 2),
           'sel_pct': [round(100*float((b[:, i] > 0).float().mean()), 2) for i in range(5)],
           'nonzero_min': int(nz.min()), 'nonzero_mean': round(float(nz.mean()), 4), 'nonzero_max': int(nz.max())}
    out['layers'].append(row)
    print("   L%-2d 前 %s  后 %s  max/min %10.1f | 选中率 %s | 非零 %d/%.2f/%d"
          % (li, ["%.4f" % v for v in row['pre']], ["%.4f" % v for v in row['post']],
             row['pre_maxmin'], ["%.1f%%" % v for v in row['sel_pct']],
             row['nonzero_min'], row['nonzero_mean'], row['nonzero_max']), flush=True)
json.dump(out, open(os.environ.get('TOP3_OUT','top3_s2_T4096.json'), 'w'), indent=1)
print("  写出 top3_s2_T4096.json", flush=True)
