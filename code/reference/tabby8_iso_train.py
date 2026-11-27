import argparse, json, math, os, sys, time
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
import collections
_EC_EVERY = [int(os.environ.get('TABBY_EMPTY_CACHE_EVERY', '0'))]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qrouter_v35_ext import QuantumCategoryRouterV35, kraus_completeness_loss, TraceMonitor
EPS = 1e-08
SIGMA_MAX = 0.0559
SIGMA_0 = 0.0125
ALPHA = 40.0
ETA = 0.5
TF_COLLAPSE = 0.25
GAMMA = ETA * TF_COLLAPSE / SIGMA_MAX
N_EXPERTS = 5
KRAUS_RANK = 25
SQRT_RANK = 5
L_OCC_W = 0.1
import os as _os_env
L_IPR_W = float(_os_env.environ.get('L_IPR_W', '5.0'))
IPR_FLOOR = None
IPR_R_FLOOR = float(_os_env.environ.get('IPR_R_FLOOR', '0.45'))
LAMBDA_KIN = 0.001
LAMBDA_CLOSURE = 0.01
LAMBDA_ORTHO = 0.01
LAMBDA_TRACE = 0.001
KAPPA_KIN = 0.1
CLOSURE_WARMUP = 1000
(SU2_A, SU2_B) = (3, 4)
ALPHA_G = 0.117
MU2 = -1.2115
BETA = 1.0
CN_OBS = 0.0117 * 5
GAMMA_ENT_PEAK = SIGMA_MAX ** 2 / (2.0 * ETA) * (N_EXPERTS - 1) ** 2 / N_EXPERTS
SIGMA_Q_MAX = 0.0534
GAMMA_FLOOR = SIGMA_Q_MAX ** 2 / (2.0 * ETA) * (N_EXPERTS - 1) ** 2 / N_EXPERTS
G_MIN_LO = 1e-08

def compute_trace_free(g):
    N = g.shape[0]
    uniform = 1.0 / N
    rms = torch.sqrt(((g - uniform) ** 2).sum())
    max_rms = ((1.0 - uniform) ** 2 + (N - 1) * uniform ** 2) ** 0.5
    return rms / (max_rms + EPS)

def logistic_sigma(tf, sigma_max=SIGMA_MAX, alpha=ALPHA):
    return sigma_max / (1.0 + torch.exp(alpha * tf))

def quantum_sector_sigma(tf, sigma_max=SIGMA_Q_MAX):
    return sigma_max * torch.sqrt(F.relu(tf - 0.25) / 0.2)

def compute_endogenous_gauge(psi_real, psi_imag, g, sqrt_rank=SQRT_RANK):
    """
    Pure endogenous gauge feedback via Kraus commutators.

    K_i in C^{sqrt_rank x sqrt_rank} (reshape R -> sqrt_rank x sqrt_rank)
    [K_i, K_j] = K_i @ K_j - K_j @ K_i
    C_ij = ||[K_i, K_j]||_F^2 / (||K_i||_F * ||K_j||_F + eps)

    Args:
        psi_real, psi_imag: [B, T, N, R] Kraus operator components
        g: [N] metric diagonal
        sqrt_rank: sqrt(R), R=25 -> 5 (r7)
    Returns:
        gauge_term: [N] gauge feedback (alpha_g=1 absorbed)
    """
    (B, T, N, R) = psi_real.shape
    K_real = psi_real.reshape(B, T, N, sqrt_rank, sqrt_rank)
    K_imag = psi_imag.reshape(B, T, N, sqrt_rank, sqrt_rank)
    Kc = torch.view_as_complex(torch.stack([K_real, K_imag], dim=-1))
    _Ki = Kc.unsqueeze(2)
    _Kj = Kc.unsqueeze(3)
    comm = torch.matmul(_Ki, _Kj) - torch.matmul(_Kj, _Ki)
    C = (comm.abs() ** 2).sum(dim=(-2, -1)).mean(dim=(0, 1))
    gauge = C @ g - C.sum(dim=1) * g
    return gauge

def compute_gauge_psi_loss(psi_real, psi_imag, sqrt_rank=SQRT_RANK):
    """
        if _stm is not None:
            try: _stm['e_ga'] = torch.cuda.Event(enable_timing=True); _stm['e_ga'].record()
            except Exception: pass
    r8: gauge-sector exchange part + closure, DIFFERENTIABLE on K_i (psi).
    Theory: complete Yang-Mills variation on Kraus operators (GLM5.2 r8 audit).

    1. L_kin (exchange/kinetic part): sum_{i<j} ||K_i - K_j||_F^2
       - propagator energy in continuum; centripetal force -> block formation
       (differentiation comes from competition with CE; GLM5.2 audit A)
    2. L_closure (SU(2) closure, fixed pair (SU2_A, SU2_B)):
       - bottom-right 2x2 subblock of K_a, K_b; sigma_x/y from tau_ab = K_a K_b^H
       - sigma_z = -0.5i [sigma_x, sigma_y]; meaningful tests [sig_y,sig_z]=2i sig_x,
         [sig_z,sig_x]=2i sig_y (same protocol as measurement, differentiable)
       - GLM5.2 audit: fixed indices, no dynamic g-sort (non-stationarity)
    3. L_ortho (subspace confinement / cross-block orthogonality):
       - K_a, K_b norm outside the 2x2 subblock -> 0 (avoids dimension overflow,
         keeps measurement protocol consistent: full-matrix sigma stays pure 2x2)
    4. L_trace (anti-shrinkage): Tr(sigma_s^2) = 2 regularization
    Returns: scalar loss (mean over B,T), differentiable to router.U/V.
    """
    (B, T, N, R) = psi_real.shape
    K_real = psi_real.reshape(B, T, N, sqrt_rank, sqrt_rank)
    K_imag = psi_imag.reshape(B, T, N, sqrt_rank, sqrt_rank)
    K = torch.view_as_complex(torch.stack([K_real, K_imag], dim=-1))
    _tr = torch.triu(torch.ones(N, N, device=psi_real.device, dtype=torch.bool), diagonal=1)
    if os.environ.get('TABBY_GRAMD2', '1') == '1':
        _sq = (K.real ** 2 + K.imag ** 2).sum(dim=(-2, -1))
        _Kf = K.reshape(B, T, N, -1)
        _Gk = torch.matmul(_Kf, _Kf.conj().transpose(-1, -2))
        _d2 = _sq.unsqueeze(-1) + _sq.unsqueeze(-2) - 2.0 * _Gk.real
    else:
        _dK = K.unsqueeze(2) - K.unsqueeze(3)
        _d2 = (_dK.real ** 2 + _dK.imag ** 2).sum(dim=(-2, -1))
    l_kin = _d2[:, :, _tr].sum() / (B * T * (N * (N - 1) / 2.0))
    ka = K[:, :, SU2_A][:, :, sqrt_rank - 2:, sqrt_rank - 2:]
    kb = K[:, :, SU2_B][:, :, sqrt_rank - 2:, sqrt_rank - 2:]
    tau_ab = torch.matmul(ka, kb.conj().transpose(-1, -2))
    tau_ba = torch.matmul(kb, ka.conj().transpose(-1, -2))
    tau_norm_raw = torch.linalg.vector_norm(tau_ab, dim=(-2, -1))
    tau_norm = tau_norm_raw.unsqueeze(-1).unsqueeze(-1) + 1e-08
    tau_ab = tau_ab / tau_norm
    tau_ba = tau_ba / tau_norm
    with torch.no_grad():
        sigma_x_mon = tau_ab + tau_ba
        tr2_mon = torch.diagonal(torch.matmul(sigma_x_mon, sigma_x_mon), dim1=-2, dim2=-1).sum(dim=-1).real
        gauge_tr2 = tr2_mon.mean()
        gauge_tau = tau_norm_raw.mean()
    sigma_x = tau_ab + tau_ba
    sigma_y = 1j * (tau_ba - tau_ab)

    def _mm2(A, Bm):
        (a00, a01) = (A[..., 0, 0], A[..., 0, 1])
        (a10, a11) = (A[..., 1, 0], A[..., 1, 1])
        (b00, b01) = (Bm[..., 0, 0], Bm[..., 0, 1])
        (b10, b11) = (Bm[..., 1, 0], Bm[..., 1, 1])
        return torch.stack([torch.stack([a00 * b00 + a01 * b10, a00 * b01 + a01 * b11], dim=-1), torch.stack([a10 * b00 + a11 * b10, a10 * b01 + a11 * b11], dim=-1)], dim=-2)
    _mm2_on = os.environ.get('TABBY_MM2FUSE', '1') == '1'
    _mm = _mm2 if _mm2_on else torch.matmul
    comm_xy = _mm(sigma_x, sigma_y) - _mm(sigma_y, sigma_x)
    sigma_z = -0.5j * comm_xy
    comm_yz = _mm(sigma_y, sigma_z) - _mm(sigma_z, sigma_y)
    comm_zx = _mm(sigma_z, sigma_x) - _mm(sigma_x, sigma_z)
    l_closure = ((comm_yz - 2j * sigma_x).abs() ** 2).sum(dim=(-2, -1))
    l_closure = l_closure + ((comm_zx - 2j * sigma_y).abs() ** 2).sum(dim=(-2, -1))
    l_closure = l_closure.mean()
    l_ortho = torch.zeros((), device=psi_real.device)
    for idx in (SU2_A, SU2_B):
        ki = K[:, :, idx]
        ki_sub = ki[:, :, sqrt_rank - 2:, sqrt_rank - 2:]
        l_ortho = l_ortho + ((ki.abs() ** 2).sum(dim=(-2, -1)) - (ki_sub.abs() ** 2).sum(dim=(-2, -1)))
    l_ortho = l_ortho.mean() / 2.0
    l_trace = torch.zeros((), device=psi_real.device)
    for s in (sigma_x, sigma_y, sigma_z):
        tr2 = torch.diagonal(torch.matmul(s, s), dim1=-2, dim2=-1).sum(dim=-1).real
        l_trace = l_trace + ((tr2 - 2.0) ** 2).mean()
    l_trace = l_trace / 3.0
    with torch.no_grad():
        ki = psi_real[:, :, SU2_A, :] + 1j * psi_imag[:, :, SU2_A, :]
        kj = psi_real[:, :, SU2_B, :] + 1j * psi_imag[:, :, SU2_B, :]
        kd = torch.view_as_complex(torch.stack((psi_real, psi_imag), -1).reshape(-1, N_EXPERTS, SQRT_RANK, SQRT_RANK, 2))
        tau_ab = torch.einsum('bij,bkj->bik', kd[:, SU2_A], kd[:, SU2_B].conj())
        tau_ba = torch.einsum('bij,bkj->bik', kd[:, SU2_B], kd[:, SU2_A].conj())
        fn = torch.linalg.vector_norm(tau_ab, dim=(-2, -1), keepdim=True) + 1e-08
        tau_ab = tau_ab / fn
        tau_ba = tau_ba / fn
        sx = tau_ab + tau_ba
        sy = 1j * (tau_ba - tau_ab)
        sz = -0.5j * (sx @ sy - sy @ sx)
        dev1 = (sy @ sz - sz @ sy - 2j * sx).norm(dim=(-2, -1)) / (2j * sx).norm(dim=(-2, -1)).clamp_min(1e-12)
        dev2 = (sz @ sx - sx @ sz - 2j * sy).norm(dim=(-2, -1)) / (2j * sy).norm(dim=(-2, -1)).clamp_min(1e-12)
        gauge_delta_norm = torch.maximum(dev1, dev2).mean()
    return (l_kin, l_closure, l_ortho, l_trace, gauge_tr2, gauge_tau, gauge_delta_norm)

class LinearAttention(nn.Module):

    def __init__(self, dim, num_heads=8):
        super().__init__()
        self.num_heads = num_heads
        self.head_dim = dim // num_heads
        self.qkv = nn.Linear(dim, dim * 3, bias=False)
        self.proj = nn.Linear(dim, dim)

    def forward(self, x):
        (B, T, D) = x.shape
        qkv = self.qkv(x).reshape(B, T, 3, self.num_heads, self.head_dim).permute(2, 0, 3, 1, 4)
        (q, k, v) = (qkv[0], qkv[1], qkv[2])
        q = F.elu(q) + 1
        k = F.elu(k) + 1
        kv = k.transpose(-2, -1) @ v
        numer = q @ kv
        denom = (q * k.sum(dim=-2, keepdim=True)).sum(dim=-1, keepdim=True)
        return self.proj((numer / (denom + EPS)).transpose(1, 2).reshape(B, T, D))

class NarrowFFN(nn.Module):

    def __init__(self, dim, hidden_ratio=0.5):
        super().__init__()
        h_dim = int(dim * hidden_ratio)
        self.net = nn.Sequential(nn.Linear(dim, h_dim), nn.GELU(), nn.Linear(h_dim, dim))

    def forward(self, x):
        return self.net(x)

class MetricEvolution(nn.Module):

    def __init__(self, dim, num_experts=N_EXPERTS, ricci_eta=ETA, lr_metric=0.01, bridge_coeff=5.0, grad_saturation=True, entropy_lipschitz=True, init_mode='v45_tf0'):
        super().__init__()
        self.ricci_eta = ricci_eta
        self.lr_metric = lr_metric
        self.bridge_coeff = bridge_coeff
        self.grad_saturation = grad_saturation
        self.entropy_lipschitz = entropy_lipschitz
        self.register_buffer('_step_buf', torch.tensor(0, dtype=torch.long))
        self.prev_entropy = None
        self.metric_g = nn.Parameter(torch.ones(num_experts) / num_experts)
        if init_mode == 'v45_tf0':
            with torch.no_grad():
                pert_amp = SIGMA_MAX / 2.0
                pert = pert_amp * (2.0 * torch.rand(num_experts) - 1.0)
                self.metric_g.add_(pert)
                xi = torch.randn(num_experts)
                xi = xi - xi.mean()
                self.metric_g.add_(GAMMA * SIGMA_0 * xi)
                self.metric_g.data.clamp_(min=G_MIN_LO)
                self.metric_g.data.div_(self.metric_g.data.sum())
        elif init_mode == 'quantum_fluctuation':
            with torch.no_grad():
                pert = 0.0534 * 0.0001 * torch.randn(num_experts)
                self.metric_g.add_(pert)
                self.metric_g.data.clamp_(min=G_MIN_LO)
                self.metric_g.data.div_(self.metric_g.data.sum())
        self.info_curvature = nn.Sequential(nn.Linear(dim, 32), nn.GELU(), nn.Linear(32, num_experts))
        self._init_weights()

    def _init_weights(self):
        for m in self.modules():
            if isinstance(m, nn.Linear):
                nn.init.normal_(m.weight, std=0.02)
                if m.bias is not None:
                    nn.init.zeros_(m.bias)

    def forward(self, x):
        (B, T, D) = x.shape
        self._step_buf += 1
        with torch.no_grad():
            g_detached = self.metric_g.detach()
            info_curve = torch.tanh(self.info_curvature(x.mean(dim=1)))
            expert_mod = F.softmax(g_detached.unsqueeze(0) + 0.1 * info_curve, dim=-1)
        return (expert_mod, {'g': g_detached.clone(), 'info_curve_norm': info_curve.norm().item()})

    def geometric_step(self, entropy=None, collapse_rate=0.0, tf_val=0.0, psi_real=None, psi_imag=None):
        if not isinstance(tf_val, torch.Tensor):
            tf_val = torch.tensor(tf_val, device=self.metric_g.device)
        with torch.no_grad():
            g = self.metric_g
            g_mean = g.mean()
            g_dev = g - g_mean
            gravity = -2.0 * ETA * g_dev
            critical_region = torch.sigmoid(15.0 * (TF_COLLAPSE - tf_val))
            amp = 1.0 + 8.0 * critical_region
            ignition_force = tf_val * amp
            decay = 1.0 - torch.sigmoid(15.0 * (tf_val - TF_COLLAPSE))
            trace_free_strength = ignition_force * decay
            trace_free = trace_free_strength * g_dev
            if tf_val >= TF_COLLAPSE and collapse_rate > 0:
                bridge = self.bridge_coeff * collapse_rate * g_dev
                trace_free = trace_free + bridge
            gauge_term = torch.zeros_like(g)
            if psi_real is not None and psi_imag is not None:
                gauge_term = compute_endogenous_gauge(psi_real, psi_imag, g)
            gauge = ALPHA_G * gauge_term
            gauge_kin_term = torch.zeros_like(g)
            if psi_real is not None and psi_imag is not None:
                K_r = psi_real.detach().reshape(-1, N_EXPERTS, SQRT_RANK, SQRT_RANK)
                K_i = psi_imag.detach().reshape(-1, N_EXPERTS, SQRT_RANK, SQRT_RANK)
                _dr = K_r.unsqueeze(1) - K_r.unsqueeze(2)
                _di = K_i.unsqueeze(1) - K_i.unsqueeze(2)
                D2 = (_dr ** 2 + _di ** 2).sum(dim=(-2, -1)).sum(dim=0) / K_r.shape[0]
                gauge_kin_term = D2 @ g - D2.sum(dim=1) * g
            gauge = gauge + KAPPA_KIN * gauge_kin_term
            r2 = (g_dev * g_dev).sum()
            q_higgs = BETA * N_EXPERTS ** 2 / (N_EXPERTS - 1) ** 2
            higgs = -(CN_OBS + MU2) * g_dev - q_higgs * r2 * g_dev
            if tf_val < TF_COLLAPSE:
                sigma_eff = SIGMA_MAX / (1.0 + torch.exp(ALPHA * tf_val))
            else:
                sigma_eff = SIGMA_Q_MAX * torch.sqrt(torch.clamp(tf_val - TF_COLLAPSE, min=0.0) / 0.2)
            gamma_ent = sigma_eff ** 2 / (2.0 * ETA) * (N_EXPERTS - 1) ** 2 / N_EXPERTS
            gamma_ent = max(gamma_ent, GAMMA_FLOOR)
            gc = g.clamp(1e-09, 1.0)
            entropy_pot = -gamma_ent * (torch.log(gc) + 1.0)
            delta_g = gravity + trace_free + gauge + higgs + entropy_pot
            delta_g = delta_g - delta_g.mean()
            if self.grad_saturation:
                g_bar = delta_g.abs().mean() + EPS
                g_max = 2.0 * g_bar
                delta_g = g_max * torch.tanh(delta_g / (g_max + EPS))
            if self.entropy_lipschitz and self.prev_entropy is not None and (entropy is not None):
                L_S = 0.1
                s_prev = self.prev_entropy
                s_curr = entropy
                if s_prev > EPS:
                    delta_s = abs(s_curr - s_prev)
                    max_delta = L_S * s_prev
                    if delta_s > max_delta and delta_s > EPS:
                        scale = max_delta / delta_s
                        g.data.copy_((g - delta_g * (1 - scale)).data)
                        return
            new_g = g + self.lr_metric * delta_g
            new_g.clamp_(min=G_MIN_LO)
            new_g /= new_g.sum()
            g.data.copy_(new_g.data)
            if new_g.min().item() < 0.03:
                print(f'[WARN] entropy barrier breach: min-g={new_g.min().item():.4f} < 0.03 (r4 condition 2)')

    def set_entropy(self, val):
        self.prev_entropy = val

class ExpertFFN(nn.Module):

    def __init__(self, dim, hidden_mult=2):
        super().__init__()
        self.w1 = nn.Linear(dim, dim * hidden_mult, bias=False)
        self.w2 = nn.Linear(dim * hidden_mult, dim, bias=False)
        self.w3 = nn.Linear(dim, dim * hidden_mult, bias=False)

    def forward(self, x):
        return self.w2(F.gelu(self.w1(x)) * self.w3(x))

class V492Model(nn.Module):

    def __init__(self, vocab_size=50257, dim=512, num_heads=8, num_experts=N_EXPERTS, kraus_rank=KRAUS_RANK, ricci_eta=ETA, lr_metric=0.01, bridge_coeff=5.0, grad_saturation=True, entropy_lipschitz=True, init_mode='v45_tf0'):
        super().__init__()
        self.embed = nn.Embedding(vocab_size, dim)
        self.backbone_attn = LinearAttention(dim, num_heads)
        self.backbone_ffn = NarrowFFN(dim, hidden_ratio=0.5)
        self.backbone_norm = nn.LayerNorm(dim)
        self.metric = MetricEvolution(dim, num_experts, ricci_eta, lr_metric, bridge_coeff, grad_saturation, entropy_lipschitz, init_mode=init_mode)
        self.router = QuantumCategoryRouterV35(dim, num_experts, kraus_rank)
        self.experts = nn.ModuleList([ExpertFFN(dim) for _ in range(num_experts)])
        self.output_norm = nn.LayerNorm(dim)
        self.lm_head = nn.Linear(dim, vocab_size, bias=False)
        self.embed.weight = self.lm_head.weight

    def forward(self, input_ids, tau=1.0, sigma_val=0.0, quantum_sigma=0.0):
        x = self.embed(input_ids)
        x = x + self.backbone_attn(self.backbone_norm(x))
        x = x + self.backbone_ffn(self.backbone_norm(x))
        (expert_mod, metric_info) = self.metric(x)
        (weights, collapse_mask, psi_real, psi_imag) = self.router(x, tau=tau)
        total_sigma = sigma_val + quantum_sigma
        if total_sigma > EPS:
            xi = torch.randn_like(weights) * total_sigma
            weights = weights + weights * xi
            weights = weights / (weights.sum(dim=-1, keepdim=True) + EPS)
        weights = weights * expert_mod.unsqueeze(1)
        weights = weights / (weights.sum(dim=-1, keepdim=True) + EPS)
        expert_out = torch.stack([e(x) for e in self.experts], dim=-2)
        x = (weights.unsqueeze(-1) * expert_out).sum(dim=-2)
        x = self.output_norm(x)
        if os.environ.get('TABBY_CHUNKCE', '0') == '1' and torch.is_grad_enabled():
            try:
                import cascade_memory_fast as _cmfH
                _hL = getattr(_cmfH, '_FUSE_LAB', None)
                if _hL is not None:
                    import tabby8_pool_mx as _MXH
                    _hK = int(os.environ.get('TABBY_CHUNKCE_K', '1024'))
                    _hx = x.reshape(-1, x.shape[-1])
                    _hy = _hL.reshape(-1).to(_hx.device)
                    _cmfH._FUSE_LOSS = _MXH._ChunkCE.apply(_hx, self.lm_head.weight, _hy, _hK)
                    _HC = globals().setdefault('_HCHK', [0])
                    _HC[0] += 1
                    if _HC[0] <= 6:
                        with torch.no_grad():
                            _hce = float(torch.nn.functional.cross_entropy((_hx @ self.lm_head.weight.t()).float(), _hy, ignore_index=-100))
                        print('[CHUNKCE] #%d N=%d 分块=%.6f 标准=%.6f Δ=%.3e' % (_HC[0], int(_hx.shape[0]), float(_cmfH._FUSE_LOSS.detach()), _hce, abs(float(_cmfH._FUSE_LOSS.detach()) - _hce)), flush=True)
            except Exception as _he:
                if not globals().get('_HE_SAID'):
                    globals()['_HE_SAID'] = True
                    print('[CHUNKCE] err %r' % (_he,), flush=True)
        logits = self.lm_head(x)
        from muon import apply_softcap as _sc
        logits = _sc(logits)
        return (logits, weights, collapse_mask, psi_real, psi_imag, metric_info)

class C4DataLoader:

    def __init__(self, data_path, batch_size, seq_len):
        self.data = np.load(data_path, mmap_mode='r')
        self.batch_size = batch_size
        self.seq_len = seq_len
        self.n = self.data.shape[0]
        self.pos = 0

    def state(self):
        return (int(self.pos),)

    def load_state(self, st):
        self.pos = int(st[0])
        return self

    def __iter__(self):
        return self

    def __next__(self):
        if self.pos + self.batch_size > self.n:
            self.pos = 0
            idx = torch.randperm(self.n)[:self.batch_size]
        else:
            idx = torch.arange(self.pos, self.pos + self.batch_size)
            self.pos += self.batch_size
        _dynx = os.environ.get('TABBY_DYNEXP', '1') == '1'
        if _dynx:
            _i0 = int(idx[0]) if len(idx) > 0 else 0
            _rows = np.arange(_i0 - 1, _i0 - 1 + self.batch_size)
            if _rows[0] >= 0:
                _prev = torch.from_numpy(self.data[_rows].astype(np.int64))
                self._prev_tail = _prev[:, -512:-1].contiguous()
            else:
                self._prev_tail = None
        else:
            self._prev_tail = None
        seqs = torch.from_numpy(self.data[idx].astype(np.int64))
        _ii = seqs[:, :self.seq_len].contiguous()
        _ll = seqs[:, 1:self.seq_len + 1].contiguous()
        try:
            _pf = globals().setdefault('_PROOF', {'n': 0})
            _pf['n'] += 1
            if _pf['n'] <= 3 or _pf['n'] % 100 == 0:
                print('[PROOF-DL] 第%d次｜无扩增=%s｜尾=%s｜行=%s' % (_pf['n'], tuple(_ii.shape), tuple(self._prev_tail.shape) if getattr(self, '_prev_tail', None) is not None else None, (int(idx[0]), int(idx[-1]))), flush=True)
        except Exception:
            pass
        if getattr(self, '_prev_tail', None) is not None:
            _ii = torch.cat([self._prev_tail, _ii], dim=1)
            _ig = torch.full((_ll.shape[0], 511), -100, dtype=_ll.dtype)
            _ll = torch.cat([_ig, _ll], dim=1)
            if int(_ii.shape[1]) % int(os.environ.get('TABBY_CHUNK', '256')) != 0:
                _pad_n = int(os.environ.get('TABBY_CHUNK', '256')) - int(_ii.shape[1]) % int(os.environ.get('TABBY_CHUNK', '256'))
                _ii = torch.cat([_ii, torch.zeros((_ii.shape[0], _pad_n), dtype=_ii.dtype, device=_ii.device)], dim=1)
                _ll = torch.cat([_ll, torch.full((_ll.shape[0], _pad_n), -100, dtype=_ll.dtype, device=_ll.device)], dim=1)
            try:
                _pf2 = globals().get('_PROOF')
                if _pf2 and (_pf2['n'] <= 3 or _pf2['n'] % 100 == 0):
                    print('[PROOF-DL] 拼接后=%s｜前512全-100=%s' % (tuple(_ii.shape), bool((_ll[:, :512] == -100).all().item())), flush=True)
            except Exception:
                pass
        return (_ii, _ll)

def evaluate(model, val_data_path, seq_len=512, eval_batch=8, max_rows=1024, device='cuda'):
    model = getattr(model, '_orig_mod', model)
    'v49.5 eval-per-1k hook: CE/PPL on held-out C4 validation (same protocol as GPT2 baseline).'
    data = np.load(val_data_path, mmap_mode='r')
    rows = min(max_rows, data.shape[0])
    seqs = torch.from_numpy(data[:rows].astype(np.int64)).to(device)
    model.eval()
    total_ce = 0.0
    total_tokens = 0
    with torch.no_grad():
        g = model.metric.metric_g.detach()
        _tf = compute_trace_free(g).item()
    tau = max(min(1.0 * (_tf - TF_COLLAPSE) / 0.2, 1.0), 0.1)
    try:
        import torch as _tEV
        _tEV.cuda.empty_cache()
    except Exception:
        pass
    with torch.no_grad():
        for i in range(0, rows, eval_batch):
            ids = seqs[i:i + eval_batch]
            (x, y) = (ids[:, :seq_len], ids[:, 1:seq_len + 1])
            _o = model(x, tau=tau, sigma_val=0.0, quantum_sigma=0.0)
            logits = _o[0]
            try:
                if str(os.environ.get('TABBY_POSCE', '0')) == '1':
                    globals().setdefault('_PCN', [0])[0] += 1
                    if globals()['_PCN'][0] % 50 == 1:
                        _pc = F.cross_entropy(logits.reshape(-1, logits.shape[-1]), y.reshape(-1), reduction='none', ignore_index=-100)
                        _m = (_pc == _pc) & (_pc >= 0)
                        if int(_m.sum()) > 0:
                            _v = _pc[_m]
                            _q = torch.quantile(_v.float(), torch.tensor([0.1, 0.5, 0.9], device=_v.device))
                            print('[POSCE] p10=%.4f p50=%.4f p90=%.4f mean=%.4f max=%.4f n=%d' % (float(_q[0]), float(_q[1]), float(_q[2]), float(_v.mean()), float(_v.max()), int(_v.numel())), flush=True)
            except Exception:
                pass
            _cL1 = logits.reshape(-1, logits.shape[-1])
            _cY1 = y.reshape(-1)
            _Kc1 = int(os.environ.get('TABBY_CE_CHUNK', '32'))
            if _Kc1 >= 2:
                _n1 = _cL1.shape[0]
                _cc1 = (_n1 + _Kc1 - 1) // _Kc1
                _t1 = torch.zeros((), device=_cL1.device, dtype=torch.float32)
                for _a1 in range(0, _n1, _cc1):
                    _b1 = min(_a1 + _cc1, _n1)
                    _t1 = _t1 + F.cross_entropy(_cL1[_a1:_b1], _cY1[_a1:_b1], reduction='sum')
                ce = _t1 / _n1
            else:
                ce = F.cross_entropy(_cL1, _cY1)
            try:
                import torch as _tEV2
                del logits, _cL1, _cY1
                _tEV2.cuda.empty_cache()
            except Exception:
                pass
            total_ce += ce.item() * y.numel()
            total_tokens += y.numel()
    model.train()
    mean_ce = total_ce / total_tokens
    return (mean_ce, math.exp(mean_ce), rows * seq_len)

def compute_gini(weights):
    s = weights.sort(dim=-1).values
    n = s.shape[-1]
    i = torch.arange(1, n + 1, device=weights.device).float()
    return ((2 * i - n - 1) * s).sum(dim=-1).mean() / (n * s.sum(dim=-1).mean() + EPS)

def compute_entropy(weights):
    p = weights / (weights.sum(dim=-1, keepdim=True) + EPS)
    return -(p * torch.log(p + EPS)).sum(dim=-1).mean()

def capture_allpoint(model, step, tau, input_ids, labels, weights, collapse_mask, psi_real, psi_imag, metric_info, tf_measured, collapse_rate, sigma_val, quantum_sigma, events_buffer, out_dir):
    ap_dir = os.path.join(out_dir, 'allpoints', f'step_{step:05d}')
    os.makedirs(ap_dir, exist_ok=True)
    torch.save({'real': psi_real.detach().cpu(), 'imag': psi_imag.detach().cpu()}, os.path.join(ap_dir, 'psi_batch.pt'))
    torch.save(weights.detach().cpu(), os.path.join(ap_dir, 'weights.pt'))
    torch.save(collapse_mask.detach().cpu(), os.path.join(ap_dir, 'collapse_mask.pt'))
    torch.save(input_ids.detach().cpu(), os.path.join(ap_dir, 'input_ids.pt'))
    torch.save(labels.detach().cpu(), os.path.join(ap_dir, 'labels.pt'))
    ipr = model.router.compute_ipr(psi_real, psi_imag)
    gini = compute_gini(weights)
    ent = compute_entropy(weights)
    trace = (psi_real ** 2 + psi_imag ** 2).sum(dim=(-1, -2)).mean().item()
    metrics = {'step': step, 'trace': trace, 'gini': gini.item(), 'collapse_rate': collapse_rate, 'tau': tau, 'tf_measured': tf_measured, 'sigma': sigma_val, 'quantum_sigma': quantum_sigma}
    with open(os.path.join(ap_dir, 'metrics.json'), 'w') as f:
        json.dump(metrics, f)
    with open(os.path.join(ap_dir, 'events_snapshot.json'), 'w') as f:
        json.dump(events_buffer[-500:], f)
    allpoint = {'step': step, 'c4_allpoint': {'loss_mean': float('nan'), 'ppl': float('nan'), 'gini_mean': float(metrics['gini']), 'ipr_mean': float(ipr.mean().item()), 'entropy_mean': float(ent.item()), 'trace_mean': float(metrics['trace']), 'collapse_total': int(collapse_mask.sum().item()), 'metric_g': model.metric.metric_g.detach().tolist(), 'expert_usage': weights.reshape(-1, 5).mean(0).tolist(), 'tf_measured': tf_measured}, 'router': {'entropy': float(ent.item()), 'gini': float(metrics['gini']), 'trace': float(metrics['trace']), 'ipr': float(ipr.mean().item()), 'collapse_count': int(collapse_mask.sum().item()), 'metric_g': model.metric.metric_g.detach().tolist(), 'expert_usage': weights.reshape(-1, 5).mean(0).tolist(), 'tf_measured': tf_measured, 'sigma': sigma_val}}
    with open(os.path.join(out_dir, 'allpoint_eval', f'allpoint_step{step:06d}_train.json'), 'w') as f:
        json.dump(allpoint, f)
    print(f'    [ALLPOINT] captured at step {step} -> {ap_dir}')

def save_checkpoint(step, model, optimizer, scheduler, monitor, events_log, trace_history, tau, tf_measured, sigma_val, config, current_input, current_target, out_dir, data_iter=None):
    ckpt_dir = os.path.join(out_dir, 'checkpoints')
    os.makedirs(ckpt_dir, exist_ok=True)
    _RT_ENV = {'TABBY_LIB_KMULTI_STEP', 'TABBY_EMPTY_CACHE_EVERY'}
    _tabby_env = {k: v for (k, v) in os.environ.items() if k.startswith('TABBY_') and k not in _RT_ENV}
    try:
        import numpy as _np
        _np_state = _np.random.get_state()
    except Exception:
        _np_state = None
    if os.environ.get('TABBY_SAVE_LOWMEM', '1') == '1':
        try:
            import gc as _gc
            torch.cuda.synchronize()
            torch.cuda.empty_cache()
            _gc.collect()
        except Exception:
            pass

    def _to_cpu(_o):
        if torch.is_tensor(_o):
            return _o.detach().to('cpu', copy=True)
        if isinstance(_o, dict):
            return {k: _to_cpu(v) for (k, v) in _o.items()}
        if isinstance(_o, (list, tuple)):
            return type(_o)((_to_cpu(v) for v in _o))
        return _o
    ckpt = {'tabby_env': _tabby_env, 'data_pos': tuple(data_iter.state()) if data_iter is not None else None, 'numpy_rng_state': _np_state, 'model_state': model.state_dict(), 'optimizer_state': optimizer.state_dict(), 'scheduler_state': scheduler.state_dict(), 'step': step, 'rng_state_cpu': torch.get_rng_state(), 'rng_state_cuda': torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None, 'monitor_state': monitor.state_dict(), 'events_log': events_log[-5000:] if len(events_log) > 5000 else events_log, 'trace_history': trace_history, 'tau': tau, 'tf_measured': tf_measured, 'sigma_val': sigma_val, 'config': config, 'input_batch': current_input.detach().to('cpu', copy=True), 'target_batch': current_target.detach().to('cpu', copy=True)}
    if os.environ.get('TABBY_SAVE_LOWMEM', '1') == '1':
        _ms = _to_cpu(ckpt['model_state'])
        ckpt['model_state'] = _ms
        _os = _to_cpu(ckpt['optimizer_state'])
        ckpt['optimizer_state'] = _os
        try:
            torch.cuda.empty_cache()
        except Exception:
            pass
    path = os.path.join(ckpt_dir, f'step_{step:05d}.pt')
    torch.save(ckpt, path)
    latest = os.path.join(ckpt_dir, 'step_latest.pt')
    if os.path.exists(latest):
        os.remove(latest)
    os.symlink(f'step_{step:05d}.pt', latest)
    print(f'    [CHECKPOINT] saved {path}')

def train(args):
    if os.environ.get('TABBY_DETERMINISTIC', '0') == '1':
        os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')
        torch.use_deterministic_algorithms(True, warn_only=True)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
        print('[DETERMINISTIC] 确定性模式已启用(同配置重复运行应逐位相同)', flush=True)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f'Device: {device}')
    if torch.cuda.is_available():
        print(f'  GPU: {torch.cuda.get_device_name()}  VRAM: {torch.cuda.get_device_properties(0).total_memory / 1000000000.0:.1f}GB')
    torch.manual_seed(42)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(42)
    config = {'lr_metric': args.lr_metric, 'collapse_trigger': 'tf_boundary', 'tf_collapse_threshold': TF_COLLAPSE, 'temperature_drive': 'order_parameter', 'load_balance': 'none', 'kraus_constraint': 'none', 'quantum_sector_enabled': True, 'bridge_term_enabled': True, 'bridge_coeff': args.bridge_coeff, 'terminate_threshold': args.terminate_threshold, 'init_metric': args.init_metric, 'ignition': 'v48_5', 'gamma': GAMMA, 'sigma_0': SIGMA_0, 'gauge_endogenous': True, 'alpha_g': ALPHA_G, 'higgs_sector': True, 'mu2': MU2, 'beta': BETA, 'cn_obs': CN_OBS, 'alpha_phi': 'REMOVED(r2)', 'hyperpotential': 'REMOVED', 'trace_free': 'planC_poweroff(r3)', 'entropy_barrier': True, 'gamma_ent': 'dynamic_FDT(peak=%.4f)' % GAMMA_ENT_PEAK, 'entropy_form': 'one_sided(FDT)', 'clamp': '1e-8(r4)', 'gauge_exchange': 'r8_kin(kappa=%.3f)' % KAPPA_KIN, 'gauge_closure': 'r8(lambda_kin=%.1e,closure=%.1e,ortho=%.1e,trace=%.1e)' % (LAMBDA_KIN, LAMBDA_CLOSURE, LAMBDA_ORTHO, LAMBDA_TRACE), 'su2_pair': '(%d,%d)' % (SU2_A, SU2_B), 'closure_warmup': CLOSURE_WARMUP}
    model = V492Model(vocab_size=50257, dim=args.dim, num_heads=args.num_heads, num_experts=args.num_experts, kraus_rank=args.kraus_rank, ricci_eta=args.ricci_eta, lr_metric=args.lr_metric, bridge_coeff=args.bridge_coeff, grad_saturation=args.grad_saturation, entropy_lipschitz=args.entropy_lipschitz, init_mode=args.init_metric).to(device)
    for _blk in getattr(model, 'blocks', []):
        _blk.graphsafe = True
        if hasattr(_blk, 'mem'):
            _blk.mem.graphsafe = True
    if hasattr(model, 'metric'):
        model.metric.graphsafe = True
    if hasattr(model, 'router'):
        model.router.graphsafe = True
    if hasattr(model, 'gram'):
        model.gram.graphsafe = True
    _model_eager = model
    if os.environ.get('TABBY_COMPILE', '0') == '1':
        _mode = os.environ.get('TABBY_COMPILE_MODE', 'default')
        torch._dynamo.config.cache_size_limit = 64
        print(f'[COMPILE-FIX] cache_size_limit=64 · 几何量缓存预热', flush=True)
        try:
            with torch.no_grad():
                _warm_shapes = sorted({args.batch_size, args.eval_batch})
                for _wb in _warm_shapes:
                    model(torch.zeros(_wb, args.seq_len, dtype=torch.long, device=device), tau=0.1, sigma_val=0.004, quantum_sigma=0.0)
            print(f'[COMPILE-FIX] 几何量缓存预热完成 (B={_warm_shapes}) ⇒ _geom guard 稳定', flush=True)
        except Exception as _e:
            print(f'[COMPILE-FIX][WARN] 预热失败(不影响正确性, 但编译可能仍退化): {_e}', flush=True)
        if os.environ.get('TABBY_REGIONAL', '0') == '1':
            for _i in range(len(model.blocks)):
                model.blocks[_i] = torch.compile(model.blocks[_i], mode=_mode)
            print(f'[COMPILE] 区域编译(mode={_mode}, 逐 Block) 已启用 —— 开发期用', flush=True)
        else:
            _model_eager = model
            model = torch.compile(model, mode=_mode)
            print(f'[COMPILE] 整模型 torch.compile(mode={_mode}) 已启用 —— 生产用', flush=True)
    monitor = TraceMonitor(burn_in=args.kraus_fixed_until, terminate_threshold=args.terminate_threshold)
    monitor.normal_threshold = 1.0
    monitor.terminate_threshold = args.terminate_threshold
    monitor.kraus_weight = args.kraus_weight_init
    monitor.max_kraus_weight = args.kraus_weight_init
    monitor._disable_decay = True
    from muon import build_optimizer as _bo
    if str(os.environ.get('TABBY_LYRCE', '0')) == '1':
        try:
            _LN = int(os.environ.get('TABBY_LYRCE_N', '256'))
            _HS = []
            _bx = getattr(model, 'blocks', None)
            if _bx is not None:
                for (_bi, _blk) in enumerate(_bx):

                    def _mk(_li, _blk_ref):

                        def _hk(_mod, _inp, _out):
                            try:
                                _st = globals()
                                if _st.get('_LYR_LAST') is None:
                                    return
                                (_h, _lab, _head) = _st['_LYR_LAST']
                                _o = _out[0] if isinstance(_out, (tuple, list)) else _out
                                if not hasattr(_o, 'shape') or _o.dim() != 3:
                                    return
                                _flat = _o.reshape(-1, _o.shape[-1])
                                if int(_flat.shape[0]) < 2:
                                    return
                                _idx = torch.randperm(int(_flat.shape[0]), device=_flat.device)[:_LN]
                                _lg = _head(_flat[_idx])
                                _ce = F.cross_entropy(_lg, _lab.reshape(-1)[_idx], reduction='mean')
                                _st.setdefault('_LYRCE', {})[_li] = float(_ce.detach())
                                _d = _st['_LYRCE']
                                if len(_d) >= 8:
                                    _ks = sorted(_d.keys())
                                    print('[LYRCE] ' + ' '.join(('L%d=%.4f' % (k, _d[k]) for k in _ks)), flush=True)
                                    _d.clear()
                            except Exception:
                                pass
                        return _hk
                    _HS.append(_blk.register_forward_hook(_mk(_bi, _blk)))
            globals()['_LYRCE_HOOKS'] = _HS
            print('[METRICS] 每层困惑度钩子已挂 %d 个（抽样 %d）' % (len(_HS), _LN), flush=True)
        except Exception as _me:
            print('[METRICS] err %r' % (_me,), flush=True)
    opt = _bo(model, args.lr, weight_decay=0.01)
    _sign_ps = []
    _stu_opt = str(os.environ.get('TABBY_STU_OPT', ''))
    if _stu_opt in ('sign', 'sgd') or str(os.environ.get('TABBY_STU_SIGNOPT', '0')) == '1':
        try:
            _so_ids = set()
            for (_n, _p) in model.named_parameters():
                if 'stu_scale' in _n:
                    _so_ids.add(id(_p))
                    _sign_ps.append(_p)
            if _so_ids:
                for _g in opt.param_groups:
                    _g['params'] = [p for p in _g['params'] if id(p) not in _so_ids]
                print('[STUOPT] stu_scale 已从 Adam 摘出，改用 %s（%d 个）lr_a=%.2e' % (_stu_opt or 'sign', len(_sign_ps), float(os.environ.get('TABBY_STU_SIGN_LR', '1e-5'))), flush=True)
        except Exception as _se:
            print('[SIGNOPT] err %r' % (_se,), flush=True)
    if str(os.environ.get('TABBY_STU_FREEZE', '0')) == '1':
        try:
            for (_n, _p) in model.named_parameters():
                if _n.endswith('stu_scale') or 'stu_scale' in _n:
                    with torch.no_grad():
                        _p.zero_()
                    _p.requires_grad_(False)
            print('[STUFREEZE] 学生全局水位 α 已冻在 0（等价 both_unit）', flush=True)
        except Exception as _fe:
            print('[STUFREEZE] err %r' % (_fe,), flush=True)
    _stu_wd = float(os.environ.get('TABBY_STU_WD', '1.0'))
    if _stu_wd != 0.01:
        try:
            _stu_ids = set()
            for (_n, _p) in model.named_parameters():
                if 'stu_scale' in _n:
                    _stu_ids.add(id(_p))
            if _stu_ids:
                _pg = list(opt.param_groups[0]['params'])
                _keep = [p for p in _pg if id(p) not in _stu_ids]
                _stu = [p for p in _pg if id(p) in _stu_ids]
                opt.param_groups[0]['params'] = _keep
                opt.add_param_group({'params': _stu, 'lr': opt.param_groups[0]['lr'], 'weight_decay': _stu_wd, 'betas': opt.param_groups[0]['betas'], 'eps': opt.param_groups[0]['eps']})
                print('[WDSTU] stu_scale 单独一组：wd=%.3f（其余保持 0.01）共 %d 个参数' % (_stu_wd, len(_stu)), flush=True)
        except Exception as _we:
            print('[WDSTU] err %r' % (_we,), flush=True)
    try:
        import library_adapter as _LA
        _ap = _LA.__dict__.get('_LIB_ALPHA_P')
        if _ap is not None:
            print('[ALPHA] 库强度 alpha 已建（初值 %.4f）' % float(_ap), flush=True)
            _ids0 = {id(p) for g in opt.param_groups for p in g['params']}
            if id(_ap) not in _ids0:
                opt.add_param_group({'params': [_ap], 'lr': opt.param_groups[0]['lr'], 'weight_decay': 0.0, 'betas': opt.param_groups[0]['betas'], 'eps': opt.param_groups[0]['eps']})
                print('[ALPHA] 已加入优化器', flush=True)
    except Exception as _ae2:
        print('[ALPHA] err %r' % (_ae2,), flush=True)
    try:
        _bpx = _LA.__dict__.get('_LIB_BETA_P')
        if _bpx is not None:
            _ids0b = {id(p) for g in opt.param_groups for p in g['params']}
            if id(_bpx) not in _ids0b:
                opt.add_param_group({'params': [_bpx], 'lr': opt.param_groups[0]['lr'], 'weight_decay': 0.0, 'betas': opt.param_groups[0]['betas'], 'eps': opt.param_groups[0]['eps']})
                print('[BETA] 已加入优化器 (初值 %.4f)' % float(_bpx), flush=True)
    except Exception:
        pass
    try:
        import library_adapter as _LAg
        _alg = _LAg.__dict__.get('_LIB_ALIGN_P')
        if _alg is not None:
            _idsg = {id(p) for g in opt.param_groups for p in g['params']}
            for _pg in _alg.parameters():
                if id(_pg) not in _idsg:
                    opt.add_param_group({'params': [_pg], 'lr': opt.param_groups[0]['lr'], 'weight_decay': 0.0, 'betas': opt.param_groups[0]['betas'], 'eps': opt.param_groups[0]['eps']})
            print('[ALIGN] 库 K 对齐层已加入优化器', flush=True)
    except Exception:
        pass
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=args.steps, eta_min=args.min_lr)
    out_dir = args.out_dir
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(os.path.join(out_dir, 'allpoints'), exist_ok=True)
    os.makedirs(os.path.join(out_dir, 'allpoint_eval'), exist_ok=True)
    os.makedirs(os.path.join(out_dir, 'checkpoints'), exist_ok=True)
    print('[MEMPROBE] after-model: alloc=%.2fGiB reserved=%.2fGiB peak=%.2fGiB' % (torch.cuda.memory_allocated() / 2 ** 30, torch.cuda.memory_reserved() / 2 ** 30, torch.cuda.max_memory_allocated() / 2 ** 30), flush=True)
    _ev_only = os.environ.get('MX_EVAL_ONLY_CKPT', '').strip()
    if _ev_only:
        try:
            _ck = torch.load(_ev_only, map_location='cpu', weights_only=False)
            _sd = _ck.get('model_state', _ck)
            _r1 = model.load_state_dict(_sd, strict=False)
            _r2 = _model_eager.load_state_dict(_sd, strict=False)
            print('[EVAL-ONLY] 已加载 %s (miss=%d unexp=%d)' % (_ev_only, len(_r1.missing_keys), len(_r1.unexpected_keys)), flush=True)
            (_ce, _ppl, _) = evaluate(_model_eager, args.val_data_path, args.seq_len, args.eval_batch, args.eval_rows)
            print('[EVAL-ONLY] CE=%.6f PPL=%.4f step=%s' % (_ce, _ppl, os.path.basename(_ev_only)), flush=True)
            print('[EVAL-ONLY] RESULT %s %.6f' % (os.path.basename(_ev_only), _ce), flush=True)
        except Exception as _ee:
            import traceback as _tb
            print('[EVAL-ONLY] err %r' % (str(_ee)[:200],), flush=True)
            print('[EVAL-ONLY] tb %s' % (' @@ '.join(str(_tb.format_exc()).split(chr(10))[-4:])[:300],), flush=True)
        raise SystemExit(0)
    data_iter = iter(C4DataLoader(args.data_path, args.batch_size, args.seq_len))
    t_start = time.time()
    metrics_log = []
    step_times = collections.deque(maxlen=500)
    events_log = []
    trace_history = []
    model.train()
    event_fd = open(os.path.join(out_dir, 'events.jsonl'), 'a')
    resume_step = 0
    ckpt_latest = os.path.join(out_dir, 'checkpoints', 'step_latest.pt')
    if os.path.exists(ckpt_latest) and (not args.force):
        print(f'Resuming from checkpoint: {ckpt_latest}')
        try:
            ckpt = torch.load(ckpt_latest, map_location=device, weights_only=False)
        except Exception as _e_r:
            print('[RESUME] 加载失败（不许静默）: %r' % (_e_r,), flush=True)
            raise
        model.load_state_dict(ckpt['model_state'])
        opt.load_state_dict(ckpt['optimizer_state'])
        scheduler.load_state_dict(ckpt['scheduler_state'])
        monitor.load_state_dict(ckpt['monitor_state'])
        resume_step = ckpt['step']
        events_log = ckpt.get('events_log', [])
        trace_history = ckpt.get('trace_history', [])
        if 'rng_state_cpu' in ckpt:
            torch.set_rng_state(ckpt['rng_state_cpu'].cpu())
        if 'rng_state_cuda' in ckpt and ckpt['rng_state_cuda'] is not None and torch.cuda.is_available():
            try:
                _rsc = ckpt['rng_state_cuda']
                _rsc = [t if torch.is_tensor(t) else torch.tensor(t, dtype=torch.uint8) for t in _rsc]
                torch.cuda.set_rng_state_all(_rsc)
            except Exception as _e_rng:
                print('[RESUME] CUDA RNG 恢复失败 ⇒ 跳过（不静默）: %r ｜ 各元素尺寸=%s' % (_e_rng, [tuple(t.shape) for t in _rsc] if isinstance(_rsc, list) else 'n/a'), flush=True)
        if os.environ.get('TABBY_LOSSLESS_RESUME', '0') == '1':
            if 'data_pos' not in ckpt:
                raise RuntimeError('[RESUME] TABBY_LOSSLESS_RESUME=1 but the checkpoint carries no data_pos -- refusing to resume rather than silently re-reading the corpus from row 0')
            data_iter.load_state(ckpt['data_pos'])
            if 'numpy_rng_state' in ckpt:
                import numpy as _np
                _np.random.set_state(ckpt['numpy_rng_state'])
            print('  [RESUME-LOSSLESS] data_pos restored to %s, numpy RNG restored' % (tuple(ckpt['data_pos']),))
        _rec = ckpt.get('tabby_env')
        if _rec is not None:
            _RT_ENV = {'TABBY_LIB_KMULTI_STEP', 'TABBY_EMPTY_CACHE_EVERY'}
            _cur = {k: v for (k, v) in os.environ.items() if k.startswith('TABBY_') and k not in _RT_ENV}
            _rec = {k: v for (k, v) in _rec.items() if k not in _RT_ENV}
            _bad = {k: (v, _cur.get(k)) for (k, v) in _rec.items() if _cur.get(k) != v}
            if _bad:
                raise RuntimeError('[RESUME] environment mismatch vs the checkpoint -- refusing to run: %s' % _bad)
            print('  [RESUME-ENV] %d recorded switches match the current environment' % len(_rec))
        else:
            print('  [RESUME-ENV] legacy checkpoint (no tabby_env) -- env NOT verified')
        print(f'  Resumed at step {resume_step}')
        if getattr(args, 'extend', False):
            for _g in opt.param_groups:
                _g['lr'] = args.lr
                _g['initial_lr'] = args.lr
            scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=args.steps, eta_min=args.min_lr)
            scheduler.step()
            print(f'  [EXTEND] scheduler rebuilt T_max={args.steps} lr={args.lr} (warm restart)')
    total_tokens = args.batch_size * args.seq_len
    _kmu_step_on = os.environ.get('TABBY_LIB_KMULTI_SCHED', '1') == '1'
    for step in range(resume_step + 1, args.steps + 1):
        if _EC_EVERY[0] > 0 and step > 1 and (step % _EC_EVERY[0] == 0):
            try:
                torch.cuda.empty_cache()
            except Exception:
                pass
        if _kmu_step_on:
            os.environ['TABBY_LIB_KMULTI_STEP'] = str(step)
        try:
            (input_ids, labels) = next(data_iter)
        except StopIteration:
            data_iter = iter(C4DataLoader(args.data_path, args.batch_size, args.seq_len))
            (input_ids, labels) = next(data_iter)
        (input_ids, labels) = (input_ids.to(device), labels.to(device))
        with torch.no_grad():
            g = model.metric.metric_g.detach()
            tf_measured = compute_trace_free(g).item()
        tau = 1.0 * (tf_measured - TF_COLLAPSE) / 0.2
        tau = max(min(tau, 1.0), 0.1)
        tf_tensor = torch.tensor(tf_measured, device=device)
        if tf_measured < TF_COLLAPSE:
            sigma_val = SIGMA_MAX / (1.0 + torch.exp(ALPHA * tf_tensor))
            quantum_sigma = torch.tensor(0.0, device=device)
        else:
            sigma_val = torch.tensor(0.0, device=device)
            quantum_sigma = quantum_sector_sigma(tf_tensor, sigma_max=SIGMA_Q_MAX)
        tau_t = torch.as_tensor(tau, device=device, dtype=torch.float32)
        try:
            import mem_ts as _MTS0
            _MTS0.reset_distill()
            _MTS0.set_step(step)
            try:
                for _b_ in getattr(model, 'blocks', []):
                    if hasattr(_b_, '_noise_seed'):
                        _b_._noise_seed = int(step)
            except Exception:
                pass
        except Exception:
            pass
        if os.environ.get('TABBY_FUSECE', '1') == '1' or os.environ.get('TABBY_CHUNKCE', '0') == '1':
            try:
                import cascade_memory_fast as _CMFLi
                _CMFLi._FUSE_LAB = labels
                _CMFLi._FUSE_LOSS = None
            except Exception:
                pass
        _stm = None
        if os.environ.get('TABBY_STEPTIME', '0') == '1':
            try:
                _stm = globals().setdefault('_STTIMER', {'n': 0, 'acc': {}})
                _stm['e0'] = torch.cuda.Event(enable_timing=True)
                _stm['e0'].record()
            except Exception:
                _stm = None
        _ls = globals().setdefault('_LSP', {'prev': None, 'n': 0, 'sum': 0.0, 'best': 1000000000.0, 'worst': 0.0, 'buf': []})
        _ls['cur'] = torch.cuda.Event(enable_timing=True)
        _ls['cur'].record()
        if _ls['prev'] is not None:
            _ms = _ls['prev'][0].elapsed_time(_ls['prev'][1])
            _ls['n'] += 1
            _ls['sum'] += _ms
            if _ms < _ls['best']:
                _ls['best'] = _ms
            if _ms > _ls['worst']:
                _ls['worst'] = _ms
            _ls['buf'].append((int(step), _ms))
            if len(_ls['buf']) >= 50:
                try:
                    with open(os.path.join(out_dir, 'steptime.csv'), 'a') as _f:
                        for (_s2, _m2) in _ls['buf']:
                            _f.write('%d,%.4f\n' % (_s2, _m2))
                except Exception:
                    pass
                _ls['buf'] = []
            if _ls['n'] % 200 == 0:
                print('[LS] n=%d  上一步=%.4f s  均值=%.4f s  min=%.4f  max=%.4f' % (_ls['n'], _ms / 1000.0, _ls['sum'] / _ls['n'] / 1000.0, _ls['best'] / 1000.0, _ls['worst'] / 1000.0), flush=True)
                _ls['sum'] = 0.0
                _ls['n'] = 0
                _ls['best'] = 1000000000.0
                _ls['worst'] = 0.0
        try:
            if str(os.environ.get('TABBY_LYRCE', '0')) == '1':
                globals()['_LYR_LAST'] = (None, y, getattr(model, 'lm_head', None))
        except Exception:
            pass
        _out = model(input_ids, tau=tau_t, sigma_val=sigma_val, quantum_sigma=quantum_sigma)
        if _stm is not None:
            try:
                _stm['e1'] = torch.cuda.Event(enable_timing=True)
                _stm['e1'].record()
            except Exception:
                pass
        (logits, weights, collapse_mask, psi_real, psi_imag) = (_out[0], _out[1], _out[2], _out[3], _out[4])
        _mtp_logits = _out[5] if len(_out) > 5 else None
        if os.environ.get('TABBY_ECFIX', '1') == '1':
            try:
                import torch as _tECi
                import time as _tECt
                _ec_t0 = _tECt.perf_counter()
                _ec_res = _tECi.cuda.memory_reserved() / 2 ** 30
                _ec_thr = float(os.environ.get('TABBY_EC_THRESH', '37.5'))
                if _ec_thr <= 0 or _ec_res >= _ec_thr:
                    _tECi.cuda.empty_cache()
                    _ec_did = 1.0
                else:
                    _ec_did = 0.0
                _ec_dt = (_tECt.perf_counter() - _ec_t0) * 1000.0
                _ecc = globals().setdefault('_ECCNT', {'n': 0, 'ms': 0.0, 'res': 0.0})
                _ecc['n'] += 1
                _ecc['ms'] += _ec_dt
                _ecc['res'] += _ec_res
                _ecc['did'] = _ecc.get('did', 0.0) + _ec_did
                if _ecc['n'] % 50 == 0:
                    print('[EC] n=%d  empty_cache=%.1fms/步  清前reserved=%.1fGiB  真清率=%.1f%%' % (_ecc['n'], _ecc['ms'] / _ecc['n'], _ecc['res'] / _ecc['n'], 100.0 * _ecc.get('did', 0.0) / _ecc['n']), flush=True)
            except Exception:
                pass
        if _stm is not None:
            try:
                _stm['e_ec'] = torch.cuda.Event(enable_timing=True)
                _stm['e_ec'].record()
            except Exception:
                pass
        _fuseL2 = None
        if os.environ.get('TABBY_FUSECE', '1') == '1' or os.environ.get('TABBY_CHUNKCE', '0') == '1':
            try:
                import cascade_memory_fast as _cmfL2i
                _fuseL2 = getattr(_cmfL2i, '_FUSE_LOSS', None)
            except Exception:
                _fuseL2 = None
        if _fuseL2 is not None:
            logits = logits.detach()
            try:
                _cL2 = _cL2.detach()
            except Exception:
                pass
        if _stm is not None:
            try:
                _stm['e_fu'] = torch.cuda.Event(enable_timing=True)
                _stm['e_fu'].record()
            except Exception:
                pass
        _cc_on = os.environ.get('TABBY_CHUNKCE', '0') == '1'
        _cL2 = logits.reshape(-1, logits.shape[-1])
        _cY2 = labels.reshape(-1)
        _Kc2 = int(os.environ.get('TABBY_CE_CHUNK', '0'))
        if _Kc2 >= 2:
            _n2 = _cL2.shape[0]
            _cc2 = (_n2 + _Kc2 - 1) // _Kc2
            _t2 = torch.zeros((), device=_cL2.device, dtype=torch.float32)
            import torch.utils.checkpoint as _ck2i
            _use_ck2 = os.environ.get('TABBY_CECKPT', '1') == '1'

            def _celf2(_x, _t):
                if os.environ.get('TABBY_CEFIX', '1') == '1':
                    return F.nll_loss(F.log_softmax(_x, dim=-1), _t, reduction='sum')
                return F.cross_entropy(_x, _t, reduction='sum')
            for _a2 in range(0, _n2, _cc2):
                _b2 = min(_a2 + _cc2, _n2)
                if _use_ck2:
                    _t2 = _t2 + _ck2i.checkpoint(_celf2, _cL2[_a2:_b2], _cY2[_a2:_b2], use_reentrant=False)
                else:
                    _t2 = _t2 + _celf2(_cL2[_a2:_b2], _cY2[_a2:_b2])
            L_route = _t2 / _n2
        else:
            L_route = F.cross_entropy(_cL2, _cY2)
        if _stm is not None:
            try:
                _stm['e_ce'] = torch.cuda.Event(enable_timing=True)
                _stm['e_ce'].record()
            except Exception:
                pass
        if _fuseL2 is not None:
            L_route = _fuseL2
            if os.environ.get('TABBY_FUSECE_DETACHONLY', '0') != '1':
                try:
                    del logits
                    del _cL2
                    del _cY2
                    import gc as _gcDLi
                    _gcDLi.collect()
                    torch.cuda.empty_cache()
                except Exception:
                    pass
            else:
                try:
                    del logits
                    del _cL2
                    del _cY2
                except Exception:
                    pass
        L_kraus = kraus_completeness_loss(psi_real, psi_imag, collapse_mask)
        if _stm is not None:
            try:
                _stm['e_kr'] = torch.cuda.Event(enable_timing=True)
                _stm['e_kr'].record()
            except Exception:
                pass
        (l_kin, l_closure, l_ortho, l_trace, gauge_tr2, gauge_tau, gauge_delta_norm) = compute_gauge_psi_loss(psi_real, psi_imag)
        ramp = min(1.0, step / CLOSURE_WARMUP)
        L_gauge_psi = ramp * (LAMBDA_KIN * l_kin + LAMBDA_CLOSURE * l_closure + LAMBDA_ORTHO * l_ortho + LAMBDA_TRACE * l_trace)
        L_mtp = None
        if _mtp_logits:
            _lams = [float(v) for v in os.environ.get('TABBY_MTP_LAMBDA', '0.3,0.2,0.1').split(',')]
            _terms = []
            for (_i, _lg) in enumerate(_mtp_logits):
                _sh = _i + 2
                if _sh >= labels.shape[1]:
                    break
                _lg2 = _lg[:, :labels.shape[1] - _sh]
                _tg2 = labels[:, _sh:]
                _lam = _lams[_i] if _i < len(_lams) else _lams[-1]
                _terms.append(_lam * F.cross_entropy(_lg2.reshape(-1, _lg2.shape[-1]), _tg2.reshape(-1)))
            if _terms:
                L_mtp = torch.stack(_terms).sum()
        L_total = L_route + monitor.kraus_weight * L_kraus + L_gauge_psi + (L_mtp if L_mtp is not None else 0.0)
        _vp = None
        try:
            import mem_ts as _MTSV
            _vp = getattr(_MTSV, '_STUVOL_PEN', None)
        except Exception:
            _vp = None
        if _vp is not None and torch.is_tensor(_vp) and (_vp.dim() == 0):
            L_total = L_total + _vp
        if _stm is not None:
            try:
                _stm['e2'] = torch.cuda.Event(enable_timing=True)
                _stm['e2'].record()
            except Exception:
                pass
        try:
            import mem_ts as _MTS
            _dl = _MTS.collect_distill_loss()
            if _dl is not None:
                L_total = L_total + float(os.environ.get('TABBY_T_LAM', '0.1')) * _dl
        except Exception:
            pass
        if step % 100 == 0 and (torch.isnan(L_total) or torch.isinf(L_total)):
            print(f'[FATAL] NaN/Inf at step {step}')
            torch.save({'model': model.state_dict(), 'step': step}, os.path.join(out_dir, f'nan_debug_step{step}.pt'))
            event_fd.close()
            return
        t0 = time.time()
        opt.zero_grad()
        _segp = None
        if os.environ.get('TABBY_SEGPROBE', '0') == '1':
            try:
                import time as _t9
                _segp = globals().setdefault('_SEGP', {'t': _t9.time(), 'n': 0, 'f': 0.0, 'b': 0.0, 'o': 0.0})
            except Exception:
                _segp = None
        if _segp is not None:
            _segp['f'] += _t9.time() - _segp['t']
            _segp['t'] = _t9.time()
        L_total.backward()
        if _stm is not None:
            try:
                _stm['e3'] = torch.cuda.Event(enable_timing=True)
                _stm['e3'].record()
            except Exception:
                pass
        grad_norm = torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=args.clip_norm)
        opt.step()
        if _sign_ps:
            _mode = str(os.environ.get('TABBY_STU_OPT', 'sign'))
            if _mode not in ('sign', 'sgd'):
                _mode = 'sign'
            _lr_a = float(os.environ.get('TABBY_STU_SIGN_LR', '1e-5'))
            with torch.no_grad():
                for _p in _sign_ps:
                    if _p.grad is not None:
                        if _mode == 'sgd':
                            _p.add_(-_lr_a * _p.grad)
                        else:
                            _p.add_(-_lr_a * torch.sign(_p.grad))
                        _p.grad = None
        if globals().get('_LSP', {}).get('cur') is not None:
            _LSPX = globals()['_LSP']
            _LSPX['end'] = torch.cuda.Event(enable_timing=True)
            _LSPX['end'].record()
            _LSPX['prev'] = (_LSPX['cur'], _LSPX['end'])
            _LSPX['cur'] = None
        if _stm is not None:
            try:
                _stm['e4'] = torch.cuda.Event(enable_timing=True)
                _stm['e4'].record()
                _stm['e4'].synchronize()
                _f = _stm['e0'].elapsed_time(_stm['e1'])
                _l = _stm['e1'].elapsed_time(_stm['e2'])
                _b = _stm['e2'].elapsed_time(_stm['e3'])
                _o = _stm['e3'].elapsed_time(_stm['e4'])
                _a = _stm['acc']
                _sub = {}
                try:
                    _sub['ec'] = _stm['e1'].elapsed_time(_stm['e_ec'])
                    _sub['fu'] = _stm['e_ec'].elapsed_time(_stm['e_fu'])
                    _sub['ce'] = _stm['e_fu'].elapsed_time(_stm['e_ce'])
                    _sub['kr'] = _stm['e_ce'].elapsed_time(_stm['e_kr'])
                    _sub['ga'] = _stm['e_kr'].elapsed_time(_stm['e_ga'])
                    _sub['tail'] = _stm['e_ga'].elapsed_time(_stm['e2'])
                    _as = _stm.setdefault('acc_sub', {})
                    for (_k2, _v2) in _sub.items():
                        _as[_k2] = _as.get(_k2, 0.0) + _v2
                except Exception:
                    _sub = {}
                for (_k, _v) in (('forward', _f), ('loss', _l), ('backward', _b), ('optimizer', _o)):
                    _a[_k] = _a.get(_k, 0.0) + _v
                _stm['n'] += 1
                if _stm['n'] % 50 == 0:
                    _n = _stm['n']
                    print('[ST] n=%d  forward=%.1fms  loss=%.1fms  backward=%.1fms  optimizer=%.1fms  合计=%.1fms' % (_n, _a['forward'] / _n, _a['loss'] / _n, _a['backward'] / _n, _a['optimizer'] / _n, (_a['forward'] + _a['loss'] + _a['backward'] + _a['optimizer']) / _n), flush=True)
                    if _stm.get('acc_sub'):
                        _s2 = _stm['acc_sub']
                        print('[ST2] n=%d  empty_cache=%.1f  FUSECE=%.1f  CE=%.1f  Kraus=%.1f  gauge=%.1f  tail=%.1f' % (_n, _s2.get('ec', 0) / _n, _s2.get('fu', 0) / _n, _s2.get('ce', 0) / _n, _s2.get('kr', 0) / _n, _s2.get('ga', 0) / _n, _s2.get('tail', 0) / _n), flush=True)
            except Exception:
                pass
        with torch.no_grad():
            ipr = model.router.compute_ipr(psi_real, psi_imag)
            _cmf = collapse_mask.bool()
            _cf = _cmf.to(ipr.dtype)
            _nc = (~_cmf).to(ipr.dtype)
            _bigA = torch.cat([torch.stack([ipr.mean(), (ipr * _cf).sum() / _cf.sum().clamp(min=1.0), (ipr * _nc).sum() / _nc.sum().clamp(min=1.0), compute_gini(weights), compute_entropy(weights), collapse_mask.sum().to(ipr.dtype)]), torch.stack([(psi_real ** 2 + psi_imag ** 2).sum(dim=(-1, -2)).mean().reshape(()), L_route.detach().reshape(()), L_kraus.detach().reshape(()), sigma_val.detach().reshape(()).to(torch.float32), quantum_sigma.detach().reshape(()).to(torch.float32), l_kin.detach().reshape(()), l_closure.detach().reshape(()), l_ortho.detach().reshape(()), l_trace.detach().reshape(()), L_gauge_psi.detach().reshape(()), gauge_tr2.detach().reshape(()), gauge_tau.detach().reshape(()), gauge_delta_norm.detach().reshape(()), L_mtp.detach().reshape(()) if L_mtp is not None else torch.zeros((), device=device, dtype=torch.float32)])]).tolist()
        (ipr_mean, ipr_col, ipr_nc, gini, entropy, collapse_count, trace_val, _ce_v, _kraus_v, _sg_v, _qsg_v, _kin_v, _clo_v, _ort_v, _trc_v, _gps_v, _gtr2, _gtau, _gdn, _mtp_v) = _bigA
        collapse_count = int(collapse_count)
        collapse_rate = collapse_count / total_tokens
        model.metric.set_entropy(entropy)
        model.metric.geometric_step(entropy=entropy, collapse_rate=collapse_rate, tf_val=tf_measured, psi_real=psi_real.detach(), psi_imag=psi_imag.detach())
        scheduler.step()
        step_times.append(time.time() - t0)
        current_lr = scheduler.get_last_lr()[0]
        with torch.no_grad():
            g = model.metric.metric_g.detach().tolist()
        in_symmetric_phase = tf_measured < TF_COLLAPSE
        event = {'step': step, 'ce_loss': _ce_v, 'kraus_loss': _kraus_v, 'ipr_mean': ipr_mean, 'ipr_collapsed': ipr_col, 'ipr_non_collapsed': ipr_nc, 'gini': gini, 'entropy': entropy, 'collapse_count': collapse_count, 'collapse_rate': collapse_rate, 'metric_g': g, 'trace': trace_val, 'kraus_weight': monitor.kraus_weight, 'tau': tau, 'lr': current_lr, 'tf_measured': tf_measured, 'sigma_val': _sg_v, 'quantum_sigma': _qsg_v, 'in_symmetric_phase': in_symmetric_phase, 'ignition_active': tf_measured < TF_COLLAPSE, 'gauge_enabled': 1.0, 'gauge_kin': _kin_v, 'gauge_closure': _clo_v, 'gauge_ortho': _ort_v, 'gauge_trace': _trc_v, 'gauge_psi_total': _gps_v, 'gauge_tr2': _gtr2, 'gauge_tau': _gtau, 'gauge_delta_norm': _gdn, 'mtp_loss': _mtp_v, 'vram_peak_gb': torch.cuda.max_memory_allocated() / 1000000000.0 if torch.cuda.is_available() else 0.0, 'timestamp': time.time()}
        events_log.append(event)
        event_fd.write(json.dumps(event) + '\n')
        trace_history.append(trace_val)
        (status, _) = monitor.check(psi_real, psi_imag, step)
        if os.environ.get('TABBY_TERMINATE', '0') == '1' and status == 'terminate' and (step > args.kraus_fixed_until + 500):
            torch.save({'model_state': model.state_dict(), 'step': step}, os.path.join(out_dir, f'terminate_step{step}.pt'))
            print(f'[TERMINATE] at step {step}')
            break
        log_this = step % args.log_interval == 0 or step == args.steps or step == 1
        allpoint_this = step % args.allpoint_interval == 0 or step == args.steps
        _ms_set = globals().get('_CKPT_MS_SET', None)
        if _ms_set is None:
            try:
                import tabby_matrix_run as _mr
                _ms_set = set((int(x) for x in _mr.MILESTONE_STEPS))
            except Exception:
                _ms_set = set()
            globals()['_CKPT_MS_SET'] = _ms_set
        save_this = step in _ms_set or step % args.save_interval == 0
        if log_this:
            _w = list(step_times)[-100:]
            speed = len(_w) / (sum(_w) + 1e-08)
            _ip = model.router.compute_ipr(psi_real, psi_imag)
            ipr_pmin_v = float(_ip.min().item()) if _ip is not None else -1.0
            _nn = getattr(model.router, 'num_experts', 5)
            L_anti_v = float((L_IPR_W * torch.relu(IPR_R_FLOOR - _ip / _nn)).mean().item()) if _ip is not None else 0.0
            m = {'step': step, 'L_route': L_route.item(), 'trace': trace_val, 'entropy': entropy, 'gini': gini, 'collapse_count': collapse_count, 'collapse_rate': collapse_rate, 'mean_ipr': ipr_mean, 'ipr_collapsed': ipr_col, 'ipr_non_collapsed': ipr_nc, 'kraus_weight': monitor.kraus_weight, 'grad_norm': float(grad_norm), 'lr': current_lr, 'metric_g': g, 'status': status, 'L_kraus': L_kraus.item(), 'tau': tau, 'tf_measured': tf_measured, 'sigma': sigma_val.item(), 'quantum_sigma': quantum_sigma.item()}
            metrics_log.append(m)
            phase_tag = ' [IGNITION]' if tf_measured < TF_COLLAPSE else ' [WIN]'
            try:
                _mc9 = globals().setdefault('_MC9', [0])
                _mc9[0] += 1
                if _mc9[0] <= 3 or _mc9[0] % 50 == 0:
                    print('[PEAK] step=%d alloc=%.2f reserved=%.2f peak=%.2f GiB' % (int(step), torch.cuda.memory_allocated() / 2 ** 30, torch.cuda.memory_reserved() / 2 ** 30, torch.cuda.max_memory_allocated() / 2 ** 30), flush=True)
            except Exception:
                pass
            if os.environ.get('TABBY_SPDPROBE', '0') == '1':
                try:
                    import time as _tm9
                    _sp = globals().setdefault('_SPDP', {'t': _tm9.time(), 'n': 0, 'l': int(step)})
                    _sp['n'] += 1
                    if _sp['n'] % 100 == 0:
                        _el = _tm9.time() - _sp['t']
                        _st = int(step) - _sp['l']
                        if _st > 0:
                            print('[SPD] step=%d  区间=%d步  含大消=耗 %.4f ms/步  累计平均 %.4f ms/步' % (int(step), _st, _el * 1000.0 / _st, _el * 1000.0 / _st), flush=True)
                            _sp['t'] = _tm9.time()
                            _sp['l'] = int(step)
                except Exception:
                    pass
            print(f'  step {step:5d}/{args.steps} | ce={L_route.item():.3f} | gini={gini:.3f} | ipr={ipr_mean:.2f}(c={ipr_col:.2f}/nc={ipr_nc:.2f}) | coll={collapse_count:5d}({collapse_rate:.2%}) | tau={tau:.3f} | sigma={sigma_val.item():.5f}/{quantum_sigma.item():.5f} | g={[round(x, 3) for x in g]} | tf={tf_measured:.4f} | anti={L_anti_v:.5f} | ipr_pmin={ipr_pmin_v:.3f} | {speed:.0f} st/s | lr={current_lr:.2e}' + phase_tag)
        if allpoint_this:
            capture_allpoint(model, step, tau, input_ids, labels, weights, collapse_mask, psi_real, psi_imag, {'g': model.metric.metric_g.detach()}, tf_measured, collapse_rate, sigma_val.item(), quantum_sigma.item(), events_log, out_dir)
        eval_this = step % args.eval_interval == 0 or step == args.steps
        if eval_this:
            (ce_val, ppl_val, _) = evaluate(_model_eager, args.val_data_path, args.seq_len, args.eval_batch, args.eval_rows, device)
            with open(os.path.join(out_dir, 'eval_per_1k.jsonl'), 'a') as ef:
                ef.write(json.dumps({'step': step, 'ce': ce_val, 'ppl': ppl_val}) + '\n')
            try:
                import library_adapter as _LAe
                _ape = _LAe.__dict__.get('_LIB_ALPHA_P')
                if _ape is not None:
                    print('[ALPHA-V] step=%d alpha=%.5f' % (step, float(_ape)), flush=True)
            except Exception:
                pass
            print(f'    [EVAL] step {step}: CE={ce_val:.4f} PPL={ppl_val:.2f}')
        if save_this:
            save_checkpoint(step, model, opt, scheduler, monitor, events_log, trace_history, tau, tf_measured, sigma_val.item(), config, input_ids, labels, out_dir, data_iter=data_iter)
    elapsed = time.time() - t_start
    event_fd.close()
    with open(os.path.join(out_dir, 'metrics_log_final.json'), 'w') as f:
        json.dump(metrics_log, f, allow_nan=True)
    print(f"\n{'=' * 60}")
    print(f'  V49.2 Training completed at step {step}')
    print(f'  Duration: {elapsed:.0f}s ({step / elapsed:.1f} st/s)')
    print(f"  Final CE: {metrics_log[-1]['L_route']:.4f}  Trace: {trace_val:.4f}")
    print(f'  IPR: {ipr_mean:.2f}  Gini: {gini:.4f}')
    print(f"  Final tf: {tf_measured:.4f}  Phase: {('IGNITION' if tf_measured < 0.25 else 'WINDOW')}")
    final_sigma = sigma_val.item() if isinstance(sigma_val, torch.Tensor) else sigma_val
    print(f'  Final sigma: {final_sigma:.6f}  quantum_sigma: {quantum_sigma.item():.6f}')
    total_collapse = sum((m.get('collapse_count', 0) for m in metrics_log))
    print(f'  Total collapse events: {total_collapse}')
    mg = g
    print(f'  metric_g: {[round(x, 4) for x in mg]} (var={np.var(mg):.4f}, ratio={max(mg) / (min(mg) + EPS):.2f}x)')
    print(f'  Events logged: {len(events_log)}')
    print(f"{'=' * 60}\n")
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--steps', type=int, default=100000)
    parser.add_argument('--batch_size', type=int, default=16)
    parser.add_argument('--seq_len', type=int, default=512)
    parser.add_argument('--dim', type=int, default=512)
    parser.add_argument('--num_heads', type=int, default=8)
    parser.add_argument('--num_experts', type=int, default=N_EXPERTS)
    parser.add_argument('--kraus_rank', type=int, default=KRAUS_RANK)
    parser.add_argument('--lr', type=float, default=0.0003)
    parser.add_argument('--warmup', type=int, default=500)
    parser.add_argument('--min_lr', type=float, default=1e-05)
    parser.add_argument('--kraus_weight_init', type=float, default=0.01)
    parser.add_argument('--kraus_fixed_until', type=int, default=200)
    parser.add_argument('--terminate_threshold', type=float, default=0.5)
    parser.add_argument('--ricci_eta', type=float, default=ETA)
    parser.add_argument('--lr_metric', type=float, default=0.01)
    parser.add_argument('--bridge_coeff', type=float, default=5.0)
    parser.add_argument('--log_interval', type=int, default=200)
    parser.add_argument('--eval_interval', type=int, default=1000)
    parser.add_argument('--eval_batch', type=int, default=8)
    parser.add_argument('--eval_rows', type=int, default=1024)
    parser.add_argument('--val_data_path', type=str, default=os.environ.get('TABBY_VAL_DATA', 'validation_input_ids.npy'))
    parser.add_argument('--allpoint_interval', type=int, default=1000)
    parser.add_argument('--save_interval', type=int, default=10000)
    parser.add_argument('--clip_norm', type=float, default=1.0)
    parser.add_argument('--grad_saturation', action='store_true', default=True)
    parser.add_argument('--entropy_lipschitz', action='store_true', default=True)
    parser.add_argument('--data_path', type=str, default=os.environ.get('TABBY_DATA', 'train_input_ids.npy'))
    parser.add_argument('--out_dir', type=str, default=os.environ.get('TABBY_OUT', 'runs/iso'))
    parser.add_argument('--init_metric', type=str, default='v45_tf0', choices=['uniform', 'quantum_fluctuation', 'v45_tf0'])
    parser.add_argument('--force', action='store_true')
    parser.add_argument('--extend', action='store_true', help='rebuild cosine scheduler on resume (200k cyclic-universe phase)')
    args = parser.parse_args()
    print(f"\n{'#' * 60}")
    print(f'# V49.3-r8 终极内生（S 作用量五扇区 + 规范扇区完整变分：交换部分 + SU(2) 闭包，梯度直通 Kraus 算符）')
    print(f'# Init: {args.init_metric} | Ignition: V48.5 (gamma={GAMMA:.4f}, sigma_0={SIGMA_0})')
    print(f'# N={args.num_experts} R={args.kraus_rank} (reshape {SQRT_RANK}x{SQRT_RANK}) | Steps={args.steps}')
    print(f'# Kraus commutator gauge: alpha_g=1 (absorbed)')
    print(f'# metric_g CE gradient: CUT (g_detached in forward)')
    print(f'# Output: {args.out_dir}')
    print(f"{'#' * 60}\n")
    train(args)
