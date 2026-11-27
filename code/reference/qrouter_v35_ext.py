import os
import math
import torch
import torch.nn as nn
import torch.nn.functional as F

class QuantumCategoryRouterV35(nn.Module):
    IPR_RATIO = 0.3

    def __init__(self, dim, num_experts=5, kraus_rank=16):
        super().__init__()
        self.dim = dim
        self.num_experts = num_experts
        self.kraus_rank = kraus_rank
        self.input_norm = nn.LayerNorm(dim)
        self.U = nn.Linear(dim, num_experts * kraus_rank, bias=False)
        self.V = nn.Linear(dim, num_experts * kraus_rank, bias=False)
        std_init = 1.0 / math.sqrt(2 * num_experts * kraus_rank * dim)
        nn.init.normal_(self.U.weight, std=std_init)
        nn.init.normal_(self.V.weight, std=std_init)
        self.schmidt_proj = nn.Linear(dim, 32)
        self.schmidt_to_amp = nn.Linear(32, num_experts * kraus_rank)
        nn.init.normal_(self.schmidt_proj.weight, std=std_init)
        nn.init.zeros_(self.schmidt_proj.bias)
        nn.init.normal_(self.schmidt_to_amp.weight, std=std_init)
        nn.init.zeros_(self.schmidt_to_amp.bias)
        self.collapse_ipr_threshold = self.IPR_RATIO * num_experts
        self.anti_collapse_eps = 0.0
        self.register_buffer('total_collapse_count', torch.tensor(0, dtype=torch.long))

    @staticmethod
    def compute_ipr(psi_real, psi_imag):
        prob_per_expert = (psi_real ** 2 + psi_imag ** 2).sum(dim=-1)
        numerator = prob_per_expert.sum(dim=-1) ** 2
        denominator = (prob_per_expert ** 2).sum(dim=-1)
        return numerator / (denominator + 1e-08)

    def compute_vn_entropy(self, weights):
        return -torch.sum(weights * torch.log(weights + 1e-08), dim=-1)

    @staticmethod
    def load_balancing_loss(weights):
        usage = weights.mean(dim=(0, 1))
        return (usage * torch.log(usage + 1e-08)).sum()

    def collapse(self, weights, psi_real, psi_imag, tau=1.0):
        if not self.training:
            z = torch.zeros(weights.shape[0], dtype=torch.bool, device=weights.device)
            return (weights, z, psi_real, psi_imag)
        ipr = self.compute_ipr(psi_real, psi_imag)
        if not getattr(self, 'graphsafe', False):
            self.last_ipr_pre = ipr
        collapse_mask = ipr < self.collapse_ipr_threshold
        logits = torch.log(weights + 1e-08)
        if getattr(self, 'graphsafe', False):
            _eu = getattr(self, '_u_ext', None)
            if getattr(self, '_graph_mode', False) and _eu is not None:
                u = _eu.clamp_min(1e-20)
            else:
                u = torch.rand_like(logits).clamp_min(1e-20)
            g = -torch.log(-torch.log(u))
            y = F.softmax((logits + g) / tau, dim=-1)
            idx = y.max(dim=-1, keepdim=True)[1]
            gumbel_soft = torch.zeros_like(y).scatter_(-1, idx, 1.0) - y.detach() + y
        else:
            gumbel_soft = F.gumbel_softmax(logits, tau=tau, hard=True)
        cm = collapse_mask.unsqueeze(-1).to(weights.dtype)
        cm3 = collapse_mask.unsqueeze(-1).unsqueeze(-1).to(weights.dtype)
        weights = weights + cm * (gumbel_soft - weights)
        mask_p = 1.0 + cm * (gumbel_soft - 1.0)
        mpu = mask_p.unsqueeze(-1)
        psi2 = psi_real * psi_real + psi_imag * psi_imag
        current_prob = (psi2 * (mpu * mpu)).sum(dim=(-1, -2), keepdim=True)
        renorm = 1.0 / torch.sqrt(current_prob + 1e-08)
        fac = mpu * (1.0 + cm3 * (renorm - 1.0))
        psi_real = psi_real * fac
        psi_imag = psi_imag * fac
        if not getattr(self, 'graphsafe', False):
            self.total_collapse_count += collapse_mask.sum()
        return (weights, collapse_mask, psi_real, psi_imag)

    def forward(self, x, tau=1.0):
        (batch, seq, dim) = x.shape
        x_norm = self.input_norm(x)
        x_flat = x_norm.reshape(-1, dim)
        psi_real = self.U(x_flat).view(-1, self.num_experts, self.kraus_rank)
        psi_imag = self.V(x_flat).view(-1, self.num_experts, self.kraus_rank)
        schmidt_feat = F.gelu(self.schmidt_proj(x_flat))
        schmidt_amp = self.schmidt_to_amp(schmidt_feat).view(-1, self.num_experts, self.kraus_rank)
        psi_real = psi_real + schmidt_amp
        psi_imag = psi_imag + schmidt_amp
        probs = (psi_real ** 2 + psi_imag ** 2).sum(dim=-1)
        weights = probs / (probs.sum(dim=-1, keepdim=True) + 1e-08)
        if getattr(self, 'anti_collapse_eps', 0.0) > 0:
            _p = weights
            _p2 = (1.0 - self.anti_collapse_eps) * _p + self.anti_collapse_eps / self.num_experts
            R = psi_real.shape[-1]
            _scale = torch.where(_p > 1e-09, torch.sqrt((_p2 + 1e-12) / (_p + 1e-12)), torch.zeros_like(_p))
            psi_real = psi_real * _scale.unsqueeze(-1)
            psi_imag = psi_imag * _scale.unsqueeze(-1)
            _empty = (_p <= 1e-09).unsqueeze(-1)
            _fill = torch.sqrt((_p2 + 1e-12) / R).unsqueeze(-1)
            psi_real = torch.where(_empty, _fill, psi_real)
            psi_imag = torch.where(_empty, torch.zeros_like(psi_imag), psi_imag)
            probs = (psi_real ** 2 + psi_imag ** 2).sum(dim=-1)
            weights = probs / (probs.sum(dim=-1, keepdim=True) + 1e-08)
        (weights_c, collapse_mask, psi_real, psi_imag) = self.collapse(weights, psi_real, psi_imag, tau)
        weights_c = weights_c.view(batch, seq, self.num_experts)
        collapse_mask = collapse_mask.view(batch, seq)
        psi_real = psi_real.view(batch, seq, self.num_experts, self.kraus_rank)
        psi_imag = psi_imag.view(batch, seq, self.num_experts, self.kraus_rank)
        return (weights_c, collapse_mask, psi_real, psi_imag)

def kraus_completeness_loss(psi_real, psi_imag, collapse_mask=None):
    total_prob = (psi_real ** 2 + psi_imag ** 2).sum(dim=(-1, -2))
    if collapse_mask is not None:
        nc = (~collapse_mask).to(total_prob.dtype)
        return (nc * (total_prob - 1.0) ** 2).mean()
    return F.mse_loss(total_prob, torch.ones_like(total_prob))

class TraceMonitor:

    def __init__(self, normal_threshold=0.05, terminate_threshold=0.15, burn_in=500, max_kraus_weight=10.0):
        self.normal_threshold = normal_threshold
        self.terminate_threshold = terminate_threshold
        self.burn_in = burn_in
        self.kraus_weight = 1.0
        self.max_kraus_weight = max_kraus_weight
        self._disable_decay = False

    def state_dict(self):
        return {'kraus_weight': self.kraus_weight, 'normal_threshold': self.normal_threshold, 'terminate_threshold': self.terminate_threshold, 'burn_in': self.burn_in, 'max_kraus_weight': self.max_kraus_weight}

    def load_state_dict(self, sd):
        self.kraus_weight = sd['kraus_weight']
        self.normal_threshold = sd.get('normal_threshold', self.normal_threshold)
        self.terminate_threshold = sd.get('terminate_threshold', self.terminate_threshold)
        self.burn_in = sd.get('burn_in', self.burn_in)
        self.max_kraus_weight = sd.get('max_kraus_weight', self.max_kraus_weight)

    def check(self, psi_real, psi_imag, step):
        _monlazy = os.environ.get('TABBY_MONLAZY', '1') == '1'
        if _monlazy:
            _need = step < 100 or int(step) % 100 == 0
            if _need:
                total_prob = (psi_real ** 2 + psi_imag ** 2).sum(dim=(-1, -2)).mean()
                delta_trace = abs(total_prob.item() - 1.0)
            else:
                total_prob = None
                delta_trace = 0.0
        else:
            total_prob = (psi_real ** 2 + psi_imag ** 2).sum(dim=(-1, -2)).mean()
            delta_trace = abs(total_prob.item() - 1.0)
        if step < self.burn_in:
            if step % 100 == 0:
                print(f"  [burn-in {step}] total_prob={(total_prob.item() if total_prob is not None else float('nan')):.4f} delta={delta_trace:.4f}")
            return ('normal', self.kraus_weight)
        if delta_trace > self.terminate_threshold:
            print(f"  [TERMINATE] step {step}: total_prob={(total_prob.item() if total_prob is not None else float('nan')):.4f} delta={delta_trace:.4f}")
            return ('terminate', self.kraus_weight)
        elif delta_trace > self.normal_threshold:
            old_w = self.kraus_weight
            self.kraus_weight = min(self.kraus_weight * 2, self.max_kraus_weight)
            print(f'  [WARNING] step {step}: delta={delta_trace:.4f} kraus_weight {old_w}->{self.kraus_weight:.2f}')
            return ('warning', self.kraus_weight)
        else:
            if not self._disable_decay:
                self.kraus_weight = max(self.kraus_weight * 0.95, 1.0)
            return ('normal', self.kraus_weight)
