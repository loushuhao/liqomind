"""The expert pool and the model: five functionally distinct experts (window, retrieval slot, convolution, gated linear unit, identity), the top-k mask, and the block assembly."""
import math
import os
_ENVSNAP = dict(os.environ)

class _EnvShim:
    __slots__ = ()

    @staticmethod
    def get(k, d=None):
        return _ENVSNAP.get(k, d)

    @staticmethod
    def __getitem__(k):
        return _ENVSNAP[k]

def _es_get(k, d=None):
    return _ENVSNAP.get(k, d)
import types
import torch
import torch.nn as nn
import torch.nn.functional as F
_AR_CACHE_P = {}

def _arange_c(*args, **kw):
    if os.environ.get('TABBY_ARANGE_CACHE', '1') != '1':
        return torch.arange(*args, **kw)
    try:
        key = (args, tuple(sorted(((k, str(v)) for (k, v) in kw.items()))))
        v = _AR_CACHE_P.get(key)
        if v is None:
            v = torch.arange(*args, **kw)
            _AR_CACHE_P[key] = v
        return v
    except TypeError:
        return torch.arange(*args, **kw)
from cascade_memory import CascadePondMemory
from cascade_memory import GramTable
try:
    from delta_memory import DeltaMemory
except Exception:
    DeltaMemory = None
try:
    from delta_memory_fast import DeltaMemoryFast
except Exception:
    DeltaMemoryFast = None
try:
    from cascade_memory_fast import CascadePondMemory as _FastMem
except Exception:
    _FastMem = None
try:
    from tabby_impl import impl_of as _impl_of, banner as _impl_banner
except Exception:
    _impl_of = lambda _u: 'fast'
    _impl_banner = lambda : '[IMPL] (selector absent)'
try:
    from local_softmax import CausalWindowSoftmax as _MXWinSoftmax
except Exception:
    _MXWinSoftmax = None
_MX_GRADCKPT = os.environ.get('TABBY_GRADCKPT', '0') == '1'
_GATE_GRAD_SAID = []
_TOPK = int(os.environ.get('TABBY_TOPK', '0'))
_TOPK_MODE = os.environ.get('TABBY_TOPK_MODE', 'mask').strip().lower()
_TOPK_MASK_SAID = [False]
_TOPK_CAP = float(os.environ.get('TABBY_TOPK_CAP', '3.2'))
_TOPK_CAPVEC = os.environ.get('TABBY_TOPK_CAPVEC', '').strip()
_DYNK = int(os.environ.get('TABBY_DYNK', '0'))
_DYNK_TAU = float(os.environ.get('TABBY_DYNK_TAU', '1.0'))
_DYNK_B0 = float(os.environ.get('TABBY_DYNK_B0', '10.0'))
_DYNK_SAID = [False]
_DYNK_ANNEAL = int(os.environ.get('TABBY_DYNK_ANNEAL', '0'))
_DYNK_ANNEAL_FROM = float(os.environ.get('TABBY_DYNK_ANNEAL_FROM', '8.0'))
_DYNK_ANNEAL_OFF = [0.0]

def set_dynk_step(step):
    if _DYNK_HARD > 0:
        _DYNK_HARD_STEP[0] = int(step)
    if _DYNK_ANNEAL <= 0:
        return
    _frac = min(1.0, float(step) / float(_DYNK_ANNEAL))
    _DYNK_ANNEAL_OFF[0] = _DYNK_ANNEAL_FROM * (1.0 - _frac)
_HETNOID = int(os.environ.get('TABBY_HET_NOID', '0'))
_HETNOID_IDX = int(os.environ.get('TABBY_HET_NOID_IDX', '4'))
_HETNOID_SAID = [False]
ID_ZERO = os.environ.get('TABBY_ID_ZERO', '0') == '1'
_TOPK_OVER = [0]
_TOPK_TOT = [0]
_TOPK_OVSAID = []
_TOPK_SAID = []
import torch.utils.checkpoint as _ckpt
_POOL_CKPT = os.environ.get('TABBY_POOL_CKPT', '0') == '1'
_EXLIN_KVC_CKPT = os.environ.get('TABBY_EXLIN_KVC_CKPT', '1') == '1'
_KVC_CKPT_ON = _EXLIN_KVC_CKPT and (not (_MX_GRADCKPT or _POOL_CKPT))
_POOL_EXPR_CKPT = os.environ.get('TABBY_POOL_EXPR_CKPT', '1') == '1'
_POOL_EXPR_ON = _POOL_EXPR_CKPT and (not (_MX_GRADCKPT or _POOL_CKPT))
_MEM_SIG_CACHE = {}
_EXACT_SINGLE_MODE = os.environ.get('TABBY_MEM_EXACT_SINGLE', 'auto')
_EXACT_SINGLE_OK = {}
(DIM, VOCAB, EPS) = (512, 50257, 1e-06)
N_EXPERTS = 5

def topk_mask(weights, k):
    N = int(weights.shape[-1])
    k = max(1, min(int(k), N))
    idx = torch.topk(weights, k, dim=-1).indices
    mask = torch.zeros_like(weights).scatter_(-1, idx, 1.0)
    w = weights * mask
    return w / (w.sum(dim=-1, keepdim=True) + EPS)

def hetmincap_mask(weights, idx=4, eps=1e-06):
    N = int(weights.shape[-1])
    if idx < 0 or idx >= N or N < 2:
        return weights
    w = weights.clone()
    _mask = torch.ones(N, dtype=torch.bool, device=weights.device)
    _mask[idx] = False
    _others = w[..., _mask]
    _cap = _others.min(dim=-1, keepdim=True).values.detach()
    _cap = _cap.clamp(min=1.0 / N, max=0.5)
    _w_id = w[..., idx:idx + 1]
    w = torch.cat([w[..., :idx], torch.minimum(_w_id, _cap), w[..., idx + 1:]], dim=-1)
    _s = w.sum(dim=-1, keepdim=True)
    return w / _s.clamp(min=eps)

def hetcap_mask(weights, idx=4, cap=0.1, eps=1e-06):
    N = int(weights.shape[-1])
    if idx < 0 or idx >= N:
        return weights
    _c = float(cap)
    if _c >= 1.0:
        return weights
    if _c <= 0.0:
        _c = eps
    _w_id = weights[..., idx:idx + 1]
    _cap_t = torch.tensor(_c, dtype=_w_id.dtype, device=_w_id.device)
    _w_new = torch.minimum(_w_id, _cap_t)
    w = torch.cat([weights[..., :idx], _w_new, weights[..., idx + 1:]], dim=-1)
    return w / (w.sum(dim=-1, keepdim=True) + eps)

def hetnoid_mask(weights, idx=4, eps=1e-06):
    N = int(weights.shape[-1])
    if idx < 0 or idx >= N:
        return weights
    if N - 1 <= 0:
        return weights
    m = weights.new_ones(weights.shape)
    m[..., idx] = 0.0
    w = weights * m
    return w / (w.sum(dim=-1, keepdim=True) + eps)

def dynk_gate(weights, z, tau=1.0, off=0.0):
    N = int(weights.shape[-1])
    b = N + z
    if off != 0.0:
        b = b + off
    order = torch.argsort(weights, dim=-1, descending=True)
    rank = torch.empty_like(order)
    rank.scatter_(-1, order, _arange_c(1, N + 1, device=weights.device).expand_as(order))
    return torch.sigmoid((b - rank.to(weights.dtype)) / max(tau, 1e-06))
_DYNK_HARD = int(os.environ.get('TABBY_DYNK_HARD', '0'))
_DYNK_HARD_SET = [float(x) for x in os.environ.get('TABBY_DYNK_HARD_SET', '').replace(' ', '').split(',') if x]
_DYNK_HARD_SAID = []
_DYNK_HARD_STEP = [0]
_DYNK_HARD_LAST = [-1]

def dynk_hard_mask(weights, z, tau=1.0, off=0.0, step=None):
    N = int(weights.shape[-1])
    b = N + z
    if off != 0.0:
        b = b + off
    kt = b.round().clamp(min=1.0, max=float(N))
    if _DYNK_HARD_SET:
        _av = torch.tensor(sorted(_DYNK_HARD_SET), device=weights.device, dtype=kt.dtype)
        _d = (kt.unsqueeze(-1) - _av.view(1, 1, 1, -1)).abs()
        kt = _av[_d.argmin(dim=-1)]
    order = torch.argsort(weights, dim=-1, descending=True)
    rank = torch.empty_like(order)
    rank.scatter_(-1, order, _arange_c(1, N + 1, device=weights.device).expand_as(order))
    rk = rank.to(weights.dtype)
    keep_hard = (rk <= kt.to(weights.dtype)).to(weights.dtype)
    s = torch.sigmoid((b - rk) / max(tau, 1e-06))
    keep = keep_hard + (s - s.detach())
    w = weights * keep
    w = w / (w.sum(dim=-1, keepdim=True) + EPS)
    if not _DYNK_HARD_SAID:
        _DYNK_HARD_SAID.append(True)
        print('[DYNK-HARD] active=True 语义=每 token 恰好保留 top-k_t（硬前向 + STE 梯度） tau=%.4g N=%d 形状与数据无关=因果安全 module_file=%s' % (tau, N, __file__), flush=True)
    if step is not None and int(step) % 200 == 0 and (int(step) != _DYNK_HARD_LAST[0]):
        _DYNK_HARD_LAST[0] = int(step)
        ki = kt.reshape(-1).detach()
        hist = [int((ki == j).sum().item()) for j in range(1, N + 1)]
        print('[DYNK-HARD] step=%d mean_k=%.4f min_k=%d max_k=%d hist=%s' % (int(step), float(ki.mean()), int(ki.min()), int(ki.max()), hist), flush=True)
    return (w, kt)

def ragged_experts(h, weights, pool):
    (B, T, D) = h.shape
    N = int(weights.shape[-1])
    fh = h.reshape(B * T, D)
    fw = weights.reshape(B * T, N)
    out = torch.zeros(B * T, D, dtype=h.dtype, device=h.device)
    served = 0
    _noitem = os.environ.get('TABBY_NOITEM', '0') == '1'
    for (e, u) in enumerate(pool):
        we = fw[:, e]
        sel = we > 0
        if _noitem:
            out[sel] += we[sel].unsqueeze(-1) * u(fh[sel])
            served += int(sel.numel())
        else:
            cnt = int(sel.sum().item())
            if cnt:
                out[sel] += we[sel].unsqueeze(-1) * u(fh[sel])
                served += cnt
    if not _TOPK_SAID:
        _TOPK_SAID.append(True)
        print('[TOPK] active k=%d N=%d mode=ragged served_tokens=%d/%d file=%s' % (k_of(weights), N, served, B * T, __file__), flush=True)
    return out.reshape(B, T, D)

def k_of(weights):
    return int((weights > 0).sum(-1).max().item())

def capped_experts(h, weights, pool):
    (B, T, D) = h.shape
    M = B * T
    N = len(pool)
    dev = h.device
    fh = h.reshape(M, D)
    fw = weights.reshape(M, N)
    if _TOPK_CAPVEC:
        caps = [max(1, int(math.ceil(float(x) * M))) for x in _TOPK_CAPVEC.split(',')]
        if len(caps) != N:
            raise SystemExit('[TOPK] TABBY_TOPK_CAPVEC 需要 %d 个数, 收到 %d' % (N, len(caps)))
    else:
        _c = max(1, int(math.ceil(_TOPK_CAP * M / float(N))))
        caps = [_c] * N
    out = torch.zeros(M, D, dtype=h.dtype, device=dev)
    (over, tot) = (0, 0)
    _moe_topk_on = os.environ.get('TABBY_MOE_TOPK', '1') == '1'
    for (e, u) in enumerate(pool):
        we = fw[:, e]
        C = caps[e]
        if _moe_topk_on:
            _Cc = min(int(C), int(we.numel()))
            (wsel_pre, idx) = torch.topk(we, _Cc, largest=True, sorted=False)
            n_take = _Cc
            tot += n_take
            if n_take < C:
                idxp = torch.cat([idx, idx.new_zeros(C - n_take)])
                wsel = torch.cat([wsel_pre, we.new_zeros(C - n_take)])
            else:
                idxp = idx
                wsel = wsel_pre
        else:
            idx = (we > 0).nonzero(as_tuple=True)[0]
            n_take = int(idx.numel())
            tot += n_take
            if n_take > C:
                over += n_take - C
                idx = idx[:C]
                n_take = C
        if not _moe_topk_on:
            if n_take < C:
                idxp = torch.cat([idx, idx.new_zeros(C - n_take)])
                wsel = torch.cat([we[idx], we.new_zeros(C - n_take)])
            else:
                idxp = idx
                wsel = we[idx]
        y = u(fh[idxp])
        out.index_add_(0, idxp, wsel.unsqueeze(-1) * y)
    _TOPK_OVER[0] += over
    _TOPK_TOT[0] += tot
    if over and (not _TOPK_OVSAID):
        _TOPK_OVSAID.append(True)
        print('[TOPK-OVERFLOW] 容量不足, 已截断 %d/%d 个赋值(C=%s) —— 截断会使因果不再恰好 0, 本臂的因果结论作废, 必须加大容量重跑' % (over, tot, caps), flush=True)
    if not _TOPK_SAID:
        _TOPK_SAID.append(True)
        print('[TOPK] active k=%d N=%d mode=cap caps=%s (M=%d) 算力占比=%.1f%% of 全算 file=%s' % (k_of(weights), N, caps, M, 100.0 * sum(caps) / float(N * M), __file__), flush=True)
    return out.reshape(B, T, D)
_POOL_SELF = [None]
_SIX4_NOTE = [None]
_BLOCK_CKPT_ON = [False]
_HETCAP = float(os.environ.get('TABBY_HET_CAP', '1.0'))
_HETMINCAP = int(os.environ.get('TABBY_HET_MINCAP', '0'))
_HETRET = int(os.environ.get('TABBY_HET_RET', '0'))
_HETRET_HW = int(os.environ.get('TABBY_HET_RET_HW', '384'))
_HETCONV = int(os.environ.get('TABBY_HET_CONV', '0'))
_HETCONV_HW = int(os.environ.get('TABBY_HET_CONV_HW', '256'))
_HETCONV_K = int(os.environ.get('TABBY_HET_CONV_K', '4'))
_EXCONV_CKPT = int(os.environ.get('TABBY_EXCONV_CKPT', '0'))

class ExConv(nn.Module):
    """局部卷积专家（因果 1D 卷积 + 逐点投影）。正交于 ExWin（减均值）。"""

    def __init__(self, dim, hw=256, K=4):
        super().__init__()
        self.dim = int(dim)
        self.hw = int(hw)
        self.K = int(K)
        self.dw = nn.Conv1d(dim, dim, kernel_size=self.K, padding=0, groups=dim, bias=False)
        self.pw = nn.Linear(dim, self.hw, bias=False)
        self.up = nn.Linear(self.hw, dim, bias=False)

    def forward(self, x):
        (B, T, D) = x.shape
        xp = F.pad(x.transpose(1, 2), (self.K - 1, 0))
        y = self.dw(xp).transpose(1, 2)
        if _EXCONV_CKPT:
            return _ckpt.checkpoint(lambda _y: self.up(F.silu(self.pw(_y))), y, use_reentrant=False, determinism_check='none')
        return self.up(F.silu(self.pw(y)))

class ExRetSlot(nn.Module):

    def __init__(self, dim, hw=384, eps0=0.01, eps_max=None):
        super().__init__()
        self.dim = int(dim)
        self.hw = int(hw)
        self.q = nn.Linear(dim, self.hw, bias=False)
        self.k = nn.Linear(dim, self.hw, bias=False)
        self.v = nn.Linear(dim, self.hw, bias=False)
        self.o = nn.Linear(self.hw, dim, bias=False)
        self.eps_raw = nn.Parameter(torch.tensor(float(eps0)))
        _emx = eps_max if eps_max is not None else float(os.environ.get('TABBY_RET_EPSMAX', '0.05'))
        self.eps_max = float(_emx)

    def forward(self, x):
        y = self.o(F.silu(self.q(x)) * self.v(x))
        eps = self.eps_max * torch.sigmoid(self.eps_raw)
        return eps * y

class ExGLU(nn.Module):
    """门控专家(SwiGLU 形·0.52M)"""

    def __init__(self, dim, ffn_ratio=0.5):
        super().__init__()
        _mx_h = os.environ.get('TABBY_FFN_H', '')
        h = int(_mx_h) if _mx_h else max(1, int(dim * ffn_ratio))
        self.ffn_ratio = ffn_ratio
        self.w = nn.Linear(dim, h, bias=False)
        self.v = nn.Linear(dim, h, bias=False)
        self.o = nn.Linear(h, dim)

    def forward(self, x):
        return self.o(F.silu(self.w(x)) * self.v(x))

class ExFFN(nn.Module):
    """窄前馈专家(GELU·0.52M)"""

    def __init__(self, dim):
        super().__init__()
        h = dim // 2
        self.w1 = nn.Linear(dim, h)
        self.w2 = nn.Linear(h, dim)

    def forward(self, x):
        return self.w2(F.gelu(self.w1(x)))

class ExId(nn.Module):
    """直通专家(0 参数·保留 skip 功能)"""

    def forward(self, x):
        return x

class ExZero(nn.Module):

    def forward(self, x):
        return torch.zeros_like(x)

class ExWin(nn.Module):
    """局部滑窗专家(chunked·无 (B,T,T) 物化)"""

    def __init__(self, dim, win=64):
        super().__init__()
        (self.win, self.dim) = (win, dim)
        h = dim // 2
        self.w1 = nn.Linear(dim, h, bias=False)
        self.w2 = nn.Linear(h, dim, bias=False)

    def forward(self, x):
        (B, T, D) = x.shape
        w = self.win
        pad = -T % w
        xp = F.pad(x, (0, 0, 0, pad)) if pad else x
        n = xp.shape[1] // w
        xr = xp.reshape(B, n, w, D)
        cs = torch.cumsum(xr, dim=2)
        cnt = _arange_c(1, w + 1, device=x.device, dtype=xr.dtype).view(1, 1, w, 1)
        ctx = cs / cnt
        h = xr - ctx
        return (self.w2(F.gelu(self.w1(h))) + xr).reshape(B, -1, D)[:, :T]

class ExGLUW(nn.Module):
    """非均匀宽度 ExGLU：h 可配（原结构 w/v/o，SwiGLU 形）。"""

    def __init__(self, dim, h=384):
        super().__init__()
        (self.dim, self.h) = (int(dim), int(h))
        self.w = nn.Linear(dim, self.h, bias=False)
        self.v = nn.Linear(dim, self.h, bias=False)
        self.o = nn.Linear(self.h, dim, bias=False)

    def forward(self, x):
        return self.o(F.silu(self.w(x)) * self.v(x))

class ExWinW(nn.Module):
    """非均匀宽度 ExWin：hw 可配（原 hw = dim//2）。"""

    def __init__(self, dim, hw, win=64):
        super().__init__()
        (self.win, self.dim, self.hw) = (int(win), int(dim), int(hw))
        self.w1 = nn.Linear(dim, self.hw, bias=False)
        self.w2 = nn.Linear(self.hw, dim, bias=False)

    def forward(self, x):
        (B, T, D) = x.shape
        w = self.win
        pad = -T % w
        xp = F.pad(x, (0, 0, 0, pad)) if pad else x
        n = xp.shape[1] // w
        xr = xp.reshape(B, n, w, D)
        cs = torch.cumsum(xr, dim=2)
        cnt = _arange_c(1, w + 1, device=x.device, dtype=xr.dtype).view(1, 1, w, 1)
        ctx = cs / cnt
        h = xr - ctx
        return (self.w2(F.gelu(self.w1(h))) + xr).reshape(B, -1, D)[:, :T]

class ExWin2W(nn.Module):
    """非均匀宽度 ExWin2：hw 可配，窗宽 512。"""

    def __init__(self, dim, hw, win=512):
        super().__init__()
        (self.win, self.dim, self.hw) = (int(win), int(dim), int(hw))
        self.w1 = nn.Linear(dim, self.hw, bias=False)
        self.w2 = nn.Linear(self.hw, dim, bias=False)

    def forward(self, x):
        (B, T, D) = x.shape
        w = self.win
        pad = -T % w
        xp = F.pad(x, (0, 0, 0, pad)) if pad else x
        n = xp.shape[1] // w
        xr = xp.reshape(B, n, w, D)
        cs = torch.cumsum(xr, dim=2)
        cnt = _arange_c(1, w + 1, device=x.device, dtype=xr.dtype).view(1, 1, w, 1)
        ctx = cs / cnt
        h = xr - ctx
        return (self.w2(F.gelu(self.w1(h))) + xr).reshape(B, -1, D)[:, :T]

class ExOffW(nn.Module):
    """非均匀宽度 ExOff：hw 可配（原 hw = dim//2）。"""

    def __init__(self, dim, hw, P=64):
        super().__init__()
        (self.P, self.dim, self.hw) = (int(P), int(dim), int(hw))
        self.w1 = nn.Linear(dim, self.hw, bias=False)
        self.w2 = nn.Linear(self.hw, dim, bias=False)
        self.u1 = nn.Linear(dim, self.hw, bias=False)
        self.u2 = nn.Linear(self.hw, dim, bias=False)

    def forward(self, x):
        (B, T, D) = x.shape
        P = min(self.P, max(T - 1, 1))
        if P > 0:
            sh = torch.zeros_like(x)
            sh[:, P:, :] = x[:, :-P, :]
        else:
            sh = x
        g = torch.sigmoid(self.u2(F.gelu(self.u1(x))))
        return self.w2(F.gelu(self.w1(sh))) * g + x

class ExLin(nn.Module):
    """线性记忆专家 = 因果全局摘要(running mean)· O(T·D)· 不再物化 (B,H,T,d,d)"""

    def __init__(self, dim):
        super().__init__()
        self.w1 = nn.Linear(dim, dim // 2)
        self.w2 = nn.Linear(dim // 2, dim)

    def forward(self, x):
        (B, T, D) = x.shape
        cs = torch.cumsum(x, dim=1) / _arange_c(1, T + 1, device=x.device, dtype=x.dtype).view(1, T, 1)
        return self.w2(F.gelu(self.w1(x - cs))) + cs
_EXWIN_ATTN = int(os.environ.get('TABBY_EXWIN_ATTN', '0'))
_EXWIN_ATTN_SAID = [False]

class ExWin(nn.Module):
    """局部滑窗专家(chunked·无 (B,T,T) 物化) —— 详见文件头 _v5exwin_v1 注释"""

    def __init__(self, dim, win=64):
        super().__init__()
        (self.win, self.dim) = (win, dim)
        h = dim // 2
        self.w1 = nn.Linear(dim, h, bias=False)
        self.w2 = nn.Linear(h, dim, bias=False)
        if _EXWIN_ATTN:
            self.q = nn.Linear(dim, h, bias=False)
            self.k = nn.Linear(dim, h, bias=False)
            self.rel_bias = nn.Parameter(torch.zeros(win))

    def forward(self, x):
        (B, T, D) = x.shape
        w = self.win
        pad = -T % w
        xp = F.pad(x, (0, 0, 0, pad)) if pad else x
        n = xp.shape[1] // w
        xr = xp.reshape(B, n, w, D)
        cs = torch.cumsum(xr, dim=2)
        cnt = _arange_c(1, w + 1, device=x.device, dtype=xr.dtype).view(1, 1, w, 1)
        ctx = cs / cnt
        h = xr - ctx
        if _EXWIN_ATTN:
            _hd = h.shape[-1]
            _q = self.q(xr)
            _k = self.k(xr)
            _sc = torch.matmul(_q, _k.transpose(-1, -2)) / math.sqrt(max(_hd, 1))
            _idx = _arange_c(w, device=x.device)
            _rel = _idx.view(-1, 1) - _idx.view(1, -1)
            _sc = _sc + self.rel_bias[_rel.clamp(min=0)].view(1, 1, w, w)
            _sc = _sc.masked_fill((_rel < 0).view(1, 1, w, w), float('-inf'))
            _read = torch.matmul(torch.softmax(_sc, dim=-1), xr)
            if not _EXWIN_ATTN_SAID[0]:
                _EXWIN_ATTN_SAID[0] = True
                print('[EXWIN] active=True 机制=窗内因果注意力可寻址读出+可学相对位置 win=%d dim=%d module_file=%s' % (w, D, __file__), flush=True)
            return (self.w2(F.gelu(self.w1(h))) + _read).reshape(B, -1, D)[:, :T]
        return (self.w2(F.gelu(self.w1(h))) + xr).reshape(B, -1, D)[:, :T]

class ExLin(nn.Module):
    """线性记忆专家(ELU 核·逐头状态 O(d²)·0.52M)"""

    def __init__(self, dim, heads=4):
        super().__init__()
        self.h = heads
        h2 = dim // 2
        self.dh = h2 // heads
        self.q = nn.Linear(dim, h2, bias=False)
        self.k = nn.Linear(dim, h2, bias=False)
        self.v = nn.Linear(dim, h2, bias=False)
        self.o = nn.Linear(h2, dim)

    def forward(self, x):
        (B, T, D) = x.shape
        q = F.elu(self.q(x).view(B, T, self.h, self.dh).transpose(1, 2)) + 1
        k = F.elu(self.k(x).view(B, T, self.h, self.dh).transpose(1, 2)) + 1
        v = self.v(x).view(B, T, self.h, self.dh).transpose(1, 2)
        kc = torch.cumsum(k, dim=2)
        _Kc = int(os.environ.get('TABBY_EXLIN_CHUNK', '0'))
        if _Kc >= 2:
            _c = (T + _Kc - 1) // _Kc
            _num = torch.empty(B, self.h, T, self.dh, device=q.device, dtype=q.dtype)
            _run = torch.zeros(B, self.h, self.dh, self.dh, device=q.device, dtype=q.dtype)
            for _a in range(0, T, _c):
                _b = min(_a + _c, T)
                _out = k[:, :, _a:_b].unsqueeze(-1) * v[:, :, _a:_b].unsqueeze(-2)
                _loc = torch.cumsum(_out, dim=2) + _run.unsqueeze(2)
                _num[:, :, _a:_b] = torch.einsum('bhcd,bhcde->bhce', q[:, :, _a:_b], _loc)
                _run = _run + _out.sum(dim=2)
                del _out, _loc
            num = _num
        elif _KVC_CKPT_ON:

            def _kvc_num(_q, _k, _v):
                _kvc = torch.cumsum(_k.unsqueeze(-1) * _v.unsqueeze(-2), dim=2)
                return torch.einsum('bhtd,bhtde->bhte', _q, _kvc)
            num = _ckpt.checkpoint(_kvc_num, q, k, v, use_reentrant=False, determinism_check='none')
        else:
            kvc = torch.cumsum(k.unsqueeze(-1) * v.unsqueeze(-2), dim=2)
            num = torch.einsum('bhtd,bhtde->bhte', q, kvc)
        den = torch.einsum('bhtd,bhtd->bht', q, kc).unsqueeze(-1) + EPS
        o = (num / den).transpose(1, 2).reshape(B, T, self.h * self.dh)
        return self.o(o)

class ExGLUWide(nn.Module):
    """T3 equal-parameter DENSE pool control (adapted to the T0 API).

    iso pool   = n_experts x ExGLU(dim, ffn_ratio)   -> hidden h = ffn_ratio*dim each
    dense pool = ONE wide ExGLU with h = n_experts*ffn_ratio*dim, plus (n-1) ExId placeholders
    => the total parameter count matches the iso pool to within rounding, while there is
       NO expert mixture (all mass rides a single wide path).

    At dim=512, ffn_ratio=0.5, n_experts=5: h = 1280 => 1,966,592 params vs iso 1,968,640 (-0.104%).
    ZERO REGRESSION: the pool is deliberately NOT all-ExGLU, so packed_pool_forward takes its
    generic stack fallback; no existing code path changes.
    """

    def __init__(self, dim, ffn_ratio=0.5, mult=5):
        super().__init__()
        _wh = os.environ.get('TABBY_WIDE_H', '')
        _mx_h = os.environ.get('TABBY_FFN_H', '')
        if _wh:
            h = int(_wh)
        elif _mx_h:
            h = int(mult) * int(_mx_h)
        else:
            h = int(mult * ffn_ratio * dim)
        self.w = nn.Linear(dim, h, bias=False)
        self.v = nn.Linear(dim, h, bias=False)
        self.o = nn.Linear(h, dim)

    def forward(self, x):
        return self.o(F.silu(self.w(x)) * self.v(x))

class ExWin2(nn.Module):

    def __init__(self, dim, win=512):
        super().__init__()
        (self.win, self.dim) = (win, dim)
        h = dim // 2
        self.w1 = nn.Linear(dim, h, bias=False)
        self.w2 = nn.Linear(h, dim, bias=False)

    def forward(self, x):
        (B, T, D) = x.shape
        w = self.win
        pad = -T % w
        xp = F.pad(x, (0, 0, 0, pad)) if pad else x
        n = xp.shape[1] // w
        xr = xp.reshape(B, n, w, D)
        cs = torch.cumsum(xr, dim=2)
        cnt = _arange_c(1, w + 1, device=x.device, dtype=xr.dtype).view(1, 1, w, 1)
        ctx = cs / cnt
        return (self.w2(F.gelu(self.w1(xr - ctx))) + xr).reshape(B, -1, D)[:, :T]

class ExOff(nn.Module):

    def __init__(self, dim, P=64):
        super().__init__()
        self.P = int(P)
        h = dim // 2
        self.w1 = nn.Linear(dim, h, bias=False)
        self.w2 = nn.Linear(h, dim, bias=False)
        self.u1 = nn.Linear(dim, h, bias=False)
        self.u2 = nn.Linear(h, dim, bias=False)

    def forward(self, x):
        (B, T, D) = x.shape
        P = min(self.P, max(T - 1, 1))
        if P > 0:
            sh = torch.zeros_like(x)
            sh[:, P:] = x[:, :-P]
        else:
            sh = x
        m = self.w2(F.gelu(self.w1(sh)))
        g = torch.sigmoid(self.u2(F.gelu(self.u1(x))))
        return m * g

class _ChunkCE(torch.autograd.Function):

    @staticmethod
    def forward(ctx, x, W, label, chunk):
        (N, D) = x.shape
        V = W.shape[0]
        total = x.new_zeros(())
        cnt = x.new_zeros(())
        with torch.no_grad():
            for i in range(0, N, chunk):
                j = min(i + chunk, N)
                lg = x[i:j] @ W.t()
                total = total + torch.nn.functional.cross_entropy(lg.float(), label[i:j], reduction='sum')
                cnt = cnt + (label[i:j] >= 0).sum()
                del lg
        ctx.save_for_backward(x, W, label)
        ctx.chunk = int(chunk)
        ctx.N = N
        ctx.V = V
        return total / max(1, cnt)

    @staticmethod
    def backward(ctx, grad_out):
        (x, W, label) = ctx.saved_tensors
        (chunk, N, V) = (ctx.chunk, ctx.N, ctx.V)
        gx = torch.zeros_like(x)
        gW = torch.zeros_like(W)
        _nv_tot = (label >= 0).sum().clamp(min=1)
        scale = grad_out / _nv_tot
        with torch.enable_grad():
            for i in range(0, N, chunk):
                j = min(i + chunk, N)
                xb = x[i:j].detach().requires_grad_(True)
                Wb = W.detach().requires_grad_(True)
                lg = xb @ Wb.t()
                loss = torch.nn.functional.cross_entropy(lg.float(), label[i:j], reduction='mean')
                (gi, gw) = torch.autograd.grad(loss, (xb, Wb))
                _nv_c = (label[i:j] >= 0).sum().clamp(min=1).to(gi.dtype)
                _k3 = grad_out * (_nv_c / _nv_tot)
                gx[i:j] = gi * _k3
                gW += gw * _k3
                del lg, xb, Wb, gi, gw
        return (gx, gW, None, None)

def build_pool(kind, dim, ffn_ratio=0.5, n_experts=None):
    _n = N_EXPERTS if n_experts is None else int(n_experts)
    if kind == 'iso':
        return nn.ModuleList([ExGLU(dim, ffn_ratio) for _ in range(_n)])
    _ID = ExZero if ID_ZERO else ExId
    if kind == 'dense':
        return nn.ModuleList([ExGLUWide(dim, ffn_ratio, _n)] + [_ID() for _ in range(_n - 1)])
    if kind == 'wide':
        _m = int(os.environ.get('TABBY_WIDE_M', '2'))
        _m = max(1, min(_m, _n))
        return nn.ModuleList([ExGLUWide(dim, ffn_ratio, _n / float(_m)) for _ in range(_m)] + [_ID() for _ in range(_n - _m)])
    _nu = os.environ.get('TABBY_NU_W', '')
    _wlist = [int(x) for x in _nu.split(',')] if _nu else None
    if kind == 'het5':
        _mix = int(os.environ.get('TABBY_HET_MIX', '-1'))
        if _mix >= 0:
            _hetd = [ExWin(dim), ExOff(dim), ExWin2(dim), ExGLU(dim, ffn_ratio), _ID()]
            _pool5 = [_hetd[i] if i < _mix else ExGLU(dim, ffn_ratio) for i in range(5)]
            print('[HET-MIX] mix=%d ⇒ %s' % (_mix, [type(u).__name__ for u in _pool5]), flush=True)
            return nn.ModuleList(_pool5)
        if _wlist is not None:
            _s1 = ExRetSlot(dim, hw=_HETRET_HW) if _HETRET == 1 else ExOffW(dim, _wlist[1])
            _s2 = ExConv(dim, hw=_HETCONV_HW, K=_HETCONV_K) if _HETCONV == 1 else ExWin2W(dim, _wlist[2])
            print('[NU] 非均匀宽度 %r ⇒ 槽0=ExWinW(%d) 槽3=ExGLUW(%d)' % (_wlist, _wlist[0], _wlist[3]), flush=True)
            return nn.ModuleList([ExWinW(dim, _wlist[0]), _s1, _s2, ExGLUW(dim, h=_wlist[3]), _ID()])
        if _HETRET == 1 or _HETCONV == 1:
            _s1 = ExRetSlot(dim, hw=_HETRET_HW) if _HETRET == 1 else ExOff(dim)
            _s2 = ExConv(dim, hw=_HETCONV_HW, K=_HETCONV_K) if _HETCONV == 1 else ExWin2(dim)
            print('[HETRET=%d HETCONV=%d] 槽1=%s｜槽2=%s' % (_HETRET, _HETCONV, type(_s1).__name__, type(_s2).__name__), flush=True)
            return nn.ModuleList([ExWin(dim), _s1, _s2, ExGLU(dim, ffn_ratio), _ID()])
        return nn.ModuleList([ExWin(dim), ExOff(dim), ExWin2(dim), ExGLU(dim, ffn_ratio), _ID()])
    _mix = int(os.environ.get('TABBY_HET_MIX', '-1'))
    if _mix >= 0:
        _hetd = [ExWin(dim), ExLin(dim), ExFFN(dim), ExGLU(dim, ffn_ratio), _ID()]
        _poolH = [_hetd[i] if i < _mix else ExGLU(dim, ffn_ratio) for i in range(5)]
        print('[HET-MIX] mix=%d ⇒ %s' % (_mix, [type(u).__name__ for u in _poolH]), flush=True)
        return nn.ModuleList(_poolH)
    return nn.ModuleList([ExWin(dim), ExLin(dim), ExFFN(dim), ExGLU(dim, ffn_ratio), _ID()])

def packed_pool_forward(pool, h):
    _fs = os.environ.get('TABBY_FORCE_STACK') == '1'
    if _fs and pool and all((isinstance(u, ExGLU) for u in pool)):
        return torch.stack([u(h) for u in pool], dim=-2)
    if not pool or not all((isinstance(u, ExGLU) for u in pool)):
        _outs = [u(h) for u in pool]
        if os.environ.get('TABBY_HET_SCALENORM') == '1':
            _tg2 = float(_es_get('TABBY_HET_SN_TARGET', '1.0'))
            _sn_idx = set((int(x) for x in _es_get('TABBY_HET_SN_IDX', '0,2,3').split(',') if x.strip().isdigit()))
            _new = []
            for (_i, o) in enumerate(_outs):
                if _i in _sn_idx:
                    _r = o.detach().float().pow(2).mean(dim=-1, keepdim=True).clamp(min=1e-12).sqrt()
                    _new.append(o * (_tg2 / _r).to(o.dtype))
                else:
                    _new.append(o)
            _outs = _new
        return torch.stack(_outs, dim=-2)
    (B, T, D) = h.shape
    N = len(pool)
    hd = pool[0].w.out_features
    if os.environ.get('TABBY_POOL_SPLIT', '0') == '1':
        Ww = torch.cat([u.w.weight for u in pool], dim=0)
        Wv = torch.cat([u.v.weight for u in pool], dim=0)
        a = F.silu(F.linear(h, Ww)).view(B, T, N, hd)
        b = F.linear(h, Wv).view(B, T, N, hd)
        act = a * b
    else:
        _stu2 = globals().get('_STU_REF', [None])[0]
        _fuse_stu = _es_get('TABBY_STU_INPOOL', '0') == '1' and _stu2 is not None
        if _fuse_stu:
            _s1w = _stu2['s1'].weight
            _sgw = _stu2['sg'].weight
            _s1b = _stu2['s1'].bias
            _sgb = _stu2['sg'].bias
            Wup = torch.cat([t for u in pool for t in (u.w.weight, u.v.weight)] + [_s1w, _sgw], dim=0)
            _bup = torch.cat([torch.zeros(2 * N * hd, device=h.device, dtype=h.dtype), _s1b, _sgb], dim=0)
            _upall = F.linear(h, Wup, _bup)
            up = _upall[:, :, :2 * N * hd].view(B, T, N, 2, hd)
            act = F.silu(up[:, :, :, 0, :]) * up[:, :, :, 1, :]
            _hh2 = int(_s1w.shape[0])
            _s1o = _upall[:, :, 2 * N * hd:2 * N * hd + _hh2]
            _sgo = _upall[:, :, 2 * N * hd + _hh2:]
            globals()['_STU_OUT'] = F.gelu(_s1o) * torch.sigmoid(_sgo)
        else:
            Wup = torch.cat([t for u in pool for t in (u.w.weight, u.v.weight)], dim=0)
            up = F.linear(h, Wup).view(B, T, N, 2, hd)
            act = F.silu(up[:, :, :, 0, :]) * up[:, :, :, 1, :]
    Wo = torch.stack([u.o.weight for u in pool], dim=0)
    bo = torch.stack([u.o.bias for u in pool], dim=0)
    ap = act.permute(2, 0, 1, 3).reshape(N, B * T, hd)
    out = torch.bmm(ap, Wo.transpose(1, 2)) + bo.unsqueeze(1)
    return out.reshape(N, B, T, D).permute(1, 2, 0, 3)

class TabbyBlock(nn.Module):
    """层 = 粥(检索·全开) + [N=5 专家池·共享 router/metric] 混合"""

    def __init__(self, dim, router, metric, pool_kind, ring=2, tree_full=False, phase_on=False, pos_on=False, skip_gate=False, heads=None, ffn_ratio=0.5, n_experts=None):
        super().__init__()
        _want = _impl_of('cascade')
        _mc = os.environ.get('TABBY_MEM_CLASS', 'memts').lower()
        if _mc in ('memts', 'v9', 'ts'):
            try:
                import mem_ts as _mts
                _mt_dim = int(locals().get('dim') or 768)
                _mt_heads = int(locals().get('heads') or 6)
                _mt_nc = int(os.environ.get('TABBY_MEM_NC', '16'))
                _mt_hid = int(os.environ.get('TABBY_STU_H', '1066'))

                def _mk_memts(**_kw):
                    return _mts.MemTS(_mt_dim, heads=_mt_heads, hidden=_mt_hid, nc=_mt_nc)
                _cls = _mk_memts
                print('[MEM-CLASS] MemTS 生效（V9 最终方案：金字塔单路+学生 h=%d nc=%d heads=%d）' % (_mt_hid, _mt_nc, _mt_heads), flush=True)
            except Exception as _e:
                print('[MEM-CLASS] MemTS 载入失败 %r ⇒ 回退 cascade' % (_e,), flush=True)
                _use_fast = _want != 'ref' and _FastMem is not None
                _cls = _FastMem if _use_fast else CascadePondMemory
        elif _mc in ('window', 'wm', 'win'):
            try:
                import window_mem as _wm
                _wm_dim = int(locals().get('dim') or 768)
                _wm_heads = int(os.environ.get('TABBY_WM_HEADS', '6'))
                _wm_lk = int(os.environ.get('TABBY_LOCK_K', '8'))

                def _mk_wm(**_kw):
                    return _wm.WindowMem(_wm_dim, heads=_wm_heads, lock_k=_wm_lk)
                _cls = _mk_wm
                print('[MEM-CLASS] WindowMem 生效（无金字塔，闭包已修）', flush=True)
            except Exception as _e:
                print('[MEM-CLASS] WindowMem 载入失败 %r ⇒ 回退 cascade' % (_e,), flush=True)
                _use_fast = _want != 'ref' and _FastMem is not None
                _cls = _FastMem if _use_fast else CascadePondMemory
        else:
            _use_fast = _want != 'ref' and _FastMem is not None
            _cls = _FastMem if _use_fast else CascadePondMemory
        _chunk = int(os.environ.get('TABBY_CHUNK', '64'))
        _lock_k = int(os.environ.get('TABBY_LOCK_K', '8'))
        _pyr = int(os.environ.get('TABBY_PYR', '8'))
        print('[PYR] active P=%d TABBY_PYR=%r levels_formula=ceil(log_P(ceil(T/chunk)))+1 module_file=%s' % (_pyr, os.environ.get('TABBY_PYR'), __file__), flush=True)
        _mem_kw = dict(chunk=_chunk, lock_k=_lock_k, ring=ring, pyr=_pyr, gate_bias=(0.0, 0.0, 0.0), tree_full=tree_full, phase_on=phase_on, pos_on=pos_on)
        _mod = __import__('sys').modules.get(getattr(_cls, '__module__', ''), None)
        try:
            import inspect as _inspect
            _sig_p = _inspect.signature(_cls.__init__).parameters
            _accepts_dim = 'dim' in _sig_p
            _accepts_heads = 'heads' in _sig_p
        except (TypeError, ValueError):
            _accepts_dim = False
            _accepts_heads = False
        if _accepts_dim:
            _mem_kw['dim'] = dim
        if _accepts_heads and heads is not None:
            _mem_kw['heads'] = int(heads)
        if _es_get('TABBY_MEM_GLOBAL', '0') == '1' or _es_get('TABBY_MEM_XSTEP', '0') == '1':
            from mem_ts import ZeroMem as _ZM2
            self.mem = _ZM2(dim)
        _grp = int(_es_get('TABBY_MEM_GROUP', '1'))
        if _grp > 1:
            _li = int(getattr(self, '_layer_idx', 0))
            _gi = _li // _grp
            _sg2 = globals().setdefault('_GROUP_MEMS', {})
            if _gi not in _sg2:
                _sg2[_gi] = _cls(**_mem_kw)
                print('[MEM-GROUP] 组 %d（层 %d-%d）已建 参数=%.2fM' % (_gi, _gi * _grp, _gi * _grp + _grp - 1, sum((p.numel() for p in _sg2[_gi].parameters())) / 1000000.0), flush=True)
            self.mem = _sg2[_gi]
        elif _es_get('TABBY_MEM_GLOBAL', '0') != '1' and _es_get('TABBY_MEM_XSTEP', '0') != '1':
            self.mem = _cls(**_mem_kw)
        if os.environ.get('TABBY_LIBHANDLE', '1') == '1':
            self.lib = self.mem
        else:
            self.lib = None
        try:
            import builtins as _bi
            _bi.__dsh_p3r_embed__ = None
        except Exception:
            pass
        self.mx_read = os.environ.get('TABBY_READ', 'mem')
        if self.mx_read not in ('mem', 'off', 'mem+win', 'win'):
            raise SystemExit('[MX] TABBY_READ=%r 非法(mem|off|mem+win)' % self.mx_read)
        self.mx_win = None
        _mx_lw = int(os.environ.get('TABBY_LOCALWIN', '512'))
        _LW_DESIGN = int(os.environ.get('TABBY_LOCALWIN_DESIGN', '512'))
        if os.environ.get('TABBY_LOCALWIN_STRICT', '1') == '1' and _mx_lw != _LW_DESIGN:
            raise SystemExit('[WIN-CHECK] 窗口宽度 = %d ≠ 设计值 %d ⇒ 拒绝启动。\n            \n            如需放宽：TABBY_LOCALWIN_STRICT=0（或设 TABBY_LOCALWIN=%d）' % (_mx_lw, _LW_DESIGN, _LW_DESIGN))
        if self.mx_read in ('mem+win', 'win') and _mx_lw > 0:
            if _MXWinSoftmax is None:
                raise SystemExit('[MX] TABBY_READ=mem+win 但 local_softmax 导入失败')
            _mx_da = int(os.environ.get('TABBY_WIN_DA', '0')) or dim // 2
            self.mx_win = _MXWinSoftmax(dim, int(heads or 8), win=_mx_lw, attn_dim=_mx_da)
        if not globals().get('_MX_BANNER_DONE'):
            globals()['_MX_BANNER_DONE'] = True
            print('[MX] read=%s localwin=%s win_da=%s ffn_h=%s mem=%s' % (self.mx_read, _mx_lw, os.environ.get('TABBY_WIN_DA', '-'), os.environ.get('TABBY_FFN_H', '-'), type(self.mem).__name__), flush=True)
        (self.dim_, self.heads_, self.ffn_ratio_) = (dim, heads, ffn_ratio)
        self.norm1 = nn.LayerNorm(dim)
        self.norm2 = nn.LayerNorm(dim)
        if getattr(self, 'mem', None) is not None:
            _nrm = getattr(self, 'norm2', None)
            if _nrm is not None:
                self.mem.__dict__['p3r_use_norm'] = _nrm
            else:
                print('[WIRE] norm2 不存在 ⇒ p3r_use_norm 未接（不静默）', flush=True)
        self._need_w = nn.Linear(int(dim), 1) if os.environ.get('TABBY_LIB_NEEDPROBE', '1') == '1' else None
        if self._need_w is not None:
            nn.init.zeros_(self._need_w.weight)
            nn.init.zeros_(self._need_w.bias)
        self.pool = build_pool(pool_kind, dim, ffn_ratio, n_experts)
        (self.router, self.metric) = (router, metric)
        self.skip_on = bool(skip_gate)
        if self.skip_on:
            self.skip = nn.Linear(dim, 1)
            with torch.no_grad():
                self.skip.bias.fill_(3.0)
        self.last_skip = None
        self.last_in = None
        self.hetnoid_on = bool(_HETNOID > 0)
        self.dynk_on = bool(_DYNK > 0)
        self.dynk_hard = bool(_DYNK > 0 and _DYNK_HARD > 0)
        if self.dynk_on:
            _rng = torch.get_rng_state()
            self.khead = nn.Linear(dim, 1)
            torch.set_rng_state(_rng)
            with torch.no_grad():
                self.khead.weight.zero_()
                self.khead.bias.fill_(_DYNK_B0)
        self.probes = False

    def forward(self, x, tau, total_sigma):
        h1 = self.norm1(x)
        if self.probes:
            self.last_in = h1.detach()
        _es_used = False
        _libpure_on = _es_get('TABBY_LIBPURE', '1') == '1'
        if self.mx_read in ('off', 'win'):
            m = torch.zeros_like(h1)
        elif not _libpure_on and _MX_GRADCKPT and torch.is_grad_enabled():
            _ci_g = getattr(self, '_cur_ids', None)
            _sig_key = type(self.mem)
            _sig_cache = _MEM_SIG_CACHE.get(_sig_key)
            if _sig_cache is None:
                try:
                    import inspect as _insp_g
                    _sig_cache = 'token_ids' in _insp_g.signature(self.mem.forward).parameters
                except Exception:
                    _sig_cache = False
                _MEM_SIG_CACHE[_sig_key] = _sig_cache
            _ok_ti_g = _sig_cache
            _cd_g = getattr(self, '_cur_doc', None)
            _ok_cd_g = False
            if _cd_g is not None:
                try:
                    import inspect as _insp_cd
                    _ok_cd_g = 'cur_start' in _insp_cd.signature(self.mem.forward).parameters
                except Exception:
                    _ok_cd_g = False
            _kw_g = {}
            if _ci_g is not None and _ok_ti_g:
                _kw_g['token_ids'] = _ci_g
            if _cd_g is not None and _ok_cd_g:
                _kw_g['cur_start'] = _cd_g
            if _es_get('TABBY_ENTFIX', '1') == '1':
                try:
                    import builtins as _biEF
                    _stEF = getattr(_biEF, '__dsh_f6_state__', None)
                    if _stEF is not None and _stEF.get('ent') is not None:
                        self.mem._lm_ent_prev = _stEF['ent']
                except Exception:
                    pass
            _mem_outside = _es_get('TABBY_MEM_OUTSIDE_CKPT', '1') == '1'
            if _es_get('TABBY_MEM_XSTEP', '0') == '1':
                _xm = globals().get('_XSTEP_MEM', None)
                if _xm is not None:
                    _ki = int(getattr(self, '_layer_idx', 0))
                    m = _xm[:, :, _ki, :] * float(_es_get('TABBY_XS_SCALE', '1.0'))
                    _es_used = True
            _async_on = _es_get('TABBY_ASYNC_STU', '0') == '1'
            _st2 = globals().setdefault('_STREAM2', [None])
            _ev = globals().setdefault('_EVT', [None])
            _mm = None
            if _async_on and torch.is_grad_enabled():
                try:
                    if _st2[0] is None:
                        _st2[0] = torch.cuda.Stream()
                        _ev[0] = torch.cuda.Event()
                    _st2[0].wait_stream(torch.cuda.current_stream())
                    with torch.cuda.stream(_st2[0]):
                        _mm = self.mem(h1, **_kw_async) if False else self.mem(h1)
                        _ev[0].record(_st2[0])
                except Exception as _ae:
                    if not globals().get('_ASYNC_ERR'):
                        globals()['_ASYNC_ERR'] = True
                        print('[ASYNC] err %r' % (_ae,), flush=True)
                    _mm = None
            if _mm is not None:
                torch.cuda.current_stream().wait_event(_ev[0])
                m = _mm
                _es_used = True
            if _es_get('TABBY_MEM_GLOBAL', '0') == '1':
                _gm = globals().get('_GLOBAL_MEM', [None])[0]
                if _gm is not None:
                    _gs = float(_es_get('TABBY_GM_SCALE', '12'))
                    m = _gm / _gs
                    _es_used = True
            _es_used = False
            if _mem_outside:
                if _EXACT_SINGLE_MODE != '0' and _es_get('TABBY_MEM_BASE_GRAD_EXACT', '0') == '1' and torch.is_grad_enabled() and h1.requires_grad:
                    _mb0 = getattr(self.mem, 'base', None)
                    if _mb0 is not None:
                        _k0 = type(self.mem)
                        _ok0 = _EXACT_SINGLE_OK.get(_k0)
                        if _ok0 is None:
                            if _EXACT_SINGLE_MODE == '1':
                                _ok0 = True
                                print('[EXACT-SINGLE] mode=1 强制单跑（跳过自证）', flush=True)
                            elif _es_get('TABBY_LIB', '0') == '1' and _es_get('TABBY_MEM_BASE_GRAD', '0') != '1':
                                _ok0 = False
                                print('[EXACT-SINGLE] TABBY_LIB=1 且未开 MEM_BASE_GRAD ⇒ 图书馆真注入、值与 base 不等价 ⇒ 走老路（双跑）', flush=True)
                            elif _es_get('TABBY_LIB', '0') == '1':
                                _ok0 = True
                                print('[BGEXACT] MEM_BASE_GRAD=1 ⇒ base 已单独跑（带梯度） ⇒ 跳过 EXACT 双跑（省一遍前向）', flush=True)
                            else:
                                try:
                                    with torch.no_grad():
                                        if _es_get('TABBY_LIB_ALWAYS_NG', '0') == '1':
                                            with torch.no_grad():
                                                _w0 = self.mem(h1, **_kw_g)
                                        else:
                                            _w0 = self.mem(h1, **_kw_g)
                                        _b0 = _mb0(h1)
                                    _ok0 = bool(torch.equal(_w0, _b0))
                                except Exception as _eqe:
                                    _ok0 = False
                                    print('[EXACT-SINGLE] 自证异常 %r ⇒ 回退双跑' % (_eqe,), flush=True)
                                print('[EXACT-SINGLE] 首调自证：mem(x) 与 mem.base(x) 逐位相同=%s ⇒ 单跑=%s（EXACT 双跑省 1 遍前向；值与梯度逐位不变）' % (_ok0, _ok0), flush=True)
                            _EXACT_SINGLE_OK[_k0] = _ok0
                        if _ok0:
                            _nfree = int(_es_get('TABBY_MEM_FREE_LAYERS', '0'))
                            if _nfree > 0 and (not getattr(self, '_free_said', False)):
                                self._free_said = True
                                if getattr(self, '_layer_idx', 9999) == 0:
                                    print('[MEM-FREE] TABBY_MEM_FREE_LAYERS=%d ⇒ 前 %d 层不做检查点（每层 ≈ −15.5 ms/步、+2 GB 显存；FREE=6 实测 −91 ms）' % (_nfree, _nfree), flush=True)
                            if _nfree > 0 and getattr(self, '_layer_idx', 9999) < _nfree:
                                m = _mb0(h1)
                            else:
                                m = _ckpt.checkpoint(_mb0, h1, use_reentrant=False, determinism_check='none')
                            _es_used = True
                            if not globals().get('_ES_SAID'):
                                globals()['_ES_SAID'] = True
                                print('[EXACT-SINGLE] 生效：EXACT 的重复前向已去掉（值/梯度逐位不变） 回退=TABBY_MEM_EXACT_SINGLE=0', flush=True)
                if not _es_used:
                    if _es_get('TABBY_MEM_NOGRAD', '0') == '1':
                        with torch.no_grad():
                            m = self.mem(h1, **_kw_g)
                    else:
                        _lg3 = _es_get('TABBY_LIB_ALWAYS_NG', 'detach')
                        if _lg3 == '1':
                            with torch.no_grad():
                                m = self.mem(h1, **_kw_g)
                        elif _lg3 == 'detach':
                            m = self.mem(h1, **_kw_g).detach()
                        else:
                            m = self.mem(h1, **_kw_g)
            elif _ci_g is not None and _ok_ti_g or (_cd_g is not None and _ok_cd_g):
                m = _ckpt.checkpoint(self.mem, h1, **_kw_g, use_reentrant=False, determinism_check='none')
            else:
                m = _ckpt.checkpoint(self.mem, h1, use_reentrant=False, determinism_check='none')
        else:
            _ci_ = getattr(self, '_cur_ids', None)
            try:
                import inspect as _insp
                _ok_ti = 'token_ids' in _insp.signature(self.mem.forward).parameters
            except Exception:
                _ok_ti = False
            try:
                import builtins as _bi6
                _st = getattr(_bi6, '__dsh_f6_state__', None)
                if _st is not None and _st.get('ent') is not None:
                    self.mem._lm_ent_prev = _st['ent']
            except Exception:
                pass
            _cd_ = getattr(self, '_cur_doc', None)
            _ok_cd = False
            if _cd_ is not None:
                try:
                    import inspect as _insp_cd2
                    _ok_cd = 'cur_start' in _insp_cd2.signature(self.mem.forward).parameters
                except Exception:
                    _ok_cd = False
            _kw_ = {}
            if _ci_ is not None and _ok_ti:
                _kw_['token_ids'] = _ci_
            if _es_get('TABBY_LIB', '0') == '1' and _es_get('TABBY_LIB_INDEP', '1') == '1' and (_ci_ is not None):
                try:
                    globals()['_LIB_TOK_IDS'] = _ci_
                    globals()['_LIB_TOK_IDS_SET'] = True
                    _qa_g = globals().get('_LIB_Q_ABS')
                    _qw_g = int(globals().get('_LIB_Q_ABS_W', -1) or -1)
                    _tt_ = int(_ci_.shape[1])
                    _ws_ = int(globals().get('_LIB_WIN0', 0) or 0)
                    if _qa_g is None or _qw_g != _ws_ or int(_qa_g.shape[1]) != _tt_:
                        _qa_g = torch.arange(_tt_, device=_ci_.device).reshape(1, -1) + _ws_
                        globals()['_LIB_Q_ABS'] = _qa_g
                        globals()['_LIB_Q_ABS_W'] = _ws_
                    globals()['_LIB_Q_ABS'] = torch.arange(_tt_, device=_ci_.device).reshape(1, -1) + _ws_
                except Exception as _tie:
                    if not globals().get('_LIB_TID_ERR'):
                        globals()['_LIB_TID_ERR'] = True
                        print('[LIB-IND] tok_ids expose err: %r' % (_tie,), flush=True)
            if _cd_ is not None and _ok_cd:
                _kw_['cur_start'] = _cd_
            m = self.mem(h1, **_kw_)
        if _es_get('TABBY_MEM_BASE_GRAD_EXACT', '0') == '1' and (not _es_used):
            try:
                _mb = getattr(self.mem, 'base', None)
                if _mb is not None and torch.is_grad_enabled():
                    try:
                        import torch.utils.checkpoint as _ck2
                        _nfree2 = int(_es_get('TABBY_MEM_FREE_LAYERS', '0'))
                        if _nfree2 > 0 and getattr(self, '_layer_idx', 9999) < _nfree2:
                            _y_g = _mb(h1)
                        else:
                            _y_g = _ck2.checkpoint(_mb, h1, use_reentrant=False, determinism_check='none')
                    except Exception:
                        _y_g = _mb(h1)
                    m = m + (_y_g - _y_g.detach())
                    if not globals().get('_EXACT_SAID'):
                        globals()['_EXACT_SAID'] = True
                        print('[EXACT-SPLIT] mem.base 梯度路径已注入（数值不变）', flush=True)
            except Exception as _ee:
                if not globals().get('_EXACT_ERR'):
                    globals()['_EXACT_ERR'] = True
                    print('[EXACT-SPLIT] 失败: %r' % (_ee,), flush=True)
        if self.mx_win is not None:
            try:
                _POOL_SELF[0] = self
            except Exception:
                pass
            if _es_get('TABBY_LIB_INDEP', '1') == '1' and _es_get('TABBY_LIB', '0') == '1':
                try:
                    from library_adapter import get_library, lib_query
                    from local_softmax import _PLANE_KV as _PKV_IND
                    _libd = get_library(dim=int(h1.shape[-1]), chunk=int(getattr(self, 'chunk', 256) or 256), device=h1.device)
                    _has_emb = getattr(_libd, '_field_emb', None) is not None or getattr(_libd, '_emb', None) is not None
                    if _has_emb and (not _libd.enabled):
                        _libd.enable(True)
                        if not globals().get('_EMBFIX_SAID'):
                            globals()['_EMBFIX_SAID'] = True
                            print('[EMBFIX] 库已强制 enable（之前属性名不一致）', flush=True)
                    if not globals().get('_PROBE_P1PATH'):
                        globals()['_PROBE_P1PATH'] = 0
                    globals()['_PROBE_P1PATH'] += 1
                    if globals()['_PROBE_P1PATH'] <= 3 or globals()['_PROBE_P1PATH'] % 200 == 0:
                        print('[PROBE-P1PATH] #%d enabled=%s tok=%s qab=%s' % (globals()['_PROBE_P1PATH'], _libd.enabled, globals().get('_LIB_TOK_IDS') is not None, globals().get('_LIB_Q_ABS') is not None), flush=True)
                    _qw = getattr(self, 'mx_win', None)
                    _tok = globals().get('_LIB_TOK_IDS', None)
                    _qab = globals().get('_LIB_Q_ABS', None)
                    if _qw is not None and _tok is not None and (_qab is not None):
                        _T9 = int(h1.shape[1])
                        _Tk = int(_tok.shape[1])
                        _Tq = int(_qab.shape[1])
                        _Tn = min(_Tk, _Tq, _T9)
                        _tok = _tok[:, :_Tn]
                        _qab = _qab[:, :_Tn]

                        def _qkv_fn(_h, _w=_qw):
                            _o = _w.qkv(_h)
                            (_q, _k, _v) = _o.split(_w.da, dim=-1)
                            return (_q, _k, _v)
                        _wp = globals().get('_LIB_WIN0', None)
                        _lastwp = globals().get('_LIB_LAST_WRITE', -1)
                        try:
                            globals().setdefault('_WRDBG_N', [0])
                            _WRDBG_N[0] += 1
                            if _WRDBG_N[0] <= 3 or _WRDBG_N[0] % 200 == 0:
                                print('[WRDBG] n=%d wp=%s lastwp=%s tok=%s' % (_WRDBG_N[0], _wp, _lastwp, _tok is not None), flush=True)
                        except Exception:
                            pass
                        if _wp is not None and int(_wp) != int(_lastwp):
                            globals()['_LIB_LAST_WRITE'] = int(_wp)
                            _wpos0 = int(globals().get('_LIB_LAST_POS0', 0))
                            if int(_wp) > 0 and _tok is not None:
                                try:
                                    globals().setdefault('_WRPOS_N', [0])
                                    _WRPOS_N[0] += 1
                                    if _WRPOS_N[0] <= 5 or _WRPOS_N[0] % 200 == 0:
                                        print('[WRPOS] n=%d pos0=%d wp=%d tok=%s' % (_WRPOS_N[0], int(_wpos0), int(_wp), tuple(_tok.shape)), flush=True)
                                    from library_adapter import lib_write_ring
                                    _prev_tok = globals().get('_LIB_PREV_TOK', None)
                                    if _prev_tok is not None:
                                        lib_write_ring(_prev_tok, _wpos0)
                                    try:
                                        globals()['_LIB_PREV_TOK'] = _tok.detach() if hasattr(_tok, 'detach') else _tok
                                    except Exception:
                                        globals()['_LIB_PREV_TOK'] = _tok
                                    globals().setdefault('_WR_OK', [0])
                                    _WR_OK[0] += 1
                                    if _WR_OK[0] <= 3 or _WR_OK[0] % 100 == 0:
                                        print('[WR-OK] n=%d wp=%d pos0=%d' % (_WR_OK[0], int(_wp), _wpos0), flush=True)
                                except Exception as _we:
                                    if not globals().get('_LIB_WR_ERR'):
                                        globals()['_LIB_WR_ERR'] = True
                                        print('[LIB-WR] err %r' % (_we,), flush=True)
                            globals()['_LIB_LAST_POS0'] = int(_wp)
                        try:
                            globals().setdefault('_QABS_N', [0])
                            _QABS_N[0] += 1
                            if _QABS_N[0] <= 5 or _QABS_N[0] % 500 == 0:
                                print('[QABSDBG] n=%d tok=%s qab=[%d..%d] T=%d win0=%s' % (_QABS_N[0], tuple(_tok.shape), int(_qab.reshape(-1)[0]) if _qab.numel() > 0 else -1, int(_qab.reshape(-1)[-1]) if _qab.numel() > 0 else -1, int(_qab.shape[-1]), globals().get('_LIB_WIN0')), flush=True)
                        except Exception:
                            pass
                        try:
                            from library_adapter import lib_maintain
                            lib_maintain(int(globals().get('_WR_STEP', 0)))
                        except Exception:
                            pass
                        _kv = lib_query(_tok, h1, _qkv_fn, _qab)
                        _st = globals().setdefault('_LIB_CALL_STAT', [0, 0, 0])
                        _st[0] += 1
                        if _kv is not None:
                            _st[1] += 1
                            _st[2] += int(_kv[0].shape[1])
                        if _st[0] % 200 == 0:
                            print('[LIB-STAT] 调用=%d 有KV=%d 总路数=%d' % (_st[0], _st[1], _st[2]), flush=True)
                        if _kv is not None:
                            (_lk, _lv) = (_kv[0], _kv[1])
                            _Bh2 = int(h1.shape[0])
                            _nh = int(self.mx_win.h)
                            _nhd = int(self.mx_win.hd)
                            _lk = _lk.reshape(1, -1, _nh, _nhd).permute(0, 2, 1, 3).expand(_Bh2, -1, -1, -1)
                            _lv = _lv.reshape(1, -1, _nh, _nhd).permute(0, 2, 1, 3).expand(_Bh2, -1, -1, -1)
                            _lk = _lk / math.sqrt(float(_nhd))
                            _vd = _kv[2] if len(_kv) > 2 else None
                            if getattr(self, '_need_w', None) is not None:
                                try:
                                    _nm2 = torch.sigmoid(self._need_w(h1))
                                    _g_scalar = _nm2.mean()
                                    _lv = _lv * _g_scalar
                                    _NP2 = globals().setdefault('_JUDGE_STAT', [0, 0.0])
                                    _NP2[0] += 1
                                    _NP2[1] += float(_g_scalar)
                                    if _NP2[0] % 500 == 0:
                                        print('[JUDGE] n=%d 层级门=%.4f（可微分⇒会学）KV路=%d' % (_NP2[0], _NP2[1] / _NP2[0], int(_lv.shape[-2])), flush=True)
                                except Exception as _npe:
                                    if not globals().get('_NPE_SAID'):
                                        globals()['_NPE_SAID'] = True
                                        print('[JUDGE-ERR] %r' % (_npe,), flush=True)
                            _fsi = globals().get('_LIB_FULLSP_POS')
                            _fsn = None
                            if _fsi is not None:
                                try:
                                    if int(_fsi.numel()) == int(_lk.shape[-2]):
                                        _fsn = _fsi.to(_lk.device).detach()
                                except Exception:
                                    _fsn = None
                            _Kv = None
                            try:
                                _NSL2 = int(os.environ.get('TABBY_LIB_NSLOT', '8'))
                                if _NSL2 > 1 and int(_lk.shape[-2]) >= 4 * _NSL2 and (str(os.environ.get('TABBY_LIB_PERPOS', '1')) == '1'):
                                    _Kv = _NSL2
                                    _fsn = None
                            except Exception:
                                _Kv = None

                            def _mk(_a, _b, _c, _p, _k):
                                return (_a, _b, _c, _p, _k) if _k is not None else (_a, _b, _c, _p)
                            if getattr(self, '_need_w', None) is not None:
                                _PKV_IND[0] = _mk(_lk.detach(), _lv, _vd.detach() if _vd is not None else None, _fsn, _Kv)
                            else:
                                _PKV_IND[0] = _mk(_lk.detach(), _lv.detach(), _vd.detach() if _vd is not None else None, _fsn, _Kv)
                    else:
                        _PKV_IND[0] = None
                except Exception as _ie:
                    if not globals().get('_LIB_IND_ERR'):
                        globals()['_LIB_IND_ERR'] = True
                        import traceback as _tb
                        print('[LIB-IND] exception: %r' % (_ie,), flush=True)
                        print('[LIB-IND] tb=%s' % (str(_tb.format_exc())[:800],), flush=True)
                    try:
                        _PKV_IND[0] = None
                    except Exception:
                        pass
            if _es_get('TABBY_POOL_KV', '1') == '1' and (not (_es_get('TABBY_LIB_INDEP', '1') == '1' and _es_get('TABBY_LIB', '0') == '1')):
                try:
                    from local_softmax import _PLANE_KV
                    from local_softmax import _LIB_EMB_G
                    _le = _LIB_EMB_G[0]
                    if _le is not None:
                        _le = _le.to(h1.device)
                        _lqkv = self.mx_win.qkv(_le)
                        (_lq, _lk, _lv) = _lqkv.split(self.mx_win.da, dim=-1)
                        _Bh = int(h1.shape[0])
                        _lk = _lk.reshape(1, -1, self.mx_win.h, self.mx_win.hd).permute(0, 2, 1, 3)
                        _lv = _lv.reshape(1, -1, self.mx_win.h, self.mx_win.hd).permute(0, 2, 1, 3)
                        if _es_get('TABBY_KV_GRAD', '0') != '1':
                            _lk = _lk.detach()
                            _lv = _lv.detach()
                        if _es_get('TABBY_CUT5', '1') == '1':
                            _lk = _lk.expand(_Bh, -1, -1, -1)
                            _lv = _lv.expand(_Bh, -1, -1, -1)
                        else:
                            _lk = _lk.expand(_Bh, -1, -1, -1).contiguous()
                            _lv = _lv.expand(_Bh, -1, -1, -1).contiguous()
                        _lk = _lk / math.sqrt(self.mx_win.hd)
                        _nmask = None
                        if getattr(self, '_need_w', None) is not None:
                            try:
                                _nm = torch.sigmoid(self._need_w(h1)).reshape(-1)
                                _nmask = _nm > 0.5
                                _NP = globals().setdefault('_JUDGE_STAT', [0, 0.0, 0])
                                _NP[0] += 1
                                _NP[1] += float(_nm.mean())
                                _NP[2] += int(_nmask.sum())
                                if _NP[0] % 500 == 0:
                                    print('[JUDGE] n=%d 平均门=%.3f 开门位置=%d' % (_NP[0], _NP[1] / _NP[0], _NP[2]), flush=True)
                            except Exception:
                                _nmask = None
                        _PLANE_KV[0] = (_lk, _lv, _nmask) if _nmask is not None else (_lk, _lv)
                    else:
                        _PLANE_KV[0] = None
                except Exception as _pke:
                    if not globals().get('_PKVE_SAID'):
                        globals()['_PKVE_SAID'] = True
                        print('[POOL-KV] err %r' % (_pke,), flush=True)
            m = m + self.mx_win(h1)
            try:
                from local_softmax import _PLANE_KV as _PKV10
                _PKV10[0] = None
            except Exception:
                pass
        if self.skip_on:
            sg = torch.sigmoid(self.skip(h1))
            m = m * sg
            self.last_skip = sg.detach()
        x = x + m
        h = self.norm2(x)
        expert_mod = self.metric(h)
        (weights, collapse_mask, psi_r, psi_i) = self.router(h, tau=tau)
        if getattr(self, 'graphsafe', False) and getattr(self, '_graph_mode', False):
            xi = getattr(self, '_xi', None)
            if xi is None:
                xi = torch.zeros_like(weights)
            weights = weights + weights * xi
            weights = weights / (weights.sum(dim=-1, keepdim=True) + EPS)
        else:
            _xi = torch.randn_like(weights) * total_sigma
            _wn = weights + weights * _xi
            _wn = _wn / (_wn.sum(dim=-1, keepdim=True) + EPS)
            _cond = torch.as_tensor(total_sigma, device=weights.device) > EPS
            weights = torch.where(_cond, _wn, weights)
        weights = weights * expert_mod
        if self.dynk_on and (not self.dynk_hard):
            weights = weights * dynk_gate(weights, self.khead(h), tau=_DYNK_TAU, off=_DYNK_ANNEAL_OFF[0])
            if not _DYNK_SAID[0]:
                _DYNK_SAID[0] = True
                print('[DYNK] active=True tau=%.4g B0=%.4g anneal=%d from=%.3g off=%.4g N=%d 机制=可微预算软门·稠密算 module_file=%s' % (_DYNK_TAU, _DYNK_B0, _DYNK_ANNEAL, _DYNK_ANNEAL_FROM, _DYNK_ANNEAL_OFF[0], int(weights.shape[-1]), __file__), flush=True)
        weights = weights / (weights.sum(dim=-1, keepdim=True) + EPS)
        if _HETCAP < 1.0:
            if _HETMINCAP == 1:
                weights = hetmincap_mask(weights, idx=_HETNOID_IDX)
                if not globals().get('_HETMINCAP_SAID'):
                    globals()['_HETMINCAP_SAID'] = True
                    print('[HETMINCAP] 对称上限生效（w_id<=min其余槽，只限 ExId，零超参）', flush=True)
            _p4_ = self.pool[4] if len(self.pool) > 4 else None
            _has_id_ = isinstance(_p4_, (ExId, ExZero))
            if _has_id_:
                weights = hetcap_mask(weights, idx=4, cap=_HETCAP)
            _rcap = float(_es_get('TABBY_HET_RETCAP', '0'))
            if _rcap > 0.0:
                weights = hetcap_mask(weights, idx=1, cap=_rcap)
                if not globals().get('_RETCAP_SAID'):
                    globals()['_RETCAP_SAID'] = True
                    print('[RETCAP] ExRetSlot 权重上限 cap=%.4f' % _rcap, flush=True)
            if not globals().get('_HETCAP_SAID'):
                globals()['_HETCAP_SAID'] = True
                print('[HETCAP] 恒等槽上限已启用 cap=%.4f' % _HETCAP, flush=True)
        if self.dynk_hard:
            (weights, _kt_h) = dynk_hard_mask(weights, self.khead(h), tau=_DYNK_TAU, off=_DYNK_ANNEAL_OFF[0], step=_DYNK_HARD_STEP[0])
        if self.hetnoid_on:
            weights = hetnoid_mask(weights, idx=_HETNOID_IDX)
        if _es_get('TABBY_ROUTEP', '1') == '1':
            _rc = globals().setdefault('_ROUTEP_CNT', [0])
            _rc[0] += 1
            _lid = globals().setdefault('_ROUTEP_LID', [0])
            _lid[0] = int(getattr(self, '_layer_idx', 0))
            _lc = globals().setdefault('_ROUTEP_LC', {})
            _lidc = _lc.setdefault(_lid[0], [0])
            _lidc[0] += 1
            if _lidc[0] % 40 == 0:
                with torch.no_grad():
                    _mw = weights.float().mean(dim=(0, 1))
                    _mw = _mw / (_mw.sum() + 1e-08)
                    print('[ROUTEP] layer=%d n=%d 均权=[%s] ipr=%.2f gini=%.3f' % (_lid[0], _lidc[0], ', '.join(('%.4f' % v for v in _mw.tolist())), float(1.0 / (_mw ** 2).sum()), float(1.0 - _mw.pow(2).sum() ** 0.5)), flush=True)
            if not _HETNOID_SAID[0]:
                _HETNOID_SAID[0] = True
                print('[HETNOID] active=True idx=%d N=%d 语义=把恒等槽质量置零后重归一(池结构不动) module_file=%s' % (_HETNOID_IDX, int(weights.shape[-1]), __file__), flush=True)
        _dispatch = 0 < _TOPK < int(weights.shape[-1]) or self.dynk_hard
        if _dispatch:
            if not self.dynk_hard:
                weights = topk_mask(weights, _TOPK)
            if _TOPK_MODE == 'ragged':
                x = x + ((ragged_experts(h, weights, self.pool) if _BLOCK_CKPT_ON[0] else _ckpt.checkpoint(ragged_experts, h, weights, self.pool, use_reentrant=False, determinism_check='none')) if _POOL_CKPT else ragged_experts(h, weights, self.pool))
            elif _TOPK_MODE == 'cap':
                x = x + ((capped_experts(h, weights, self.pool) if _BLOCK_CKPT_ON[0] else _ckpt.checkpoint(capped_experts, h, weights, self.pool, use_reentrant=False, determinism_check='none')) if _POOL_CKPT else capped_experts(h, weights, self.pool))
            else:
                if not _TOPK_MASK_SAID[0]:
                    _TOPK_MASK_SAID[0] = True
                    _kept = float((weights > 0).float().sum(-1).mean())
                    print('[TOPK] active k=%d N=%d mode=mask 语义=掩码插在最后一次归一化之后、与专家输出相乘之前 · 保留专家数均值=%.2f module_file=%s' % (_TOPK, int(weights.shape[-1]), _kept, __file__), flush=True)
                outs = (packed_pool_forward(self.pool, h) if _BLOCK_CKPT_ON[0] else _ckpt.checkpoint(packed_pool_forward, self.pool, h, use_reentrant=False, determinism_check='none')) if _POOL_CKPT else (packed_pool_forward(self.pool, h) if _BLOCK_CKPT_ON[0] else _ckpt.checkpoint(packed_pool_forward, self.pool, h, use_reentrant=False, determinism_check='none')) if _POOL_EXPR_ON else packed_pool_forward(self.pool, h)
                x = x + (weights.unsqueeze(-1) * outs).sum(dim=-2)
        else:
            outs = (packed_pool_forward(self.pool, h) if _BLOCK_CKPT_ON[0] else _ckpt.checkpoint(packed_pool_forward, self.pool, h, use_reentrant=False, determinism_check='none')) if _POOL_CKPT else packed_pool_forward(self.pool, h)
            x = x + (weights.unsqueeze(-1) * outs).sum(dim=-2)
        return (x, weights, collapse_mask, psi_r, psi_i)

def causal_metric_forward(self, x):
    """家族 MetricEvolution.forward 的因果版: 唯一改动 = 全局均值 → 因果累积均值"""
    _mgrad_on = _es_get('TABBY_METRIC_GRAD', '0') == '1'
    with torch.no_grad():
        g_detached = None if _mgrad_on else self.metric_g.detach()
        cs = torch.cumsum(x, dim=1)
        cnt = _arange_c(1, x.shape[1] + 1, device=x.device, dtype=x.dtype).view(1, -1, 1)
        xc = cs / cnt
        info_curve = torch.tanh(self.info_curvature(xc))
        _base = 0.1 * info_curve
    if _mgrad_on:
        _logits = self.metric_g.unsqueeze(0) + _base
        if not _MGRAD_EDGE_SAID[0]:
            _MGRAD_EDGE_SAID[0] = True
            print('[MGRAD-EDGE] active=True metric_g edge built OUTSIDE no_grad; logits_requires_grad=%s metric_g_is_leaf=%s module_file=%s' % (bool(_logits.requires_grad), self.metric_g.grad_fn is None, __file__), flush=True)
    else:
        _logits = g_detached.unsqueeze(0) + _base
    _gd = getattr(self, 'gate_grad_delta', None)
    if _gd is not None:
        _logits = _logits + _gd.view(1, 1, -1)
        if not _GATE_GRAD_SAID:
            _GATE_GRAD_SAID.append(True)
            print('[V5-GRAD] active: zero-init learnable gate residual, %d params, added outside no_grad (the gate itself remains detached)' % int(_gd.numel()), flush=True)
    expert_mod = F.softmax(_logits, dim=-1)
    return expert_mod

def isolate_dynamics(metric):
    """语言/动力隔离: 断掉 bridge(∝collapse_rate) 与 熵Lipschitz 两个后门"""
    orig = metric.geometric_step

    def step(entropy=None, collapse_rate=0.0, tf_val=0.0, psi_real=None, psi_imag=None):
        return orig(entropy=None, collapse_rate=0.0, tf_val=tf_val, psi_real=psi_real, psi_imag=psi_imag)
    metric.geometric_step = step
_SINPOS_SCALE_STATE = [None]

def _porridge_relayout(ids, SEG=256, EOT=50256, PAD=-1):
    (B, T) = ids.shape
    pos = _arange_c(T, device=ids.device, dtype=torch.long).reshape(1, T).expand(B, T)
    e = (ids == EOT).long()
    art = torch.cumsum(e, dim=1) - e
    A = int(art.max().item()) + 1 if art.numel() else 1
    length = torch.zeros(B, A, device=ids.device, dtype=torch.long)
    length.scatter_add_(1, art, torch.ones_like(art))
    first = torch.full((B, A), T, device=ids.device, dtype=torch.long)
    first.scatter_reduce_(1, art, pos, reduce='amin')
    first = torch.where(length > 0, first, torch.zeros_like(first))
    slots = (length + SEG - 1) // SEG * SEG
    start = torch.cumsum(slots, dim=1) - slots
    base = start.gather(1, art)
    off = pos - first.gather(1, art)
    newpos = base + off
    out = torch.full((B, T + 1), PAD, device=ids.device, dtype=ids.dtype)
    ok = newpos < T
    idx = torch.where(ok, newpos, torch.full_like(newpos, T))
    out.scatter_(1, idx, ids)
    return out[:, :T].contiguous()

def _sinpos_scale():
    """Resolve TABBY_SINPOS_SCALE on FIRST USE, cache it, and say what it resolved -- once."""
    v = _SINPOS_SCALE_STATE[0]
    if v is None:
        _raw = os.environ.get('TABBY_SINPOS_SCALE', '1.0')
        try:
            v = float(_raw)
        except Exception:
            v = 1.0
        _SINPOS_SCALE_STATE[0] = v
        try:
            print('[SINPOS] scale=%s  raw TABBY_SINPOS_SCALE=%r' % (v, _raw), flush=True)
        except Exception:
            pass
    return v

class BatchedStudents(nn.Module):
    """12 个独立学生，同一输入 ⇒ 一次批量 GEMM 全算完"""

    def __init__(self, dim, n_layers=12, hidden=1066, nc=16):
        super().__init__()
        (self.dim, self.n, self.h) = (int(dim), int(n_layers), int(hidden))
        self.nc_seg = int(nc)
        self.W1 = nn.Parameter(torch.empty(self.n * self.h, dim))
        self.b1 = nn.Parameter(torch.zeros(self.n * self.h))
        self.Wg = nn.Parameter(torch.empty(self.n * self.h, dim))
        self.bg = nn.Parameter(torch.zeros(self.n * self.h))
        self.W2 = nn.Parameter(torch.empty(self.n, dim, self.h))
        self.b2 = nn.Parameter(torch.zeros(self.n, dim))
        self.sb = nn.Parameter(torch.zeros(self.n, self.nc_seg + 1, self.h))
        fan = 1.0 / dim ** 0.5
        with torch.no_grad():
            self.W1.uniform_(-fan, fan)
            self.Wg.uniform_(-fan, fan)
            self.W2.uniform_(-fan, fan)
        self.out_scale = nn.Parameter(torch.tensor(float(dim) ** 0.5))
        self.skip = nn.Linear(dim, 1)
        with torch.no_grad():
            self.skip.bias.fill_(3.0)

    def forward(self, x, seg_id=None):
        _nd = x.dim() == 4
        if _nd:
            (n, B, T, D) = x.shape
        else:
            (B, T, D) = x.shape
            n = self.n
        if seg_id is None:
            ch = max(1, T // self.nc_seg)
            seg_id = (torch.arange(T, device=x.device, dtype=torch.long) // ch).clamp(max=self.nc_seg - 1)
        if _nd:
            _W1 = self.W1.reshape(n, self.h, D)
            _Wg = self.Wg.reshape(n, self.h, D)
            u1 = torch.einsum('nbtd,nhd->nbth', x, _W1) + self.b1.reshape(n, 1, 1, self.h)
            ug = torch.einsum('nbtd,nhd->nbth', x, _Wg) + self.bg.reshape(n, 1, 1, self.h)
            v = F.gelu(u1) * torch.sigmoid(ug)
            _bs = self.sb[:, seg_id, :].unsqueeze(1)
            v = v * (1.0 + _bs)
            out = torch.einsum('nbth,ndh->nbtd', v, self.W2) + self.b2.reshape(n, 1, 1, D)
            out = F.normalize(out, dim=-1) * self.out_scale
            _sk = torch.sigmoid(self.skip(x))
            out = out * _sk
            return out
        up1 = F.linear(x, self.W1, self.b1)
        upg = F.linear(x, self.Wg, self.bg)
        v = F.gelu(up1) * torch.sigmoid(upg)
        v = v.reshape(B, T, self.n, self.h)
        b = self.sb[:, seg_id, :].permute(1, 0, 2).unsqueeze(0)
        v = v * (1.0 + b)
        out = torch.einsum('btnk,ndk->btnd', v, self.W2) + self.b2.unsqueeze(0).unsqueeze(0)
        out = F.normalize(out, dim=-1) * self.out_scale
        out = out * torch.sigmoid(self.skip(x)).unsqueeze(-1)
        return out

class GlobalStudent(nn.Module):
    """全局学生：12 层深的门控 MLP，一步调用一次"""

    def __init__(self, dim, levels=12, hidden=1066, nc=16):
        super().__init__()
        self.dim = int(dim)
        self.levels = int(levels)
        self.h = int(hidden)
        self.nc_seg = int(nc)
        self.s1s = nn.ModuleList([nn.Linear(dim, self.h) for _ in range(self.levels)])
        self.sgs = nn.ModuleList([nn.Linear(dim, self.h) for _ in range(self.levels)])
        self.s2s = nn.ModuleList([nn.Linear(self.h, dim) for _ in range(self.levels)])
        self.sbs = nn.ParameterList([nn.Parameter(torch.zeros(self.nc_seg + 1, self.h)) for _ in range(self.levels)])
        self.out_scale = nn.Parameter(torch.tensor(float(dim) ** 0.5))
        self.skip = nn.Linear(dim, 1)
        with torch.no_grad():
            self.skip.bias.fill_(3.0)

    def forward(self, x, seg_id=None):
        (B, T, D) = x.shape
        if seg_id is None:
            ch = max(1, T // self.nc_seg)
            seg_id = (torch.arange(T, device=x.device, dtype=torch.long) // ch).clamp(max=self.nc_seg - 1)
        h = x
        _fuse = _es_get('TABBY_GSTU_FUSE', '1') == '1'
        for _i in range(self.levels):
            b = self.sbs[_i][seg_id].unsqueeze(0).to(h.dtype)
            _dn = D ** 0.5
            if _fuse:
                _W = torch.cat([self.s1s[_i].weight, self.sgs[_i].weight], dim=0)
                _b2 = torch.cat([self.s1s[_i].bias, self.sgs[_i].bias], dim=0)
                _up = F.linear(h, _W, _b2)
                _hh = self.h
                _o1 = _up[..., :_hh]
                _og = _up[..., _hh:]
                h = self.s2s[_i](F.gelu(_o1) * torch.sigmoid(_og) * (1.0 + b))
            else:
                h = self.s2s[_i](F.gelu(self.s1s[_i](h)) * torch.sigmoid(self.sgs[_i](h)) * (1.0 + b))
            if _i == self.levels - 1:
                h = F.normalize(h, dim=-1) * _dn
        m = h * self.out_scale
        m = m * torch.sigmoid(self.skip(x))
        return m
_SINPOS_STATE = [None]
_SINPOS_CACHE = {}
_BBC_FFN_STATE = [None]
_BBC_FFN_PRINTED = [False]
_MGRAD_EDGE_SAID = [False]

def _bbc_ffn_on():
    v = _BBC_FFN_STATE[0]
    if v is None:
        _raw = os.environ.get('TABBY_BBC_FFN', '0')
        v = str(_raw).strip() == '1'
        _BBC_FFN_STATE[0] = v
        try:
            print('[BBC] active=%s  raw TABBY_BBC_FFN=%r  mode=ffn_only  module=%s' % (v, _raw, __file__), flush=True)
        except Exception:
            pass
    return v
_BBC_ATTN_STATE = [None]
_BBC_ATTN_PRINTED = [False]

def _linattn_causal():
    """Is S4's CAUSAL branch of LinearAttention active?  tabby8_iso_train.py:231 reads
    TABBY_LINATTN_CAUSAL; wiring backbone_attn with that OFF would wire the NON-causal branch
    (PAST leak 4.413450e-01) and breach the causality gate, so this MUST be consulted."""
    try:
        return float(os.environ.get('TABBY_LINATTN_CAUSAL', '0')) > 0.0
    except Exception:
        return False

def _bbc_attn_mode():
    return 'cumsum_prefix' if _linattn_causal() else 'NONCAUSAL_NOT_WIRED'

def _bbc_attn_on():
    """TABBY_BBC_ATTN, resolved on first use and reported once, in BOTH states (True / False / no line at
    all => code never executed are three distinguishable readings).

    REFUSES TO WIRE UNLESS THE CAUSAL BRANCH IS ON: the whole point of L1b is a causal backbone_attn, and
    the module's default form leaks the future by 4.413450e-01.  Wiring it anyway would silently put a
    non-causal operator into the graph, which is a correctness failure, not a tuning choice.
    """
    v = _BBC_ATTN_STATE[0]
    if v is None:
        _raw = os.environ.get('TABBY_BBC_ATTN', '0')
        want = str(_raw).strip() == '1'
        v = bool(want and _linattn_causal())
        _BBC_ATTN_STATE[0] = v
        try:
            if want and (not v):
                print('[BBC-ATTN] active=False raw=%r mode=NONCAUSAL_NOT_WIRED reason=TABBY_LINATTN_CAUSAL is off: wiring would install the non-causal branch (PAST leak 4.41e-01). Set TABBY_LINATTN_CAUSAL=1 too. module_file=%s' % (_raw, __file__), flush=True)
            else:
                print('[BBC-ATTN] active=%s raw=%r mode=%s module_file=%s' % (v, _raw, _bbc_attn_mode(), __file__), flush=True)
        except Exception:
            pass
    return v

def _sinpos_on():
    """Resolve TABBY_SINPOS on FIRST USE, cache it, and say what it resolved -- once."""
    v = _SINPOS_STATE[0]
    if v is None:
        _raw = os.environ.get('TABBY_SINPOS', '0')
        v = str(_raw).strip() == '1'
        _SINPOS_STATE[0] = v
        try:
            print('[SINPOS] active=%s  raw TABBY_SINPOS=%r' % (v, _raw), flush=True)
        except Exception:
            pass
    return v

def _sinpos(T, d, device, dtype, base=10000.0):
    """(T, d) fixed sinusoidal code.  Pure + cached per (T,d,device,dtype); registers nothing."""
    key = (int(T), int(d), str(device), str(dtype))
    pe = _SINPOS_CACHE.get(key)
    if pe is None:
        _pos = _arange_c(int(T), device=device, dtype=torch.float32)
        _i = _arange_c(0, int(d), 2, device=device, dtype=torch.float32)
        _div = torch.exp(_i * (-9.210340371976184 / float(d)))
        _pe = torch.zeros(int(T), int(d), device=device, dtype=torch.float32)
        _pe[:, 0::2] = torch.sin(_pos[:, None] * _div[None, :])
        _pe[:, 1::2] = torch.cos(_pos[:, None] * _div[None, :])
        pe = _pe.to(dtype)
        _SINPOS_CACHE[key] = pe
    return pe

def make_tabby8(Base, pool_kind='iso', ring=2, gram=True, layers=8, dyn_iso=True, tree_full=False, phase_on=False, pos_on=False, skip_gate=False, delta_on=None):
    """组装 8 层 Tabby(共享 Base 的 embed/router/metric/head)·返回模型类"""

    class Tabby8(Base):

        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            (self.pool_kind, self.gram_on) = (pool_kind, gram)
            _dim = int(getattr(self.embed, 'embedding_dim', DIM))
            _heads = kw.get('num_heads', None)
            if _heads is None:
                for _m in (self.router, self.metric):
                    for _attr in ('num_heads', 'heads', 'H'):
                        _v = getattr(_m, _attr, None)
                        if isinstance(_v, int) and _v > 0:
                            _heads = _v
                            break
                    if _heads is not None:
                        break
            if _heads is None:
                _heads = _dim // 64 if _dim % 64 == 0 else 8
                print('[T0] ⚠️ num_heads 未取到, 兜底为 ' + str(_heads) + ' (dim=' + str(_dim) + ')')
            _ffn = float(os.environ.get('TABBY_FFN_RATIO', '0.5'))
            _nexp = int(os.environ.get('TABBY_N_EXPERTS', '0')) or None
            (self.t0_dim, self.t0_heads, self.t0_ffn, self.t0_nexp) = (_dim, int(_heads), _ffn, _nexp)
            _hd = _dim // int(_heads)
            if (_dim, int(_heads)) != (DIM, 8):
                print('[T0] 实例几何: dim=' + str(_dim) + ' heads=' + str(int(_heads)) + ' HD=' + str(_hd) + ' ffn_ratio=' + str(_ffn) + ' n_experts=' + str(_nexp or N_EXPERTS))
            assert _dim % int(_heads) == 0, '[T0] dim 必须能被 heads 整除'
            self.blocks = nn.ModuleList([TabbyBlock(_dim, self.router, self.metric, pool_kind, ring=ring, tree_full=tree_full, phase_on=phase_on, pos_on=pos_on, skip_gate=skip_gate, heads=_heads, ffn_ratio=_ffn, n_experts=_nexp) for _ in range(layers)])
            for (_li, _b) in enumerate(self.blocks):
                _b._layer_idx = _li
            self._gstu_on = _es_get('TABBY_MEM_GLOBAL', '0') == '1'
            self._xs_on = _es_get('TABBY_MEM_XSTEP', '0') == '1'
            if self._xs_on:
                _xs_gl = int(_es_get('TABBY_MEM_GLEVELS', '12'))
                _xs_h = int(_es_get('TABBY_STU_H', '1066'))
                _xs_nc = int(_es_get('TABBY_MEM_NC', '16'))
                self.xstu = BatchedStudents(_dim, n_layers=_xs_gl, hidden=_xs_h, nc=_xs_nc)
                _xn = sum((p.numel() for p in self.xstu.parameters()))
                print('[XSTEP] 跨步批量学生已建 n=%d h=%d 参数=%d (%.2fM)' % (_xs_gl, _xs_h, _xn, _xn / 1000000.0), flush=True)
            else:
                self.xstu = None
            if self._gstu_on:
                _gl = int(_es_get('TABBY_MEM_GLEVELS', '12'))
                _gh = int(_es_get('TABBY_STU_H', '1066'))
                _gnc = int(_es_get('TABBY_MEM_NC', '16'))
                self.gstu = GlobalStudent(_dim, levels=_gl, hidden=_gh, nc=_gnc)
                _gn = sum((p.numel() for p in self.gstu.parameters()))
                print('[GSTU] 全局学生已建 levels=%d h=%d 参数=%d (%.2fM)' % (_gl, _gh, _gn, _gn / 1000000.0), flush=True)
            else:
                self.gstu = None
            if gram:
                self.gram = GramTable(dim=_dim)
            _dlt = delta_on if delta_on is not None else os.environ.get('TABBY_DELTA', '0') == '1'
            self.delta_on = bool(_dlt) and DeltaMemory is not None
            if self.delta_on:
                _vec = os.environ.get('TABBY_DELTA_VEC', '0') == '1' and DeltaMemoryFast is not None
                _dc = int(os.environ.get('TABBY_DELTA_CHUNK', '64'))
                _nm = os.environ.get('TABBY_DELTA_NORM', '0') == '1'
                self.delta = DeltaMemoryFast(_dim, heads=_heads, chunk=_dc, in_norm=_nm) if _vec else DeltaMemory(_dim, heads=_heads)
                self.delta_vec = bool(_vec)
                _gb = float(os.environ.get('TABBY_DELTA_GATE', '-4.0'))
                with torch.no_grad():
                    self.delta.gate.bias.fill_(_gb)
            self.mtp_k = int(os.environ.get('TABBY_MTP', '0'))
            if self.mtp_k > 1:
                self.mtp_proj = nn.ModuleList([nn.Linear(_dim, _dim) for _ in range(self.mtp_k - 1)])
                with torch.no_grad():
                    for _p in self.mtp_proj:
                        _p.weight.zero_()
                        _p.bias.zero_()
                self.mtp_norm = nn.LayerNorm(_dim)
            self.metric.forward = types.MethodType(causal_metric_forward, self.metric)
            if _es_get('TABBY_GATE_GRAD', '0') == '1':
                self.metric.gate_grad_delta = nn.Parameter(torch.zeros(N_EXPERTS))
            if dyn_iso:
                isolate_dynamics(self.metric)
            del self.experts

        def forward(self, input_ids, tau=1.0, sigma_val=0.0, quantum_sigma=0.0):
            if _es_get('TABBY_LIB', '0') == '1' and _es_get('TABBY_LIB_INDEP', '1') == '1':
                try:
                    _w0_prev = getattr(self, '_lib_win0', None)
                    _T0 = int(input_ids.shape[1])
                    if _w0_prev is None:
                        _w0_now = 0
                    else:
                        _w0_now = int(_w0_prev) + _T0
                    self._lib_win0 = _w0_now
                    globals()['_LIB_WIN0'] = _w0_now
                    try:
                        globals()['_WR_STEP'] = int(globals().get('_WR_STEP', 0)) + 1
                        try:
                            import tabby_library_full as _tlf
                            _tlf._P3R_G['_WR_STEP'] = int(globals()['_WR_STEP'])
                        except Exception:
                            pass
                    except Exception:
                        pass
                    try:
                        globals().setdefault('_LIBDBG_N', [0])
                        _LIBDBG_N[0] += 1
                        if _LIBDBG_N[0] <= 3 or _LIBDBG_N[0] % 100 == 0:
                            print('[LIBDBG] win0=%s tok_ids=%s T=%d' % (_w0_now, globals().get('_LIB_TOK_IDS') is not None, _T0), flush=True)
                    except Exception:
                        pass
                except Exception as _we0:
                    if not globals().get('_LIB_W0_ERR'):
                        globals()['_LIB_W0_ERR'] = True
                        print('[LIB-W0] err %r' % (_we0,), flush=True)
            _ids_lib = input_ids
            if _es_get('TABBY_LIB_PADFILL', '0') == '1':
                try:
                    _T_ = input_ids.shape[1]
                    _NA_ = int(_es_get('TABBY_LIB_ATTN512', '512'))
                    if _T_ > _NA_:
                        _ids_lib = torch.cat([_porridge_relayout(input_ids[:, :_T_ - _NA_]), input_ids[:, _T_ - _NA_:]], dim=1)
                    else:
                        _ids_lib = input_ids
                    if _es_get('TABBY_LIB_MECH_EVERY', '0') == '1':
                        print('[PADFILL] padfill_src=relayout | EOT 后紧跟 pad 自证=%d/%d' % (int((_ids_lib[:, :-1] == 50256).__and__(_ids_lib[:, 1:] == -1).sum()), int((input_ids[:, :-1] == 50256).sum())), flush=True)
                except Exception as _e:
                    print('[PADFILL] 重排失败，退回原样：%r' % (_e,), flush=True)
                    _ids_lib = input_ids
            if os.environ.get('TABBY_NO_CURIDS', '0') != '1':
                self._cur_ids = _ids_lib
            else:
                self._cur_ids = None
            for _blk in self.blocks:
                _blk._cur_ids = _ids_lib
            if _es_get('TABBY_LIB_CURDOC', '0') == '1':
                _eot = input_ids == 50256
                _last = input_ids.shape[1] - 1 - _eot.flip(-1).long().argmax(dim=-1)
                self._cur_doc = torch.where(_eot.any(dim=-1), _last + 1, torch.zeros_like(_last)).to(torch.long)
            else:
                self._cur_doc = None
            for _blk in self.blocks:
                _cd_now = getattr(self, '_cur_doc', None)
                if _es_get('TABBY_CURDOCINT', '1') == '1' and torch.is_tensor(_cd_now):
                    try:
                        _cd_now = int(_cd_now.reshape(-1)[0].item())
                    except Exception:
                        pass
                self._cur_doc = _cd_now
                _blk._cur_doc = _cd_now
            x = self.embed(input_ids)
            if getattr(self, '_gstu_on', False) and self.gstu is not None and torch.is_grad_enabled():
                _gc = globals().setdefault('_GC', [0])
                try:
                    _gmem_now = self.gstu(x)
                    globals()['_GLOBAL_MEM'] = [_gmem_now]
                    _gc[0] += 1
                    if _gc[0] % 200 == 0:
                        print('[GSTU-B] step=%d mem_norm=%.3f' % (_gc[0], float(_gmem_now.norm(dim=-1).mean())), flush=True)
                except Exception as _ge2:
                    if not globals().get('_GSTU_ERR2'):
                        globals()['_GSTU_ERR2'] = True
                        print('[GSTU-B] err %r' % (_ge2,), flush=True)
            if _es_get('TABBY_SIX4', '1') == '1':
                try:
                    _i4 = input_ids[0].to(torch.long)
                    _T4 = int(_i4.numel())
                    if _es_get('TABBY_SIX4_VEC', '1') == '1':
                        _ar4 = torch.arange(_T4, device=_i4.device, dtype=torch.long)
                        (_srt4, _) = torch.sort(_i4.to(torch.long) * _T4 + _ar4)
                        _tok4 = _srt4 // _T4
                        _pos4 = _srt4 - _tok4 * _T4
                        _prev4 = torch.full_like(_pos4, -1)
                        if _T4 > 1:
                            _same4 = _tok4[1:] == _tok4[:-1]
                            _prev4[1:] = torch.where(_same4, _pos4[:-1], torch.full_like(_pos4[:-1], -1))
                        _pv4 = torch.empty_like(_pos4)
                        _pv4[_pos4] = _prev4
                    else:
                        _seen4 = {}
                        _pv4 = torch.full((_T4,), -1, dtype=torch.long, device=_i4.device)
                        _lst4 = _i4.tolist()
                        for _t4 in range(_T4):
                            _c4 = _lst4[_t4]
                            if _c4 in _seen4:
                                _pv4[_t4] = _seen4[_c4]
                            _seen4[_c4] = _t4
                    _SIX4_NOTE[0] = _pv4
                except Exception:
                    _SIX4_NOTE[0] = None
            try:
                if _es_get('TABBY_POOL_KV', '1') == '1':
                    import local_softmax as _LS8
                    _lid8 = _LS8._LIB_IDS_G[0]
                    if _lid8 is not None and int(_lid8.numel()) > 0:
                        _LS8._LIB_EMB_G[0] = self.embed(_lid8.reshape(1, -1).to(input_ids.device)).detach()
            except Exception as _e8:
                if not globals().get('_EMBG_ERR'):
                    globals()['_EMBG_ERR'] = True
                    print('[EMB-G] err %r' % (_e8,), flush=True)
            if _es_get('TABBY_WPE', '0') == '1':
                try:
                    _wpe_d = int(x.shape[-1])
                    _wpe_T = int(input_ids.shape[1])
                    if getattr(self, '_wpe_emb', None) is None or int(self._wpe_emb.num_embeddings) < _wpe_T:
                        _mT = max(_wpe_T, int(_es_get('TABBY_WPE_MAXT', '8192')))
                        _wstd = float(_es_get('TABBY_WPE_STD', '0.02'))
                        self._wpe_emb = torch.nn.Embedding(_mT, _wpe_d).to(x.device)
                        torch.nn.init.normal_(self._wpe_emb.weight, mean=0.0, std=_wstd)
                        print('[WPE] 可学位置编码已建: T=%d d=%d std=%.3f' % (_mT, _wpe_d, _wstd), flush=True)
                    _wpos = _arange_c(0, _wpe_T, device=x.device)
                    x = x + self._wpe_emb(_wpos)[None].to(x.dtype)
                except Exception as _wpee:
                    print('[WPE] err %r' % (_wpee,), flush=True)
            if _es_get('TABBY_WIN_ROPE', '0') == '1':
                try:
                    _pe10 = _sinpos(input_ids.shape[1], x.shape[-1], x.device, x.dtype)
                    _seg10 = _es_get('TABBY_WIN_ROPE_SEG', '')
                    if _seg10:
                        _tok10 = input_ids.reshape(-1)
                        _sm10 = torch.ones_like(_tok10, dtype=x.dtype)
                        for _sv in _seg10.split(','):
                            try:
                                _sm10 = torch.where(_tok10 == int(_sv), torch.zeros_like(_sm10), _sm10)
                            except Exception:
                                pass
                        _m10 = _sm10.reshape(1, -1, 1)
                    else:
                        _m10 = 1.0
                    x = x + _m10 * _sinpos_scale() * _pe10[None].to(x.dtype)
                    if not globals().get('_WRF_SAID'):
                        globals()['_WRF_SAID'] = True
                        print('[WIN-ROPE] 小窗位置码 lw=%s seg=%r' % (_es_get('TABBY_WIN_ROPE_LW', '512'), _seg10), flush=True)
                except Exception as _wre:
                    print('[WIN-ROPE] err %r' % (_wre,), flush=True)
            elif _sinpos_on():
                if _es_get('TABBY_WIN_ROPE', '0') == '1':
                    try:
                        _wr_lw = int(_es_get('TABBY_WIN_ROPE_LW', '512'))
                        _pe10 = _sinpos(input_ids.shape[1], x.shape[-1], x.device, x.dtype)
                        _seg10 = _es_get('TABBY_WIN_ROPE_SEG', '')
                        if _seg10:
                            _tok10 = input_ids.reshape(-1)
                            _sm10 = torch.ones_like(_tok10, dtype=x.dtype)
                            for _sv in _seg10.split(','):
                                try:
                                    _sm10 = torch.where(_tok10 == int(_sv), torch.zeros_like(_sm10), _sm10)
                                except Exception:
                                    pass
                            _m10 = _sm10.reshape(1, -1, 1)
                        else:
                            _m10 = 1.0
                        x = x + _m10 * _sinpos_scale() * _pe10[None].to(x.dtype)
                        if not globals().get('_WR10_SAID'):
                            globals()['_WR10_SAID'] = True
                            print('[WIN-ROPE] 小窗位置码 lw=%d seg=%r' % (_wr_lw, _seg10), flush=True)
                    except Exception as _wre:
                        print('[WIN-ROPE] err %r' % (_wre,), flush=True)
                        x = x + _sinpos_scale() * _sinpos(input_ids.shape[1], x.shape[-1], x.device, x.dtype)[None].to(x.dtype)
                elif _sinpos_on():
                    x = x + _sinpos_scale() * _sinpos(input_ids.shape[1], x.shape[-1], x.device, x.dtype)[None].to(x.dtype)
            total_sigma = sigma_val + quantum_sigma
            weights = cm = pr = pi = None
            _blk_ck = _es_get('TABBY_BLOCK_CKPT', '0') == '1'
            if _blk_ck:
                _BLOCK_CKPT_ON[0] = True
            _nck = int(os.environ.get('TABBY_CKPT_LAYERS', '12'))
            _xs_list = []
            if getattr(self, '_xs_on', False) and self.xstu is not None:
                _xprev = globals().get('_XS_PREV', None)
                if _xprev is not None and torch.is_grad_enabled():
                    _xc = globals().setdefault('_XC', [0])
                    try:
                        _xst = torch.stack(_xprev, dim=0)
                        _xmem = self.xstu(_xst)
                        globals()['_XSTEP_MEM'] = _xmem
                        _xc[0] += 1
                        if _xc[0] % 200 == 0:
                            print('[XS2] step=%d mem_norm=%.3f' % (_xc[0], float(_xmem.norm(dim=-1).mean())), flush=True)
                    except Exception as _xe2:
                        if not globals().get('_XS_ERR2'):
                            globals()['_XS_ERR2'] = True
                            print('[XS2] err %r' % (_xe2,), flush=True)
            for (_bi_, blk) in enumerate(self.blocks):
                if _blk_ck and _bi_ < _nck and torch.is_grad_enabled():
                    _tst = total_sigma if torch.is_tensor(total_sigma) else torch.tensor(float(total_sigma))
                    _ttt = tau if torch.is_tensor(tau) else torch.tensor(float(tau))
                    _bck = _ckpt.checkpoint(lambda _x, _t, _ts: blk(_x, _t, _ts), x, _ttt, _tst, use_reentrant=False, determinism_check='none', debug=False)
                    (x, weights, cm, pr, pi) = _bck
                else:
                    (x, weights, cm, pr, pi) = blk(x, tau, total_sigma)
                if getattr(self, '_xs_on', False):
                    _xs_list.append(x.detach())
            if False:
                _gc = globals().setdefault('_GC', [0])
                try:
                    _gmem_new = x
                    globals()['_GLOBAL_MEM'] = [_gmem_new]
                    _gc[0] += 1
                    if _gc[0] % 200 == 0:
                        print('[GSTU] step=%d mem_norm=%.3f' % (_GC[0], float(_gmem_new.norm(dim=-1).mean())), flush=True)
                except Exception as _ge:
                    if not globals().get('_GSTU_ERR'):
                        globals()['_GSTU_ERR'] = True
                        print('[GSTU] err %r' % (_ge,), flush=True)
            if getattr(self, '_xs_on', False) and _xs_list:
                globals()['_XS_PREV'] = [_t.detach() for _t in _xs_list]
                if len(_xs_list) != len(self.blocks) and (not globals().get('_XS_LEN_W')):
                    globals()['_XS_LEN_W'] = True
                    print('[XS2] 隐态数=%d 层数=%d' % (len(_xs_list), len(self.blocks)), flush=True)
            if getattr(self, 'delta_on', False):
                _d = self.delta(x)
                if _es_get('TABBY_DELTA_OFF', '0') == '1':
                    _d = torch.zeros_like(_d)
                x = x + _d
            if _bbc_ffn_on():
                if not _BBC_FFN_PRINTED[0]:
                    _BBC_FFN_PRINTED[0] = True
                    try:
                        _na = sum((p.numel() for p in self.backbone_attn.parameters()))
                        _nf = sum((p.numel() for p in self.backbone_ffn.parameters()))
                        print('[BBC] active=True raw=%r mode=ffn_only n_attn=%d n_ffn=%d module=%s' % (_es_get('TABBY_BBC_FFN'), _na, _nf, __file__), flush=True)
                    except Exception:
                        pass
                if _bbc_attn_on():
                    if not _BBC_ATTN_PRINTED[0]:
                        _BBC_ATTN_PRINTED[0] = True
                        try:
                            _na2 = sum((p.numel() for p in self.backbone_attn.parameters()))
                            print('[BBC-ATTN] active=True raw=%r mode=%s n_attn=%d module_file=%s' % (os.environ.get('TABBY_BBC_ATTN'), _bbc_attn_mode(), _na2, __file__), flush=True)
                        except Exception:
                            pass
                    x = x + self.backbone_attn(self.backbone_norm(x))
            x = self.output_norm(x)
            _fuse_on = os.environ.get('TABBY_FUSECE', '1') == '1'
            _fuse_lab = None
            if _fuse_on:
                try:
                    import cascade_memory_fast as _cmf9
                    _fuse_lab = getattr(_cmf9, '_FUSE_LAB', None)
                except Exception:
                    _fuse_lab = None
            if _es_get('TABBY_CHUNKCE', '0') == '1' and torch.is_grad_enabled():
                try:
                    import cascade_memory_fast as _cmfRH0
                    _rlab = getattr(_cmfRH0, '_FUSE_LAB', None)
                    if _rlab is None:
                        raise RuntimeError('_FUSE_LAB is None')
                    _rcx = x.reshape(-1, x.shape[-1])
                    _rcy = _rlab.reshape(-1).to(_rcx.device)
                    _rck = int(_es_get('TABBY_CHUNKCE_K', '1024'))
                    import cascade_memory_fast as _cmfRH
                    _cmfRH._FUSE_LOSS = _ChunkCE.apply(_rcx, self.lm_head.weight, _rcy, _rck)
                    _RCn = globals().setdefault('_RC_CNT', [0])
                    _RCn[0] += 1
                    if _RCn[0] <= 6:
                        with torch.no_grad():
                            _rce = float(torch.nn.functional.cross_entropy((_rcx @ self.lm_head.weight.t()).float(), _rcy, ignore_index=-100))
                        print('[CHUNKCE] #%d N=%d 分块=%.6f 标准=%.6f Δ=%.3e' % (_RCn[0], int(_rcx.shape[0]), float(_cmfRH._FUSE_LOSS.detach()), _rce, abs(float(_cmfRH._FUSE_LOSS.detach()) - _rce)), flush=True)
                except Exception as _rhe:
                    if not globals().get('_RH_SAID'):
                        globals()['_RH_SAID'] = True
                        print('[CHUNKCE] err %r' % (_rhe,), flush=True)
            if _fuse_on and _fuse_lab is not None and torch.is_grad_enabled():
                try:
                    _fx = x.reshape(-1, x.shape[-1])
                    _fl = _fuse_lab.reshape(-1)
                    _fn = _fx.shape[0]
                    _fk = int(os.environ.get('TABBY_FUSECE_K', '256'))
                    _fc = (_fn + _fk - 1) // _fk
                    _ftot = torch.zeros((), device=_fx.device, dtype=torch.float32)
                    for _fa in range(0, _fn, _fc):
                        _fb = min(_fa + _fc, _fn)
                        _flg = self.lm_head(_fx[_fa:_fb])
                        _ftot = _ftot + F.cross_entropy(_flg, _fl[_fa:_fb], reduction='sum')
                        del _flg
                    import cascade_memory_fast as _cmf9b
                    _cmf9b._FUSE_LOSS = _ftot / _fn
                    globals()['_FUSE_USED'] = True
                except Exception as _fe:
                    print('[FUSECE] err %r' % (_fe,), flush=True)
                    globals()['_FUSE_USED'] = False
                logits = self.lm_head(x)
            elif os.environ.get('TABBY_HEADCK', '1') == '1' and torch.is_grad_enabled():
                logits = _ckpt.checkpoint(self.lm_head, x, use_reentrant=False, determinism_check='none')
            else:
                logits = self.lm_head(x)
            if self.gram_on:
                _gm = os.environ.get('TABBY_GRAM_MULTI', '0') == '1'
                _c = getattr(self, '_cand', None) if getattr(self, '_graph_mode', False) else None
                _cm = getattr(self, '_cand_multi', None) if getattr(self, '_graph_mode', False) else None
                if _gm:
                    if _cm is None:
                        _cm = self.gram.lookup_multi(input_ids)
                    logits = self.gram.apply_multi(logits, _cm[0], _cm[1], x)
                else:
                    if _c is None:
                        _c = self.gram.lookup(input_ids)
                    logits = self.gram.apply(logits, _c, x)
            if getattr(self, 'mtp_k', 0) > 1:
                _h = x
                _mtp = []
                for _p in self.mtp_proj:
                    _h = _h + _p(self.mtp_norm(_h))
                    _mtp.append(self.lm_head(_h))
                return (logits, weights, cm, pr, pi, _mtp)
            return (logits, weights, cm, pr, pi)
    return Tabby8
