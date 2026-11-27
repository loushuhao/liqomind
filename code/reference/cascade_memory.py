"""Legacy memory module. The only interface this package uses is EPS, a numerical epsilon."""
import os
import math
import torch
import torch.nn as nn
import torch.nn.functional as F
(DIM, HEADS, HD, VOCAB, EPS) = (512, 8, 64, 50257, 1e-06)
(_DIM0, _HEADS0, _HD0) = (DIM, HEADS, HD)
_T0_DIMTHREAD = True
import os as _os
CASC_CAUSAL = _os.environ.get('TABBY_CASC_CAUSAL', '0') == '1'

def _split(x):
    (B, T, D) = x.shape
    return x.reshape(B, T, HEADS, HD).permute(0, 2, 1, 3)

def position_codes(L):
    """L x L 实正交位置码(cos/sin 对)·行 = 段内偏移"""
    t = torch.arange(L, dtype=torch.float64)[:, None]
    P = torch.zeros(L, L, dtype=torch.float64)
    for k in range(1, L // 2 + 1):
        P[:, 2 * (k - 1)] = torch.cos(2 * math.pi * k * t[:, 0] / L)
        P[:, 2 * k - 1] = torch.sin(2 * math.pi * k * t[:, 0] / L)
    return (P / P.norm(dim=1, keepdim=True)).float()

class CascadePondMemory(nn.Module):
    """单层记忆器: 环锁定读 + 退役段硬路由读 + 顶聚合读·3 路门·严格因果"""

    def __init__(self, chunk=64, lock_k=8, ring=8, pyr=8, pos_on=False, phase_on=False, phase_scale=0.5, gate_bias=(-1.0, -1.0, 2.0), tree_full=False, dim=None):
        if dim is not None:
            DIM = int(dim)
        super().__init__()
        (self.chunk, self.lock_k, self.ring, self.pyr) = (chunk, lock_k, ring, pyr)
        (self.pos_on, self.phase_on) = (pos_on, phase_on)
        self.tree_full = tree_full
        self.qkv = nn.Linear(DIM, 3 * DIM, bias=False)
        self.proj = nn.Linear(DIM, DIM)
        self.gate = nn.Linear(DIM, 3)
        with torch.no_grad():
            self.gate.bias.copy_(torch.tensor(list(gate_bias), dtype=self.gate.bias.dtype))
        if pos_on:
            self.qpos = nn.Linear(DIM, DIM, bias=False)
            self.register_buffer('P', position_codes(chunk))
        if phase_on:
            self.theta = nn.Linear(DIM, DIM, bias=False)
            self.phase_scale = phase_scale

    def _phase(self, x):
        th = math.pi * self.phase_scale * (self.theta(x) - self.theta(x).mean(dim=-1, keepdim=True))
        return torch.exp(1j * th)

    def forward(self, x):
        (B, T, D) = x.shape
        ch = self.chunk
        pad = -T % ch
        xp = F.pad(x, (0, 0, 0, pad)) if pad else x
        Tp = xp.shape[1]
        nc = Tp // ch
        qkv = self.qkv(xp)
        (q, k, v) = (qkv[..., :D], qkv[..., D:2 * D], qkv[..., 2 * D:])
        (q, k) = (F.elu(q) + 1.0, F.elu(k) + 1.0)
        (q, k, v) = (_split(q), _split(k), _split(v))
        cidx_all = torch.arange(Tp, device=x.device).div(ch, rounding_mode='floor')
        route_live = bool((cidx_all > self.ring).any().item())
        gate_logits = self.gate(xp)
        if not route_live:
            gate_logits = gate_logits.clone()
            gate_logits[..., 1] = -1000000000.0
        g = torch.softmax(gate_logits, dim=-1)
        qr = q.reshape(B, HEADS, nc, ch, HD)
        kr = k.reshape(B, HEADS, nc, ch, HD)
        vr = v.reshape(B, HEADS, nc, ch, HD)
        S_seg = torch.einsum('bhncd,bhnce->bhnde', kr, vr)
        Sk_seg = kr.sum(dim=3)
        sig = Sk_seg / (Sk_seg.norm(dim=-1, keepdim=True) + EPS)
        if self.phase_on:
            ph = self._phase(xp).reshape(B, Tp, HEADS, HD).permute(0, 2, 1, 3)
            Z_seg = ph.reshape(B, HEADS, nc, ch, HD).mean(dim=3)
        P = self.pyr
        nu = (nc + P - 1) // P
        if nu * P > nc:
            z1 = torch.zeros(B, HEADS, nu * P - nc, HD, HD, device=x.device)
            z2 = torch.zeros(B, HEADS, nu * P - nc, HD, device=x.device)
            z3 = torch.zeros(B, HEADS, nu * P - nc, HD, device=x.device)
            S_p = torch.cat([S_seg, z1], dim=2)
            Sk_p = torch.cat([Sk_seg, z2], dim=2)
            sig_p = torch.cat([sig, z3], dim=2)
            Z_p = torch.cat([Z_seg, torch.zeros(B, HEADS, nu * P - nc, HD, dtype=Z_seg.dtype, device=x.device)], dim=2) if self.phase_on else None
        else:
            (S_p, Sk_p, sig_p, Z_p) = (S_seg, Sk_seg, sig, Z_seg if self.phase_on else None)
        Sk_super = Sk_p.reshape(B, HEADS, nu, P, HD).sum(dim=3)
        sig_super = Sk_super / (Sk_super.norm(dim=-1, keepdim=True) + EPS)
        (lv_sig, lv_Z, lv_span, lv_N) = ([sig_p], [Z_p], [1], [nu * P])
        (cur_sig, cur_Z, cur_Sk, cur_n, span) = (sig_p, Z_p, Sk_p, nu * P, 1)
        while cur_n > 1:
            nn = (cur_n + P - 1) // P
            pad_n2 = nn * P - cur_n
            if pad_n2:
                cur_Sk = torch.cat([cur_Sk, torch.zeros(B, HEADS, pad_n2, HD, device=x.device)], dim=2)
                cur_sig = torch.cat([cur_sig, torch.zeros(B, HEADS, pad_n2, HD, device=x.device)], dim=2)
                if self.phase_on:
                    cur_Z = torch.cat([cur_Z, torch.zeros(B, HEADS, pad_n2, HD, dtype=cur_Z.dtype, device=x.device)], dim=2)
            lv_sig[-1] = cur_sig
            lv_Z[-1] = cur_Z
            lv_N[-1] = nn * P
            up_Sk = cur_Sk.reshape(B, HEADS, nn, P, HD).sum(dim=3)
            up_sig = up_Sk / (up_Sk.norm(dim=-1, keepdim=True) + EPS)
            up_Z = cur_Z.reshape(B, HEADS, nn, P, HD).sum(dim=3) if self.phase_on else None
            span *= P
            lv_sig.append(up_sig)
            lv_Z.append(up_Z)
            lv_span.append(span)
            lv_N.append(nn)
            (cur_Sk, cur_sig, cur_Z, cur_n) = (up_Sk, up_sig, up_Z, nn)
        BH = B * HEADS
        child_ids_all = torch.arange(nu * P, device=x.device)

        def _gather_flat(flat, N, ids):
            """flat (H, B*N, F); ids (B,H,C,k) → (B,H,C,k,F)
            列偏移 gather(不展开整级张量·每 chunk 代价 O(C·k·F) 常数)"""
            F = flat.shape[-1]
            kk = ids.shape[-1]
            flat_v = flat if flat.dim() == 2 else flat.reshape(B * HEADS, N * F)
            ids_bh = ids.reshape(B * HEADS, ch, kk)
            off = torch.arange(F, device=flat.device).reshape(1, 1, 1, F)
            idx = (ids_bh.unsqueeze(-1) * F + off).reshape(HEADS * B, ch * kk * F)
            g = torch.gather(flat_v, 1, idx)
            return g.reshape(B, HEADS, ch, kk, F)
        S_cum = torch.cat([torch.zeros(B, HEADS, 1, HD, HD, device=x.device), S_seg.cumsum(dim=2)[:, :, :-1]], dim=2) if nc > 1 else torch.zeros(B, HEADS, 1, HD, HD, device=x.device)
        Sk_cum = torch.cat([torch.zeros(B, HEADS, 1, HD, device=x.device), Sk_seg.cumsum(dim=2)[:, :, :-1]], dim=2) if nc > 1 else torch.zeros(B, HEADS, 1, HD, device=x.device)
        lv_sig_flat = [t.contiguous().view(B * HEADS, t.shape[2], t.shape[3]) for t in lv_sig]
        lv_Z_flat = [t.contiguous().view(B * HEADS, t.shape[2], t.shape[3]) if t is not None else None for t in lv_Z]
        S_flat = S_p.contiguous().view(B * HEADS, nu * P, HD * HD)
        Sk_flat = Sk_p.contiguous().view(B * HEADS, nu * P, HD)
        (outs_lock, outs_route, outs_top) = ([], [], [])
        for i in range(nc):
            (a0, a1) = (i * ch, (i + 1) * ch)
            qc = q[:, :, a0:a1]
            j0 = max(0, i - self.ring + 1)
            kc_win = k[:, :, j0 * ch:a1]
            vc_win = v[:, :, j0 * ch:a1]
            sc = torch.einsum('bhcd,bhsd->bhcs', qc, kc_win)
            nq = torch.arange(ch, device=x.device).reshape(1, 1, ch, 1)
            ns = torch.arange(j0 * ch, a1, device=x.device).reshape(1, 1, 1, -1)
            causal_m = ns <= a0 + nq
            sc = sc.masked_fill(~causal_m, 0.0)
            if self.pos_on:
                qpc = _split(self.qpos(xp[:, a0:a1]))
                spc = torch.einsum('bhcd,od->bhco', qpc, self.P)
                off = torch.arange(ch, device=x.device).reshape(1, 1, 1, ch)
                cpos = (torch.arange(a0, a1, device=x.device) % ch).reshape(1, 1, ch, 1)
                spc = spc.masked_fill(off > cpos, -1000000000.0)
                wpc = F.softmax(spc, dim=-1)
                s_abs = (a0 + torch.arange(ch, device=x.device).reshape(1, 1, ch, 1) - (cpos - off) - j0 * ch).clamp(min=0).expand(B, HEADS, ch, ch)
                prior = torch.zeros_like(sc).scatter_(-1, s_abs, wpc) * causal_m.to(sc.dtype)
                sc = sc * (1.0 + prior)
            (_, idx_t) = torch.topk(sc, min(self.lock_k, sc.shape[-1]), dim=-1)
            w_sel = torch.gather(sc, -1, idx_t)
            Wc = torch.zeros_like(sc).scatter_(-1, idx_t, w_sel)
            ol = torch.einsum('bhcs,bhsd->bhcd', Wc, vc_win) / (w_sel.sum(dim=-1, keepdim=True) + EPS)
            outs_lock.append(ol)
            if i > 0:
                S_prev = S_cum[:, :, i - 1]
                Sk_prev = Sk_cum[:, :, i - 1]
                nt = torch.einsum('bhcd,bhde->bhce', qc, S_prev)
                dt = torch.einsum('bhcd,bhd->bhc', qc, Sk_prev).unsqueeze(-1) + EPS
                outs_top.append(nt / dt)
            else:
                outs_top.append(torch.zeros_like(qc))
            n_ret = i if getattr(self, 'tree_full', False) else i - self.ring
            orr = torch.zeros_like(qc)
            if n_ret > 0:
                L = len(lv_sig) - 1
                sel = None
                ph_c = ph[:, :, a0:a1] if self.phase_on else None
                for l in range(L, -1, -1):
                    (span_l, N_l) = (lv_span[l], lv_N[l])
                    if sel is None:
                        s_l = torch.einsum('bhcd,bhnd->bhcn', qc, lv_sig[l]) / math.sqrt(HD)
                        if self.phase_on and lv_Z[l] is not None:
                            s_l = s_l + 0.5 * (torch.einsum('bhcd,bhnd->bhcn', ph_c.conj(), lv_Z[l]).real / HD)
                        node_ids = torch.arange(N_l, device=x.device).reshape(1, 1, 1, -1).expand(B, HEADS, ch, N_l)
                    else:
                        node_ids = (sel.unsqueeze(-1) * P + torch.arange(P, device=x.device).reshape(1, 1, 1, 1, -1)).reshape(B, HEADS, ch, -1)
                        node_ids = node_ids.clamp_(max=lv_N[l] - 1)
                        sg = _gather_flat(lv_sig_flat[l], lv_N[l], node_ids)
                        s_l = torch.einsum('bhcd,bhcpd->bhcp', qc, sg) / math.sqrt(HD)
                        if self.phase_on and lv_Z[l] is not None:
                            zg = _gather_flat(lv_Z_flat[l], lv_N[l], node_ids)
                            s_l = s_l + 0.5 * (torch.einsum('bhcd,bhcpd->bhcp', ph_c.conj(), zg).real / HD)
                    if CASC_CAUSAL:
                        _J = (n_ret + span_l - 1) // span_l
                        if _J >= 1:
                            _b = min(_J - 1, N_l - 1)
                            _agg = Sk_cum[:, :, n_ret] - Sk_cum[:, :, _b * span_l]
                            _agg = _agg / (_agg.norm(dim=-1, keepdim=True) + EPS)
                            _sb = torch.einsum('bhcd,bhd->bhc', qc, _agg) / math.sqrt(HD)
                            s_l = torch.where(node_ids == _b, _sb.unsqueeze(-1), s_l)
                        s_l = s_l.masked_fill(node_ids >= _J, -1000000000.0)
                    else:
                        ret = node_ids * span_l < n_ret
                        s_l = s_l.masked_fill(~ret, -1000000000.0)
                    (_, ii) = torch.topk(s_l, min(2, s_l.shape[-1]), dim=-1)
                    sel = ii if sel is None else torch.gather(node_ids, -1, ii)
                sel = sel.clamp_(max=nu * P - 1)
                S_sel = _gather_flat(S_flat, nu * P, sel).reshape(B, HEADS, ch, sel.shape[-1], HD, HD)
                Sk_sel = _gather_flat(Sk_flat, nu * P, sel)
                mass_k = torch.einsum('bhcd,bhckd->bhck', qc, Sk_sel)
                wk = mass_k / (mass_k.sum(dim=-1, keepdim=True) + EPS)
                num_k = torch.einsum('bhcd,bhckde->bhcke', qc, S_sel)
                orr = torch.einsum('bhck,bhcke->bhce', wk, num_k / (mass_k.unsqueeze(-1) + EPS))
                if getattr(self, 'probe_casc', False):
                    self.casc_dbg = getattr(self, 'casc_dbg', {})
                    self.casc_dbg[i] = {'sel': sel.clone(), 'n_ret': int(n_ret), 'mass_k': mass_k.clone(), 'L': L, 'lv_N': [int(x) for x in lv_N], 'lv_span': [int(x) for x in lv_span]}
            outs_route.append(orr)
        self.last_lv_N = [int(x) for x in lv_N]
        self.last_lv_span = [int(x) for x in lv_span]
        out_lock = torch.cat(outs_lock, dim=2)
        out_top = torch.cat(outs_top, dim=2)
        out_route = torch.cat(outs_route, dim=2)
        if getattr(self, 'probe_ch', False):
            self.ch_out = (out_lock.clone(), out_route.clone(), out_top.clone())
            self.ch_probe = {'S_seg': S_seg.clone(), 'Sk_seg': Sk_seg.clone(), 'S_cum': S_cum.clone()}
        gl = g[:, :, 0].reshape(B, 1, Tp, 1)
        gr = g[:, :, 1].reshape(B, 1, Tp, 1)
        gt = g[:, :, 2].reshape(B, 1, Tp, 1)
        o = gl * out_lock + gr * out_route + gt * out_top
        o = o.permute(0, 2, 1, 3).reshape(B, Tp, D)
        self.last_gate_mean = g.mean(dim=(0, 1)).detach()
        self.last_ch_mag = torch.stack([out_lock.abs().mean(), out_route.abs().mean(), out_top.abs().mean()]).detach()
        self.last_out = o.detach()
        o = self.proj(o)
        return o[:, :T] if pad else o

class PondBlock(nn.Module):

    def __init__(self, **mem_kw):
        super().__init__()
        self.ln = nn.LayerNorm(DIM)
        self.mem = CascadePondMemory(**mem_kw)
        self.ffn1 = nn.Linear(DIM, 4 * DIM)
        self.ffn2 = nn.Linear(4 * DIM, DIM)

    def forward(self, x):
        hn = self.ln(x)
        h = x + self.mem(hn)
        h = h + self.ffn2(F.gelu(self.ffn1(self.ln(h))))
        return (h, self.mem.last_gate_mean)
_GRAM_V2 = os.environ.get('GRAM_V2', '0') == '1'

class GramTable(nn.Module):
    """模型级去重 gram 表(符号·零参数)+ 复制门: 变长 2..8 gram·严格因果"""

    def __init__(self, g_min=2, g_max=8, boost0=0.0, dim=None):
        super().__init__()
        DIM = _DIM0 if dim is None else int(dim)
        self.DIM_ = DIM
        (self.g_min, self.g_max) = (g_min, g_max)
        self.boost = nn.Parameter(torch.tensor(boost0))
        self.gate = nn.Linear(DIM, 1)

    def lookup_multi(self, X):
        return self.lookup_fast(X, multi=True)

    def lookup(self, X):
        """分发: fast(默认·GPU 向量化·逐位一致)或 ref(原 Python 三重循环)"""
        if getattr(self, 'fast', True):
            return self.lookup_fast(X)
        return self.lookup_ref(X)

    def lookup_fast(self, X, multi=False):
        if _GRAM_V2:
            return self.lookup_fast_v2(X, multi=multi)
        (B, T) = X.shape
        dev = X.device
        (gmin, gmax) = (self.g_min, self.g_max)
        M = (1 << 61) - 1
        BASE = 1000003
        Xl = X.to(torch.int64)
        ar_t = torch.arange(T, device=dev)
        H = {}
        prev = None
        for g in range(1, gmax + 1):
            if g == 1:
                prev = Xl % M
            else:
                shifted = torch.zeros_like(Xl)
                shifted[:, 1:] = prev[:, :-1] * BASE % M
                prev = (shifted + Xl) % M
            H[g] = prev
        cand = torch.full((B, T), -1, dtype=torch.long, device=dev)
        filled = torch.zeros((B, T), dtype=torch.bool, device=dev)
        Xg_src = Xl.unsqueeze(-1).expand(B, T, gmax).reshape(B, T * gmax)
        Gl = gmax - gmin + 1
        g_desc = list(range(gmax, gmin - 1, -1))
        ar_b = ar_t.reshape(1, 1, T)
        okb = ar_b >= torch.tensor(g_desc, device=dev).reshape(Gl, 1, 1) - 1
        hb = torch.where(okb, torch.stack([H[g] for g in g_desc], 0), -(ar_b + 1))
        order = torch.argsort(hb, dim=2, stable=True)
        hs = torch.gather(hb, 2, order)
        ts = torch.gather(ar_b.expand(Gl, B, T), 2, order)
        is_head = torch.ones_like(hs, dtype=torch.bool)
        if T > 1:
            is_head[:, :, 1:] = hs[:, :, 1:] != hs[:, :, :-1]
        ar_s = ar_t.reshape(1, 1, T).expand(Gl, B, T)
        head_idx = torch.where(is_head, ar_s, torch.full_like(ar_s, -1))
        head_idx = torch.cummax(head_idx, dim=2).values
        first_sorted = torch.gather(ts, 2, head_idx.clamp(min=0))
        first = torch.empty_like(hb)
        first.scatter_(2, order, first_sorted)
        valid = okb & (first >= 0) & (first < ar_b)
        jg = torch.arange(gmax, device=dev).reshape(1, 1, gmax)
        gcol = torch.tensor(g_desc, device=dev).reshape(Gl, 1, 1)
        cmask = (jg < gcol).reshape(Gl, 1, 1, gmax)
        offs = (gcol - 1 - jg).reshape(Gl, 1, 1, gmax)
        ti = (ar_b.reshape(1, 1, T, 1) - offs).clamp(0, T - 1) * gmax + jg.reshape(1, 1, 1, gmax)
        fi = (first.clamp(min=0).unsqueeze(-1) - offs).clamp(0, T - 1) * gmax + jg.reshape(1, 1, 1, gmax)
        Xsrc = Xg_src.unsqueeze(0).expand(Gl, B, T * gmax).reshape(Gl * B, T * gmax)
        ga = torch.gather(Xsrc, 1, ti.expand(Gl, B, T, gmax).reshape(Gl * B, T * gmax)).reshape(Gl, B, T, gmax)
        gb = torch.gather(Xsrc, 1, fi.expand(Gl, B, T, gmax).reshape(Gl * B, T * gmax)).reshape(Gl, B, T, gmax)
        valid = valid & ((ga == gb) | ~cmask).all(dim=-1)
        nxtb = torch.gather(Xl.unsqueeze(0).expand(Gl, B, T), 2, (first.clamp(min=0) + 1).clamp(max=T - 1))
        if multi:
            return (nxtb, valid)
        for i in range(Gl):
            take = valid[i] & ~filled
            cand = torch.where(take, nxtb[i], cand)
            filled = filled | take
        return cand

    def _geom(self, B, T, dev, gmax):
        key = (B, T, gmax, str(dev))
        G = getattr(self, '_geo_cache', None)
        if G is None:
            G = self._geo_cache = {}
        gd = G.get(key)
        if gd is not None:
            return gd
        gmin = self.g_min
        Gl = gmax - gmin + 1
        g_desc = list(range(gmax, gmin - 1, -1))
        ar_t = torch.arange(T, device=dev)
        ar_b = ar_t.reshape(1, 1, T)
        g_desc_t = torch.tensor(g_desc, device=dev)
        jg = torch.arange(gmax, device=dev).reshape(1, 1, 1, gmax)
        gcol = g_desc_t.reshape(Gl, 1, 1)
        gd = {'Gl': Gl, 'g_desc': g_desc, 'ar_t': ar_t, 'ar_b': ar_b, 'ar_b4': ar_b.reshape(1, 1, T, 1), 'okb': ar_b >= g_desc_t.reshape(Gl, 1, 1) - 1, 'jg': jg, 'gcol': gcol, 'cmask': (jg < gcol).reshape(Gl, 1, 1, gmax), 'offs': (gcol - 1 - jg).reshape(Gl, 1, 1, gmax)}
        if len(G) > 8:
            G.pop(next(iter(G)))
        G[key] = gd
        return gd

    def lookup_fast_v2(self, X, multi=False):
        (B, T) = X.shape
        dev = X.device
        (gmin, gmax) = (self.g_min, self.g_max)
        M = (1 << 61) - 1
        BASE = 1000003
        Xl = X.to(torch.int64)
        gd = self._geom(B, T, dev, gmax)
        (Gl, g_desc) = (gd['Gl'], gd['g_desc'])
        (ar_t, ar_b, ar_b4) = (gd['ar_t'], gd['ar_b'], gd['ar_b4'])
        (okb, cmask, offs) = (gd['okb'], gd['cmask'], gd['offs'])
        H = {}
        prev = None
        for g in range(1, gmax + 1):
            if g == 1:
                prev = Xl % M
            else:
                shifted = torch.zeros_like(Xl)
                shifted[:, 1:] = prev[:, :-1] * BASE % M
                prev = (shifted + Xl) % M
            H[g] = prev
        cand = torch.full((B, T), -1, dtype=torch.long, device=dev)
        hb = torch.where(okb, torch.stack([H[g] for g in g_desc], 0), -(ar_b + 1))
        order = torch.argsort(hb, dim=2, stable=True)
        hs = torch.gather(hb, 2, order)
        ts = torch.gather(ar_b.expand(Gl, B, T), 2, order)
        is_head = torch.ones_like(hs, dtype=torch.bool)
        if T > 1:
            is_head[:, :, 1:] = hs[:, :, 1:] != hs[:, :, :-1]
        ar_s = ar_t.reshape(1, 1, T).expand(Gl, B, T)
        head_idx = torch.where(is_head, ar_s, torch.full_like(ar_s, -1))
        head_idx = torch.cummax(head_idx, dim=2).values
        first_sorted = torch.gather(ts, 2, head_idx.clamp(min=0))
        first = torch.empty_like(hb)
        first.scatter_(2, order, first_sorted)
        valid = okb & (first >= 0) & (first < ar_b)
        src = Xl.reshape(1, B, T, 1).expand(Gl, B, T, gmax)
        ti = (ar_b4 - offs).clamp(0, T - 1).expand(Gl, B, T, gmax)
        ga = torch.gather(src, 2, ti)
        fi = (first.unsqueeze(-1) - offs).clamp(0, T - 1)
        gb = torch.gather(src, 2, fi.expand(Gl, B, T, gmax))
        valid = valid & ((ga == gb) | ~cmask).all(dim=-1)
        nxtb = torch.gather(Xl.unsqueeze(0).expand(Gl, B, T), 2, (first.clamp(min=0) + 1).clamp(max=T - 1))
        if multi:
            return (nxtb, valid)
        anyv = valid.any(dim=0)
        i_sel = torch.argmax(valid.to(torch.int32), dim=0)
        cand = torch.where(anyv, torch.gather(nxtb, 0, i_sel.unsqueeze(0)).squeeze(0), cand)
        return cand

    def lookup_ref(self, X):
        (B, T) = X.shape
        cand = torch.full((B, T), -1, dtype=torch.long, device=X.device)
        Xl = X.tolist()
        for b in range(B):
            seen = {}
            row = Xl[b]
            for t in range(T):
                hit = -1
                for g in range(self.g_max, self.g_min - 1, -1):
                    if t + 1 >= g:
                        key = tuple(row[t - g + 1:t + 1])
                        if key in seen:
                            hit = seen[key]
                            break
                cand[b, t] = hit
                if t + 1 < T:
                    for g in range(self.g_min, self.g_max + 1):
                        if t + 1 >= g:
                            key = tuple(row[t + 1 - g:t + 1])
                            seen.setdefault(key, row[t + 1])
        return cand

    def apply_multi(self, logits, nxtb, valid, h, w_g=None):
        alpha = torch.sigmoid(self.gate(h)).squeeze(-1)
        G = nxtb.shape[0]
        for i in range(G):
            wi = 1.0 / G if w_g is None else float(w_g[i])
            if wi == 0.0:
                continue
            hit = valid[i].to(alpha.dtype)
            boost = alpha * self.boost * wi * hit
            logits = logits.scatter_add_(2, nxtb[i].clamp(min=0).unsqueeze(-1), boost.unsqueeze(-1))
        return logits

    def apply(self, logits, cand, h):
        alpha = torch.sigmoid(self.gate(h)).squeeze(-1)
        if getattr(self, 'graphsafe', False):
            hit = (cand >= 0).to(alpha.dtype)
            boost = alpha * self.boost * hit
            return logits.scatter_add_(2, cand.clamp(min=0).unsqueeze(-1), boost.unsqueeze(-1))
        m = cand >= 0
        if m.any():
            (b_, t_) = m.nonzero(as_tuple=True)
            logits[b_, t_, cand[m]] = logits[b_, t_, cand[m]] + alpha[b_, t_] * self.boost
        return logits

class DeepCascadePondLM(nn.Module):
    """液态记忆树 V3·LM 壳(严格因果·共享 embed head·50.9M 协议)"""

    def __init__(self, layers=8, table_on=True, **mem_kw):
        super().__init__()
        self.embed = nn.Embedding(VOCAB, DIM)
        self.blocks = nn.ModuleList([PondBlock(**mem_kw) for _ in range(layers)])
        self.norm = nn.LayerNorm(DIM)
        self.table_on = table_on
        if table_on:
            self.table = GramTable()

    def forward(self, ids, want_info=False):
        h = self.embed(ids)
        gates = []
        for blk in self.blocks:
            (h, gm) = blk(h)
            gates.append([float(x) for x in gm])
        logits = self.norm(h) @ self.embed.weight.T
        info = {}
        if self.table_on:
            cand = self.table.lookup(ids)
            logits = self.table.apply(logits, cand, h)
            info['tab_hit'] = float((cand >= 0).float().mean().item())
        if want_info:
            info['gate'] = gates
            return (logits, info)
        return logits

def smoke(seed=42, steps=15, seq=128, batch=2, layers=1, table_on=False, ring=8, lr=0.0003):
    torch.manual_seed(seed)
    m = DeepCascadePondLM(layers=layers, table_on=table_on, ring=ring)
    opt = torch.optim.AdamW(m.parameters(), lr=lr, weight_decay=0.01)
    ids = torch.randint(0, VOCAB, (batch, seq + 1))
    ce0 = None
    print(f'SMOKE-v3 seed={seed} layers={layers} table={table_on} ring={ring} params={sum((p.numel() for p in m.parameters())) / 1000000.0:.2f}M', flush=True)
    for st in range(steps):
        (logits, info) = m(ids[:, :-1], want_info=True)
        ce = F.cross_entropy(logits.reshape(-1, VOCAB), ids[:, 1:].reshape(-1))
        if ce0 is None:
            ce0 = float(ce.detach())
        opt.zero_grad()
        ce.backward()
        torch.nn.utils.clip_grad_norm_(m.parameters(), 1.0)
        opt.step()
        if st % 5 == 0 or st == steps - 1:
            print(f'  step {st:3d}: ce={float(ce.detach()):.4f}', flush=True)
    with torch.no_grad():
        m.eval()
        ids2 = ids[:, :-1].clone()
        ids2[:, seq // 2:] = (ids2[:, seq // 2:] + 1000) % VOCAB
        o1 = m(ids[:, :-1])
        o2 = m(ids2)
        diff = (o1[:, :seq // 2] - o2[:, :seq // 2]).abs().max().item()
        print(f'  causality maxdiff={diff:.3e} (须=0)', flush=True)
        assert diff == 0.0, 'CAUSALITY FAIL'
    print(f'  CE {ce0:.4f} → {float(ce.detach()):.4f} | CAUSAL OK', flush=True)
    return float(ce.detach())
if __name__ == '__main__':
    import time
    t0 = time.time()
    smoke(table_on=False)
    print(f'[smoke-v3 done t={time.time() - t0:.0f}s]', flush=True)
