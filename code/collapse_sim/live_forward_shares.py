# -*- coding: utf-8 -*-
"""打印 topk_mask 之前/之后各槽的真实份额 —— S2 的真实前向。

这是论文 §3.6(i-ter) 那张八层表的来源。

依赖：torch + DC1 上的 V50_SRC 代码与 S2 checkpoint。
前置：先跑 live_forward_extract.py 把前 8 层抽成一个小文件
    （原 ckpt 1.7 GB，容器 cgroup 只有 2 GiB，直接 load 会 OOM）。

怎么跑（在 DC1 上）：
    python3 live_forward_extract.py                      # 生成 data-disk/V50B_ML8.pt
    cd data-disk/V50_SRC
    NL=8 NT=8 python3 live_forward_shares.py             # 八层、八个位置
    NL=1 NT=256 python3 live_forward_shares.py           # 一层、256 个位置

几个必须设对的开关（错了会静默建错模型）：
    TABBY_HET_RET=1 / TABBY_HET_RET_HW=64     槽1 = ExRetSlot
    TABBY_HET_CONV=1 / TABBY_HET_CONV_HW=500  槽2 = ExConv
    TABBY_HET_CONV_K=2                        卷积核长度（从参数量反解出来的）
    TABBY_READ=mem+win                        否则 blocks.*.mx_win 整条不挂
    TABBY_NU_W=384,0,0,725,0                  逐槽宽度
    TABBY_TOPK=3                              掩码
"""
import os, sys, gc, torch
sys.path.insert(0, 'data-disk/V50_SRC')
L = int(os.environ.get('NL', '4')); TT = int(os.environ.get('NT', '16'))
ENV = {'TABBY_ARCH':'tabby-matrix','TABBY_DIM':'768','TABBY_LAYERS':str(L),
       'TABBY_HEADS':'12','TABBY_SEQ':str(TT),'TABBY_POOL':'het5',
       'TABBY_TOPK':'3','TABBY_DYNEXP':'1','TABBY_FFN_H':'376',
       'TABBY_NU_W':'384,0,0,725,0','TABBY_HET_RET':'1','TABBY_HET_RET_HW':'64',
       'TABBY_HET_CONV':'1','TABBY_HET_CONV_HW':'500','TABBY_HET_CONV_K':'2',
       'TABBY_WIN_DA':'384','TABBY_READ':'mem+win','TABBY_LOCALWIN':'512'}
for k, v in ENV.items(): os.environ.setdefault(k, v)
torch.set_num_threads(4)
import tabby8_het_train as T, tabby8_pool_mx as P
Cls = P.make_tabby8(T.V492Model, pool_kind='het5', ring=1, layers=L,
                    dyn_iso=True, tree_full=False, phase_on=False, pos_on=False, skip_gate=False)
m = Cls(vocab_size=50257, dim=768, num_heads=12, num_experts=5, kraus_rank=25)
sd = m.state_dict()
ck = torch.load('data-disk/V50B_ML8.pt', map_location='cpu', weights_only=False)
nm = {k: v for k, v in ck.items() if k in sd and tuple(v.shape) == tuple(sd[k].shape)}
print("  %d 层 / T=%d：ckpt %d 张量，装入 %d" % (L, TT, len(ck), len(nm)), flush=True)
m.load_state_dict(nm, strict=False); del ck, nm; gc.collect(); m.eval()
REC = {}
_o = P.topk_mask
def patched(w, k, *a, **kw):
    REC.setdefault('pre', []).append(w.detach().clone())
    out = _o(w, k, *a, **kw)
    REC.setdefault('post', []).append(out.detach().clone() if torch.is_tensor(out) else out)
    REC['k'] = k
    return out
P.topk_mask = patched
if hasattr(T,'topk_mask'): T.topk_mask = patched
import numpy as np
arr = np.load('data-disk/V50_DATA/train_4096.npy', mmap_mode='r')
ids = torch.from_numpy(np.asarray(arr[0, :TT]).astype('int64')).unsqueeze(0)
with torch.no_grad(): _ = m(ids)
print("  mask 调用次数 =", len(REC['pre']), flush=True)
for li, (a0, b0) in enumerate(zip(REC['pre'], REC['post'])):
    a = a0.reshape(-1,5); b = b0.reshape(-1,5)
    pa, pb = a.mean(0), b.mean(0)
    sel = [100*float((b[:,i]>0).float().mean()) for i in range(5)]
    print("   L%d 前 %s max/min %8.1f | 选中率 %s"
          % (li, ["%.4f"%float(v) for v in pa], float(pa.max())/float(pa.min()),
             ["%.0f%%"%v for v in sel]), flush=True)
