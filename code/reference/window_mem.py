"""Window memory: the sliding window buffer the attention path reads."""
import os, math
import torch
import torch.nn as nn
import torch.nn.functional as F
EPS = 1e-08

class WindowMem(nn.Module):
    """窗口内全局记忆：一步算完，零分段、零金字塔、零外部存储。"""

    def __init__(self, dim, heads=8, lock_k=8, gate_bias=(-1.0, -1.0, 2.0)):
        super().__init__()
        self.dim = int(dim)
        self.h = int(heads)
        self.hd = max(1, self.dim // self.h)
        self.da = self.hd * self.h
        self.lock_k = int(lock_k)
        self.qkv = nn.Linear(self.dim, 3 * self.da, bias=False)
        self.proj = nn.Linear(self.da, self.dim, bias=False)
        self.gate = nn.Parameter(torch.tensor([float(g) for g in gate_bias]))
        self.skip = nn.Linear(self.dim, 1, bias=True)
        self.skip_on = True

    def forward(self, x):
        """x: (B, T, D) ⇒ 返回 (B, T, D)，与 win 同形状，可直接相加。"""
        (B, T, D) = x.shape
        (H, HD) = (self.h, self.hd)
        qkv = self.qkv(x).reshape(B, T, 3, H, HD).permute(2, 0, 3, 1, 4)
        (q, k, v) = (qkv[0], qkv[1], qkv[2])
        idx = torch.arange(T, device=x.device)
        cmask = idx.reshape(1, T) <= idx.reshape(T, 1)
        sc = torch.einsum('bhid,bhjd->bhij', q, k) / math.sqrt(HD)
        sc = sc.masked_fill(~cmask.reshape(1, 1, T, T), -1000000000.0)
        K = max(1, min(self.lock_k, T))
        (wt, it) = torch.topk(sc, K, dim=-1)
        wsel = F.softmax(wt, dim=-1)
        _vx = v.unsqueeze(3).expand(B, H, T, K, HD)
        _ix = it.unsqueeze(-1).expand(B, H, T, K, HD)
        v_sel = torch.gather(_vx, 2, _ix)
        out_lock = (wsel.unsqueeze(-1) * v_sel).sum(dim=3)
        w_route = F.softmax(sc, dim=-1)
        out_route = torch.einsum('bhij,bhjd->bhid', w_route, v)
        cs = v.cumsum(dim=2)
        cnt = (idx + 1).reshape(1, 1, T, 1).to(cs.dtype)
        out_top = cs / cnt
        g = F.softmax(self.gate, dim=0).reshape(3, 1, 1, 1, 1)
        o = g[0] * out_lock + g[1] * out_route + g[2] * out_top
        o = o.permute(0, 2, 1, 3).reshape(B, T, self.da)
        m = self.proj(o)
        if self.skip_on:
            m = m * torch.sigmoid(self.skip(x))
        return m
