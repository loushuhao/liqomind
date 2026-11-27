"""Entry point: reads the configuration, builds the model, runs evaluation or training, and writes the per-1k evaluation and metrics records."""
import argparse
import importlib
import math
import os
import sys
import time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import torch
import os as _os_det
if _os_det.environ.get('TABBY_DET_ALGO') == '1':
    try:
        import torch as _tz_det
        _os_det.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')
        _tz_det.use_deterministic_algorithms(True, warn_only=True)
        _tz_det.backends.cudnn.deterministic = True
        _tz_det.backends.cudnn.benchmark = False
        print('[DET-ALGO] 已开启确定性算法（warn_only=True）', flush=True)
    except Exception as _e_det:
        print('[DET-ALGO] 开启失败 %r' % _e_det, flush=True)
import mx_build
import mx_wsd
BATCH = int(os.environ.get('MX_BATCH', '4'))
SEED = int(os.environ.get('MX_SEED', '42'))
PEAK = float(os.environ.get('MX_PEAK', '3e-4'))
ETA_MIN = float(os.environ.get('MX_ETA_MIN', '1e-5'))
DECAY_FRAC = float(os.environ.get('MX_DECAY_FRAC', '0.10'))
WD = float(os.environ.get('MX_WD', '0.1'))
BETAS = (float(os.environ.get('MX_BETA1', '0.9')), float(os.environ.get('MX_BETA2', '0.95')))
CLIP = float(os.environ.get('MX_CLIP', '1.0'))
WARM_TOKENS = int(os.environ.get('MX_WARM_TOKENS', '1024000'))
SEQ = int(os.environ.get('MX_SEQ', '512'))
ARM = os.environ.get('MX_ARM', 'A1').upper()
POOL = os.environ.get('MX_POOL', 'iso').lower()
if POOL not in ('iso', 'het', 'het5', 'dense', 'wide'):
    raise SystemExit('[MX] MX_POOL=%r unknown (iso|het|het5|dense|wide)' % POOL)
TAGNAME = mx_build.arm_tag(ARM, POOL, SEQ)
DATA_DIR = os.environ.get('MX_DATA_DIR', 'data/matrix124m_82M')
OUT = os.environ.get('MX_OUT', 'runs/matrix/%s' % TAGNAME)
BUDGET = int(os.environ.get('MX_BUDGET', '81985536'))
STEPS = int(os.environ.get('MX_STEPS', '0')) or BUDGET // (BATCH * SEQ)
LAYERS = int(os.environ.get('MX_LAYERS', str(mx_build.LAYERS)))
DIM = int(os.environ.get('MX_DIM', str(mx_build.DIM)))
HEADS = int(os.environ.get('MX_HEADS', str(mx_build.HEADS)))
MILESTONE_TOKENS = [int(x) for x in os.environ.get('MX_EVAL_TOKENS', '5000000,10000000,20000000,40000000,60000000').split(',') if x.strip()]
MILESTONE_TOKENS.append(STEPS * BATCH * SEQ)
MILESTONE_STEPS = sorted({max(1, min(STEPS, -(-t // (BATCH * SEQ)))) for t in MILESTONE_TOKENS})
CALIBER_FILES = ('mx_build.py', 'tabby_matrix_run.py', 'tabby8_pool_mx.py', 'cascade_memory_fast.py', 'local_softmax.py', 'tabby8_iso_train.py', 'tabby8_het_train.py')

def _fmd5(path):
    import hashlib
    try:
        h = hashlib.md5()
        with open(path, 'rb') as f:
            for c in iter(lambda : f.read(1 << 20), b''):
                h.update(c)
        return h.hexdigest()[:12]
    except Exception:
        return None

def _n2_effective():
    try:
        _c = __import__('cascade_memory_fast')
        return dict(requested=os.environ.get('TABBY_N2'), mode=getattr(_c, 'N2_MODE', None), w=bool(getattr(_c, 'N2_W', False)), c=bool(getattr(_c, 'N2_C', False)), d=bool(getattr(_c, 'N2_D', False)), module_file=getattr(_c, '__file__', None))
    except Exception as _e:
        return dict(requested=os.environ.get('TABBY_N2'), module_file=None, error='%s: %s' % (type(_e).__name__, _e))

def write_caliber(out_dir, extra=None):
    """Write <out_dir>/caliber.json atomically, then echo it into the log as one line."""
    import json as _json
    _here = os.path.dirname(os.path.abspath(__file__))
    try:
        argv = [a for a in open('/proc/self/cmdline', 'rb').read().decode('utf-8', 'replace').split('\x00') if a]
    except Exception:
        argv = list(sys.argv)
    rec = dict(tag=TAGNAME, arm=ARM, pool=POOL, seq=SEQ, batch=BATCH, steps=STEPS, tokens=STEPS * BATCH * SEQ, dim=DIM, layers=LAYERS, heads=HEADS, ring=os.environ.get('MX_RING', str(mx_build.RING)), chunk=os.environ.get('TABBY_CHUNK'), localwin=os.environ.get('TABBY_LOCALWIN'), win_da=os.environ.get('TABBY_WIN_DA'), route_mask=os.environ.get('TABBY_ROUTE_MASK', '0'), read=os.environ.get('TABBY_READ'), lock_k=os.environ.get('TABBY_LOCK_K'), n1=os.environ.get('TABBY_N1'), n2=_n2_effective(), wkmask=os.environ.get('TABBY_WKMASK'), gradckpt=os.environ.get('TABBY_GRADCKPT'), ffn_h=os.environ.get('TABBY_FFN_H'), mx_extra=os.environ.get('MX_EXTRA'), mx_chunk=os.environ.get('MX_CHUNK'), seed=SEED, peak=PEAK, eta_min=ETA_MIN, warm_tokens=WARM_TOKENS, decay_frac=DECAY_FRAC, wd=WD, clip=CLIP, cmd=' '.join(argv), code={f: _fmd5(os.path.join(_here, f)) for f in CALIBER_FILES}, written_at=__import__('time').strftime('%Y-%m-%d %H:%M:%S'), source='effective env at trainer startup, after mx_build.apply_arm_env')
    if extra:
        rec.update(extra)
    os.makedirs(out_dir, exist_ok=True)
    tmp = os.path.join(out_dir, '.caliber.json.tmp')
    with open(tmp, 'w') as f:
        _json.dump(rec, f, indent=1, sort_keys=True)
    os.replace(tmp, os.path.join(out_dir, 'caliber.json'))
    print('[CALIBER-JSON] ' + _json.dumps(rec, sort_keys=True), flush=True)
    return rec

class _AtSteps(object):
    """`step % X == 0` triggers the trainer's eval/save blocks.  The trainer's hook is a modulo, and
    the milestones (5M/10M/20M/40M/60M/82M tokens) are NOT evenly spaced, so no integer interval can
    express them.  Returning a sentinel whose __rmod__ answers the question keeps the trainer
    byte-identical while evaluating exactly at the control's steps.

    Verified after the run: MX_CHECK_EVAL.py asserts the eval rows' step numbers equal
    MILESTONE_STEPS -- a clever hook that is never checked is a silent failure."""

    def __init__(self, steps, *, only=False):
        self.steps = set(steps)
        self.only = only

    def __rmod__(self, other):
        if self.only:
            return 0 if int(other) == int(other) else 1
        return 0 if int(other) in self.steps else 1

def main():
    t0 = time.time()
    os.makedirs(OUT, exist_ok=True)
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    torch.cuda.manual_seed_all(SEED)
    if not os.path.isdir(DATA_DIR):
        raise SystemExit('[MX] corpus dir missing: %s' % DATA_DIR)
    train_npy = os.path.join(DATA_DIR, 'train_%d.npy' % SEQ)
    val_npy = os.path.join(DATA_DIR, 'val_%d.npy' % SEQ)
    rows = np.load(train_npy, mmap_mode='r').shape[0]
    if rows < STEPS * BATCH:
        raise SystemExit('[MX] corpus too small: rows(%d) < steps*batch(%d) -- would repeat data' % (rows, STEPS * BATCH))
    (base, wrapped) = mx_build.wire(ARM, layers=LAYERS, pool=POOL)
    arm_env = {k: v for (k, v) in os.environ.items() if k.startswith('TABBY_')}
    warm_steps = mx_wsd.warm_steps_for(SEQ, BATCH, WARM_TOKENS)
    if warm_steps != max(int(round(WARM_TOKENS / (BATCH * SEQ))), 1):
        raise SystemExit('[MX] warmup arithmetic disagrees with mx_wsd')

    class MatrixWSD(torch.optim.lr_scheduler.LRScheduler):

        def __init__(self, optimizer, T_max, eta_min=0.0, last_epoch=-1):
            (self.T_max, self.eta_min) = (int(T_max), float(eta_min))
            super(MatrixWSD, self).__init__(optimizer, last_epoch)

        def get_lr(self):
            return [mx_wsd.wsd_lr(self.last_epoch, self.T_max, b, self.eta_min, warm_steps, DECAY_FRAC) for b in self.base_lrs]

        def get_last_lr(self):
            return self.get_lr()
    torch.optim.lr_scheduler.CosineAnnealingLR = MatrixWSD
    import muon
    _orig_bo = muon.build_optimizer

    def _mx_bo(model, lr, weight_decay=0.01, fused=True):
        ps = [p for p in model.parameters() if p.requires_grad]
        return torch.optim.AdamW(ps, lr=lr, weight_decay=WD, betas=BETAS, fused=True)
    muon.build_optimizer = _mx_bo
    val_rows = int(np.load(val_npy, mmap_mode='r').shape[0])

    def md5(p):
        import hashlib
        h = hashlib.md5()
        with open(p, 'rb') as f:
            for c in iter(lambda : f.read(1 << 20), b''):
                h.update(c)
        return h.hexdigest()
    cfg = dict(model='tabby-matrix', arm=ARM, pool=POOL, pool_role='core-liquid-routing' if POOL == 'het' else 'homogeneous-baseline', ring=mx_build.RING, dim=DIM, layers=LAYERS, heads=HEADS, seq=SEQ, batch=BATCH, steps=STEPS, tokens=STEPS * BATCH * SEQ, schedule='WSD', peak=PEAK, eta_min=ETA_MIN, warm_tokens=WARM_TOKENS, warm_steps=warm_steps, decay_frac=DECAY_FRAC, wd=WD, betas='%g/%g' % BETAS, clip=CLIP, seed=SEED, precision='fp32', optim='AdamW(fused)', compile=os.environ.get('TABBY_COMPILE', '0'), ffn_h=os.environ.get('TABBY_FFN_H', '-'), data_md5=md5(train_npy), data_rows=int(rows), val_md5=md5(val_npy), val_rows=val_rows, tag=TAGNAME, eval_steps=','.join((str(s) for s in MILESTONE_STEPS)))
    print('[CONFIG-ENV] ' + ' '.join(('%s=%s' % (k, v) for (k, v) in cfg.items())), flush=True)
    print('[CONFIG-PATH] data=%s val=%s out=%s' % (train_npy, val_npy, OUT), flush=True)
    print('[CALIBER-ENV] ' + ' '.join(('%s=%s' % (k, arm_env[k]) for k in sorted(arm_env))), flush=True)
    print('[CALIBER-ENV] wsd=matrix(copy of gpt2_matrix.wsd_lr) betas=%g/%g wd=%s optimizer=AdamW(fused) warm_steps=%d eval_steps=%s' % (BETAS[0], BETAS[1], WD, warm_steps, MILESTONE_STEPS), flush=True)
    write_caliber(OUT)
    args = argparse.Namespace(steps=STEPS, batch_size=BATCH, seq_len=SEQ, dim=DIM, num_heads=HEADS, num_experts=base.N_EXPERTS, kraus_rank=base.KRAUS_RANK, lr=PEAK, warmup=warm_steps, min_lr=ETA_MIN, kraus_weight_init=0.1, kraus_fixed_until=200, terminate_threshold=1.0, ricci_eta=base.ETA, lr_metric=0.01, bridge_coeff=5.0, log_interval=200, eval_interval=_AtSteps(MILESTONE_STEPS), eval_batch=int(os.environ.get('MX_EVAL_BATCH', '8')), eval_rows=max(val_rows, 1024), val_data_path=val_npy, allpoint_interval=10 ** 9, save_interval=int(os.environ.get('MX_SAVE_INTERVAL', 10 ** 9)), clip_norm=CLIP, grad_saturation=True, entropy_lipschitz=True, data_path=train_npy, out_dir=OUT, init_metric='v45_tf0', force=os.environ.get('MX_FORCE', '1') == '1', extend=False)
    print('[MX] arm=%s seq=%d steps=%d warm_steps=%d milestones=%s' % (ARM, SEQ, STEPS, warm_steps, MILESTONE_STEPS), flush=True)

    def _reset_lib_state(_m):
        _n = 0
        for _md in _m.modules():
            if hasattr(_md, 'reset_p3r'):
                _md.reset_p3r()
                _n += 1
        return _n

    def _snap_lib_state(_m):
        _s = []
        for _md in _m.modules():
            if hasattr(_md, 'p3r_n'):
                _ids_now = getattr(_md, 'p3r_ids', None)
                if _ids_now is not None and os.environ.get('TABBY_SNAP_CHEAP', '0') == '1':
                    _ids_now = _ids_now[:int(getattr(_md, 'p3r_n', 0))]
                _s.append((_md, None if _ids_now is None else _ids_now.clone(), None, int(_md.p3r_i0), int(_md.p3r_n), int(_md.p3r_prev_end), int(getattr(_md, 'p3r_i0_win', 0)), dict(getattr(_md, 'p3r_stage', {}) or {}), int(getattr(_md, 'p3r_evicted', 0)), int(getattr(_md, 'p3r_stage_miss', 0))))
        if os.environ.get('TABBY_SNAP_F6', '1') == '1':
            try:
                import builtins as _bid
                _sd = getattr(_bid, '__dsh_f6_state__', None)
                _has = isinstance(_sd, dict)
                _ent = _sd.get('ent') if _has else None
                _sh = str(tuple(_ent.shape)) if hasattr(_ent, 'shape') else '-'
                print('[F6-SNAP-CHK] dict=' + str(_has) + ' ent存在=' + str(_ent is not None) + ' shape=' + _sh, flush=True)
            except Exception as _e:
                print('[F6-SNAP-CHK] err %r' % _e, flush=True)
            try:
                import builtins as _bi_f6
                _st_f6 = getattr(_bi_f6, '__dsh_f6_state__', None)
                if isinstance(_st_f6, dict) and torch.is_tensor(_st_f6.get('ent')):
                    _s.append(('__F6__', _st_f6['ent'].clone()))
            except Exception:
                pass
        return _s

    def _snap_dyn_cache():
        try:
            import tabby8_pool_mx as _T8
            _c = _T8.__dict__.get('_DYN_XCACHE', {})
            return {k: v.clone() if hasattr(v, 'clone') else v for (k, v) in _c.items()}
        except Exception:
            return None

    def _restore_dyn_cache(_c):
        try:
            import tabby8_pool_mx as _T8
            if _c is None:
                _T8.__dict__.pop('_DYN_XCACHE', None)
            else:
                _T8.__dict__['_DYN_XCACHE'] = {k: v.clone() if hasattr(v, 'clone') else v for (k, v) in _c.items()}
        except Exception:
            pass

    def _restore_lib_state(_s):
        for _it in _s:
            if isinstance(_it, tuple) and len(_it) == 2 and (_it[0] == '__F6__'):
                try:
                    import builtins as _bi_f6r
                    _str = getattr(_bi_f6r, '__dsh_f6_state__', None)
                    if isinstance(_str, dict):
                        _str['ent'] = _it[1].clone()
                except Exception:
                    pass
                continue
            (_md, _ids, _x, _i0, _n, _pe, _i0w, _stg, _ev, _ms) = _it
            if _ids is not None and getattr(_md, 'p3r_ids', None) is not None:
                if os.environ.get('TABBY_SNAP_CHEAP', '0') == '1' and _ids.shape[0] < _md.p3r_ids.shape[0]:
                    _md.p3r_ids[:_ids.shape[0]].copy_(_ids)
                else:
                    _md.p3r_ids.copy_(_ids)
            if os.environ.get('TABBY_STAGE_CLEAR') == '1':
                try:
                    _md.p3r_stage = {}
                except Exception:
                    pass
            if os.environ.get('TABBY_NO_CURSOR_RESTORE') == '1':
                (_md.p3r_i0, _md.p3r_n, _md.p3r_prev_end) = (_i0, _n, _pe)
            else:
                (_md.p3r_i0, _md.p3r_n, _md.p3r_prev_end, _md.p3r_i0_win) = (_i0, _n, _pe, _i0w)
            if os.environ.get('TABBY_CLEAR_LMENT') == '1':
                for _mm in _md.modules() if hasattr(_md, 'modules') else []:
                    try:
                        _mm._lm_ent_prev = None
                    except Exception:
                        pass
                try:
                    _md._lm_ent_prev = None
                except Exception:
                    pass
            if os.environ.get('TABBY_CLEAR_FARMASK') == '1':
                try:
                    _md._p3r_far_mask = None
                except Exception:
                    pass
            try:
                _md.p3r_stage = dict(_stg) if isinstance(_stg, dict) else {}
            except Exception:
                pass
            try:
                _md.p3r_stage_miss = _ms
                _md.p3r_evicted = _ev
            except Exception:
                pass
            _md.p3r_stage = dict(_stg)
            (_md.p3r_evicted, _md.p3r_stage_miss) = (_ev, _ms)
        return len(_s)

    def _preflight(seq_len, dim, heads, layers, seed, draws=None):
        """Strict causality at the initialisation the arm will ACTUALLY train.

        The defect this catches is init-dependent (A1/A2 leaked at some seeds and not others, and the
        leak did not track T), so testing the gate's own random model proves nothing about the arm.
        Same seed, same construction order, same T, same pool -- and several INDEPENDENT random
        token draws, because a leak can also be data-dependent (a masked slot is only read when the
        scores happen to select it), which a single draw can miss.
        """
        import time as _t
        t = _t.time()
        draws = draws if draws is not None else int(os.environ.get('MX_PREFLIGHT_DRAWS', '3'))
        torch.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        m = base.V492Model(vocab_size=50257, dim=dim, num_heads=heads, num_experts=base.N_EXPERTS, kraus_rank=base.KRAUS_RANK, ricci_eta=base.ETA, lr_metric=0.01, bridge_coeff=5.0, grad_saturation=True, entropy_lipschitz=True, init_mode='v45_tf0').cuda().eval()
        (worst, where, wd) = (0.0, None, None)
        worst_route = 0.0
        tol = float(os.environ.get('TABBY_CAUSAL_TOL', '0'))
        z = torch.tensor(0.0).cuda()
        with torch.no_grad():
            _warm = int(os.environ.get('MX_PREFLIGHT_WARM', '8'))
            for _wk in range(_warm):
                torch.manual_seed(seed + 31337 + 104729 * _wk)
                _wx = torch.randint(0, 50257, (1, seq_len), device=next(m.parameters()).device)
                m(_wx, tau=0.5, sigma_val=z, quantum_sigma=z)
            for k in range(draws):
                torch.manual_seed(seed + 1000 + 7919 * k)
                x = torch.randint(0, 50257, (1, seq_len)).cuda()
                _snap = _snap_lib_state(m)
                _PROBE = os.environ.get('TABBY_LAYER_PROBE') == '1'
                _PROBE_PCUT = [0]
                _hv = []
                _fps = {}
                _hooks = []
                if _PROBE:

                    def _mk_hook(_name):

                        def _hk(_mod, _inp, _out):
                            try:
                                _t = _out[0] if isinstance(_out, (tuple, list)) else _out
                                if torch.is_tensor(_t) and _t.dim() >= 2:
                                    _sl = _t.detach().float()
                                    _pv = _PROBE_PCUT[0]
                                    _fps[_name] = _sl.reshape(_sl.shape[0], _sl.shape[1], -1)[:, :_pv].sum().item()
                            except Exception:
                                pass
                        return _hk
                    for (_n, _mod) in m.named_modules():
                        if _n:
                            _hooks.append(_mod.register_forward_hook(_mk_hook(_n)))
                try:
                    import tabby8_pool_mx as _T8s
                    _T8s.__dict__['_DYN_SEQ_ID'] = ('causal', _t.time())
                except Exception:
                    pass
                o0 = m(x, tau=0.5, sigma_val=z, quantum_sigma=z)
                if os.environ.get('TABBY_TWOFWD') == '1':
                    _restore_lib_state(_snap)
                    _o0b = m(x, tau=0.5, sigma_val=z, quantum_sigma=z)
                    _y1 = o0[0].detach().float()
                    _y2 = _o0b[0].detach().float()
                    _dd = (_y2 - _y1).abs().amax().item()
                    _nz = int(((_y2 - _y1).abs().amax(dim=-1) > 1e-09).sum().item())
                    print('[TWOFWD] 同一个 x 跑两次 ⇒ maxdiff=%.6e ｜ 有差异的位置数=%d/%d' % (_dd, _nz, _y1.shape[1]), flush=True)
                    _restore_lib_state(_snap)
                _fps0 = dict(_fps)
                if _PROBE:
                    for _h in _hooks:
                        _h.remove()
                    _hooks = []
                if os.environ.get('TABBY_SNAP_BASE', '0') == '1':
                    _restore_lib_state(_snap)
                o0 = m(x, tau=0.5, sigma_val=z, quantum_sigma=z)
                y0 = o0[0]
                w0 = o0[1] if len(o0) > 1 else None
                for p in sorted({seq_len // 8, seq_len // 4, seq_len // 2, 3 * seq_len // 4, seq_len - 1}):
                    if p <= 0:
                        continue
                    x2 = x.clone()
                    x2[0, p] = (int(x[0, p]) + 977 * (k + 1)) % 50257
                    if os.environ.get('TABBY_NONDET_TEST') == '1':
                        x2 = x.clone()
                    _restore_lib_state(_snap)
                    if os.environ.get('TABBY_FULL_RESET') == '1':
                        try:
                            import cascade_memory_fast as _cmf
                            _g = _cmf._P3R_G
                            if _g.get('ids') is not None:
                                _g['ids'].zero_()
                            _g['i0'] = 0
                            _g['n'] = 0
                            _g['evicted'] = 0
                            if _g.get('last_pos') is not None:
                                _g['last_pos'].fill_(-1)
                            for _md in m.modules():
                                if hasattr(_md, 'reset_p3r'):
                                    _md.reset_p3r()
                                for _a in ('_lm_ent_prev', '_p3r_far_mask', '_probe_pidx_bad'):
                                    if hasattr(_md, _a):
                                        try:
                                            setattr(_md, _a, None)
                                        except Exception:
                                            pass
                            torch.cuda.empty_cache()
                        except Exception as _e:
                            print('[FULL-RESET] 失败 %r' % _e, flush=True)
                    if _PROBE:
                        _PROBE_PCUT[0] = int(p)
                        _fps = {}
                        _h0 = []

                        def _mk_h0(_nm):

                            def _hk0(_mod, _inp, _out):
                                try:
                                    _t = _out[0] if isinstance(_out, (tuple, list)) else _out
                                    if torch.is_tensor(_t) and _t.dim() >= 2:
                                        _sl = _t.detach().float()
                                        _fps[_nm] = _sl.reshape(_sl.shape[0], _sl.shape[1], -1)[:, :int(p)].sum().item()
                                except Exception:
                                    pass
                            return _hk0
                        for (_n, _mod) in m.named_modules():
                            if _n:
                                _h0.append(_mod.register_forward_hook(_mk_h0(_n)))
                        _restore_lib_state(_snap)
                        _o0b = m(x, tau=0.5, sigma_val=z, quantum_sigma=z)
                        for _h in _h0:
                            _h.remove()
                        _fps0 = dict(_fps)
                        _restore_lib_state(_snap)
                        _fps = {}
                        if os.environ.get('TABBY_POS_PROBE') == '1' and len(_hv) == 0:
                            _hv.append(_o0b[0].detach().float() if torch.is_tensor(_o0b) else None)

                        def _mk_hook2(_nm):

                            def _hk2(_mod, _inp, _out):
                                try:
                                    _t = _out[0] if isinstance(_out, (tuple, list)) else _out
                                    if torch.is_tensor(_t):
                                        _fps[_nm] = _t.detach().float().sum().item()
                                except Exception:
                                    pass
                            return _hk2
                        for (_n, _mod) in m.named_modules():
                            if _n:
                                _hooks.append(_mod.register_forward_hook(_mk_hook2(_n)))
                    try:
                        import tabby8_pool_mx as _T8s
                        _T8s.__dict__['_DYN_SEQ_ID'] = ('causal', _t.time())
                    except Exception:
                        pass
                    o2 = m(x2, tau=0.5, sigma_val=z, quantum_sigma=z)
                    if os.environ.get('TABBY_SEP2') == '1':

                        def _run(_xx, _seed=None):
                            _restore_lib_state(_snap)
                            if _seed is not None:
                                torch.manual_seed(_seed)
                                torch.cuda.manual_seed_all(_seed)
                            _oo = m(_xx, tau=0.5, sigma_val=z, quantum_sigma=z)
                            return _oo[0].detach().float()[:, :p]

                        def _dump(_mm):
                            _d = {}
                            for (_n, _mod) in _mm.named_modules():
                                for (_k, _v) in vars(_mod).items():
                                    if _k.startswith('_'):
                                        continue
                                    try:
                                        if torch.is_tensor(_v):
                                            _d[_n + '.' + _k] = float(_v.detach().float().sum().item())
                                        elif isinstance(_v, (int, float, bool)) or _v is None:
                                            _d[_n + '.' + _k] = _v
                                    except Exception:
                                        pass
                            return _d
                        _st0 = _dump(m)
                        _c1 = _run(x2)
                        _st1 = _dump(m)
                        _chg = [k for k in _st0 if _st0.get(k) != _st1.get(k)]
                        print('[STATE-DIFF] 变了的状态属性数=%d' % len(_chg), flush=True)
                        for _k in _chg[:18]:
                            print('[STATE-DIFF]   %-58s %r -> %r' % (_k, _st0.get(_k), _st1.get(_k)), flush=True)
                        _c2 = _run(x2)
                        _s1 = _run(x.clone())
                        _s2 = _run(x.clone())
                        _y0p = o0[0].detach().float()[:, :p]
                        _d_c1 = (_c1 - _y0p).abs().amax().item()
                        _d_s1 = (_s1 - _y0p).abs().amax().item()
                        _noise = max((_c1 - _c2).abs().amax().item(), (_s1 - _s2).abs().amax().item())
                        _r1 = _run(x2, _seed=12345)
                        _r2 = _run(x2, _seed=12345)
                        _noise_seed = (_r1 - _r2).abs().amax().item()
                        print('[RNG-TEST] 不固定seed噪声=%.4e ｜ 固定seed噪声=%.4e' % (_noise, _noise_seed), flush=True)
                        print('[SEP2] p=%-5d 改Δ=%.4e 不改Δ=%.4e ｜ 噪声底=%.4e ｜ 真泄漏=%.4e' % (int(p), _d_c1, _d_s1, _noise, abs(_d_c1 - _d_s1)), flush=True)
                        _restore_lib_state(_snap)
                    if os.environ.get('TABBY_SEP_LEAK') == '1':
                        _restore_lib_state(_snap)
                        _o3 = m(x.clone(), tau=0.5, sigma_val=z, quantum_sigma=z)
                        _ya = o2[0].detach().float()[:, :p]
                        _yb = _o3[0].detach().float()[:, :p]
                        _y0p = o0[0].detach().float()[:, :p]
                        _d_chg = (_ya - _y0p).abs().amax().item()
                        _d_same = (_yb - _y0p).abs().amax().item()
                        print('[SEP-LEAK] p=%-5d 改tokenΔ=%.6e ｜ 不改Δ=%.6e ｜ 真泄漏=%.6e' % (int(p), _d_chg, _d_same, abs(_d_chg - _d_same)), flush=True)
                        _restore_lib_state(_snap)
                        o2 = _o3
                    if _PROBE:
                        for _h in _hooks:
                            _h.remove()
                        _hooks = []
                        if os.environ.get('TABBY_POS_PROBE') == '1' and _hv and (_hv[0] is not None):
                            _y2f = o2[0].detach().float() if torch.is_tensor(o2) else None
                            if _y2f is not None:
                                _dif = (_y2f[0] - _hv[0][0]).abs().amax(dim=-1)
                                _nz = torch.nonzero(_dif > 1e-09).reshape(-1)
                                print('[POS-PROBE] p=%d ｜ 输出差异位置数=%d ｜ 最小位置=%s ｜ 最大位置=%s' % (int(p), int(_nz.numel()), int(_nz.min()) if _nz.numel() else -1, int(_nz.max()) if _nz.numel() else -1), flush=True)
                                if _nz.numel():
                                    _lt = (_nz < int(p)).sum().item()
                                    print('[POS-PROBE]   其中 < p 的（= 过去被影响）= %d' % _lt, flush=True)
                        _bad = [(k, abs(_fps.get(k, 0.0) - _fps0.get(k, 0.0))) for k in _fps0 if abs(_fps.get(k, 0.0) - _fps0.get(k, 0.0)) > 1e-06]
                        _order = {k: i for (i, k) in enumerate(_fps0.keys())}
                        _bad.sort(key=lambda q: _order.get(q[0], 1 << 30))
                        print('[LAYER-PROBE] 差异模块=%d/%d ｜ top12:' % (len(_bad), len(_fps0)), flush=True)
                        for (_k, _d) in _bad[:12]:
                            print('[LAYER-PROBE]   %-56s Δ=%.6e' % (_k, _d), flush=True)
                        _PROBE = False
                    y2 = o2[0]
                    if os.environ.get('TABBY_CAUSAL_SUB', '1') == '1':
                        _restore_lib_state(_snap)
                        try:
                            import tabby8_pool_mx as _T8s
                            _T8s.__dict__['_DYN_SEQ_ID'] = ('causal', _t.time())
                        except Exception:
                            pass
                        _o3s = m(x.clone(), tau=0.5, sigma_val=z, quantum_sigma=z)
                        _restore_lib_state(_snap)
                        _ya_s = o2[0].detach().float()[:, :p]
                        _yb_s = _o3s[0].detach().float()[:, :p]
                        _y0_s = y0.detach().float()[:, :p]
                        _dchg = float((_ya_s - _y0_s).abs().max().item())
                        _dsame = float((_yb_s - _y0_s).abs().max().item())
                        d = abs(_dchg - _dsame)
                    else:
                        d = float((y2[:, :p] - y0[:, :p]).abs().max().item())
                    if w0 is not None and len(o2) > 1 and (o2[1] is not None):
                        worst_route = max(worst_route, float((o2[1][:, :p] - w0[:, :p]).abs().max().item()))
                    if d > worst:
                        (worst, where, wd) = (d, p, k)
        del m
        torch.cuda.empty_cache()
        _verdict = 'CLEAN' if worst == 0.0 else 'TOLERATED(声明容差)' if worst <= tol else '*** LEAK ***'
        print('[PREFLIGHT-CAUSALITY] arm=%s pool=%s T=%d seed=%d draws=%d past_maxdiff=%.6e route_past_maxdiff=%.6e tol=%.1e worst_at=(p=%s,draw=%s)  %s (%.1fs) [TOPK=%s/%s]' % (ARM, POOL, seq_len, seed, draws, worst, worst_route, tol, where, wd, _verdict, _t.time() - t, os.environ.get('TABBY_TOPK', '0'), os.environ.get('TABBY_TOPK_MODE', 'mask')), flush=True)
        return worst

    def _param_line(seq_len, dim, heads, layers, seed):
        try:
            import tabby8_pool_mx as _T8p
            _T8p.__dict__.setdefault('_DYN_DISABLED', [False])[0] = True
            _T8p.__dict__.pop('_DYN_XCACHE', None)
        except Exception:
            pass
        torch.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        m = base.V492Model(vocab_size=50257, dim=dim, num_heads=heads, num_experts=base.N_EXPERTS, kraus_rank=base.KRAUS_RANK, ricci_eta=base.ETA, lr_metric=0.01, bridge_coeff=5.0, grad_saturation=True, entropy_lipschitz=True, init_mode='v45_tf0').cuda()
        total = sum((p.numel() for p in m.parameters()))
        dev = next(m.parameters()).device
        m.train()
        ids = torch.randint(0, 50257, (2, min(seq_len, 512)), device=dev)
        o = m(ids, tau=0.5, sigma_val=torch.tensor(0.0, device=dev), quantum_sigma=torch.tensor(0.0, device=dev))
        torch.nn.functional.cross_entropy(o[0].reshape(-1, o[0].shape[-1]), ids.reshape(-1)).backward()
        live = sum((p.numel() for p in m.parameters() if p.grad is not None))
        print('[params] arm=%s pool=%s total=%d live=%d (%.1f%%)  vs gpt2 124439808: %+.4f%%' % (ARM, POOL, total, live, 100.0 * live / total, 100.0 * (total - 124439808) / 124439808), flush=True)
        _g = {}
        try:
            _b = m.blocks[0]
            _g['ring_model'] = int(getattr(_b.mem, 'ring', -1))
            _g['chunk_model'] = int(getattr(_b.mem, 'chunk', -1))
            _w = getattr(_b, 'mx_win', None)
            _g['localwin_model'] = int(getattr(_w, 'win', -1)) if _w is not None else None
            _g['read_model'] = getattr(_b, 'mx_read', None)
            import cascade_memory_fast as _cmf
            _g['route_mask_effective'] = int(getattr(_cmf, 'ROUTE_MASK', -1))
        except Exception as _e:
            _g['geom_error'] = '%s: %s' % (type(_e).__name__, _e)
        _rec = write_caliber(OUT, extra=dict(total_params=total, live_params=live, **_g))
        _want_ring = os.environ.get('MX_RING', '1')
        if _g.get('ring_model') is not None and str(_g['ring_model']) != str(_want_ring):
            print('[CALIBER] *** RING MISMATCH: MX_RING=%s but the model has ring=%s ***' % (_want_ring, _g['ring_model']), flush=True)
        _want_lw = os.environ.get('TABBY_LOCALWIN')
        if _want_lw and _g.get('localwin_model') is not None and (int(_want_lw) != int(_g['localwin_model'])):
            print('[CALIBER] *** LOCALWIN MISMATCH: env=%s model=%s -- ARM_ENV outranks a plain export; use MX_EXTRA ***' % (_want_lw, _g['localwin_model']), flush=True)
        del m, o
        torch.cuda.empty_cache()
    _orig_train = base.train

    def _gated_train(args):
        if os.environ.get('MX_SKIP_PREFLIGHT', '0') != '1':
            _param_line(args.seq_len, args.dim, args.num_heads, LAYERS, SEED)
            w = _preflight(args.seq_len, args.dim, args.num_heads, LAYERS, SEED)
            try:
                import tabby8_pool_mx as _T8pr
                _T8pr.__dict__.setdefault('_DYN_DISABLED', [False])[0] = False
                _T8pr.__dict__.pop('_DYN_XCACHE', None)
            except Exception:
                pass
            _tol = float(os.environ.get('TABBY_CAUSAL_TOL', '0'))
            if w > _tol:
                raise SystemExit('[MX] REFUSING TO TRAIN: this arm is not strictly causal at T=%d with seed=%d (past-changing maxdiff=%.6e > 声明容差 %.1e at p=%s).  A CE earned by reading the future is not evidence.  Report this draw; do not launch.' % (args.seq_len, SEED, w, _tol, '?'))
        return _orig_train(args)
    base.train = _gated_train
    if os.environ.get('TABBY_LIB_P5_SIDE', 'stem') == 'logits':
        _M = getattr(base, 'V492Model', None)
        if _M is None:
            print('[P5H] 无 base.V492Model ⇒ 硬路未接', flush=True)
        elif getattr(_M, '_dsh_pointer_patched', False):
            print('[P5H] 已打过补丁（跳过）', flush=True)
        else:
            _orig_fwd_p5h = _M.forward

            def _fwd_with_pointer(self, *a, **kw):
                res = _orig_fwd_p5h(self, *a, **kw)
                lg = res[0] if isinstance(res, tuple) else res
                _mem = None
                for _b in getattr(self, 'blocks', None) or []:
                    _m = getattr(_b, 'mem', None)
                    if _m is not None and hasattr(_m, 'pointer_logits'):
                        _mem = _m
                        break
                if _mem is None:
                    try:
                        for _mm in self.modules():
                            if hasattr(_mm, 'pointer_logits'):
                                _mem = _mm
                                break
                    except Exception:
                        pass
                if _mem is None and (not getattr(self, '_no_mem_said', False)):
                    self._no_mem_said = True
                    print('[F6] WARN: no module with pointer_logits found; attrs=%s' % [n for (n, _) in list(self.named_children())[:12]], flush=True)
                if _mem is not None:
                    try:
                        import math as _m6
                        _Kc6 = int(os.environ.get('TABBY_ENT_CHUNK', '0'))
                        with torch.no_grad():
                            if _Kc6 >= 2 and lg.shape[1] > 1:
                                _T6 = int(lg.shape[1])
                                _cs = max(1, (_T6 + _Kc6 - 1) // _Kc6)
                                _parts = []
                                for _a6 in range(0, _T6, _cs):
                                    _b6 = min(_a6 + _cs, _T6)
                                    _p6 = torch.softmax(lg[:, _a6:_b6].detach().float(), dim=-1)
                                    _parts.append(-(_p6 * (_p6 + 1e-09).log()).sum(-1))
                                    del _p6
                                _e6 = torch.cat(_parts, dim=1) / _m6.log(lg.shape[-1])
                                del _parts
                            else:
                                _p6 = torch.softmax(lg.detach().float(), dim=-1)
                                _e6 = -(_p6 * (_p6 + 1e-09).log()).sum(-1) / _m6.log(lg.shape[-1])
                        try:
                            import cascade_memory_fast as _cmf6
                            _cmf6._LIB_GLOBAL_ENT = _e6.detach()
                        except Exception:
                            pass
                        _mem._lm_ent_prev = _e6.detach()
                        if os.environ.get('TABBY_F6FIX', '1') == '1':
                            try:
                                _cmf6._LIB_GLOBAL_ENT = _e6.detach()
                            except Exception:
                                pass
                        if not getattr(_mem, '_lm_ent_said', False):
                            _mem._lm_ent_said = True
                            print('[F6] LM entropy gate wired: prev-step normalised entropy mean=%.4f median=%.4f' % (float(_e6.mean()), float(_e6.median())), flush=True)
                    except Exception as _e6x:
                        print('[F6] LM entropy failed: %r (gate unchanged)' % _e6x, flush=True)
                    try:
                        _lg2 = _mem.pointer_logits(lg)
                        if _lg2 is not None and tuple(_lg2.shape) == tuple(lg.shape):
                            res = (_lg2,) + tuple(res[1:]) if isinstance(res, tuple) else _lg2
                        else:
                            print('[P5H] 形状不符 ⇒ 保持原 logits：%s → %s' % (tuple(lg.shape), None if _lg2 is None else tuple(_lg2.shape)), flush=True)
                    except Exception as _e:
                        print('[P5H] pointer_logits 失败：%r（保持原 logits）' % _e, flush=True)
                return res
            _f6s = {}
            import builtins as _bi6
            _bi6.__dsh_f6_state__ = _f6s
            _M.forward = _fwd_with_pointer
            _M._dsh_pointer_patched = True
            print('[P5H] active=True 硬路已接：logits ⇒ pointer_logits（读出统一 p+1，SPEC17⑦） ｜ module_file=%s' % __file__, flush=True)
    try:
        import math as _m6, builtins as _bi6
        _f6s = {'ent': None, 'said': False}
        _bi6.__dsh_f6_state__ = _f6s
        _F6M = getattr(base, 'V492Model', None)
        if os.environ.get('TABBY_NOF6HOOK', '0') == '1':
            print('[NOF6] F6 hook 已绕开（试验用）', flush=True)
        elif _F6M is not None and (not getattr(_F6M, '_dsh_f6_patched', False)):
            _f6_orig = _F6M.forward
            import torch as _t6gs

            @_t6gs._dynamo.disable
            def _f6_entropy(_lg):
                _m6l = _t6gs.log(_t6gs.tensor(float(_lg.shape[-1]), device=_lg.device))
                _Kc7 = int(os.environ.get('TABBY_ENT_CHUNK', '0'))
                with _t6gs.no_grad():
                    if _Kc7 >= 2 and _lg.shape[1] > 1:
                        _T7 = int(_lg.shape[1])
                        _cs7 = max(1, (_T7 + _Kc7 - 1) // _Kc7)
                        _prt = []
                        for _a7 in range(0, _T7, _cs7):
                            _b7 = min(_a7 + _cs7, _T7)
                            _p = _t6gs.softmax(_lg[:, _a7:_b7].detach().float(), dim=-1)
                            _prt.append(-(_p * (_p + 1e-09).log()).sum(-1))
                            del _p
                        return _t6gs.cat(_prt, dim=1) / _m6l
                    _p = _t6gs.softmax(_lg.detach().float(), dim=-1)
                    return -(_p * (_p + 1e-09).log()).sum(-1) / _m6l

            def _f6_fwd(self, *a, **kw):
                _r = _f6_orig(self, *a, **kw)
                _lg = _r[0] if isinstance(_r, tuple) else _r
                _e = _f6_entropy(_lg)
                _f6s['ent'] = _e.detach()
                if not _f6s['said']:
                    _f6s['said'] = True
                    _cm = _e.mean()
                    _cd = _e.median()
                    _t6gs._dynamo.disable(lambda : print('[F6] LM entropy wired (graph-safe): mean=%.4f median=%.4f' % (float(_cm), float(_cd)), flush=True))()
                return _r
            _F6M.forward = _f6_fwd
            _F6M._dsh_f6_patched = True
            print('[F6] hook installed on %s.forward (side=%s)' % (_F6M.__name__, os.environ.get('TABBY_LIB_P5_SIDE', 'stem')), flush=True)
        else:
            print('[F6] WARN: base.V492Model not found or already patched', flush=True)
    except Exception as _e6:
        print('[F6] install failed: %r' % _e6, flush=True)
    try:
        import cascade_memory_fast as _cmf
        _M0 = getattr(base, 'V492Model', None)
        _orig_train0 = base.train

        def _train_wrap(a):
            _r = _orig_train0(a)
            return _r
        _emb_done = {'v': False}
        if _M0 is not None and (not getattr(_M0, '_dsh_emb_hooked', False)):
            _of = _M0.forward

            def _fw(self, *aa, **kk):
                if not _emb_done['v']:
                    try:
                        w = getattr(getattr(self, 'embed', None), 'weight', None)
                        if w is not None:
                            _cmf._p3r_set_embedding(w)
                            try:
                                globals()['_MODEL_EMB_W'] = w
                                import library_adapter as _la
                                _la.set_embedding(w)
                                print('[LIB-ADAPTER] embedding attached: shape=%s' % (tuple(w.shape),), flush=True)
                            except Exception as _le:
                                print('[LIB-ADAPTER] attach failed: %r' % (_le,), flush=True)
                            _emb_done['v'] = True
                            print('[V6] embedding 已挂到图书馆全局位: shape=%s' % (tuple(w.shape),), flush=True)
                    except Exception as _e:
                        print('[V6] embedding 挂载失败: %r' % _e, flush=True)
                return _of(self, *aa, **kk)
            _M0.forward = _fw
            _M0._dsh_emb_hooked = True
        try:
            import probe_hook as _ph
            _ph.install()
        except Exception as _phe:
            print('[PROBE-HOOK] 安装失败: %r' % (_phe,), flush=True)
    except Exception as _e0:
        print('[V6] embed hook 安装失败: %r' % _e0, flush=True)
    base.train(args)
    print('[TABBY-MATRIX-%s-%d-DONE] elapsed=%.0fs' % (ARM, SEQ, time.time() - t0), flush=True)
if __name__ == '__main__':
    main()
