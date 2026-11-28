"""Pyramid memory branch: cumulative segment averages over a learned student read-out, plus the carry-over path. The released arms use the window+memory path with 3 levels, 16 channels and a 0.05 epsilon; the library-line switches are left at their defaults."""
import math
import os as _os
import hashlib
_MECH_EVERY = int(_os.environ.get('TABBY_LIB_MECH_EVERY', '0') or '0')
_MECH_STEP = [0]
_MECH_ON = [True]
_RANKCHK = _os.environ.get('TABBY_RANKCHK', '0') == '1'
_LIB_CALLS = {'n': 0, 'by_inst': {}}
_PROBE_ON = [_os.environ.get('TABBY_LIB_PROBE_ALL', '0') == '1']
_PROBE_N = [0]
_SEG = {}

def _segtick(name):
    """在关键分界处打点；`TABBY_LIB_TIMING=1` 才生效。累计到模块级 _SEG。"""
    if os.environ.get('TABBY_LIB_TIMING') != '1':
        return
    try:
        torch.cuda.synchronize() if os.environ.get('TABBY_NOSYNC', '1') != '1' else None
        import time as _t
        _now = _t.perf_counter()
        _prev = _SEG.get('_last')
        _SEG['_last'] = _now
        if _prev is not None and _SEG.get('_cur'):
            k = _SEG['_cur']
            _SEG[k] = _SEG.get(k, 0.0) + (_now - _prev)
            _SEG[k + '_n'] = _SEG.get(k + '_n', 0) + 1
    except Exception:
        pass

def _segdump_sig():
    try:
        _c = int(_SEG.get('sig_cnt', 0))
        _ms = float(_SEG.get('sig_ms', 0.0))
        if _c > 0:
            print('[SIG-TIME] 调用=%d 次 累计=%.0f ms 平均=%.2f ms/次' % (_c, _ms, _ms / _c), flush=True)
            _SEG['sig_cnt'] = 0
            _SEG['sig_ms'] = 0.0
    except Exception:
        pass
_FT = {}

def _ft(name):
    import time as _t
    _FT.setdefault(name, [0.0, 0])
    _FT[name][0] += _t.perf_counter()
    _FT[name][1] += 1

def _ft_end(name):
    import time as _t
    _FT.setdefault(name, [0.0, 0])
    _FT[name][0] = _t.perf_counter() - _FT[name][0]

def _ft_dump(every=20):
    if not _FT:
        return
    _n = max((v[1] for v in _FT.values())) or 1
    if _n % every:
        return
    print('[FINETIME] ' + ' | '.join(('%s=%.1fms(n=%d)' % (k, v[0] * 1000 / v[1], v[1]) for (k, v) in sorted(_FT.items()))), flush=True)

def _segbegin(name):
    _segtick(None)
    _SEG['_cur'] = name

def _segend():
    _segtick(None)
_QT = {}
_W0 = {'n': 0, 'per_inst': {}}
_PH = {'cnt': {}, 'by_inst': {}}

def _rk(t, name, rank, where=''):
    if _RANKCHK and t is not None:
        try:
            _d = t.dim()
        except Exception:
            return t
        if _d != rank:
            raise RuntimeError('[RANKCHK] %s @%s: 期望秩%d 实得秩%d shape=%s' % (name, where, rank, _d, tuple(t.shape)))
    return t

def _mech_tick(inst=None):
    global _MECH_STEP
    if inst is None:
        _MECH_STEP[0] += 1
        _MECH_ON[0] = _MECH_EVERY <= 0 or _MECH_STEP[0] % _MECH_EVERY == 0
        return
    inst._mech_n = getattr(inst, '_mech_n', 0) + 1
    if _MECH_EVERY < 0:
        _MECH_ON[0] = True
    elif _MECH_EVERY == 0:
        _MECH_ON[0] = inst._mech_n == 1
    else:
        _MECH_ON[0] = inst._mech_n == 1 or inst._mech_n % _MECH_EVERY == 0

def _mf(x):
    try:
        return float(x) if _MECH_ON[0] else 0.0
    except Exception:
        return 0.0
_ARANGE_CACHE_ON = [_os.environ.get('TABBY_ARANGE_CACHE', '1') == '1']
_AR_CACHE = {}

def _arange_c(*args, **kw):
    if not _ARANGE_CACHE_ON[0]:
        return torch.arange(*args, **kw)
    try:
        key = (args, tuple(sorted(((k, str(v)) for (k, v) in kw.items()))))
        v = _AR_CACHE.get(key)
        if v is None:
            v = torch.arange(*args, **kw)
            _AR_CACHE[key] = v
        return v
    except TypeError:
        return torch.arange(*args, **kw)

def _mi(x):
    try:
        return int(x) if _MECH_ON[0] else 0
    except Exception:
        return 0
import os
import sys
import time
import types
import torch
import torch.nn as nn
import torch.nn.functional as F
from cascade_memory import EPS
_BASE_MOD = None

def _ok_base(cls):
    return cls is not None and hasattr(cls, '_split_geom') and (not getattr(cls, '_IS_LIBRARY_WRAPPER', False))

def _load_base_class():
    global _BASE_MOD
    import importlib.util
    this = os.path.splitext(os.path.basename(__file__))[0]
    if this != 'cascade_memory_fast':
        try:
            from cascade_memory_fast import CascadePondMemory as _C0
            if _ok_base(_C0):
                import sys as _s
                _BASE_MOD = _s.modules.get('cascade_memory_fast')
                return _C0
            print('[LIBRARY-BASE] 拒绝：cascade_memory_fast.CascadePondMemory 是本件的包装类（stage 里该文件被留成了图书馆件）⇒ 改走按路径载入', flush=True)
        except Exception as _e:
            print('[LIBRARY-BASE] 正常 import 失败：%r ⇒ 改走按路径载入' % _e, flush=True)
    here = os.path.dirname(os.path.abspath(__file__))
    cands = []
    if os.environ.get('TABBY_LIB_BASE'):
        cands.append(os.environ['TABBY_LIB_BASE'])
    cands += [os.path.join(here, 'cascade_memory_fast_base.py'), os.path.join(here, 'cascade_memory_fast_prod.py'), os.path.join(os.environ.get('SHARE', '') or '', 'cascade_memory_fast.py')]
    me = os.path.abspath(__file__)
    for c in cands:
        if not c or not os.path.exists(c) or os.path.abspath(c) == me:
            continue
        if os.path.getsize(c) == os.path.getsize(me):
            continue
        try:
            spec = importlib.util.spec_from_file_location('_lib_base_prod', c)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if hasattr(mod, 'CascadePondMemory') and _ok_base(mod.CascadePondMemory):
                _BASE_MOD = mod
                print('[LIBRARY-BASE] 生产本体按路径载入：%s' % c, flush=True)
                return mod.CascadePondMemory
        except Exception as ex:
            print('[LIBRARY-BASE] 候选 %s 载入失败：%r' % (c, ex), flush=True)
    raise ImportError('[LIBRARY] 找不到生产本体 cascade_memory_fast.py；请把生产件放到 stage 目录下的 cascade_memory_fast_base.py，或设 TABBY_LIB_BASE=<路径>')
class _LazyProd:
    """The production build is not redistributed, so resolving it at import time would make this
    module unusable for everything else it carries (the N2 geometry helpers, the facade, the state
    adapters). Resolve on first use instead: importing this module always succeeds, and asking for
    the production class is what raises when the build is absent."""
    _cls = None
    @classmethod
    def _resolve(cls):
        if cls._cls is None:
            cls._cls = _load_base_class()
        return cls._cls
    def __call__(self, *a, **k):
        return self._resolve()(*a, **k)
    def __getattr__(self, name):
        return getattr(self._resolve(), name)

_ProdCascadePondMemory = _LazyProd()

class _LibFacade(types.ModuleType):

    def __getattr__(self, name):
        bm = globals().get('_BASE_MOD')
        if bm is not None:
            try:
                return getattr(bm, name)
            except AttributeError:
                pass
        raise AttributeError('module %r has no attribute %r' % (__name__, name))

    def __setattr__(self, name, value):
        object.__setattr__(self, name, value)
        bm = globals().get('_BASE_MOD')
        if bm is not None and name != '_BASE_MOD' and hasattr(bm, name):
            setattr(bm, name, value)
sys.modules[__name__].__class__ = _LibFacade
LIB = os.environ.get('TABBY_LIB', '0') == '1'
LIB_L = int(os.environ.get('TABBY_LIB_L', '8'))
LIB_P3R = int(os.environ.get('TABBY_LIB_P3R', '0'))
LIB_P3R_WIN = int(os.environ.get('TABBY_LIB_P3R_WIN', '8'))
LIB_CHOS = os.environ.get('TABBY_LIB_CHOS', '0') == '1'
LIB_KSEG = int(os.environ.get('TABBY_LIB_KSEG', '0' if os.environ.get('TABBY_KILLSEG', '1') == '1' else '2'))
LIB_P2 = os.environ.get('TABBY_LIB_P2', 'tree')
LIB_FIVE_FIRST = os.environ.get('TABBY_LIB_FIVE_FIRST', '1') == '1'
LIB_P3 = os.environ.get('TABBY_LIB_P3', '1') == '1'
LIB_P4 = os.environ.get('TABBY_LIB_P4', '1') == '1'
LIB_P4 = os.environ.get('TABBY_LIB_P4', '1') == '1'
LIB_P5 = os.environ.get('TABBY_LIB_P5', '1') == '1'
LIB_P6 = os.environ.get('TABBY_LIB_P6', '1') == '1'
LIB_G = float(os.environ.get('TABBY_LIB_G', '0.0'))
LIB_PSCALE = float(os.environ.get('TABBY_LIB_PSCALE', '0.5'))
LIB_P4_CK = int(os.environ.get('TABBY_LIB_P4_CK', '4'))
LIB_WIN = int(os.environ.get('TABBY_LIB_WIN', '512'))
LIB_P3R_INDEX = os.environ.get('TABBY_P3R_INDEX', '1') == '1'
_SMP = int(os.environ.get('TABBY_WINKEY_SMP', '64'))
LIB_VERBOSE = os.environ.get('TABBY_LIB_VERBOSE', '1') == '1'
LIB_IDG = float(os.environ.get('TABBY_LIB_IDG', '0.0'))
LIB_ADAPT = os.environ.get('TABBY_LIB_ADAPT', '1') == '1'
LIB_GZ0 = float(os.environ.get('TABBY_LIB_GZ0', '0.5'))
LIB_GZ1 = float(os.environ.get('TABBY_LIB_GZ1', '1.5'))
LIB_DETACH = os.environ.get('TABBY_LIB_DETACH', '1') == '1'
LIB_PER_LAYER = os.environ.get('TABBY_LIB_PER_LAYER', '1') == '1'
LIB_EARLY = os.environ.get('TABBY_LIB_EARLY', '1') == '1'
LIB_BYPASS = os.environ.get('TABBY_LIB_BYPASS', '0') == '1'
LIB_GMAX = float(os.environ.get('TABBY_LIB_GMAX', '0.55'))
LIB_GMAX_LOGITS = float(os.environ.get('TABBY_LIB_GMAX_LOGITS', '0.95'))
LIB_NEED = os.environ.get('TABBY_LIB_NEED', 'k5')
LIB_GAPZ_MIN = float(os.environ.get('TABBY_LIB_GAPZ_MIN', '1.0'))
LIB_ENT_MAX = float(os.environ.get('TABBY_LIB_ENT_MAX', '0.96'))
LIB_ENT_PCT = float(os.environ.get('TABBY_LIB_ENT_PCT', '65'))
LIB_IDGSEG = float(os.environ.get('TABBY_LIB_IDGSEG', '0.0' if os.environ.get('TABBY_KILLSEG', '1') == '1' else '3.0'))
LIB_IDGSEG_MODE = os.environ.get('TABBY_LIB_IDGSEG_MODE', 'near')
LIB_PTR_NEXT = os.environ.get('TABBY_LIB_PTR_NEXT', '1') == '1'
LIB_IDGNEAR = float(os.environ.get('TABBY_LIB_IDGNEAR', '0.0' if os.environ.get('TABBY_KILLSEG', '1') == '1' else '3.0'))
LIB_NEAR_TAU = float(os.environ.get('TABBY_LIB_NEAR_TAU', '256'))
LIB_INTRA = os.environ.get('TABBY_LIB_INTRA', '0') == '1'
LIB_PTR_EXACT = os.environ.get('TABBY_LIB_PTR_EXACT', '1') == '1'
LIB_PTR_CHOOSE = os.environ.get('TABBY_LIB_PTR_CHOOSE', 'porridge')
LIB_HCM = os.environ.get('TABBY_LIB_HCM', '1') == '1'
LIB_HCM_M = int(os.environ.get('TABBY_LIB_HCM_M', '8'))
LIB_HCM_LEVELS = int(os.environ.get('TABBY_LIB_HCM_LEVELS', '4'))
LIB_P5_SIDE = os.environ.get('TABBY_LIB_P5_SIDE', 'stem')
LIB_IDG_REL = os.environ.get('TABBY_LIB_IDG_REL', '1') == '1'
LIB_WIN_FREEZE = os.environ.get('TABBY_LIB_WIN_EPOCH_FREEZE', '1') == '1'
LIB_IDX_RESET = os.environ.get('TABBY_LIB_IDX_RESET', '1') == '1'
LIB_VEC_DIM_STRICT = os.environ.get('TABBY_LIB_VEC_DIM_STRICT', '1') == '1'
LIB_IDX_SCOPE = os.environ.get('TABBY_LIB_IDX_SCOPE', 'library')
_IDX_NG = [os.environ.get('TABBY_LIB_IDX_NOGRAD', '0') == '1']
LIB_IDX_P = int(os.environ.get('TABBY_LIB_IDX_P', '8'))
LIB_IDX_SIG = int(os.environ.get('TABBY_LIB_IDX_SIG', '32'))
LIB_IDX_KERNEL = os.environ.get('TABBY_LIB_IDX_KERNEL', 'dot')
LIB_IDX_MAXSEG = int(os.environ.get('TABBY_LIB_IDX_MAXSEG', '0'))
LIB_P3R_GROW = os.environ.get('TABBY_LIB_P3R_GROW', '1') == '1'
LIB_P3R_START = int(os.environ.get('TABBY_LIB_P3R_START', '65536'))
LIB_VEC_ZERO_MODE = os.environ.get('TABBY_LIB_VEC_ZERO_MODE', 'warn')
_PTR_DIST_CACHE = {}

def _cv(s):
    """变异系数 CV = σ/|μ| —— 直接量"打分有没有高低差"。生产件实测真实锁通道 CV = 0.023~0.038。"""
    if s.numel() < 2:
        return float('nan')
    return float((s.std(unbiased=False) / s.mean().abs().clamp(min=EPS)).detach())

def _eff_slots(s, gamma=1.0, dim=-1):
    """有效槽位数 exp(H)：标准化后 softmax 再取熵指数。均匀 = 槽位数；锐 = 趋 1。"""
    mu = s.mean(dim=dim, keepdim=True).detach()
    sd = s.std(dim=dim, unbiased=False, keepdim=True).detach().clamp(min=EPS)
    p = torch.softmax((s - mu) / sd * gamma, dim=dim)
    H = -(p * (p + 1e-30).log()).sum(dim=dim)
    return float(H.exp().mean().detach())

def _seg_stats(s, valid5):
    if s is None:
        return (0.0, 0.0, 0.0)
    '段级打分的 CV / 有效槽位 —— 只在合法候选(j<i 且在窗口内)上统计。\n    两处第一版踩过的坑，都在这里修掉：\n      ① 非法位置置 -1e9 会把 CV 抬到无意义的量级（假象 CV=1.40）；\n      ② 有效槽位必须用原始分数算。若先标准化 (s-μ)/σ 再 softmax，就把尺度整体归一掉了\n         ⇒ 对"打分有没有高低差"变成**盲的**（实测 nc 与 phase 都给 4.08/4.15，看不出锐化）。\n         原始分数 softmax 才直接反映分布本身：非负核均值主导 ⇒ 近均匀；有符号核 ⇒ 有效槽位下降。\n    '
    vv = valid5.expand_as(s)
    sv = s[vv]
    cv = _cv(sv) if sv.numel() > 1 else float('nan')
    row_ok = vv.any(dim=-1)
    gap = float('nan')
    if int(row_ok.sum()) > 0:
        z = s.masked_fill(~vv, float('-inf'))
        p = torch.softmax(z, dim=-1)
        H = -(p * (p + 1e-30).log()).sum(dim=-1)
        eff = float(H[row_ok].exp().mean())
        n_val = vv.sum(dim=-1)
        ok2 = row_ok & (n_val >= 2)
        if int(ok2.sum()) > 0:
            t2 = z.topk(2, dim=-1).values
            mu = (s * vv).sum(-1, keepdim=True) / n_val.clamp(min=1).unsqueeze(-1)
            var = ((s - mu) ** 2 * vv).sum(-1, keepdim=True) / n_val.clamp(min=1).unsqueeze(-1)
            sd = var.clamp(min=EPS * EPS).sqrt().squeeze(-1)
            gap = float(((t2[..., 0] - t2[..., 1]) / sd)[ok2].mean())
    else:
        eff = float('nan')
    return (cv, eff, gap)

class LibraryPondMemory(nn.Module):
    """生产 `CascadePondMemory` + 高精度图书馆（P2/P3/P4/P5/P6 一次性五件）。

    关态逐位不变是怎么保证的：
      · 生产本体在 `self.base`，**先于**任何图书馆参数构造
        ⇒ 本体权重在全局 RNG 流上的取数位置与"不带图书馆"时完全相同。
      · 图书馆参数全部手工 zeros/ones/eye 初始化 ⇒ **一个随机数都不消耗**。
      · `forward` 永远先算 `self.base(x)`；只有图书馆真开且 g≠0 时才在**输出端叠加**。
        g 初值 0 ⇒ 无论开关怎么开，输出与 `self.base(x)` 逐位相同。
    """

    def __init__(self, chunk=64, lock_k=8, ring=8, pyr=8, pos_on=False, phase_on=False, phase_scale=0.5, gate_bias=(-1.0, -1.0, 2.0), tree_full=False, dim=None, heads=None, lib_on=None, lib_L=None, lib_kseg=None, lib_p2=None, lib_p3=None, lib_p4=None, lib_p5=None, lib_p6=None, lib_g=None, lib_pscale=None, lib_verbose=None, lib_strict=None, lib_id_a=None, lib_idg=None, lib_adapt=None, lib_gz0=None, lib_gz1=None, lib_early=None, lib_bypass=None, lib_gmax=None, lib_gmax_logits=None, lib_need=None, lib_gapz_min=None, lib_ent_max=None, lib_ent_pct=None, lib_idgseg=None, lib_idg_rel=None, lib_idgseg_mode=None, lib_ptr_next=None, lib_idgnear=None, lib_near_tau=None, lib_intra=None, lib_ptr_choose=None, lib_hcm=None, lib_hcm_m=None, lib_hcm_levels=None, lib_p3r=None, lib_p3r_win=None, lib_chos=None, lib_ptr_exact=None, lib_p5_side=None):
        super().__init__()
        self.base = _ProdCascadePondMemory(chunk=chunk, lock_k=lock_k, ring=ring, pyr=pyr, pos_on=pos_on, phase_on=phase_on, phase_scale=phase_scale, gate_bias=gate_bias, tree_full=tree_full, dim=dim, heads=heads)
        (DIM, PH, HD) = (self.base.DIM_, self.base.PH_, self.base.HD_)
        (self.DIM_, self.PH_, self.HD_) = (DIM, PH, HD)
        self.lib_dim = int(DIM)
        self._p3r_vec_zero = False
        self._emb_mismatch_said = False
        self.lib_on = LIB if lib_on is None else bool(lib_on)
        self.lib_L = int(LIB_L if lib_L is None else lib_L)
        self.lib_kseg = int(LIB_KSEG if lib_kseg is None else lib_kseg)
        self.lib_p2 = str(LIB_P2 if lib_p2 is None else lib_p2)
        self.lib_p3 = bool(LIB_P3 if lib_p3 is None else lib_p3)
        self.lib_p4 = bool(LIB_P4 if lib_p4 is None else lib_p4)
        self.lib_p5 = bool(LIB_P5 if lib_p5 is None else lib_p5)
        self.lib_p6 = bool(LIB_P6 if lib_p6 is None else lib_p6)
        self.lib_pscale = float(LIB_PSCALE if lib_pscale is None else lib_pscale)
        self.lib_verbose = LIB_VERBOSE if lib_verbose is None else bool(lib_verbose)
        self.lib_strict = True if lib_strict is None else bool(lib_strict)
        _gv = torch.full((1,), float(LIB_G if lib_g is None else lib_g))
        if os.environ.get('TABBY_LIB_DECOUPLE', '1') == '1':
            self.register_buffer('lib_g', _gv, persistent=False)
        else:
            self.lib_g = nn.Parameter(_gv)
        _ug = torch.zeros(DIM, 1)
        if os.environ.get('TABBY_LIB_DECOUPLE', '1') == '1':
            self.register_buffer('lib_ugate', _ug, persistent=False)
        else:
            self.lib_ugate = nn.Parameter(_ug)
        _p2t = torch.ones(HD)
        if os.environ.get('TABBY_LIB_DECOUPLE', '1') == '1':
            self.register_buffer('lib_p2_th', _p2t, persistent=False)
        else:
            self.lib_p2_th = nn.Parameter(_p2t)
        _wq = torch.eye(HD)
        if os.environ.get('TABBY_LIB_DECOUPLE', '1') == '1':
            self.register_buffer('lib_wq', _wq, persistent=False)
        else:
            self.lib_wq = nn.Parameter(_wq)
        _wk = torch.eye(HD)
        if os.environ.get('TABBY_LIB_DECOUPLE', '1') == '1':
            self.register_buffer('lib_wk', _wk, persistent=False)
        else:
            self.lib_wk = nn.Parameter(_wk)
        _idg = torch.full((1,), float(LIB_IDG if lib_idg is None else lib_idg))
        if os.environ.get('TABBY_LIB_DECOUPLE', '1') == '1':
            self.register_buffer('lib_idg', _idg, persistent=False)
        else:
            self.lib_idg = nn.Parameter(_idg)
        self.lib_id_a = True if lib_id_a is None else bool(lib_id_a)
        self.lib_adapt = bool(LIB_ADAPT if lib_adapt is None else lib_adapt)
        self.lib_gz0 = float(LIB_GZ0 if lib_gz0 is None else lib_gz0)
        self.lib_gz1 = float(LIB_GZ1 if lib_gz1 is None else lib_gz1)
        self.lib_detach = bool(LIB_DETACH)
        self.lib_per_layer = bool(LIB_PER_LAYER)
        self.lib_early = bool(LIB_EARLY if lib_early is None else lib_early)
        self.lib_bypass = bool(LIB_BYPASS if lib_bypass is None else lib_bypass)
        self.lib_gmax = float(LIB_GMAX if lib_gmax is None else lib_gmax)
        self.lib_gmax_logits = float(LIB_GMAX_LOGITS if lib_gmax_logits is None else lib_gmax_logits)
        self.lib_need = str(LIB_NEED if lib_need is None else lib_need)
        self.lib_gapz_min = float(LIB_GAPZ_MIN if lib_gapz_min is None else lib_gapz_min)
        self.lib_ent_max = float(LIB_ENT_MAX if lib_ent_max is None else lib_ent_max)
        self.lib_ent_pct = float(LIB_ENT_PCT if lib_ent_pct is None else lib_ent_pct)
        self.lib_idgseg = float(LIB_IDGSEG if lib_idgseg is None else lib_idgseg)
        self.lib_idg_rel = bool(LIB_IDG_REL if lib_idg_rel is None else lib_idg_rel)
        self.lib_idgseg_mode = str(LIB_IDGSEG_MODE if lib_idgseg_mode is None else lib_idgseg_mode)
        self.lib_ptr_next = bool(LIB_PTR_NEXT if lib_ptr_next is None else lib_ptr_next)
        self.lib_idgnear = float(LIB_IDGNEAR if lib_idgnear is None else lib_idgnear)
        self.lib_near_tau = float(LIB_NEAR_TAU if lib_near_tau is None else lib_near_tau)
        self.lib_intra = bool(LIB_INTRA if lib_intra is None else lib_intra)
        self.lib_ptr_exact = bool(LIB_PTR_EXACT if lib_ptr_exact is None else lib_ptr_exact)
        self.lib_ptr_choose = str(LIB_PTR_CHOOSE if lib_ptr_choose is None else lib_ptr_choose)
        self.lib_hcm = bool(LIB_HCM if lib_hcm is None else lib_hcm)
        self.lib_hcm_m = int(LIB_HCM_M if lib_hcm_m is None else lib_hcm_m)
        self.lib_hcm_levels = int(LIB_HCM_LEVELS if lib_hcm_levels is None else lib_hcm_levels)
        _hcm = torch.zeros(4)
        if os.environ.get('TABBY_LIB_DECOUPLE', '1') == '1':
            self.register_buffer('lib_hcm_g', _hcm, persistent=False)
        else:
            self.lib_hcm_g = nn.Parameter(_hcm)
        _DECOUPLE_REMOVED = True
        if os.environ.get('TABBY_LIB_DECOUPLE', '1') == '1':
            for _pn in ('lib_g', 'lib_ugate', 'lib_p2_th', 'lib_wq', 'lib_wk', 'lib_idg', 'lib_hcm_g'):
                _pp = getattr(self, _pn, None)
                if isinstance(_pp, nn.Parameter):
                    _pp.requires_grad_(False)
            self.lib_decoupled = True
        else:
            self.lib_decoupled = False
        self.lib_p3r = int(LIB_P3R if lib_p3r is None else lib_p3r)
        self.lib_p3r_win = int(LIB_P3R_WIN if lib_p3r_win is None else lib_p3r_win)
        self.lib_chos = bool(LIB_CHOS if lib_chos is None else lib_chos)
        if os.environ.get('TABBY_LIB_CTOR_NO_GLOBAL_RESET', '1') != '1':
            self.p3r_i0 = 0
            self.p3r_n = 0
        self.p3r_cross_hit = 0
        self.p3r_cross_n = 0
        self.p3r_cross_want = 0
        self.p3r_gather_hit = 0
        self.p3r_gather_n = 0
        if os.environ.get('TABBY_LIB_CTOR_NO_GLOBAL_RESET', '1') != '1':
            self.p3r_evicted = 0
        self._lib_layer_idx = -1
        self.p3r_stage_miss = getattr(self, 'p3r_stage_miss', 0)
        self.p3r_slots = 0
        self.p3r_ch = 0
        self.p3r_cross_sum = 0
        self.p3r_gather_sum = 0
        self.p3r_gather_nsum = 0
        self.p3r_win_seen = 0
        self.lib_p5_side = str(LIB_P5_SIDE if lib_p5_side is None else lib_p5_side)
        self._mech_once = False
        self._no_ids_said = False
        self.last_lib = None

    @staticmethod
    def tree_levels(nc, P):
        (L, n, P) = (1, int(nc), max(2, int(P)))
        while n > 1:
            n = (n + P - 1) // P
            L += 1
        return L

    @staticmethod
    def k_start_level(n_levels, K, P=8):
        _FRAC = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.2, 5: 0.4, 6: 0.4, 7: 0.6, 8: 1.0}
        L = max(1, int(n_levels))
        k = max(1, int(K))
        _f = _FRAC.get(min(k, 8), 1.0)
        _lo = 1 if L <= 2 else 2
        _span = max(0, L - 1 - _lo)
        _lv = _lo + int(round(_f * _span))
        return max(_lo, min(L - 1, _lv))

    @staticmethod
    def k_activation(n_levels, k_list):
        L = max(1, int(n_levels))
        act = {}
        for K in k_list:
            lv = CascadePondMemory.k_start_level(L, K)
            act.setdefault(int(lv), []).append(int(K))
        return act

    @staticmethod
    def pyramid_build(S, P):
        P = max(2, int(P))
        lv = [S]
        while lv[-1].shape[2] > 1:
            x = lv[-1]
            (b, h, n, d) = x.shape
            pad = -n % P
            if pad:
                x = torch.cat([x, x[:, :, -1:].expand(b, h, pad, d)], dim=2)
            x = x.reshape(b, h, x.shape[2] // P, P, d).sum(dim=3)
            x = x / x.norm(dim=-1, keepdim=True).clamp(min=EPS)
            lv.append(x)
        return lv

    def _last_build(self, ip, B, nc, ch, dev):
        _c2 = globals().setdefault('_LASTC', {})
        if os.environ.get('TABBY_SIX2', '1') == '1':
            try:
                _fp2 = None
                try:
                    _fp2 = int(ip.reshape(-1)[:4096].sum().item()) * 1000003 + int(ip.reshape(-1)[:4096].numel())
                except Exception:
                    _fp2 = None
                _k2 = (int(nc), int(ch), str(dev), _fp2)
                _v2 = _c2.get(_k2)
                if _v2 is not None and _v2.shape == (B, nc, ch, nc):
                    return _v2
            except Exception:
                pass
        if os.environ.get('TABBY_T1WIRE', '1') == '1':
            try:
                _r2 = self._last_build_fast(ip, B, nc, ch, dev)
                if not globals().get('_T1W_SAID'):
                    globals()['_T1W_SAID'] = True
                    print('[T1] 段内直接比对已生效（不物化 65536 格）', flush=True)
            except Exception as _t1e:
                if not globals().get('_T1W_ERR'):
                    globals()['_T1W_ERR'] = True
                    print('[T1] err %r ⇒ 回退旧版' % (_t1e,), flush=True)
                _r2 = self._last_build_impl(ip, B, nc, ch, dev)
        else:
            _r2 = self._last_build_impl(ip, B, nc, ch, dev)
        if os.environ.get('TABBY_SIX2', '1') == '1' and _r2 is not None:
            try:
                _fp3 = None
                try:
                    _fp3 = int(ip.reshape(-1)[:4096].sum().item()) * 1000003 + int(ip.reshape(-1)[:4096].numel())
                except Exception:
                    _fp3 = None
                _c2[int(nc), int(ch), str(dev), _fp3] = _r2
                if len(_c2) > 8:
                    _c2.clear()
            except Exception:
                pass
        return _r2

    def _last_build_fast(self, ip, B, nc, ch, dev):
        if nc < 2:
            return None
        _ip2 = ip.reshape(B, nc, ch)
        _qqa = (_arange_c(nc, device=dev).reshape(nc, 1) * ch + _arange_c(ch, device=dev).reshape(1, ch)).to(torch.float32)
        _last = torch.full((B, nc, ch, nc), -1.0, device=dev)
        for _j in range(nc):
            _seg = _ip2[:, _j, :].reshape(B, 1, 1, ch)
            _eq = _ip2.unsqueeze(-1) == _seg
            _pj = (_j * ch + _arange_c(ch, device=dev)).to(torch.float32)
            _okp = _pj.reshape(1, 1, 1, ch) < _qqa.reshape(1, nc, ch, 1)
            _eqv = _eq & _okp
            _last[:, :, :, _j] = torch.where(_eqv, _pj.reshape(1, 1, 1, ch), torch.full((1, 1, 1, ch), -1.0, device=dev)).max(dim=-1).values
        return _last

    def _last_build_impl(self, ip, B, nc, ch, dev):
        if nc < 2:
            return None
        'SPEC17⑥：粥内哈希表 —— `_last[b,c,t,j]` = 段 j 内、该查询 token 最近一次出现的绝对位置\n           （-1 = 该段内没有这个字）\n           它只依赖 `ip`（段内 token）⇒ 与 s_seg 全表无关 ⇒ 树路径也必须建（实测 changed_pos 10→1978）'
        if nc < 2:
            return None
        _ip2 = ip.reshape(B, nc, ch)
        if self.lib_intra:
            _qqa = (_arange_c(nc, device=dev).reshape(nc, 1) * ch + _arange_c(ch, device=dev).reshape(1, ch)).to(torch.float32)
            _last = torch.full((B, nc, ch, nc), -1.0, device=dev)
            for _j in range(nc):
                _pj = (_j * ch + _arange_c(ch, device=dev)).to(torch.float32)
                _okp = _pj.reshape(1, 1, 1, ch) < _qqa.reshape(1, nc, ch, 1)
                _hitj = (_ip2[:, _j].reshape(B, 1, 1, ch) == _ip2.unsqueeze(-1)) & _okp
                _last[:, :, :, _j] = (_hitj.to(torch.float32) * (_pj.reshape(1, 1, 1, ch) + 1.0)).max(dim=-1).values - 1.0
            return _last
        _pabs = (_arange_c(nc, device=dev).reshape(nc, 1) * ch + _arange_c(ch, device=dev).reshape(1, ch)).to(torch.float32)
        _val = _pabs.reshape(1, nc, ch).expand(B, nc, ch).reshape(-1)
        _row = (_arange_c(B, device=dev).reshape(B, 1, 1) * nc + _arange_c(nc, device=dev).reshape(1, nc, 1)).expand(B, nc, ch).reshape(-1)
        _M = 70000
        _key = _row * _M + _ip2.reshape(-1).clamp(min=0)
        _ord = torch.argsort(_key, stable=True)
        (_sk, _sv) = (_key[_ord], _val[_ord])
        _islast = torch.ones_like(_sk, dtype=torch.bool)
        if _sk.numel() > 1:
            _same = torch.zeros_like(_sk, dtype=torch.bool)
            _same[1:] = _sk[1:] == _sk[:-1]
            _islast[:-1] = ~_same[1:]
        _lastpos_s = torch.full_like(_sv, -1.0)
        _lastpos_s[_islast] = _sv[_islast]
        _rows = (_arange_c(B, device=dev).reshape(B, 1, 1, 1) * nc + _arange_c(nc, device=dev).reshape(1, 1, 1, nc)).expand(B, nc, ch, nc)
        _cols = _ip2.unsqueeze(-1).expand(B, nc, ch, nc).clamp(min=0)
        _qkey = (_rows * _M + _cols).reshape(-1)
        _idx = torch.searchsorted(_sk, _qkey, right=True) - 1
        _okq = _idx >= 0
        _idx = _idx.clamp(0, max(_sk.numel() - 1, 0))
        _hitq = _okq & (_sk[_idx] == _qkey)
        return torch.where(_hitq, _lastpos_s[_idx], torch.full_like(_qkey, -1.0)).reshape(B, nc, ch, nc)

    def _semtab_ensure(self, dim, dev, cap=None):
        g = getattr(self, '_SEMTAB', None)
        _cap = int(cap if cap else os.environ.get('TABBY_LIB_SEMTAB_CAP', '65536'))
        _Kdiv = max(2, int(os.environ.get('TABBY_LIB_SEMTAB_KDIV', '8')))
        K = max(2, min(int(os.environ.get('TABBY_LIB_SEMTAB_K', '128')), max(2, _cap // _Kdiv)))
        if g is None or int(g['dim']) != int(dim) or int(g['cap']) < _cap:
            g = {'dim': int(dim), 'cap': _cap, 'K': K, 'cen': torch.zeros(K, int(dim), device=dev), 'cnt': torch.zeros(K, device=dev, dtype=torch.long), 'seg2clu': torch.full((_cap,), -1, device=dev, dtype=torch.long), 'needs_rebuild': True, 'n_upd': 0, 'last_rebuild': -1}
            self._SEMTAB = g
        return g

    def _semtab_assign(self, sig, seg_ids, step=None, dev=None):
        if os.environ.get('TABBY_LIB_SEMTAB', os.environ.get('TABBY_LIB', '0')) != '1':
            return None
        try:
            _s = sig.detach().float()
            if _s.dim() > 2:
                _s = _s.reshape(-1, _s.shape[-1])
            g = self._semtab_ensure(_s.shape[-1], _s.device, cap=int(_s.shape[0]) + 16)
            _x = _s / _s.norm(dim=-1, keepdim=True).clamp(min=EPS)
            if bool(g['needs_rebuild']):
                _k = min(int(g['K']), int(_x.shape[0]))
                _idx = torch.linspace(0, int(_x.shape[0]) - 1, _k).long()
                g['cen'][:_k] = _x[_idx]
                g['cen'][_k:] = 0
                g['needs_rebuild'] = False
            _c = g['cen'][:int(g['K'])]
            _d = (_x.unsqueeze(1) - _c.unsqueeze(0)).pow(2).sum(-1)
            _a = _d.argmin(dim=1)
            _id = seg_ids.reshape(-1).to(torch.long).clamp(0, int(g['cap']) - 1)
            g['seg2clu'][_id] = _a
            g['cnt'].scatter_add_(0, _a, torch.ones_like(_a))
            g['cen'].index_add_(0, _a, _x)
            _den = g['cnt'].clamp(min=1).float().unsqueeze(-1)
            g['cen'] = g['cen'] / _den
            g['n_upd'] = int(g['n_upd']) + int(_x.shape[0])
        except Exception:
            return None
        return g

    def _semtab_query(self, qsig, dev, topn=None):
        if os.environ.get('TABBY_LIB_SEMTAB', os.environ.get('TABBY_LIB', '0')) != '1':
            return None
        g = getattr(self, '_SEMTAB', None)
        if g is None:
            return None
        try:
            _q = qsig.detach().float()
            if _q.dim() > 2:
                _q = _q.reshape(-1, _q.shape[-1])
            _q = _q / _q.norm(dim=-1, keepdim=True).clamp(min=EPS)
            _c = g['cen'][:int(g['K'])]
            _d = (_q.unsqueeze(1) - _c.unsqueeze(0)).pow(2).sum(-1)
            _a = _d.argmin(dim=1)
            _m = g['seg2clu'].unsqueeze(0) == _a.unsqueeze(-1)
            _tn = int(topn if topn else os.environ.get('TABBY_LIB_SEMTAB_TOPN', '64'))
            _sc = _m.float()
            (_v, _i) = _sc.topk(min(_tn, _sc.shape[-1]), dim=-1)
            return {'hit': _m.sum(-1), 'idx': _i, 'val': _v, 'clu': _a}
        except Exception:
            return None

    def _semtab_lookup(self, sig, dev, assign=True):
        if os.environ.get('TABBY_LIB_SEMTAB', os.environ.get('TABBY_LIB', '0')) != '1':
            return None
        try:
            _x = sig.detach().float()
            if _x.dim() > 2:
                _x = _x.reshape(-1, _x.shape[-1])
            g = self._semtab_ensure(_x.shape[-1], dev, cap=max(int(_x.shape[0]), 64))
            _x = _x / _x.norm(dim=-1, keepdim=True).clamp(min=EPS)
            if assign:
                _ids = _arange_c(_x.shape[0], device=dev)
                self._semtab_assign(_x, _ids, dev=dev)
            _c = g['cen'][:int(g['K'])]
            _d = (_x.unsqueeze(1) - _c.unsqueeze(0)).pow(2).sum(-1)
            return _d.argmin(dim=1)
        except Exception:
            return None

    def _semtab_maint(self, step, dev, sig=None, seg_ids=None):
        if os.environ.get('TABBY_LIB_SEMTAB', os.environ.get('TABBY_LIB', '0')) != '1':
            return False
        g = getattr(self, '_SEMTAB', None)
        if g is None:
            return False
        _N = max(1, int(os.environ.get('TABBY_LIB_SEMTAB_N', '2000')))
        _st = int(step if step is not None else 0)
        if _st <= 0 or _st % _N != 0 or int(g.get('last_rebuild', -1)) == _st:
            return False
        try:
            g['last_rebuild'] = _st
            if sig is None:
                g['needs_rebuild'] = True
                return False
            _x = sig.detach().float()
            if _x.dim() > 2:
                _x = _x.reshape(-1, _x.shape[-1])
            _x = _x / _x.norm(dim=-1, keepdim=True).clamp(min=EPS)
            _K = int(g['K'])
            _c = g['cen'][:_K].clone()
            _a = (_x.unsqueeze(1) - _c.unsqueeze(0)).pow(2).sum(-1).argmin(dim=1)
            _cnt = torch.zeros(_K, device=_c.device, dtype=torch.float32)
            _acc = torch.zeros_like(_c)
            _acc.index_add_(0, _a, _x)
            _cnt.index_add_(0, _a, torch.ones_like(_a, dtype=torch.float32))
            _okc = _cnt > 0
            _newc = torch.where(_okc.unsqueeze(-1), _acc / _cnt.clamp(min=1).unsqueeze(-1), _c)
            _newc = _newc / _newc.norm(dim=-1, keepdim=True).clamp(min=EPS)
            g['cen'][:_K] = _newc
            g['cnt'][:_K] = _cnt.to(g['cnt'].dtype)
            _a2 = (_x.unsqueeze(1) - _newc.unsqueeze(0)).pow(2).sum(-1).argmin(dim=1)
            _ids = _arange_c(_x.shape[0], device=_x.device) if seg_ids is None else seg_ids.reshape(-1).to(torch.long)
            _ids = _ids.clamp(0, int(g['cap']) - 1)
            g['seg2clu'][_ids] = _a2
            g['needs_rebuild'] = False
            if os.environ.get('TABBY_LIB_SEMTAB_DBG', '0') == '1':
                print('[SEMTAB] 梳理完成 step=%d ｜ 段=%d ｜ 簇=%d ｜ 空簇=%d' % (_st, int(_x.shape[0]), _K, int((_cnt == 0).sum())), flush=True)
            return True
        except Exception as _me:
            if os.environ.get('TABBY_LIB_SEMTAB_DBG', '0') == '1':
                print('[SEMTAB] 梳理失败 %r' % (_me,), flush=True)
            return False

    @staticmethod
    def dbloom_build(tok, P, bits=None, dev=None):
        import os as _o
        if _o.environ.get('TABBY_LIB_DBLOOM', '0') != '1':
            return None
        P = max(2, int(P))
        _bits = int(bits if bits else _o.environ.get('TABBY_LIB_DBLOOM_BITS', '4096'))
        (n, ch) = (int(tok.shape[0]), int(tok.shape[1]))
        _half = _bits // 2
        bl = torch.zeros(n, _bits, dtype=torch.bool, device=dev)
        a = tok[:, :-1].clamp(min=0)
        b = tok[:, 1:].clamp(min=0)
        okp = (tok[:, :-1] >= 0) & (tok[:, 1:] >= 0)
        h1 = a * 1000003 % 2147483647 % _half
        h2 = (a * 1000003 + b) % 2147483647 % _half + _half
        bl.scatter_(1, h1, okp)
        bl.scatter_(1, h2, okp)
        lvv = [bl]
        while lvv[-1].shape[0] > 1:
            x = lvv[-1]
            nn_ = int(x.shape[0])
            pad = -nn_ % P
            if pad:
                x = torch.cat([x, x[-1:].expand(pad, _bits)], dim=0)
            x = x.reshape(int(x.shape[0]) // P, P, _bits).any(dim=1)
            lvv.append(x)
        return lvv

    @staticmethod
    def dbloom_probe(bl, tok, P, qbits=None):
        import os as _o
        if bl is None or _o.environ.get('TABBY_LIB_DBLOOM', '0') != '1':
            return None
        _bits = int(bl[0].shape[1])
        _half = _bits // 2
        q = tok.clamp(min=0).reshape(-1)
        hq = q * 1000003 % 2147483647 % _half
        out = []
        for lay in bl:
            out.append(lay.index_select(1, hq).any(dim=1))
        return out

    def tree_descend(self, qb, lv, P, nc, ch, seg_i, has_tok=None, last5=None, qn=1, q_tok=None, bloom=None, sem=None, vbm=None, start_l=None, K=None):
        (B, PH, nq, _, HD) = qb.shape
        _HD0 = int(HD)
        dev = qb.device
        _QN = max(1, int(qn))
        if last5 is not None:
            _rk(last5, 'last5(_last)', 4, 'tree_descend')
        _last5_vals = last5 if last5 is not None else torch.full((B, 1, nc, ch, nc), -1.0, device=dev)
        _q = qb / qb.norm(dim=-1, keepdim=True).clamp(min=EPS)
        if os.environ.get('TABBY_QPROJ', '1') == '1' and len(lv) > 0 and (int(lv[0].shape[-1]) != int(HD)):
            try:
                _pj = _LIDX.get('proj')
                if _pj is not None:
                    _q = (_q.reshape(-1, int(HD)) @ _pj.to(_q.dtype)).reshape(B, PH, nq, ch, -1)
                    _q = _q / _q.norm(dim=-1, keepdim=True).clamp(min=EPS)
            except Exception as _qpe:
                if not globals().get('_QPROJ_ERR'):
                    globals()['_QPROJ_ERR'] = True
                    print('[QPROJ] err %r' % (_qpe,), flush=True)
        sel = torch.zeros(B, PH, nq, ch, dtype=torch.long, device=dev)
        _top = None
        self._tree_top = None
        off = _arange_c(P, device=dev)
        _bi = (_arange_c(B, device=dev).reshape(B, 1, 1, 1, 1) * PH + _arange_c(PH, device=dev).reshape(1, PH, 1, 1, 1)).expand(B, PH, nq, ch, P).reshape(-1)
        leaf_sc = None
        _n_lv = len(lv)
        if os.environ.get('TABBY_STARTL', '1') == '1' and start_l is None:
            try:
                _k = int(K) if K is not None else int(os.environ.get('TABBY_LIB_RMK_KMAX', '8'))
                start_l = self.k_start_level(_n_lv, _k, P)
            except Exception:
                start_l = None
        _klist = None
        if os.environ.get('TABBY_MULTIK', '1') == '1':
            try:
                _k1_ = int(os.environ.get('TABBY_LIB_RMK_KMIN', '4'))
                _k2_ = int(os.environ.get('TABBY_LIB_RMK_KMAX', '8'))
                _klist = self.k_activation(_n_lv, list(range(1, max(2, _k2_) + 1)))
                if not globals().get('_MK_SAID'):
                    globals()['_MK_SAID'] = True
                    print('[MULTIK] 每层激活：%s' % {k: sorted(v) for (k, v) in sorted(_klist.items(), reverse=True)}, flush=True)
            except Exception as _mke:
                _klist = None
        _l0 = int(start_l) if start_l is not None else _n_lv - 1
        _l0 = max(1, min(_n_lv - 1, _l0))
        if not globals().get('_SL_SAID'):
            globals()['_SL_SAID'] = True
            print('[STARTL] 起点层动态：层数=%d K=%s ⇒ 起点第%d层' % (_n_lv, K if K is not None else 'auto', _l0), flush=True)
        for l in range(_l0, 0, -1):
            chd = lv[l - 1]
            n_ch = chd.shape[2]
            idx = (sel.unsqueeze(-1) * P + off).clamp(max=n_ch - 1)
            flat = _bi * n_ch + idx.reshape(-1)
            _cD = int(chd.shape[-1])
            cand = chd.reshape(B * PH * n_ch, _cD)[flat].reshape(B, PH, nq, ch, P, _cD)
            sc = (cand * _q.unsqueeze(-2)).sum(-1)
            if bloom is not None and q_tok is not None:
                try:
                    _bl = bloom[l - 1] if l - 1 < len(bloom) else bloom[0]
                    _bb = int(_bl.shape[-1]) * 64
                    _hf = _bb // 2
                    if _bl.dim() == 3:
                        _lay = _bl
                    else:
                        _lay = _bl.reshape(-1, int(_bl.shape[-1]))
                    _qt = q_tok.reshape(B, PH, nq, ch).clamp(min=0)
                    _qh = _qt * 1000003 % 2147483647 % _hf
                    _qh = _qh.unsqueeze(-1).expand(B, PH, nq, ch, P).reshape(-1)
                    if _lay.dim() == 3:
                        _nl3 = int(_lay.shape[1])
                        _fo = flat.reshape(-1)
                        _fb = (_fo // _nl3).clamp(0, int(_lay.shape[0]) - 1)
                        _fr = (_fo % _nl3).clamp(0, _nl3 - 1)
                        _layidx = (_fb, _fr)
                        _fn = None
                    else:
                        _layidx = None
                        _fn = flat.reshape(-1).clamp(0, _lay.shape[0] - 1)
                    _wq5 = torch.div(_qh, 63, rounding_mode='floor').clamp(0, int(_lay.shape[-1]) - 1)
                    _bq5 = _qh % 63
                    if _lay.dim() == 3:
                        _bits = _lay[_fb, _fr][:, _wq5]
                    else:
                        _bits = _lay[_fn, _wq5]
                    _pr = (_bits >> _bq5 & 1 > 0).reshape(B, PH, nq, ch, P)
                    sc = torch.where(_pr, sc, torch.full_like(sc, -1000000000.0))
                except Exception:
                    pass
        if not globals().get('_KD_SAID'):
            globals()['_KD_SAID'] = True
            try:
                print('[KD] KAND 条件：KAND=%s _klist=%s l=%s vbm=%s(lvl1=%s) q_tok=%s' % (os.environ.get('TABBY_KAND', '1'), _klist, l, type(vbm).__name__ if vbm is not None else None, len(vbm) if vbm is not None else None, type(q_tok).__name__ if q_tok is not None else None), flush=True)
            except Exception as _kde:
                print('[KD] err %r' % (_kde,), flush=True)
        if os.environ.get('TABBY_KAND', '1') == '1' and _klist is not None and (l in _klist) and (vbm is not None) and (l - 1 < len(vbm)) and (q_tok is not None):
            try:
                _ks_here = _klist[l]
                _vt_l = vbm[l - 1]
                _qbase = q_tok.reshape(-1).to(torch.long).clamp(0, self._VBM_BITS - 1)
                _hit_all = None
                for _kk in _ks_here:
                    _tok = _qbase
                    _wq = torch.div(_tok, 63, rounding_mode='floor')
                    _bq = _tok % 63
                    _hq = (_vt_l[:, _wq].permute(1, 0) >> _bq.unsqueeze(1) & 1).to(torch.bool)
                    _hit_all = _hq if _hit_all is None else _hit_all & _hq
                    if _hit_all is not None and (not bool(_hit_all.any())):
                        break
                if _hit_all is not None:
                    _kand_n = int(_hit_all.sum())
                    if not globals().get('_KAND_SAID'):
                        globals()['_KAND_SAID'] = True
                        print('[KAND] 第%d层激活 K=%s ⇒ 位图 AND 命中 %d 个节点' % (l, _ks_here, _kand_n), flush=True)
            except Exception as _kae:
                if not globals().get('_KAND_ERR'):
                    globals()['_KAND_ERR'] = True
                    print('[KAND] err %r' % (_kae,), flush=True)
            if sem is not None:
                try:
                    (_qc, _ncl) = sem
                    _nc = _ncl[l - 1].reshape(B, PH, n_ch)
                    _qq = _qc.reshape(B, PH, nq)
                    _sm5 = _qq.unsqueeze(-1) == _nc.unsqueeze(-2)
                    _sm5 = _sm5.unsqueeze(3).expand(B, PH, nq, ch, n_ch)
                    _idx4 = idx.reshape(B, PH, nq, ch, P)
                    _smc = torch.gather(_sm5, -1, _idx4)
                    _w2 = float(os.environ.get('TABBY_LIB_SEMTAB_BONUS', '1.0'))
                    sc = sc + _w2 * _smc.to(sc.dtype)
                except Exception:
                    pass
                except Exception:
                    pass
            _use_vbm = os.environ.get('TABBY_VBMLEAF', '1') == '1' and vbm is not None and (q_tok is not None) and (l - 1 < len(vbm))
            if l == 1 and _use_vbm:
                try:
                    _vt = vbm[l - 1]
                    _q2 = q_tok.reshape(-1).to(torch.long).clamp(0, self._VBM_BITS - 1)
                    _wq = torch.div(_q2, 63, rounding_mode='floor')
                    _bq = _q2 % 63
                    _hitq = (_vt[:, _wq].permute(1, 0) >> _bq.unsqueeze(1) & 1).to(torch.bool)
                    _ht = _hitq.to(sc.dtype)
                    if not globals().get('_VBMLEAF_SAID'):
                        globals()['_VBMLEAF_SAID'] = True
                        print('[VBMLEAF] 叶子层已改用词表位图（精确、只查 1 位）', flush=True)
                except Exception as _veq:
                    if not globals().get('_VBMLEAF_ERR'):
                        globals()['_VBMLEAF_ERR'] = True
                        print('[VBMLEAF] err %r ⇒ 回退 has_tok' % (_veq,), flush=True)
                    _ht = None
            else:
                _ht = None
            if l == 1 and has_tok is not None and (_ht is None):
                _rk(has_tok, 'has_tok', 4, 'leaf-hash')
                _ht5 = has_tok.reshape(B, 1, nc, ch, nc).expand(B, PH, nq, ch, nc)
                _ht = torch.gather(_ht5, -1, idx).to(sc.dtype)
                _rk(_last5_vals, '_last5_vals', 4, 'pos-score')
                _last5_5d = _last5_vals.reshape(B, 1, nc, ch, nc)
                _pos5 = _arange_c(nc, device=dev).reshape(1, 1, 1, 1, nc).to(sc.dtype) * ch + _last5_5d
                _pv = torch.gather(_pos5.expand(B, PH, nq, ch, nc), -1, idx).to(sc.dtype)
                _sc_leaf = torch.where(_ht > 0, _pv, torch.full_like(_pv, -1.0))
                if os.environ.get('TABBY_T1BLOOM', '1') == '1' and _ht is not None:
                    sc = torch.where(_ht > 0, sc + 10000.0, sc)
                elif _ht is not None:
                    sc = torch.where(_ht > 0, sc + 10000.0, sc)
                if getattr(self, '_leafhash_said', False) is not True:
                    self._leafhash_said = True
                    info_dbg = 'leafhash on: has_tok 命中率=%.4f' % float((_ht > 0).to(torch.float32).mean())
                    print('[LEAFHASH] ' + info_dbg, flush=True)
            cov = P ** (l - 1)
            avail = (idx + 1) * cov <= seg_i.unsqueeze(-1)
            sc = sc.masked_fill(~avail, float('-inf'))
            _any = torch.isfinite(sc).any(-1)
            _best = sc.argmax(-1, keepdim=True)
            if l == 1:
                if os.environ.get('TABBY_TOPKFIX', '1') == '1':
                    _top = None
                else:
                    _top = torch.topk(sc, min(int(sel.shape[-1]) if False else _QN, P), dim=-1).indices
                if _top is not None:
                    _top = torch.gather(idx, -1, _top)
                self._tree_top = _top
            sel = torch.gather(idx, -1, _best).squeeze(-1)
            sel = torch.where(_any, sel, torch.zeros_like(sel))
            if l == 1:
                leaf_sc = torch.gather(sc, -1, _best).squeeze(-1)
        if leaf_sc is None:
            leaf_sc = torch.zeros(B, PH, nq, ch, device=dev, dtype=qb.dtype)
        return (sel, leaf_sc, _top)

    def _libidx_ensure(self, ch, D, PH, HD, dev, cap):
        g = _LIDX
        _hard = max(2, int(cap))
        if LIB_IDX_MAXSEG > 0:
            _hard = min(_hard, int(LIB_IDX_MAXSEG))
        if g.get('proj') is not None and g.get('cap') == _hard and (g.get('ch') == int(ch)) and (g.get('D') == int(D)) and (g.get('PH') == int(PH)) and (g.get('HD') == int(HD)) and (g.get('dev') == dev):
            return
        _P = max(2, int(LIB_IDX_P))
        _SIG = max(4, int(LIB_IDX_SIG))
        gg = torch.Generator().manual_seed(20260929)
        pr = torch.randn(int(HD), _SIG, generator=gg).to(dev)
        pr = pr / pr.norm(dim=0, keepdim=True).clamp(min=EPS)
        g.clear()
        g.update({'proj': pr, 'cap': _hard, 'hard': _hard, 'grow_n': 0, 'ch': int(ch), 'D': int(D), 'PH': int(PH), 'HD': int(HD), 'dev': dev, 'P': _P, 'SIG': _SIG, 'base': int(self.p3r_i0), 'm': 0, 'lv': [], 'upd': 0, 'ms': 0.0, 'seg_n': 0, 'levels': 0, 'q_ok': 0})
        if os.environ.get('TABBY_ALLOCFULL', '1') == '1':
            g['alloc'] = int(_hard)
        else:
            g['alloc'] = int(min(_hard, max(4096, _P * _P)))
        (_c, _l) = (int(g['alloc']), 0)
        while _c > 1:
            _c = (_c + _P - 1) // _P
            _l += 1
            g['lv'].append(torch.zeros(int(_c), _SIG, device=dev))
        g['levels'] = _l + 1
        if os.environ.get('TABBY_FIXCLEAR', '1') == '1':
            try:
                self._prealloc_tables(g, int(_hard), dev)
            except Exception as _fce:
                if not globals().get('_FIXCLEAR_ERR'):
                    globals()['_FIXCLEAR_ERR'] = True
                    print('[FIXCLEAR] err %r' % (_fce,), flush=True)

    def _prealloc_tables(self, g, S, dev):
        _P0 = max(2, int(self.lib_hcm_m))
        _nodes = [int(S)]
        _cur = int(S)
        while _cur > 1:
            _cur = (_cur + _P0 - 1) // _P0
            _nodes.append(_cur)
        g['alloc'] = int(S)
        g['P'] = _P0
        if os.environ.get('TABBY_SEGSIG_INIT', '1') == '1':
            _sd = int(g.get('SIG', 0) or 0)
            if _sd <= 0:
                _sd = max(4, int(os.environ.get('TABBY_LIB_IDX_SIG', '32')))
            g['segsig'] = [torch.zeros(int(S), _sd, dtype=torch.float16, device=dev)]
            g['segsig_d'] = _sd
            print('[SEGSIG_INIT] 段摘要常驻已分配：%d 段 × %d 维 fp16 = %.2f GB' % (int(S), _sd, int(S) * _sd * 2 / 2 ** 30), flush=True)
        _w0 = (self._VBM_BITS + 62) // 63
        _bits0 = int(os.environ.get('TABBY_LIB_DBLOOM_BITS', '4096'))
        _vb = []
        _bl = []
        for (_i, _nn) in enumerate(_nodes):
            if _nn > 50000 or _i <= 1:
                _vb.append(torch.zeros(2, _w0, dtype=torch.int64, device=dev))
                _bl.append(torch.zeros(2, _bits0 // 64, dtype=torch.int64, device=dev))
            else:
                _vb.append(torch.zeros(_nn, _w0, dtype=torch.int64, device=dev))
                _bl.append(torch.zeros(_nn, _bits0 // 64, dtype=torch.int64, device=dev))
        g['vbm'] = _vb
        g['vbm_bits'] = self._VBM_BITS
        g['bloom'] = _bl
        g['dbloom_bits'] = _bits0
        _mb = sum((int(x.numel()) * x.element_size() for x in _vb + _bl)) / 2 ** 20
        print('[PREALLOC] 随环预分配：%d 层 节点=%s ⇒ 位图+布隆 = %.1f MB' % (len(_nodes), _nodes[:8], _mb), flush=True)

    def _libidx_grow(self, need, dev):
        g = _LIDX
        _P = int(g['P'])
        _hard = int(g.get('hard', 0) or 0)
        _new = max(int(g.get('alloc', 0)), 2)
        while _new < int(need):
            _new *= 2
            if _hard > 0 and _new >= _hard:
                _new = _hard
                break
        if _new <= int(g.get('alloc', 0)):
            return False
        _old = g['lv']
        (_c, _lv2) = (int(_new), [])
        while _c > 1:
            _c = (_c + _P - 1) // _P
            _lv2.append(torch.zeros(int(_c), int(g['SIG']), device=dev))
        for (_l, _t) in enumerate(_old):
            if _l < len(_lv2):
                _k = min(int(_t.shape[0]), int(_lv2[_l].shape[0]))
                _lv2[_l][:_k] = _t[:_k]
        g['lv'] = _lv2
        g['alloc'] = int(_new)
        g['grow_n'] = int(g.get('grow_n', 0)) + 1
        return True

    def _libidx_seg_sig(self, rows, ch, D, PH, HD, dev):
        _it0 = time.perf_counter() if os.environ.get('TABBY_LIB_INSTR') == '1' else None
        try:
            return self._libidx_seg_sig_impl(rows, ch, D, PH, HD, dev)
        finally:
            if _it0 is not None:
                _SEG['sig_cnt'] = _SEG.get('sig_cnt', 0) + 1
                _SEG['sig_ms'] = _SEG.get('sig_ms', 0.0) + (time.perf_counter() - _it0) * 1000.0

    def _libidx_seg_sig_impl(self, rows, ch, D, PH, HD, dev):
        g = _LIDX
        _r0 = rows.reshape(-1).to(torch.long)
        _BS = int(os.environ.get('TABBY_LIB_IDXBATCH', '512'))
        if _BS > 0 and int(_r0.numel()) > _BS:
            _outs = []
            for _i in range(0, int(_r0.numel()), _BS):
                _outs.append(self._libidx_seg_sig(_r0[_i:_i + _BS], ch, D, PH, HD, dev))
            return torch.cat(_outs, dim=0)
        _r = _r0
        _ids = self._ringview(_r, _DEV0).to(torch.long)
        _x = self._p3r_vec(_ids.reshape(-1))
        _xr = _x.reshape(_r.numel(), int(ch), int(PH) * int(HD))
        if os.environ.get('TABBY_LIB_IDFW', '1' if os.environ.get('TABBY_ENIDF', '1') == '1' else '0') == '1':
            try:
                _n_now = int(getattr(self, 'p3r_n', 0) or 0)
                _cache = g.get('idf_cache')
                _inc_on = os.environ.get('TABBY_INCFREQ', '1') == '1'
                if _cache is None or _cache[0] != _n_now:
                    _prev = _cache
                    if _inc_on and _prev is not None and (_prev[0] < _n_now) and (_n_now - _prev[0] <= 4096) and (_prev[2] is not None):
                        _newids = self._ringview(slice(max(int(_prev[0]), 0), _n_now), _DEV0).reshape(-1).to(torch.long)
                        _cnt = _prev[2].clone()
                        if _newids.numel():
                            _cnt = _cnt + torch.bincount(_newids.clamp(min=0), minlength=50257).to(torch.float32)
                        _N = float(_prev[3]) + float(_newids.numel())
                    else:
                        _all = self._ringview(slice(0, max(_n_now, 0)), _DEV0).reshape(-1).to(torch.long)
                        if _all.numel():
                            _cnt = torch.bincount(_all.clamp(min=0), minlength=50257).to(torch.float32)
                        else:
                            _cnt = torch.zeros(50257, device=dev)
                        _N = float(_all.numel())
                        _idf = torch.log((_N + 1.0) / (_cnt + 1.0)) + 1.0
                        _idf = _idf.clamp(0.0, float(os.environ.get('TABBY_LIB_IDFW_CLAMP', '20')))
                        _ia = float(os.environ.get('TABBY_LIB_IDFW_ALPHA', '5.0'))
                        _im = _idf.mean()
                        if float(_im) > 0:
                            _idf = _idf / _im
                            if _ia != 1.0:
                                _idf = _idf.clamp(min=1e-06) ** _ia
                                _idf = _idf / _idf.mean()
                    g['idf_cache'] = (_n_now, _idf, _cnt, _N)
                    _cache = g['idf_cache']
                _idf = _cache[1].to(_ids.device)
                _w = _idf[_ids.clamp(min=0, max=50256)]
                if os.environ.get('TABBY_LIB_MIXIDF', '0') == '1':
                    _sp = getattr(self, 'p3r_surp', None)
                    _bmax = float(os.environ.get('TABBY_LIB_MIXIDF_BETA', '1.0'))
                    _S0 = float(os.environ.get('TABBY_LIB_MIXIDF_S0', '2000'))
                    _S1 = float(os.environ.get('TABBY_LIB_MIXIDF_S1', '8000'))
                    _stp = float(_P3R_G.get('k5_step', 0) or 0)
                    if os.environ.get('TABBY_LIB14_QIDF', '1') == '1':
                        _ce0 = float(globals().get('_LIB14_CE0', 0.0) or 0.0)
                        _ceN = float(locals().get('_LIB14_CENOW', 0.0) or 0.0)
                        if _ce0 > 0.0 and _ceN > 0.0:
                            _wgt = max(0.0, min(1.0, (_ce0 - _ceN) / max(_ce0 * 0.3, 1e-06)))
                        else:
                            _wgt = max(0.0, min(1.0, (_stp - _S0) / max(_S1 - _S0, 1.0)))
                    else:
                        _wgt = max(0.0, min(1.0, (_stp - _S0) / max(_S1 - _S0, 1.0)))
                    _beta = _bmax * _wgt
                    _P3R_G['mixidf_beta'] = _beta
                    if _sp is not None and _beta > 0.0:
                        _r0i = int(self.p3r_i0)
                        _rr = (_r.reshape(-1).to(torch.long) + _r0i) % int(_sp.numel())
                        _sv = _sp[_rr].clamp(min=0.001).reshape(-1)
                        _sv = _sv / _sv.mean().clamp(min=1e-09)
                        _svb = _sv.clamp(min=0.001) ** _beta
                        _svb = _svb / _svb.mean().clamp(min=1e-09)
                        _w = _w * _svb.reshape(-1, 1)
                _s = (_xr * _w.unsqueeze(-1)).sum(dim=1).reshape(_r.numel(), int(PH), int(HD)).sum(dim=1)
            except Exception as _idf_e:
                _s = _xr.sum(dim=1).reshape(_r.numel(), int(PH), int(HD)).sum(dim=1)
                if g.get('idf_err') is None:
                    g['idf_err'] = repr(_idf_e)[:60]
        else:
            _s = _xr.sum(dim=1).reshape(_r.numel(), int(PH), int(HD)).sum(dim=1)
        _sp = _s @ g['proj']
        _sp = _sp / _sp.norm(dim=-1, keepdim=True).clamp(min=EPS)
        return _sp

    def _decay_maint(self, step, dev):
        if os.environ.get('TABBY_LIB_DECAYMAINT', '1') != '1':
            return 0
        try:
            import math as _mth
            g = _LIDX
            if g.get('proj') is None:
                return 0
            _N = int(self.p3r_n)
            if _N <= 0:
                return 0
            _cap = int(g.get('cap', 0))
            _theta = float(os.environ.get('TABBY_LIB_DECAY_THETA', '0.90'))
            _Bmin = int(os.environ.get('TABBY_LIB_DECAY_BMIN', '4'))
            _Bmax = int(os.environ.get('TABBY_LIB_DECAY_BMAX', '200000'))
            _lam = globals().get('_DECAY_LAM', None)
            if _lam is None:
                _lam = float(os.environ.get('TABBY_LIB_DECAY_LAM0', '1.0e-3'))
            if step % 50 == 0:
                try:
                    _i0 = int(_N // 2)
                    _r0 = _arange_c(_i0, min(_i0 + 1, _N), device=dev)
                    _new_sig = self._libidx_seg_sig(_r0, g['ch'], g['D'], g['PH'], g['HD'], dev)
                    _old = _LIDX.get('lv0')
                    if _old is not None and int(_old.shape[0]) > _i0:
                        _a = _new_sig.reshape(-1).float()
                        _b = _old[_i0].reshape(-1).float()
                        _cs = float(_a @ _b / (_a.norm() * _b.norm() + 1e-09))
                        _lam_meas = max(0.0, 1.0 - _cs) / 50.0
                        _DECAY = globals().setdefault('_DECAY_EMA', _lam_meas)
                        globals()['_DECAY_EMA'] = 0.9 * _DECAY + 0.1 * _lam_meas
                        _lam = globals()['_DECAY_EMA']
                        globals()['_DECAY_LAM'] = _lam
                except Exception:
                    pass
            _B = int(max(_Bmin, min(_Bmax, _lam * _N / max(1e-09, 1.0 - _theta))))
            _c = int(globals().get('_DECAY_CUR', 0))
            _P = max(2, int(self.lib_hcm_m))
            _done = 0
            _BS = max(64, int(os.environ.get('TABBY_LIB_PORRIDGE_BS', '512')))
            _nlv = 0
            for _s0 in range(0, _B, _BS):
                _b = min(_BS, _B - _s0)
                _idx = (_c + _s0 + _arange_c(_b, device=dev)) % max(1, _N)
                _sg = self._libidx_seg_sig(_idx, g['ch'], g['D'], g['PH'], g['HD'], dev)
                for _l in range(1, int(g.get('L', 1)) + 1):
                    _pw = _P ** _l
                    _par = torch.unique((_idx // _pw).to(torch.long))
                    if int(_par.numel()) == 0:
                        break
                    _lo = int(_par.min().item())
                    _hi = int(_par.max().item()) + 1
                    _fs = _lo * _pw
                    _fe = min((_hi - _lo) * _pw + _fs, _N)
                    if _fs >= _N:
                        break
                    _ch = _arange_c(_fs, _fe, device=dev)
                    if int(_ch.numel()) == 0:
                        break
                    _sub = self._libidx_seg_sig(_ch, g['ch'], g['D'], g['PH'], g['HD'], dev)
                    _cnt = int(_sub.shape[0]) // _pw
                    if _cnt <= 0:
                        break
                    _sub = _sub[:_cnt * _pw].reshape(_cnt, _pw, -1).sum(dim=1)
                    _sub = _sub / _sub.norm(dim=-1, keepdim=True).clamp(min=EPS)
                    _lv = g.get('lv%d' % _l)
                    if _lv is None or int(_lv.shape[0]) < _hi:
                        break
                    _lv[_lo:_hi] = _sub.to(_lv.dtype)
                    _nlv += 1
                _done += int(_b)
            globals()['_DECAY_CUR'] = (_c + _B) % max(1, _N)
            if not globals().get('_DM_SAID'):
                globals()['_DM_SAID'] = True
                print('[DECAY] 新版增量维护已启用: theta=%.2f lam=%.2e B=%d/步 N=%d' % (_theta, _lam, _B, _N), flush=True)
            return _B
        except Exception as _dme:
            if not globals().get('_DM_ERR'):
                globals()['_DM_ERR'] = True
                print('[DECAY] 失败: %r' % (_dme,), flush=True)
            return 0

    def _porridge_maint(self, step, dev, sig_force=False):
        if os.environ.get('TABBY_LIB_PORRIDGE_MAINT', '0') != '1':
            return 0
        g = _LIDX
        if g.get('proj') is None:
            return 0
        _N = max(1, int(os.environ.get('TABBY_LIB_PORRIDGE_EVERY', '2000')))
        _st = int(step if step is not None else 0)
        if _st <= 0 or _st % _N != 0 or int(g.get('porridge_last', -1)) == _st:
            return 0
        g['porridge_last'] = _st
        n = min(int(self.p3r_n), int(g.get('cap', 0)))
        if n <= 0:
            return 0
        _t0 = time.perf_counter()
        _BS = max(64, int(os.environ.get('TABBY_LIB_PORRIDGE_BS', '512')))
        _sig = []
        try:
            for _i in range(0, n, _BS):
                _r = _arange_c(_i, min(_i + _BS, n), device=dev)
                _sig.append(self._libidx_seg_sig(_r, g['ch'], g['D'], g['PH'], g['HD'], dev))
            _S = torch.cat(_sig, dim=0) if _sig else None
        except Exception as _se:
            print('[PORRIDGE] 签名重算失败（不静默）: %r' % (_se,), flush=True)
            return 0
        if _S is None or _S.shape[0] < n:
            return 0
        _P = int(g['P'])
        lvbl = g.get('bloom')
        lv = g.get('lv') or []
        if not lv:
            return 0
        cur = _S
        for _l in range(len(lv)):
            _n0 = int(cur.shape[0])
            if _n0 <= 1:
                break
            _pad = -_n0 % _P
            if _pad:
                cur = torch.cat([cur, torch.zeros(_pad, cur.shape[-1], device=dev)], dim=0)
            _nn = int(cur.shape[0]) // _P
            _sum = cur.reshape(_nn, _P, -1).sum(dim=1)
            _sum = _sum / _sum.norm(dim=-1, keepdim=True).clamp(min=EPS)
            _cap_l = int(lv[_l].shape[0])
            _k = min(_nn, _cap_l)
            if _k > 0:
                lv[_l][:_k] = _sum[:_k]
                if _k < _cap_l:
                    lv[_l][_k:] = 0
            cur = _sum
        g['lv'] = lv
        try:
            _sok = self._semtab_maint(_st, dev, sig=_S)
            if not _sok and (not getattr(self, '_semtab_said', False)):
                self._semtab_said = True
                _sg = getattr(self, '_SEMTAB', None)
                print('[PORRIDGE] 方案B 重聚类未执行（非静默）: last_rebuild=%s' % ((_sg or {}).get('last_rebuild'),), flush=True)
        except Exception as _sme:
            if not getattr(self, '_semtab_err_said', False):
                self._semtab_err_said = True
                print('[PORRIDGE] 方案B 重聚类异常（不静默）: %r' % (_sme,), flush=True)
        _ms = (time.perf_counter() - _t0) * 1000.0
        g['porridge_ms'] = _ms
        g['porridge_n'] = n
        _P3R_G['porridge_last'] = _st
        print('[PORRIDGE] 粥维护完成 step=%d 段=%d 层=%d 耗时=%.0fms' % (_st, n, len(lv), _ms), flush=True)
        return n

    def _libidx_update(self, ch, D, PH, HD, dev):
        if not globals().get('_DS_SAID'):
            globals()['_DS_SAID'] = True
            try:
                _dsg = _LIDX
                print('[DS] segsig=%s ｜ segsig_n=%s ｜ vbm=%s ｜ bloom=%s ｜ keys=%s' % (type(_dsg.get('segsig')).__name__ if _dsg.get('segsig') is not None else None, _dsg.get('segsig_n'), len(_dsg.get('vbm')) if _dsg.get('vbm') is not None else None, len(_dsg.get('bloom')) if _dsg.get('bloom') is not None else None, sorted([k for k in _dsg.keys()])[:16]), flush=True)
            except Exception as _dse:
                print('[DS] err %r' % (_dse,), flush=True)
        '8-2 增量生长：只把新退役段挂到叶子，并只上卷受影响的祖先。\n        代价 ∝ 新增段数 × 层数 × P，与总段数 N 无关（V3 判据）。'
        g = _LIDX
        if g.get('proj') is None:
            return 0
        if int(self.p3r_i0) != int(g.get('base', 0)):
            _nb = int(self.p3r_i0)
            if not getattr(self, '_libidx_rebase_said', False):
                self._libidx_rebase_said = True
                print('[LIBIDX-REBASE] 环地址原点前移 %d → %d ⇒ 索引按新 base 重建' % (int(g.get('base', 0)), _nb), flush=True)
            (g['base'], g['m']) = (_nb, 0)
        n = min(int(self.p3r_n), int(g['cap']))
        m = int(g['m'])
        if n <= m:
            return 0
        if n > int(g.get('alloc', 0)):
            self._libidx_grow(n, dev)
            if n > int(g.get('alloc', 0)):
                n = int(g['alloc'])
        _DB_ON = os.environ.get('TABBY_LIB_DBLOOM', '0') == '1'
        _t0 = time.perf_counter()
        _P = int(g['P'])
        lv = g['lv']
        try:
            self._vbm_alloc(g, lv, dev)
        except Exception as _ve2:
            if g.get('vbm_err') is None:
                g['vbm_err'] = repr(_ve2)[:80]
        _ar = _arange_c(_P, device=dev)
        par1 = torch.unique(_arange_c(m, n, device=dev) // _P)
        G = int(par1.numel())
        kids = (par1.reshape(-1, 1) * _P + _ar).reshape(-1)
        kvalid = kids < n
        sig = self._libidx_seg_sig(kids.clamp(max=max(n - 1, 0)), ch, D, PH, HD, dev)
        sig = torch.where(kvalid.reshape(-1, 1), sig, torch.zeros_like(sig))
        s = sig.reshape(G, _P, int(g['SIG'])).sum(dim=1)
        s = s / s.norm(dim=-1, keepdim=True).clamp(min=EPS)
        if lv:
            lv[0][par1] = s
        cur = par1
        for _l in range(1, len(lv)):
            par = torch.unique(cur // _P)
            G2 = int(par.numel())
            k2 = (par.reshape(-1, 1) * _P + _ar).reshape(-1)
            _src = lv[_l - 1]
            kv = _src[k2.clamp(max=max(int(_src.shape[0]) - 1, 0))]
            s2 = kv.reshape(G2, _P, int(g['SIG'])).sum(dim=1)
            s2 = s2 / s2.norm(dim=-1, keepdim=True).clamp(min=EPS)
            lv[_l][par] = s2
            cur = par
        if _DB_ON:
            try:
                _nbl = self._dbloom_update(g, m, n, dev)
                g['dbloom_levels'] = _nbl
                try:
                    self._vbm_update(g, m, n, dev, pos0=self.p3r_i0)
                except Exception as _ve:
                    if g.get('vbm_err') is None:
                        g['vbm_err'] = repr(_ve)[:80]
                        print('[VBM] 更新失败: %r' % (_ve,), flush=True)
            except Exception as _dbe:
                if g.get('dbloom_err') is None:
                    g['dbloom_err'] = repr(_dbe)[:80]
                    import traceback as _tbDB
                    _tbDB.print_exc()
                    print('[DBLOOM] 增量维护失败（不静默）: %r' % (_dbe,), flush=True)
            try:
                if os.environ.get('TABBY_WIRESIG', '1') == '1':
                    _sgt = g.get('segsig')
                    if _sgt is not None and int(n) > int(m):
                        _rows = torch.arange(int(m), int(n), device=dev)
                        _sg2 = self._libidx_seg_sig(_rows, int(g['ch']), int(g['D']), int(g['PH']), int(g['HD']), dev)
                        _sg2 = _sg2.to(_sgt[0].dtype)
                        _nw = min(int(_sg2.shape[0]), int(_sgt[0].shape[0]) - int(m))
                        if _nw > 0:
                            _sgt[0][int(m):int(m) + _nw] = _sg2[:_nw]
                            g['segsig_n'] = int(g.get('segsig_n', 0)) + _nw
                            _sgn = int(g['segsig_n'])
                            if _sgn % 64 == 0 or _sgn <= 32:
                                print('[WIRESIG] 已写入 %d 段摘要（本次 +%d）' % (_sgn, _nw), flush=True)
            except Exception as _wse:
                if not globals().get('_WIRESIG_ERR'):
                    globals()['_WIRESIG_ERR'] = True
                    print('[WIRESIG] err %r' % (_wse,), flush=True)
        g['m'] = int(n)
        g['seg_n'] = int(n)
        g['levels'] = int(self.tree_levels(max(int(n), 2), _P))
        g['upd'] = int(n - m)
        g['ms'] = (time.perf_counter() - _t0) * 1000.0
        return int(n - m)

    @staticmethod
    def _idx_kernel(q, cand, mode):
        if mode == 'ctr':
            qc = q - q.mean(dim=-1, keepdim=True)
            cc = cand - cand.mean(dim=-1, keepdim=True)
            return (cc * qc.unsqueeze(-2)).sum(-1)
        if mode == 'phase':
            qc = q - q.mean(dim=-1, keepdim=True)
            cc = cand - cand.mean(dim=-1, keepdim=True)
            qsd = qc.std(dim=-1, keepdim=True, unbiased=False).clamp(min=EPS)
            csd = cc.std(dim=-1, keepdim=True, unbiased=False).clamp(min=EPS)
            ps = float(LIB_PSCALE)
            thq = math.pi * ps * torch.tanh(qc / qsd)
            thk = math.pi * ps * torch.tanh(cc / csd)
            return (thq.cos() * thk.cos()).sum(-1) + (thq.sin() * thk.sin()).sum(-1)
        if mode == 'amp':
            _d = q.shape[-1]
            _w = torch.linspace(0.5, 1.5, _d, device=q.device, dtype=q.dtype)
            return (cand * q.unsqueeze(-2) * _w).sum(-1)
        return (cand * q.unsqueeze(-2)).sum(-1)
    _VBM_BITS = 50257

    def _vbm_alloc(self, g, lv_nodes, dev):
        if os.environ.get('TABBY_VBM', '1') != '1':
            return None
        _w = (self._VBM_BITS + 62) // 63
        cur = g.get('vbm')
        if os.environ.get('TABBY_VBMNOLEAF', '1') == '1' and len(lv_nodes) > 1:
            _need_full = [int(x.shape[0]) for x in lv_nodes]
            need = [2] + _need_full[1:]
        else:
            need = [int(x.shape[0]) for x in lv_nodes]
        if cur is not None and len(cur) == len(need) and all((int(cur[i].shape[0]) >= need[i] for i in range(len(need)))):
            return cur
        out = []
        for (i, nn) in enumerate(need):
            out.append(torch.zeros(max(int(nn), 2), _w, dtype=torch.int64, device=dev))
        g['vbm'] = out
        g['vbm_bits'] = self._VBM_BITS
        print('[VBM] 词表位图已分配：%d 层，每层节点数=%s' % (len(out), need[:8]), flush=True)
        return out

    def _vbm_query(self, g, lvl, tok_k, dev):
        if os.environ.get('TABBY_VBM', '1') != '1':
            return None
        vbm = g.get('vbm')
        if vbm is None or lvl >= len(vbm):
            return None
        tgt = vbm[lvl]
        N = int(tgt.shape[0])
        (B, K) = (int(tok_k.shape[0]), int(tok_k.shape[1]))
        res = torch.ones(B, N, dtype=torch.bool, device=dev)
        for k in range(K):
            t = tok_k[:, k].to(torch.long).clamp(0, self._VBM_BITS - 1)
            wi = torch.div(t, 63, rounding_mode='floor')
            bi = t % 63
            hit = (tgt[:, wi].permute(1, 0) >> bi.unsqueeze(1) & 1).to(torch.bool)
            res = res & hit
            if not bool(res.any()):
                break
        return res

    def _vbm_update(self, g, m, n, dev, pos0=None):
        if os.environ.get('TABBY_R0GUARD', '1') == '1':
            try:
                _gm = globals().setdefault('_VBM_GUARD', {})
                if _gm.get('p0') == int(pos0):
                    _gm['skip'] = int(_gm.get('skip', 0)) + 1
                    return 0
                _gm['p0'] = int(pos0)
            except Exception:
                pass
                if not globals().get('_VBM_P_SAID'):
                    globals()['_VBM_P_SAID'] = True
                    print('[VBMP] 首次更新 m=%d n=%d' % (int(m), int(n)), flush=True)
                _gm['calls'] = int(_gm.get('calls', 0)) + 1
                if int(_gm['calls']) % 20 == 0:
                    print('[VBMP] calls=%d skip=%d m=%d n=%d' % (int(_gm['calls']), int(_gm.get('skip', 0)), int(m), int(n)), flush=True)
            except Exception:
                pass
        '新增段 m..n ⇒ 叶层置位 + 沿路径 OR 上卷'
        if os.environ.get('TABBY_VBM', '1') != '1':
            return 0
        vbm = g.get('vbm')
        if vbm is None:
            return 0
        P = int(g['P'])
        chans = self._ringview(slice(m, n), _DEV0)
        if chans.numel() == 0:
            return 0
        cur = chans.reshape(-1).to(torch.long)
        cur = cur[(cur >= 0) & (cur < self._VBM_BITS)]
        if int(cur.numel()) == 0:
            return 0
        _vt0 = time.perf_counter() if os.environ.get('TABBY_VBMT') == '1' else None
        _w = (self._VBM_BITS + 62) // 63
        _g0 = globals().setdefault('_VBM_TMP', {})
        bl = _g0.get('bl')
        if bl is None or int(bl.shape[1]) != int(_w) or bl.device != dev:
            bl = torch.zeros(1, _w, dtype=torch.int64, device=dev)
            _g0['bl'] = bl
        else:
            bl.zero_()
        wi = torch.div(cur, 63, rounding_mode='floor')
        bi = cur % 63
        bl[0].scatter_add_(0, wi, torch.ones_like(bi) << bi)
        bl = torch.where(bl > 0, torch.ones_like(bl), bl)
        idx0 = torch.arange(max(1, m), max(1, n), device=dev)
        if int(idx0.numel()) == 0:
            return 0
        lvl = 0
        nodes = idx0
        while lvl < len(vbm):
            tgt = vbm[lvl]
            nodes = nodes[(nodes >= 0) & (nodes < int(tgt.shape[0]))]
            if int(nodes.numel()) == 0:
                break
            tgt[nodes] = tgt[nodes] | bl
            _np = nodes // P
            if os.environ.get('TABBY_VBMFAST', '1') == '1' and int(_np.numel()) > 1:
                _keep = torch.ones_like(_np, dtype=torch.bool)
                _keep[1:] = _np[1:] != _np[:-1]
                nodes = _np[_keep]
            else:
                nodes = torch.unique(_np)
            lvl += 1
        if _vt0 is not None:
            try:
                _vt = globals().setdefault('_VT', {'ms': 0.0, 'n': 0})
                _vt['ms'] += (time.perf_counter() - _vt0) * 1000.0
                _vt['n'] += 1
                if int(_vt['n']) % 5 == 0:
                    print('[VT] vbm_update 累计%d次 %.1fms/次' % (int(_vt['n']), _vt['ms'] / max(int(_vt['n']), 1)), flush=True)
            except Exception:
                pass
        return int(cur.numel())

    def _dbloom_update(self, g, m, n, dev):
        """双布隆·库树级增量维护：新增段 m..n ⇒ 叶层置位 + 沿路径 OR 上卷。"""
        P = int(g['P'])
        bits = int(g.get('dbloom_bits', 4096))
        half = bits // 2
        ch = int(self.p3r_ch)
        chans = self._ringview(slice(m, n), _DEV0)
        if chans.numel() == 0:
            return 0
        cnt = int(chans.shape[0])
        a = chans[:, :-1].to(torch.long).clamp(min=0)
        b = chans[:, 1:].to(torch.long).clamp(min=0)
        okp = (chans[:, :-1] >= 0) & (chans[:, 1:] >= 0)
        h1 = a * 1000003 % 2147483647 % half
        h2 = (a * 1000003 + b) % 2147483647 % half + half
        _w64 = max(1, bits // 64)
        bl = torch.zeros(cnt, _w64, dtype=torch.int64, device=dev)
        for (_hh, _ok) in ((h1, okp), (h2, okp)):
            _wh = torch.div(_hh, 63, rounding_mode='floor').clamp(0, _w64 - 1)
            _bh = _hh % 63
            _v = torch.ones_like(_bh) << _bh
            _v = torch.where(_ok, _v, torch.zeros_like(_v))
            _acc = torch.zeros(cnt, _w64, dtype=torch.int64, device=dev)
            _acc.scatter_add_(1, _wh, _v)
            bl = bl | torch.where(_acc > 0, torch.ones_like(_acc), _acc)
        lvbl = g.get('bloom')
        if lvbl is None or int(lvbl[0].shape[0]) < int(g.get('alloc', 0)):
            cap = int(g.get('alloc', cnt)) or cnt
            lvbl = []
            cur = cap
            while True:
                lvbl.append(torch.zeros(cur, bits // 64, dtype=torch.int64, device=dev))
                if cur <= 1:
                    break
                cur = (cur + P - 1) // P
            g['bloom'] = lvbl
            g['dbloom_bits'] = bits
        lvbl[0][m:n] = bl
        idx = torch.arange(m, n, device=dev)
        for l in range(1, len(lvbl)):
            par = torch.unique(idx // P)
            if par.numel() == 0:
                break
            kids = (par.reshape(-1, 1) * P + torch.arange(P, device=dev)).reshape(-1)
            kids = kids[kids < int(lvbl[l - 1].shape[0])]
            _nk = int(kids.numel())
            _G = _nk // P
            if _G > 0:
                _k2 = kids[:_G * P]
                _p2 = par[:_G]
                _dbw = bits if os.environ.get('TABBY_DBFIX', '1') == '0' else max(1, bits // 64)
                src = lvbl[l - 1][_k2].reshape(_G, P, _dbw)
                lvbl[l][_p2] = lvbl[l][_p2] | src.any(dim=1)
            _rem = _nk - _G * P
            if _rem > 0:
                for _t in range(_rem):
                    _pp = int(par[_G + _t]) if _G + _t < int(par.numel()) else -1
                    if _pp >= 0:
                        lvbl[l][_pp] = lvbl[l][_pp] | lvbl[l - 1][int(kids[_G * P + _t])]
            idx = par
        return len(lvbl)

    def _libidx_query(self, qkey, ch, D, PH, HD, dev, qn=1):
        g = _LIDX
        lv = g['lv']
        if g.get('proj') is None or not lv or g['m'] < 2:
            return (None, None)
        _sh = tuple(qkey.shape)
        (B, PHq) = (int(_sh[0]), int(_sh[1]))
        _q = qkey.reshape(B, PHq, -1, int(_sh[-1])).mean(dim=1)
        nq = int(_q.shape[1])
        q = _q @ g['proj']
        q = q / q.norm(dim=-1, keepdim=True).clamp(min=EPS)
        _P = int(g['P'])
        _ar = _arange_c(_P, device=dev)
        sel = torch.zeros(B, nq, dtype=torch.long, device=dev)
        _m_now = int(g['m'])
        for _l in range(len(lv), 0, -1):
            _src = lv[_l - 1]
            _nch = int(_src.shape[0])
            idx = (sel.unsqueeze(-1) * _P + _ar).clamp(max=_nch - 1)
            cand = _src[idx.reshape(-1)].reshape(B, nq, _P, int(g['SIG']))
            sc = self._idx_kernel(q, cand, LIB_IDX_KERNEL)
            _cov = _P ** _l
            _avail = idx * _cov < _m_now
            sc = sc.masked_fill(~_avail, float('-inf'))
            _anyv = torch.isfinite(sc).any(-1, keepdim=True)
            _best = sc.argmax(-1, keepdim=True)
            sel = torch.gather(idx, -1, _best).squeeze(-1)
            sel = torch.where(_anyv.squeeze(-1), sel, torch.zeros_like(sel))
        leaves = sel.unsqueeze(-1) * _P + _ar
        lvalid = leaves < int(g['m'])
        urows = torch.unique(leaves.clamp(max=max(int(g['m']) - 1, 0)))
        usig = self._libidx_seg_sig(urows, ch, D, PH, HD, dev)
        pos = torch.searchsorted(urows, leaves.reshape(-1)).clamp(max=max(int(urows.numel()) - 1, 0))
        lsig = usig[pos].reshape(B, nq, _P, int(g['SIG']))
        lsc = self._idx_kernel(q, lsig, LIB_IDX_KERNEL)
        lsc = torch.where(lvalid, lsc, torch.full_like(lsc, float('-inf')))
        _best = lsc.argmax(-1, keepdim=True)
        leaf_rows = torch.gather(leaves, -1, _best).squeeze(-1)
        leaf_sc = torch.gather(lsc, -1, _best).squeeze(-1)
        g['q_ok'] = g.get('q_ok', 0) + 1
        return (leaf_rows.reshape((B,) + _sh[2:-1]), leaf_sc.reshape((B,) + _sh[2:-1]))

    def _libidx_stats(self):
        g = _LIDX
        return (int(g.get('m', 0)), int(g.get('levels', 0)), int(g.get('upd', 0)), float(g.get('ms', 0.0)), int(g.get('alloc', 0)), int(g.get('hard', 0)), int(g.get('grow_n', 0)))

    def _seg_scores(self, qp, Sk):
        mode = self.lib_p2
        if mode in ('0', '', 'off', None):
            return (None, 'off')
        if mode == 'nc':
            return (torch.einsum('bhicd,bhjd->bhicj', qp, Sk) / math.sqrt(self.HD_), 'nc')
        Skc = Sk - Sk.mean(dim=-1, keepdim=True)
        if mode == 'ctr':
            qc = qp - qp.mean(dim=-1, keepdim=True)
            return (torch.einsum('bhicd,bhjd->bhicj', qc, Skc) / math.sqrt(self.HD_), 'ctr')
        qc = qp - qp.mean(dim=-1, keepdim=True)
        qsd = qc.std(dim=-1, keepdim=True, unbiased=False).clamp(min=EPS)
        ksd = Skc.std(dim=-1, keepdim=True, unbiased=False).clamp(min=EPS)
        thq = math.pi * self.lib_pscale * torch.tanh(qc / qsd) * self.lib_p2_th.reshape(1, 1, 1, 1, -1)
        thk = math.pi * self.lib_pscale * torch.tanh(Skc / ksd) * self.lib_p2_th.reshape(1, 1, 1, -1)
        s = (torch.einsum('bhicd,bhjd->bhicj', torch.cos(thq), torch.cos(thk)) + torch.einsum('bhicd,bhjd->bhicj', torch.sin(thq), torch.sin(thk))) / math.sqrt(self.HD_)
        return (s, 'phase')

    def _mech(self, o):
        if not self.lib_verbose:
            return
        _ev = int(os.environ.get('TABBY_LIB_MECH_EVERY', '8' if os.environ.get('TABBY_P3R_DIAG') == '1' else '0'))
        if _ev > 0:
            if self._mech_n > 1 and self._mech_n % _ev != 0:
                return
        elif self._mech_once:
            return
        self._mech_once = True
        o = dict(o)
        try:
            pass
            pass
            pass
            pass
            pass
            try:
                _um = int(str(o.get('[P3R]', '')).split('used=')[1].split()[0]) if 'used=' in str(o.get('[P3R]', '')) else -1
                pass
            except Exception:
                pass
        except Exception as _me:
            pass
        if int(os.environ.get('TABBY_LIB_MECH_EVERY', '0') or '0') <= 0:
            pass
        if self._stats_lazy_on():
            o = self._mech_fill_lazy(o)
        pass
        pass
        print('[LIBRARY] ' + ' '.join(('%s=%s' % (k, v) for (k, v) in o.items())), flush=True)

    def _stats_lazy_on(self):
        return os.environ.get('TABBY_LIB_STATS', 'lazy') != 'full'

    def _mech_fill_lazy(self, o):
        _ro_ref = getattr(self, '_ro_ref', None)
        _L = getattr(self, '_mech_refs', None)
        self._mech_refs = None
        if _L is None:
            return o
        (_trig, _g, _gmask, _out, _ptr_abs, _T, _s_seg, _valid5, _valid_j, _B) = _L
        try:
            globals()['_PTR_ABS_G'] = _ptr_abs
        except Exception:
            pass
        with torch.no_grad():
            pass
            pass
            pass
            _trig_on = bool(_trig[:, :_T].any())
            _gate_on = bool((_g[:, :_T].abs().sum(-1) > 0).any())
            if _trig_on and (not _gate_on):
                pass
            else:
                pass
            (cv_seg, eff_seg, gap_seg) = _seg_stats(_s_seg, _valid5)
            pass
            pass
            pass
            pass
            pass
            pass
            try:
                _pz = _ptr_abs.reshape(_B, -1)
                _nz = _pz[_pz > 0]
                _w0 = int(getattr(self, '_win0_ref', 0))
                _pmin = int(_pz.min())
                _pmax = int(_pz.max())
                if _nz.numel() == 0:
                    _unit = 'none(无指针)'
                else:
                    _all_s = bool((_nz >= _w0).all())
                    _all_w = bool((_nz < _w0).all()) if _w0 > 0 else False
                    if _w0 == 0:
                        _unit = 'session/window(win0=0 ⇒ 两者重合,不可判)'
                    _unit = 'session' if _all_s else 'window' if _all_w else 'MIXED'
                pass
                if _unit.startswith(''):
                    pass
            except Exception as _pue:
                pass
            try:
                _yy = getattr(self, '_far_y_ref', None)
                pass
            except Exception:
                pass
            _fr = getattr(self, '_far_ro_ref', None)
            if _fr is not None:
                pass
                pass
            else:
                pass
            if self._p3r_vec_zero:
                pass
            elif _P3R_G.get('emb') is None:
                pass
            else:
                pass
            try:
                (_ne, _fl, _inf, _st) = self.p3r_idx_audit()
                (_P3R_G['idx_entry'], _P3R_G['idx_fill']) = (_ne, _fl)
                _P3R_G['idx_stale'] = _st
                pass
            except Exception as _ixe:
                pass
        try:
            if isinstance(getattr(self, 'last_lib', None), dict) and isinstance(self.last_lib.get('info'), dict):
                self.last_lib['info'].update(o)
        except Exception:
            pass
        return o

    @staticmethod
    @staticmethod
    @torch.no_grad()
    def _prev_and_trig(ids, W):
        dev = ids.device
        (B, T) = ids.shape
        flat = ids.reshape(-1)
        pos = _arange_c(T, device=dev).repeat(B)
        _row = _arange_c(B, device=dev).repeat_interleave(T)
        _key = _row * 1000003 + flat.clamp(min=0)
        order = torch.argsort(_key, stable=True)
        s_pos = pos[order]
        s_id = flat[order]
        prev_s = torch.full_like(s_pos, -1)
        if s_id.numel() > 1:
            same = torch.zeros_like(s_id, dtype=torch.bool)
            same[1:] = s_id[1:] == s_id[:-1]
            prev_s[1:] = torch.where(same[1:], s_pos[:-1], torch.full_like(s_pos[:-1], -1))
        prev = torch.empty_like(prev_s)
        prev[order] = prev_s
        prev = prev.reshape(B, T)
        bad = ids < 0
        prev = torch.where(bad, torch.full_like(prev, -1), prev)
        q = _arange_c(T, device=dev).reshape(1, T)
        _W512 = 512 if os.environ.get('TABBY_LIB_TRIG512', '0') == '1' else W
        trig = (prev >= 0) & (q - prev > _W512) & ~bad
        return (prev.detach(), trig.detach())

    def _trigger_dup(ids, W, want_pos=False):
        (B, T) = ids.shape
        _ok = ids.reshape(-1) >= 0
        _pos = _arange_c(T, device=ids.device).reshape(1, T).expand(B, T).reshape(-1)
        _b = _arange_c(B, device=ids.device).reshape(B, 1).expand(B, T).reshape(-1)
        _key = torch.where(_ok, _b * 50258 + ids.reshape(-1).clamp(min=0), -(1 + _b * T + _pos))
        _od = torch.argsort(_key, stable=True)
        (_sk, _sp) = (_key[_od], _pos[_od])
        _same = torch.zeros_like(_sk, dtype=torch.bool)
        if _sk.numel() > 1:
            _same[1:] = _sk[1:] == _sk[:-1]
        _prv = torch.full_like(_sk, -1)
        _prv[1:][_same[1:]] = _sp[:-1][_same[1:]]
        prev = torch.empty_like(_prv)
        prev[_od] = _prv
        prev = torch.where(_ok, prev, torch.full_like(prev, -1)).reshape(B, T)
        _W512b = 512 if os.environ.get('TABBY_LIB_TRIG512', '0') == '1' else W
        out = (prev >= 0) & (_pos.reshape(B, T) - prev > _W512b) & _ok.reshape(B, T)
        return (out, prev) if want_pos else out

    def reset_p3r(self):
        (self.p3r_i0, self.p3r_n) = (0, 0)
        (self.p3r_cross_hit, self.p3r_cross_n, self.p3r_evicted) = (0, 0, 0)
        (self.p3r_i0_win, self.p3r_prev_end) = (0, 0)
        (self.p3r_stage, self.p3r_stage_miss) = ({}, 0)
        (self.p3r_cross_sum, self.p3r_gather_sum, self.p3r_gather_nsum) = (0, 0, 0)
        self.p3r_win_seen = 0
        (self.p3r_cross_want, self.p3r_gather_hit, self.p3r_gather_n) = (0, 0, 0)
        if LIB_IDX_RESET:
            (_P3R_G['win_key'], _P3R_G['win_ep'], _P3R_G['ingest_n']) = (None, None, 0)
            _lp = _P3R_G.get('last_pos')
            if _lp is not None:
                _lp.fill_(-1)

    @property
    def p3r_ids(self):
        return _P3R_G['ids']

    @p3r_ids.setter
    def p3r_ids(self, v):
        _P3R_G['ids'] = v

    @property
    def p3r_i0(self):
        return _P3R_G['i0']

    @p3r_i0.setter
    def p3r_i0(self, v):
        _P3R_G['i0'] = v

    @property
    def p3r_n(self):
        return _P3R_G['n']

    @p3r_n.setter
    def p3r_n(self, v):
        _P3R_G['n'] = v

    @property
    def p3r_slots(self):
        return _P3R_G['slots']

    @p3r_slots.setter
    def p3r_slots(self, v):
        _P3R_G['slots'] = v

    @property
    def p3r_ch(self):
        return _P3R_G['ch']

    @p3r_ch.setter
    def p3r_ch(self, v):
        _P3R_G['ch'] = v

    @property
    def p3r_evicted(self):
        return _P3R_G['evicted']

    @p3r_evicted.setter
    def p3r_evicted(self, v):
        _P3R_G['evicted'] = v

    @property
    def p3r_i0_win(self):
        return _P3R_G['i0_win']

    @p3r_i0_win.setter
    def p3r_i0_win(self, v):
        _P3R_G['i0_win'] = int(v)

    @property
    def p3r_prev_end(self):
        return _P3R_G['prev_end']

    @p3r_prev_end.setter
    def p3r_prev_end(self, v):
        _P3R_G['prev_end'] = int(v)

    @property
    def p3r_stage(self):
        return _P3R_G['stage']

    @p3r_stage.setter
    def p3r_stage(self, v):
        _P3R_G['stage'] = v if isinstance(v, dict) else {}

    @property
    def p3r_stage_miss(self):
        return _P3R_G['stage_miss']

    @p3r_stage_miss.setter
    def p3r_stage_miss(self, v):
        _P3R_G['stage_miss'] = int(v)

    def p3r_idx_audit(self):
        lp = _P3R_G.get('last_pos')
        ids = _P3R_G.get('ids')
        (S, ch, i0, n) = (int(_P3R_G.get('slots', 0)), int(_P3R_G.get('ch', 0)), int(_P3R_G.get('i0', 0)), int(_P3R_G.get('n', 0)))
        if lp is None or ids is None or ch <= 0 or (n <= 0):
            return (0, 0.0, 0.0, 0.0)
        with torch.no_grad():
            tgt = _arange_c(lp.numel(), device=lp.device, dtype=torch.long)
            occ = lp >= 0
            n_ent = int(occ.sum())
            fill = float(occ.to(torch.float32).mean())
            if n_ent == 0:
                return (0, fill, 0.0, 0.0)
            a = lp.clamp(min=0) // ch
            j = a - i0
            inring = occ & (a >= i0) & (j < n) & (j >= 0)
            jj = j.clamp(0, max(n - 1, 0))
            cc = lp.clamp(min=0) % ch
            tok_at = ids[jj, cc].to(torch.long)
            stale = inring & (tok_at != tgt)
            n_in = int(inring.sum())
            in_frac = float(inring.to(torch.float32).sum()) / max(n_ent, 1)
            st_frac = float(stale.to(torch.float32).sum()) / max(n_in, 1)
            return (n_ent, fill, in_frac, st_frac)

    def _p3r_ensure(self, ch, D, dev, dt):
        S_max = int(self.lib_p3r)
        if S_max <= 0:
            return False
        if int(self.p3r_slots) > 0:
            S = int(self.p3r_slots)
        else:
            if os.environ.get('TABBY_LIB_P3R_ONESHOT', '1') == '1':
                _si = max(int(ch) * 4, min(int(LIB_P3R_START), max(1, S_max)))
            else:
                _si = max(int(ch) * 4, min(int(LIB_P3R_START), max(1, S_max // 4)))
            S = int(min(S_max, _si))
        self.lib_dim = D
        _g = _P3R_G.get('ids')
        try:
            if not getattr(self, '_gate_said', False):
                self._gate_said = True
                print('[GATE] S=%s ch=%s | ids.shape=%s numel=%s dev=%s(SAME=%s) | 期望 numel=%s' % (S, ch, tuple(_g.shape) if _g is not None else None, _g.numel() if _g is not None else -1, _g.device if _g is not None else None, _g is not None and _g.device == dev, S * ch), flush=True)
        except Exception:
            pass
        if _g is not None and _g.numel() == S * ch and (_g.shape[1] == ch) and (_g.device == dev):
            self.p3r_slots = S
            self.p3r_ch = ch
            self._p3r_rebuilt = False
            try:
                (_cur, _n) = (int(self.p3r_slots), int(self.p3r_n))
                if LIB_P3R_GROW and _cur > 0 and (_cur < S_max) and (_n >= _cur):
                    _new = int(min(S_max, max(_cur * 2, _cur + 1)))
                    if _new > _cur:
                        _old = _P3R_G.get('ids')
                        if _old is not None and _old.shape[1] == ch and (_old.device == dev):
                            _nb = torch.zeros(_new, ch, dtype=_old.dtype, device=dev)
                            _nb[:_cur] = _old[:_cur]
                            _P3R_G['ids'] = _nb
                            self.p3r_slots = _new
                            print('[P3R-GROW] 环自适应扩容 %d → %d 段（硬门槛 %d）｜ i0=%d n=%d 地址原点/已用段数/索引一律未动' % (_cur, _new, S_max, int(self.p3r_i0), _n), flush=True)
                if LIB_P3R_GROW and int(self.p3r_slots) >= S_max and (int(self.p3r_n) >= S_max):
                    if not getattr(self, '_p3r_ceiling_said', False):
                        self._p3r_ceiling_said = True
                        print('[P3R-CEILING] 已达硬门槛 %d 段 ⇒ 之后由环形覆盖淘汰最老段（：超出即永久丢失，可接受）' % S_max, flush=True)
                    self._p3r_overflow = True
            except Exception as _ge:
                print('[P3R-GROW] err %r' % (_ge,), flush=True)
            return True
        if self.p3r_slots == S and self.p3r_ch == ch and (self.p3r_ids is not None) and (self.p3r_ids.numel() > 0) and (self.p3r_ids.shape[1] == ch) and (self.p3r_ids.device == dev):
            self._p3r_rebuilt = False
            return True
        try:
            import torch as _t
            (_f, _T) = _t.cuda.mem_get_info()
            print('[ALLOC-CHK] 要分配 ids = %.2f GiB ｜ 空闲 %.2f GiB / 总 %.2f GiB ｜ torch-allocated %.2f GiB ｜ 本层=%s' % (S * ch * 8 / 2 ** 30, _f / 2 ** 30, _T / 2 ** 30, _t.cuda.memory_allocated() / 2 ** 30, type(self).__name__), flush=True)
        except Exception as _e:
            print('[ALLOC-CHK] probe failed: %r' % _e, flush=True)
        _old = _P3R_G.get('ids')
        if _old is not None and _old.numel() == S * ch and (_old.device == dev) and (_old.shape[1] == ch):
            self.p3r_ids = _old
        else:
            _ri32 = os.environ.get('TABBY_LIB_RING_I32', '0') == '1'
            self.p3r_ids = torch.zeros(S, ch, dtype=torch.int32 if _ri32 else torch.int64, device=dev)
        self.lib_dim = D
        self._p3r_proj_ensure(D, dev, xp_dt=dt)
        (self.p3r_slots, self.p3r_ch) = (S, ch)
        if os.environ.get('TABBY_PREALLOC', '1') == '1':
            try:
                _g0 = globals().setdefault('_LIDX', {})
                _P0 = max(2, int(self.lib_hcm_m))
                _nodes = [int(S)]
                _cur = int(S)
                while _cur > 1:
                    _cur = (_cur + _P0 - 1) // _P0
                    _nodes.append(_cur)
                _g0['alloc'] = int(S)
                _g0['P'] = _P0
                _w0 = (self._VBM_BITS + 62) // 63
                _vb = []
                _bl = []
                _bits0 = int(os.environ.get('TABBY_LIB_DBLOOM_BITS', '4096'))
                for (_i, _nn) in enumerate(_nodes):
                    if _nn > 50000:
                        _vb.append(torch.zeros(2, _w0, dtype=torch.int64, device=dev))
                        _bl.append(torch.zeros(2, _bits0 // 64, dtype=torch.int64, device=dev))
                        continue
                    if _i <= 1:
                        _vb.append(torch.zeros(2, _w0, dtype=torch.int64, device=dev))
                    else:
                        _vb.append(torch.zeros(_nn, _w0, dtype=torch.int64, device=dev))
                    _bl.append(torch.zeros(_nn, _bits0 // 64, dtype=torch.int64, device=dev))
                _g0['vbm'] = _vb
                if os.environ.get('TABBY_SEGSIG_INIT', '1') == '1':
                    _sd = int(_g0.get('SIG', 0) or 0)
                    if _sd <= 0:
                        _sd = max(4, int(os.environ.get('TABBY_LIB_IDX_SIG', '32')))
                    _g0['segsig'] = [torch.zeros(int(S), _sd, dtype=torch.float16, device=dev)]
                    _g0['segsig_d'] = _sd
                    print('[SEGSIG_INIT] 段摘要常驻已分配：%d 段 × %d 维 fp16 = %.2f GB' % (int(S), _sd, int(S) * _sd * 2 / 2 ** 30), flush=True)
                _g0['vbm_bits'] = self._VBM_BITS
                _g0['bloom'] = _bl
                _g0['dbloom_bits'] = _bits0
                _mb = sum((int(x.numel()) * x.element_size() for x in _vb + _bl)) / 2 ** 20
                print('[PREALLOC] 随环预分配：%d 层 节点=%s ⇒ 位图+布隆 = %.1f MB' % (len(_nodes), _nodes[:8], _mb), flush=True)
            except Exception as _pe:
                print('[PREALLOC] err %r' % (_pe,), flush=True)
            try:
                _g2 = globals().get('_LIDX', {})
                print('[DIAG2] PREALLOC 后：segsig=%s vbm=%s bloom=%s keys=%s' % (len(_g2.get('segsig')) if _g2.get('segsig') is not None else None, len(_g2.get('vbm')) if _g2.get('vbm') is not None else None, len(_g2.get('bloom')) if _g2.get('bloom') is not None else None, sorted(_g2.keys())[:14]), flush=True)
            except Exception as _d2e:
                print('[DIAG2] err %r' % (_d2e,), flush=True)
        self._p3r_rebuilt = True
        try:
            import traceback as _tb
            print('[REBUILD-TRACE] S=%s ids_numel=%s ch=%s' % (S, self.p3r_ids.numel() if self.p3r_ids is not None else -1, ch), flush=True)
            for _ln in _tb.format_stack()[-6:]:
                print('   ' + _ln.strip().replace('\n', ' | ')[:150], flush=True)
        except Exception:
            pass
        try:
            print('[REBUILD] S=%s slots=%s ch=%s ids_none=%s ids_numel=%s ids_ch=%s ids_dev=%s dev=%s' % (S, self.p3r_slots, ch, self.p3r_ids is None, self.p3r_ids.numel() if self.p3r_ids is not None else -1, self.p3r_ids.shape[1] if self.p3r_ids is not None and self.p3r_ids.dim() > 1 else -1, self.p3r_ids.device if self.p3r_ids is not None else None, dev), flush=True)
        except Exception:
            pass
        (self.p3r_i0, self.p3r_n) = (0, 0)
        (self.p3r_cross_hit, self.p3r_gather_hit, self.p3r_gather_n) = (0, 0, 0)
        if LIB_IDX_RESET:
            _lpr = _P3R_G.get('last_pos')
            if _lpr is not None:
                _lpr.fill_(-1)
            (_P3R_G['win_key'], _P3R_G['win_ep'], _P3R_G['ingest_n']) = (None, None, 0)
        return True

    def _t6_inv_update(self, ids_blk, pos0):
        if os.environ.get('TABBY_T6', '1') != '1':
            return
        if os.environ.get('TABBY_T6ONCE2', '1') == '1':
            try:
                _pk6 = ('last_pos0', int(pos0))
                _gm6 = globals().setdefault('_T6_GUARD', {})
                if _gm6.get('pos0') == int(pos0):
                    _gm6['skip'] = int(_gm6.get('skip', 0)) + 1
                    return
                _gm6['pos0'] = int(pos0)
            except Exception:
                pass
        try:
            _K6 = int(os.environ.get('TABBY_T6_K', '8'))
            _V6 = 50257
            _g6 = globals().setdefault('_T6_INV', {})
            _tb = _g6.get('tbl')
            _cnt = _g6.get('cnt')
            if _tb is None or int(_tb.shape[0]) != _V6 or int(_tb.shape[1]) != _K6:
                _tb = torch.full((_V6, _K6), -1, dtype=torch.long, device=ids_blk.device)
                _cnt = torch.zeros(_V6, dtype=torch.long, device=ids_blk.device)
                _g6['tbl'] = _tb
                _g6['cnt'] = _cnt
                _g6['K'] = _K6
                if os.environ.get('TABBY_LIB_MYPROBE', '1') == '1':
                    print('[T6-TBL] 新建倒排表 shape=%s K=%d env=%s' % (tuple(_tb.shape), int(_K6), os.environ.get('TABBY_T6_K', '8')), flush=True)
            _ids_raw = ids_blk.reshape(-1).to(torch.long)
            _okT6 = (_ids_raw >= 0) & (_ids_raw < int(_V6))
            _ids = _ids_raw[_okT6]
            if int(_ids.numel()) == 0:
                return
            _ab_all = (int(pos0) + _arange_c(int(_ids_raw.numel()), device=ids_blk.device)).to(torch.long)
            _ab = _ab_all[_okT6]
            _n6 = int(_ids.numel())
            if os.environ.get('TABBY_T6_GROW', '1') == '1':
                _grow = _g6.setdefault('grow', {})
                for (_i9, _p9) in zip(_ids.tolist(), _ab.tolist()):
                    _lst = _grow.get(_i9)
                    if _lst is None:
                        _grow[_i9] = [_p9]
                    else:
                        _lst.append(_p9)
                        _gmax9 = int(os.environ.get('TABBY_T6_GROW_MAX', '512'))
                        if len(_lst) > _gmax9:
                            del _lst[:len(_lst) - _gmax9]
                if os.environ.get('TABBY_LIB_EXIST', '1') == '1':
                    _ex = _g6.get('exist')
                    if _ex is None:
                        _ex = torch.zeros(_V6, dtype=torch.int32, device=ids_blk.device)
                        _g6['exist'] = _ex
                        print('[LIBFIX#22] 存在性计数表已建：%d 字 × int32 = %.0f KB' % (int(_V6), _V6 * 4 / 1024), flush=True)
                    _ex.index_add_(0, _ids, torch.ones_like(_ids, dtype=torch.int32))
                if not globals().get('_GROW_SAID'):
                    globals()['_GROW_SAID'] = True
                    print('[LIBFIX#18] 倒排表已改总表持续扩展（回退 TABBY_T6_GROW=0）', flush=True)
            else:
                _slot = _cnt[_ids] % _K6
                _tb[_ids, _slot] = _ab
                _cnt.index_add_(0, _ids, torch.ones_like(_ids))
            _g6['updates'] = int(_g6.get('updates', 0)) + 1
        except Exception as _e6:
            if not globals().get('_T6_ERR'):
                globals()['_T6_ERR'] = True
                print('[T6] inv update err %r' % (_e6,), flush=True)

    def _range_match(self, lo, hi, q, ids_flat, inv_tbl, K=None):
        if inv_tbl is None or ids_flat is None:
            return None
        try:
            _c = inv_tbl[ids_flat.clamp(0, int(inv_tbl.shape[0]) - 1)]
            _lo_v = lo if torch.is_tensor(lo) else int(lo)
            _hi_v = hi if torch.is_tensor(hi) else int(hi)
            _q_v = q if torch.is_tensor(q) else int(q)
            _cv = _c
            if torch.is_tensor(_lo_v) and _lo_v.dim() == 1:
                _lo_v = _lo_v.reshape(-1, 1)
            if torch.is_tensor(_hi_v) and _hi_v.dim() == 1:
                _hi_v = _hi_v.reshape(-1, 1)
            if torch.is_tensor(_q_v) and _q_v.dim() == 1:
                _q_v = _q_v.reshape(-1, 1)
            _ok = (_cv >= _lo_v) & (_cv < _hi_v) & (_cv < _q_v)
            return torch.where(_ok, _c, torch.full_like(_c, -1)).max(dim=-1).values
        except Exception:
            return None

    def _p3r_write(self, pos0, ids_blk, x_blk):
        if os.environ.get('TABBY_WRGUARD2', '1') == '1':
            try:
                _wg = globals().setdefault('_WR_GUARD2', {})
                _st = int(globals().get('_WR_STEP', 0))
                if _wg.get('step') == _st:
                    _wg['skip'] = int(_wg.get('skip', 0)) + 1
                    if int(_wg['skip']) % 20 == 0:
                        print('[WRS] 写环真正执行=%d 跳过=%d (每步 ≈%.1f 次)' % (int(_wg.get('n', 0)), int(_wg['skip']), float(_wg.get('n', 0)) / max(int(globals().get('_WR_STEP', 1)), 1)), flush=True)
                    return
                _wg['step'] = _st
                _wg['n'] = int(_wg.get('n', 0)) + 1
            except Exception:
                pass
        try:
            _wp = globals().setdefault('_WR_P', {'n': 0, 'pos0': set(), 'last': None})
            _wp['n'] = int(_wp['n']) + 1
            _wp['pos0'].add(int(pos0))
            if int(_wp['n']) % 20 == 0:
                print('[WRP] 写环次数=%d 不同pos0=%d pos0=%d' % (int(_wp['n']), len(_wp['pos0']), int(pos0)), flush=True)
        except Exception:
            pass
        '把**已退役**的一段原文按绝对段号写入环；满则覆盖最老（环形）。'
        S = self.p3r_slots
        if S <= 0 or x_blk.shape[0] == 0:
            return
        _nrow = min(int(ids_blk.shape[0]), int(x_blk.shape[0]))
        if _nrow <= 0:
            return
        if os.environ.get('TABBY_LIB_MIXIDF', '0') == '1':
            try:
                _sp = getattr(self, 'p3r_surp', None)
                if _sp is None or int(_sp.numel()) < int(self.p3r_slots):
                    _sp = torch.ones(int(self.p3r_slots), device=x_blk.device, dtype=torch.float32)
                    self.p3r_surp = _sp
                _ce = getattr(self, '_surp_pending', None)
                if _ce is not None:
                    _cef = _ce.reshape(-1).float()
                    _need = _nrow * int(self.p3r_ch)
                    if _cef.numel() >= _need:
                        _segm = _cef[:_need].reshape(_nrow, int(self.p3r_ch)).mean(dim=1)
                        _row0 = (int(pos0) - int(self.p3r_i0)) % int(self.p3r_slots)
                        _rows = (_row0 + _arange_c(_nrow, device=x_blk.device)) % int(self.p3r_slots)
                        _sp[_rows] = _segm.detach()
            except Exception as _spe:
                if not getattr(self, '_surp_said', False):
                    self._surp_said = True
                    print('[MIXIDF] 意外度存储失败（不静默）: %r' % (_spe,), flush=True)
        if os.environ.get('TABBY_LIB_RINGTREE', '0') == '1':
            try:
                _sig = _P3R_G.get('seg_sig')
                _S = int(self.p3r_slots)
                _ch_ = int(self.p3r_ch)
                if _S > 0 and _nrow > 0 and (_ch_ > 0):
                    _sd = int(x_blk.shape[-1])
                    if _sig is None or int(_sig.shape[0]) != _S or int(_sig.shape[1]) != _sd:
                        _sig = torch.zeros((_S, _sd), device=x_blk.device, dtype=torch.float32)
                        _P3R_G['seg_sig'] = _sig
                    _r0 = int(self.p3r_i0) % _S
                    _rows2 = (_r0 + _arange_c(_nrow, device=x_blk.device)) % _S
                    _sig[_rows2] = x_blk.to(torch.float32).sum(dim=1)
                    _P3R_G['seg_sig_n'] = int(self.p3r_n)
            except Exception as _rte:
                if not globals().get('_RT_ERR'):
                    globals()['_RT_ERR'] = True
                    print('[RINGTREE] 失败: %r' % (_rte,), flush=True)
        if _nrow != int(ids_blk.shape[0]) or _nrow != int(x_blk.shape[0]):
            if os.environ.get('TABBY_LIB_STAGE_STRICT', '1') == '1':
                return
            (ids_blk, x_blk) = (ids_blk[:_nrow], x_blk[:_nrow])
        try:
            _lp = _P3R_G.get('last_pos')
            if _lp is None:
                _lp = torch.full((int(_P3R_G.get('vocab', 50257)),), -1, dtype=torch.long, device=ids_blk.device)
                _P3R_G['last_pos'] = _lp
            _ch = int(self.p3r_ch)
            _cols = _arange_c(ids_blk.shape[1], device=ids_blk.device).reshape(1, -1)
            _segs = int(pos0) // _ch + _arange_c(ids_blk.shape[0], device=ids_blk.device).reshape(-1, 1)
            _abs = _segs * _ch + _cols
            _flat_id = ids_blk.reshape(-1).clamp(0, _lp.numel() - 1)
            _flat_p = _abs.reshape(-1)
            _ck = int(os.environ.get('TABBY_LIB_CANDK', '1') or 1)
            if _ck >= 2:
                _lp2 = _P3R_G.get('last_pos2')
                if _lp2 is None or _lp2.numel() != _lp.numel():
                    _lp2 = torch.full_like(_lp, -1)
                    _P3R_G['last_pos2'] = _lp2
                _old = _lp[_flat_id].clone()
                _lp.scatter_reduce_(0, _flat_id, _flat_p, reduce='amax', include_self=True)
                try:
                    self._t6_inv_update(ids_blk, pos0)
                except Exception:
                    pass
                if os.environ.get('TABBY_LIB_SESKG', '0') == '1':
                    try:
                        _skk = int(os.environ.get('TABBY_LIB_SHORTIDX_K', '1'))
                        _skN = int(os.environ.get('TABBY_LIB_SESKG_SPACE', '16777216'))
                        _kg = _P3R_G.get('last_pos_kg')
                        _it = ids_blk.to(torch.long).clamp(min=0, max=50256)
                        (_nr, _nch) = (_it.shape[0], _it.shape[1])
                        _hk = torch.zeros((_nr, _nch), dtype=torch.long, device=_it.device)
                        for _kj in range(_skk):
                            _hk = (_hk * 1000003 + _it.roll(_kj, dims=1)) % _skN
                        if _kg is None or int(_kg.numel()) != _skN:
                            _kg = torch.full((_skN,), -1, dtype=torch.long, device=_it.device)
                            _P3R_G['last_pos_kg'] = _kg
                        _bk = (int(self.p3r_i0) + (_arange_c(_nr, device=_it.device) * _nch).reshape(-1, 1).expand(_nr, _nch)).reshape(-1)
                        _pk = (_bk + _arange_c(_nch, device=_it.device).reshape(1, -1).expand(_nr, _nch).reshape(-1)).to(torch.long)
                        _flat_h = _hk.reshape(-1)
                        _flat_p = _pk.reshape(-1)
                        _ncd = int(os.environ.get('TABBY_LIB_MULTICAND', '0'))
                        if _ncd > 1:
                            _kgm = _P3R_G.get('posm_kg')
                            if _kgm is None or int(_kgm.shape[0]) != _skN or int(_kgm.shape[1]) != _ncd:
                                _kgm = torch.full((_skN, _ncd), -1, dtype=torch.long, device=_it.device)
                                _P3R_G['posm_kg'] = _kgm
                            for _ci in range(_ncd - 1, 0, -1):
                                _kgm[:, _ci] = _kgm[:, _ci - 1]
                            _kgm[:, 0] = -1
                            _kgm[:, 0].scatter_reduce_(0, _flat_h, _flat_p, reduce='amax', include_self=True)
                        _kg.scatter_reduce_(0, _flat_h, _flat_p, reduce='amax', include_self=True)
                        _mkf = os.environ.get('TABBY_LIB_MKFULL', '0') == '1'
                        if _mkf:
                            try:
                                _km1 = int(os.environ.get('TABBY_LIB_RMK_KMIN', '4'))
                                _km2 = int(os.environ.get('TABBY_LIB_RMK_KMAX', '8'))
                                _nmp = max(1, _km2 - _km1 + 1)
                                _mp = _P3R_G.get('mp_kg')
                                if _mp is None or int(_mp.numel()) != _skN * _nmp:
                                    _mp = torch.full((_skN * _nmp,), -1, dtype=torch.long, device=_it.device)
                                    _P3R_G['mp_kg'] = _mp
                                for _ki in range(_nmp):
                                    _KK = _km1 + _ki
                                    _hx = torch.zeros((_nr, _nch), dtype=torch.long, device=_it.device)
                                    for _kz in range(_KK):
                                        _hx = (_hx * 1000003 + _it.roll(_kz, dims=1)) % _skN
                                    _mp.scatter_reduce_(0, _hx.reshape(-1) + _ki * _skN, _flat_p, reduce='amax', include_self=True)
                                if not globals().get('_MKF_SAID'):
                                    globals()['_MKF_SAID'] = True
                                    print('[MKFULL] 多K表已建: K=%d..%d 共%d 层' % (_km1, _km2, _nmp), flush=True)
                            except Exception as _mfe:
                                print('[MKFULL] err %r' % (_mfe,), flush=True)
                        if _ncd > 1 and (not globals().get('_MCD_SAID')):
                            globals()['_MCD_SAID'] = True
                            print('[MULTICAND] 多候选表: C=%d 空间=%d' % (_ncd, _skN), flush=True)
                        if not globals().get('_SKG_SAID'):
                            globals()['_SKG_SAID'] = True
                            print('[SES-KG] 会话级 K-gram 表已建: K=%d 空间=%d' % (_skk, _skN), flush=True)
                    except Exception as _ske:
                        if not globals().get('_SKG_ERR'):
                            globals()['_SKG_ERR'] = True
                            print('[SES-KG] 失败: %r' % (_ske,), flush=True)
                _newer = _flat_p > _old
                _lp2.scatter_reduce_(0, _flat_id[_newer], _old[_newer], reduce='amax', include_self=True)
            else:
                _lp.scatter_reduce_(0, _flat_id, _flat_p, reduce='amax', include_self=True)
        except Exception as _e:
            print('[V6-O1] 索引更新失败: %r' % _e, flush=True)
        _ev_hit = False
        a = int(pos0) // self.p3r_ch
        for _o in range(x_blk.shape[0]):
            k = a + _o
            j = k - self.p3r_i0
            if 0 <= j < self.p3r_n and j < S:
                self.p3r_ids[j] = ids_blk[_o].to(torch.int32)
                continue
            w = (self.p3r_i0 + self.p3r_n) % S
            self.p3r_ids[w] = ids_blk[_o].to(torch.int32)
            if self.p3r_n < S:
                self.p3r_n += 1
            else:
                self.p3r_i0 += 1
                self.p3r_evicted += 1
                _ev_hit = True
        if _ev_hit and os.environ.get('TABBY_LIB_IDX_RESET', '1') == '1':
            try:
                self._p3r_rebuild_lastpos()
            except Exception as _re:
                print('[P3R-EVICT] last_pos 重建失败 %r' % (_re,), flush=True)

    def _p3r_rebuild_lastpos(self):
        _lp = _P3R_G.get('last_pos')
        n = int(self.p3r_n)
        _ids_t = _P3R_G.get('ids')
        if _lp is None or _ids_t is None or n <= 0:
            return
        _ch = int(self.p3r_ch)
        with torch.no_grad():
            _lp.fill_(-1)
            _b = _ids_t[:n].to(torch.long)
            _cols = _arange_c(_ch, device=_b.device).reshape(1, -1).expand(n, _ch)
            _segs = _arange_c(n, device=_b.device).reshape(-1, 1).expand(n, _ch)
            _abs = (int(self.p3r_i0) + _segs) * _ch + _cols
            _lp.scatter_reduce_(0, _b.reshape(-1).clamp(0, _lp.numel() - 1), _abs.reshape(-1), reduce='amax', include_self=True)

    def _p3r_proj_ensure(self, D, dev, xp_dt=None):
        pr = getattr(self, 'p3r_proj', None)
        _blk = os.environ.get('TABBY_P3R_BLKDIAG', '1') == '1'
        _PHb = int(getattr(self, 'lib_PH', 0) or 0) or 8
        if _blk and _PHb > 1 and (D % _PHb == 0):
            _HDb = D // _PHb
            pr = getattr(self, 'p3r_proj_blk', None)
            if pr is None or tuple(pr.shape) != (_PHb, _HDb, _HDb):
                pr = torch.eye(_HDb, device=dev, dtype=torch.float32).expand(_PHb, _HDb, _HDb).clone()
                self.p3r_proj_blk = torch.nn.Parameter(pr)
                try:
                    self.register_parameter('p3r_proj_blk_w', self.p3r_proj_blk)
                except Exception:
                    pass
                print('[BLKDIAG] 块对角投影已建：PH=%d HD=%d（参数 %d）' % (_PHb, _HDb, _PHb * _HDb * _HDb), flush=True)
        elif pr is None or pr.weight.shape[0] != D:
            pr = torch.nn.Linear(D, D, bias=False).to(dev)
            with torch.no_grad():
                pr.weight.copy_(torch.eye(D, device=dev))
            self.p3r_proj = pr
            try:
                self.register_parameter('p3r_proj_w', pr.weight)
            except Exception:
                pass
        return True

    def _p3r_vec(self, ids):
        _D_me = int(getattr(self, 'lib_dim', 0) or 0) or int(getattr(self, 'DIM_', 0) or 0)
        if _D_me <= 0:
            _D_me = int(getattr(getattr(self, 'base', None), 'DIM_', 0) or 0)
        emb = _P3R_G.get('emb')
        if emb is not None and _D_me > 0 and (int(emb.shape[-1]) != _D_me):
            _bk = (_P3R_G.get('emb_buckets') or {}).get((_D_me, str(ids.device)))
            emb = _bk
            if emb is None and (not getattr(self, '_emb_mismatch_said', False)):
                self._emb_mismatch_said = True
                print('[VEC-DIM] 全局 emb 维度 ≠ 本实例 D=%d 且无同维桶 ⇒ 本层远路读出退化为零' % _D_me, flush=True)
        if emb is None:
            self._p3r_vec_zero = True
            if os.environ.get('TABBY_LIB_VEC_ZERO_MODE', LIB_VEC_ZERO_MODE) == 'raise':
                raise RuntimeError('[C6-2e] 图书馆 embedding 未挂载（`_P3R_G["emb"] is None`）：`_p3r_vec` 无法把 token id 变回向量 ⇒ 跨窗取回会全零。请确认 runner 调了 `_p3r_set_embedding(model.emb.weight)`。')
            D = _D_me
            if D <= 0:
                if LIB_VEC_DIM_STRICT:
                    raise RuntimeError('[C6-2f] 无法确定图书馆维度 D：lib_dim/DIM_/base.DIM_ 全为 0')
                D = 768
            return torch.zeros(ids.shape[0], D, device=ids.device, dtype=torch.float32)
        x = torch.nn.functional.embedding(ids.clamp(min=0), emb)
        if LIB_VEC_DIM_STRICT and x.shape[0] != int(ids.reshape(-1).shape[0]):
            raise RuntimeError('[C6-2] _p3r_vec 返回 %s，但输入 ids 有 %d 个' % (tuple(x.shape), int(ids.reshape(-1).shape[0])))
        nrm = getattr(self, 'p3r_use_norm', None)
        if nrm is not None:
            x = nrm(x)
        else:
            _pblk = getattr(self, 'p3r_proj_blk', None)
            if _pblk is not None:
                _PHb = int(_pblk.shape[0])
                _HDb = int(_pblk.shape[1])
                x = torch.einsum('nhd,hde->nhe', x.reshape(x.shape[0], _PHb, _HDb), _pblk).reshape(x.shape[0], _PHb * _HDb)
            else:
                pr = getattr(self, 'p3r_proj', None)
                if pr is not None:
                    x = pr(x)
        return x

    def _p3r_prev_o1(self, cur_ids, q_abs):
        _lp = _P3R_G.get('last_pos')
        if _lp is None:
            z = torch.zeros_like(cur_ids, dtype=torch.bool)
            return (torch.zeros_like(cur_ids), z)
        p = _lp[cur_ids.clamp(0, _lp.numel() - 1)]
        hit = (p >= 0) & (p < q_abs)
        return (torch.where(hit, p, torch.zeros_like(p)), hit)

    def _ptr_tokens(self, rd, ip, Tp, win0):
        _ish = tuple(rd.shape)
        _B = int(ip.shape[0])
        _rd2 = rd.reshape(_B, -1)
        _win_flat = ip.reshape(-1)
        _ar = _arange_c(_B, device=rd.device).reshape(_B, 1) * int(ip.shape[1])
        if os.environ.get('TABBY_LIB_PTRABS', 'abs') != 'abs':
            return _win_flat[(_rd2.clamp(0, int(ip.shape[1]) - 1) + _ar).reshape(-1)].reshape(_ish)
        _w = int(win0)
        _ring = self.p3r_ids
        if _ring is None or int(self.p3r_slots) <= 0:
            return _win_flat[((_rd2 - _w).clamp(0, int(ip.shape[1]) - 1) + _ar).reshape(-1)].reshape(_ish)
        _ring_flat = _ring.reshape(-1)
        if _ring_flat.dtype != torch.long:
            _ring_flat = _ring_flat.to(torch.long)
        _p_win = ((_rd2 - _w).clamp(0, int(Tp) - 1) + _ar).reshape(-1)
        _a = _win_flat[_p_win].reshape(_rd2.shape)
        _b = _ring_flat[_rd2.clamp(0, max(_ring_flat.numel() - 1, 0)).reshape(-1)].reshape(_rd2.shape)
        if os.environ.get('TABBY_LIB_WIN_REACH', '1') == '1':
            _inw = (_rd2 >= _w) & (_rd2 < _w + int(Tp))
            return torch.where(_inw, _a, _b).reshape(_ish)
        return torch.where(_rd2 >= _w, _a, _b).reshape(_ish)

    def _p3r_lookup(self, pos_abs):
        """按**绝对 token 位置**查环 ⇒ (命中掩码, 环行号)。
        命中条件：落在已驻留的绝对段范围内；淘汰过的最老段自然 miss。"""
        S = self.p3r_slots
        if S <= 0 or self.p3r_n == 0:
            z = torch.zeros_like(pos_abs, dtype=torch.bool)
            return (z, torch.zeros_like(pos_abs, dtype=torch.long))
        a = pos_abs // self.p3r_ch
        j = a - self.p3r_i0
        hit = (a >= self.p3r_i0) & (j < self.p3r_n)
        return (hit, j.clamp(0, max(S - 1, 0)))

    def _ringview(self, sel, dev=None):
        t = self.p3r_ids[sel]
        if getattr(self, '_ring_host', False):
            _d = dev
            if _d is None:
                _d = getattr(self, '_ring_dev', None) or torch.device('cuda')
            return t.to(_d, non_blocking=True)
        return t

    def _p3r_prev_session(self, ip_win, win0, Tp, prev_in_win, W, dev):
        (B_, T_) = ip_win.shape
        prev_abs = torch.full((B_, T_), -1, device=dev, dtype=torch.long)
        if prev_in_win is not None:
            prev_abs = torch.where(prev_in_win >= 0, prev_in_win.to(torch.long) + int(win0), prev_abs)
        (S, ch) = (int(self.p3r_slots), int(self.p3r_ch))
        if S > 0 and self.p3r_n > 0 and (ch > 0):
            _start = int(self.p3r_i0)
            _n = int(self.p3r_n)
            _LZ = os.environ.get('TABBY_LIBIDX_LAZY', '1') == '1'
            _idx_will_run = bool(LIB_P3R_INDEX) and _P3R_G.get('last_pos') is not None
            _need_jc = not _LZ or not _idx_will_run
            _tok = self._ringview(slice(0, _n), _DEV0).reshape(-1).to(torch.long)
            _ck = getattr(self, '_p3r_ck', None)
            if (_need_jc or _ck is None) and (_ck is None or _ck[0] != _n or _ck[1] != ch or (_ck[2] != dev)):
                _jj0 = _arange_c(_n, device=dev).repeat_interleave(ch) if _need_jc else None
                _cc0 = _arange_c(ch, device=dev).repeat(_n) if _need_jc else None
                _rk0 = _jj0 * ch + (ch - 1 - _cc0) if _need_jc else _arange_c(_n, device=dev).repeat_interleave(ch) * ch + (ch - 1 - _arange_c(ch, device=dev).repeat(_n))
                self._p3r_ck = (_n, ch, dev, _jj0, _cc0, _rk0)
                _ck = self._p3r_ck
            (_jj, _cc, _rank) = (_ck[3], _ck[4], _ck[5])
            _BIG = _n * ch
            _need_bk = _need_jc
            _bk = getattr(self, '_p3r_bk', None)
            if _need_bk and (_bk is None or _bk[0] != B_ or _bk[1] != _n * ch or (_bk[2] != dev)):
                _bk = (B_, _n * ch, dev, _arange_c(B_, device=dev).repeat_interleave(_n * ch))
                self._p3r_bk = _bk
            _br = _bk[3] if _bk is not None else None
            if os.environ.get('TABBY_LIB_PADMASK', '0') == '1':
                try:
                    _bad_t = _tok < 0
                    _keydiag = {'max_pre': int(_tok.max()) if _tok.numel() else -1, 'over50257_n': int((_tok >= 50257).sum()), 'eq50257_n': int((_tok == 50257).sum()), 'neg_n': int((_tok < 0).sum())}
                    _P3R_G['keydiag'] = _keydiag
                    _n_pad_k = int((_tok < 0).sum())
                    if bool(_bad_t.any()):
                        _pad_rank = torch.cumsum(_bad_t.to(torch.long), dim=0) - 1
                        _uniq = 50258 + _pad_rank
                        _padrank_used = True
                        _tok = torch.where(_bad_t, _uniq, _tok)
                        _P3R_G['padmask_pos_n'] = int(_bad_t.sum())
                        _P3R_G['padmask_src'] = 'unique-key(50258+i)'
                    else:
                        _P3R_G['padmask_pos_n'] = 0
                        _P3R_G['padmask_src'] = 'no-pad'
                except Exception as _pm_e:
                    _P3R_G['padmask_err'] = repr(_pm_e)[:60]
            _tok_t = _tok.repeat(B_)
            _rank_t = _rank.repeat(B_)
            _KS_PAD = 50258 + int(locals().get('_n_pad_k', 0)) if os.environ.get('TABBY_LIB_PADMASK', '0') == '1' else 50258
            if os.environ.get('TABBY_LIB_PADMASK', '0') == '1':
                try:
                    _max_tok = int(_tok_t.max()) if _tok_t.numel() else 0
                    _n_pad_now = int((_tok_t >= 50258).sum())
                    _geo_ok = _max_tok < _KS_PAD and _n_pad_now <= _KS_PAD - 50258
                    _P3R_G['padkey_span'] = int(_KS_PAD)
                    _P3R_G['padkey_geo_ok'] = bool(_geo_ok)
                    _P3R_G['padkey_dup'] = 0 if _geo_ok else 1
                    _P3R_G['padkey_warn'] = 'ok' if _geo_ok else 'GEO_FAIL(max_tok=%d,npad=%d)' % (_max_tok, _n_pad_now)
                except Exception as _pk_e:
                    _P3R_G['padkey_err'] = repr(_pk_e)[:60]
            _keyr = _br * _KS_PAD + _tok_t if _need_bk else None
            _used_idx = False
            if LIB_P3R_INDEX:
                _lp9 = _P3R_G.get('last_pos')
                if _lp9 is not None:
                    _tp9 = _lp9[ip_win.reshape(B_, T_).clamp(0, _lp9.numel() - 1)]
                    _tq9 = int(win0) + _arange_c(T_, device=dev).reshape(1, T_)
                    (_hr9, _9) = self._p3r_lookup(_tp9.clamp(min=0))
                    _th9 = (_tp9 >= 0) & (_tp9 < _tq9) & _hr9
                    prev_abs = _candk_choose(self, prev_abs, _tp9, _th9, _P3R_G.get('last_pos2'), ip_win, win0, B_, T_, dev, int(os.environ.get('TABBY_LIB_CANDK', '1') or 1))
                    _used_idx = True
            self._prev_src_idx = bool(_used_idx)
            if not _used_idx and _jj is None:
                _need_jc = True
                _need_bk = True
                _jj0 = _arange_c(_n, device=dev).repeat_interleave(ch)
                _cc0 = _arange_c(ch, device=dev).repeat(_n)
                self._p3r_ck = (_n, ch, dev, _jj0, _cc0, _ck[5] if _ck is not None else _jj0 * ch + (ch - 1 - _cc0))
                _ck = self._p3r_ck
                (_jj, _cc, _rank) = (_ck[3], _ck[4], _ck[5])
                if _bk is None:
                    _bk = (B_, _n * ch, dev, _arange_c(B_, device=dev).repeat_interleave(_n * ch))
                    self._p3r_bk = _bk
                _br = _bk[3]
                _keyr = _br * _KS_PAD + _tok_t
            _od = torch.zeros(1, dtype=torch.long, device=dev)
            _sk = torch.full((1,), -1, dtype=torch.long, device=dev)
            if not _used_idx and os.environ.get('TABBY_P3R_CHUNKMAX', '1') == '1':
                _K = int(os.environ.get('TABBY_P3R_CHUNK_K', '8'))
                _best = torch.full((B_, 50257), -1, device=dev, dtype=torch.long)
                _Nt = int(_tok.numel())
                _sz = (_Nt + _K - 1) // _K
                _rk1 = _rank.reshape(-1)
                for _k1 in range(_K):
                    _a1 = _k1 * _sz
                    _b1 = min(_a1 + _sz, _Nt)
                    if _a1 >= _b1:
                        break
                    _tb1 = _tok[_a1:_b1]
                    _vb1 = _tb1 >= 0
                    if not bool(_vb1.any()):
                        continue
                    _idx1 = _tb1[_vb1].reshape(1, -1).expand(B_, -1)
                    _val1 = _rk1[_a1:_b1][_vb1].reshape(1, -1).expand(B_, -1)
                    _best.scatter_reduce_(1, _idx1, _val1, reduce='amax', include_self=True)
                _jb1 = _best // ch
                _cb1 = ch - 1 - _best % ch
                _ab1 = (_start + _jb1) * ch + _cb1
                _ab1 = torch.where(_best >= 0, _ab1, torch.full_like(_ab1, -1))
                _cand1 = _ab1.gather(1, ip_win.reshape(B_, T_).clamp(0, 50256))
                _q1 = int(win0) + _arange_c(T_, device=dev).reshape(1, T_)
                _hit1 = (_cand1 >= 0) & (_cand1 < _q1)
                prev_abs = torch.where((prev_abs < 0) & _hit1, _cand1, prev_abs)
                pass
            elif not _used_idx:
                _od = torch.argsort(_keyr * _BIG + _rank_t, stable=True)
                _sk = _keyr[_od]
            _last = torch.ones_like(_sk, dtype=torch.bool)
            if _sk is not None and _sk.numel() > 1:
                _last[:-1] = _sk[1:] != _sk[:-1]
            if _jj is None:
                _selk = torch.full((1,), int(_start), device=dev, dtype=torch.long)
                _selc = torch.zeros(1, device=dev, dtype=torch.long)
            else:
                _selk = (_start + _jj.repeat(B_))[_od][_last]
                _selc = _cc.repeat(B_)[_od][_last]
            _selkey = _sk[_last]
            _bq = _arange_c(B_, device=dev).repeat_interleave(T_)
            _keyq = _bq * 50258 + ip_win.reshape(-1)
            if os.environ.get('TABBY_SELKEY_PROBE') == '1':
                print('[SELKEY] n=%d ch=%d ｜ _selkey 长度=%d ｜ _tok 长度=%d ｜ B=%d T=%d' % (_n, ch, int(_selkey.numel()), int(_tok.numel()), B_, T_), flush=True)
                print('[SELKEY]   _selkey 前5=%s ｜ 后5=%s' % (_selkey[:5].tolist(), _selkey[-5:].tolist()), flush=True)
                print('[SELKEY]   _keyq 前5=%s ｜ ip_win[0]前5=%s' % (_keyq[:5].tolist(), ip_win[0, :5].tolist()), flush=True)
                _mm = int((_selkey == _keyq.reshape(-1)[0]).sum().item())
                print('[SELKEY]   _keyq[0]=%d 在 _selkey 里出现 %d 次' % (int(_keyq.reshape(-1)[0]), _mm), flush=True)
            _ix = torch.searchsorted(_selkey, _keyq, right=True) - 1
            _okq = _ix >= 0
            _ixc = _ix.clamp(min=0)
            _hit = (_okq & (_selkey[_ixc] == _keyq)).reshape(B_, T_)
            _cand = torch.where(_hit.reshape(-1), _selk[_ixc] * ch + _selc[_ixc], torch.full_like(_keyq, -1)).reshape(B_, T_)
            _pv_on = os.environ.get('TABBY_PREVSHARE', '1') == '1'
            _pv_key = None
            _pv_hit = False
            if _pv_on:
                try:
                    _pv_key = (int(_P3R_G.get('ingest_n', 0) or 0), int(B_), int(T_))
                    _pv_c = globals().setdefault('_PV_CACHE', {})
                    if _pv_key in _pv_c:
                        prev_abs = _pv_c[_pv_key]
                        globals()['_PV_HIT'] = int(globals().get('_PV_HIT', 0)) + 1
                        _pv_hit = True
                except Exception:
                    _pv_key = None
            if not _pv_hit:
                prev_abs = torch.where((prev_abs < 0) & _hit, _cand, prev_abs)
            if os.environ.get('TABBY_T6WIRE', '1') == '1':
                try:
                    _g6w = globals().get('_T6_INV')
                    _tb6 = _g6w.get('tbl') if _g6w else None
                    if _tb6 is not None:
                        _ids6 = ip_win.clamp(0, int(_tb6.shape[0]) - 1).to(torch.long)
                        _cands6 = _tb6[_ids6]
                        _qq6 = (int(win0) + _arange_c(T_, device=dev).reshape(1, T_)).expand(B_, T_).unsqueeze(-1)
                        _ok6 = (_cands6 >= 0) & (_cands6 < _qq6)
                        _mx6 = torch.where(_ok6, _cands6, torch.full_like(_cands6, -1)).max(dim=-1).values
                        _hit6 = _mx6 >= 0
                        _ne6 = (prev_abs < 0) & _hit6
                        if not _pv_hit:
                            prev_abs = torch.where(_ne6, _mx6, prev_abs)
                        if not globals().get('_T6W_SAID'):
                            globals()['_T6W_SAID'] = True
                            print('[T6] 倒排表已接入候选链（先匹配到谁就返回谁）', flush=True)
                    if os.environ.get('TABBY_WIRE2', '1') == '1':
                        try:
                            _g2w = globals().get('_T6_INV')
                            _tb2w = _g2w.get('tbl') if _g2w else None
                            _ids2w = ip_win.clamp(0, int(_tb2w.shape[0]) - 1).to(torch.long) if _tb2w is not None else None
                            _q2w = (int(win0) + _arange_c(T_, device=dev).reshape(1, T_)).expand(B_, T_)
                            _cs2w = getattr(self, '_curdoc_start_v', None)
                            if _cs2w is not None and _ids2w is not None:
                                _m2a = self._range_match(int(_cs2w), _q2w + 1, _q2w, _ids2w, _tb2w)
                                if _m2a is not None:
                                    if not _pv_hit:
                                        prev_abs = torch.where((prev_abs < 0) & (_m2a >= 0), _m2a, prev_abs)
                            if _ids2w is not None:
                                _q4 = _q2w.reshape(-1)
                                _m2b = self._range_match((_q4 - 4096).clamp(min=0), (_q4 - 512).clamp(min=0), _q4, _ids2w.reshape(-1), _tb2w)
                                if _m2b is not None:
                                    _m2b = _m2b.reshape(B_, T_)
                                    _d2b = _q2w - _m2b
                                    _hit2b = (_m2b >= 0) & (_d2b > 0) & (_d2b <= 512)
                                    if not _pv_hit:
                                        prev_abs = torch.where((prev_abs < 0) & _hit2b, _m2b, prev_abs)
                                        if _pv_on and _pv_key is not None and (not _pv_hit):
                                            try:
                                                globals().setdefault('_PV_CACHE', {})[_pv_key] = prev_abs.clone()
                                                if len(globals()['_PV_CACHE']) > 8:
                                                    for _kk in list(globals()['_PV_CACHE'].keys())[:-4]:
                                                        del globals()['_PV_CACHE'][_kk]
                                            except Exception:
                                                pass
                            if not globals().get('_W2_SAID'):
                                globals()['_W2_SAID'] = True
                                print('[W2] 当前文章表 + 4096-512表 已接入（带 q 的范围匹配）', flush=True)
                        except Exception as _e2w:
                            if not globals().get('_W2_ERR'):
                                globals()['_W2_ERR'] = True
                                print('[W2] err %r' % (_e2w,), flush=True)
                except Exception as _e6w:
                    if not globals().get('_T6W_ERR'):
                        globals()['_T6W_ERR'] = True
                        print('[T6] wire err %r' % (_e6w,), flush=True)
        q_abs = int(win0) + _arange_c(T_, device=dev)
        if os.environ.get('TABBY_EQ_CHECK') == '1' and S > 0 and (self.p3r_n > 0):
            try:
                _lp = _P3R_G.get('last_pos')
                if _lp is not None:
                    _q2 = win0 + _arange_c(T_, device=dev).reshape(1, T_)
                    _p2 = _lp[ip_win.clamp(0, _lp.numel() - 1)]
                    _h2 = (_p2 >= 0) & (_p2 < _q2)
                    _pa_win = prev_abs - int(win0)
                    _in_win = _pa_win >= 0
                    _acc = _in_win | _h2
                    _mis = int((~_acc).sum().item())
                    _both = _in_win & _h2
                    _diff = int((_pa_win[_both] + int(win0) != _p2[_both]).sum().item()) if _both.any() else 0
                    _onlyA = int((_in_win & ~_h2).sum().item())
                    _onlyB = int((_h2 & ~_in_win).sum().item())
                    print('[EQ-CHECK] 位置覆盖: 窗口内=%d 表命中=%d ｜ 两者都有=%d 值不同=%d ｜ 仅窗口=%d 仅表=%d ｜ 都无=%d' % (int(_in_win.sum()), int(_h2.sum()), int(_both.sum()), _diff, _onlyA, _onlyB, _mis), flush=True)
            except Exception as _e:
                print('[EQ-CHECK] err %r' % _e, flush=True)
        if os.environ.get('TABBY_CHUNKMAX_EQ') == '1' and S > 0 and (self.p3r_n > 0):
            try:
                _st3 = int(self.p3r_i0)
                _nn3 = int(self.p3r_n)
                _tk3 = self._ringview(slice(0, _nn3), _DEV0).reshape(-1).to(torch.long)
                _N3 = int(_tk3.numel())
                _K3 = int(os.environ.get('TABBY_CHUNK_K', '8'))
                _col3 = _arange_c(_N3, device=dev) % ch
                _j3 = _arange_c(_N3, device=dev) // ch
                _rk3 = _j3 * ch + (ch - 1 - _col3)
                _sz3 = (_N3 + _K3 - 1) // _K3
                _best = torch.full((B_, 50257), -1, device=dev, dtype=torch.long)
                for _k3 in range(_K3):
                    _a3 = _k3 * _sz3
                    _b3 = min(_a3 + _sz3, _N3)
                    if _a3 >= _b3:
                        break
                    _tb = _tk3[_a3:_b3]
                    _rb = _rk3[_a3:_b3]
                    _vb = _tb >= 0
                    if not bool(_vb.any()):
                        continue
                    _tb = _tb[_vb]
                    _rb = _rb[_vb]
                    _idx = _tb.reshape(1, -1).expand(B_, -1)
                    _val = _rb.reshape(1, -1).expand(B_, -1)
                    _best.scatter_reduce_(1, _idx, _val, reduce='amax', include_self=True)
                _jb3 = _best // ch
                _cb3 = ch - 1 - _best % ch
                _abs3 = (_st3 + _jb3) * ch + _cb3
                _abs3 = torch.where(_best >= 0, _abs3, torch.full_like(_abs3, -1))
                _qid3 = ip_win.clamp(0, 50256)
                _cand3 = _candk_expand(_abs3, _qid3, _P3R_G.get('last_pos'), _P3R_G.get('last_pos2'), int(os.environ.get('TABBY_LIB_CANDK', '1') or 1))
                _qabs3 = win0 + _arange_c(T_, device=dev).reshape(1, T_)
                _ck2 = int(os.environ.get('TABBY_LIB_CANDK', '1') or 1)
                if _ck2 >= 2:
                    try:
                        _lp2_g = _P3R_G.get('last_pos2')
                        if _lp2_g is None:
                            pass
                        else:
                            _p2 = _lp2_g.reshape(-1)[_qid3.clamp(0, _lp2_g.numel() - 1)]
                            _ok2 = (_p2 >= 0) & (_p2 < _qabs3)
                            pass
                            pass
                            pass
                            pass
                    except Exception as _ck_e:
                        pass
                _hit3 = (_cand3 >= 0) & (_cand3 < _qabs3)
                _pw3 = prev_abs - int(win0)
                _inw3 = _pw3 >= 0
                _alt3 = torch.where(_inw3, prev_abs, torch.where(_hit3, _cand3, torch.full_like(_cand3, -1)))
                _bad3 = int((_alt3 != prev_abs).sum().item())
                print('[CHUNKMAX] win0=%d K=%d ｜ 总=%d ｜ 与 argsort 不同=%d' % (int(win0), _K3, int((ip_win >= 0).sum().item()), _bad3), flush=True)
            except Exception as _e:
                print('[CHUNKMAX] err %r' % _e, flush=True)
        if os.environ.get('TABBY_SCATTER_EQ') == '1' and S > 0 and (self.p3r_n > 0):
            try:
                _st = int(self.p3r_i0)
                _nn = int(self.p3r_n)
                _tk = self._ringview(slice(0, _nn), _DEV0).reshape(-1).to(torch.long)
                _nc2 = _tk.numel()
                _col2 = _arange_c(_nc2, device=dev) % ch
                _j2 = _arange_c(_nc2, device=dev) // ch
                _rk2 = _j2 * ch + (ch - 1 - _col2)
                _ok2 = _tk >= 0
                for _bi in range(B_):
                    _tkb = _tk[_ok2]
                    _rkb = _rk2[_ok2]
                    _mx = torch.full((50257,), -1, device=dev, dtype=torch.long)
                    _mx.scatter_reduce_(0, _tkb.clamp(0, 50256), _rkb, reduce='amax', include_self=True)
                    _qid = ip_win[_bi].clamp(0, 50256)
                    _pm = _mx[_qid]
                    _hitb = _pm >= 0
                    _jb = _pm // ch
                    _cb = ch - 1 - _pm % ch
                    _absb = (_st + _jb) * ch + _cb
                    _qabs_b = win0 + _arange_c(T_, device=dev)
                    _good = _hitb & (_absb < _qabs_b)
                    _pa_a = prev_abs[_bi] - int(win0)
                    _aw = _pa_a >= 0
                    _diff_n = int((_aw & _good & (_pa_a + int(win0) != _absb)).sum().item())
                    _ov = int((_aw & _good).sum().item())
                    if _bi == 0:
                        print('[SCATTER-EQ] 位置=%d ｜ argsort有=%d scatter有=%d ｜ 重叠=%d 值不同=%d' % (int(win0), int(_aw.sum()), int(_good.sum()), _ov, _diff_n), flush=True)
            except Exception as _e:
                print('[SCATTER-EQ] err %r' % _e, flush=True)
        _W512c = 512 if os.environ.get('TABBY_LIB_TRIG512', '0') == '1' else 256
        trig = (prev_abs >= 0) & (q_abs - prev_abs > _W512c)
        ok = ip_win >= 0
        if os.environ.get('TABBY_EQ2') == '1' and S > 0 and (self.p3r_n > 0):
            try:
                _lp = _P3R_G.get('last_pos')
                if _lp is not None:
                    _pw = prev_abs - int(win0)
                    _inw = _pw >= 0
                    _tp = _lp[ip_win.clamp(0, _lp.numel() - 1)]
                    _tq = win0 + _arange_c(T_, device=dev).reshape(1, T_)
                    (_hr, _) = self._p3r_lookup(_tp.clamp(min=0))
                    _th = (_tp >= 0) & (_tp < _tq) & _hr
                    _alt = torch.where(_inw, prev_abs, torch.where(_th, _tp, torch.full_like(_tp, -1)))
                    _alt = torch.where(ok, _alt, torch.full_like(_alt, -1))
                    _bad = int((_alt != prev_abs).sum().item())
                    _tot = int(ok.sum().item())
                    if B_ > 0:
                        print('[EQ2] win0=%d ｜ 总位置=%d ｜ 两版返回值不同=%d（%.2f%%）' % (int(win0), _tot, _bad, 100.0 * _bad / max(_tot, 1)), flush=True)
            except Exception as _e:
                print('[EQ2] err %r' % _e, flush=True)
        return (torch.where(ok, prev_abs, torch.full_like(prev_abs, -1)), trig & ok)

    def forward(self, x, token_ids=None, return_aux=False, cur_start=None, lib_call='auto'):
        _last = globals().get('_LASTHASH')
        (B, T, D) = x.shape
        _mech_tick(self)
        if os.environ.get('TABBY_LIB_TIMING') == '1':
            _SEG['_dump_n'] = _SEG.get('_dump_n', 0) + 1
            if _SEG['_dump_n'] % 40 == 1 and _SEG.get('entry_n'):
                _tot = sum((v for (k, v) in _SEG.items() if not k.endswith('_n') and (not k.startswith('_'))))
                print('[SEG] 调用数=%d ｜ entry=%.1fms(%.0f%%) build=%.1fms(%.0f%%) gate=%.1fms(%.0f%%) readout=%.1fms(%.0f%%) tail=%.1fms(%.0f%%) ｜ 合计=%.1fms' % (_SEG.get('entry_n', 0), _SEG.get('entry', 0) * 1000.0, 100 * _SEG.get('entry', 0) / max(_tot, 1e-09), _SEG.get('build', 0) * 1000.0, 100 * _SEG.get('build', 0) / max(_tot, 1e-09), _SEG.get('gate', 0) * 1000.0, 100 * _SEG.get('gate', 0) / max(_tot, 1e-09), _SEG.get('readout', 0) * 1000.0, 100 * _SEG.get('readout', 0) / max(_tot, 1e-09), _SEG.get('tail', 0) * 1000.0, 100 * _SEG.get('tail', 0) / max(_tot, 1e-09), _tot * 1000.0), flush=True)
        _LIB_CALLS['by_inst'][id(self)] = _LIB_CALLS['by_inst'].get(id(self), 0) + 1
        if _os.environ.get('TABBY_LIB_CALLS') == '1' and _LIB_CALLS['n'] % 36 == 0:
            import collections as _cl
            _d = _cl.Counter(_LIB_CALLS['by_inst'].values())
            print('[LIB-CALLS] 总=%d ｜ 每实例调用次数的分布=%s' % (_LIB_CALLS['n'], dict(_d)), flush=True)
        cap = {}
        h = None
        if self.lib_on:

            def _hk(mod, inp, out):
                cap['x'] = inp[0]
                cap['qkv'] = out
            if not getattr(self, '_hk_said', False):
                self._hk_said = True
                print('[HK] base=%s has_qkv=%s base_type=%s' % (type(self.base).__name__, hasattr(self.base, 'qkv'), type(self.base).__mro__[0].__name__), flush=True)
            _tgt = getattr(self.base, 'qkv', None)
            if _tgt is None:
                _tgt = self.base
            h = _tgt.register_forward_hook(_hk)
        _BG_MODE = os.environ.get('TABBY_MEM_BASE_GRAD', '0') == '1'
        _bg_prev = None
        if _BG_MODE and (not globals().get('_BG_PRINTED')):
            globals()['_BG_PRINTED'] = True
            print('[BG-SPLIT] 切换生效：进入时 grad=%s ⇒ 将为 base 开梯度' % (torch.is_grad_enabled(),), flush=True)
        if _BG_MODE:
            _bg_prev = torch.is_grad_enabled()
            torch.set_grad_enabled(True)
        try:
            y = self.base(x)
        finally:
            if h is not None:
                h.remove()
            if _BG_MODE:
                torch.set_grad_enabled(False)
        _lib_call_off = lib_call == 'off'
        if not self.lib_on or _lib_call_off or 'x' not in cap:
            if _BG_MODE and _bg_prev is not None:
                torch.set_grad_enabled(_bg_prev)
            return (y, None) if return_aux else y
        self._c_n = getattr(self, '_c_n', 0) + 1
        _IDEM = os.environ.get('TABBY_LIB_IDEMPOTENT', '0') == '1' and self.lib_detach
        if _IDEM:
            if self._c_n % 3 == 1:
                self._c_cache = None
            elif getattr(self, '_c_cache', None) is not None:
                (_ro_d, _g_d) = self._c_cache
                info = {'active': True, 'idem_hit': '1'}
                self._mech(info)
                if self.lib_p5:
                    if _BG_MODE and _bg_prev is not None:
                        torch.set_grad_enabled(True)
                    if os.environ.get('TABBY_NOINJ', '1') == '1' and os.environ.get('TABBY_POOL_KV', '1') == '1':
                        return y
                    return y + _g_d * (_ro_d - y)
                return y
        _LIB_CALLS['n'] += 1
        if os.environ.get('TABBY_LIB_PHASE') == '1':
            import traceback as _tb
            _frames = _tb.extract_stack()
            _ck = any(('checkpoint' in (f.filename or '') for f in _frames))
            _grad = torch.is_grad_enabled()
            _ph = 'recompute' if _ck else 'forward'
            _PH['cnt'][_ph] = _PH['cnt'].get(_ph, 0) + 1
            _PH['by_inst'][id(self) % 100000, _ph] = _PH['by_inst'].get((id(self) % 100000, _ph), 0) + 1
            if _PH['cnt'][_ph] in (1, 2, 3):
                print('[PHASE] inst=%d call#%d phase=%s grad_enabled=%s 累计=%s' % (id(self) % 100000, self._c_n, _ph, _grad, dict(_PH['cnt'])), flush=True)
        if os.environ.get('TABBY_MEM_GRADDBG') == '1':
            _g = getattr(self, '_graddbg', 0) + 1
            self._graddbg = _g
            if _g <= 2:
                try:
                    _rr = torch.is_grad_enabled()
                    _ir = None
                    for _k in ('x', 'h', 'h1'):
                        _v = cap.get(_k) if isinstance(cap, dict) else None
                        if torch.is_tensor(_v):
                            _ir = bool(_v.requires_grad)
                            break
                    print('[MEM-GRAD] call#%d grad_enabled=%s 输入.requires_grad=%s ⇒ 图书馆%s计算图' % (_g, _rr, _ir, '在' if _rr and _ir else '不在'), flush=True)
                except Exception as _ge:
                    print('[MEM-GRAD] err %r' % (_ge,), flush=True)
        (PH, HD) = (self.PH_, self.HD_)
        xp = cap['x']
        Tp = xp.shape[1]
        ld = getattr(self.base, 'last_dyn', None)
        ch = int(ld['chunk']) if ld else int(self.base.chunk)
        if not getattr(self, '_ch_said', False):
            self._ch_said = True
            print('[CH] ld=%s base_chunk=%s ch=%s Tp=%s nc=%s S=%s win0=%s' % (None if ld is None else dict(ld), getattr(self.base, 'chunk', None), ch, Tp, Tp // ch, self.lib_p3r, getattr(self, 'p3r_i0_win', None)), flush=True)
        nc = Tp // ch
        info = {'active': True, 'L': self.lib_L, 'kseg': self.lib_kseg, 'P2': self.lib_p2, 'P3': int(self.lib_p3), 'P4': int(self.lib_p4), 'P5': int(self.lib_p5), 'P6': int(self.lib_p6), 'g': '%.6f' % float(self.lib_g.detach()) if os.environ.get('TABBY_CUT5', '1') != '1' or int(os.environ.get('TABBY_LIB_MECH_EVERY', '0') or 0) > 0 or (not getattr(self, '_mech_once', False)) else 'skip', 'chunk': ch, 'Tp': Tp, 'nc': nc, 'P3_state_numel': self.lib_L * ch * D, 'P3_addr': 'absolute_token_index'}
        if not globals().get('_SELFCERT_SAID'):
            globals()['_SELFCERT_SAID'] = True
            try:
                _env = os.environ.get
                _sc = 'trig4=%s|ent=%s|noinj=%s|noro=%s|T6=%s|T6W=%s|T1R=%s|T1W=%s|RANGE=%s|W2=%s|KINDEP=%s|fivefirst=%s|P4skip=%s|DBLOOM=%s|DYNK=%s' % (_env('TABBY_SIX4', '1'), _env('TABBY_SIX', '1'), _env('TABBY_NOINJ', '1'), _env('TABBY_ROSKIP', '1'), _env('TABBY_T6', '1'), _env('TABBY_T6WIRE', '1'), _env('TABBY_T1REAL', '1'), _env('TABBY_T1WIRE', '1'), _env('TABBY_RANGE', '1'), _env('TABBY_WIRE2', '1'), _env('TABBY_KINDEP', '1'), _env('TABBY_LIB_FIVE_FIRST', '1'), _env('TABBY_LIB_P4_SKIP', '1'), _env('TABBY_LIB_DBLOOM', '0'), _env('TABBY_LIB_DYNK', '0'))
                print('[SELFCERT] ' + _sc, flush=True)
            except Exception as _es:
                print('[SELFCERT] err %r' % (_es,), flush=True)
        try:
            _g6p = globals().get('_T6_INV')
            if _g6p and _g6p.get('cnt') is not None:
                _c6 = _g6p['cnt']
                pass
            else:
                pass
        except Exception as _e6p:
            pass
        if os.environ.get('TABBY_PROFB') == '1':
            try:
                _pb2 = globals().get('_PB', {})
                _acc2 = _pb2.get('acc', {})
                _n2 = int(_pb2.get('n', 0)) + 1
                _pb2['n'] = _n2
                if _n2 % 2 == 0:
                    print('[PB] n=%d %s' % (_n2, {k: round(v / max(_n2, 1), 2) for (k, v) in _acc2.items()}), flush=True)
            except Exception:
                pass
        try:
            _gm9 = globals().get('_T6_GUARD', {})
            pass
        except Exception:
            pass
        if os.environ.get('TABBY_FINE') == '1':
            try:
                _fn2 = int(_SEG.get('f2_n', 0))
                if _fn2 > 0 and _fn2 % 5 == 0:
                    print('[FINE2] n=%d tree=%.1fms/次' % (_fn2, float(_SEG.get('f2_tree_ms', 0.0)) / _fn2), flush=True)
            except Exception:
                pass
        try:
            globals()['_T6_STEP'] = int(globals().get('_T6_STEP', 0)) + 1
        except Exception:
            pass
        try:
            globals()['_WR_STEP'] = int(globals().get('_WR_STEP', 0)) + 1
        except Exception:
            pass
        _ft('T0_entry')
        _segbegin('entry')
        if os.environ.get('TABBY_LIB_NOOP') == '1':
            pass
            self._mech(info)
            if _BG_MODE and _bg_prev is not None:
                torch.set_grad_enabled(True)
            return (y, None) if return_aux else y
        aux = None
        if nc < 2:
            pass
            aux = {'s_tok': None, 'cand': None, 'label_ok': None}
            self.last_lib = {'info': info, 'ptr_abs': None, 'ptr_ids': None, 'sel_seg': None, 'g': torch.zeros(B, T, 1), 'trigger': torch.zeros(B, T, dtype=torch.bool)}
            self._mech(info)
            if _BG_MODE and _bg_prev is not None:
                torch.set_grad_enabled(True)
            return (y, aux) if return_aux else y
        qkv = cap['qkv']
        if os.environ.get('TABBY_EARLYEXIT', '1') == '1' and token_ids is not None:
            try:
                _dev_fix = getattr(x, 'device', torch.device('cuda'))
                _ee_ti = token_ids[:, :Tp]
                if os.environ.get('TABBY_WFIX', '1') == '1':
                    _W_fix = 512 if os.environ.get('TABBY_LIB_TRIG512', '0') == '1' else 256
                else:
                    _W_fix = 512
                (_ee_prev, _ee_trig) = self._prev_and_trig(_ee_ti, int(_W_fix))
                globals()['_OPCUT8'] = True
                _ee_on = bool(_ee_trig.any())
                if not _ee_on:
                    pass
                    self._mech(info)
                    if not globals().get('_EE_SAID'):
                        globals()['_EE_SAID'] = True
                        print('[EE] 入口早退生效（未触发 ⇒ 省掉 qbar+树+后续）', flush=True)
                    _dev_fix = x.device if torch.is_tensor(x) else 'cuda'
                    _g0 = torch.zeros(B, T, 1, device=_dev_fix)
                    self.last_lib = {'info': info, 'ptr_abs': None, 'ptr_ids': None, 'sel_seg': None, 'g': _g0, 'trigger': torch.zeros(B, T, dtype=torch.bool, device=_dev_fix)}
                    if _BG_MODE and _bg_prev is not None:
                        torch.set_grad_enabled(True)
                    return (y, None) if return_aux else y
            except Exception as _eee:
                if not globals().get('_EE_ERR'):
                    globals()['_EE_ERR'] = True
                    print('[EE] err %r' % (_eee,), flush=True)
        (q, k, v) = (qkv[..., :D], qkv[..., D:2 * D], qkv[..., 2 * D:])
        (q, k) = (F.elu(q) + 1.0, F.elu(k) + 1.0)
        if os.environ.get('TABBY_VIEWFIX', '0') == '1':
            qr = q.reshape(B, nc, ch, PH, HD).permute(0, 3, 1, 2, 4)
        else:
            qr = q.reshape(B, Tp, PH, HD).permute(0, 2, 1, 3).reshape(B, PH, nc, ch, HD)
        if os.environ.get('TABBY_VIEWFIX', '0') == '1':
            kr = k.reshape(B, nc, ch, PH, HD).permute(0, 3, 1, 2, 4)
        else:
            kr = k.reshape(B, Tp, PH, HD).permute(0, 2, 1, 3).reshape(B, PH, nc, ch, HD)
        ip = None
        if token_ids is not None:
            _ck_st = int(os.environ.get('TABBY_LIB_CANDK', '1') or 1)
            if _ck_st >= 2:
                try:
                    _lp2_s = _P3R_G.get('last_pos2')
                    _lp_s = _P3R_G.get('last_pos')
                    if _lp2_s is not None and _lp_s is not None:
                        pass
                        pass
                        pass
                        pass
                    else:
                        pass
                except Exception as _ck_se:
                    pass
            ip = token_ids.reshape(B, -1)
            if os.environ.get('TABBY_LIB_PADCHK', '1') != '0':
                try:
                    _chf = 0
                    for _o in (self, getattr(self, 'base', None)):
                        if _o is None:
                            continue
                        for _n in ('p3r_ch', 'lib_ch', 'ch', 'chunk'):
                            _v = getattr(_o, _n, None)
                            if isinstance(_v, int) and _v > 0:
                                _chf = _v
                                break
                        if _chf:
                            break
                    if not _chf:
                        _chf = int(info.get('curdoc_ch', 0) or 0)
                    if not _chf:
                        pass
                    _NA_c = int(os.environ.get('TABBY_LIB_ATTN512', '512'))
                    _chk_w = Tp if os.environ.get('TABBY_PADCHK_FULL', '0') == '1' else max(_chf, Tp - _NA_c)
                    if os.environ.get('TABBY_CUT3', '1') != '1' and _chf > 0 and (_chk_w % _chf == 0):
                        _segf = ip[:, :_chk_w].reshape(B, _chk_w // _chf, _chf)
                        _ise = _segf == 50256
                        _any = _ise.any(dim=2)
                        _flip = torch.flip(_ise.to(torch.int8), dims=[2])
                        _after = torch.flip(_flip.cumsum(dim=2), dims=[2]) > 0
                        _bad = (_after & (_segf != -1)).sum()
                        pass
                        pass
                        pass
                        pass
                        pass
                        if int(_bad) > 0:
                            pass
                        else:
                            pass
                except Exception as _pf_e:
                    pass
            if os.environ.get('TABBY_LIB_CURDOC', '0') == '1':
                try:
                    if cur_start is not None:
                        pass
                        _cs = cur_start
                        if _cs is not None:
                            _cs = int(_cs.reshape(-1)[0].item()) if _cs.numel() > 0 else 0
                        pass
                        raise StopIteration
                    pass
                    _eot = ip == 50256
                    _last = ip.shape[1] - 1 - _eot.flip(-1).to(torch.long).argmax(dim=-1)
                    _start = torch.where(_eot.any(dim=-1), _last + 1, torch.zeros_like(_last))
                    pass
                    _ch = 0
                    for _o in (self, getattr(self, 'base', None)):
                        if _o is None:
                            continue
                        for _n in ('p3r_ch', 'chunk', 'ch', 'lib_ch'):
                            _v = getattr(_o, _n, None)
                            if isinstance(_v, int) and _v > 0:
                                _ch = _v
                                break
                        if _ch:
                            break
                    pass
                    pass
                except StopIteration:
                    pass
                except Exception as _cd_e:
                    pass
            if ip.shape[1] < Tp:
                ip = F.pad(ip, (0, Tp - ip.shape[1]), value=-1)
        dev = x.device
        ar_nc = _arange_c(nc, device=dev)
        _p3r_on = self._p3r_ensure(ch, D, dev, xp.dtype)
        _p3r_win0 = getattr(self, 'p3r_i0_win', 0)
        _W0['n'] = _W0.get('n', 0) + 1
        _W0['per_inst'][id(self)] = _W0['per_inst'].get(id(self), 0) + 1
        if os.environ.get('TABBY_WIN0_DBG') == '1':
            _pi = _W0['per_inst']
            _mx = max(_pi.values()) if _pi else 0
            if _W0['n'] <= 6 or _W0['n'] % 36 == 0:
                print('[WIN0ADV] 总自增=%d ｜ 实例数=%d ｜ 单实例最大自增=%d ｜ win0 现在=%d' % (_W0['n'], len(_pi), _mx, self.p3r_i0_win), flush=True)
        self._win0_ref = int(_p3r_win0)
        _ep_env = os.environ.get('TABBY_LIB_WIN_EPOCH')
        if _ep_env is None and globals().get('_SC_N', 0) < 3:
            globals()['_SC_N'] = globals().get('_SC_N', 0) + 1
            import traceback as _tb
            _st = _tb.extract_stack()
            print('[SC] #%d ep_env=None 调用栈:' % globals()['_SC_N'], flush=True)
            for _f in _st[-7:-1]:
                print('     %s:%d %s' % (_f.filename.split(chr(47))[-1], _f.lineno, _f.name), flush=True)
        globals()['_WE_TOT'] = globals().get('_WE_TOT', 0) + 1
        if _ep_env is not None:
            globals()['_WE_OK'] = globals().get('_WE_OK', 0) + 1
        _wkey = None
        if _ep_env is not None:
            _same_win = _P3R_G.get('win_ep') is not None and int(_P3R_G.get('win_ep')) == int(_ep_env)
        else:
            _wk_mode = os.environ.get('TABBY_LIB_WINKEY', 'content')
            if token_ids is None:
                _wkey = None
            elif _wk_mode == 'content':
                try:
                    if os.environ.get('TABBY_CUT6', '1') == '1':
                        _t1 = token_ids.reshape(-1)
                        _n1 = int(_t1.numel())
                        _s1i = _t1[:_SMP] if _n1 >= _SMP else _t1
                        _e1i = _t1[-_SMP:] if _n1 >= _SMP else _t1
                        _m1i = _t1[_n1 // 2:_n1 // 2 + _SMP] if _n1 >= 2 * _SMP else _t1
                        _smp = torch.cat([_s1i, _m1i, _e1i]).detach().to('cpu').numpy().tobytes()
                        _wkey = (tuple(token_ids.shape), str(token_ids.dtype), int(_n1), hashlib.sha1(_smp).hexdigest())
                    else:
                        _wb = token_ids.detach().to('cpu').contiguous().numpy().tobytes()
                        _wkey = (tuple(token_ids.shape), str(token_ids.dtype), hashlib.sha1(_wb).hexdigest())
                except Exception:
                    _wkey = token_ids
            else:
                _wkey = token_ids
            _same_win = _wkey is not None and _P3R_G.get('win_key') == _wkey
        _same_win = bool(_same_win) and bool(LIB_WIN_FREEZE)
        if _same_win:
            pass
        else:
            if _p3r_on:
                self.p3r_i0_win = _p3r_win0 + Tp
            _P3R_G['ingest_n'] = int(_P3R_G.get('ingest_n', 0)) + 1
            if _ep_env is not None:
                _P3R_G['win_ep'] = int(_ep_env)
            else:
                _P3R_G['win_key'] = _wkey
            pass
        if _same_win and os.environ.get('TABBY_SAMEEXIT', '1') == '1':
            try:
                _se_k = (id(self), _P3R_G.get('win_ep'), int(B), int(T))
                _se_c = globals().setdefault('_SE_CACHE', {})
                if _se_k in _se_c:
                    _se_v = _se_c[_se_k]
                    globals()['_SE_HIT'] = int(globals().get('_SE_HIT', 0)) + 1
                    return (_se_v, None) if return_aux else _se_v
                globals()['_SE_K'] = _se_k
            except Exception:
                pass
        if _p3r_on and (not _same_win):
            _nret = _p3r_win0 - self.p3r_prev_end
            if os.environ.get('TABBY_P3R_DIAG') == '1':
                print('[P3R-DIAG] win0=%d prev_end=%d nret=%d used=%d slots=%d ch=%d D=%d rebuild=%s stage_keys=%s' % (_p3r_win0, self.p3r_prev_end, _nret, self.p3r_n, self.p3r_slots, ch, D, getattr(self, '_p3r_rebuilt', '?'), sorted(list(self.p3r_stage.keys()))[-3:]), flush=True)
                print('[P3R-ID] id=%s has_win0=%s stage_len=%s mem_id=%s' % (id(self), hasattr(self, 'p3r_i0_win'), len(getattr(self, 'p3r_stage', {}) or {}), id(self)), flush=True)
            if _nret > 0:
                (_r0, _r1) = (self.p3r_prev_end, _p3r_win0)
                _pw = self.p3r_stage.get(_r0) if hasattr(self, 'p3r_stage') else None
                if _pw is not None and (len(_pw) < 4 or int(_pw[2]) != int(ch) or int(_pw[3]) != int(D)):
                    if os.environ.get('TABBY_LIB_STAGE_STRICT', '1') == '1':
                        print('[STAGE-GEOM] 暂存条目几何不符（存 ch=%s D=%s ｜ 现 ch=%s D=%s） ⇒ 跳过本窗入环（不写错地址）' % (_pw[2] if len(_pw) > 2 else '?', _pw[3] if len(_pw) > 3 else '?', ch, D), flush=True)
                        _pw = None
                if _pw is None:
                    self.p3r_stage_miss = getattr(self, 'p3r_stage_miss', 0) + 1
                else:
                    (_xs, _is) = (_pw[0], _pw[1])
                    self._surp_pending = _pw[4] if len(_pw) > 4 else None
                    self._p3r_write(_r0, _is[0].reshape(-1, ch), _xs[0].reshape(-1, ch, D))
                    if LIB_IDX_SCOPE == 'library' and self.p3r_n > 0:
                        try:
                            self._libidx_ensure(ch, D, PH, HD, dev, int(self.lib_p3r))
                            if _IDX_NG[0]:
                                with torch.no_grad():
                                    self._libidx_update(ch, D, PH, HD, dev)
                            else:
                                self._libidx_update(ch, D, PH, HD, dev)
                        except Exception as _ie:
                            print('[LIBIDX] err %r' % (_ie,), flush=True)
            self.p3r_prev_end = _p3r_win0
            if not isinstance(getattr(self, 'p3r_stage', None), dict):
                self.p3r_stage = {}
            _ce_here = _P3R_G.get('tok_ce') if os.environ.get('TABBY_LIB_MIXIDF', '0') == '1' else None
            self.p3r_stage[_p3r_win0] = (xp.detach(), ip.detach() if ip is not None else torch.full((B, Tp), -1, device=dev, dtype=torch.long), int(ch), int(D), _ce_here.detach() if _ce_here is not None else None)
            for _k in [k2 for k2 in self.p3r_stage if k2 < _p3r_win0 - Tp]:
                del self.p3r_stage[_k]
        _jk = (int(nc), bool(self.lib_intra))
        if getattr(self, '_JHKEY', None) != _jk:
            _jhi = ar_nc.reshape(1, nc) <= ar_nc.reshape(nc, 1) if self.lib_intra else ar_nc.reshape(1, nc) < ar_nc.reshape(nc, 1)
            self._JHKEY = _jk
            self._JHI = _jhi
        else:
            _jhi = self._JHI
        _CRANGE = str(os.environ.get('TABBY_LIB_CANDRANGE', 'winL'))
        if _CRANGE in ('winall', 'beyond512'):
            valid_j = _jhi.clone()
        else:
            valid_j = (ar_nc.reshape(1, nc) >= ar_nc.reshape(nc, 1) - self.lib_L) & _jhi
        valid5 = valid_j.reshape(1, 1, nc, 1, nc)
        gate_ok = valid_j.any(dim=1).reshape(1, nc, 1).expand(B, nc, ch).reshape(B, Tp)
        _gate_need_sel = True
        cw = _arange_c(1, ch + 1, device=dev, dtype=qr.dtype).reshape(1, 1, 1, ch, 1)
        qbar = qr.cumsum(dim=3) / cw
        if os.environ.get('TABBY_TREEBASE', '1') == '1':
            try:
                _ss = _LIDX.get('segsig')
                _sn = int(_LIDX.get('segsig_n', 0))
                _tb_full = os.environ.get('TABBY_TREEBASE_FULL', '1') == '1'
                _n_min = 2
                if _ss is not None and _sn >= _n_min:
                    _n_use = int(_sn) if _tb_full else int(nc)
                    _seg = _ss[0][max(0, _sn - _n_use):_sn].to(kr.dtype)
                    _nseg_use = int(_seg.shape[0])
                    _sd = int(_seg.shape[-1])
                    Sk = _seg.reshape(1, 1, _nseg_use, _sd).expand(B, PH, _nseg_use, _sd).contiguous()
                    if not hasattr(self, '_tbf_cnt'):
                        self._tbf_cnt = 0
                    self._tbf_cnt += 1
                    if self._tbf_cnt % 200 == 0:
                        if os.environ.get('TABBY_LIB_MYPROBE', '1') == '1':
                            print('[TBF-PROBE] 第%d次调用：树底=%d 段（segsig_n=%d）' % (self._tbf_cnt, _nseg_use, _sn), flush=True)
                    if not globals().get('_TB_SAID'):
                        globals()['_TB_SAID'] = True
                        print('[TREEBASE-FULL] 树的底 = 全环段摘要：%d 段 × %d 维（原 %d 段）' % (_nseg_use, _sd, int(nc)), flush=True)
                else:
                    Sk = kr.sum(dim=3)
            except Exception as _tbe:
                if not globals().get('_TB_ERR'):
                    globals()['_TB_ERR'] = True
                    print('[TREEBASE] err %r ⇒ 回退窗口' % (_tbe,), flush=True)
                Sk = kr.sum(dim=3)
        else:
            Sk = kr.sum(dim=3)
        qn = max(1, min(self.lib_kseg, nc - 1))
        _TREE = self.lib_p2 == 'tree'
        if _TREE:
            _P = max(2, int(self.lib_hcm_m))
            _sg_key = (int(nc), int(ch), int(B), int(PH))
            if getattr(self, '_seg_i_key', None) == _sg_key and getattr(self, '_seg_i_val', None) is not None:
                _seg_i = self._seg_i_val
            else:
                _seg_i = ar_nc.reshape(1, nc, 1).expand(B, nc, ch).reshape(B, 1, nc, ch).expand(B, PH, nc, ch)
                self._seg_i_key = _sg_key
                self._seg_i_val = _seg_i
            if os.environ.get('TABBY_LIB_TIMING') == '1':
                torch.cuda.synchronize() if os.environ.get('TABBY_NOSYNC', '1') != '1' else None
                _t1 = time.time()
            if os.environ.get('TABBY_PROFB') == '1':
                try:
                    _pb = globals().setdefault('_PB', {'t': None, 'acc': {}})
                    _pbn = time.perf_counter()
                    if _pb['t'] is not None:
                        _pk = globals().get('_PB_LAST', 'start')
                        _pb['acc'][_pk] = _pb['acc'].get(_pk, 0.0) + (_pbn - _pb['t']) * 1000.0
                    _pb['t'] = _pbn
                    globals()['_PB_LAST'] = 'pyr'
                except Exception:
                    pass
            _lv = self.pyramid_build(Sk, _P)
            _segbegin('build')
            if os.environ.get('TABBY_LIB_TIMING') == '1':
                torch.cuda.synchronize() if os.environ.get('TABBY_NOSYNC', '1') != '1' else None
                _t0 = time.time()
            _last_pd = None
            _t1r_mode = os.environ.get('TABBY_T1REAL', '1')
            _t1r_need = _t1r_mode == '1'
            if _t1r_mode == '2':
                try:
                    _tg7 = globals().get('_LASTTRIG')
                    _t1r_need = bool(_tg7) if _tg7 is not None else True
                except Exception:
                    _t1r_need = True
            if _t1r_need and (not (os.environ.get('TABBY_NOT1R', '1') == '1' and os.environ.get('TABBY_NOHASTOK', '1') == '1')):
                try:
                    _g1r = globals().get('_T6_INV')
                    _tb1r = _g1r.get('tbl') if _g1r else None
                    if _tb1r is not None:
                        _q1r = ip.reshape(B, nc, ch)
                        _out1r = torch.full((B, nc, ch, nc), -1.0, device=dev)
                        _allr = _tb1r[_q1r.clamp(0, int(_tb1r.shape[0]) - 1)]
                        for _j1r in range(nc):
                            _lo1r = int(getattr(self, 'p3r_i0', 0)) * ch + _j1r * ch
                            _hi1r = _lo1r + ch
                            _c1r = _allr
                            _ok1r = (_c1r >= _lo1r) & (_c1r < _hi1r)
                            _mx1r = torch.where(_ok1r, _c1r, torch.full_like(_c1r, -1)).max(dim=-1).values
                            _out1r[:, :, :, _j1r] = _mx1r.to(torch.float32)
                        _last_pd = _out1r
                        if not globals().get('_T1R_SAID'):
                            globals()['_T1R_SAID'] = True
                            print('[T1R] has_tok 已改为倒排表派生（覆盖环，不是窗口）', flush=True)
                except Exception as _e1r:
                    if not globals().get('_T1R_ERR'):
                        globals()['_T1R_ERR'] = True
                        print('[T1R] err %r ⇒ 回退旧版' % (_e1r,), flush=True)
                    _last_pd = None
            if os.environ.get('TABBY_NOHASTOK', '1') == '1':
                _last_pd = None
                try:
                    _last_hash = self._last_build(ip, B, nc, ch, dev)
                    if _last_hash is not None:
                        globals()['_LASTHASH'] = _last_hash
                        if not globals().get('_LHK_SAID'):
                            globals()['_LHK_SAID'] = True
                            print('[LIBFIX#4] 粥内哈希表已建 shape=%s' % (tuple(_last_hash.shape),), flush=True)
                except Exception:
                    globals()['_LASTHASH'] = None
            elif _last_pd is None:
                _last_pd = self._last_build(ip, B, nc, ch, dev)
            if os.environ.get('TABBY_LH_DBG') == '1' and _last_pd is not None and (Tp >= 1000) and (not getattr(self, '_lhdone', False)):
                self._lhdone = True
                try:
                    _lhd = _last_pd
                    _fill = float((_lhd >= 0).float().mean())
                    _jj = _arange_c(nc, device=dev).reshape(1, 1, 1, nc)
                    _ii = _arange_c(nc, device=dev).reshape(1, nc, 1, 1)
                    _ret = _jj < _ii
                    _fillr = float(((_lhd >= 0) & _ret).float().sum() / _ret.float().sum().clamp(min=1))
                    print('[LH] 哈希表填充率=%.4f ｜ 已退役段内填充率=%.4f ｜ shape=%s' % (_fill, _fillr, tuple(_lhd.shape)), flush=True)
                except Exception as _lhe:
                    print('[LH] err %r' % (_lhe,), flush=True)
            if os.environ.get('TABBY_LIB_TIMING') == '1':
                torch.cuda.synchronize() if os.environ.get('TABBY_NOSYNC', '1') != '1' else None
                self._tb_ms = getattr(self, '_tb_ms', 0.0) + (time.time() - _t0)
                self._tb_n = getattr(self, '_tb_n', 0) + 1
            _has_tok = _last_pd >= 0 if _last_pd is not None else None
            _bloom = None
            _q_tok = None
            if os.environ.get('TABBY_QTOKFIX', '1') == '1':
                try:
                    _q_tok = ip.reshape(B, 1, nc, ch).expand(B, PH, nc, ch)
                except Exception:
                    _q_tok = None
            if os.environ.get('TABBY_PROFB') == '1':
                try:
                    _pb = globals().setdefault('_PB', {'t': None, 'acc': {}})
                    _pbn = time.perf_counter()
                    if _pb['t'] is not None:
                        _pk = globals().get('_PB_LAST', 'start')
                        _pb['acc'][_pk] = _pb['acc'].get(_pk, 0.0) + (_pbn - _pb['t']) * 1000.0
                    _pb['t'] = _pbn
                    globals()['_PB_LAST'] = 'mid'
                except Exception:
                    pass
            _db_on = os.environ.get('TABBY_LIB_DBLOOM', '0') == '1'
            if _db_on:
                try:
                    _bl9n = int(globals().get('_BL9_N', 0)) + 1
                    globals()['_BL9_N'] = _bl9n
                    _bl9_every = int(os.environ.get('TABBY_BL9_EVERY', '0'))
                    if _bl9_every > 0 and _bl9n % _bl9_every == 0:
                        try:
                            _k9 = sorted([k for k in _LIDX.keys()])[:20]
                            print('[BL9] _LIDX keys=%s ｜ bloom=%s ｜ DBLOOM=%s' % (_k9, type(_LIDX.get('bloom')).__name__, os.environ.get('TABBY_LIB_DBLOOM', '0')), flush=True)
                        except Exception as _e9:
                            print('[BL9] err %r' % (_e9,), flush=True)
                    _b0 = _LIDX.get('bloom') if os.environ.get('TABBY_LIB_DBLOOM', '0') == '1' else None
                    _bt = ip.reshape(B, nc, ch).reshape(B * nc, ch)
                    if _b0 is None and os.environ.get('TABBY_LIB_DBLOOM', '0') == '1':
                        if os.environ.get('TABBY_NOREBLOOM', '1') == '1':
                            _b0 = _LIDX.get('bloom')
                        else:
                            _b0 = self.dbloom_build(_bt, _P, dev=dev)
                    if _b0 is not None:
                        _bloom = []
                        for _bx in _b0:
                            _nl = int(_bx.shape[0])
                            _nb = int(_bx.shape[1])
                            if os.environ.get('TABBY_NOEXPAND', '1') == '1':
                                _bloom.append(_bx)
                            else:
                                _bloom.append(_bx.reshape(B, 1, _nl, _nb).expand(B, PH, _nl, _nb).reshape(B * PH * _nl, _nb))
                        _q_tok = ip.reshape(B, 1, nc, ch).expand(B, PH, nc, ch)
                except Exception:
                    _bloom = None
                    _q_tok = None
            _sem = None
            if os.environ.get('TABBY_SEMTABFIX', '1') != '1' and os.environ.get('TABBY_LIB_SEMTAB', '0') == '1':
                try:
                    _qseg = qbar.mean(dim=3).reshape(-1, int(qbar.shape[-1]))
                    _qc = self._semtab_lookup(_qseg, dev)
                    if _qc is not None:
                        _ncl = []
                        for _lay in _lv:
                            _lc = _lay.reshape(-1, int(_lay.shape[-1]))
                            _ncl.append(self._semtab_lookup(_lc, dev, assign=False))
                        if all((_x is not None for _x in _ncl)):
                            _sem = (_qc, _ncl)
                            if os.environ.get('TABBY_LIB_SEMTAB_DBG', '0') == '1' and (not getattr(self, '_sem_said', False)):
                                self._sem_said = True
                                _g2 = getattr(self, '_SEMTAB', None)
                                print('[SEMTAB] 就绪 ｜ q簇数=%d ｜ K=%s ｜ 层=%d ｜ cap=%s' % (int(torch.unique(_qc).numel()), int(_g2['K']) if _g2 else -1, len(_ncl), int(_g2['cap']) if _g2 else -1), flush=True)
                except Exception as _se2:
                    if os.environ.get('TABBY_LIB_SEMTAB_DBG', '0') == '1' and (not getattr(self, '_sem_said', False)):
                        self._sem_said = True
                        print('[SEMTAB] 准备失败 %r' % (_se2,), flush=True)
            if os.environ.get('TABBY_PROFB') == '1':
                try:
                    _pb = globals().setdefault('_PB', {'t': None, 'acc': {}})
                    _pbn = time.perf_counter()
                    if _pb['t'] is not None:
                        _pk = globals().get('_PB_LAST', 'start')
                        _pb['acc'][_pk] = _pb['acc'].get(_pk, 0.0) + (_pbn - _pb['t']) * 1000.0
                    _pb['t'] = _pbn
                    globals()['_PB_LAST'] = 'tree'
                except Exception:
                    pass
            _tp0 = time.perf_counter() if os.environ.get('TABBY_PROFB') == '1' else None
            (_sel_leaf, _leaf_sc, _tree_top) = self.tree_descend(qbar, _lv, _P, nc, ch, _seg_i, has_tok=None if os.environ.get('TABBY_NOHASTOK', '1') == '1' else _has_tok, last5=None if os.environ.get('TABBY_NOHASTOK', '1') == '1' else _last_pd, qn=qn, q_tok=_q_tok, bloom=_bloom, vbm=_LIDX.get('vbm'))
            try:
                self._sel_leaf_last = _sel_leaf
            except Exception:
                self._sel_leaf_last = None
            if _tp0 is not None:
                try:
                    _tpb = globals().setdefault('_TPB', {'ms': 0.0, 'n': 0})
                    _tpb['ms'] += (time.perf_counter() - _tp0) * 1000.0
                    _tpb['n'] += 1
                    if int(_tpb['n']) % 50 == 0:
                        print('[TPB] tree_descend 真实耗时 = %.2f ms/次 (n=%d)' % (_tpb['ms'] / max(int(_tpb['n']), 1), int(_tpb['n'])), flush=True)
                except Exception:
                    pass
            if os.environ.get('TABBY_LIB_TIMING') == '1':
                torch.cuda.synchronize() if os.environ.get('TABBY_NOSYNC', '1') != '1' else None
                self._tree_ms = getattr(self, '_tree_ms', 0.0) + (time.time() - _t1)
                if self._tb_n in (1, 2):
                    print('[LIB-TIMING] layer#%d last_build=%.2f ms tree=%.2f ms (累计 n=%d)' % (self._tb_n, self._tb_ms * 1000.0, getattr(self, '_tree_ms', 0) * 1000.0, self._tb_n), flush=True)
            _sel_cand = _tree_top
            _last = globals().get('_LASTHASH')
            if _last is None:
                _last = _last_pd
            self._tree_nlevels = len(_lv)
            self._tree_ncmp = _P * (len(_lv) - 1)
            s_seg = None
            kmode = 'tree(L=%d,P=%d,cmp=%d)' % (len(_lv), _P, self._tree_ncmp)
        elif os.environ.get('TABBY_DELSEG', '1') == '1':
            (s_seg, kmode) = (None, 'deleted')
        else:
            (s_seg, kmode) = self._seg_scores(qbar, Sk)
        if not _TREE and s_seg is None:
            rank = (ar_nc.reshape(nc, 1) - ar_nc.reshape(1, nc)).to(qr.dtype)
            if os.environ.get('TABBY_OPTSEG', '1') == '1':
                s_seg = (-rank).reshape(1, 1, nc, 1, nc).expand(B, PH, nc, ch, nc)
            else:
                s_seg = (-rank).reshape(1, 1, nc, 1, nc).expand(B, PH, nc, ch, nc).contiguous()
            kmode = 'recent'
        _near_map = None
        if _TREE:
            s_seg_m = None
            if os.environ.get('TABBY_PROFB') == '1':
                try:
                    _pbn = time.perf_counter()
                    _pb = globals().get('_PB')
                    if _pb is not None and _pb.get('t') is not None:
                        _pk = globals().get('_PB_LAST', '?')
                        _pb['acc'][_pk] = _pb['acc'].get(_pk, 0.0) + (_pbn - _pb['t']) * 1000.0
                    globals().setdefault('_PB', {'t': None, 'acc': {}})['t'] = _pbn
                    globals()['_PB_LAST'] = 'selseg'
                except Exception:
                    pass
            sel_seg = _sel_leaf.unsqueeze(-1).expand(B, PH, nc, ch, qn)
            sel_val = _leaf_sc.unsqueeze(-1).expand(B, PH, nc, ch, qn)
            sel_ok = torch.isfinite(sel_val)
            sel_any_ok = sel_ok.any(dim=-1)
            pass
            pass
            _stf = 0.0
            pass
            pass
            gap_z = torch.zeros(B, nc, ch, device=dev, dtype=qr.dtype)
            pass
            _KQ = 0.0
        else:
            _near_map = None
            if not globals().get('_IDGP_SAID'):
                globals()['_IDGP_SAID'] = True
                print('[IDGPROBE] idgseg=%.2f token_ids=%s nc=%d ⇒ 分支%s' % (self.lib_idgseg, 'None' if token_ids is None else 'ok', nc, 'ON' if self.lib_idgseg != 0.0 and token_ids is not None and (nc >= 2) else 'OFF'), flush=True)
            if self.lib_idgseg != 0.0 and token_ids is not None and (nc >= 2):
                _ip2 = ip.reshape(B, nc, ch)
                if os.environ.get('TABBY_SEGOPT2', '1') == '1':
                    _v5s = valid5.reshape(1, 1, nc, 1, nc)
                    _ssm = (-rank).reshape(1, 1, nc, 1, nc)
            if os.environ.get('TABBY_PROFB') == '1':
                try:
                    _pbn = time.perf_counter()
                    _pb = globals().get('_PB')
                    if _pb is not None and _pb.get('t') is not None:
                        _pk = globals().get('_PB_LAST', '?')
                        _pb['acc'][_pk] = _pb['acc'].get(_pk, 0.0) + (_pbn - _pb['t']) * 1000.0
                    globals().setdefault('_PB', {'t': None, 'acc': {}})['t'] = _pbn
                    globals()['_PB_LAST'] = 'ksd'
                except Exception:
                    pass
                    _ksd = _v5s.sum(dim=-1, keepdim=True).clamp(min=1)
                    _msd = (_ssm * _v5s).sum(dim=-1, keepdim=True) / _ksd
                    _ssd = (((_ssm - _msd) ** 2 * _v5s).sum(dim=-1, keepdim=True) / _ksd).clamp(min=EPS).sqrt()
                else:
                    _vsd = valid5.expand_as(s_seg)
                    _ksd = _vsd.sum(dim=-1, keepdim=True).clamp(min=1)
                    _msd = (s_seg * _vsd).sum(dim=-1, keepdim=True) / _ksd
                    _ssd = (((s_seg - _msd) ** 2 * _vsd).sum(dim=-1, keepdim=True) / _ksd).clamp(min=EPS).sqrt()
                if self.lib_idgseg_mode == 'near' or self.lib_idgnear != 0.0:
                    _ak = (int(nc), int(ch))
                    if getattr(self, '_ABSKEY', None) != _ak:
                        self._ABSI = _arange_c(nc, device=dev).reshape(nc, 1) * ch + _arange_c(ch, device=dev).reshape(1, ch)
                        self._ABSF = self._ABSI.to(torch.float32)
                        self._ABSKEY = _ak
                    _qqa = self._ABSF
                    if self.lib_intra:
                        _last = torch.full((B, nc, ch, nc), -1.0, device=dev)
                        for _j in range(nc):
                            _pj = (_j * ch + _arange_c(ch, device=dev)).to(torch.float32)
                            _okp = _pj.reshape(1, 1, 1, ch) < _qqa.reshape(1, nc, ch, 1)
                            _hitj = (_ip2[:, _j].reshape(B, 1, 1, ch) == _ip2.unsqueeze(-1)) & _okp
                            _last[:, :, :, _j] = (_hitj.to(torch.float32) * (_pj.reshape(1, 1, 1, ch) + 1.0)).max(dim=-1).values - 1.0
                    else:
                        _pabs = self._ABSF
                        _val = _pabs.reshape(1, nc, ch).expand(B, nc, ch).reshape(-1)
                        _row = (_arange_c(B, device=dev).reshape(B, 1, 1) * nc + _arange_c(nc, device=dev).reshape(1, nc, 1)).expand(B, nc, ch).reshape(-1)
                        _M = 70000
                        _key = _row * _M + _ip2.reshape(-1).clamp(min=0)
                        _ord = torch.argsort(_key, stable=True)
                        (_sk, _sv) = (_key[_ord], _val[_ord])
                        _islast = torch.ones_like(_sk, dtype=torch.bool)
                        if _sk.numel() > 1:
                            _same = torch.zeros_like(_sk, dtype=torch.bool)
                            _same[1:] = _sk[1:] == _sk[:-1]
                            _islast[:-1] = ~_same[1:]
                        _lastpos_s = torch.full_like(_sv, -1.0)
                        _lastpos_s[_islast] = _sv[_islast]
                        _rows = (_arange_c(B, device=dev).reshape(B, 1, 1, 1) * nc + _arange_c(nc, device=dev).reshape(1, 1, 1, nc)).expand(B, nc, ch, nc)
                        _cols = _ip2.unsqueeze(-1).expand(B, nc, ch, nc).clamp(min=0)
                        _qkey = (_rows * _M + _cols).reshape(-1)
                        _idx = torch.searchsorted(_sk, _qkey, right=True) - 1
                        _okq = _idx >= 0
                        _idx = _idx.clamp(0, max(_sk.numel() - 1, 0))
                        _hitq = _okq & (_sk[_idx] == _qkey)
                        _last = torch.where(_hitq, _lastpos_s[_idx], torch.full_like(_qkey, -1.0)).reshape(B, nc, ch, nc)
                    _d = _qqa.reshape(1, nc, ch, 1) - _last
                    _d = torch.where(_last >= 0, _d, torch.full_like(_d, float('inf')))
                    _vv3 = valid5.reshape(1, nc, 1, nc).expand(B, nc, ch, nc)
                    _d = torch.where(_vv3, _d, torch.full_like(_d, float('inf')))
                    _dmin = _d.min(dim=-1, keepdim=True).values
                    _bon = ((_d <= _dmin + 0.5) & torch.isfinite(_dmin)).to(s_seg.dtype)
                    _near_map = _bon.detach()
                    if self.lib_idgnear != 0.0:
                        _soft = torch.where(torch.isfinite(_d), torch.exp(-_d / max(self.lib_near_tau, EPS)), torch.zeros_like(_d))
                        s_seg = s_seg + self.lib_idgnear * _ssd * _soft.unsqueeze(1)
                        pass
                    else:
                        pass
                    pass
                    pass
                else:
                    if os.environ.get('TABBY_CUT8', '1') == '1':
                        _bon = (_ip2.reshape(B, nc, ch, 1, 1) == _ip2.reshape(B, 1, 1, nc, ch)).any(-1).to(s_seg.dtype)
                    else:
                        _eqs = torch.zeros(B, nc, ch, nc, dtype=s_seg.dtype, device=dev)
                        for _j in range(nc):
                            _eqs[:, :, :, _j] = (_ip2.unsqueeze(-1) == _ip2[:, _j].reshape(B, 1, 1, ch)).any(-1).to(s_seg.dtype)
                        _bon = _eqs
                    pass
                s_seg = s_seg + self.lib_idgseg * _ssd * _bon.unsqueeze(1)
            else:
                pass
            if not _TREE and self.lib_hcm and (nc >= 2) and (self.lib_hcm_levels >= 1):
                _sl = xp.reshape(B, nc, ch, D).mean(dim=2)
                (_hcm_levels, _hcm_slabs) = ([], [])
                _cur = _sl
                _nlv = self.tree_levels(nc, max(2, int(self.lib_hcm_m)))
                for _l in range(1, max(1, _nlv - 1) + 1):
                    _Mf = max(2, int(self.lib_hcm_m))
                    _cov = _Mf ** _l
                    _np = int(_cur.shape[1])
                    _n = _np // _Mf
                    if _n < 1:
                        break
                    _cur = _cur[:, :_n * _Mf].reshape(B, _n, _Mf, D).mean(dim=2)
                    _hcm_levels.append(_l)
                    _hcm_slabs.append(_n)
                    _ctx = torch.einsum('bid,bsd->bis', _sl, _cur) / max(D ** 0.5, EPS)
                    _seg2slab = (ar_nc // _cov).clamp(0, _n - 1)
                    _seg_ctx = _ctx.gather(2, _seg2slab.reshape(1, nc, 1).expand(B, nc, 1)).squeeze(-1)
                    _avail = (_seg2slab.reshape(1, nc) * _cov + _cov <= ar_nc.reshape(nc, 1)).reshape(1, 1, nc, 1, nc).expand(B, PH, nc, ch, nc)
                    _inj = (_seg_ctx.reshape(B, 1, nc, 1, 1) * self.lib_hcm_g[_l - 1]).to(s_seg.dtype)
                    s_seg = s_seg + torch.where(_avail, _inj.expand(B, PH, nc, ch, nc), torch.zeros_like(_inj).expand(B, PH, nc, ch, nc))
                pass
            else:
                pass
            s_seg_m = s_seg.masked_fill(~valid5, -1000000000.0)
            (sel_val, sel_seg) = torch.topk(s_seg_m, qn, dim=-1)
            sel_seg = sel_seg.clamp(min=0, max=nc - 1)
        sel_ok = sel_val > -100000000.0
        sel_any_ok = sel_ok.any(dim=-1)
        pass
        _stf = 0.0
        pass
        pass
        pass
        if not _TREE:
            with torch.no_grad():
                _vv = valid5.expand_as(s_seg)
                _k = _vv.sum(dim=-1, keepdim=True).clamp(min=1)
                _mu = (s_seg * _vv).sum(dim=-1, keepdim=True) / _k
                _va = ((s_seg - _mu) ** 2 * _vv).sum(dim=-1, keepdim=True) / _k
                _sd = _va.clamp(min=EPS * EPS).sqrt()
                _z = ((s_seg - _mu) / _sd).masked_fill(~_vv, float('-inf'))
                _t2 = _z.topk(2, dim=-1).values
                _gp = _t2[..., 0] - _t2[..., 1]
                _gp = torch.where(torch.isfinite(_gp), _gp, torch.full_like(_gp, 1000000000.0))
                gap_z = _gp.mean(dim=1)
            pass
        prev_pos = None
        if self.lib_p6 and token_ids is not None:
            W = LIB_WIN if LIB_WIN > 0 else int(self.base.ring) * ch
            _prev_all = None
            if os.environ.get('TABBY_SIX4', '1') == '1':
                try:
                    from tabby8_pool_mx import _SIX4_NOTE as _SN4
                    if _SN4[0] is not None:
                        _pa4 = _SN4[0].reshape(1, -1)
                        if int(_pa4.shape[1]) >= int(Tp):
                            _prev_all = _pa4[:, :Tp]
                except Exception:
                    _prev_all = None
            if _prev_all is not None:
                _q4 = _arange_c(Tp, device=_prev_all.device).reshape(1, Tp)
                trig = (_prev_all >= 0) & (_q4 - _prev_all > int(W))
                if not globals().get('_SIX4C_SAID'):
                    globals()['_SIX4C_SAID'] = True
                    print('[SIX4] consumed POOL-side notebook (model-attention), trig on', flush=True)
            else:
                (_prev_all, trig) = self._prev_and_trig(token_ids[:, :Tp], W)
            prev_pos = _prev_all
            if os.environ.get('TABBY_LIB_CAUSAL_PROBE', '1') != '0':
                try:
                    _qa_cv = (_arange_c(Tp, device=prev_pos.device).reshape(1, Tp) + int(_p3r_win0)).expand_as(prev_pos)
                    _bad_cv = (prev_pos >= 0) & (prev_pos >= _qa_cv)
                    print('[CAUSAL-VIOL] n=%d worst_prev=%d worst_q=%d' % (int(_bad_cv.sum()), int(prev_pos[_bad_cv].max()) if bool(_bad_cv.any()) else -1, int(_qa_cv.max())), flush=True)
                except Exception as _cve:
                    print('[CAUSAL-VIOL] err(%r)' % (_cve,), flush=True)
            _skip_prev = str(self.lib_ptr_choose) == 'porridge' and os.environ.get('TABBY_SKIP_PREVSESS', '0') != '0'
            if _p3r_on and self.p3r_slots > 0 and (not _skip_prev):
                try:
                    import local_softmax as _LSV10
                    _rk9 = getattr(self, '_ring_win_k', None)
                    if _rk9 is None:
                        _rk9 = getattr(self, 'ring_k', None)
                    if _rk9 is not None and int(_rk9.shape[-2]) >= 511:
                        _LSV10._RING_WIN_G[0] = _rk9[..., -511:, :]
                except Exception:
                    pass
                (prev_pos, trig) = self._p3r_prev_session(token_ids[:, :Tp], _p3r_win0, Tp, prev_pos, W, dev)
                pass
                pass
                if os.environ.get('TABBY_LIB_CAUSAL_PROBE', '1') != '0':
                    try:
                        _qa = (_arange_c(Tp, device=dev).reshape(1, Tp) + int(_p3r_win0)).expand_as(prev_pos)
                        _bad = (prev_pos >= 0) & (prev_pos >= _qa)
                        pass
                    except Exception as _ce:
                        pass
            else:
                pass
            pass
        else:
            trig = torch.ones(B, Tp, dtype=torch.bool, device=dev)
            pass
        _need = str(self.lib_need)
        _ew = _need in ('ent', 'both')
        _gw = _need in ('gap', 'both')
        if _gw:
            _gzm = torch.zeros(B, Tp, device=dev, dtype=gap_z.dtype)
            _gzm[:, :nc * ch] = gap_z.reshape(B, nc * ch)[:, :Tp]
            if Tp > nc * ch:
                _gzm[:, nc * ch:] = _gzm[:, nc * ch - 1:nc * ch]
            need_gap = _gzm >= self.lib_gapz_min
        else:
            need_gap = torch.ones(B, Tp, dtype=torch.bool, device=dev)
        if self.lib_ptr_exact and token_ids is not None and (prev_pos is not None):
            pass
        else:
            prev_pos = None
            pass
        _sem_n = 0
        if os.environ.get('TABBY_LIB_SEMTAB', '0') == '1':
            try:
                if prev_pos is not None:
                    _pp = prev_pos.reshape(B, nc, ch)
                else:
                    _pp = torch.zeros(B, nc, ch, device=dev, dtype=torch.long) - 1
                _nolit = (_pp < 0).all(dim=-1)
                _need = _nolit.any(dim=0)
                if bool(_need.any()):
                    _Sf = Sk.reshape(-1, Sk.shape[-1])
                    _Ke = max(2, int(os.environ.get('TABBY_LIB_SEMTAB_K', '128')))
                    os.environ['TABBY_LIB_SEMTAB_KMAX'] = str(int(_Ke))
                    _cap_lib = max(int(getattr(self, 'lib_p3r', 0) or 0), int(getattr(self, 'p3r_n', 0) or 0) * 2 + 64, 64)
                    _gE = self._semtab_ensure(int(_Sf.shape[-1]), dev, cap=_cap_lib)
                    if _gE is not None:
                        _gE['K'] = int(_Ke)
                    _stp_sem = int(os.environ.get('TABBY_LIB_KMULTI_STEP', '0') or 0)
                    if _stp_sem <= 0:
                        _stp_sem = int(_LIB_CALLS.get('n', 0)) // max(1, int(getattr(self, 'lib_layers', 12) or 12))
                    self._semtab_maint(_stp_sem, dev, sig=_Sf)
                    _clu = self._semtab_lookup(_Sf, dev)
                    if _clu is not None:
                        _clu = _clu.reshape(B, PH, nc)
                        _same = _clu.unsqueeze(-1) == _clu.unsqueeze(-2)
                        _jh = _jhi
                        while _jh.dim() < 4:
                            _jh = _jh.unsqueeze(0)
                        _add = (_same & _jh).any(dim=(0, 1)) & _need.reshape(nc, 1)
                        _sem_n = int((_add & ~valid_j).sum())
                        valid_j = valid_j | _add
                        valid5 = valid_j.reshape(1, 1, nc, 1, nc)
                    if os.environ.get('TABBY_LIB_SEMTAB_DBG', '0') == '1' and (not getattr(self, '_sem_said', False)):
                        self._sem_said = True
                        _g2 = getattr(self, '_SEMTAB', None)
                        print('[SEMTAB] 字面缺段=%d ｜ 新增候选=%d ｜ K=%s ｜ cap=%s' % (int(_need.sum()), _sem_n, int(_g2['K']) if _g2 else -1, int(_g2['cap']) if _g2 else -1), flush=True)
            except Exception as _se4:
                if os.environ.get('TABBY_LIB_SEMTAB_DBG', '0') == '1' and (not getattr(self, '_sem_said', False)):
                    self._sem_said = True
                    print('[SEMTAB] 失败 %r' % (_se4,), flush=True)
        trig = trig[:, :Tp] & need_gap
        pass
        _exit_src = prev_pos[:, :Tp] >= 0 if prev_pos is not None else trig[:, :Tp]
        if (self.lib_early or self.lib_per_layer) and (not bool(_exit_src.any())):
            _pl = getattr(LibraryPondMemory, '_pl_skip_layers', None)
            if _pl is None:
                _pl = LibraryPondMemory._pl_skip_layers = []
            _pl.append(int(getattr(self, '_lib_layer_idx', -1)))
            pass
            pass
            self.last_lib = {'ptr_abs': None, 'ptr_ids': None, 'sel_seg': None, 'sel_val': None, 'g': torch.zeros(B, T, 1), 'trigger': trig, 'info': info}
            self._mech(info)
            return y
        use_p4 = bool(self.lib_p3 and self.lib_p4)
        ent_map = torch.zeros(B, Tp, device=dev)
        if os.environ.get('TABBY_FINE') == '1' and globals().get('_F3_SAID') is None:
            pass
        if os.environ.get('TABBY_FINE') == '1':
            try:
                _bi = globals().get('_BI', {})
                _bn = int(_bi.get('n', 0))
                if _bn > 0 and _bn % 5 == 0:
                    print('[BI] n=%d sel之前=%.1fms/次' % (_bn, float(_bi.get('a', 0.0)) / _bn), flush=True)
            except Exception:
                pass
        if os.environ.get('TABBY_FINE') == '1':
            try:
                _bi = globals().get('_BI', {})
                _bn = int(_bi.get('n', 0))
                if _bn > 0 and _bn % 5 == 0:
                    print('[BI] n=%d sel之前=%.1fms/次' % (_bn, float(_bi.get('a', 0.0)) / _bn), flush=True)
            except Exception:
                pass
        if os.environ.get('TABBY_FINE') == '1':
            try:
                _bi = globals().get('_BI', {})
                _bn = int(_bi.get('n', 0))
                if _bn > 0 and _bn % 5 == 0:
                    print('[BI] n=%d sel之前=%.1fms/次' % (_bn, float(_bi.get('a', 0.0)) / _bn), flush=True)
            except Exception:
                pass
        try:
            if os.environ.get('TABBY_FINE') == '1':
                _bm2 = globals().get('_BM', {})
                _BN = int(_bm2.get('n', 0))
                if _BN > 0 and _BN % 5 == 0:
                    print('[BM] n=%d tree前=%.2fms 段打分前=%.2fms' % (_BN, float(globals().get('_FINE3_TO_TREE', 0.0)), float(_bm2.get('a', 0.0)) / max(_BN, 1)), flush=True)
        except Exception:
            pass
        _segbegin('gate')
        _PSENT = -1 if os.environ.get('TABBY_LIB_PTR_SENTINEL', '-1') != '0' else 0
        ptr_abs = torch.full((B, PH, nc, ch), _PSENT, dtype=torch.long, device=dev)
        if os.environ.get('TABBY_PTRCOV') == '1':
            _pc = getattr(self, '_pcn', 0) + 1
            self._pcn = _pc
            if _pc >= 1 and (not getattr(self, '_pcdone', False)) and (Tp >= 1000):
                self._pcdone = True
                try:
                    _f = ip.reshape(B, Tp)
                    _eq = _f.unsqueeze(1) == _f.unsqueeze(2)
                    _tri = torch.tril(_eq, diagonal=-1)
                    _should = _tri.any(-1)
                    _segof = _arange_c(Tp, device=dev) // ch
                    _qc = _segof.reshape(1, Tp, 1)
                    _pc2 = _segof.reshape(1, 1, Tp)
                    _retired = _pc2 < _qc
                    _should_r = (torch.tril(_eq, diagonal=-1) & _retired).any(-1)
                    _n_should = int(_should.sum())
                    _cov = None
                    if _last is not None:
                        _l5 = _last.reshape(B, nc, ch, nc)
                        _c_abs = self._ABSI
                        _l5_pos = _l5.permute(0, 1, 2, 3)
                        _j_abs = _arange_c(nc, device=dev).reshape(1, 1, 1, nc) * ch
                        _abs_pos = torch.where(_l5 >= 0, _j_abs + _l5 if os.environ.get('TABBY_LIB_ABSUNIT', '1') != '1' else _l5, torch.full_like(_l5, -1.0))
                        _q_abs = _c_abs.reshape(1, nc, ch, 1)
                        _valid = (_abs_pos >= 0) & (_abs_pos < _q_abs)
                        _cov = _valid.any(-1)
                        _cov = _cov.reshape(B, Tp)
                    _qpos = _arange_c(Tp, device=dev).reshape(1, Tp, 1)
                    _ppos = _arange_c(Tp, device=dev).reshape(1, 1, Tp)
                    _prev_any = torch.tril(_eq, diagonal=-1) & _ppos < _qpos
                    _lastp = torch.where(_prev_any, _ppos.expand(B, Tp, Tp), torch.full((1, 1, Tp), -1, device=dev)).amax(-1)
                    _gap = _qpos.squeeze(-1) - _lastp
                    _LIBWIN = int(os.environ.get('TABBY_LOCALWIN', '512'))
                    _has = _lastp >= 0
                    _c_in512 = _has & (_gap < _LIBWIN)
                    _c_win = _has & (_gap >= _LIBWIN)
                    _hit = _cov if _cov is not None else torch.zeros_like(_has)
                    _miss = _has & ~_hit
                    print('[PTRCOV3] 漏按 p+1 落点分类：总漏=%d ｜ ①512注意力内(不该管)=%d ｜ ②窗口内512外(该管)=%d ｜ ③栈内(该管)=%d' % (int(_miss.sum()), int((_miss & _c_in512).sum()), int((_miss & _c_win).sum()), int((_miss & _c_win).sum())), flush=True)
                    print('[PTRCOV3b] 该有(p<q有同字)=%d ｜ 其中512内=%d(%.1f%%) ｜ 512外=%d ｜ 哈希命中=%d' % (int(_has.sum()), int(_c_in512.sum()), 100.0 * float(_c_in512.sum()) / max(float(_has.sum()), 1), int(_c_win.sum()), int(_hit.sum())), flush=True)
                    _n_sr = int(_should_r.sum())
                    _covn = int(_cov.sum()) if _cov is not None else -1
                    print('[PTRCOV2] 基准B(仅已退役段)=%d ｜ 哈希实有=%d ｜ 同口径漏=%d' % (_n_sr, _covn, int((_should_r & ~_cov).sum()) if _cov is not None else -1), flush=True)
                    print('[PTRCOV] 粥内总位置=%d ｜ 该有指针=%d(%.4f) ｜ 哈希实有=%s ｜ 漏=%s' % (B * Tp, _n_should, _n_should / float(B * Tp), '%d(%.4f)' % (int(_cov.sum()), float(_cov.float().mean())) if _cov is not None else 'n/a', '%d' % int((_should & ~_cov).sum()) if _cov is not None else 'n/a'), flush=True)
                except Exception as _pce:
                    print('[PTRCOV] err %r' % (_pce,), flush=True)
        _abs_off = int(_p3r_win0) if _p3r_on else 0
        _p4_consumed = self.lib_ptr_choose != 'porridge' or bool(_ew)
        _p4_skip = os.environ.get('TABBY_LIB_P4_SKIP', '1') == '1' and (not _p4_consumed)
        if _p4_skip:
            try:
                if _last is not None:
                    if os.environ.get('TABBY_VECT2', '1') == '1':
                        _lp4 = torch.where((_last >= 0) & valid5, _last, torch.full_like(_last, -1))
                        _mx4 = _lp4.max(dim=-1).values
                        _mx = _mx4.reshape(B, 1, nc, ch).expand(B, PH, nc, ch)
                        del _lp4
                    else:
                        _l5 = _last.reshape(B, 1, nc, ch, nc).expand(B, PH, nc, ch, nc)
                        _lp = _l5 + _arange_c(nc, device=dev).reshape(1, 1, 1, 1, nc).to(_last.dtype) * ch if os.environ.get('TABBY_LIB_ABSUNIT', '1') != '1' else _l5
                        _lp = torch.where((_last.reshape(B, 1, nc, ch, nc) >= 0) & valid5.reshape(1, 1, nc, 1, nc).expand(B, PH, nc, ch, nc), _lp, torch.full_like(_lp, -1.0))
                        _mx = _lp.max(dim=-1).values
                    _okm = _mx >= 0
                    ptr_abs = torch.where(_okm, (_mx + _abs_off).to(torch.long), torch.full_like(ptr_abs, _PSENT))
                    pass
                else:
                    pass
            except Exception as _e4s:
                print('[P4SKIP] err %r' % (_e4s,), flush=True)
                pass
        if not _p4_skip:
            xr = (F.elu(xp) + 1.0).reshape(B, Tp, PH, HD).permute(0, 2, 1, 3).reshape(B, PH, nc, ch, HD)
            ql = xr @ self.lib_wq
            kl = (xr @ self.lib_wk).reshape(B, PH, nc * ch, HD)
        _off = _arange_c(ch, device=dev)
        (s_list, cand_list) = ([], [])
        ck = max(1, LIB_P4_CK)
        for c0 in range(0, nc, ck) if not _p4_skip else []:
            c1 = min(nc, c0 + ck)
            ncs = c1 - c0
            sub = slice(c0, c1)
            full = torch.einsum('bhicd,bhnd->bhicn', ql[:, :, sub], kl) / math.sqrt(HD)
            sel_sub = sel_seg[:, :, sub]
            ridx = (sel_sub.unsqueeze(-1) * ch + _off.reshape(1, 1, 1, 1, 1, ch)).reshape(B, PH, ncs, ch, qn * ch)
            s_tok = torch.gather(full, -1, ridx)
            if os.environ.get('TABBY_P4_DIAG') == '1':
                try:
                    _el = lambda t: t.numel()
                    print('[P4-SIZE] full=%s(%.1fMB) ridx=%s(%.1fMB) s_tok=%s(%.1fMB) ql=%s kl=%s' % (tuple(full.shape), _el(full) * 4 / 2 ** 20, tuple(ridx.shape), _el(ridx) * 4 / 2 ** 20, tuple(s_tok.shape), _el(s_tok) * 4 / 2 ** 20, tuple(ql.shape), tuple(kl.shape)), flush=True)
                except Exception as _e4:
                    print('[P4-SIZE] err %r' % (_e4,), flush=True)
            ok6 = sel_ok[:, :, sub].unsqueeze(-1).expand(B, PH, ncs, ch, qn, ch).reshape(B, PH, ncs, ch, qn * ch)
            s_tok = s_tok.masked_fill(~ok6, float('-inf'))
            _qpos = _arange_c(c0, c1, device=dev).reshape(1, 1, ncs, 1) * ch + _off.reshape(1, 1, 1, ch)
            if token_ids is not None and use_p4 and self.lib_id_a:
                _qid = ip.reshape(B, nc, ch)[:, sub].reshape(B, 1, ncs, ch, 1)
                if os.environ.get('TABBY_IPGUARD', '1') == '1' and torch.is_tensor(ip) and (ip.dim() >= 2) and (int(ip.shape[-1]) != int(Tp)):
                    try:
                        _ipn = int(ip.shape[-1])
                        if _ipn < int(Tp):
                            ip = F.pad(ip, (0, int(Tp) - _ipn), value=-1)
                        else:
                            ip = ip[..., :int(Tp)]
                    except Exception:
                        pass
                _cid = torch.gather(ip.reshape(B, 1, Tp).expand(B, PH, Tp), 2, ridx.reshape(B, PH, -1).clamp(0, Tp - 1)).reshape(B, PH, ncs, ch, qn * ch)
                eq = (_cid == _qid) & (ridx < _qpos.unsqueeze(-1))
                if self.lib_idg_rel:
                    _f5 = torch.isfinite(s_tok)
                    _k5 = _f5.sum(dim=-1, keepdim=True).clamp(min=2)
                    _m5 = torch.where(_f5, s_tok, torch.zeros_like(s_tok)).sum(dim=-1, keepdim=True) / _k5
                    _v5 = torch.where(_f5, (s_tok - _m5) ** 2, torch.zeros_like(s_tok)).sum(dim=-1, keepdim=True) / _k5
                    _sd5 = _v5.clamp(min=EPS).sqrt()
                    s_tok = s_tok + self.lib_idg.reshape(1, 1, 1, 1, 1) * _sd5 * eq.to(s_tok.dtype)
                else:
                    s_tok = s_tok + self.lib_idg.reshape(1, 1, 1, 1, 1) * eq.to(s_tok.dtype)
            if use_p4 and self.lib_intra:
                s_tok = s_tok.masked_fill(ridx >= _qpos.unsqueeze(-1), float('-inf'))
            if use_p4:
                _mx = s_tok.max(dim=-1, keepdim=True).values
                _mx = torch.where(torch.isfinite(_mx), _mx, torch.zeros_like(_mx))
                _e = (s_tok - _mx).exp()
                _e = _e / _e.sum(dim=-1, keepdim=True).clamp(min=EPS)
                _H = -(_e * (_e + EPS).log()).sum(dim=-1)
                _nf = torch.isfinite(s_tok).sum(dim=-1).clamp(min=2).to(s_tok.dtype)
                _H = _H / _nf.log()
                ent_map[:, c0 * ch:c1 * ch] = _H.mean(dim=1).reshape(B, ncs * ch)
            if use_p4:
                best = s_tok.argmax(dim=-1)
                seg_pick = torch.gather(sel_sub, -1, (best // ch).unsqueeze(-1)).squeeze(-1)
                _p = seg_pick * ch + best % ch
                _q = _arange_c(c0, c1, device=dev).reshape(1, 1, ncs, 1) * ch + _off.reshape(1, 1, 1, ch)
                _p = torch.minimum(_p, _q - 1).clamp(min=0)
                ptr_abs[:, :, sub] = _p + _abs_off
            if return_aux:
                s_list.append(s_tok)
                cand_list.append(ridx)
        if use_p4:
            pass
            pass
        else:
            pass
        if self.lib_p3:
            if use_p4:
                _qv = _arange_c(nc * ch, device=dev).reshape(1, 1, nc, ch).expand(B, PH, nc, ch)
                if self.lib_ptr_choose == 'porridge' and _last is not None:
                    _v5b = valid5.expand(B, PH, nc, ch, nc)
                    _validc = _v5b & (_last.unsqueeze(1) >= 0)
                    if _TREE:
                        _best = None
                        _rk(_last, '_last', 4, 'candidate-max')
                        if os.environ.get('TABBY_VECT3', '1') == '1':
                            _lp4 = _last
                            if os.environ.get('TABBY_LIB_ABSUNIT', '1') != '1':
                                _lp4 = _lp4 + _arange_c(nc, device=dev).reshape(1, 1, 1, nc).to(_last.dtype) * ch
                            if str(os.environ.get('TABBY_LIB_CANDRANGE', 'winL')) == 'beyond512':
                                _CW = float(os.environ.get('TABBY_LIB_CAUSAL_W', '512'))
                                try:
                                    _w0 = float(_p3r_win0 if _p3r_win0 is not None else 0)
                                except Exception:
                                    _w0 = 0.0
                                _qa4 = ((_arange_c(nc, device=dev).reshape(nc, 1) * ch + _arange_c(ch, device=dev).reshape(1, ch)).to(_lp4.dtype) + _w0).reshape(1, nc, ch, 1)
                                _lp4 = torch.where((_lp4 >= 0) & (_qa4 - _lp4 > _CW), _lp4, torch.full_like(_lp4, -1.0))
                            _lp4 = torch.where((_last >= 0) & valid5, _lp4, torch.full_like(_lp4, -1.0))
                            _lpos = _lp4.reshape(B, 1, nc, ch, nc).expand(B, PH, nc, ch, nc)
                            del _lp4
                        else:
                            _last5 = _last.reshape(B, 1, nc, ch, nc)
                            _lpos = _last5 + _arange_c(nc, device=dev).reshape(1, 1, 1, 1, nc).to(_last.dtype) * ch if os.environ.get('TABBY_LIB_ABSUNIT', '1') != '1' else _last5
                            _lpos = _lpos.expand(B, PH, nc, ch, nc)
                            if str(os.environ.get('TABBY_LIB_CANDRANGE', 'winL')) == 'beyond512':
                                _CW = float(os.environ.get('TABBY_LIB_CAUSAL_W', '512'))
                                try:
                                    _w0 = float(_p3r_win0 if _p3r_win0 is not None else 0)
                                except Exception:
                                    _w0 = 0.0
                                _qabs = ((_arange_c(nc, device=dev).reshape(nc, 1) * ch + _arange_c(ch, device=dev).reshape(1, ch)).to(_lpos.dtype) + _w0).reshape(1, 1, nc, ch, 1)
                                _lpos = torch.where((_lpos >= 0) & (_qabs - _lpos > _CW), _lpos, torch.full_like(_lpos, -1.0))
                            _lpos = torch.where((_last.reshape(B, 1, nc, ch, nc) >= 0) & valid5.reshape(1, 1, nc, 1, nc).expand(B, PH, nc, ch, nc), _lpos, torch.full_like(_lpos, -1.0))
                        _lpos = torch.where((_last.reshape(B, 1, nc, ch, nc) >= 0) & valid5.reshape(1, 1, nc, 1, nc).expand(B, PH, nc, ch, nc), _lpos, torch.full_like(_lpos, -1.0))
                        _ksel = str(os.environ.get('TABBY_LIB_IDX_SEL', 'pos'))
                        if str(os.environ.get('TABBY_LIB_KSCORE', '0')).strip().lower() in ('1', 'on', 'true', 'yes'):
                            _ksel = 'kscore'
                        pass
                        if _ksel == 'kscore':
                            try:
                                _Kk = int(os.environ.get('TABBY_LIB_IDX_KSEL_K', '5'))
                                _shp = _lpos.shape
                                _pf = _lpos.reshape(-1).clamp(min=0).to(torch.long)
                                _Tp = int(Tp)
                                _bidx = _arange_c(B, device=dev).reshape(B, 1, 1, 1, 1).expand(*_shp).reshape(-1)
                                _ipf = ip.reshape(-1)
                                _qpos = _arange_c(int(_shp[2]) * int(_shp[3]), device=dev).reshape(1, 1, int(_shp[2]), int(_shp[3]), 1).expand(*_shp).reshape(-1)
                                _sc2 = torch.zeros_like(_lpos, dtype=torch.float32)
                                for _d in range(_Kk):
                                    _vp = _ipf[(_bidx * _Tp + (_pf - _d).clamp(min=0)).clamp(min=0, max=_ipf.numel() - 1)].reshape(_shp)
                                    _vq = _ipf[(_bidx * _Tp + (_qpos - _d).clamp(min=0)).clamp(min=0, max=_ipf.numel() - 1)].reshape(_shp)
                                    _vd = ((_pf - _d >= 0) & (_qpos - _d >= 0)).reshape(_shp)
                                    _sc2 = _sc2 + (_vp == _vq).to(_sc2.dtype) * _vd.to(_sc2.dtype)
                                _sc2 = torch.where(_lpos >= 0, _sc2, torch.full_like(_sc2, -1.0))
                                _jstar = _sc2.argmax(dim=-1)
                                info_ksel = 'kscore(k=%d)' % _Kk
                            except Exception as _ke:
                                _jstar = _lpos.argmax(dim=-1)
                                info_ksel = 'kscore-err(%r)⇒pos' % (_ke,)
                        else:
                            _jstar = _lpos.argmax(dim=-1)
                            info_ksel = 'pos'
                        _P3R_G['idx_sel'] = info_ksel
                        _hasok = torch.gather(_lpos, -1, _jstar.unsqueeze(-1)).squeeze(-1) >= 0
                        _jstar = torch.where(_hasok & _validc.gather(-1, _jstar.unsqueeze(-1).expand(B, PH, nc, ch, 1)).squeeze(-1), _jstar, torch.zeros_like(_jstar))
                    else:
                        _sm = s_seg.masked_fill(~_validc, float('-inf'))
                        _best = _sm.max(dim=-1)
                        _jstar = _sm.argmax(dim=-1)
                    _pstar = torch.gather(_last.unsqueeze(1).expand(B, PH, nc, ch, nc), -1, _jstar.unsqueeze(-1)).squeeze(-1)
                    _qv = _abs_off + _arange_c(nc * ch, device=dev).reshape(1, 1, nc, ch).expand(B, PH, nc, ch)
                    _c_a = _pstar >= 0
                    _c_b = _pstar + _abs_off < _qv
                    _c_c = torch.isfinite(_best.values) if _best is not None else torch.ones_like(_pstar, dtype=torch.bool)
                    _okc = _c_c & _c_a & _c_b
                    if os.environ.get('TABBY_OKC_DBG') == '1':
                        _n = float(_c_a.numel())
                        print('[OKC] 总=%d ｜ ①_last>=0 通过=%.4f ｜ ②位置合法 通过=%.4f ｜ ③打分有限 通过=%.4f ｜ 三者交集=%.4f' % (int(_n), float(_c_a.float().mean()), float(_c_b.float().mean()), float(_c_c.float().mean()), float(_okc.float().mean())), flush=True)
                        pass
                        pass
                        pass
                    ptr_abs = torch.where(_okc, (_pstar + _abs_off).to(ptr_abs.dtype), ptr_abs)
                    _km_lbl = str(locals().get('kmode', '?'))
                    if _km_lbl.startswith('tree'):
                        pass
                    else:
                        pass
                    pass
                else:
                    pass
                if LIB_IDX_SCOPE == 'library' and ip is not None and (self.p3r_n > 1):
                    try:
                        if _IDX_NG[0]:
                            with torch.no_grad():
                                (_lr, _lsc) = self._libidx_query(qbar, ch, D, PH, HD, dev, qn=1)
                        else:
                            (_lr, _lsc) = self._libidx_query(qbar, ch, D, PH, HD, dev, qn=1)
                        if _lr is not None:
                            _lid = self.p3r_ids[_lr.reshape(-1).to(torch.long)].to(torch.long).reshape(B, nc, ch, ch)
                            _row_abs = (int(self.p3r_i0) + _lr) * ch
                            _qid = ip.reshape(B, nc, ch)[..., None]
                            _hitm = _lid == _qid
                            _posv = _row_abs[..., None] + _arange_c(ch, device=dev)
                            _qabs4 = (_abs_off + _arange_c(nc * ch, device=dev)).reshape(1, nc, ch, 1)
                            _hitm = _hitm & (_posv < _qabs4)
                            _pmax = torch.where(_hitm, _posv, torch.full_like(_posv, -1)).amax(dim=-1)
                            _okl = (_pmax >= 0).unsqueeze(1)
                            _free = ptr_abs < 0
                            ptr_abs = torch.where(_free & _okl, _pmax.unsqueeze(1).to(ptr_abs.dtype), ptr_abs)
                            pass
                            _fin = torch.isfinite(_lsc)
                            pass
                        pass
                    except Exception as _iq:
                        pass
                if os.environ.get('TABBY_LIB_PTRDIAG') == '1':
                    try:
                        _d = getattr(self, '_pd2', 0) + 1
                        self._pd2 = _d
                        if _d % 15 == 1:
                            _okc_n = -1
                            try:
                                _okc_n = int(_okc.sum())
                            except Exception:
                                _okc_n = -1
                            print('[PTRSRC] fwd#%d choose=%s last_none=%s sel_cand_none=%s okc=%d TREE=%s nc=%d ch=%d' % (_d, self.lib_ptr_choose, _last is None, _sel_cand is None, _okc_n, str(self.lib_p2 == 'tree'), nc, ch), flush=True)
                    except Exception as _e2:
                        print('[PTRSRC] err %r' % (_e2,), flush=True)
                if self.lib_ptr_choose != 'porridge' and prev_pos is not None:
                    _pv = prev_pos[:, :nc * ch].reshape(B, 1, nc, ch).expand(B, PH, nc, ch)
                    _qv = _arange_c(nc * ch, device=dev).reshape(1, nc, ch).expand(B, nc, ch).reshape(B, 1, nc, ch).expand(B, PH, nc, ch)
                    if _p3r_on and self.p3r_slots > 0:
                        _qc = (_p3r_win0 + _arange_c(nc * ch, device=dev)).reshape(1, nc, ch).expand(B, nc, ch).reshape(B, 1, nc, ch).expand(B, PH, nc, ch)
                        _qv = _qc
                        pass
                    _ok = (_pv >= 0) & (_pv < _qv)
                    ptr_abs = torch.where(_ok, _pv.to(ptr_abs.dtype), ptr_abs)
                    if os.environ.get('TABBY_PTRGFIX', '1') == '1':
                        try:
                            globals()['_PTR_ABS_G'] = ptr_abs
                        except Exception:
                            pass
                    pass
                    pass
                xph = xp.reshape(B, Tp, PH, HD).permute(0, 2, 1, 3).reshape(B * PH, Tp, HD) if str(os.environ.get('TABBY_LIB_P5_CARRIER', 'tokenid')) == 'hidden' else None
                rp = _arange_c(B * PH, device=dev).reshape(B * PH, 1) * Tp
                _pa_flat = ptr_abs.reshape(B * PH, nc * ch)
                try:
                    self._p_orig_flat = _pa_flat.detach().clone()
                except Exception:
                    self._p_orig_flat = None
                if self.lib_ptr_next:
                    _qvf = _qv.reshape(B * PH, nc * ch)
                    _ok_pn = _pa_flat >= 0
                    try:
                        self._p_orig_flat = _pa_flat.detach().clone()
                    except Exception:
                        self._p_orig_flat = None
                    _pn = _pa_flat + 1
                    _pa_flat = torch.where(_ok_pn & (_pn <= _qvf - 1), _pn, _pa_flat)
                    pass
                else:
                    pass
                _pa_win = _pa_flat - _abs_off
                try:
                    _qwin = _qv.reshape(_pa_win.shape) - _abs_off
                except Exception:
                    _qwin = torch.zeros_like(_pa_win)
                _inw = (_pa_win >= 0) & (_pa_win < Tp) & (_pa_win <= _qwin)
                if os.environ.get('TABBY_LIB_INW_DBG', '1') == '1':
                    try:
                        with torch.no_grad():
                            _ha = 0.0
                            _hb = 0.0
                            _hc = 0.0
                            _pz = _pa_flat.reshape(-1)
                            pass
                    except Exception as _iw:
                        pass
                _lib_inw = _inw
                if os.environ.get('TABBY_LIB_FAR_INJECT', '1') == '1' and _p3r_on and (int(self.p3r_slots) > 0) and (self.p3r_n > 0):
                    _pa_all = ptr_abs.reshape(B * PH, nc * ch).to(torch.long)
                    if tuple(_pa_all.shape) != tuple(_inw.shape):
                        pass
                        print('[FAR-INJECT] 形状不符 %s vs %s ⇒ 未接（长程取回仍进不了输出）' % (tuple(_pa_all.shape), tuple(_inw.shape)), flush=True)
                    else:
                        _Wn = int(os.environ.get('TABBY_LIB_NEAR_BOUND', '512'))
                        _Ws = int(getattr(self, 'lib_p3r_win', 8)) * int(ch)
                        _qa = (_abs_off + _arange_c(nc * ch, device=dev)).reshape(1, -1)
                        _okA = _pa_all >= 0
                        (_hitA, _) = self._p3r_lookup(_pa_all.clamp(min=0))
                        _nearA = (_pa_all >= _qa - min(_Wn, _Ws)) & (_pa_all < _qa)
                        if os.environ.get('TABBY_LIB_WIN_REACH', '1') == '1':
                            _inCurA = (_pa_all >= _p3r_win0) & (_pa_all < _p3r_win0 + Tp)
                            _hitA = _hitA | _inCurA & _okA
                        _rh = _hitA & ~_nearA & (_pa_all <= _qa - 1) & _okA
                        _lib_inw = _inw | _rh
                        pass
                elif os.environ.get('TABBY_LIB_FAR_INJECT', '1') != '1':
                    pass
                _pa_win = torch.where(_inw, _pa_win, _qwin.clamp(0, Tp - 1))
                _carrier = str(os.environ.get('TABBY_LIB_P5_CARRIER', 'tokenid'))
                if _carrier == 'tokenid':
                    _tok_n = self._ptr_tokens((_pa_win + _abs_off).reshape(B, PH, nc, ch), ip, Tp, _p3r_win0)
                    _xg_n = self._p3r_vec(_tok_n.reshape(-1).to(torch.long))
                    ro5 = torch.diagonal(_xg_n.reshape(B, PH, nc, ch, PH, HD), dim1=1, dim2=4).permute(0, 4, 1, 2, 3)
                    pass
                else:
                    pidx = (_pa_win + rp).reshape(-1).clamp(0, B * PH * Tp - 1)
                    if os.environ.get('TABBY_OPT2', '1') == '1':
                        _xa = xph.reshape(B * PH * Tp, HD)
                        if not _xa.is_contiguous():
                            _xa = _xa.reshape(-1, HD)
                        ro5 = torch.index_select(_xa, 0, pidx)
                    else:
                        ro5 = torch.index_select(xph.reshape(B * PH * Tp, HD).contiguous(), 0, pidx)
                    ro5 = ro5.reshape(B, PH, nc, ch, HD)
                    pass
                pass
                if _p3r_on and self.p3r_slots > 0:
                    _pa_i = ptr_abs.reshape(B * PH, nc * ch)[0].to(torch.long)
                    _q_abs = _p3r_win0 + _arange_c(nc * ch, device=dev)
                    _W_near = int(os.environ.get('TABBY_LIB_NEAR_BOUND', '512'))
                    _W_seg = int(getattr(self, 'lib_p3r_win', 8)) * int(ch)
                    _in_win = (_pa_i >= _q_abs - min(_W_near, _W_seg)) & (_pa_i < _q_abs)
                    _okp = _pa_i >= 0
                    (_hit, _row) = self._p3r_lookup(_pa_i.clamp(min=0))
                    _ghost = 0
                    _hit = _hit & _okp
                    if os.environ.get('TABBY_LIB_WIN_REACH', '1') == '1':
                        _inCurF = (_pa_i >= _p3r_win0) & (_pa_i < _p3r_win0 + Tp)
                        _hit = _hit | _inCurF & _okp
                    _far = _hit & ~_in_win
                    _far = _far & (_pa_i <= _q_abs - 1)
                    if os.environ.get('TABBY_P3R_DIAG') == '1':
                        print('[FAR-DIAG] in_win=%d out_win=%d hit_all=%d far=%d used=%d win0=%d Tp=%d pa_min=%d pa_max=%d' % (int(_in_win.sum()), int((~_in_win).sum()), int(_hit.sum()), int(_far.sum()), self.p3r_n, _p3r_win0, Tp, int(_pa_i.min()), int(_pa_i.max())), flush=True)
                    _far_n = int(_far.sum())
                    self.p3r_gather_n = int(_hit.sum())
                    self.p3r_gather_hit = _far_n
                    self.p3r_cross_hit = _far_n
                    self._p3r_far_mask = _far
                    self.p3r_cross_sum += _far_n
                    self.p3r_gather_sum += _far_n
                    self.p3r_gather_nsum += int(_hit.sum())
                    self.p3r_win_seen += 1
                    _col = _pa_i % ch
                    _ids_ring = self.p3r_ids[_row.clamp(min=0), _col].to(torch.long)
                    if os.environ.get('TABBY_LIB_WIN_REACH', '1') == '1':
                        _inCur = (_pa_i >= _p3r_win0) & (_pa_i < _p3r_win0 + Tp)
                        _ip0 = ip.reshape(B, Tp)[0]
                        _offw = (_pa_i - _p3r_win0).clamp(0, Tp - 1)
                        _ids_win = _ip0[_offw].to(torch.long)
                        _ids_use = torch.where(_inCur, _ids_win, _ids_ring)
                    else:
                        _ids_use = _ids_ring
                    _xg = self._p3r_vec(_ids_use)
                    _hv = _xg.reshape(1, nc, ch, PH, HD).permute(0, 3, 1, 2, 4)
                    _ro_g = _hv.expand(B, PH, nc, ch, HD)
                    _m5 = _far.reshape(1, 1, nc, ch).expand(B, PH, nc, ch)[..., None]
                    if os.environ.get('TABBY_OPT2', '1') == '1' and _far_n == 0:
                        pass
                    else:
                        ro5 = torch.where(_m5, _ro_g, ro5)
                    if os.environ.get('TABBY_ROSKIP', '1') == '1' and os.environ.get('TABBY_POOL_KV', '1') == '1':
                        ro = torch.zeros(B, Tp, D, device=dev, dtype=qr.dtype)
                        if not globals().get('_ROSKIP_SAID'):
                            globals()['_ROSKIP_SAID'] = True
                            print('[ROSKIP] 方案E 下跳过 ro 重活（省 414ms）', flush=True)
                    elif _far_n > 0 and (not self._p3r_vec_zero):
                        self._far_ro_ref = _ro_g.detach()
                    else:
                        self._far_ro_ref = None
                    pass
                    pass
                ro = ro5.permute(0, 2, 3, 1, 4).reshape(B, Tp, D)
                self._ro_ref = ro.detach()
            else:
                seg_mean = xp.reshape(B, nc, ch, D).mean(dim=2)
                w = torch.softmax(sel_val[:, 0, :, 0, :] / max(self.lib_pscale, EPS), dim=-1)
                seg_pick = sel_seg[:, 0, :, 0, :].reshape(B, nc * qn).clamp(0, nc - 1)
                sm5 = torch.gather(seg_mean, 1, seg_pick.unsqueeze(-1).expand(B, nc * qn, D)).reshape(B, nc, qn, D)
                ro = torch.einsum('bin,bind->bid', w, sm5)
                ro = ro.unsqueeze(2).expand(B, nc, ch, D).reshape(B, Tp, D)
        else:
            ro = torch.zeros(B, Tp, D, device=dev, dtype=qr.dtype)
        strict_ok = self.lib_p2 not in ('0', '', 'off', None) and self.lib_p3 and self.lib_p4 and self.lib_p5
        gate_scale = 1.0 if strict_ok or not self.lib_strict else 0.0
        pass
        u = torch.sigmoid(x @ self.lib_ugate).reshape(B, T, 1)
        if os.environ.get('TABBY_NANCHK') == '1' and (not torch.isfinite(u).all()):
            print('[NAN] u 出现非有限值（use_p4=%s）' % use_p4, flush=True)
        gate_ok = gate_ok & sel_any_ok.all(dim=1).reshape(B, Tp)
        _QT['n'] = _QT.get('n', 0) + 1
        if os.environ.get('TABBY_QT_DBG') == '1' and _QT['n'] <= 3:
            print('[QT] 第 %d 次到达该守卫：_ew=%s lib_ent_pct=%s nc=%d ⇒ %s' % (_QT['n'], _ew, self.lib_ent_pct, nc, '执行 quantile 块' if _ew and self.lib_ent_pct > 0 and (nc >= 2) else '跳过'), flush=True)
        if _ew and self.lib_ent_pct > 0 and (nc >= 2):
            _qq = self.lib_ent_pct / 100.0
            thr_map = torch.full((B, nc), float(self.lib_ent_max), device=dev)
            for _i in range(1, nc):
                _pre = ent_map[:, :_i * ch]
                _msk = _pre > 0
                for _b in range(B):
                    _v = _pre[_b][_msk[_b]]
                    if _v.numel() >= 16:
                        thr_map[_b, _i] = torch.quantile(_v.to(torch.float32), _qq).to(ent_map.dtype)
            _thr = thr_map.reshape(B, nc, 1).expand(B, nc, ch).reshape(B, nc * ch)
            _em = ent_map[:, :T]
            need_ent = (_em > 0) & (_em <= _thr[:, :T])
            pass
        else:
            need_ent = (ent_map[:, :T] > 0) & (ent_map[:, :T] <= self.lib_ent_max) if _ew else torch.ones(B, T, dtype=torch.bool, device=dev)
            pass
        _lm_on = str(os.environ.get('TABBY_LIB_LM_GATE', '1')) == '1'
        _lm_floor = float(os.environ.get('TABBY_LIB_LM_ENT', '0.0'))
        _lm_pct = float(os.environ.get('TABBY_LIB_LM_PCT', '80'))
        _lm_e = None
        if os.environ.get('TABBY_SIX', '1') == '1':
            try:
                _le6 = globals().get('_SIX_ENT')
                if _le6 is None:
                    _le6 = getattr(self, '_six_ent', None)
                if _le6 is not None:
                    _lm_e = _le6
            except Exception:
                pass
        if _lm_e is None:
            _lm_e = getattr(self, '_lm_ent_prev', None)
        _lm_src = 'inst' if _lm_e is not None else None
        if _lm_e is None:
            try:
                import builtins as _bA1
                _stA1 = getattr(_bA1, '__dsh_f6_state__', None)
                if isinstance(_stA1, dict) and _stA1.get('ent') is not None:
                    _lm_e = _stA1['ent']
                    _lm_src = 'builtins.__dsh_f6_state__'
            except Exception:
                pass
        if _lm_e is None:
            _lm_e = _P3R_G.get('lm_ent_snap')
            _lm_src = 'P3R_G.snap' if _lm_e is not None else None
        pass
        _gsrc = str(os.environ.get('TABBY_LIB_GATE_SRC', 'lm'))
        if _gsrc == 'lm' and _lm_e is None:
            _req = os.environ.get('TABBY_LIB_LM_REQUIRE', '1') == '1'
            if _req and token_ids is not None and (int(self.p3r_n) > 0):
                raise RuntimeError('[9-4] "模型拿不准"这道门拿不到 LM 熵（`p3r_lm_src`=%s）⇒ 拒绝静默降级。请确认 runner 装了 F6 hook 且每步把熵送进 `builtins.__dsh_f6_state__["ent"]`，池件 `tabby8_pool_mx.py` 把它拷进 `self.mem._lm_ent_prev`。若要临时退回距离口径，显式设 `TABBY_LIB_LM_REQUIRE=0`（那是违反的对照臂）。' % (_lm_src or 'none'))
            _gsrc = 'failclosed'
            pass
        if _lm_on and _lm_e is not None:
            try:
                _nw = int(need_ent.shape[1])
                _le = _lm_e.reshape(_lm_e.shape[0], -1)
                if _le.shape[0] != B:
                    _le = _le[:1].expand(B, -1)
                if _le.shape[1] < _nw:
                    _le = torch.nn.functional.pad(_le, (0, _nw - _le.shape[1]), value=1.0)
                _le = _le[:, :_nw]
                if _P3R_G.get('lm_ref') is _le and _P3R_G.get('lm_thr') is not None:
                    (_lm_thr, _le_mean) = (_P3R_G['lm_thr'], _P3R_G['lm_mean'])
                else:
                    with torch.no_grad():
                        _flat = _le.reshape(-1).to(torch.float32)
                        _le_mean = 0.0 if os.environ.get('TABBY_NOPROBE2', '1') == '1' else float(_flat.mean())
                        if _lm_pct > 0 and _flat.numel() >= 8:
                            _smp = _flat
                            if _smp.numel() > 4096:
                                _smp = _smp[::max(1, _smp.numel() // 4096)]
                            _q = torch.quantile(_smp, min(max(_lm_pct / 100.0, 0.0), 1.0))
                            _lm_thr = max(_lm_floor, float(_q))
                        else:
                            _lm_thr = _lm_floor
                    (_P3R_G['lm_ref'], _P3R_G['lm_thr'], _P3R_G['lm_mean']) = (_le, _lm_thr, _le_mean)
                _lm_need = _le >= _lm_thr
                need_ent = need_ent & _lm_need
                pass
            except Exception as _lx:
                pass
        else:
            pass
        pass
        if _ew:
            _nz = ent_map[:, :T][ent_map[:, :T] > 0]
            if _nz.numel() >= 8:
                _q = torch.quantile(_nz.to(torch.float32), torch.tensor([0.01, 0.05, 0.1, 0.25, 0.5], device=_nz.device))
                pass
            else:
                pass
        pass
        if prev_pos is not None:
            _hp = prev_pos[:, :T] >= 0
            if _gsrc == 'failclosed':
                gmask = torch.zeros_like(u)
                pass
            elif _gsrc == 'lm':
                gmask = torch.full_like(u, float(gate_scale))
                pass
                pass
            else:
                gmask = (_hp & trig[:, :T]).unsqueeze(-1).to(u.dtype) * gate_scale
                pass
        else:
            gmask = (gate_ok[:, :T] & trig[:, :T]).unsqueeze(-1).to(u.dtype) * gate_scale
            pass
        if os.environ.get('TABBY_LIB_ENTSOFT', '1') == '1':
            try:
                _tau_e = float(os.environ.get('TABBY_LIB_ENTSOFT_TAU', '0.15'))
                _ent_v = ent_map[:, :T] if 'ent_map' in dir() else None
                if _ent_v is None:
                    _ent_v = globals().get('_EM_LAST')
                if _ent_v is not None:
                    _lo_e = float(getattr(self, 'lib_ent_max', 0.0))
                    _need_c = torch.sigmoid((_lo_e - _ent_v) / max(1e-06, _tau_e)).unsqueeze(-1).to(u.dtype)
                    _need_c = _need_c * need_ent.unsqueeze(-1).to(u.dtype)
                    gmask = gmask * _need_c
                    if not globals().get('_ES5_SAID'):
                        globals()['_ES5_SAID'] = True
                        print('[LIBFIX#5] 熵门已连续化 τ=%.3f（回退 TABBY_LIB_ENTSOFT=0）' % _tau_e, flush=True)
                else:
                    gmask = gmask * need_ent.unsqueeze(-1).to(u.dtype)
            except Exception:
                gmask = gmask * need_ent.unsqueeze(-1).to(u.dtype)
        else:
            gmask = gmask * need_ent.unsqueeze(-1).to(u.dtype)
        if T > 0:
            gmask = gmask.clone()
            gmask[:, 0] = 0.0
            pass
        if self.lib_adapt and (not _TREE):
            _a = ((gap_z.reshape(B, Tp)[:, :T] - self.lib_gz0) / max(self.lib_gz1 - self.lib_gz0, EPS)).clamp(0.0, 1.0)
            gmask = gmask * _a.unsqueeze(-1)
            pass
            pass
        else:
            pass
            pass
        g = self.lib_g.reshape(1, 1, 1) * u * gmask
        _bg_on = str(os.environ.get('TABBY_LIB_BOUND_GATE', '1')) == '1'
        _fm2 = getattr(self, '_p3r_far_mask', None)
        if _bg_on and _fm2 is not None:
            try:
                _fv = _fm2.to(g.dtype)
                if _fv.dim() == 1:
                    _fv = _fv.reshape(1, -1)
                _n_tp = int(g.shape[1])
                if _fv.shape[1] < _n_tp:
                    _fv = torch.nn.functional.pad(_fv, (0, _n_tp - _fv.shape[1]), value=1.0)
                _fv = _fv[:, :_n_tp]
                if _fv.shape[0] != g.shape[0]:
                    _fv = _fv[:1].expand(g.shape[0], -1)
                if os.environ.get('TABBY_F7_PROBE') == '1':
                    _fcnt = int(_fv.sum().item())
                    _glen = int(g.shape[1])
                    _nf = _fv.shape[1]
                    _lmp = getattr(self, '_lm_ent_prev', None)
                    _lms = '%.6f' % float(_lmp) if _lmp is not None else 'None'
                    print('[F7-PROBE] far数=%d/%d ｜ 掩码长=%d g长=%d ｜ lm_ent=%s' % (_fcnt, _glen, _nf, _glen, _lms), flush=True)
                _near = 1.0 - _fv
                _lmc = None
                _le2 = getattr(self, '_lm_ent_prev', None)
                if _le2 is not None:
                    try:
                        _l2 = _le2.reshape(_le2.shape[0], -1)
                        if _l2.shape[0] != g.shape[0]:
                            _l2 = _l2[:1].expand(g.shape[0], -1)
                        if _l2.shape[1] < _n_tp:
                            _l2 = torch.nn.functional.pad(_l2, (0, _n_tp - _l2.shape[1]), value=1.0)
                        _lmc = (_l2[:, :_n_tp] < float(os.environ.get('TABBY_LIB_LM_ENT', '0.5'))).to(g.dtype)
                    except Exception:
                        _lmc = None
                if _lmc is not None:
                    _supp = _near * _lmc
                    g = g * (1.0 - _supp).unsqueeze(-1)
                    pass
                else:
                    pass
            except Exception as _bx:
                pass
        elif not _bg_on:
            pass
        if self.lib_gmax < 1.0:
            g = torch.clamp(g, max=self.lib_gmax)
        if os.environ.get('TABBY_LIB_DETACH_DBG') == '1':
            _rg = getattr(ro, 'requires_grad', None)
            _gg = getattr(g, 'requires_grad', None)
            _fn = type(getattr(ro, 'grad_fn', None)).__name__
            print('[DETACH-DBG] DETACH_env=%s self.lib_detach=%s ｜ ro.requires_grad=%s g.requires_grad=%s ro.grad_fn=%s ｜ ro.is_leaf=%s out_was=%s' % (os.environ.get('TABBY_LIB_DETACH', '(unset)'), self.lib_detach, _rg, _gg, _fn, getattr(ro, 'is_leaf', None), self.lib_p5), flush=True)
        _rot0 = time.perf_counter() if os.environ.get('TABBY_FINE') == '1' else None
        _segbegin('readout')
        if self.lib_detach and self.lib_p5:
            try:
                if os.environ.get('TABBY_LIB_INSTR') == '1':
                    _sc = int(_SEG.get('sig_cnt', 0))
                    _sm = float(_SEG.get('sig_ms', 0.0))
                    if _sc > 0:
                        pass
                        _SEG['sig_cnt'] = 0
                        _SEG['sig_ms'] = 0.0
            except Exception:
                pass
            if os.environ.get('TABBY_FEED', '1') == '1':
                try:
                    _fd = globals().setdefault('_FEED_STAT', {'n': 0, 'pos': 0, 'inv': 0})
                    _fd['n'] = int(_fd.get('n', 0)) + 1
                    _gfd = globals().get('_T6_INV')
                    _ids_fd = token_ids[0].to(torch.long).reshape(-1) if token_ids is not None else None
                    if _gfd is not None and _gfd.get('tbl') is not None and (_ids_fd is not None) and (int(_ids_fd.numel()) > 0):
                        _tb_fd = _gfd['tbl']
                        _cn_fd = _gfd['cnt']
                        _pa_fd = [v for v in (locals().get('prev_abs'), locals().get('ptr_abs')) if v is not None]
                        _pos_fd = None
                        for _vfd in _pa_fd:
                            try:
                                _cand = _vfd.reshape(-1)
                                if int(_cand.numel()) == int(_ids_fd.numel()):
                                    _pos_fd = _cand
                                    break
                            except Exception:
                                continue
                        if _pos_fd is not None:
                            _okf = (_pos_fd > 0) & (_ids_fd >= 0) & (_ids_fd < int(_tb_fd.shape[0]))
                            if bool(_okf.any()):
                                _i2 = _ids_fd[_okf]
                                _p2 = _pos_fd[_okf]
                                _s2 = _cn_fd[_i2] % int(_tb_fd.shape[1])
                                _tb_fd[_i2, _s2] = _p2
                                _cn_fd.index_add_(0, _i2, torch.ones_like(_i2))
                                _fd['pos'] = int(_fd.get('pos', 0)) + int(_i2.numel())
                                if os.environ.get('TABBY_FEEDPOS', '1') == '1':
                                    try:
                                        _lp_fd = _P3R_G.get('last_pos')
                                        if _lp_fd is not None and int(_i2.numel()) > 0:
                                            _lp_fd.scatter_reduce_(0, _i2, _p2.to(_lp_fd.dtype), reduce='amax', include_self=True)
                                            _fd['posn'] = int(_fd.get('posn', 0)) + int(_i2.numel())
                                    except Exception as _efp:
                                        if not globals().get('_FEEDPOS_ERR'):
                                            globals()['_FEEDPOS_ERR'] = True
                                            print('[FEEDPOS] err %r' % (_efp,), flush=True)
                except Exception as _efd:
                    if not globals().get('_FEED_ERR'):
                        globals()['_FEED_ERR'] = True
                        print('[FEED] err %r' % (_efd,), flush=True)
            _ro_d = ro[:, :T].detach()
            _g_d = g.detach() if torch.is_tensor(g) else g
            if _IDEM:
                self._c_cache = (_ro_d, _g_d)
            if os.environ.get('TABBY_NOINJ', '1') == '1' and os.environ.get('TABBY_POOL_KV', '1') == '1':
                out = y
            else:
                out = y + _g_d * (_ro_d - y)
            if os.environ.get('TABBY_DETACH_PATH') == '1':
                (_seen, _stack, _libops) = (set(), [(out.grad_fn, 0)], [])
                while _stack:
                    (_f, _d) = _stack.pop()
                    if _f is None or _d > 8 or id(_f) in _seen:
                        continue
                    _seen.add(id(_f))
                    _nm = type(_f).__name__
                    if any((k in _nm for k in ('Gather', 'Scatter', 'Sort', 'View', 'Index', 'Cumsum', 'Einsum', 'Bmm', 'Mm', 'Softmax'))):
                        _libops.append((_d, _nm))
                    for (_nf, _) in getattr(_f, 'next_functions', ()):
                        _stack.append((_nf, _d + 1))
                print('[DETACH-PATH] out.grad_fn=%s ｜ 链上图书馆侧算子=%s ｜ 结论=%s' % (type(out.grad_fn).__name__, _libops[:6] if _libops else '（无）', '已切断' if not _libops else '仍相连'), flush=True)
        elif os.environ.get('TABBY_NANCHK') == '1':
            for (_nm, _tv) in (('g', g), ('ro', ro), ('y', y), ('u', u)):
                try:
                    if torch.is_tensor(_tv) and (not torch.isfinite(_tv).all()):
                        print('[NAN] %s 非有限 (use_p4=%s r=%s p=%s)' % (_nm, use_p4, getattr(self, 'lib_p3', '?'), getattr(self, 'lib_p4', '?')), flush=True)
                except Exception:
                    pass
        if os.environ.get('TABBY_P4USECHK') == '1':
            _c = getattr(self, '_p4c', 0) + 1
            self._p4c = _c
            if _c == 1:

                def _sm(t, nm):
                    try:
                        if torch.is_tensor(t) and t.is_floating_point():
                            return '%s=%.6f' % (nm, float(t.detach().double().sum()))
                        if torch.is_tensor(t):
                            return '%s=%.0f' % (nm, float(t.detach().double().sum()))
                    except Exception:
                        pass
                    return '%s=?' % nm
                print('[P4USE] skip=%s ｜ %s ｜ %s ｜ %s ｜ %s ｜ %s' % (locals().get('_p4_skip', '?'), _sm(ent_map, 'ent_map'), _sm(ro, 'ro'), _sm(g, 'g'), _sm(u, 'u'), _sm(out, 'out')), flush=True)
        _nofill = os.environ.get('TABBY_LIB_NOFILL', '1') == '1'
        _m0 = locals().get('_lib_inw', None)
        if _nofill and self.lib_p5 and (_m0 is not None):
            try:
                _nfill_mask = _m0.reshape(B, -1)[:, :T].unsqueeze(-1).to(y.dtype)
                if os.environ.get('TABBY_LIB14_PGATE', '1') == '1':
                    try:
                        _pct6 = float(os.environ.get('TABBY_LIB14_PGATE_PCT', '70'))
                        _ee6 = locals().get('_lm_e', None)
                        if _ee6 is None:
                            _ee6 = globals().get('_lm_e', None)
                        if _ee6 is not None and torch.is_tensor(_ee6) and (_ee6.numel() > 16):
                            _e6 = _ee6.reshape(-1).float()
                            _q6 = torch.quantile(_e6, min(max(1.0 - _pct6 / 100.0, 0.0), 0.999))
                            _open6 = (_e6 >= _q6).to(_nfill_mask.dtype)
                            _nf = _nfill_mask
                            _nf2 = _nf.reshape(-1, int(_nf.shape[-1])) if _nf.dim() > 1 else _nf.reshape(-1, 1)
                            _L6 = min(int(_open6.numel()), int(_nf2.shape[0]))
                            _o6 = _open6[:_L6].reshape(-1, 1).to(_nf2.dtype)
                            _nf2 = _nf2.clone()
                            _nf2[:_L6] = _nf2[:_L6] * _o6
                            _nfill_mask = _nf2.reshape(_nf.shape) if _nf.dim() > 1 else _nf2.reshape(-1)
                            pass
                        else:
                            pass
                    except Exception as _pg6:
                        pass
                if os.environ.get('TABBY_LIB_INJECT_DETACH', '1') == '1':
                    _ro_i = ro[:, :T].detach()
                    _g_i = g.detach() if torch.is_tensor(g) else g
                    pass
                else:
                    (_ro_i, _g_i) = (ro[:, :T], g)
                    pass
                _eck = int(os.environ.get('TABBY_LIB_EARLYCONS', '4'))
                if os.environ.get('TABBY_LIB_DYNK', '1') == '1':
                    try:
                        _kb = int(os.environ.get('TABBY_LIB_DYNK_BASE', '4'))
                        _km = int(os.environ.get('TABBY_LIB_DYNK_MAX', '8'))
                        _stp_d = float(_P3R_G.get('ingest_n', 0) or 0)
                        if _stp_d <= 0:
                            _stp_d = float(globals().get('_ROQ_CALLS', 0))
                        _frac = min(1.0, max(0.0, __import__('math').log10(1.0 + _stp_d / 2000.0) / 1.2))
                        _eck = int(round(_kb + (_km - _kb) * _frac))
                        _eck = max(_kb, min(_km, _eck))
                        pass
                    except Exception as _dke:
                        pass
                if os.environ.get('TABBY_LIB_MYPROBE', '1') == '1':
                    print('[ECKP] eck=%d DYNK=%s ECB=%s' % (int(_eck), os.environ.get('TABBY_LIB_DYNK', '1'), os.environ.get('TABBY_LIB_EARLYCONS', '4')), flush=True) if globals().setdefault('_ECKP', [0]).__setitem__(0, globals()['_ECKP'][0] + 1) or globals()['_ECKP'][0] % 500 == 1 else None
                _ecc_key = None
                _ecc_hit = None
                if _eck > 0:
                    try:
                        _ids_c = token_ids if token_ids is not None else getattr(self, '_cur_ids', None)
                        if _ids_c is not None:
                            _ecc_key = (id(_ids_c), int(_ids_c[0, 0].item()), int(_ids_c.shape[1]), _eck)
                            _eccst = _P3R_G.get('ec_cache', None)
                            if _eccst is not None and _eccst.get('key') == _ecc_key:
                                _ecc_hit = _eccst.get('val')
                    except Exception:
                        _ecc_key = None
                if _eck > 0 and _ecc_hit is None:
                    _tids = token_ids if token_ids is not None else getattr(self, '_cur_ids', None)
                    if os.environ.get('TABBY_LIB_MYPROBE', '1') == '1':
                        print('[ECKP2] eck=%d hit=%s tids=%s shp=%s' % (int(_eck), _ecc_hit is not None, _tids is not None, int(_tids.shape[1]) if _tids is not None else -1), flush=True) if globals().setdefault('_ECKP2', [0]).__setitem__(0, globals()['_ECKP2'][0] + 1) or globals()['_ECKP2'][0] % 500 == 1 else None
                    try:
                        _ids_e = token_ids if token_ids is not None else getattr(self, '_cur_ids', None)
                        if _ids_e is not None and _ids_e.shape[1] > _eck + 2:
                            _Te = min(y.shape[1], _ids_e.shape[1] - 1)
                            _ie = _ids_e[0, :_Te + 1].to(torch.long)
                            _hs = []
                            for _kk in range(1, _eck + 1):
                                _hk = torch.zeros(_Te + 1, dtype=torch.long, device=_ids_e.device)
                                for _jj in range(_kk):
                                    _hk = _hk * 1000003 + _ie.roll(_jj).clamp(min=0, max=50256)
                                _hs.append(_hk[:-1])
                            _skg_tbl = _P3R_G.get('last_pos_kg') if os.environ.get('TABBY_LIB_SESKG', '0') == '1' else None
                            if _skg_tbl is not None:
                                try:
                                    _ids_all = self.p3r_ids
                                    (_nseg, _sc) = (int(self.p3r_n), int(self.p3r_ch))
                                    _nx_ses = []
                                    _hit_ses = 0
                                    for _hk in _hs:
                                        _keyq = _hk % int(_skg_tbl.numel())
                                        _posq = _skg_tbl[_keyq]
                                        _okq = _posq >= 0
                                        _seg_q = _posq // _sc - int(self.p3r_i0)
                                        _col_q = _posq % _sc + 1
                                        _inr = (_seg_q >= 0) & (_seg_q < _nseg) & (_col_q < _sc) & _okq
                                        _nxt_s = torch.full_like(_posq, -1)
                                        if bool(_inr.any()):
                                            _sg = _seg_q.clamp(0, max(_nseg - 1, 0))
                                            _cl = _col_q.clamp(0, _sc - 1)
                                            try:
                                                _row = _ids_all[_sg.reshape(-1).to(torch.long)].to(torch.long)
                                                _val = _row.gather(1, _cl.reshape(-1, 1).to(torch.long)).reshape(-1)
                                                _nxt_s = torch.where(_inr, _val, _nxt_s)
                                            except Exception:
                                                pass
                                        _nx_ses.append(_nxt_s)
                                        _hit_ses += int(_inr.sum())
                                    pass
                                    if _hit_ses > 0:
                                        _nx = _nx_ses
                                except Exception as _sqe:
                                    pass
                            _nx = []
                            for _hk in _hs:
                                _ord = torch.argsort(_hk, stable=True)
                                _sk = _hk[_ord]
                                _ng = torch.ones_like(_sk, dtype=torch.bool)
                                if _sk.numel() > 1:
                                    _ng[1:] = _sk[1:] != _sk[:-1]
                                _ar = torch.arange(_sk.numel(), device=_ids_e.device)
                                _pr = torch.where(_ng, torch.full_like(_ar, -1), _ar - 1)
                                _po = torch.full_like(_ar, -1)
                                _v = _pr >= 0
                                _po[_ord[_v]] = _ord[_pr[_v]]
                                _nxt = torch.gather(_ie[1:], 0, _po.clamp(min=0))
                                _nxt = torch.where(_po >= 0, _nxt, torch.full_like(_nxt, -1))
                                _nx.append(_nxt)
                            _anc = _nx[0]
                            _cnt_e = torch.zeros_like(_anc, dtype=torch.float32)
                            _agr_e = torch.zeros_like(_anc, dtype=torch.float32)
                            for _kk in range(1, len(_nx)):
                                _ok = (_nx[_kk] >= 0) & (_anc >= 0)
                                _cnt_e = _cnt_e + _ok.to(torch.float32)
                                _agr_e = _agr_e + (_ok & (_nx[_kk] == _anc)).to(torch.float32)
                            _cons_e = torch.where(_cnt_e > 0, _agr_e / _cnt_e.clamp(min=1), torch.zeros_like(_agr_e))
                            _pct = float(os.environ.get('TABBY_LIB_EARLYCONS_PCT', '70'))
                            _thr_e = torch.quantile(_cons_e[_cnt_e > 0], min(max(_pct / 100.0, 0.0), 1.0)) if bool((_cnt_e > 0).any()) else torch.tensor(1.0, device=_ids_e.device)
                            _emsk = (_cnt_e > 0) & (_cons_e >= _thr_e)
                            if os.environ.get('TABBY_LIB14_K', '1') == '1':
                                try:
                                    _kmin6 = int(os.environ.get('TABBY_LIB14_KMIN', '4'))
                                    _kmax6 = int(os.environ.get('TABBY_LIB14_KMAX', '8'))
                                    _stp6 = float(_P3R_G.get('k5_step', 0) or 0)
                                    _fr6 = min(1.0, max(0.0, __import__('math').log10(1.0 + _stp6 / 2000.0) / 1.2))
                                    _kdyn = int(round(_kmin6 + (_kmax6 - _kmin6) * _fr6))
                                    _kprev = int(globals().get('_LIB14_K', _kmin6))
                                    _know = max(_kprev, _kdyn)
                                    globals()['_LIB14_K'] = _know
                                    if locals().get('_chosen_ok', None) is not None and _chosen_ok < _know:
                                        pass
                                    else:
                                        pass
                                except Exception:
                                    pass
                            _rmk = os.environ.get('TABBY_LIB_REALMK', '1') == '1'
                            if _rmk:
                                try:
                                    _k1 = int(os.environ.get('TABBY_LIB_RMK_KMIN', '4'))
                                    _k2 = int(os.environ.get('TABBY_LIB_RMK_KMAX', '8'))
                                    _emb5 = _P3R_G.get('emb', None)
                                    _ring5 = self.p3r_ids
                                    _ns5 = int(self.p3r_n)
                                    _ch5 = int(self.p3r_ch)
                                    _tv5 = token_ids[0, 1:1 + _Te] if token_ids is not None else None
                                    _paths = []
                                    _pks = {}
                                    if os.environ.get('TABBY_LIB_MYPROBE', '1') == '1':
                                        if not globals().get('_RME_CNT'):
                                            globals()['_RME_CNT'] = 0
                                        globals()['_RME_CNT'] += 1
                                        if globals()['_RME_CNT'] % 500 == 0 or globals()['_RME_CNT'] <= 2:
                                            print('[RME] #%d ring5=%s ns5=%d emb5=%s tv5=%s' % (globals()['_RME_CNT'], _ring5 is not None, int(_ns5), _emb5 is not None, _tv5 is not None), flush=True)
                                    if _ring5 is not None and _ns5 > 0 and (_emb5 is not None) and (_tv5 is not None):
                                        _ft0 = time.perf_counter() if os.environ.get('TABBY_FINE') == '1' else None
                                        for _K in range(_k1, _k2 + 1):
                                            if os.environ.get('TABBY_KINDEP', '1') == '1':
                                                try:
                                                    _gK = globals().get('_T6_INV')
                                                    _tbK = _gK.get('tbl') if _gK else None
                                                    _accK = globals().setdefault('_KINDEP_ACC', {})
                                                    if _tbK is not None and token_ids is not None:
                                                        _qK = token_ids[0].to(torch.long)
                                                        _cK = _tbK[_qK.clamp(0, int(_tbK.shape[0]) - 1)]
                                                        _growK = _gK.get('grow') if _gK else None
                                                        _growK = _gK.get('grow') if _gK else None
                                                        _gc9 = _P3R_G.get('grow_cache')
                                                        _gk9 = None
                                                        try:
                                                            _gk9 = (id(_qK), int(_qK[0].item() if _qK.dim() == 1 else _qK[0, 0].item()), int(_qK.numel()))
                                                        except Exception:
                                                            _gk9 = None
                                                        if os.environ.get('TABBY_T6_GROW', '1') == '1' and _growK:
                                                            if _gc9 is not None and _gc9.get('key') == _gk9:
                                                                _cK = _gc9.get('val')
                                                            else:
                                                                _KK9 = int(_tbK.shape[1])
                                                                _rows9 = []
                                                                _gk = _growK.get
                                                                for _q9 in _qK.tolist():
                                                                    _l9 = _gk(int(_q9))
                                                                    if _l9:
                                                                        _t9 = _l9[-_KK9:]
                                                                        _rows9.append(_t9 + [-1] * (_KK9 - len(_t9)))
                                                                    else:
                                                                        _rows9.append([-1] * _KK9)
                                                                _cK = torch.tensor(_rows9, dtype=torch.long, device=_qK.device)
                                                                _P3R_G['grow_cache'] = {'key': _gk9, 'val': _cK}
                                                        else:
                                                            _cK = _tbK[_qK.clamp(0, int(_tbK.shape[0]) - 1)]
                                                        _kk = int(_K)
                                                        _sub = _cK[:, :max(1, min(_kk, int(_cK.shape[1])))]
                                                        _treeOnly = os.environ.get('TABBY_LIB_TREEONLY', '0') == '1'
                                                        if _treeOnly:
                                                            try:
                                                                _selLeaf9 = getattr(self, '_sel_leaf_last', None)
                                                                if _selLeaf9 is not None:
                                                                    _chT9 = int(self.p3r_ch)
                                                                    _ringT9 = self.p3r_ids
                                                                    _cT9 = torch.full_like(_sub, -1)
                                                                    for _j9 in range(0, min(2, int(_selLeaf9.shape[-1]))):
                                                                        _seg9 = _selLeaf9[:, -1, :, :, _j9].reshape(-1)
                                                                        _sseg9 = _seg9.clamp(0, _ringT9.shape[0] - 1)
                                                                        _row9 = _ringT9[_sseg9]
                                                                        _eq9 = _row9 == _qK.unsqueeze(-1)
                                                                        _pos9 = torch.where(_eq9, torch.arange(_chT9, device=_eq9.device).reshape(1, -1), torch.full_like(_row9, -1, dtype=torch.long))
                                                                        _mx9 = _pos9.max(dim=-1).values
                                                                        _abs9 = _sseg9.to(torch.long) * _chT9 + _mx9
                                                                        _cT9 = torch.where((_cT9 < 0) & (_mx9 >= 0), _abs9.unsqueeze(-1).expand_as(_cT9), _cT9)
                                                                    _sub = _cT9
                                                            except Exception:
                                                                pass
                                                        if os.environ.get('TABBY_LIB_MYPROBE', '1') == '1':
                                                            print('[KINDEP-ABS] p3r_i0=%d ch=%d' % (int(getattr(self, 'p3r_i0', 0)), int(getattr(self, 'p3r_ch', 256))), flush=True) if globals().setdefault('_KA', [0]).__setitem__(0, globals()['_KA'][0] + 1) or globals()['_KA'][0] % 2000 == 1 else None
                                                        _w0K = int(getattr(self, 'p3r_i0', 0)) * int(getattr(self, 'p3r_ch', 256)) if os.environ.get('TABBY_KINDEP_OFF', '1') == '1' else 0
                                                        _pnK = int(getattr(self, 'p3r_n', 0) or 0)
                                                        _chK = int(getattr(self, 'p3r_ch', 256) or 256)
                                                        _TpK = int(getattr(self, 'p3r_ch', 256) or 256) * int(max(1, _qK.numel() // max(1, _chK)))
                                                        _w0K2 = max(0, _pnK * _chK - int(_qK.numel())) if os.environ.get('TABBY_KINDEP_ABS2', '1') == '1' else _w0K
                                                        _qqK = _arange_c(int(_qK.numel()), device=_qK.device).reshape(-1, 1) + _w0K2
                                                        _okK = (_sub >= 0) & (_sub < _qqK)
                                                        if os.environ.get('TABBY_KINDEP_ORDER', '1') == '1':
                                                            _subF = _cK
                                                            _okF = (_subF >= 0) & (_subF < _qqK)
                                                            _valF = torch.where(_okF, _subF, torch.full_like(_subF, -1))
                                                            _kkF = max(1, min(int(_kk), int(_subF.shape[1])))
                                                            _posK = _valF.topk(_kkF, dim=-1).values.max(dim=-1).values
                                                        else:
                                                            _posK = torch.where(_okK, _sub, torch.full_like(_sub, -1)).max(dim=-1).values
                                                        if os.environ.get('TABBY_LIB_FEEDBACK', '1') == '1' and token_ids is not None:
                                                            try:
                                                                _lpF = _P3R_G.get('last_pos')
                                                                if _lpF is not None and _posK.numel() == _lpF.numel():
                                                                    _hitF = _posK >= 0
                                                                    _qF = _qK[:_posK.numel()]
                                                                    _lpF[_qF[_hitF]] = _posK[_hitF].to(_lpF.dtype)
                                                                    _P3R_G['fb_n'] = int(_P3R_G.get('fb_n', 0)) + int(_hitF.sum())
                                                                    if os.environ.get('TABBY_LIB_HOTCACHE', '1') == '1':
                                                                        _hot = _P3R_G.setdefault('hot', {})
                                                                        for _hf in _posK[_hitF].tolist():
                                                                            _hot[_hf] = _hot.get(_hf, 0) + 1
                                                                        if len(_hot) > 4096:
                                                                            _hot.clear()
                                                                        if not globals().get('_HOT_SAID'):
                                                                            globals()['_HOT_SAID'] = True
                                                                            print('[LIBFIX#23] 热度缓存已启用（上限 4096，只影响速度｜回退 TABBY_LIB_HOTCACHE=0）', flush=True)
                                                                    if not globals().get('_FB_SAID'):
                                                                        globals()['_FB_SAID'] = True
                                                                        print('[LIBFIX#17] 五表反哺已启用：树召回命中 ⇒ 回写 pos 表（回退 TABBY_LIB_FEEDBACK=0）', flush=True)
                                                            except Exception:
                                                                pass
                                                            try:
                                                                if not globals().get('_FBP', [0])[0] % 4000:
                                                                    _fbn = int(_P3R_G.get('fb_n', 0))
                                                                    if _fbn > 0:
                                                                        if os.environ.get('TABBY_LIB_MYPROBE', '1') == '1':
                                                                            print('[FB-PROBE] 反哺累计 %d 次（命中回写 pos 表）' % _fbn, flush=True)
                                                                globals().setdefault('_FBP', [0])[0] += 1
                                                            except Exception:
                                                                pass
                                                        _accK['last'] = int((_posK >= 0).sum())
                                                        try:
                                                            if os.environ.get('TABBY_LIB_WIRE_KV', '0') == '1':
                                                                globals()['_MK_POS_G'] = _posK
                                                                globals()['_MK_TIDS_G'] = token_ids
                                                        except Exception:
                                                            pass
                                                        try:
                                                            if os.environ.get('TABBY_LIB_MYPROBE', '1') == '1':
                                                                if not globals().get('_QUAL_CNT'):
                                                                    globals()['_QUAL_CNT'] = 0
                                                                globals()['_QUAL_CNT'] += 1
                                                                if globals()['_QUAL_CNT'] % 100 == 0 or globals()['_QUAL_CNT'] <= 2:
                                                                    _hitQ = _posK >= 0
                                                                    _inWin = _hitQ & (_posK >= _w0K2)
                                                                    _outWin = _hitQ & (_posK < _w0K2)
                                                                    _ringQ = self.p3r_ids
                                                                    _chQ = int(self.p3r_ch)
                                                                    _sameQ = -1
                                                                    try:
                                                                        _hq = _posK[_hitQ]
                                                                        _sq = (_hq // _chQ).clamp(0, _ringQ.shape[0] - 1)
                                                                        _cq = (_hq % _chQ).clamp(0, _ringQ.shape[1] - 1)
                                                                        _charR = _ringQ[_sq, _cq].to(torch.long)
                                                                        _curG = token_ids[0].to(torch.long)
                                                                        _qq9 = _w0K2 + _arange_c(int(_curG.numel()), device=_curG.device)
                                                                        _qsel = _qq9[_hitQ] if _hitQ.numel() == _qq9.numel() else None
                                                                        if _qsel is not None:
                                                                            _cInWin = _curG[_qsel - _w0K2] if bool((_qsel - _w0K2 < _curG.numel()).all()) else None
                                                                            if _cInWin is not None:
                                                                                _sameQ = int((_charR == _cInWin).sum())
                                                                                try:
                                                                                    _nxtR9 = _ringQ[(_hq // _chQ).clamp(0, _ringQ.shape[0] - 1), ((_hq + 1) % _chQ).clamp(0, _ringQ.shape[1] - 1)].to(torch.long)
                                                                                    _nxtT9 = _curG[(_qsel - _w0K2 + 1).clamp(0, _curG.numel() - 1)]
                                                                                    _copyOK9 = int((_nxtR9 == _nxtT9).sum())
                                                                                except Exception:
                                                                                    _copyOK9 = -1
                                                                    except Exception:
                                                                        _sameQ = -1
                                                                    print('[QUAL] #%d 命中=%d ｜ 窗内=%d 窗外=%d ｜ 同字=%d ｜ 抄对=%d ｜ win0=%d' % (globals()['_QUAL_CNT'], int(_hitQ.sum()), int(_inWin.sum()), int(_outWin.sum()), _sameQ, _copyOK9 if '_copyOK9' in dir() else -1, _w0K2), flush=True)
                                                        except Exception:
                                                            pass
                                                        try:
                                                            _ak_n = int(_accK.get('n', 0) or 0)
                                                            _ak_h = int(_accK.get('last', 0) or 0)
                                                            if not globals().get('_AK_CNT'):
                                                                globals()['_AK_CNT'] = 0
                                                            globals()['_AK_CNT'] += 1
                                                            if globals()['_AK_CNT'] % 100 == 0 or globals()['_AK_CNT'] <= 3:
                                                                if os.environ.get('TABBY_LIB_MYPROBE', '1') == '1':
                                                                    print('[MKHIT] #%d K=%s 命中=%d/%d(%.1f%%) 空值=%d' % (globals()['_AK_CNT'], _accK.get('K', '?'), _ak_h, _ak_n, 100.0 * _ak_h / max(1, _ak_n), _ak_n - _ak_h), flush=True)
                                                        except Exception:
                                                            pass
                                                        _accK['K'] = _kk
                                                        _accK['n'] = int(_posK.numel())
                                                except Exception as _eK:
                                                    if not globals().get('_KINDEP_ERR'):
                                                        globals()['_KINDEP_ERR'] = True
                                                        print('[KINDEP] err %r' % (_eK,), flush=True)
                                            if _Te <= _K + 1:
                                                continue
                                            _h5 = torch.zeros_like(_ie)
                                            for _kj5 in range(_K):
                                                _h5 = (_h5 * 1000003 + _ie.roll(_kj5, dims=0)) % 16777216
                                            _mpq = _P3R_G.get('mp_kg')
                                            if _mpq is not None:
                                                _p5 = _mpq[_h5 + (_K - _k1) * 16777216]
                                            else:
                                                _p5 = _P3R_G['last_pos_kg'].index_select(0, _h5)
                                            _s5 = _p5 // _ch5 - int(self.p3r_i0)
                                            _c5 = _p5 % _ch5 + 1
                                            _o5 = (_p5 >= 0) & (_s5 >= 0) & (_s5 < _ns5) & (_c5 < _ch5)
                                            _n5 = torch.full_like(_p5, -1)
                                            if bool(_o5.any()):
                                                _v5 = _ring5[_s5.clamp(0, max(_ns5 - 1, 0)).to(torch.long), _c5.clamp(0, _ch5 - 1).to(torch.long)]
                                                _n5 = torch.where(_o5, _v5, _n5)
                                            _nv5 = int((_n5 >= 0).sum())
                                            _L5 = min(int(_n5.numel()), int(_tv5.numel()))
                                            _pmin = int(os.environ.get('TABBY_LIB_RMK_PMIN', '4'))
                                            if _nv5 >= _pmin:
                                                _pv5 = float(((_n5[:_L5] == _tv5[:_L5]) & (_n5[:_L5] >= 0)).sum()) / max(1, int((_n5[:_L5] >= 0).sum()))
                                            else:
                                                _pv5 = 0.0
                                            _pem = globals().setdefault('_RMK_PEMA', {})
                                            _pv5 = 0.85 * _pem.get(_K, _pv5) + 0.15 * _pv5
                                            _pem[_K] = _pv5
                                            _pks[_K] = (_pv5, _nv5)
                                            if os.environ.get('TABBY_LIB14_LOGIT', '1') == '1':
                                                _pc6 = min(0.9, max(0.1, _pv5))
                                                _w6 = __import__('math').log(_pc6 / (1.0 - _pc6))
                                                _w6 = min(2.2, max(-2.2, _w6))
                                            else:
                                                _w6 = max(0.0, 2.0 * _pv5 - 1.0)
                                            _paths.append((_K, _n5, _w6))
                                            if _ft0 is not None:
                                                try:
                                                    _SEG['rmk_ms'] = _SEG.get('rmk_ms', 0.0) + (time.perf_counter() - _ft0) * 1000.0
                                                    _SEG['rmk_n'] = _SEG.get('rmk_n', 0) + 1
                                                except Exception:
                                                    pass
                                        _tw = sum((w for (_, _, w) in _paths))
                                        _sr = ' '.join(('%d:%.3f' % (k, _pks[k][0]) for k in sorted(_pks)))
                                        if _tw > 0:
                                            _Lv = min([int(n.numel()) for (_, n, _) in _paths] + [int(_ro_i.shape[1])])
                                            _acc = torch.zeros((_Lv, 50257), device=y.device, dtype=torch.float32)
                                            for (_K, _n5, _w5) in _paths:
                                                if _w5 <= 0:
                                                    continue
                                                _vv = _n5[:_Lv]
                                                _ok5 = _vv >= 0
                                                _acc.scatter_add_(1, _vv.clamp(min=0, max=50256).unsqueeze(-1), (_w5 * _ok5.to(torch.float32)).unsqueeze(-1))
                                            (_bw, _bi) = _acc.max(dim=1)
                                            _okf = _bw > 0
                                            _ro5 = _emb5.float()[_bi.clamp(min=0, max=_emb5.shape[0] - 1)]
                                            _ro_i[:, :_Lv] = torch.where(_okf.unsqueeze(-1), _ro5, _ro_i[:, :_Lv])
                                            pass
                                            globals()['_LIB14_PBAR'] = float(_tw) / max(1e-09, sum((1.0 for (_K2, _, _w2) in _paths if _w2 > 0)) or 1.0)
                                            try:
                                                if os.environ.get('TABBY_POOL_KV', '1') == '1':
                                                    _pkvk = int(os.environ.get('TABBY_POOL_KV_K', '16'))
                                                    _best = None
                                                    _bw6 = -1000000000.0
                                                    for (_K3, _n53, _w53) in _paths:
                                                        if _w53 <= _bw6:
                                                            continue
                                                        _ok53 = (_n53 >= 0) & (_n53 < 50257)
                                                        if not bool(_ok53.any()):
                                                            continue
                                                        _bw6 = _w53
                                                        _best = (_K3, _n53)
                                                    try:
                                                        if not globals().get('_PKVD_CNT'):
                                                            globals()['_PKVD_CNT'] = 0
                                                        globals()['_PKVD_CNT'] += 1
                                                        if globals()['_PKVD_CNT'] % 400 == 0:
                                                            if os.environ.get('TABBY_LIB_MYPROBE', '1') == '1':
                                                                print('[PKV-DIAG] #%d best=%s ring5=%s ns5=%s POOL_KV=%s' % (globals()['_PKVD_CNT'], _best is not None, _ring5 is not None, int(_ns5) if '_ns5' in dir() else -99, os.environ.get('TABBY_POOL_KV', '1')), flush=True)
                                                    except Exception:
                                                        pass
                                                    if _best is not None and _ring5 is not None and (_ns5 > 0):
                                                        _lib_ids = None
                                                        try:
                                                            _n5b = _best[1]
                                                            _p5b = None
                                                            try:
                                                                _lp5 = _P3R_G.get('last_pos_kg')
                                                                if _lp5 is not None and _h5 is not None:
                                                                    _p5b = _lp5.index_select(0, _h5)
                                                            except Exception:
                                                                _p5b = None
                                                            if _p5b is None and _ring5 is not None and (_ns5 > 0):
                                                                _p5b = torch.full_like(_n5b, int(_ns5) - 1)
                                                            if _p5b is not None and _ring5 is not None:
                                                                _p5i = _p5b.reshape(-1).to(torch.long).clamp(0, max(0, int(_ns5) - 1))
                                                                _pm16_on = os.environ.get('TABBY_LIB_PM16', '0') == '1'
                                                                if _pm16_on:
                                                                    _pm_base = int(os.environ.get('TABBY_LIB_PM16_K', '16'))
                                                                    _pm_w = _pm_base
                                                                    try:
                                                                        _e_pm = float(globals().get('_EM_LAST', _pm_base) or _pm_base)
                                                                        _e_ref = float(getattr(self, 'lib_ent_max', 1.0) or 1.0)
                                                                        _r_pm = min(2.0, max(0.5, _e_pm / max(1e-06, _e_ref)))
                                                                        _pm_w = int(round(_pm_base * _r_pm))
                                                                    except Exception:
                                                                        _pm_w = _pm_base
                                                                    _pm_w = max(4, min(int(os.environ.get('TABBY_LIB_PM16_MAX', '64')), _pm_w))
                                                                    if not globals().get('_PM16_SAID'):
                                                                        globals()['_PM16_SAID'] = True
                                                                        print('[LIBFIX#10] ±16 动态 KV 拼接已启用 base=%d max=%d（回退 TABBY_LIB_PM16=0）' % (_pm_base, _pm_w), flush=True)
                                                                else:
                                                                    _pm_w = _pkvk
                                                                _w5 = []
                                                                for _pp in _p5i[:16].tolist():
                                                                    _lo = max(0, int(_pp) - _pm_w)
                                                                    _hi = min(int(_ring5.numel()), int(_pp) + _pm_w + 1)
                                                                    if _hi > _lo:
                                                                        _w5.append(_ring5[_lo:_hi])
                                                                if _w5:
                                                                    _lib_ids = torch.cat(_w5)[:1024].to(torch.long)
                                                        except Exception:
                                                            _lib_ids = None
                                                        if _lib_ids is not None and int(_lib_ids.numel()) > 0:
                                                            globals()['_LIB_IDS_TMP'] = _lib_ids
                                                            _tgt6 = getattr(self, 'base', None)
                                                            _okset = False
                                                            for _mm6 in (self, _tgt6, getattr(self, 'mem', None)):
                                                                if _mm6 is not None and hasattr(_mm6, 'embed'):
                                                                    _mm6._lib_ids_cache = _lib_ids
                                                                    _okset = True
                                                            if not globals().get('_LIBIDS_SAID'):
                                                                globals()['_LIBIDS_SAID'] = True
                                                                print('[LIBIDS] 小窗=%d 写入=%s base=%s' % (int(_lib_ids.numel()), _okset, type(_tgt6).__name__), flush=True)
                                                            if not globals().get('_LIBIDS_SAID'):
                                                                globals()['_LIBIDS_SAID'] = True
                                                                pass
                                            except Exception as _lie6:
                                                if not globals().get('_LIBIDS_ERR'):
                                                    globals()['_LIBIDS_ERR'] = True
                                                    pass
                                            try:
                                                globals()['_NEW5_PMAX'] = max([_pks[_k3][0] for _k3 in _pks] or [0.0])
                                            except Exception:
                                                pass
                                            if os.environ.get('TABBY_LIB14_PLANE', '0') == '1':
                                                try:
                                                    _kb6 = int(os.environ.get('TABBY_LIB14_KW_BASE', '16'))
                                                    _pavg6 = float(globals().get('_LIB14_PBAR', 0.0))
                                                    _pk6 = int(round(_kb6 * (1.5 - min(1.0, max(0.0, _pavg6)))))
                                                    _pk6 = max(4, min(64, _pk6))
                                                    pass
                                                except Exception as _pl6:
                                                    pass
                                        else:
                                            pass
                                            _emsk = torch.zeros_like(_emsk)
                                except Exception as _re5:
                                    pass
                            if os.environ.get('TABBY_LIB_ROKG', '0') == '1':
                                try:
                                    _kgm_t = _P3R_G.get('posm_kg')
                                    _kg_t = _P3R_G.get('last_pos_kg')
                                    _emb3 = _P3R_G.get('emb', None)
                                    if _kg_t is not None and _emb3 is not None:
                                        _skN2 = int(_kg_t.numel())
                                        _it3 = _ie.to(torch.long).clamp(min=0, max=50256)
                                        _nkg = len(_hs) if locals().get('_hs', None) else 0
                                        _hk3 = torch.zeros_like(_it3)
                                        for _kj3 in range(max(1, _nkg)):
                                            _hk3 = (_hk3 * 1000003 + _it3.roll(_kj3, dims=0)) % _skN2
                                        _pos3 = _kg_t.index_select(0, _hk3)
                                        _pos3 = torch.where(_pos3 < 0, torch.full_like(_pos3, -1), _pos3)
                                        _sg3 = _pos3 // int(self.p3r_ch) - int(self.p3r_i0)
                                        _cl3 = _pos3 % int(self.p3r_ch) + 1
                                        _nseg3 = int(self.p3r_n)
                                        _ring3 = self.p3r_ids
                                        _ok3 = (_pos3 >= 0) & (_sg3 >= 0) & (_sg3 < _nseg3) & (_cl3 < int(self.p3r_ch))
                                        if bool(_ok3.any()) and _ring3 is not None:
                                            _v3 = _ring3[_sg3.clamp(0, max(_nseg3 - 1, 0)).to(torch.long), _cl3.clamp(0, int(self.p3r_ch) - 1).to(torch.long)]
                                            _nxt3 = torch.where(_ok3, _v3, torch.full_like(_v3, -1))
                                            _ro3 = _emb3.float()[_nxt3.clamp(min=0, max=_emb3.shape[0] - 1)]
                                            _L3 = min(int(_ro_i.shape[1]), int(_ro3.numel()))
                                            _ro_i[:, :_L3] = torch.where(_ok3[:_L3].unsqueeze(-1), _ro3[:_L3].unsqueeze(0), _ro_i[:, :_L3])
                                            pass
                                            if _kgm_t is not None and int(_kgm_t.shape[1]) > 1:
                                                try:
                                                    _C3 = int(_kgm_t.shape[1])
                                                    _vt = []
                                                    for _ci3 in range(_C3):
                                                        _pp = _kgm_t.index_select(0, _hk3)[:, _ci3] if False else _kgm_t[:, _ci3].index_select(0, _hk3)
                                                        _sg4 = _pp // int(self.p3r_ch) - int(self.p3r_i0)
                                                        _cl4 = _pp % int(self.p3r_ch) + 1
                                                        _ok4 = (_pp >= 0) & (_sg4 >= 0) & (_sg4 < _nseg3) & (_cl4 < int(self.p3r_ch))
                                                        _vv = torch.full_like(_pp, -1)
                                                        if bool(_ok4.any()):
                                                            _g4 = _ring3[_sg4.clamp(0, max(_nseg3 - 1, 0)).to(torch.long), _cl4.clamp(0, int(self.p3r_ch) - 1).to(torch.long)]
                                                            _vv = torch.where(_ok4, _g4, _vv)
                                                        _vt.append(_vv)
                                                    if _vt:
                                                        _st4 = torch.stack(_vt, dim=0)
                                                        _val4 = _st4 >= 0
                                                        _cnt4 = _val4.sum(dim=0)
                                                        _bst4 = torch.zeros_like(_st4[0])
                                                        _bn4 = torch.zeros_like(_st4[0], dtype=torch.float32)
                                                        for _si4 in range(_st4.shape[0]):
                                                            _e4 = (_st4 == _st4[_si4].unsqueeze(0)) & _val4 & _val4[_si4].unsqueeze(0)
                                                            _n4 = _e4.sum(dim=0).to(torch.float32)
                                                            _up4 = _n4 > _bn4
                                                            _bst4 = torch.where(_up4, _st4[_si4], _bst4)
                                                            _bn4 = torch.where(_up4, _n4, _bn4)
                                                        _vote_ok = (_cnt4 >= 2) & (_bst4 >= 0)
                                                        _ro3b = _emb3.float()[_bst4.clamp(min=0, max=_emb3.shape[0] - 1)]
                                                        _L4 = min(int(_ro_i.shape[1]), int(_ro3b.numel()))
                                                        _ro_i[:, :_L4] = torch.where(_vote_ok[:_L4].unsqueeze(-1), _ro3b[:_L4].unsqueeze(0), _ro_i[:, :_L4])
                                                        pass
                                                except Exception as _mve:
                                                    pass
                                            try:
                                                if token_ids is not None:
                                                    _tvn = token_ids[0, 1:1 + int(_it3.numel())]
                                                    if int(_tvn.numel()) >= int(_it3.numel()):
                                                        _hitn = ((_nxt3 == _tvn[:_nxt3.numel()]) & _ok3).sum()
                                                        _nn3 = int(_ok3.sum())
                                                        if _nn3 >= 8:
                                                            pass
                                            except Exception:
                                                pass
                                except Exception as _rke:
                                    pass
                            if os.environ.get('TABBY_LIB_ONLINEK', '0') == '1':
                                try:
                                    _tv2 = None
                                    if token_ids is not None and int(token_ids.shape[1]) > 1:
                                        _tv2 = token_ids[0, 1:1 + _Te]
                                    if _tv2 is not None and int(_tv2.numel()) >= _Te and (len(_nx) >= 2):
                                        _pk = {}
                                        for _ki in range(len(_nx)):
                                            _xi = _nx[_ki][:min(_nx[_ki].numel(), _Te)]
                                            _vi = _xi >= 0
                                            _ni = int(_vi.sum())
                                            if _ni >= 16:
                                                _pv4 = float(((_xi == _tv2[:int(_xi.numel())]) & _vi).sum()) / _ni
                                                _oem = globals().setdefault('_ONK_PEMA', {})
                                                _pv4 = 0.85 * _oem.get(_ki + 1, _pv4) + 0.15 * _pv4
                                                _oem[_ki + 1] = _pv4
                                                _pk[_ki + 1] = (_pv4, _ni)
                                        if _pk:
                                            _chosen = None
                                            for _kk2 in sorted(_pk.keys()):
                                                if _pk[_kk2][0] > 0.5:
                                                    _chosen = _kk2
                                                    break
                                            _srep = ' '.join(('%d:%.3f' % (k, _pk[k][0]) for k in sorted(_pk.keys())))
                                            pass
                                            if _chosen is not None and _chosen <= len(_nx):
                                                _xsel = _nx[_chosen - 1][:min(_nx[_chosen - 1].numel(), _Te)]
                                                _oksel = _xsel >= 0
                                                _emsk = _emsk & _oksel
                                            else:
                                                _emsk = torch.zeros_like(_emsk)
                                except Exception as _oke:
                                    pass
                            if os.environ.get('TABBY_LIB_MKRO', '0') == '1' and locals().get('_nx', None) is not None:
                                try:
                                    _embT = _P3R_G.get('emb', None)
                                    if _embT is not None and len(_nx) >= 2:
                                        _Ln = min([x.numel() for x in _nx] + [int(_ro_i.shape[1])])
                                        if _Ln >= 2:
                                            _st = torch.stack([x[:_Ln] for x in _nx], dim=0)
                                            _valid = _st >= 0
                                            _cntv = _valid.sum(dim=0)
                                            _best = torch.zeros_like(_st[0])
                                            _bestn = torch.zeros_like(_st[0], dtype=torch.float32)
                                            for _si in range(_st.shape[0]):
                                                _eq = (_st == _st[_si].unsqueeze(0)) & _valid & _valid[_si].unsqueeze(0)
                                                _n = _eq.sum(dim=0).to(torch.float32)
                                                _upd = _n > _bestn
                                                _best = torch.where(_upd, _st[_si], _best)
                                                _bestn = torch.where(_upd, _n, _bestn)
                                            _mkro_ok = (_cntv >= 2) & (_best >= 0)
                                            _ro_new = _embT.float()[_best.clamp(min=0, max=_embT.shape[0] - 1)]
                                            _ro_i[:, :_Ln] = torch.where(_mkro_ok.unsqueeze(-1), _ro_new, _ro_i[:, :_Ln])
                                            pass
                                        try:
                                            _tv = _ids_v[0, 1:1 + _Ln] if _ids_v is not None else None
                                            if _tv is not None and int(_tv.numel()) >= _Ln:
                                                _hit = ((_best == _tv[:_Ln]) & _mkro_ok).sum()
                                                _n2 = int(_mkro_ok.sum())
                                                if _n2 > 0:
                                                    pass
                                        except Exception:
                                            pass
                                except Exception as _mke:
                                    pass
                            _drp = float(os.environ.get('TABBY_LIB_DYNRARE', '0'))
                            if _drp > 0:
                                try:
                                    _qf = torch.bincount(_ie[:_Te].clamp(min=0, max=50256), minlength=50257).to(torch.float32)
                                    _tf2 = _qf[_ie[:_Te].clamp(min=0, max=50256)]
                                    _rthr = torch.quantile(_tf2, min(max(_drp / 100.0, 0.0), 1.0))
                                    _rare = _tf2 <= _rthr
                                    _emsk = _emsk & _rare
                                    pass
                                except Exception as _dre:
                                    pass
                            _lvk = int(os.environ.get('TABBY_LIB_LONGVER', '0'))
                            if _lvk > 1 and locals().get('_ecc_hit', None) is None:
                                try:
                                    _Te2 = _emsk.numel()
                                    _iq2 = torch.arange(_Te2, device=_ids_e.device)
                                    _vok = torch.zeros(_Te2, dtype=torch.bool, device=_ids_e.device)
                                    for _jj in range(1, _lvk):
                                        _qj = (_iq2 - _jj).clamp(min=0)
                                        _q_tok = _ie.gather(0, _qj)
                                        for _kk in range(len(_hs)):
                                            _ord2 = torch.argsort(_hs[_kk], stable=True)
                                            _sk2 = _hs[_kk][_ord2]
                                            _ng2 = torch.ones_like(_sk2, dtype=torch.bool)
                                            if _sk2.numel() > 1:
                                                _ng2[1:] = _sk2[1:] != _sk2[:-1]
                                            _ar2 = torch.arange(_sk2.numel(), device=_ids_e.device)
                                            _pr2 = torch.where(_ng2, torch.full_like(_ar2, -1), _ar2 - 1)
                                            _po2 = torch.full_like(_ar2, -1)
                                            _v2 = _pr2 >= 0
                                            _po2[_ord2[_v2]] = _ord2[_pr2[_v2]]
                                            _okv = (_po2 >= _jj) & (_po2 >= 0)
                                            if bool(_okv.any()):
                                                _p_tok = _ie.gather(0, (_po2 - _jj).clamp(min=0))
                                                _vok = _vok | _okv & (_p_tok == _q_tok)
                                        if _jj == 1:
                                            _vok = _vok
                                    _emsk = _emsk & _vok
                                    _P3R_G['longver'] = True
                                    pass
                                except Exception as _lve:
                                    pass
                            _Tfull = int(y.shape[1])
                            _gm2 = torch.ones(_Tfull, dtype=_gate.dtype if '_gate' in dir() else y.dtype, device=y.device)
                            _nset = min(_Tfull, int(_emsk.numel()))
                            _gm2[:_nset] = _emsk[:_nset].to(_gm2.dtype)
                            pass
                            _eck_ok = True
                            try:
                                if _ecc_key is not None:
                                    _P3R_G['ec_cache'] = {'key': _ecc_key, 'val': _gm2.detach()}
                            except Exception:
                                pass
                        else:
                            _eck_ok = False
                            pass
                    except Exception as _ece:
                        _eck_ok = False
                        pass
                if os.environ.get('TABBY_LIB_SESCONS', '0') == '1':
                    try:
                        _ids_s2 = token_ids if token_ids is not None else getattr(self, '_cur_ids', None)
                        _lp1 = _P3R_G.get('last_pos')
                        _lp2 = _P3R_G.get('last_pos2')
                        _ring = self.p3r_ids
                        (_nseg2, _sc2) = (int(self.p3r_n), int(self.p3r_ch))
                        if _ids_s2 is not None and _lp1 is not None and (_lp2 is not None) and (_ring is not None) and (_nseg2 > 0):
                            _T2 = min(y.shape[1], _ids_s2.shape[1] - 1)
                            _qt = _ids_s2[0, :_T2].to(torch.long)

                            def _rd_ring(_pos):
                                _sg = _pos // _sc2 - int(self.p3r_i0)
                                _cl = _pos % _sc2 + 1
                                _ok = (_pos >= 0) & (_sg >= 0) & (_sg < _nseg2) & (_cl < _sc2)
                                if os.environ.get('TABBY_OPT_RD', '1') == '1':
                                    try:
                                        _sgi = _sg.clamp(0, max(_nseg2 - 1, 0)).reshape(-1).to(torch.long)
                                        _cli = _cl.clamp(0, _sc2 - 1).reshape(-1).to(torch.long)
                                        _v = _ring[_sgi, _cli].to(torch.long).reshape(-1)
                                        return torch.where(_ok, _v, torch.full_like(_pos, -1))
                                    except Exception:
                                        pass
                                _out = torch.full_like(_pos, -1)
                                if bool(_ok.any()):
                                    try:
                                        _r = _ring[_sg.clamp(0, max(_nseg2 - 1, 0)).reshape(-1).to(torch.long)]
                                        _v = _r.to(torch.long).gather(1, _cl.clamp(0, _sc2 - 1).reshape(-1, 1).to(torch.long)).reshape(-1)
                                        _out = torch.where(_ok, _v, _out)
                                    except Exception:
                                        pass
                                return _out
                            _p1 = _lp1.index_select(0, _qt.clamp(0, _lp1.numel() - 1))
                            _p2 = _lp2.index_select(0, _qt.clamp(0, _lp2.numel() - 1))
                            _n1 = _rd_ring(_p1)
                            _n2 = _rd_ring(_p2)
                            _okb = (_n1 >= 0) & (_n2 >= 0)
                            _ag = ((_n1 == _n2) & _okb).to(torch.float32)
                            _cn = _okb.to(torch.float32)
                            _cs2 = torch.where(_cn > 0, _ag / _cn.clamp(min=1), torch.zeros_like(_ag))
                            _pct2 = float(os.environ.get('TABBY_LIB_SESCONS_PCT', '70'))
                            _thr2 = torch.quantile(_cs2[_cn > 0], min(max(_pct2 / 100.0, 0.0), 1.0)) if bool((_cn > 0).any()) else torch.tensor(1.0, device=y.device)
                            _msk2 = (_cn > 0) & (_cs2 >= _thr2)
                            _sv = [float(_cs2[_cn > 0].mean()) if bool((_cn > 0).any()) else 0.0, float(_msk2.float().mean()), float(_cn.mean())]
                            pass
                            _P3R_G['sescons_vec'] = _msk2.detach()
                        else:
                            pass
                    except Exception as _se2:
                        pass
                _vn = int(os.environ.get('TABBY_LIB_VOTE', '0'))
                if _vn > 0:
                    try:
                        _ids_v = token_ids if token_ids is not None else getattr(self, '_cur_ids', None)
                        _lpv1 = _P3R_G.get('last_pos')
                        _lpv2 = _P3R_G.get('last_pos2')
                        _ringv = self.p3r_ids
                        (_nsv, _scv) = (int(self.p3r_n), int(self.p3r_ch))
                        if _ids_v is not None and _lpv1 is not None and (_lpv2 is not None) and (_ringv is not None) and (_nsv > 0):
                            _Tv = min(y.shape[1], _ids_v.shape[1] - 1)
                            _qtv = _ids_v[0, :_Tv].to(torch.long)
                            _p1v = _lpv1.index_select(0, _qtv.clamp(0, _lpv1.numel() - 1))
                            _p2v = _lpv2.index_select(0, _qtv.clamp(0, _lpv2.numel() - 1))

                            def _rdv(_pos):
                                _sg = _pos // _scv - int(self.p3r_i0)
                                _cl = _pos % _scv + 1
                                _ok = (_pos >= 0) & (_sg >= 0) & (_sg < _nsv) & (_cl < _scv)
                                _out = torch.full_like(_pos, -1)
                                if bool(_ok.any()):
                                    try:
                                        _r = _ringv[_sg.clamp(0, max(_nsv - 1, 0)).reshape(-1).to(torch.long)]
                                        _v = _r.to(torch.long).gather(1, _cl.clamp(0, _scv - 1).reshape(-1, 1).to(torch.long)).reshape(-1)
                                        _out = torch.where(_ok, _v, _out)
                                    except Exception:
                                        pass
                                return _out
                            _n1v = _rdv(_p1v)
                            _n2v = _rdv(_p2v)
                            _both = (_n1v >= 0) & (_n2v >= 0)
                            _agree = _both & (_n1v == _n2v)
                            _vote_ok = _agree if _vn >= 2 else _both
                            _vv = torch.ones(_Tv, dtype=y.dtype, device=y.device)
                            _vv[:min(_Tv, _vote_ok.numel())] = _vote_ok[:min(_Tv, _vote_ok.numel())].to(y.dtype)
                            pass
                            _P3R_G['vote_vec'] = _vv
                        else:
                            pass
                    except Exception as _ve:
                        pass
                _fmul_e = None
                _vvec = _P3R_G.get('vote_vec', None)
                if _vn > 0 and _vvec is not None:
                    _fmul_e = _vvec
                if _eck > 0 and _ecc_hit is not None:
                    _fmul_e = _ecc_hit
                    pass
                elif _eck > 0 and locals().get('_eck_ok', False):
                    _fmul_e = _gm2
                if os.environ.get('TABBY_LIB14_GADAPT', '1') == '1':
                    try:
                        _pbar6 = float(globals().get('_LIB14_PBAR', 0.0) or 0.0)
                        if _pbar6 <= 0.0:
                            pass
                        if _pbar6 >= 0.0:
                            _gs6 = max(0.0, 2.0 * _pbar6 - 1.0)
                            _g_i = _g_i * min(2.0, max(0.2, _gs6 * 4.0))
                            pass
                    except Exception:
                        pass
                if os.environ.get('TABBY_LIB14_K', '1') == '1':
                    try:
                        _kmin6 = int(os.environ.get('TABBY_LIB14_KMIN', '4'))
                        _kmax6 = int(os.environ.get('TABBY_LIB14_KMAX', '8'))
                        _stp6 = float(_P3R_G.get('k5_step', 0) or 0)
                        _fr6 = min(1.0, max(0.0, __import__('math').log10(1.0 + _stp6 / 2000.0) / 1.2))
                        _kdyn = int(round(_kmin6 + (_kmax6 - _kmin6) * _fr6))
                        _kprev = int(globals().get('_LIB14_K', _kmin6))
                        _know = max(_kprev, _kdyn)
                        globals()['_LIB14_K'] = _know
                        pass
                    except Exception as _ke6:
                        pass
                if os.environ.get('TABBY_NEW5', '1') == '1':
                    try:
                        _pmax5 = float(globals().get('_NEW5_PMAX', 0.0) or 0.0)
                        _nn5 = int(globals().get('_NEW5_NOCAND', 0))
                        if _pmax5 <= 0.0:
                            _nn5 += 1
                            globals()['_NEW5_NOCAND'] = _nn5
                            pass
                        _h5 = float(globals().get('_NEW5_H', 0.0) or 0.0)
                        _hard5 = _pmax5 < 0.5
                        if _hard5:
                            _nc5 = int(globals().get('_NEW5_HARD_N', 0)) + 1
                            globals()['_NEW5_HARD_N'] = _nc5
                            _kcap5 = int(os.environ.get('TABBY_NEW5_KCAP', '8'))
                            _kcur5 = int(globals().get('_LIB14_K', 4))
                            if _kcur5 < _kcap5:
                                globals()['_LIB14_K'] = _kcur5 + 1
                            pass
                            _w5 = float(os.environ.get('TABBY_NEW5_W', '1.5'))
                            _w5 = min(1.5, max(1.0, _w5))
                            globals()['_NEW5_LW'] = _w5
                        else:
                            globals()['_NEW5_LW'] = 1.0
                            if _pmax5 >= 0.5:
                                globals()['_LIB14_K'] = int(os.environ.get('TABBY_LIB14_KMIN', '4'))
                    except Exception as _n5e:
                        pass
                try:
                    if os.environ.get('TABBY_POOL_KV', '1') == '1' and token_ids is not None:
                        _pkvk7 = int(os.environ.get('TABBY_POOL_KV_K', '16'))
                        if os.environ.get('TABBY_DYNK', '1') == '1':
                            try:
                                _pr7 = globals().get('_LIB14_PBAR')
                                _khi7 = int(os.environ.get('TABBY_POOL_KV_K_HI', '32'))
                                _klo7 = int(os.environ.get('TABBY_POOL_KV_K_LO', '8'))
                                _khi7 = max(_klo7, _khi7)
                                if _pr7 is None:
                                    _pkvk7 = int(os.environ.get('TABBY_POOL_KV_K', '16'))
                                else:
                                    _pbar7 = min(max(float(_pr7), 0.0), 1.0)
                                    _pkvk7 = int(round(_klo7 + (_khi7 - _klo7) * (1.0 - _pbar7)))
                                if not globals().get('_DYNK_SAID'):
                                    globals()['_DYNK_SAID'] = True
                                    print('[DYNK] 动态±K 已启用：p=%.4f ⇒ K=%d（区间 %d..%d）' % (_pbar7, _pkvk7, _klo7, _khi7), flush=True)
                            except Exception:
                                pass
                        _ti7 = token_ids[0]
                        _n7 = int(_ti7.numel())
                        if _n7 > 2 * _pkvk7 + 1:
                            _c7 = 0
                            _gotreal7 = False
                            if os.environ.get('TABBY_REALIDS', '1') == '1':
                                try:
                                    _ring7 = self.p3r_ids
                                    _flat7 = _ring7.reshape(-1) if _ring7 is not None else None
                                    _treeOnly44 = os.environ.get('TABBY_LIB_TREEONLY', '0') == '1'
                                    if _treeOnly44:
                                        try:
                                            _sl44 = getattr(self, '_sel_leaf_last', None)
                                            if _sl44 is not None and _flat7 is not None:
                                                _ch44 = int(getattr(self, 'p3r_ch', 256) or 256)
                                                _segs44 = _sl44[:, -1, :, :, 0].reshape(-1).tolist()
                                                _ws44 = []
                                                for _s44 in _segs44[:8]:
                                                    _s44 = int(_s44)
                                                    _a44 = max(0, _s44 * _ch44 - _pkvk7)
                                                    _b44 = min(int(_flat7.numel()), _s44 * _ch44 + _ch44)
                                                    if _b44 > _a44:
                                                        _ws44.append(_flat7[_a44:_b44])
                                                if _ws44:
                                                    _lib_ids7 = torch.cat(_ws44)[:1024].to(_ti7.device).to(_ti7.dtype)
                                                    _gotreal7 = True
                                        except Exception:
                                            pass
                                    _mp7 = globals().get('_MP_KG')
                                    _lp7 = None
                                    try:
                                        _pa7 = globals().get('_MK_POS_G') if os.environ.get('TABBY_LIB_WIRE_KV', '0') == '1' else None
                                        if _pa7 is None:
                                            _pa7 = globals().get('_PTR_ABS_G')
                                        if _pa7 is None:
                                            _pa7 = globals().get('_PTR_ABS_G')
                                        if _pa7 is None:
                                            raise RuntimeError('no _PTR_ABS_G')
                                        _pv7 = _pa7.reshape(-1)
                                        _nring7a = int(_ring7.shape[0]) if _ring7 is not None else 0
                                        _ok7a = _pv7 >= 0
                                        if _nring7a > 0:
                                            _ok7a = _ok7a & (_pv7 < _nring7a)
                                        _hits7 = _pv7[_ok7a]
                                        globals().setdefault('_E109', [0, 0, 0, 0])
                                        _E109[0] += 1
                                        try:
                                            if _P3R_G.get('emb') is not None:
                                                _E109[1] += 1
                                            if _P3R_G.get('last_pos') is not None:
                                                _E109[2] += 1
                                            if int(getattr(self, 'p3r_n', 0) or 0) > 0:
                                                _E109[3] += 1
                                        except Exception:
                                            pass
                                        if _E109[0] % 400 == 0 and os.environ.get('TABBY_E109', '1') == '1':
                                            print('[E109] 进入=%d 次｜emb=%d｜lp=%d｜cur>0=%d' % tuple(_E109), flush=True)
                                        _flat7 = _ring7.reshape(-1) if _ring7 is not None else None
                                        try:
                                            import local_softmax as _LS106
                                            _emb106 = _P3R_G.get('emb', None)
                                            _lp106 = _P3R_G.get('last_pos', None)
                                            _q106 = token_ids[0].to(torch.long) if token_ids is not None else None
                                            _cur106 = int(getattr(self, 'p3r_n', 0) or 0) * int(getattr(self, 'p3r_ch', 256) or 256)
                                            if _emb106 is not None and _lp106 is not None and (_q106 is not None) and (_flat7 is not None) and (_cur106 > 1):
                                                globals().setdefault('_Q108', [0, 0, 0])
                                                _T106 = int(_q106.numel())
                                                _gate106 = torch.zeros(_T106, dtype=torch.bool, device=_q106.device)
                                                _g106 = gmask if 'gmask' in dir() else None
                                                if _g106 is not None:
                                                    _gf = _g106.reshape(-1)
                                                    _n106 = min(int(_gf.numel()), _T106)
                                                    _gate106[:_n106] = _gf[:_n106].abs() > 0
                                                if not bool(_gate106.any()):
                                                    _gate106[:] = True
                                                _qi = _q106.clamp(0, int(_lp106.numel()) - 1)
                                                _p106 = _lp106[_qi].to(torch.long)
                                                _lp2_106 = _P3R_G.get('last_pos2')
                                                _lim106a = min(int(_flat7.numel()) - 1, _cur106 - 1)
                                                _need2 = (_p106 < 0) | (_p106 >= _lim106a)
                                                if _lp2_106 is not None and bool(_need2.any()):
                                                    _p2 = _lp2_106[_qi].to(torch.long)
                                                    _ok2 = (_p2 >= 0) & (_p2 < _lim106a)
                                                    _p106 = torch.where(_need2 & _ok2, _p2, _p106)
                                                _lim106 = min(int(_flat7.numel()) - 1, _cur106 - 1)
                                                _ok106 = _gate106 & (_p106 >= 0) & (_p106 < _lim106)
                                                _k106 = torch.where(_ok106, _p106 + 1, torch.zeros_like(_p106))
                                                _a106 = torch.where(_ok106, _flat7[_k106].to(torch.long), torch.zeros_like(_p106))
                                                globals().setdefault('_D110', [0, 0, 0, 0, 0])
                                                _D110[0] += 1
                                                _D110[1] += int(_gate106.sum())
                                                _D110[2] += int((_p106 >= 0).sum())
                                                _D110[3] += int((_p106 < _lim106).sum())
                                                _D110[4] += int(_ok106.sum())
                                                if _D110[0] % 200 == 0 and os.environ.get('TABBY_D110', '1') == '1':
                                                    print('[D110] 调用=%d｜均门开=%.0f｜均p>=0=%.0f｜均p<lim=%.0f｜均ok=%.0f｜lim=%d' % (_D110[0], _D110[1] / max(1, _D110[0]), _D110[2] / max(1, _D110[0]), _D110[3] / max(1, _D110[0]), _D110[4] / max(1, _D110[0]), int(_lim106)), flush=True)
                                                if bool(_ok106.any()):
                                                    _e106 = _emb106(_a106)
                                                    _LS106._PLANE_KV[0] = (_e106.unsqueeze(0), _e106.unsqueeze(0), _ok106)
                                                    try:
                                                        if _LS106.__dict__.get('_RING_WIN_G') is not None:
                                                            _rk106 = _e106.unsqueeze(0)
                                                            if _rk106.shape[-1] == 768 and _rk106.shape[1] >= 64:
                                                                _LS106._RING_WIN_G[0] = _rk106[0]
                                                    except Exception:
                                                        pass
                                                    _Q108[0] += 1
                                                    _Q108[1] += int(_gate106.sum())
                                                    _Q108[2] += int(_ok106.sum())
                                                    if _Q108[0] % 600 == 0 and os.environ.get('TABBY_Q108', '1') == '1':
                                                        print('[Q108] 调用=%d 次｜门开合计=%d｜真查出答案=%d｜均门开=%.0f/层｜均查出=%.0f/层' % (_Q108[0], _Q108[1], _Q108[2], _Q108[1] / max(1, _Q108[0]), _Q108[2] / max(1, _Q108[0])), flush=True)
                                        except Exception:
                                            _flat7 = None
                                        if int(_hits7.numel()) > 0:
                                            _hitpos7 = int(_hits7[-1].item())
                                            _N7 = int(os.environ.get('TABBY_POOL_KV_N', '8'))
                                            _TOT7 = int(os.environ.get('TABBY_POOL_KV_TOTAL', '528'))
                                            _per7 = max(4, _TOT7 // max(1, _N7))
                                            _pkvk7 = min(_pkvk7, max(2, (_per7 - 1) // 2))
                                            if _N7 > 1:
                                                try:
                                                    _uniq7 = torch.unique(_hits7[-_N7 * 4:])
                                                    _uniq7 = _uniq7[-_N7:]
                                                    _ws7 = []
                                                    for _hp9 in _uniq7.tolist():
                                                        _ch9 = int(getattr(self, 'p3r_ch', 256) or 256)
                                                        _seg9 = int(_hp9) // _ch9
                                                        _col9 = int(_hp9) % _ch9
                                                        _c9a = max(0, _col9 - _pkvk7)
                                                        _c9b = min(_ch9, _col9 + _pkvk7 + 1)
                                                        if _c9b > _c9a and 0 <= _seg9 < int(_ring7.shape[0]):
                                                            _ws7.append(_flat7[max(0, int(_hp9) - _pkvk7):min(int(_flat7.numel()), int(_hp9) + _pkvk7 + 1)])
                                                        _lib_ids7 = torch.cat(_ws7)[:2048]
                                                        _gotreal7 = True
                                                        if not globals().get('_N7_SAID'):
                                                            globals()['_N7_SAID'] = True
                                                            print('[LIBFIX#34] KV 用多K 多路拼接：%d 路 × %d = %d token（回退 TABBY_POOL_KV_N=1）' % (len(_ws7), _pkvk7 * 2 + 1, int(_lib_ids7.numel())), flush=True)
                                                except Exception:
                                                    pass
                                            else:
                                                pass
                                            _lo7b = max(0, _hitpos7 - _pkvk7)
                                            _hi7b = min(_nring7a, _hitpos7 + _pkvk7 + 1)
                                            if _hi7b > _lo7b:
                                                _sg9a = _hitpos7 // _ch9
                                                _cl9a = _hitpos7 % _ch9
                                                _ca9 = max(0, _cl9a - _pkvk7)
                                                _cb9 = min(_ch9, _cl9a + _pkvk7 + 1)
                                                _N9b = int(os.environ.get('TABBY_POOL_KV_N', '8'))
                                                if _N9b > 1 and _flat7 is not None:
                                                    _uq9 = torch.unique(_hits7[-_N9b * 4:])[-_N9b:]
                                                    _ws9 = []
                                                    for _h9 in _uq9.tolist():
                                                        _a9 = max(0, int(_h9) - _pkvk7)
                                                        _b9 = min(int(_flat7.numel()), int(_h9) + _pkvk7 + 1)
                                                        if _b9 > _a9:
                                                            _ws9.append(_flat7[_a9:_b9])
                                                    _eot9 = int(os.environ.get('TABBY_LIB_EOT', '50256'))
                                                    _cut9 = []
                                                    for _w9 in _ws9:
                                                        _hitE = (_w9 == _eot9).nonzero()
                                                        _cut9.append(_w9[:_hitE[0].item()] if _hitE.numel() > 0 else _w9)
                                                    _SEL9 = int(os.environ.get('TABBY_POOL_KV_SEL', '0'))
                                                    if _SEL9 > 0 and len(_cut9) > _SEL9:
                                                        _segs9 = [int(h) // _ch9 for h in _uq9.tolist()]
                                                        from collections import Counter as _C9
                                                        _cnt9 = _C9(_segs9)
                                                        _sc9 = [(_cnt9[s], s, j) for (j, s) in enumerate(_segs9)]
                                                        _sc9.sort(reverse=True)
                                                        _keep9 = sorted([j for (_, _, j) in _sc9[:_SEL9]])
                                                        _cut9 = [_cut9[j] for j in _keep9]
                                                        if not globals().get('_SEL9_SAID'):
                                                            globals()['_SEL9_SAID'] = True
                                                            print('[LIBFIX#43] 打分择优已启用：%d 路 ⇒ 保留 %d 路（按段一致性｜回退 TABBY_POOL_KV_SEL=0）' % (len(_ws9), _SEL9), flush=True)
                                                            _lib_ids7 = torch.cat(_cut9).to(_ti7.device).to(_ti7.dtype) if _cut9 else _flat7[max(0, _hitpos7 - _pkvk7):min(int(_flat7.numel()), _hitpos7 + _pkvk7 + 1)].clone().to(_ti7.device).to(_ti7.dtype)
                                                else:
                                                    _lib_ids7 = _flat7[max(0, _hitpos7 - _pkvk7):min(int(_flat7.numel()), _hitpos7 + _pkvk7 + 1)].clone().to(_ti7.device).to(_ti7.dtype)
                                                _gotreal7 = True
                                                if not globals().get('_R4_SAID'):
                                                    globals()['_R4_SAID'] = True
                                                    print('[REALIDS4] 命中位置=%d 取[%d,%d)=%d 个' % (_hitpos7, _lo7b, _hi7b, _hi7b - _lo7b), flush=True)
                                    except Exception as _e7b:
                                        if not globals().get('_R4_ERR'):
                                            globals()['_R4_ERR'] = True
                                            print('[REALIDS4] err %r' % (_e7b,), flush=True)
                                    if _ring7 is not None and _lp7 is not None and (int(_ring7.numel()) > 0):
                                        _rr7 = _lp7.reshape(-1)
                                        _hit7 = _rr7[_rr7 >= 0]
                                        if int(_hit7.numel()) > 0:
                                            _p0 = int(_hit7[-1].item())
                                            _nring7 = int(_ring7.shape[0])
                                            _lo7 = max(0, _p0 - _pkvk7)
                                            _hi7 = min(_nring7, _p0 + _pkvk7 + 1)
                                            if _hi7 > _lo7:
                                                _sg9b = _p0 // _ch9
                                                _cl9b = _p0 % _ch9
                                                _ca9b = max(0, _cl9b - _pkvk7)
                                                _cb9b = min(_ch9, _cl9b + _pkvk7 + 1)
                                                _N9c = int(os.environ.get('TABBY_POOL_KV_N', '8'))
                                                _eot9c = int(os.environ.get('TABBY_LIB_EOT', '50256'))
                                                if _N9c > 1 and _flat7 is not None:
                                                    _uq9c = torch.unique(_hit7[-_N9c * 4:])[-_N9c:]
                                                    _ws9c = []
                                                    for _h9c in _uq9c.tolist():
                                                        _a9c = max(0, int(_h9c) - _pkvk7)
                                                        _b9c = min(int(_flat7.numel()), int(_h9c) + _pkvk7 + 1)
                                                        if _b9c > _a9c:
                                                            _w9c = _flat7[_a9c:_b9c]
                                                            _hE9 = (_w9c == _eot9c).nonzero()
                                                            _ws9c.append(_w9c[:_hE9[0].item()] if _hE9.numel() > 0 else _w9c)
                                                    _lib_ids7 = torch.cat(_ws9c).to(_ti7.device).to(_ti7.dtype) if _ws9c else _flat7[max(0, _p0 - _pkvk7):min(int(_flat7.numel()), _p0 + _pkvk7 + 1)].to(_ti7.device).to(_ti7.dtype)
                                                else:
                                                    _lib_ids7 = _flat7[max(0, _p0 - _pkvk7):min(int(_flat7.numel()), _p0 + _pkvk7 + 1)].to(_ti7.device).to(_ti7.dtype)
                                                _gotreal7 = True
                                except Exception:
                                    pass
                            if os.environ.get('TABBY_LIB_P1ONLY', '1') == '1' and _flat7 is not None and _gotreal7:
                                try:
                                    _uq47 = torch.unique(_hits7[-32:])[-8:] if int(_hits7.numel()) > 0 else None
                                    _cur47 = int(getattr(self, 'p3r_n', 0) or 0) * int(getattr(self, 'p3r_ch', 256) or 256)
                                    if _uq47 is not None and int(_uq47.numel()) > 0:
                                        _uq47 = _uq47[_uq47 < _cur47 - 1]
                                    if _uq47 is not None and int(_uq47.numel()) > 0:
                                        _p1 = []
                                        for _h47 in _uq47.tolist():
                                            _k47 = int(_h47) + 1
                                            if 0 <= _k47 < int(_flat7.numel()):
                                                _p1.append(_flat7[_k47])
                                        if _p1:
                                            _lib_ids7 = torch.stack(_p1).to(_ti7.device).to(_ti7.dtype)
                                            if not globals().get('_P1_SAID'):
                                                globals()['_P1_SAID'] = True
                                                print('[LIBFIX#47] 按原始设计：拼p+1 tokenid(答案) %d 路（回退 TABBY_LIB_P1ONLY=0）' % len(_p1), flush=True)
                                except Exception:
                                    pass
                            if _gotreal7 and _lib_ids7 is not None:
                                _nn7 = int(_lib_ids7.numel())
                                _N7b = int(os.environ.get('TABBY_POOL_KV_N', '8'))
                                _want7 = _nn7 if os.environ.get('TABBY_LIB_P1ONLY', '1') == '1' else 2 * _pkvk7 + 1 if _N7b <= 1 else max(2 * _pkvk7 + 1, _nn7)
                                globals()['_WANT7_LAST'] = int(_want7)
                                if _nn7 > _want7:
                                    _st7 = max(0, (_nn7 - _want7) // 2)
                                    _lib_ids7 = _lib_ids7.reshape(-1)[_st7:_st7 + _want7]
                                    if not globals().get('_TRIM_SAID'):
                                        globals()['_TRIM_SAID'] = True
                                        print('[REALIDS3] 从 %d 剪到 %d' % (_nn7, _want7), flush=True)
                            _want7 = int(globals().get('_WANT7_LAST', 2 * 16 + 1))
                            if not _gotreal7 or _lib_ids7 is None or (int(_lib_ids7.numel()) != _want7 and os.environ.get('TABBY_LIB_P1ONLY', '1') != '1'):
                                _lib_ids7 = (_ti7[:1, :_want7].reshape(-1) if _ti7.dim() > 1 else _ti7[:_want7]).clone()
                            if not globals().get('_REALIDS_SAID'):
                                globals()['_REALIDS_SAID'] = True
                                print('[REALIDS] 用%s作资料' % ('真召回位置' if _gotreal7 else '窗口开头(回退)'), flush=True)
                            _okid7 = (_lib_ids7 >= 0) & (_lib_ids7 < 50257)
                            if not bool(_okid7.all()):
                                _bad7 = 0
                                _lib_ids7 = _lib_ids7.clamp(min=0, max=50256)
                                if not globals().get('_IDG_SAID'):
                                    globals()['_IDG_SAID'] = True
                                    print('[IDGUARD] 越界 id %d 个 ⇒ 已 clamp' % _bad7, flush=True)
                            _ok7 = False
                            try:
                                import local_softmax as _LS7
                                if os.environ.get('TABBY_LIB_NULLSAFE', '1') == '1' and (not _gotreal7):
                                    try:
                                        _LS7._LIB_IDS_G[0] = None
                                        _LS7._LIB_EMB_G[0] = None
                                        _LS7._PLANE_KV[0] = None
                                    except Exception:
                                        pass
                                    if not globals().get('_NS28_SAID'):
                                        globals()['_NS28_SAID'] = True
                                        print('[LIBFIX#28] 空值零伤害已启用（无召回 ⇒ 不拼 KV｜回退 TABBY_LIB_NULLSAFE=0）', flush=True)
                                else:
                                    try:
                                        if os.environ.get('TABBY_LIB_P1ONLY', '1') == '1' and _flat7 is not None and (token_ids is not None):
                                            _q115 = token_ids[0].to(torch.long)
                                            _cur115 = int(getattr(self, 'p3r_n', 0) or 0) * int(getattr(self, 'p3r_ch', 256) or 256)
                                            _lp115 = _P3R_G.get('last_pos')
                                            if _lp115 is not None and _cur115 > 1:
                                                _p115 = _lp115[_q115.clamp(0, int(_lp115.numel()) - 1)].to(torch.long)
                                                _lim115 = min(int(_flat7.numel()) - 1, _cur115 - 1)
                                                _ok115 = (_p115 >= 0) & (_p115 < _lim115)
                                                _k115 = torch.where(_ok115, _p115 + 1, torch.zeros_like(_p115))
                                                _a115 = torch.where(_ok115, _flat7[_k115].to(torch.long), torch.zeros_like(_p115))
                                                if bool(_ok115.any()):
                                                    if str(os.environ.get('TABBY_LIB_FULLSP', '0')) == '1':
                                                        _fs_ok = _ok115.reshape(-1)
                                                        _lib_ids7 = _a115.reshape(-1)[_fs_ok]
                                                        _fs_ar = torch.arange(int(_ok115.shape[-1]), device=_ok115.device).reshape(1, -1).expand_as(_ok115)
                                                        globals()['_LIB_FULLSP_POS'] = _fs_ar.reshape(-1)[_fs_ok]
                                                        globals()['_LIB_FULLSP_N'] = int(_fs_ok.sum())
                                                    else:
                                                        _lib_ids7 = _a115[_ok115][:8]
                                                    if not globals().get('_P115_SAID'):
                                                        globals()['_P115_SAID'] = True
                                                        print('[LIBFIX#115] KV=8 路各 1 个 p+1（设计如此）', flush=True)
                                    except Exception:
                                        pass
                                    _LS7._LIB_IDS_G[0] = _lib_ids7
                                    try:
                                        _em114 = _P3R_G.get('emb', None)
                                        if _em114 is not None and _lib_ids7 is not None and (int(_lib_ids7.numel()) > 0):
                                            _LS7._LIB_EMB_G[0] = _em114(_lib_ids7.reshape(1, -1).to(_lib_ids7.device)).detach()
                                        else:
                                            _LS7._LIB_EMB_G[0] = None
                                    except Exception:
                                        pass
                                    try:
                                        if os.environ.get('TABBY_LIB_MYPROBE', '1') == '1':
                                            if not globals().get('_PRC_CNT'):
                                                globals()['_PRC_CNT'] = 0
                                            globals()['_PRC_CNT'] += 1
                                            if globals()['_PRC_CNT'] <= 3 or globals()['_PRC_CNT'] % 300 == 0:
                                                print('[PRC] #%d pkvk7=%d want7=%d gotreal=%s len=%d N7=%s' % (globals()['_PRC_CNT'], int(_pkvk7), int(_want7), _gotreal7, int(_lib_ids7.numel()) if _lib_ids7 is not None else -1, os.environ.get('TABBY_POOL_KV_N', '8')), flush=True)
                                    except Exception:
                                        pass
                                    try:
                                        if os.environ.get('TABBY_LIB_MYPROBE', '1') == '1':
                                            if not globals().get('_KVQ_CNT'):
                                                globals()['_KVQ_CNT'] = 0
                                            globals()['_KVQ_CNT'] += 1
                                            if globals()['_KVQ_CNT'] % 100 == 0 or globals()['_KVQ_CNT'] <= 2:
                                                _KVi = _lib_ids7.reshape(-1).to(torch.long)
                                                _truth = _ti7[1:1 + _KVi.numel()] if _ti7.numel() > _KVi.numel() else None
                                                _nOk = -1
                                                if _truth is not None and _truth.numel() == _KVi.numel():
                                                    _nOk = int((_KVi == _truth).sum())
                                                print('[KVQ] #%d KV长度=%d ｜ 与真值同位置相同=%d ｜ gotreal=%s' % (globals()['_KVQ_CNT'], int(_KVi.numel()), _nOk, _gotreal7), flush=True)
                                    except Exception:
                                        pass
                                _ok7 = True
                            except Exception:
                                pass
                            if not globals().get('_LIBIDS3_SAID'):
                                globals()['_LIBIDS3_SAID'] = True
                                print('[LIBIDS3] 小窗=%d 写入=%s' % (int(_lib_ids7.numel()), _ok7), flush=True)
                except Exception as _li7e:
                    if not globals().get('_LIBIDS3_ERR'):
                        globals()['_LIBIDS3_ERR'] = True
                        print('[LIBIDS3] err %r' % (_li7e,), flush=True)
                if os.environ.get('TABBY_FINE') == '1':
                    try:
                        _rn7 = int(_SEG.get('ro_n', 0)) + 1
                        _SEG['ro_n'] = _rn7
                        if os.environ.get('_ROT0_SET') == '1':
                            pass
                        if _rn7 % 20 == 0:
                            print('[ROT] 步%d seg=%s' % (_rn7, {k: round(v, 1) for (k, v) in _SEG.items() if k.endswith('_ms')}), flush=True)
                    except Exception:
                        pass
                out = y + _g_i * _nfill_mask * (_fmul_e.unsqueeze(-1) if _fmul_e is not None else 1.0) * (_ro_i - y)
                if os.environ.get('TABBY_FINE') == '1':
                    try:
                        _fn7 = int(_SEG.get('fine_n', 0)) + 1
                        _SEG['fine_n'] = _fn7
                        if _fn7 % 20 == 0:
                            print('[FINE] 步%d rmk=%.0fms(n=%d) seg=%s' % (_fn7, float(_SEG.get('rmk_ms', 0.0)), int(_SEG.get('rmk_n', 0)), {k: round(v, 1) for (k, v) in _SEG.items() if k.endswith('_ms')}), flush=True)
                    except Exception:
                        pass
                _rqr = int(os.environ.get('TABBY_LIB_ROQUAL_RATE', '200'))
                _rqc = globals().get('_ROQ_CALLS', 0) + 1
                globals()['_ROQ_CALLS'] = _rqc
                if os.environ.get('TABBY_LIB_ROQUAL', '0') == '1' and _rqc % max(1, _rqr) == 1:
                    try:
                        _ids_q = token_ids if token_ids is not None else getattr(self, '_cur_ids', None)
                        _embq = _P3R_G.get('emb', None)
                        if _ids_q is not None and _embq is not None:
                            _Tq = min(y.shape[1], _ids_q.shape[1] - 1)
                            _rq = _ro_i[:, :_Tq].float()
                            _nq = _rq / (_rq.norm(dim=-1, keepdim=True) + 1e-06)
                            _en = _embq.float()
                            _en = _en / (_en.norm(dim=-1, keepdim=True) + 1e-06)
                            _hitq = 0
                            _cntq = 0
                            for _bi in range(_rq.shape[0]):
                                _best = (_nq[_bi] @ _en.T).argmax(-1)
                                _tg = _ids_q[_bi, 1:1 + _Tq]
                                _gm = locals().get('_nfill_mask', None)
                                if _gm is not None and int(_gm.shape[0]) > _bi and (int(_gm.shape[1]) >= _Tq):
                                    _go = _gm[_bi, :_Tq, 0].abs() > 0 if _gm.dim() == 3 else _gm[_bi, :_Tq].abs() > 0
                                elif _g_i.dim() == 3 and int(_g_i.shape[1]) >= _Tq:
                                    _go = _g_i[_bi, :_Tq, 0].abs() > 0
                                elif _g_i.dim() == 1 and int(_g_i.numel()) >= _Tq:
                                    _go = _g_i[:_Tq].abs() > 0
                                else:
                                    _go = torch.ones(_Tq, dtype=torch.bool, device=y.device)
                            try:
                                if os.environ.get('TABBY_LIB_VSDIAG', '0') == '1' and _Tq > 8:
                                    _bq = _ids_q[:, 1:1 + _Tq]
                                    _mq = out[:, :_Tq].float().argmax(-1)
                                    _gl = locals().get('_gm', None)
                                    if _gl is not None and int(_gl.shape[1]) >= _Tq:
                                        _go2 = _gl[0, :_Tq, 0].abs() > 0 if _gl.dim() == 3 else _gl[0, :_Tq].abs() > 0
                                    else:
                                        _go2 = torch.ones(_Tq, dtype=torch.bool, device=y.device)
                                    _nn = int(_go2.sum())
                                    if _nn > 0:
                                        _acc_m = float(((_mq[0] == _bq[0]) & _go2).sum()) / max(1, _nn)
                                        _rq2 = _ro_i[:, :_Tq].float()
                                        _nq2 = _rq2 / (_rq2.norm(dim=-1, keepdim=True) + 1e-06)
                                        _en2 = _embq.float()
                                        _en2 = _en2 / (_en2.norm(dim=-1, keepdim=True) + 1e-06)
                                        _lib = (_nq2[0] @ _en2.T).argmax(-1)
                                        _acc_l = float(((_lib == _bq[0]) & _go2).sum()) / max(1, _nn)
                                        pass
                                        try:
                                            _cs = locals().get('_cons_e', None)
                                            _cn = locals().get('_cnt_e', None)
                                            if _cs is not None and _cn is not None and (int(_cs.numel()) > 8):
                                                _Lp = min(int(_cs.numel()), _Tq, int(_lib.numel()))
                                                _csp = _cs[:_Lp]
                                                _cnp = _cn[:_Lp]
                                                _lip = _lib[:_Lp]
                                                _tgp = _bq[0][:_Lp]
                                                _gop = _go2[:_Lp]
                                                _res = []
                                                for (_lo, _hi, _nm) in ((0.0, 0.01, 'cons<0.01'), (0.01, 0.5, '0.01~0.5'), (0.5, 0.99, '0.5~0.99'), (0.99, 1.01, 'cons=1.0')):
                                                    _m2 = _gop & (_cnp > 0) & (_csp >= _lo) & (_csp < _hi)
                                                    _k2 = int(_m2.sum())
                                                    if _k2 >= 8:
                                                        _h2 = int(((_lip == _tgp) & _m2).sum())
                                                        _res.append('%s:%.3f(n=%d)' % (_nm, _h2 / _k2, _k2))
                                                if _res:
                                                    pass
                                        except Exception:
                                            pass
                            except Exception as _vde:
                                pass
                                _hitq += int(((_best == _tg) & _go).sum())
                                _cntq += int(_go.sum())
                            pass
                        else:
                            pass
                    except Exception as _rqe:
                        pass
                pass
            except Exception as _nfe:
                print('[NOFILL] err %r' % (_nfe,), flush=True)
                out = y + g * (ro[:, :T] - y)
        else:
            out = y + g * (ro[:, :T] - y) if self.lib_p5 else y
        if self.lib_p5_side == 'logits':
            self.lib_bypass = True
        pass
        pass
        with torch.no_grad():
            _gd = g[:, :T].abs().sum(-1) > 0
            _n_dec = int(_gd.sum())
            try:
                if not globals().get('_SEP_CNT'):
                    globals()['_SEP_CNT'] = 0
                globals()['_SEP_CNT'] += 1
                if globals()['_SEP_CNT'] % 400 == 0:
                    _sp_n = globals()['_SEP_CNT']
                    _sp_T = int(T)

                    def _pc(x):
                        try:
                            return 100.0 * float(x) / max(1, _sp_T)
                        except Exception:
                            return -1.0
                    _v_trig = int(trig[:, :T].sum()) if 'trig' in dir() else -1
                    _v_need = int(need_ent[:, :T].sum()) if 'need_ent' in dir() else -1
                    _v_gok = int(gate_ok[:, :T].sum()) if 'gate_ok' in dir() else -1
                    _v_cnt = int((locals().get('_cnt') > 0).sum()) if locals().get('_cnt') is not None else -1
                    if os.environ.get('TABBY_LIB_MYPROBE', '1') == '1':
                        print('[SEP-PROBE] #%d T=%d ｜ trig=%d(%.1f%%) need_ent=%d(%.1f%%) gate_ok=%d(%.1f%%) cnt>0=%d(%.1f%%) 门开=%d(%.1f%%)' % (_sp_n, _sp_T, _v_trig, _pc(_v_trig), _v_need, _pc(_v_need), _v_gok, _pc(_v_gok), _v_cnt, _pc(_v_cnt), _n_dec, _pc(_n_dec)), flush=True)
            except Exception as _se9:
                pass
            try:
                if not globals().get('_MKP_CNT'):
                    globals()['_MKP_CNT'] = 0
                globals()['_MKP_CNT'] += 1
                _mkp_n = globals()['_MKP_CNT']
                if _mkp_n <= 5 or _mkp_n % 200 == 0:
                    _mkp_g = int(_gd.sum())
                    _mkp_gmax = float(g[:, :T].max()) if g is not None else -1.0
                    _mkp_ptr = -1
                    try:
                        _lp = _P3R_G.get('last_pos')
                        _mkp_ptr = int((_lp >= 0).sum()) if _lp is not None else -1
                    except Exception:
                        pass
                    if os.environ.get('TABBY_LIB_MYPROBE', '1') == '1':
                        print('[MULTIK-PROBE] #%d 门开=%d gmax=%.4f 召回指针>=0的位数=%d' % (_mkp_n, _mkp_g, _mkp_gmax, _mkp_ptr), flush=True)
            except Exception:
                pass
            if _n_dec == 0:
                pass
            else:
                (_n_near, _n_far) = (0, 0)
                if self.lib_p3r > 0 and self.p3r_slots > 0:
                    _fm = getattr(self, '_p3r_far_mask', None)
                    if _fm is not None:
                        try:
                            _gd0 = _gd[0, :_fm.numel()].reshape(-1)
                            _n_far = int((_fm.reshape(-1) & _gd0).sum())
                            pass
                        except Exception:
                            _n_far = 0
                _n_near = max(_n_dec - _n_far, 0)
                pass
            pass
        info.setdefault('[HCM]', 'off')
        info.setdefault('[P3R]', 'off(p3r=%d)' % self.lib_p3r)
        if self.lib_bypass:
            pass
        else:
            pass
        _f5_on = str(os.environ.get('TABBY_LIB_KMULTI_GATE', '0')) == '1'
        _KM = int(os.environ.get('TABBY_LIB_KMULTI', '5'))
        if _f5_on and token_ids is not None and (_KM >= 2):
            try:
                _ids5 = token_ids[:, :T].to(torch.long)
                (_B5, _T5) = _ids5.shape
                _qq5 = _arange_c(_T5, device=dev).reshape(1, _T5)
                _agree = torch.zeros(_B5, _T5, device=dev, dtype=torch.float32)
                _cnt = torch.zeros(_B5, _T5, device=dev, dtype=torch.float32)
                _anchor_succ = None
                _pos_list = []
                _HOIST = os.environ.get('TABBY_HOIST', '1') == '1'
                if _HOIST:
                    _nf_h = _B5 * _T5
                    _boff_h = (_arange_c(_B5, device=dev) * _T5).repeat_interleave(_T5)
                    _arf_h = _arange_c(_nf_h, device=dev)
                    _one_h = torch.ones(_nf_h, dtype=torch.bool, device=dev)
                    _neg_h = -torch.ones(_nf_h, device=dev, dtype=torch.long)
                _kgb_on = os.environ.get('TABBY_KGBATCH', '1') == '1'
                if _kgb_on:
                    try:
                        _gK = globals().get('_T6_INV')
                        _tbK = _gK.get('tbl') if _gK else None
                        if _tbK is not None:
                            _K8 = int(_tbK.shape[1])
                            _V6 = int(_tbK.shape[0])
                            _fi = _ids5.reshape(-1).clamp(0, _V6 - 1).to(torch.long)
                            _cand = _tbK[_fi].reshape(_B5, _T5, _K8)
                            _offKM = torch.arange(_KM, device=dev, dtype=torch.long)
                            _pk = _cand.unsqueeze(-1) - _offKM
                            _qk = _qq5.reshape(1, _T5, 1, 1) - _offKM
                            _pkc = _pk.clamp(min=0, max=_T5 - 1)
                            _qkc = _qk.clamp(min=0, max=_T5 - 1)
                            _idflat = _ids5.reshape(-1)
                            _ot = _idflat[_pkc.reshape(-1)].reshape(_B5, _T5, _K8, _KM)
                            _qt = _idflat[_qkc.expand(_B5, _T5, _K8, _KM).reshape(-1)].reshape(_B5, _T5, _K8, _KM)
                            _okm = (_pk >= 0) & (_ot == _qt)
                            _cum = _okm.cumprod(dim=-1).to(torch.bool)
                            _anyA = _cum.any(dim=2)
                            _idxA = _cum.float().argmax(dim=2)
                            _pvA = _cand.gather(-1, _idxA)
                            _posA = torch.where(_anyA, _pvA, torch.full_like(_pvA, -1))
                            _posL = [_posA[..., _ki] for _ki in range(_KM)]
                            if len(_posL) > 0:
                                _pos_list = _posL
                                if not globals().get('_KGB_SAID'):
                                    globals()['_KGB_SAID'] = True
                                    print('[KGBATCH] 一次 gather（K8=%d, KM=%d）' % (_K8, _KM), flush=True)
                    except Exception as _ke:
                        if not globals().get('_KGB_ERR'):
                            globals()['_KGB_ERR'] = True
                            print('[KGBATCH] err %r' % (_ke,), flush=True)
                        _pos_list = []
                if not _kgb_on or len(_pos_list) == 0:
                    _ROLLS = [] if os.environ.get('TABBY_KGTBL2', '0') == '1' else [_ids5.roll(_j, dims=1) for _j in range(_KM)]
                    _h = torch.zeros(_B5, _T5, device=dev, dtype=torch.long)
                    for _k in range(1, _KM + 1):
                        if _T5 <= _k:
                            break
                        _h = (_h * 1000003 + _ROLLS[_k - 1]) % 2147483647
                        if os.environ.get('TABBY_LIB_KMULTI_FUSE', '1') == '1':
                            _nf = _nf_h if _HOIST else _B5 * _T5
                            _flat = _h.reshape(-1)
                            _boff = _boff_h if _HOIST else (_arange_c(_B5, device=dev) * _T5).repeat_interleave(_T5)
                            _order = torch.argsort(_flat, stable=True)
                            _ks = _flat[_order]
                            _bs = _boff[_order]
                            _newg = _one_h.clone() if _HOIST else torch.ones(_nf, dtype=torch.bool, device=dev)
                            _newg[1:] = (_ks[1:] != _ks[:-1]) | (_bs[1:] != _bs[:-1])
                            _arf = _arf_h if _HOIST else _arange_c(_nf, device=dev)
                            _prv = torch.where(_newg, _neg_h if _HOIST else torch.full_like(_arf, -1), _arf - 1)
                            _v = _prv >= 0
                            _po = torch.full((_nf,), -1, device=dev, dtype=torch.long)
                            _po[_order[_v]] = _order[_prv[_v]]
                            _pos = _po.reshape(_B5, _T5)
                        else:
                            _pos = torch.full((_B5, _T5), -1, device=dev, dtype=torch.long)
                            _ar = _arange_c(_T5, device=dev)
                            for _b in range(_B5):
                                _kb = _h[_b]
                                _order = torch.argsort(_kb, stable=True)
                                _ks = _kb[_order]
                                _newg = torch.ones(_T5, dtype=torch.bool, device=dev)
                                _newg[1:] = _ks[1:] != _ks[:-1]
                                _prv = torch.where(_newg, torch.full_like(_ar, -1), _ar - 1)
                                _v = _prv >= 0
                                _po = torch.full((_T5,), -1, device=dev, dtype=torch.long)
                                _po[_order[_v]] = _order[_prv[_v]]
                                _pos[_b] = _po
                        if os.environ.get('TABBY_LIB_KMULTI_FUSEK', '1') == '1':
                            _pos_list.append(_pos)
                        else:
                            _ok5 = _pos >= 0
                            _src5 = (_pos + 1).clamp(max=_T5 - 1)
                            _nxt5 = torch.gather(_ids5, 1, _src5.clamp(min=0))
                            _nxt5 = torch.where(_ok5 & (_pos + 1 < _qq5), _nxt5, torch.full_like(_nxt5, -1))
                            if _anchor_succ is None:
                                _anchor_succ = _nxt5
                                _cnt += (_nxt5 >= 0).to(torch.float32)
                            else:
                                _same = (_nxt5 >= 0) & (_anchor_succ >= 0) & (_nxt5 == _anchor_succ)
                                _agree += _same.to(torch.float32)
                                _cnt += ((_nxt5 >= 0) & (_anchor_succ >= 0)).to(torch.float32)
                if os.environ.get('TABBY_LIB_KMULTI_FUSEK', '1') == '1' and len(_pos_list) > 0:
                    _POS = torch.stack(_pos_list, dim=0)
                    _okA = _POS >= 0
                    _srcA = (_POS + 1).clamp(max=_T5 - 1)
                    _idsX = _ids5.unsqueeze(0).expand(_POS.shape[0], _B5, _T5)
                    _nxtA = torch.gather(_idsX, 2, _srcA.clamp(min=0))
                    _nxtA = torch.where(_okA & (_POS + 1 < _qq5.unsqueeze(0)), _nxtA, torch.full_like(_nxtA, -1))
                    _okN = _nxtA >= 0
                    _anc = _nxtA[0]
                    _okAnc = _anc >= 0
                    _rest = _nxtA[1:]
                    _okR = _rest >= 0
                    _okRA = _okR & _okAnc.unsqueeze(0)
                    _ancU = _anc.unsqueeze(0)
                    if os.environ.get('TABBY_LIB_CONS_SEG', '1') == '1':
                        try:
                            _chS = int(self.p3r_ch)
                            _segA = _POS // _chS
                            _ancS = _segA[0]
                            _agree = (_okRA & (_segA[1:] == _ancS.unsqueeze(0))).to(torch.float32)
                        except Exception:
                            _agree = (_okRA & (_rest == _ancU)).to(torch.float32)
                    else:
                        _agree = (_okRA & (_rest == _ancU)).to(torch.float32)
                    _cnt = _okRA.to(torch.float32).sum(dim=0)
                _cntc = _cnt.clamp(min=1)
                _cons = torch.where(_cnt > 0, _agree / _cntc, torch.zeros_like(_agree))
                _thr_lo = float(os.environ.get('TABBY_LIB_KMULTI_THR', '0.50'))
                if os.environ.get('TABBY_LIB_KMULTI_SCHED', '1') == '1':
                    try:
                        _stp_raw = os.environ.get('TABBY_LIB_KMULTI_STEP')
                        if _stp_raw is None or _stp_raw == '':
                            _stp = float(_P3R_G.get('ingest_n', 0) or 0)
                            _stp_src = 'win_epoch(ingest_n)'
                        else:
                            _stp = float(_stp_raw)
                            _stp_src = 'env'
                        _P3R_G['k5_step'] = _stp
                        _P3R_G['k5_step_src'] = _stp_src
                        _wrm = max(1.0, float(os.environ.get('TABBY_LIB_KMULTI_WARM', '2000')))
                        _tail = float(os.environ.get('TABBY_LIB_KMULTI_THR_TAIL', '0.75'))
                        _w16 = min(1.0, _stp / _wrm)
                        _thr_lo = _thr_lo + (_tail - _thr_lo) * _w16
                    except Exception as _e16:
                        print('[KMU16] err %r' % (_e16,), flush=True)
                _thr_hi = float(os.environ.get('TABBY_LIB_KMULTI_THR_HI', '0.95'))
                _f5_thr = _thr_lo
                _le5 = getattr(self, '_lm_ent_prev', None)
                if _le5 is not None:
                    try:
                        _em5 = float(_le5.mean())
                        (_e0, _e1) = (0.5, 0.8)
                        _w = min(max((_em5 - _e0) / (_e1 - _e0), 0.0), 1.0)
                        _edir = os.environ.get('TABBY_LIB_KMULTI_ENT_DIR', 'uncertain_loose')
                        if _edir == 'old':
                            _f5_thr = _thr_lo + (_thr_hi - _thr_lo) * _w
                        else:
                            _f5_thr = _thr_hi - (_thr_hi - _thr_lo) * _w
                    except Exception:
                        pass
                if os.environ.get('TABBY_LIB_GATE_MODE', 'binary') == 'multi':
                    _gw1 = float(os.environ.get('TABBY_LIB_GW1', '1.0'))
                    _gw2 = float(os.environ.get('TABBY_LIB_GW2', '1.0'))
                    _gw3 = float(os.environ.get('TABBY_LIB_GW3', '0.5'))
                    _gw4 = float(os.environ.get('TABBY_LIB_GW4', '0.5'))
                    _gw5 = float(os.environ.get('TABBY_LIB_GW5', '0.5'))
                    _gb0 = float(os.environ.get('TABBY_LIB_GB0', '-1.5'))
                    try:
                        _e1 = getattr(self, '_lm_ent_prev', None)
                        if _e1 is None:
                            _e1 = _P3R_G.get('lm_ent_snap')
                        if _e1 is not None:
                            _s1 = (_e1.reshape(-1)[:1] if _e1.numel() > 1 else _e1).to(_cons.dtype).reshape(()).expand_as(_cons) if False else torch.full_like(_cons, float(_e1.mean()) if _e1.numel() > 1 else float(_e1))
                        else:
                            _s1 = torch.full_like(_cons, 0.5)
                    except Exception:
                        _s1 = torch.full_like(_cons, 0.5)
                    _s2 = _cons
                    _s3 = _cons * (_cnt > 0).to(_cons.dtype)
                    _cf = _cnt.float()
                    _s4 = _cf / _cf.max().clamp(min=1.0)
                    try:
                        _rg = getattr(self, '_p3r_far_mask', None)
                        if _rg is not None and _rg.numel() == _cons.numel():
                            _s5 = _rg.reshape(-1).to(_cons.dtype)
                        else:
                            _s5 = torch.full_like(_cons, 0.5)
                    except Exception:
                        _s5 = torch.full_like(_cons, 0.5)
                    _gw6 = float(os.environ.get('TABBY_LIB_GW6', '1.0'))
                    _inter = _gw6 * (1.0 - _s1) * (_s2 - 0.5) * 2.0
                    _z = _gb0 + _gw1 * _s1 + _gw2 * _s2 + _gw3 * _s3 + _gw4 * _s4 + _gw5 * _s5 + _inter
                    if not globals().get('_GW6_SAID'):
                        globals()['_GW6_SAID'] = True
                        print('[LIBFIX#6] 熵×一致率交互项已启用 w6=%.2f（回退 TABBY_LIB_GW6=0）' % _gw6, flush=True)
                    _f5_mult = torch.sigmoid(_z)
                    _mk5 = _cnt > 0
                    if bool(_mk5.any()):
                        _mu5 = _f5_mult[_mk5].mean().clamp(min=1e-06)
                        _f5_mult = torch.where(_mk5, _f5_mult / _mu5, torch.zeros_like(_f5_mult))
                    else:
                        _f5_mult = torch.zeros_like(_f5_mult)
                    _f5_mult = _f5_mult.clamp(max=float(os.environ.get('TABBY_LIB_GATE_CAP', '2.0')))
                else:
                    _f5_mult = torch.where(_cnt > 0, (_cons >= _f5_thr).to(torch.float32), torch.zeros_like(_cons))
                self._f5_mult = _f5_mult
                pass
                if str(self.lib_need) == 'k5':
                    g = g * _f5_mult.unsqueeze(-1).to(g.dtype)
                    pass
                else:
                    pass
            except Exception as _f5x:
                self._f5_mult = None
                pass
        else:
            self._f5_mult = None
            pass
        (_imn, _ilv, _iup, _ims, _ial, _ihd, _igr) = self._libidx_stats()
        pass
        pass
        pass
        pass
        pass
        try:
            if _lm_e is not None and str(info.get('gate_src', '')).startswith('lm'):
                _ask = need_ent[:, :T].to(torch.float32)
                _lw = locals().get('_lib_inw', None)
                if _lw is not None:
                    _h0 = _lw.reshape(B, PH, -1)[:, 0, :T].to(torch.float32)
                else:
                    _h0 = torch.zeros_like(_ask)
                _hit = _ask * _h0
                _mis = _ask * (1.0 - _h0)
                pass
                pass
                pass
                pass
        except Exception as _w2e:
            pass
        _ceil = ' 已达硬边界(超出=永久丢失)' if _ihd > 0 and _imn >= _ihd else '' if _ihd > 0 else ' (未初始化: 环内还没有已退役段 ⇒ 索引尚未建)'
        pass
        pass
        _f5m = getattr(self, '_f5_mult', None)
        if _f5m is not None:
            try:
                _g5 = self.last_lib['g'] if getattr(self, 'last_lib', None) else None
                if _g5 is not None and _g5.shape[1] >= _f5m.shape[1]:
                    _g5[:, :_f5m.shape[1], ...] = _g5[:, :_f5m.shape[1], ...] * _f5m[:, :, None]
            except Exception:
                pass
        out = y if self.lib_bypass else out
        if os.environ.get('TABBY_PTRGFIX2', '1') == '1':
            try:
                globals()['_PTR_ABS_G'] = ptr_abs
            except Exception:
                pass
        try:
            _se_k2 = globals().pop('_SE_K', None)
            if _se_k2 is not None:
                _se_c2 = globals().setdefault('_SE_CACHE', {})
                _se_c2[_se_k2] = out
                if len(_se_c2) > 24:
                    for _k in list(_se_c2.keys())[:12]:
                        del _se_c2[_k]
        except Exception:
            pass
        if self._stats_lazy_on():
            self._far_y_ref = None
            self._mech_refs = None
            pass
            pass
        else:
            pass
            pass
            pass
            _trig_on = bool(trig[:, :T].any())
            _gate_on = bool((g[:, :T].abs().sum(-1) > 0).any())
            if _trig_on and (not _gate_on):
                pass
            else:
                pass
        if self._stats_lazy_on():
            pass
            pass
        else:
            with torch.no_grad():
                (cv_seg, eff_seg, gap_seg) = _seg_stats(s_seg, valid5)
                pass
                pass
                pass
                pass
                pass
                pass
        if self.lib_on and token_ids is None and (not self._no_ids_said):
            self._no_ids_said = True
            print("[LIBRARY-NO-IDS]  token_ids 未传入：池件没接线（或缺能力守卫判定）⇒ 精确定位/身份匹配/P6 全部不生效 ⇒ **件在静默失效**。请核 tabby8_pool_mx.py 的 `m = self.mem(h1, token_ids=getattr(self,'_cur_ids',None))` 与 `blk._cur_ids = input_ids`。", flush=True)
        ptr_ids = None
        if token_ids is not None:
            _rd = _pa_flat.reshape(B, -1) if self.lib_p3 and use_p4 else ptr_abs.reshape(B, -1)
            if _p3r_on and self.p3r_slots > 0:
                _ring_flat = self.p3r_ids.reshape(-1)
                if _ring_flat.dtype != torch.long:
                    _ring_flat = _ring_flat.to(torch.long)
                _win_flat = ip.reshape(-1)
                _in_win = _rd >= _p3r_win0
                _p_win = (_rd - _p3r_win0).clamp(0, max(Tp - 1, 0))
                _p_ring = _rd.clamp(0, max(_ring_flat.numel() - 1, 0))
                _a = _win_flat[_p_win.reshape(-1)].reshape(_rd.shape)
                _b = _ring_flat[_p_ring.reshape(-1)].reshape(_rd.shape)
                ptr_ids = torch.where(_in_win, _a, _b).reshape(B, PH, nc, ch)
            else:
                ptr_ids = torch.gather(ip, 1, _rd.clamp(0, Tp - 1)).reshape(B, PH, nc, ch)
        if ptr_ids is not None and nc > 0:
            with torch.no_grad():
                _L = min(nc * ch, T)
                _cur = ip[:, :_L]
                _qidx = _arange_c(_L, device=dev).reshape(1, -1)
                _pa = ptr_abs[:, 0].reshape(B, -1)[:, :_L]
                _go = g[:, :_L, 0].abs() > 0
                _tokp = self._ptr_tokens(ptr_abs.reshape(B, PH, nc, ch), ip, Tp, _p3r_win0)[:, 0].reshape(B, -1)[:, :_L] if _p3r_on and int(self.p3r_slots) > 0 else torch.gather(ip, 1, _pa.clamp(0, ip.shape[1] - 1))
                _hit = (_tokp == _cur) & _go
                _m = int(_go.sum())
                pass
                pass
                if os.environ.get('TABBY_LIB_PTRDIAG') == '1':
                    try:
                        _PD = getattr(self, '_pd_n', 0) + 1
                        self._pd_n = _PD
                        _PDK = int(os.environ.get('TABBY_LIB_PTRDIAG_EVERY', '20'))
                        if _PD % _PDK == 1:
                            _inwin2 = (_pa >= 0) & (_pa < ip.shape[1])
                            print('[PTRDIAG] fwd#%d layer_win0=%d prev_end=%d ring_n=%d ring_i0=%d gate=%d inwin=%d tokp_eq=%d pa_med=%.0f pa_min=%d pa_max=%d Tp=%d far_hint=%s' % (_PD, int(getattr(self, 'p3r_i0_win', -1)), int(getattr(self, 'p3r_prev_end', -1)), int(getattr(self, 'p3r_n', -1)), int(getattr(self, 'p3r_i0', -1)), _m, int(_inwin2.sum()), int((_tokp == _cur).sum()), float(_pa[_go].float().median()) if _m else -1.0, int(_pa.min()), int(_pa.max()), int(ip.shape[1]), info.get('frac_far', '?')), flush=True)
                    except Exception as _pde:
                        print('[PTRDIAG] err %r' % (_pde,), flush=True)
                if os.environ.get('TABBY_LIB_PTRDIAG') == '1':
                    try:
                        _inwin = (_pa >= 0) & (_pa < ip.shape[1])
                        _ge0 = _pa >= 0
                        pass
                        pass
                        pass
                        pass
                        pass
                        _pa_med = float(_pa[_go].float().median()) if _m else -1.0
                        pass
                        pass
                        pass
                        pass
                        try:
                            pass
                        except Exception:
                            pass
                    except Exception as _de:
                        pass
                pass
                try:
                    _qabs_d = (int(_p3r_win0) + _arange_c(_L, device=dev)).reshape(1, _L)
                    _pa_d = ptr_abs.reshape(B, PH, nc, ch).reshape(B, -1)[:, :_L]
                    _dist_d = _qabs_d - _pa_d
                    _mfar = _go & (_dist_d > 512) & (_pa_d >= 0)
                    _mnear = _go & (_dist_d <= 512) & (_pa_d >= 0)
                    (_nf, _nn) = (_mi(_mfar.sum()), _mi(_mnear.sum()))
                    pass
                    pass
                    pass
                    pass
                except Exception as _nfe:
                    pass
                if _m:
                    _dk = (int(_qidx.shape[-1]), int(_L))
                    _cached = _PTR_DIST_CACHE.get(_dk)
                    if _cached is not None and os.environ.get('TABBY_PTRSTAT_EVERY', '0') != '1':
                        (info['ptr_dist_p50'], info['ptr_dist_p10']) = _cached
                    else:
                        _dd = (_qidx.expand(B, -1) - _pa)[_go].to(torch.float32)
                        if _dd.numel() > 2048:
                            _dd = _dd.flatten()[:2048]
                        _p50 = _mi(torch.median(_dd).item())
                        _p10 = _mi(torch.quantile(_dd, 0.1).item())
                        _PTR_DIST_CACHE[_dk] = (_p50, _p10)
                        (info['ptr_dist_p50'], info['ptr_dist_p10']) = (_p50, _p10)
                else:
                    pass
                    pass
                try:
                    _por = self._p_orig_flat.reshape(B, PH, nc, ch)[:, 0].reshape(B, -1)[:, :_L]
                    _pnx = _por + 1
                    pass
                except Exception:
                    _pnx = _pa + (0 if self.lib_ptr_next else 1)
                    try:
                        _por = self._p_orig_flat.reshape(B, PH, nc, ch)[:, 0].reshape(B, -1)[:, :_L]
                    except Exception:
                        _por = _pa
                    pass
                _pnx_w = _pnx - int(_p3r_win0)
                if os.environ.get('TABBY_LIB_CURDOC', '0') == '1':
                    try:
                        _ip = ip.reshape(B, -1)
                        _ipf = _ip[:, :_L]
                        _ipn = torch.cat([_ip[:, 1:], _ip[:, -1:]], dim=1)
                        _ord = _arange_c(_ip.shape[1], device=_ip.device, dtype=_ip.dtype).reshape(1, -1)
                        _eotf = _ip == 50256
                        _eot_cnt = _eotf.to(_ord.dtype)
                        _did = _eot_cnt.cumsum(dim=1) - _eot_cnt
                        _didn = torch.cat([_did[:, 1:], _did[:, -1:]], dim=1)
                        _same_doc = ~_eotf & (_ipn >= 0) & (_did == _didn)
                        pass
                        pass
                        pass
                        pass
                        pass
                    except Exception as _sd_e:
                        pass
                _okn = (_por >= 0) & (_qidx + 1 < ip.shape[1])
                try:
                    pass
                except Exception:
                    pass
                try:
                    _por4 = self._p_orig_flat.reshape(B, PH, nc, ch)
                    _tokpn = self._ptr_tokens(_por4 + 1, ip, Tp, _p3r_win0)[:, 0].reshape(B, -1)[:, :_L] if _p3r_on and int(self.p3r_slots) > 0 else torch.gather(ip, 1, _pnx.clamp(0, ip.shape[1] - 1))
                    pass
                except Exception:
                    _tokpn = self._ptr_tokens(ptr_abs.reshape(B, PH, nc, ch), ip, Tp, _p3r_win0)[:, 0].reshape(B, -1)[:, :_L] if _p3r_on and int(self.p3r_slots) > 0 else torch.gather(ip, 1, _pnx.clamp(0, ip.shape[1] - 1))
                try:
                    pass
                except Exception:
                    pass
                _tokqn = torch.gather(ip, 1, (_qidx + 1).clamp(0, ip.shape[1] - 1))
                if os.environ.get('TABBY_LIB_PNDUMP') == '1':
                    try:
                        _sel = torch.nonzero((_go & _okn)[0], as_tuple=False).flatten()[:5]
                        for _i in _sel.tolist():
                            print('[PNDUMP] q_abs=%d p_orig=%d pnx_w=%d tokn=%d tokq=%d gate=%s' % (int(_qidx[0, _i]) + int(_p3r_win0), int(_por[0, _i]), int(_pnx_w[0, _i]), int(_tokpn[0, _i]), int(_tokqn[0, _i]), bool(_go[0, _i])), flush=True)
                    except Exception as _de:
                        print('[PNDUMP] err %r' % (_de,), flush=True)
                _hitn = (_tokpn == _tokqn) & _go & _okn
                try:
                    _dC = (int(_p3r_win0) + _arange_c(_L, device=dev)).reshape(1, _L) - _por
                    _baseC = _go & (_por >= 0)
                    _okC = _baseC & (_dC > 512) & (_qidx + 1 < ip.shape[1])
                    _farC = _okC & (_pnx_w < 0)
                    _nearC = _okC & (_pnx_w >= 0)
                    _nC = _nCF = _nCN = 0
                    pass
                    pass
                    pass
                    pass
                except Exception as _eC:
                    pass
                _mn = 0
                pass
                pass
                pass
                try:
                    _d2 = (int(_p3r_win0) + _arange_c(_L, device=dev)).reshape(1, _L) - _por
                    _m2f = _go & _okn & (_d2 > 512) & (_por >= 0)
                    _m2n = _go & _okn & (_d2 <= 512) & (_por >= 0)
                    (_n2f, _n2n) = (_mi(_m2f.sum()), _mi(_m2n.sum()))
                    pass
                    pass
                    pass
                except Exception as _e2:
                    pass
        else:
            pass
            pass
            pass
            pass
            pass
        if _near_map is not None and g is not None:
            with torch.no_grad():
                _L3 = min(nc * ch, T)
                _s0 = sel_seg[:, 0, :, :, 0].reshape(B, -1)[:, :_L3].clamp(0, nc - 1)
                _nf = _near_map.reshape(B, -1, nc)[:, :_L3]
                _pick = torch.gather(_nf, 2, _s0.unsqueeze(-1)).squeeze(-1) > 0
                _go3 = g[:, :_L3, 0].abs() > 0
                _m3 = 0
                pass
                pass
                pass
        else:
            pass
            pass
        self.last_lib = {'ptr_abs': ptr_abs.detach(), 'ptr_ids': ptr_ids.detach() if ptr_ids is not None else None, 'sel_seg': sel_seg.detach(), 'sel_val': sel_val.detach(), 'retacc': _retacc_calc(self, ptr_abs, ptr_ids, info) if os.environ.get('TABBY_LIB_RETACC2', '0') == '1' else None, 'g': g.detach(), 'trigger': trig.detach(), 'gap_z': gap_z.detach(), 'ent_map': ent_map.detach(), 'need_gap': need_gap.detach(), 'need_ent': need_ent.detach(), 'info': info}
        if return_aux:
            aux = {'s_tok': torch.cat(s_list, dim=2) if s_list else None, 'cand': torch.cat(cand_list, dim=2) if cand_list else None, 's_seg': s_seg, 'sel_seg': sel_seg, 'valid': valid_j, 'tree': dict(levels=self._tree_nlevels, P=max(2, int(self.lib_hcm_m)), ncmp=self._tree_ncmp) if _TREE else None}
        self._last_info = info
        if os.environ.get('TABBY_LIB_PORRIDGE_MAINT', '0') == '1':
            try:
                _pst = int(_P3R_G.get('k5_step', 0) or 0)
                try:
                    self._decay_maint(_pst, x.device)
                except Exception:
                    pass
                self._porridge_maint(_pst, x.device)
            except Exception as _pme:
                if not getattr(self, '_pm_said', False):
                    self._pm_said = True
                    print('[PORRIDGE] 维护调用失败（不静默）: %r' % (_pme,), flush=True)
        if _PROBE_ON[0]:
            try:
                import lib_probe_all as _lpa
                _lpa.probe_all(self, info, _PROBE_N[0], out_dir=os.environ.get('MX_OUT'), C=None)
                _PROBE_N[0] += 1
            except Exception as _pbe:
                if _PROBE_N[0] < 3:
                    print('[PROBE-ALL] err %r' % (_pbe,), flush=True)
        self._mech(info)
        return (out, aux) if return_aux else out

    def pointer_logits(self, logits, g=None):
        """P5 原式的逐字实现。需 forward 时传入 token_ids。"""
        if self.last_lib is None or self.last_lib.get('ptr_ids') is None:
            return logits
        ids = self.last_lib['ptr_ids']
        if ids.dim() == 4:
            ids = ids[:, 0].reshape(ids.shape[0], -1)
        elif ids.dim() == 3:
            ids = ids[:, 0]
        V = logits.shape[-1]
        L = min(logits.shape[1], ids.shape[1])
        gg = self.last_lib['g'][:, :L, 0] if g is None else g
        gm = float(getattr(self, 'lib_gmax_logits', getattr(self, 'lib_gmax', 1.0)))
        if gm < 1.0:
            gg = torch.clamp(gg, max=gm)
        if os.environ.get('TABBY_LIB_INJECT', '0') != '1':
            if not globals().get('_NOINJ_SAID'):
                globals()['_NOINJ_SAID'] = True
                print('[NOINJECT] logits 注入已按设计关闭（信息走 KV 拼接）', flush=True)
            return logits
        oh = F.one_hot(ids[:, :L].clamp(0, V - 1), V).to(logits.dtype)
        return (1.0 - gg.unsqueeze(-1)) * logits[:, :L] + gg.unsqueeze(-1) * oh

def adapt_production_state_dict(sd):
    """生产 ckpt 键名（无前缀）→ 本件键名（self.base.*）"""
    return {k if k.startswith('base.') or k.startswith('lib_') else 'base.' + k: v for (k, v) in sd.items()}

def _mk(seed, cfg, kw=None):
    torch.manual_seed(seed)
    return LibraryPondMemory(**dict(cfg, **kw or {}))

def selfcheck(dim=256, heads=8, chunk=64, T=256, B=2, seed=1234, quick=False, do_train=None, causal_T=128, causal_B=1):
    cfg = dict(chunk=chunk, lock_k=8, ring=2, pyr=8, gate_bias=(-1.0, -1.0, 2.0), dim=dim, heads=heads)
    print('=' * 78)
    print('[SELF] CPU 自检  dim=%d heads=%d chunk=%d T=%d B=%d torch=%s cuda_avail=%s' % (dim, heads, chunk, T, B, torch.__version__, torch.cuda.is_available()))
    print('[SELF] CUDA_VISIBLE_DEVICES=%r  pid=%d' % (os.environ.get('CUDA_VISIBLE_DEVICES'), os.getpid()))
    print('=' * 78)
    gdat = torch.Generator().manual_seed(7)
    vocab = 1024
    ids = torch.randint(256, vocab, (B, T), generator=gdat)
    src = torch.randint(0, 256, (B, T // 4), generator=gdat)
    ids[:, :T // 4] = src
    ids[:, T * 5 // 8:T * 5 // 8 + T // 4] = src
    Emb = torch.randn(vocab, dim, generator=gdat) * 0.5
    x = Emb[ids] + 0.3 * torch.randn(B, T, dim, generator=gdat)
    libkw = dict(lib_on=True, lib_L=4, lib_kseg=2, lib_p2='phase', lib_p3=True, lib_p4=True, lib_p5=True, lib_p6=True, lib_g=0.0)
    R = {}
    base = _mk(seed, cfg, dict(libkw, lib_on=False))
    base.eval()
    lib0 = _mk(seed, cfg, dict(libkw, lib_g=0.0))
    lib0.eval()
    lib1 = _mk(seed, cfg, libkw)
    lib1.eval()
    print('\n⑤ 权重继承同种子下本件与生产件的本体权重是否逐位相同（新参数不消耗 RNG）')
    (sbb, sll) = (base.state_dict(), lib0.state_dict())
    body = {k2: v2 for (k2, v2) in sbb.items() if k2.startswith('base.')}
    diff = 0.0
    for (k2, v2) in body.items():
        diff = max(diff, float((v2 - sll[k2]).abs().max()))
    newk = sorted((k2 for k2 in sll if not k2.startswith('base.')))
    print('  本体键 %d 个 · maxdiff = %.3e · 新增键 = %s' % (len(body), diff, newk))
    print('  新增键形状 = %s' % {k2: tuple(sll[k2].shape) for k2 in newk})
    R['inherit_maxdiff'] = diff
    with torch.no_grad():
        yb = base(x)
    print('\n① 关态逐位不变全 OFF / 图书馆全开但 g=0')
    with torch.no_grad():
        yoff = base(x)
        y0 = lib0(x, token_ids=ids)
    d1 = float((yb - yoff).abs().max())
    d2 = float((yb - y0).abs().max())
    print('  lib_on=False          maxdiff = %.3e  %s' % (d1, 'PASS' if d1 == 0 else 'FAIL'))
    print('  全开但 g=0            maxdiff = %.3e  %s' % (d2, 'PASS' if d2 == 0 else 'FAIL'))
    R['off_maxdiff'] = max(d1, d2)
    print('\n④ 开态生效门置非零（g=0.5）⇒ 输出必须确实变化')
    with torch.no_grad():
        lib1.lib_g.data.fill_(0.5)
        y1 = lib1(x, token_ids=ids)
        _ne0 = (lib1.last_lib or {}).get('need_ent')
        _nf = float(_ne0[:, :T].to(torch.float32).mean()) if _ne0 is not None else 0.0
    d4 = float((yb - y1).abs().max())
    nchg = int(((yb - y1).abs() > 0).any(-1).sum())
    print('  口径1 idg=0.0 g=0.5   maxdiff = %.3e · 变化位置数 = %d/%d · 熵门通过率=%.4f  %s' % (d4, nchg, B * T, _nf, '按设计全关(无有把握的位置)' if d4 == 0 else 'PASS'))
    R['on_maxdiff_idg0'] = d4
    R['on_changed_idg0'] = nchg
    (_ch2, _T2, _ring2, _sd2, _V2) = (128, 1024, 4, 7777, 512)
    _g2 = torch.Generator().manual_seed(4242)
    _ids2 = torch.randint(0, _V2, (2, _T2), generator=_g2)
    for _b in range(2):
        for _ in range(20):
            _Ls = 16
            _p0 = int(torch.randint(0, _T2 - 2 * _Ls, (1,), generator=_g2))
            _p1 = _p0 + int(torch.randint(16, 400, (1,), generator=_g2))
            if _p1 + _Ls <= _T2:
                _ids2[_b, _p1:_p1 + _Ls] = _ids2[_b, _p0:_p0 + _Ls]
    _E2 = torch.randn(_V2, dim, generator=_g2) * 0.5
    _x2 = _E2[_ids2] + 0.3 * torch.randn(2, _T2, dim, generator=_g2)
    torch.manual_seed(_sd2)
    _b2 = _ProdCascadePondMemory(chunk=_ch2, lock_k=8, ring=_ring2, pyr=8, gate_bias=(-1.0, -1.0, 2.0), dim=dim, heads=None)
    _b2.eval()
    torch.manual_seed(_sd2)
    _m42 = LibraryPondMemory(chunk=_ch2, lock_k=8, ring=_ring2, pyr=8, gate_bias=(-1.0, -1.0, 2.0), dim=dim, heads=None, **dict(libkw, lib_verbose=False, lib_idg=2.0))
    _m42.eval()
    with torch.no_grad():
        _yb2 = _b2(_x2)
        _m42.lib_idg.data.fill_(2.0)
        _m42.lib_g.data.fill_(0.0)
        _y2off = _m42(_x2, token_ids=_ids2)
        _m42.lib_g.data.fill_(0.5)
        _y2 = _m42(_x2, token_ids=_ids2)
        _nf2 = float(_m42.last_lib['need_ent'][:, :_T2].to(torch.float32).mean())
        _gmax2 = float(_m42.last_lib['g'].max())
    d_off2 = float((_yb2 - _y2off).abs().max())
    d42 = float((_yb2 - _y2).abs().max())
    nchg2 = int(((_yb2 - _y2).abs() > 0).any(-1).sum())
    print('  口径2 关态(g=0) idg=2.0 生产几何  maxdiff = %.3e  %s' % (d_off2, 'PASS(逐位·本体继承成立)' if d_off2 == 0 else 'FAIL(本体没对齐，下面读数无效)'))
    print('  口径2 开态(g=0.5) idg=2.0 生产几何  maxdiff = %.3e · 变化位置 %d/%d · 熵门通过率=%.4f · 门峰值=%.4f  %s' % (d42, nchg2, 2 * _T2, _nf2, _gmax2, 'PASS' if d42 > 0 else 'FAIL'))
    R['on_maxdiff'] = d42
    R['on_changed_pos'] = nchg2
    R['need_ent_frac'] = _nf2
    R['on_off_maxdiff_prod'] = d_off2
    if d42 <= 0:
        print('     口径2（生产几何+生产 idg 档）必须 >0 —— 否则触发收紧把件**整条关死**，等于白改')
    if _gmax2 > 0.55001:
        print('     门峰值超过 GMAX=0.55 ⇒ GMAX 没收紧')
    print('\n② 因果恰 0扰动未来 token，前段输出必须恰 0 —— **逐位置**复测')
    g2 = torch.Generator().manual_seed(21)
    idsc = torch.randint(64, vocab, (causal_B, causal_T), generator=g2)
    srcc = torch.randint(0, 64, (causal_B, causal_T // 4), generator=g2)
    idsc[:, :causal_T // 4] = srcc
    idsc[:, causal_T * 5 // 8:causal_T * 5 // 8 + causal_T // 4] = srcc
    xc = torch.randn(causal_B, causal_T, dim, generator=g2)
    mc = _mk(seed, cfg, dict(libkw, lib_verbose=False))
    mc.eval()
    with torch.no_grad():
        mc.lib_g.data.fill_(0.5)
    with torch.no_grad():
        yc = mc(xc, token_ids=idsc)
        worst = 0.0
        worst_t0 = -1
        nz = 0
        t0s = time.time()
        for t0 in range(1, causal_T):
            xp2 = xc.clone()
            xp2[:, t0:] = xp2[:, t0:] + 0.5
            yp = mc(xp2, token_ids=idsc)
            dd = float((yc[:, :t0] - yp[:, :t0]).abs().max())
            if dd > 0:
                nz += 1
            if dd > worst:
                (worst, worst_t0) = (dd, t0)
        sweep_s = time.time() - t0s
    print('  T=%d B=%d · 逐位置复测 %d 个 t0（用时 %.1fs）· 非零位置数 = %d · worst = %.3e (t0=%d)  %s' % (causal_T, causal_B, causal_T - 1, sweep_s, nz, worst, worst_t0, 'PASS' if worst == 0 else 'FAIL'))
    with torch.no_grad():
        xp3 = xc.clone()
        xp3[:, causal_T // 2:] += 0.5
        y3 = mc(xp3, token_ids=idsc)
    dpos = float((yc[:, causal_T // 2:] - y3[:, causal_T // 2:]).abs().max())
    print('  正对照：扰动之后的位置 maxdiff = %.3e（须 >0，否则复测恒零、无信息量）' % dpos)
    R['causal_worst'] = worst
    R['causal_nz'] = nz
    R['causal_pos_ctrl'] = dpos
    R['causal_sweep_s'] = sweep_s
    if quick:
        print('\n=== QUICK DONE ===')
        return R
    print('\n③ 形状/机制行新增参数键只应是设计内的；机制行出现')
    npb = sum((p.numel() for p in base.base.parameters()))
    npl = sum((p.numel() for p in lib1.parameters()))
    designed = {'lib_g', 'lib_ugate', 'lib_p2_th', 'lib_wq', 'lib_wk', 'lib_idg', 'lib_hcm_g'}
    print('  生产参数量 = %d · 本件 = %d · 差 = %d' % (npb, npl, npl - npb))
    print('  设计内新增键 = %s · 实际 = %s · %s' % (sorted(designed), newk, 'PASS' if set(newk) == designed else 'FAIL'))
    print('  机制行（self.last_lib["info"]）:')
    for k2 in ('active', 'P2', 'P2_kernel', 'P3', 'P3_state_numel', 'P3_addr', 'P4', 'P4_mode', 'P5', 'P5_g_max', 'P6', 'P6_trigger', 'chunk', 'Tp', 'nc', 'segCV', 'seg_eff_slots', 'seg_gap_z', 'seg_slots', 'ptr_uniq', 'valid_frac', 'no_nan'):
        if k2 in lib1.last_lib['info']:
            print('    %-18s = %s' % (k2, lib1.last_lib['info'][k2]))
    R['param_delta'] = npl - npb
    fin = bool(torch.isfinite(y1).all() and torch.isfinite(yb).all())
    print('  NaN/Inf：base finite=%s · lib(g=0.5) finite=%s max=%.6f  %s' % (bool(torch.isfinite(yb).all()), bool(torch.isfinite(y1).all()), float(y1.abs().max()), 'PASS' if fin else 'FAIL'))
    R['all_finite'] = fin
    print('\n逐部件 关/开 对照P2 / P3 / P4 / P5 / P6')
    print('  判据口径 lib_strict=True：P2/P3/P4/P5 任一关 ⇒ 门恒 0 ⇒ 与生产件**逐位相同**')
    print('  %-30s %-14s %-11s %-9s %-9s %-8s' % ('配置', 'maxdiff vs 生产', '变化位置', '有效位', '段CV', '索引去重'))
    combos = [('全开 g=0', dict(lib_g=0.0)), ('全开 g=0.5', dict(lib_g=0.5)), ('P2=off  g=0.5', dict(lib_p2='0', lib_g=0.5)), ('P2=nc   g=0.5', dict(lib_p2='nc', lib_g=0.5)), ('P2=ctr  g=0.5', dict(lib_p2='ctr', lib_g=0.5)), ('P2=phase g=0.5', dict(lib_p2='phase', lib_g=0.5)), ('P3=off  g=0.5', dict(lib_p3=False, lib_g=0.5)), ('P4=off  g=0.5', dict(lib_p4=False, lib_g=0.5)), ('P5=off  g=0.5', dict(lib_p5=False, lib_g=0.5)), ('P6=off(常开) g=0.5', dict(lib_p6=False, lib_g=0.5)), ('P6=on(按需) g=0.5', dict(lib_p6=True, lib_g=0.5))]
    rows = []
    with torch.no_grad():
        for (name, kw) in combos:
            mm = _mk(seed, cfg, dict(libkw, lib_verbose=False, **kw))
            mm.eval()
            mm.lib_g.data.fill_(kw.get('lib_g', 0.0))
            yy = mm(x, token_ids=ids)
            inf = mm.last_lib['info'] if mm.last_lib else {}
            dd = float((yb - yy).abs().max())
            rows.append((name, dd, inf.get('changed_pos'), inf.get('valid_frac'), inf.get('segCV'), inf.get('ptr_uniq')))
            print('  %-30s %-14.3e %-11s %-9s %-9s %-8s' % (name, dd, inf.get('changed_pos', '-'), inf.get('valid_frac', '-'), inf.get('segCV', '-'), inf.get('ptr_uniq', '-')))
    R['matrix'] = rows
    print('\n  P2 核对照（判据：CV 显著抬升、有效槽位显著下降）')
    print('    用更大 nc 的口径（chunk=32, T=512 ⇒ nc=16, L=8 ⇒ 最多 8 个合法候选段）才看得出锐化')
    print('    %-9s %-12s %-12s %-12s %-12s' % ('核', 'segCV', '(top1-top2)/σ', '有效槽位', '合法段数'))
    cfgP = dict(cfg, chunk=32)
    gP = torch.Generator().manual_seed(33)
    idsP = torch.randint(256, vocab, (B, 512), generator=gP)
    idsP[:, :128] = torch.randint(0, 256, (B, 128), generator=gP)
    idsP[:, 320:448] = idsP[:, :128]
    xP = Emb[idsP] + 0.3 * torch.randn(B, 512, dim, generator=gP)
    R['p2_table'] = []
    with torch.no_grad():
        for md in ('nc', 'ctr', 'phase'):
            mm = _mk(seed, cfgP, dict(libkw, lib_verbose=False, lib_L=8, lib_p2=md))
            mm.eval()
            mm.lib_g.data.fill_(0.5)
            mm(xP, token_ids=idsP)
            inf = mm.last_lib['info']
            R['p2_table'].append((md, inf.get('segCV'), inf.get('seg_gap_z'), inf.get('seg_eff_slots'), inf.get('seg_slots')))
            print('    %-9s %-12s %-12s %-12s %-12s' % (md, inf.get('segCV'), inf.get('seg_gap_z'), inf.get('seg_eff_slots'), inf.get('seg_slots')))
    print('    注：nc 核 segCV≈0.02~0.04 与生产件实测吻合（非负核由 CLT 天然集中、几乎无区分度）。')
    print('        有符号核的 μ 可近 0 ⇒ CV 会爆大（ctr 实测 375）不能单独作判据；')
    print('        「(top1−top2)/σ」与「有效槽位」是两个对两类核都可比的量。')
    print('\n  A/B（设计的要害）：P4 关 = 段内加权和向量（"粥式模糊"）；P4 开 = 逐 token 索引')
    print('    （此处刻意用 lib_strict=False 的探测口径 —— 关掉的件退化成模糊读，才比得出机理差异）')
    with torch.no_grad():
        ma = _mk(seed, cfg, dict(libkw, lib_verbose=False, lib_p4=False, lib_strict=False))
        ma.eval()
        ma.lib_g.data.fill_(0.5)
        mb = _mk(seed, cfg, dict(libkw, lib_verbose=False, lib_p4=True, lib_strict=False))
        mb.eval()
        mb.lib_g.data.fill_(0.5)
        ya = ma(x, token_ids=ids)
        yb2 = mb(x, token_ids=ids)
    print('    P4关 vs P4开 maxdiff = %.3e（机理不同 ⇒ 应当不同）' % float((ya - yb2).abs().max()))
    print('    P4开 首样本选出索引去重数 = %s（/%d 个位置）' % (mb.last_lib['info'].get('ptr_uniq'), T))
    R['p4_ab_maxdiff'] = float((ya - yb2).abs().max())
    print('\n⑥ 按需触发的硬证据门为 0 的位置输出必须与生产件**逐位相同**（按真正的门判）')
    with torch.no_grad():
        m6 = _mk(seed, cfg, dict(libkw, lib_verbose=False))
        m6.eval()
        m6.lib_g.data.fill_(0.5)
        y6 = m6(x, token_ids=ids)
        tr = m6.last_lib['trigger']
        gg6 = m6.last_lib['g'][:, :, 0].abs() > 0
        dd = (yb - y6).abs()
        dm = ~gg6
        mx = float(dd[dm].max()) if bool(dm.any()) else float('nan')
        frac = float(gg6.to(torch.float32).mean())
    print('    门开位置占比 = %.4f · **门为 0 的位置** maxdiff = %.3e  %s  ｜ P6窗口触发占比=%.4f' % (frac, mx, 'PASS' if mx == 0.0 or mx != mx else 'FAIL', float(tr.to(torch.float32).mean())))
    R['trigger_frac'] = frac
    R['dormant_maxdiff'] = mx
    print('\n⑦ 状态与 T 无关同一前缀下 T 翻倍，图书馆态大小/读数应一致')
    with torch.no_grad():
        T2 = T * 2
        g3 = torch.Generator().manual_seed(7)
        ids2 = torch.randint(0, vocab, (B, T2), generator=g3)
        ids2[:, :T] = ids
        x2 = torch.randn(B, T2, dim, generator=g3)
        x2[:, :T] = x
        mA = _mk(seed, cfg, dict(libkw, lib_verbose=False))
        mA.eval()
        mA.lib_g.data.fill_(0.5)
        yA = mA(x, token_ids=ids)
        iA = dict(mA.last_lib['info'])
        yB2 = mA(x2, token_ids=ids2)
        iB = dict(mA.last_lib['info'])
    print('    T=%d: state_numel=%s · T=%d: state_numel=%s · %s' % (T, iA.get('P3_state_numel'), T2, iB.get('P3_state_numel'), 'PASS' if iA.get('P3_state_numel') == iB.get('P3_state_numel') else 'FAIL'))
    R['state_numel_same'] = iA.get('P3_state_numel') == iB.get('P3_state_numel')
    R['prefix_maxdiff'] = float((yA - yB2[:, :T]).abs().max())
    with torch.no_grad():
        ybA = base(x)
        ybB = base(x2)
    R['prefix_maxdiff_base'] = float((ybA - ybB[:, :T]).abs().max())
    print('    共同前缀(前 %d 位) 本件 maxdiff = %.3e · 生产本体 maxdiff = %.3e' % (T, R['prefix_maxdiff'], R['prefix_maxdiff_base']))
    print('    ⇒ 图书馆态与 T 无关（state_numel 恒定）；前缀残差来自生产本体自身的 T 依赖，不是本件引入的')
    if do_train is None:
        do_train = os.environ.get('TABBY_LIB_TRAIN', '1') == '1' and '--notrain' not in sys.argv
    if do_train:
        R.update(_pointer_supervision(cfg, dim, chunk, T, B, seed, vocab, libkw))
    print('\n=== SELFCHECK DONE ===')
    return R

def _ptr_losses(m, ids, aux):
    """软指针监督（两条，全程可导）：
       ① 段级 CE：让 P2 把概率放在"含真值位置的那个段"上 ⇒ 直接监督"选段要准"
       ② token 级 CE：让 P4 在候选 token 里对准"下一 token 上次出现的位置"
       标签由"同 token 复现位置"自动生成（设计原话：可用同 token 复现位置自动生成标签）。
    """
    if aux is None or aux.get('s_tok') is None:
        return (None, None)
    (s_tok, cand) = (aux['s_tok'], aux['cand'])
    (s_seg, valid) = (aux['s_seg'], aux['valid'])
    (B, PH, nc, ch, K) = cand.shape
    Tp = nc * ch
    dev = ids.device
    lab = torch.full((ids.shape[0], Tp), -1, dtype=torch.long, device=dev)
    il = ids.detach().to('cpu').tolist()
    for b in range(len(il)):
        last = {}
        for t in range(min(len(il[b]), Tp)):
            tk = il[b][t]
            p = last.get(tk)
            if p is not None:
                lab[b, t] = p
            last[tk] = t
    labp = lab.reshape(ids.shape[0], nc, ch, 1, 1).unsqueeze(1)
    qn = K // ch
    cand6 = cand.reshape(B, PH, nc, ch, qn, ch)
    match = cand6 == labp
    has = match.any(-1).any(-1)
    l_tok = None
    if bool(has.any()):
        lab_idx = match.reshape(B, PH, nc, ch, K).to(torch.float32).argmax(-1)
        lg = s_tok.reshape(-1, K)
        ok = has.reshape(-1)
        l_tok = F.cross_entropy(lg[ok], lab_idx.reshape(-1)[ok])
    l_seg = None
    if s_seg is not None:
        labr = lab.reshape(ids.shape[0], nc, ch)
        lab_seg = (labr // ch).clamp(min=0, max=nc - 1)
        ar = _arange_c(nc, device=dev).reshape(nc, 1).expand(nc, ch)
        ok2 = (labr >= 0) & valid[ar, lab_seg]
        if bool(ok2.any()):
            sv = s_seg[:, 0].reshape(-1, nc)
            l_seg = F.cross_entropy(sv[ok2.reshape(-1)], lab_seg.reshape(-1)[ok2.reshape(-1)])
    return (l_tok, l_seg, has, lab)

def _pointer_supervision(cfg, dim, chunk, T, B, seed, vocab, libkw, steps=300, lr=0.01):
    print('\n⑧ 指针监督：找到"哪几个字" → 逐字取回标签由同 token 复现位置自动生成')
    print('    合成数据：x = E[ids] + 0.3·noise（x 与 token 相关，否则匹配任务在信息上就不可解）')
    print('    本段训练用 kseg=L（把窗口内全部合法段都给 P4），否则 top-2 选段在初始化时只覆盖')
    print('      1.7% 的标签位置 ⇒ token 级监督被饿死（这是第一版跑不动的真正原因）')
    torch.manual_seed(seed)
    m = _mk(seed, cfg, dict(libkw, lib_verbose=False, lib_kseg=99))
    m.train()
    m.base.requires_grad_(False)
    lparams = [p for (n, p) in m.named_parameters() if n.startswith('lib_')]
    opt = torch.optim.Adam(lparams, lr=lr)
    gg = torch.Generator().manual_seed(11)
    Emb = torch.randn(vocab, dim, generator=gg) * 0.5
    nz = 0.3

    def make(bs, tt):
        a = torch.randint(256, vocab, (bs, tt), generator=gg)
        for b in range(bs):
            for _ in range(10):
                Ls = 16
                p0 = int(torch.randint(0, tt - 2 * Ls, (1,), generator=gg))
                gap = int(torch.randint(16, 200, (1,), generator=gg))
                p1 = p0 + gap
                if p1 + Ls <= tt:
                    a[b, p1:p1 + Ls] = a[b, p0:p0 + Ls]
        return (Emb[a] + nz * torch.randn(bs, tt, dim, generator=gg), a)

    def measure(bs=2):
        (xv, iv) = make(bs, T)
        with torch.no_grad():
            m.lib_g.data.fill_(1.0)
            (_o, aux) = m(xv, token_ids=iv, return_aux=True)
            (_lt, _ls, has, lab) = _ptr_losses(m, iv, aux)
            ptr = m.last_lib['ptr_abs'][:, 0]
            (nc, ch) = (T // chunk, chunk)
            ptr = ptr.reshape(bs, T).clamp(0, T - 1)
            cur = iv.reshape(bs, T)
            hit_tok = torch.gather(cur, 1, ptr) == cur
            nxt = torch.gather(cur, 1, (ptr + 1).clamp(0, T - 1))
            tgt = torch.cat([cur[:, 1:], cur[:, :1]], 1)
            hit_ind = nxt == tgt
            sel1 = m.last_lib['sel_seg'][:, 0, :, :, 0].reshape(bs, T).clamp(0, nc - 1)
            hit_seg = (lab.reshape(bs, T) // ch == sel1) & (lab.reshape(bs, T) >= 0)
            h = has[:, 0].reshape(bs, T)
            den = int(h.sum())
            return (int((hit_tok & h).sum()), int((hit_ind & h).sum()), den, int(hit_seg.sum()))
    (n0, i0, d0, s0) = measure()
    (b0, c0) = (100.0 * n0 / max(d0, 1), 100.0 * i0 / max(d0, 1))
    print('    step 0（训练前）P2首段命中 = %.1f%% · 指针命中 = %5.2f%% · 逐字取回 = %5.2f%%  (可达位置 n=%d)' % (100.0 * s0 / max(d0, 1), b0, c0, d0))
    hist = [(0, b0, c0, d0)]
    last_l = None
    for it in range(1, steps + 1):
        (xb, ib) = make(4, T)
        m.lib_g.data.fill_(1.0)
        (_out, aux) = m(xb, token_ids=ib, return_aux=True)
        (l_tok, l_seg, _h, _l) = _ptr_losses(m, ib, aux)
        loss = None
        for li in (l_tok, l_seg):
            if li is not None and torch.isfinite(li):
                loss = li if loss is None else loss + li
        if loss is not None:
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(lparams, 1.0)
            opt.step()
            last_l = float(loss.detach())
        if it % 60 == 0 or it == steps:
            (n, i_, d, s) = measure()
            hist.append((it, 100.0 * n / max(d, 1), 100.0 * i_ / max(d, 1), d))
            print('    step %-4d P2首段命中 = %5.1f%% · 指针命中 = %5.2f%% · 逐字取回 = %5.2f%%  (n=%d)  loss=%s' % (it, 100.0 * s / max(d, 1), 100.0 * n / max(d, 1), 100.0 * i_ / max(d, 1), d, '%.4f' % last_l if last_l is not None else 'None'))
    (a1, a2) = (hist[-1][1], hist[-1][2])
    print('    ⇒ 指针命中：%.2f%% → %.2f%% ｜ 逐字取回：%.2f%% → %.2f%%  %s' % (b0, a1, c0, a2, 'PASS(>0)' if a2 > 0 else 'FAIL'))
    print('    （对照：gpt2 B4 尺子 45.31%；本件是 CPU 小规模机理验证，非训练收敛值）')
    return {'ptr_hist': hist, 'ptr_hit_before': b0, 'ptr_hit_after': a1, 'ptr_copy_before': c0, 'ptr_copy_after': a2}
_LIDX = {'proj': None, 'cap': 0, 'ch': 0, 'D': 0, 'PH': 0, 'HD': 0, 'dev': None, 'P': 8, 'SIG': 32, 'base': 0, 'm': 0, 'lv': [], 'upd': 0, 'ms': 0.0, 'alloc': 0, 'grow_n': 0, 'hard': 0, 'seg_n': 0, 'levels': 0, 'q_ok': 0}
_P3R_G = {'ids': None, 'i0': 0, 'n': 0, 'ch': 0, 'evicted': 0, 'emb': None, 'last_pos': None, 'vocab': 50257, 'slots': 0, 'i0_win': 0, 'prev_end': 0, 'stage': {}, 'stage_miss': 0, 'win_key': None, 'win_ep': None, 'ingest_n': 0, 'emb_buckets': {}, 'idx_fill': -1.0, 'idx_stale': -1.0, 'idx_entry': 0}
if __name__ == '__main__':
    quick = '--quick' in sys.argv
    (dim, heads, chunk, T, B) = (256, 8, 64, 256, 2)
    for a in sys.argv[1:]:
        if a.startswith('--dim='):
            dim = int(a.split('=')[1])
        if a.startswith('--T='):
            T = int(a.split('=')[1])
        if a.startswith('--B='):
            B = int(a.split('=')[1])
        if a.startswith('--chunk='):
            chunk = int(a.split('=')[1])
    _t0 = time.time()
    selfcheck(dim=dim, heads=heads, chunk=chunk, T=T, B=B, quick=quick)
    print('[SELF] 用时 %.1f s' % (time.time() - _t0))
_KG_CACHE = {'key': None, 'val': None}

def _retacc_calc(self, ptr_abs, ptr_ids, info):
    try:
        import builtins as _bt
        ids = getattr(self, '_cur_ids', None)
        if ids is None or ptr_abs is None or ptr_ids is None:
            return None
        (B, T) = (ids.shape[0], ids.shape[1]) if ids.dim() == 2 else (1, ids.numel())
        pa = ptr_abs
        pi = ptr_ids
        if pa.dim() > 2:
            pa = pa.reshape(B, -1)
        if pi.dim() > 2:
            pi = pi.reshape(B, -1)
        n = min(pa.shape[1], T - 1)
        if n <= 0:
            return None
        ok = pa[:, :n] >= 0
        cnt = int(ok.sum())
        if cnt == 0:
            return 'no_ptr'
        tgt = ids[:, 1:1 + n]
        got = pi[:, :n].to(tgt.dtype)
        hit = ((got == tgt) & ok).sum()
        r = float(hit) / float(cnt)
        st = getattr(_bt, '__dsh_retacc2__', None)
        if st is None:
            st = {'n': 0, 'hit': 0}
            setattr(_bt, '__dsh_retacc2__', st)
        st['n'] += cnt
        st['hit'] += int(hit)
        return 'batch=%.4f global=%.4f (n=%d)' % (r, st['hit'] / max(1, st['n']), st['n'])
    except Exception as e:
        return 'err:%r' % (e,)

def _p3r_set_embedding(w):
    _P3R_G['emb'] = w
    try:
        _b = _P3R_G.get('emb_buckets')
        if not isinstance(_b, dict):
            _b = {}
            _P3R_G['emb_buckets'] = _b
        _b[int(w.shape[1]), str(w.device)] = w
    except Exception as _e:
        print('[VEC-BUCKET] 分桶失败 %r' % (_e,), flush=True)

class CascadePondMemory(LibraryPondMemory):
    """名字兼容层：让消费方 `from cascade_memory_fast[_LIBRARY] import CascadePondMemory` 拿到**图书馆件**。

    生产接入 = 用本类取代生产 `CascadePondMemory`：`self.base` 仍是生产本体（权重键名 `base.*`），
    新增的 6 个 `lib_*` 键全部零/一/单位阵初始化、不消耗 RNG；全部开关默认关 ⇒ **与生产逐位相同**。
    用 `adapt_production_state_dict(sd)` 把生产 ckpt 键名加上 `base.` 前缀。
    """
    _IS_LIBRARY_WRAPPER = True
__all__ = ['CascadePondMemory', 'LibraryPondMemory', 'adapt_production_state_dict', '_ProdCascadePondMemory']

def _candk_expand(_abs3, _qid3, _lp, _lp2, _K):
    try:
        _base = _abs3.gather(1, _qid3)
        if _K < 2 or _lp2 is None or _lp is None:
            return _base
        _p2 = _lp2.reshape(-1)[_qid3.clamp(0, _lp2.numel() - 1)]
        _p1 = _lp.reshape(-1)[_qid3.clamp(0, _lp.numel() - 1)]
        _q = _p1.new_zeros(_p1.shape) if False else None
        _use2 = (_p2 > _p1) & (_p2 >= 0)
        _pp = torch.where(_use2, _p2, _p1)
        _pp = torch.where(_pp < 0, _base, _pp)
        return _pp
    except Exception:
        try:
            return _abs3.gather(1, _qid3)
        except Exception:
            return _abs3
_CANDK_CNT = {'th2': 0, 'use2': 0, 'have2': 0, 'calls': 0, 'b_ok': 0}

def _candk_choose(_self, prev_abs, _tp9, _th9, _lp2, ip_win, win0, B_, T_, dev, _K):
    _orig = torch.where((prev_abs < 0) & _th9, _tp9, prev_abs)
    try:
        _self._cand_b = None
        if _K < 2 or _lp2 is None:
            return _orig
        _CANDK_CNT['calls'] += 1
        _tp2 = _lp2[ip_win.reshape(B_, T_).clamp(0, _lp2.numel() - 1)]
        _tq = int(win0) + _arange_c(T_, device=dev).reshape(1, T_)
        (_hr2, _) = _self._p3r_lookup(_tp2.clamp(min=0))
        _th2 = (_tp2 >= 0) & (_tp2 < _tq) & _hr2
        _CANDK_CNT['th2'] += int(_th2.sum())
        _CANDK_CNT['have2'] += int((_tp2 >= 0).sum())
        _b = torch.where(_th2, _tp2, torch.full_like(_tp2, -1))
        _self._cand_b = _b
        _CANDK_CNT['b_ok'] += int((_b >= 0).sum())
        return _orig
    except Exception:
        return _orig
_CANDK_EXPAND_V2 = True
