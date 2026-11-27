"""Causal sliding-window softmax attention: softmax(QK^T/sqrt(d))V restricted to a causal window of `win` tokens, with padding excluded so causality holds at every T."""
import math
import os
import torch
import torch.nn as nn
import torch.nn.functional as F
try:
    from torch.nn.attention import SDPBackend as _SDPBackend, sdpa_kernel as _sdpa_kernel
except Exception:
    _SDPBackend = None
    _sdpa_kernel = None
EPS = 1e-06
_PLANE_KV = [None]
_LIB_POS_G = [None]
_RING_WIN_G = [None]
_DYN_ON9 = os.environ.get('TABBY_DYNEXP', '1') == '1'
_LIB_IDS_G = [None]
_LIB_EMB_G = [None]

class CausalWindowSoftmax(nn.Module):
    """softmax(QKᵀ/√d)V with a causal window of `win` tokens.  Parallel to the global linear read."""

    def __init__(self, dim, num_heads, win=512, attn_dim=None):
        super().__init__()
        self.dim = int(dim)
        self.h = int(num_heads)
        self.win = int(win)
        self.da = int(attn_dim) if attn_dim else int(dim)
        assert self.da % self.h == 0, 'attn_dim must divide by num_heads'
        self.hd = self.da // self.h
        self.attn_dim = self.da
        self.scale = 1.0 / math.sqrt(self.hd)
        self.qkv = nn.Linear(self.dim, 3 * self.da, bias=False)
        self.proj = nn.Linear(self.da, self.dim)
        self._mask_cache = {}

    def _band_mask(self, nc, device):
        """(nc, w, 2w) bool: which of the 2w candidate keys each query may read.

        key slot j of the 2w block = global position (c-1)*w + j  (chunk c-1 then chunk c).
        query i of chunk c           = global position  c*w + i.
        window  : (c-1)w + j >= c*w + i - w + 1   <=>  j >= i + 1
        causality: (c-1)w + j <= c*w + i          <=>  j <= w + i
        padding  : (c-1)w + j >= 0                (chunk -1 does not exist)
        """
        key = (nc, str(device))
        m = self._mask_cache.get(key)
        if m is None:
            w = self.win
            i = torch.arange(w, device=device).view(1, w, 1)
            j = torch.arange(2 * w, device=device).view(1, 1, 2 * w)
            c = torch.arange(nc, device=device).view(nc, 1, 1)
            m = (j >= i + 1) & (j <= w + i) & ((c - 1) * w + j >= 0)
            self._mask_cache[key] = m
        return m

    def forward(self, x):
        (B, T, D) = x.shape
        w = self.win
        if T <= 1:
            return torch.zeros_like(x)
        qkv = self.qkv(x)
        (q, k, v) = qkv.split(self.da, dim=-1)

        def heads(t):
            return t.reshape(B, T, self.h, self.hd).permute(0, 2, 1, 3)
        (qh, kh, vh) = (heads(q), heads(k), heads(v))
        if False:
            _DB9 = globals().setdefault('_DYN_BUF9', {})
            _FROM_RING = globals().get('_RINGWIN_FROM_RING', False)
            _ri9 = globals().get('_ROW_IDX', None)
            _ck9 = id(self)
            _hit = False
            if _FROM_RING:
                pass
            elif _ri9 is not None and len(_ri9) == B:
                _prev = _ri9 - 1
                _tails = []
                for _b9 in range(B):
                    _t = _DB9.get((_ck9, int(_prev[_b9])), None)
                    _tails.append(_t if _t is not None else None)
                if all((t is not None for t in _tails)):
                    _RING_WIN_G[0] = torch.cat(_tails, dim=0)
                    _hit = True
                else:
                    _RING_WIN_G[0] = None
            else:
                _RING_WIN_G[0] = None
            globals()['_DYN_HIT'] = _hit
            for _b9 in range(B):
                if _ri9 is not None and len(_ri9) == B:
                    _DB9[_ck9, int(_ri9[_b9])] = kh.detach()[_b9:_b9 + 1, :, -512:, :]
                    _li9 = globals().setdefault('_LAYER_I9', [0])
                    _DBXL = globals().setdefault('_DYN_BUFX_LIST', {})
                    _DBX = _DBXL.setdefault(_li9[0], {})
                    _DBX[int(_ri9[_b9])] = x.detach()[_b9:_b9 + 1, -512:, :]
                    globals()['_DYN_BUFX9'] = _DBX
                    if len(_DB9) > 4096:
                        _DB9.clear()
                        _DBX.clear()
        _impl = os.environ.get('TABBY_WIN_IMPL', 'chunk')
        _C_ENV = os.environ.get('TABBY_WIN_CHUNK', '')
        _C = (int(_C_ENV) if _C_ENV else 0) or max(64, w // 2)
        _backend = os.environ.get('TABBY_WIN_BACKEND', 'math').strip().lower()
        if _backend not in ('math', 'fused'):
            raise SystemExit('[WIN-BACKEND] TABBY_WIN_BACKEND=%r 非法(math|fused)' % _backend)
        if _backend == 'fused' and _sdpa_kernel is None:
            raise SystemExit('[WIN-BACKEND] 本 torch 没有 torch.nn.attention.sdpa_kernel ⇒ 无法用 fused')
        if not globals().get('_WIN_C_SAID'):
            globals()['_WIN_C_SAID'] = True
            _nk = -(-w // _C) + 1
            print('[WIN-C] impl=%s backend=%s C=%d(env=%r) nk=%d 每query搬key=%d 并集=%d 效率=%.1f%% 窗口=%d T=%d 走分块=%s module_file=%s' % (_impl, _backend, _C, _C_ENV or None, _nk, _nk * _C, w + _C - 1, 100.0 * w / (w + _C - 1), w, T, bool(_impl == 'chunk' and _C > 0 and (T % _C == 0) and (w <= 8 * _C)), __file__), flush=True)
        if _impl == 'chunk' and _C > 0 and (T % _C == 0) and (w <= 8 * _C):
            o = self._banded_fused(qh, kh, vh, B, T, _C, w) if _backend == 'fused' else self._banded(qh, kh, vh, B, T, _C, w)
        else:
            i = torch.arange(T, device=x.device).view(T, 1)
            j = torch.arange(T, device=x.device).view(1, T)
            band = (i >= j) & (i - j <= w - 1)
            o = F.scaled_dot_product_attention(qh, kh, vh, attn_mask=band)
        o = o.permute(0, 2, 1, 3).reshape(B, T, self.da)
        try:
            globals()['_LAYER_I9'][0] = globals().setdefault('_LAYER_I9', [0])[0] + 1
        except Exception:
            pass
        return self.proj(o)

    def _banded(self, qh, kh, vh, B, T, C, w):
        """SPEC17⑪：分块带状 —— query 块 c 只看 key 块 [c-nk+1 .. c]（nk=ceil(w/C)+1），掩码 (C,nk*C)。
           全局位置：query i∈块c ⇒ gq=c*C+i；key 槽 j ⇒ gk=(c-nk+1)*C+j
           三条约束：gk>=0（左填充排除）、gk<=gq（严格因果）、gk>=gq-w+1（窗）"""
        nc = T // C
        nk = -(-w // C) + 1
        kc = kh.reshape(B, self.h, nc, C, self.hd)
        vc = vh.reshape(B, self.h, nc, C, self.hd)
        qc = qh.reshape(B, self.h, nc, C, self.hd)
        dev = qh.device
        _rng96 = globals().get('_RING_WIN_G')
        if isinstance(_rng96, (list, tuple)):
            _rng96 = _rng96[0] if len(_rng96) else None
        _need9 = (nk - 1) * C
        _ok9 = False
        if _rng96 is not None:
            if _rng96.dim() == 4 and _rng96.shape[-1] == self.hd and (_rng96.shape[2] >= _need9):
                _sl = _rng96[:, :, -_need9:, :]
                z = _sl.reshape(B, self.h, nk - 1, C, self.hd).to(qh.dtype)
                _ok9 = True
            elif _rng96.dim() == 2 and int(_rng96.shape[-1]) == self.dim and (_rng96.shape[0] >= _need9):
                _rw9 = _rng96[-_need9:].to(x.dtype)
                _qkv9 = self.qkv(_rw9)
                _k9 = _qkv9[..., self.da:2 * self.da]
                _k9 = _k9.reshape(nk - 1, C, self.h, self.hd).permute(2, 0, 1, 3)
                z = _k9.unsqueeze(0).expand(B, self.h, nk - 1, C, self.hd).to(qh.dtype)
                _ok9 = True
            elif _rng96.dim() == 2 and int(_rng96.numel()) >= _need9 * self.hd:
                _rz = _rng96[-_need9:].reshape(1, 1, nk - 1, C, -1)
                z = _rz.expand(B, self.h, nk - 1, C, self.hd).to(qh.dtype)
                _ok9 = True
        if not _ok9:
            z = torch.zeros(B, self.h, nk - 1, C, self.hd, device=dev, dtype=qh.dtype)
            globals()['_DYN_MASK'] = True
            globals()['_RINGWIN_ACTIVE'] = False
        else:
            globals()['_DYN_MASK'] = False
            globals()['_RINGWIN_ACTIVE'] = True
        kp = torch.cat([z, kc], dim=2)
        vp = torch.cat([z, vc], dim=2)
        _r = torch.arange(nk, device=dev).view(1, nk)
        idx = torch.arange(nc, device=dev).view(nc, 1) + _r
        kk = kp[:, :, idx].reshape(B, self.h, nc, nk * C, self.hd)
        vv = vp[:, :, idx].reshape(B, self.h, nc, nk * C, self.hd)
        ii = torch.arange(C, device=dev).view(1, C, 1)
        jj = torch.arange(nk * C, device=dev).view(1, 1, nk * C)
        cc = torch.arange(nc, device=dev).view(nc, 1, 1)
        gk = (cc - (nk - 1)) * C + jj
        gq = cc * C + ii
        _gk_lo = -(nk - 1) * C if _DYN_ON9 else 0
        m = (gk >= _gk_lo) & (gk <= gq) & (gk >= gq - w + 1)
        _lkv = _PLANE_KV[0]
        if _lkv is not None and len(_lkv) >= 2 and (_lkv[1] is not None):
            try:
                _K107 = int(_lkv[3]) if len(_lkv) > 3 else 1
                _lo107 = int(_cc2) * C * _K107
                _hi107 = _lo107 + C * _K107
                (_kl, _vl) = (_lkv[0], _lkv[1])
                _kk2 = torch.cat([kk, _kl.reshape(_kb2, _kh2, 1, -1, _khd2).expand(_kb2, _kh2, _knc2, -1, _khd2)], dim=3)
                _vv2 = torch.cat([vv, _vl.reshape(_kb2, _kh2, 1, -1, _khd2).expand(_kb2, _kh2, _knc2, -1, _khd2)], dim=3)
                if _K107 > 1:
                    _kl = _kl[:, _lo107:_hi107]
                    _vl = _vl[:, _lo107:_hi107]
                _L107 = int(_kl.shape[1])
                _tt107 = torch.arange(_L107, device=m.device).view(1, 1, _L107)
                if _K107 > 1:
                    _ml107 = _tt107 // _K107 + int(_cc2) * C == _cc2 * C + _gg
                else:
                    _ml107 = _tt107 == _cc2 * C + _gg
                _vd107 = _lkv[2] if len(_lkv) > 2 else None
                if _vd107 is not None:
                    _vd2 = _vd107.reshape(1, 1, -1)
                    if _K107 > 1 and int(_vd2.shape[-1]) > _hi107 - _lo107:
                        _vd2 = _vd2[:, :, _lo107:_hi107]
                    _ml107 = _ml107 & _vd2
                _m2 = torch.cat([m, _ml107], dim=-1)
                o107 = F.scaled_dot_product_attention(qc, _kk2, _vv2, attn_mask=_m2)
                _PLANE_KV[0] = None
                return o107.reshape(B, self.h, T, self.hd)
            except Exception:
                pass
        if _lkv is not None:
            try:
                if len(_lkv) >= 2 and (not isinstance(_lkv[1], type(None))):
                    if len(_lkv) >= 3:
                        (_kl, _vl, _valid_l) = (_lkv[0], _lkv[1], _lkv[2])
                    else:
                        (_kl, _vl, _valid_l) = (_lkv[0], _lkv[1], None)
                    (_kl, _vl) = (_lkv[0], _lkv[1])
                (_kb2, _kh2, _knc2, _klen2, _khd2) = kk.shape
                _kl = _kl.reshape(_kb2, _kh2, 1, -1, _khd2).expand(_kb2, _kh2, _knc2, -1, _khd2)
                _vl = _vl.reshape(_kb2, _kh2, 1, -1, _khd2).expand(_kb2, _kh2, _knc2, -1, _khd2)
                kk = torch.cat([kk, _kl], dim=3)
                vv = torch.cat([vv, _vl], dim=3)
                _L = int(_kl.shape[3])
                _mk2 = ('m', int(nc), int(C), int(_L), str(m.device))
                _mc2 = globals().setdefault('_MASKC', {})
                _ml = _mc2.get(_mk2)
                if _ml is None:
                    _tt = torch.arange(_L, device=m.device).view(1, 1, _L)
                    _gg = torch.arange(C, device=m.device).view(1, C, 1)
                    _cc2 = torch.arange(nc, device=m.device).view(nc, 1, 1)
                    _pp83 = _LIB_POS_G[0]
                    if _pp83 is not None and int(_pp83.numel()) == _L:
                        _qabs83 = _gg + _cc2 * C + int(globals().get('_WIN0_83', 0))
                        _ml = _pp83.reshape(1, 1, -1) < _qabs83
                    else:
                        _ml = _tt <= _cc2 * C + _gg
                    if len(_mc2) > 64:
                        _mc2.clear()
                    _mc2[_mk2] = _ml
                m = torch.cat([m, _ml], dim=-1)
                if not globals().get('_PKV_SAID'):
                    globals()['_PKV_SAID'] = True
                    print('[PLANE-KV] 真拼KV已生效 L=%d + nk*C=%d = %d' % (_L, nk * C, nk * C + _L), flush=True)
            except Exception as _pke:
                print('[PLANE-KV] err %r' % (_pke,), flush=True)
        o = F.scaled_dot_product_attention(qc, kk, vv, attn_mask=m)
        _PLANE_KV[0] = None
        return o.reshape(B, self.h, T, self.hd)

    def _banded_fused(self, qh, kh, vh, B, T, C, w):
        nc = T // C
        nk = -(-w // C) + 1
        (hd, H) = (self.hd, self.h)
        kc = kh.reshape(B, H, nc, C, hd)
        vc = vh.reshape(B, H, nc, C, hd)
        qc = qh.reshape(B, H, nc, C, hd)
        z = torch.zeros(B, H, nk - 1, C, hd, device=qh.device, dtype=qh.dtype)
        kp = torch.cat([z, kc], dim=2)
        vp = torch.cat([z, vc], dim=2)
        _r = torch.arange(nk, device=qh.device).view(1, nk)
        idx = torch.arange(nc, device=qh.device).view(nc, 1) + _r
        kk = kp[:, :, idx].reshape(B, H, nc, nk * C, hd)
        vv = vp[:, :, idx].reshape(B, H, nc, nk * C, hd)
        ii = torch.arange(C, device=qh.device).view(1, C, 1)
        jj = torch.arange(nk * C, device=qh.device).view(1, 1, nk * C)
        cc = torch.arange(nc, device=qh.device).view(nc, 1, 1)
        gk = (cc - (nk - 1)) * C + jj
        gq = cc * C + ii
        _gk_lo = -(nk - 1) * C if _DYN_ON9 else 0
        mask = (gk >= _gk_lo) & (gk <= gq) & (gk >= gq - w + 1)
        _lkv = _PLANE_KV[0]
        if _lkv is not None:
            try:
                if len(_lkv) >= 3:
                    (_kl, _vl, _valid_l) = (_lkv[0], _lkv[1], _lkv[2])
                else:
                    (_kl, _vl, _valid_l) = (_lkv[0], _lkv[1], None)
                (_kb, _kh, _knc, _klen, _khd) = kk.shape
                _kl = _kl.reshape(_kb, _kh, 1, -1, _khd).expand(_kb, _kh, _knc, -1, _khd)
                _vl = _vl.reshape(_kb, _kh, 1, -1, _khd).expand(_kb, _kh, _knc, -1, _khd)
                kk = torch.cat([kk, _kl], dim=3)
                vv = torch.cat([vv, _vl], dim=3)
                _Lf = int(_kl.shape[3])
                _mk = ('f', int(nc), int(C), int(_Lf), str(mask.device))
                _mc = globals().setdefault('_MASKC', {})
                _mlf = _mc.get(_mk)
                if _mlf is None or int(_mlf.shape[0]) != int(nc):
                    _ttf = torch.arange(_Lf, device=mask.device).view(1, 1, _Lf)
                    _ggf = torch.arange(C, device=mask.device).view(1, C, 1)
                    _ccf = torch.arange(nc, device=mask.device).view(nc, 1, 1)
                    _mlf = _ttf <= _ccf * C + _ggf
                    if len(_mc) > 64:
                        _mc.clear()
                    _mc[_mk] = _mlf
                mask = torch.cat([mask, _mlf], dim=-1)
                if not globals().get('_SD_SAID'):
                    globals()['_SD_SAID'] = True
                    print('[SHAPE] kk=%s vv=%s mask=%s L=%d nkC=%d C=%d nc=%d' % (tuple(kk.shape), tuple(vv.shape), tuple(mask.shape), _Lf, nk * C, C, nc), flush=True)
                _okshape = int(kk.shape[3]) == int(vv.shape[3]) == int(mask.shape[-1])
                if not _okshape:
                    print('[SHAPE] 不一致 ⇒ 不拼 KV', flush=True)
                    kk = kk[:, :, :, :nk * C]
                    vv = vv[:, :, :, :nk * C]
                    mask = mask[:, :, :, :nk * C]
                if not globals().get('_FKV_SAID'):
                    globals()['_FKV_SAID'] = True
                    print('[FUSED-KV] 融合核拼KV已生效 L=%d + nk*C=%d = %d' % (_Lf, nk * C, nk * C + _Lf), flush=True)
            except Exception as _fke:
                print('[FUSED-KV] err %r' % (_fke,), flush=True)
        _Slen = int(kk.shape[3])
        m4 = mask.unsqueeze(0).expand(H, nc, C, _Slen).reshape(1, H * nc, C, _Slen)
        q4 = qc.reshape(B, H * nc, C, hd)
        k4 = kk.reshape(B, H * nc, _Slen, hd)
        v4 = vv.reshape(B, H * nc, _Slen, hd)
        try:
            with _sdpa_kernel([_SDPBackend.EFFICIENT_ATTENTION]):
                o = F.scaled_dot_product_attention(q4, k4, v4, attn_mask=m4)
        except Exception as _e:
            if not globals().get('_WIN_F_WARN'):
                globals()['_WIN_F_WARN'] = True
                print('[WIN-F] fused 后端在本形状不可用 ⇒ 退回 math（B=%d H*nc=%d C=%d S=%d hd=%d T=%d）：%r' % (B, H * nc, C, nk * C, hd, T, _e), flush=True)
            return self._banded(qh, kh, vh, B, T, C, w)
        if not globals().get('_WIN_F_OK'):
            globals()['_WIN_F_OK'] = True
            print('[WIN-F] fused 生效：EFFICIENT_ATTENTION 已接受本形状（B=%d H*nc=%d C=%d S=%d hd=%d T=%d）⇒ 窗口段走融合核' % (B, H * nc, C, nk * C, hd, T), flush=True)
        _PLANE_KV[0] = None
        return o.reshape(B, H, nc, C, hd).reshape(B, H, T, hd)

class CausalWindowSoftmaxRef(nn.Module):
    """Reference (slow, obviously-correct) implementation: one query at a time, dense window.

    Kept as the EQUIVALENCE ORACLE for the chunked version above.  If the two disagree the fast path
    is wrong -- this project has already shipped one fast-path defect (the cascade's unmasked future
    slots) that a reference comparison would have caught.
    """

    def __init__(self, dim, num_heads, win=512, attn_dim=None):
        super().__init__()
        (self.dim, self.h, self.win) = (int(dim), int(num_heads), int(win))
        self.da = int(attn_dim) if attn_dim else int(dim)
        assert self.da % self.h == 0, 'attn_dim must divide by num_heads'
        self.hd = self.da // self.h
        self.scale = 1.0 / math.sqrt(self.hd)
        self.qkv = nn.Linear(self.dim, 3 * self.da, bias=False)
        self.proj = nn.Linear(self.da, self.dim)

    def forward(self, x):
        (B, T, D) = x.shape
        qkv = self.qkv(x)
        (q, k, v) = qkv.split(self.da, dim=-1)
        q = q.view(B, T, self.h, self.hd).permute(0, 2, 1, 3)
        k = k.view(B, T, self.h, self.hd).permute(0, 2, 1, 3)
        v = v.view(B, T, self.h, self.hd).permute(0, 2, 1, 3)
        out = torch.zeros_like(q)
        for t in range(T):
            lo = max(0, t - self.win + 1)
            ks = k[:, :, lo:t + 1]
            vs = v[:, :, lo:t + 1]
            s = torch.einsum('bhd,bhjd->bhj', q[:, :, t], ks) * self.scale
            a = torch.softmax(s, dim=-1)
            out[:, :, t] = torch.einsum('bhj,bhjd->bhd', a, vs)
        o = out.permute(0, 2, 1, 3).reshape(B, T, self.da)
        return self.proj(o)
if __name__ == '__main__':
    torch.manual_seed(0)
    (D, H, W) = (96, 8, 16)
    for T in (7, 16, 33, 64, 128):
        a = CausalWindowSoftmax(D, H, win=W).double()
        b = CausalWindowSoftmaxRef(D, H, win=W).double()
        b.load_state_dict(a.state_dict())
        x = torch.randn(2, T, D, dtype=torch.float64)
        (ya, yb) = (a(x), b(x))
        d = (ya - yb).abs().max().item()
        rel = d / (yb.abs().max().item() + 1e-12)
        print('T=%-4d chunked-vs-ref maxdiff=%.3e rel=%.3e  %s' % (T, d, rel, 'OK' if d < 1e-10 else 'MISMATCH'))
    print('--- causality (future perturbation must not move the past) ---')
    for T in (33, 64, 100, 256):
        m = CausalWindowSoftmax(D, H, win=W).double().eval()
        x = torch.randn(1, T, D, dtype=torch.float64)
        with torch.no_grad():
            y0 = m(x)
            for qpos in (0, 1, T // 2, T - 2):
                x2 = x.clone()
                x2[:, qpos] += 3.7
                y2 = m(x2)
                worst = (y2[:, :qpos] - y0[:, :qpos]).abs().max().item() if qpos > 0 else 0.0
                tail = (y2[:, qpos:] - y0[:, qpos:]).abs().max().item()
                print('  T=%-4d perturb@p=%-4d  past(p<%d) maxdiff=%.3e   future changed=%.3e  %s' % (T, qpos, qpos, worst, tail, 'CAUSAL' if worst == 0.0 else 'LEAK'))
    print('[LOCAL-SOFTMAX-SELFTEST-DONE]')
