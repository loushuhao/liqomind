"""Model builder: assembles blocks from the configuration record and wires the router, the expert pool, the memory branch and the attention path."""
import importlib
import os
import sys
import torch
DIM = 768
LAYERS = 12
HEADS = 12
RING = int(os.environ.get('MX_RING', '1'))
FFN_H = {('iso', 'A0'): 392, ('iso', 'A1'): 392, ('iso', 'A2'): 280, ('iso', 'A3'): 280, ('het', 'A0'): 384, ('het', 'A1'): 384, ('het', 'A2'): 384, ('het', 'A3'): 937, ('het5', 'A0'): 384, ('het5', 'A1'): 384, ('het5', 'A2'): 376, ('het5', 'A3'): 937, ('dense', 'A0'): 392, ('dense', 'A1'): 392, ('dense', 'A2'): 280, ('dense', 'A3'): 280, ('wide', 'A0'): 392, ('wide', 'A1'): 392, ('wide', 'A2'): 290, ('wide', 'A3'): 290}
_ACTIVE = {'pool': 'iso'}

def _resolve_pool(pool):
    p = (pool or os.environ.get('MX_POOL', 'iso')).lower()
    if p not in ('iso', 'het', 'het5', 'dense', 'wide'):
        raise SystemExit('[MX] MX_POOL=%r unknown (iso|het|het5|dense|wide)' % p)
    return p

def current_pool():
    return _ACTIVE['pool']

def arm_tag(arm, pool, seq):
    """A2H-4096 style: H=heterogeneous core pool, I=homogeneous baseline."""
    return '%s%s-%d' % (arm, 'H' if pool == 'het' else 'I', seq)
ARM_ENV = {'A0': {'TABBY_READ': 'off'}, 'A1': {'TABBY_READ': 'mem', 'TABBY_N1': 'lock'}, 'A2': {'TABBY_READ': 'mem+win', 'TABBY_LOCALWIN': '512', 'TABBY_WIN_DA': '384'}, 'A3': {'TABBY_READ': 'mem', 'TABBY_N1': 'lock'}}
SHARED_ENV = {'TABBY_WKMASK': '1', 'TABBY_CHUNK': '128', 'TABBY_LOCK_K': '8', 'TABBY_COMPILE': '0', 'TABBY_GRADCKPT': '1'}
_CACHE = {}

def extra_from_env():
    raw = os.environ.get('MX_EXTRA', '').strip()
    if not raw:
        return {}
    out = {}
    for part in raw.split(','):
        part = part.strip()
        if not part:
            continue
        if '=' not in part:
            raise SystemExit('[MX] MX_EXTRA entry %r is not KEY=VALUE' % part)
        (k, v) = part.split('=', 1)
        (k, v) = (k.strip(), v.strip())
        if not k.startswith('TABBY_'):
            raise SystemExit('[MX] MX_EXTRA key %r must start with TABBY_ (it overrides the arm definition; geometry knobs are MX_RING/MX_CHUNK)' % k)
        out[k] = v
    return out

def apply_arm_env(arm, extra=None, pool=None):
    """Set the process environment for one arm.  Idempotent; must be called BEFORE make_tabby8."""
    if arm not in ARM_ENV:
        raise SystemExit('[MX] unknown arm %r (known: %s)' % (arm, '/'.join(sorted(ARM_ENV))))
    p = _resolve_pool(pool)
    _ACTIVE['pool'] = p
    env = {k: os.environ.get(k, v) for (k, v) in SHARED_ENV.items()}
    env['TABBY_CHUNK'] = str(os.environ.get('MX_CHUNK', env['TABBY_CHUNK']))
    _fh_ov = os.environ.get('TABBY_FFN_H_OVERRIDE')
    env['TABBY_FFN_H'] = str(int(_fh_ov)) if _fh_ov else str(FFN_H[p, arm])
    env.update(ARM_ENV[arm])
    _mx_ex = extra_from_env()
    if _mx_ex:
        env.update(_mx_ex)
    if extra:
        env.update({k: str(v) for (k, v) in extra.items()})
    os.environ.update(env)
    return env
_TRAIN_MOD = {'iso': 'tabby8_iso_train', 'het': 'tabby8_het_train', 'het5': 'tabby8_het_train', 'dense': 'tabby8_iso_train', 'wide': 'tabby8_iso_train'}

def _base_module(pool='iso'):
    key = 'base_' + pool
    if key not in _CACHE:
        m = importlib.import_module(_TRAIN_MOD[pool])
        _CACHE[key] = m
        if not hasattr(m, '_MX_ORIG_V492'):
            m._MX_ORIG_V492 = m.V492Model
        _CACHE['orig_' + pool] = m._MX_ORIG_V492
    return (_CACHE[key], _CACHE['orig_' + pool])

def wire(arm, layers=LAYERS, pool=None, ring=RING, extra_env=None):
    p = _resolve_pool(pool)
    apply_arm_env(arm, extra_env, pool=p)
    (base, orig) = _base_module(p)
    pm = importlib.import_module('tabby8_pool_mx')
    _pos_on = bool(int(os.environ.get('TABBY_POS_ON', '0')))
    _phase_on = bool(int(os.environ.get('TABBY_PHASE', '0')))
    wrapped = pm.make_tabby8(orig, pool_kind=p, ring=ring, gram=True, layers=layers, dyn_iso=True, tree_full=False, phase_on=_phase_on, skip_gate=False, pos_on=_pos_on)
    base.V492Model = wrapped
    _CACHE['wrapped'] = wrapped
    print('[MX-WIRE] trainer_module=%s  pool_kind=%s  (recorded because a wrong trainer/pool pairing is otherwise invisible in the logs)' % (base.__name__, p), flush=True)
    return (base, wrapped)

def declare_pool_classes(model):
    """Print the ACTUAL classes in block 0's pool.

    WHY: there are TWO heterogenous pools in this project and they are DIFFERENT ARCHITECTURES:
        tabby8_het_train.py:511  -> HWindow/HLinear2/HFFN2/HGLU2/HId2   (HWindow is multi-head local
                                    window ATTENTION with learnable relpos)
        tabby8_pool.py / pool_mx -> ExGLU/ExFFN/ExId/ExWin/ExLin        (ExWin is a chunked causal
                                    MEAN + 2-layer MLP, no attention at all)
    A parameter count cannot tell them apart from the outside, and neither can any banner.  Printing
    the class names is the only cheap way to know which architecture a run actually built.
    """
    try:
        blk = model.blocks[0]
        names = [type(u).__name__ for u in blk.pool]
        print('[MX-POOL] block0 pool classes = %s' % ','.join(names), flush=True)
        return names
    except Exception as e:
        print('[MX-POOL] could not introspect the pool: %s' % e, flush=True)
        return None

def construct(dim=DIM, layers=LAYERS, heads=HEADS, vocab=50257, cls=None, pool='iso'):
    (base, orig) = _base_module(pool)
    cls = cls or _CACHE.get('wrapped') or base.V492Model
    m = cls(vocab_size=vocab, dim=dim, num_heads=heads, num_experts=base.N_EXPERTS, kraus_rank=base.KRAUS_RANK, ricci_eta=base.ETA, lr_metric=0.01, bridge_coeff=5.0, grad_saturation=True, entropy_lipschitz=True, init_mode='v45_tf0')
    if not _CACHE.get('_pool_declared'):
        _CACHE['_pool_declared'] = True
        declare_pool_classes(m)
    return m

def param_report(model):
    total = sum((p.numel() for p in model.parameters()))
    return (total, 100.0 * (total - 124439808) / 124439808)

def active_report(model, seq=512, batch=2, dim=DIM, heads=HEADS):
    """Count parameters that actually receive a gradient -- the honest 'live' size of an arm.

    A0 bypasses the cascade read, so its TOTAL stays at the shared size (the parameters remain in the
    state_dict, which the caliber gate needs) while its ACTIVE count drops.  Both numbers are
    reported for every arm instead of only the flattering one.
    """
    was = model.training
    model.train()
    dev = next(model.parameters()).device
    ids = torch.randint(0, 50257, (batch, seq), device=dev)
    out = model(ids, tau=0.5, sigma_val=torch.tensor(0.0, device=dev), quantum_sigma=torch.tensor(0.0, device=dev))
    loss = torch.nn.functional.cross_entropy(out[0].reshape(-1, out[0].shape[-1]), ids.reshape(-1))
    loss.backward()
    live = sum((p.numel() for p in model.parameters() if p.grad is not None))
    model.zero_grad(set_to_none=True)
    if not was:
        model.eval()
    return (live, sum((p.numel() for p in model.parameters())))
if __name__ == '__main__':
    arm = sys.argv[1] if len(sys.argv) > 1 else 'A1'
    seq = int(sys.argv[2]) if len(sys.argv) > 2 else 512
    wire(arm)
    m = construct().cuda()
    (t, d) = param_report(m)
    print('[MX-BUILD] arm=%s total=%d diff_vs_gpt2=%+.4f%%' % (arm, t, d))
    print('[MX-BUILD] live=%d' % active_report(m, seq=seq)[0])
