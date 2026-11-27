"""The Muon optimiser: Newton-Schulz orthogonalised momentum, used by the training loop."""
import os
import torch
OPTIM = os.environ.get('TABBY_OPTIM', 'adamw').lower()
MUON_LR = float(os.environ.get('TABBY_MUON_LR', '0.02'))
MUON_MOM = float(os.environ.get('TABBY_MUON_MOM', '0.95'))
MUON_NS = int(os.environ.get('TABBY_MUON_NS', '5'))
SOFTCAP = float(os.environ.get('TABBY_SOFTCAP', '0'))

def zeropower_via_newtonschulz5(G, steps=5, eps=1e-07):
    """Orthogonalize a 2D matrix via the quintic Newton-Schulz iteration. **fp32, no bf16.**"""
    assert G.ndim == 2
    (a, b, c) = (3.4445, -4.775, 2.0315)
    X = G / (G.norm() + eps)
    transposed = False
    if X.size(0) > X.size(1):
        X = X.T
        transposed = True
    for _ in range(steps):
        A = X @ X.T
        B = b * A + c * (A @ A)
        X = a * X + B @ X
    if transposed:
        X = X.T
    return X

class Muon(torch.optim.Optimizer):
    """Muon for >=2D params. 1D/0D params (biases, norms, embeddings-as-vectors) are NOT
    handled here -- they go to AdamW in the hybrid below, which is the standard recipe."""

    def __init__(self, params, lr=0.02, momentum=0.95, nesterov=True, ns_steps=5):
        super().__init__(params, dict(lr=lr, momentum=momentum, nesterov=nesterov, ns_steps=ns_steps))

    @torch.no_grad()
    def step(self, closure=None):
        loss = None
        if closure is not None:
            with torch.enable_grad():
                loss = closure()
        for g in self.param_groups:
            for p in g['params']:
                if p.grad is None:
                    continue
                gr = p.grad
                st = self.state[p]
                if 'buf' not in st:
                    st['buf'] = torch.zeros_like(gr)
                buf = st['buf']
                buf.mul_(g['momentum']).add_(gr)
                u = gr.add(buf, alpha=g['momentum']) if g['nesterov'] else buf
                if u.ndim == 2:
                    u = zeropower_via_newtonschulz5(u, steps=g['ns_steps'])
                    u = u * max(1.0, u.size(0) / u.size(1)) ** 0.5
                p.add_(u, alpha=-g['lr'])
        return loss

class HybridMuonAdamW:
    """Muon for 2D weights + fused AdamW for everything else. Exposes param_groups so
    CosineAnnealingLR and checkpointing keep working unchanged."""

    def __init__(self, muon_params, adamw_params, lr, weight_decay, fused=True):
        self.muon = Muon(muon_params, lr=MUON_LR, momentum=MUON_MOM, nesterov=True, ns_steps=MUON_NS)
        self.adamw = torch.optim.AdamW(adamw_params, lr=lr, weight_decay=weight_decay, fused=fused)
        self.param_groups = self.muon.param_groups + self.adamw.param_groups

    def zero_grad(self, set_to_none=True):
        self.muon.zero_grad(set_to_none=set_to_none)
        self.adamw.zero_grad(set_to_none=set_to_none)

    def step(self, closure=None):
        self.adamw.step()
        self.muon.step()
        return None

    def state_dict(self):
        return {'kind': 'hybrid_muon_adamw', 'muon': self.muon.state_dict(), 'adamw': self.adamw.state_dict()}

    def load_state_dict(self, sd):
        if isinstance(sd, dict) and sd.get('kind') == 'hybrid_muon_adamw':
            self.muon.load_state_dict(sd['muon'])
            self.adamw.load_state_dict(sd['adamw'])
        else:
            raise RuntimeError('state_dict is not a hybrid_muon_adamw checkpoint')

def build_optimizer(model, lr, weight_decay=0.01, fused=True):
    """TABBY_OPTIM=adamw (default) -> EXACTLY the previous construction
       (AdamW, weight_decay, fused=True) -- the training scripts do NOT pass `fused`,
       so they keep fused=True bit-for-bit.
       TABBY_OPTIM=muon         -> Muon(2D) + fused AdamW(rest).
       `fused=False` exists ONLY so the CPU acceptance test can run (fused needs CUDA)."""
    ps = [p for p in model.parameters() if p.requires_grad]
    if OPTIM != 'muon':
        return torch.optim.AdamW(ps, lr=lr, weight_decay=weight_decay, fused=fused)
    m2 = [p for p in ps if p.ndim == 2]
    rest = [p for p in ps if p.ndim != 2]
    return HybridMuonAdamW(m2, rest, lr=lr, weight_decay=weight_decay, fused=fused)

def apply_softcap(logits):
    """T9 stabilizer: logits -> c*tanh(logits/c). TABBY_SOFTCAP=0 (default) => identity, bit-exact."""
    c = SOFTCAP
    if c > 0:
        return c * torch.tanh(logits / c)
    return logits
