"""The library implementation. Not exercised by the released arms; shipped because the pool imports it at module level."""
import os
import time
import math
import types
import torch
import torch.nn as nn
import torch.nn.functional as F
EPS = 1e-08
_BIG = 1000003
LIB_CANDK = int(os.environ.get('TABBY_LIB_CANDK', '1') or 1)
LIB_DBLOOM = os.environ.get('TABBY_LIB_DBLOOM', '1') == '1'
LIB_DBLOOM_BITS = int(os.environ.get('TABBY_LIB_DBLOOM_BITS', '4096'))
LIB_FLATFIX = os.environ.get('TABBY_LIB_FLATFIX', '1') == '1'
LIB_IDX_MAXSEG = int(os.environ.get('TABBY_LIB_IDX_MAXSEG', '0'))
LIB_IDX_P = int(os.environ.get('TABBY_LIB_IDX_P', '8'))
LIB_IDX_RESET = os.environ.get('TABBY_LIB_IDX_RESET', '1') == '1'
LIB_IDX_SIG = int(os.environ.get('TABBY_LIB_IDX_SIG', '32'))
LIB_MIXIDF = os.environ.get('TABBY_LIB_MIXIDF', '0') == '1'
LIB_MKFULL = os.environ.get('TABBY_LIB_MKFULL', '1') == '1'
LIB_MULTICAND = int(os.environ.get('TABBY_LIB_MULTICAND', '1') or 1)
LIB_P = int(os.environ.get('TABBY_LIB_P', '8'))
LIB_PADMASK = os.environ.get('TABBY_LIB_PADMASK', '0') == '1'
LIB_PORRIDGE_BS = int(os.environ.get('TABBY_LIB_PORRIDGE_BS', '64'))
LIB_PORRIDGE_EVERY = int(os.environ.get('TABBY_LIB_PORRIDGE_EVERY', '2000'))
LIB_PORRIDGE_MAINT = os.environ.get('TABBY_LIB_PORRIDGE_MAINT', '0') == '1'
LIB_RINGTREE = os.environ.get('TABBY_LIB_RINGTREE', '0') == '1'
LIB_RING_I = int(os.environ.get('TABBY_LIB_RING_I', '0'))
LIB_RMK_KMAX = int(os.environ.get('TABBY_LIB_RMK_KMAX', '8'))
LIB_RMK_KMIN = int(os.environ.get('TABBY_LIB_RMK_KMIN', '1'))
LIB_P3R = int(os.environ.get('TABBY_LIB_P3R', '0'))

def _load_doc_bounds(dev=None):
    import numpy as _np
    _p = os.path.join(os.environ.get('MX_DATA_DIR', 'data/corpus_stream'), 'doc_bounds_4096.npy')
    try:
        _a = _np.load(_p)
        import torch as _t
        _t_ = _t.as_tensor(_a, dtype=_t.long)
        if dev is not None:
            _t_ = _t_.to(dev)
        globals()['_DOCB_SEC'] = _t_
        print('[DOCB] 文章边界已加载：n=%d（逐位置当前文章）' % _t_.numel(), flush=True)
        return _t_
    except Exception as _e:
        print('[DOCB] 加载失败：%r' % (_e,), flush=True)
        globals()['_DOCB_SEC'] = None
        return None
LIB_P3R_START = int(os.environ.get('TABBY_LIB_P3R_START', '2122484'))
LIB_P3R_GROW = os.environ.get('TABBY_LIB_P3R_GROW', '0') == '1'
LIB_P2 = os.environ.get('TABBY_LIB_P2', 'tree')
LIB_WIN_FREEZE = os.environ.get('TABBY_LIB_WIN_EPOCH_FREEZE', '1') == '1'
LIB_WINKEY = os.environ.get('TABBY_LIB_WINKEY', 'content')
LIB_VERBOSE = os.environ.get('TABBY_LIB_VERBOSE', '1') == '1'
_P3R_G = {'ids': None, 'i0': 0, 'n': 0, 'ch': 0, 'evicted': 0, 'emb': None, 'inv_tbl': None, 'last_pos': None, 'vocab': 50257, 'slots': 0, 'i0_win': 0, 'prev_end': 0, 'stage': {}, 'stage_miss': 0, 'win_ep': None, 'win_key': None}
LIB_VEC_DIM_STRICT = os.environ.get('TABBY_LIB_VEC_DIM_STRICT', '1') == '1'
_SEG = {}
_LIDX = {'proj': None, 'cap': 0, 'ch': 0, 'D': 0, 'PH': 0, 'HD': 0, 'dev': None, 'P': 8, 'SIG': 32, 'base': 0, 'm': 0, 'lv': [], 'upd': 0, 'ms': 0.0, 'alloc': 0, 'grow_n': 0, 'hard': 0, 'seg_n': 0, 'levels': 0, 'q_ok': 0}
_LIDX_NG = [True]

def _arange_c(a, b=None, device=None):
    if b is None:
        _n = int(a)
        return torch.arange(_n, device=device)
    (_n, _m) = (int(a), int(b))
    return torch.arange(_n * _m, device=device)

class _HostRing(object):
    """_FASTPROXY（2026-10-23）：环留 CPU，每步一次批量上传+ 缓存 ⇒ 读时零 GPU→CPU 同步
    病因：旧实现每次 __getitem__ 都要 int(k.min())/int(k.max()) ⇒ 每步几十次同步
             实测：步速 0.9 → 2.3 秒（+1.4 s）
    修法：GEN 变化时（每步 maintain 一次）才把用到的前缀上传一次；之后所有读走 GPU 缓存
    回退：TABBY_LIB_HOSTRING_CACHE=0
    """

    def __init__(self, t, dev):
        object.__setattr__(self, '_t', t)
        object.__setattr__(self, '_dev', dev)
        object.__setattr__(self, '_cache', None)
        object.__setattr__(self, '_gen', -1)
        object.__setattr__(self, '_n', 0)

    def bump(self, n=None):
        object.__setattr__(self, '_gen', object.__getattribute__(self, '_gen'))

    def set_gen(self, g, n=None):
        object.__setattr__(self, '_gen', int(g))
        if n is not None:
            object.__setattr__(self, '_n', int(n))

    def _gpu(self, need=0):
        """按当前 GEN 返回 GPU 副本（只在 GEN 变化或容量不足时上传）"""
        t = object.__getattribute__(self, '_t')
        dev = object.__getattribute__(self, '_dev')
        gen = object.__getattribute__(self, '_gen')
        n = max(int(object.__getattribute__(self, '_n')), int(need) + 1)
        c = object.__getattribute__(self, '_cache')
        if c is not None and object.__getattribute__(self, '_cache_gen') == gen:
            return c
        hi = int(t.shape[0]) if int(n) <= 0 else min(max(int(n), 1024), int(t.shape[0]))
        c = t[:hi].to(dev)
        object.__setattr__(self, '_hi', hi)
        object.__setattr__(self, '_cache', c)
        object.__setattr__(self, '_cache_gen', gen)
        return c

    def __getattr__(self, k):
        return getattr(object.__getattribute__(self, '_t'), k)

    def __len__(self):
        return int(object.__getattribute__(self, '_t').shape[0])

    def __getitem__(self, k):
        t = object.__getattribute__(self, '_t')
        dev = object.__getattribute__(self, '_dev')
        if isinstance(k, slice):
            try:
                return self._gpu()[k]
            except Exception:
                return t[k].to(dev)
        try:
            kk = k.to(torch.long)
            k_cpu = kk.detach().cpu()
            g = t.index_select(0, k_cpu.reshape(-1)).to(dev, non_blocking=True)
            return g.reshape(tuple(kk.shape) + tuple(t.shape[1:]))
        except Exception:
            try:
                return t[k].to(dev)
            except Exception:
                return t[k]

class FullLibrary(nn.Module):

    def __init__(self, dim=768, chunk=256, vocab=50257, ring_cap=None, P=8, nc=16):
        super().__init__()
        self.DIM = int(dim)
        self.ch = int(chunk)
        self.vocab = int(vocab)
        self.nc = int(nc)
        self.P = int(P)
        self.lib_dim = self.DIM
        self.lib_hcm_m = self.P
        self.lib_intra = False
        self.lib_pscale = 0.5
        self.lib_p2 = LIB_P2
        self.lib_p3r = int(ring_cap if ring_cap is not None else LIB_P3R)
        self.lib_p3r_win = 8
        self.p3r_slots = 0
        self.p3r_prev_end = 0
        self.p3r_stage = {}
        self.p3r_stage_miss = 0
        self._c_cache = None
        self._gate_said = False
        self._leafhash_said = False
        self._field_emb = None
        self.enabled = False
        self._cur_layer = 0
        self.lib_per_layer = os.environ.get('TABBY_LIB_PER_LAYER', '0') == '1'
        self._layer_step = -1
        self._prev_step_on = os.environ.get('TABBY_LIB_PREVSTEP', '0') == '1'
        self._prev_step_pos = None
        self._prev_step_abs = None
        self._tree_writeback = os.environ.get('TABBY_LIB_TREEWB', '1') == '1'
        self._tree_wb_cnt = 0
        self._tree_hit_cnt = 0
        self._VBM_BITS = int(os.environ.get('TABBY_LIB_VBM_BITS', '65536'))
        self._semtab_err_said = False
        self._semtab_said = False
        self._surp_said = False
        self._prev_src_idx = False
        self._libidx_rebase_said = False
        self.k_start_level = 0
        self.k_activation = 'relu'
        self._tree_top = None
        self._mem = None

    @property
    def p3r_i0(self):
        return int(_P3R_G.get('i0', 0))

    @p3r_i0.setter
    def p3r_i0(self, v):
        _P3R_G['i0'] = int(v)

    @property
    def p3r_n(self):
        return int(_P3R_G.get('n', 0))

    @p3r_n.setter
    def p3r_n(self, v):
        _P3R_G['n'] = int(v)

    @property
    def p3r_ch(self):
        return int(_P3R_G.get('ch', 0))

    @p3r_ch.setter
    def p3r_ch(self, v):
        _P3R_G['ch'] = int(v)

    @property
    def p3r_ids(self):
        return _P3R_G.get('ids')

    @p3r_ids.setter
    def p3r_ids(self, v):
        _P3R_G['ids'] = v
        if v is not None:
            _P3R_G['slots'] = int(v.shape[0])
            _P3R_G['ch'] = int(v.shape[1])

    def attach_embedding(self, w):
        self._field_emb = w
        _P3R_G['emb'] = w

    def enable(self, on=True):
        self.enabled = bool(on)
        if self.enabled:
            _P3R_G['vocab'] = int(self.vocab)
            self._p3r_ensure(self.ch, self.DIM, self._field_emb.device if self._field_emb is not None else torch.device('cuda'), torch.float32)

    def maintain(self, step=0):
        if not self.enabled:
            return
        _pdev = self._field_emb.device if getattr(self, '_field_emb', None) is not None else torch.device('cuda')
        _dm_ok = False
        try:
            if os.environ.get('TABBY_LIB_DECAYMAINT', '1') == '1':
                _dm_ok = bool(self._decay_maint(int(step), _pdev))
        except Exception:
            _dm_ok = False
        if not _dm_ok and LIB_PORRIDGE_MAINT and (int(step) % max(1, LIB_PORRIDGE_EVERY) == 0):
            try:
                self._porridge_maint(int(step), _pdev)
            except Exception as _pe:
                if not globals().get('_PORR_ERR'):
                    globals()['_PORR_ERR'] = True
                    import traceback as _tb2
                    print('[PORR-FIX] err %r' % (_pe,), flush=True)
                    print('[PORR-FIX] tb=%s' % (str(_tb2.format_exc())[:500],), flush=True)
        if globals().get('_LIB_FREEZE'):
            return
        try:
            _dev = self._field_emb.device if self._field_emb is not None else torch.device('cuda')
            if _LIDX.get('proj') is None:
                _cap = int(os.environ.get('TABBY_LIB_IDXCAP', '0')) or max(4096, int(self.p3r_n) + 64)
                self._libidx_ensure(self.p3r_ch, self.DIM, 1, 8, _dev, _cap)
                if not globals().get('_ENSURE_SAID'):
                    globals()['_ENSURE_SAID'] = True
                    print('[LIBIDX-ENSURE] proj 已建 cap=%d ⇒ 树可建' % _cap, flush=True)
            if _LIDX.get('proj') is not None:
                _PHu = int(_LIDX.get('PH', 0) or 0) or 8
                _HDu = int(_LIDX.get('HD', 0) or 0) or max(1, int(self.DIM) // max(1, _PHu))
                self._libidx_update(self.p3r_ch, self.DIM, _PHu, _HDu, _dev)
        except Exception as _ene:
            if not globals().get('_ENSURE_ERR'):
                globals()['_ENSURE_ERR'] = True
                print('[LIBIDX] ensure/update err %r' % (_ene,), flush=True)
                if not globals().get('_LIBIDXTB2_SAID'):
                    globals()['_LIBIDXTB2_SAID'] = True
                    try:
                        import traceback as _tbi
                        print('[LIBIDX-TB] %s' % (str(_tbi.format_exc()).replace(chr(10), ' | ')[:1600],), flush=True)
                    except Exception:
                        pass

    def query(self, tok, q_abs, hidden=None):
        """完整查询：
        ① 四表（pos/pos2/倒排/当前文章/4096-512）
        ② 四表命中 ⇒ 直接返回
        ③ 四表全空 ⇒ 下降树
        ④ 树出结果 ⇒ 写回四表
        """
        if not self.enabled or self._field_emb is None:
            return None
        ids = _P3R_G.get('ids')
        if ids is None or self.p3r_n <= 0:
            return None
        flat = ids.reshape(-1)
        if self.lib_per_layer:
            if self._cur_layer == self._layer_step:
                return None
            self._layer_step = self._cur_layer
        lp = _P3R_G.get('last_pos')
        if lp is None:
            return None
        pos = lp[tok.long().clamp(0, self.vocab - 1)]
        ok = (pos >= 0) & (pos < q_abs)
        try:
            globals().setdefault('_QSTAT_N', [0])
            _QSTAT_N[0] += 1
            if _QSTAT_N[0] <= 5 or _QSTAT_N[0] % 500 == 0:
                _posmax = int(pos.max()) if pos.numel() > 0 else -1
                _posmin = int(pos.min()) if pos.numel() > 0 else -1
                _qmax = int(q_abs.max()) if q_abs.numel() > 0 else -1
                print('[QSTAT] n=%d tok=%s pos[min=%d max=%d] q_abs[max=%d] ok=%d/%d lpnz=%d' % (_QSTAT_N[0], tuple(tok.shape), _posmin, _posmax, _qmax, int(ok.sum()) if ok is not None else -1, pos.numel(), int((pos >= 0).sum())), flush=True)
        except Exception as _qerr:
            globals().setdefault('_QERR', [0])[0] += 1
            if globals()['_QERR'][0] <= 3:
                print('[QUERY-ERR] %r' % (_qerr,), flush=True)
                import traceback as _tbq
                _tbq_lines = str(_tbq.format_exc()).split(chr(10))
                print('[QUERY-TB] %s' % (' @@ '.join(_tbq_lines[-4:])[:400],), flush=True)
            pass
        _ok_art = ok
        if os.environ.get('TABBY_LIB_CURDOC', '1') == '1':
            _use_db = os.environ.get('TABBY_LIB_DOCBOUNDS', '1') == '1'
            _db = globals().get('_DOCB_SEC')
            if _use_db and _db is not None:
                try:
                    _db_d = _db.to(q_abs.device) if hasattr(_db, 'to') else _db
                    _starts = _db_d[torch.searchsorted(_db_d, q_abs.reshape(-1), right=True) - 1].clamp(min=0)
                    _starts = _starts.reshape(q_abs.shape).to(pos.dtype)
                    _ok_art = ok & (pos >= _starts)
                except Exception as _qerr:
                    globals().setdefault('_QERR', [0])[0] += 1
                    if globals()['_QERR'][0] <= 3:
                        print('[QUERY-ERR] %r' % (_qerr,), flush=True)
                        import traceback as _tbq
                        _tbq_lines = str(_tbq.format_exc()).split(chr(10))
                        print('[QUERY-TB] %s' % (' @@ '.join(_tbq_lines[-4:])[:400],), flush=True)
                    _ok_art = ok
            else:
                _cds = int(globals().get('_CUR_DOC_START', 0) or 0)
                if _cds > 0:
                    _ok_art = ok & (pos >= _cds)
        _K_INV = int(os.environ.get('TABBY_LIB_CANDK', '8'))
        _inv = _P3R_G.get('inv_tbl')
        _inv_ok = None
        if _inv is not None and _K_INV >= 2:
            try:
                _inv_K = int(_inv.shape[1]) if _inv.dim() > 1 else 0
                if _inv_K >= 2:
                    _tin = tok.long().clamp(0, self.vocab - 1)
                    _ip = _inv[_tin]
                    _ip = _ip.reshape(_ip.shape[0], _ip.shape[1], -1) if _ip.dim() == 3 else _ip.reshape(_ip.shape[0], _ip.shape[1], _inv_K)
                    _iok = (_ip >= 0) & (_ip < q_abs.unsqueeze(-1))
                    _ipmax = torch.where(_iok, _ip, torch.full_like(_ip, -1)).amax(dim=-1)
                    _inv_ok = _ipmax >= 0
                    ok = ok | _inv_ok
                    pos = torch.where(ok, pos, _ipmax)
            except Exception as _qerr:
                globals().setdefault('_QERR', [0])[0] += 1
                if globals()['_QERR'][0] <= 3:
                    print('[QUERY-ERR] %r' % (_qerr,), flush=True)
                    import traceback as _tbq
                    _tbq_lines = str(_tbq.format_exc()).split(chr(10))
                    print('[QUERY-TB] %s' % (' @@ '.join(_tbq_lines[-4:])[:400],), flush=True)
                _inv_ok = None
        if os.environ.get('TABBY_LIB_WIN512', '1') == '1':
            try:
                _W_in = int(os.environ.get('TABBY_LOCALWIN', '512'))
                _W_out = int(os.environ.get('TABBY_SEQ', '4096'))
                _dist = q_abs - pos
                _ok_w = ok & (_dist >= _W_in) & (_dist < _W_out)
                ok = ok | _ok_w
            except Exception as _qerr:
                globals().setdefault('_QERR', [0])[0] += 1
                if globals()['_QERR'][0] <= 3:
                    print('[QUERY-ERR] %r' % (_qerr,), flush=True)
                    import traceback as _tbq
                    _tbq_lines = str(_tbq.format_exc()).split(chr(10))
                    print('[QUERY-TB] %s' % (' @@ '.join(_tbq_lines[-4:])[:400],), flush=True)
                pass
        if self._prev_step_on and self._prev_step_pos is not None and (self._prev_step_abs is not None):
            _T_cur = int(q_abs.shape[1])
            _T_prev = int(self._prev_step_abs.shape[1])
            _T_min = min(_T_cur, _T_prev)
            if _T_min == _T_cur and _T_min == _T_prev and (_T_min > 0):
                _p_ok = (self._prev_step_pos >= 0) & (self._prev_step_abs < q_abs)
                if bool(_p_ok.any()):
                    pos = torch.where(ok, pos, self._prev_step_pos)
                    ok = ok | _p_ok
        if os.environ.get('TABBY_Q_SYNC', '0') == '1':
            if not bool(ok.any()):
                self._prev_step_pos = None
                self._prev_step_abs = None
                return None
        self._prev_step_pos = pos.detach()
        self._prev_step_abs = q_abs.detach()
        _treelive = os.environ.get('TABBY_LIB_TREELIVE', '1') == '1'
        _treeprobe = os.environ.get('TABBY_LIB_TREEPROBE', '0') == '1'
        if not _treelive:
            if not globals().get('_TREESAFE_SAID'):
                globals()['_TREESAFE_SAID'] = True
                print('[LIB-TREESAFE] 树路径已禁用（骨架不完整）⇒ 四表正常返回', flush=True)
            return (pos, ok, 'four_tables')
        _need_tree = True
        if _treeprobe:
            try:
                _need_tree = not bool(ok.any())
            except Exception as _qerr:
                globals().setdefault('_QERR', [0])[0] += 1
                if globals()['_QERR'][0] <= 3:
                    print('[QUERY-ERR] %r' % (_qerr,), flush=True)
                    import traceback as _tbq
                    _tbq_lines = str(_tbq.format_exc()).split(chr(10))
                    print('[QUERY-TB] %s' % (' @@ '.join(_tbq_lines[-4:])[:400],), flush=True)
                _need_tree = True
        if not _need_tree:
            return (pos, ok, 'four_tables')
        try:
            _lv = _LIDX.get('lv')
            if _lv and len(_lv) > 0:
                qb = None
                if hidden is not None:
                    try:
                        (_Bt, _Tt, _Dt) = hidden.shape
                        _PHq = int(_LIDX.get('PH', 8) or 8)
                        _HDq = int(_LIDX.get('HD', 96) or 96)
                        _ncq = int(_Tt) // max(1, int(self.ch))
                        if _PHq * _HDq == int(_Dt) and _ncq > 0 and (int(_Tt) % max(1, int(self.ch)) == 0):
                            _qr = hidden.reshape(_Bt, _ncq, int(self.ch), _PHq, _HDq).permute(0, 3, 1, 2, 4)
                            _cw = _arange_c(1, int(self.ch) + 1, device=hidden.device, dtype=_qr.dtype).reshape(1, 1, 1, int(self.ch), 1)
                            qb = _qr.cumsum(dim=3) / _cw
                    except Exception as _qerr:
                        globals().setdefault('_QERR', [0])[0] += 1
                        if globals()['_QERR'][0] <= 3:
                            print('[QUERY-ERR] %r' % (_qerr,), flush=True)
                            import traceback as _tbq
                            _tbq_lines = str(_tbq.format_exc()).split(chr(10))
                            print('[QUERY-TB] %s' % (' @@ '.join(_tbq_lines[-4:])[:400],), flush=True)
                        qb = None
                if qb is not None:
                    _P = int(_LIDX.get('P', 8) or 8)
                    _nc = int(_ncq) if '_ncq' in dir() and int(_ncq) > 0 else int(self.nc)
                    _ch = int(self.ch)
                    _seg_i = int(q_abs.reshape(-1)[-1].item()) // max(1, _ch) if q_abs.numel() > 0 else 0
                    _bloom = _LIDX.get('bloom')
                    _vbm = _LIDX.get('vbm')
                    (_sel_leaf, _leaf_sc, _tree_top) = self.tree_descend(qb, _lv, _P, _nc, _ch, _seg_i, has_tok=None, last5=None, qn=1, q_tok=tok, bloom=_bloom, vbm=_vbm)
                    seg = _sel_leaf
                    if self._tree_writeback and seg is not None:
                        self._tree_wb_cnt += 1
                        try:
                            _lp2 = _P3R_G.get('last_pos')
                            if _lp2 is not None:
                                _seg_pos = seg.reshape(-1).to(torch.long) * self.ch
                                _toks = tok.reshape(-1).to(torch.long).clamp(0, self.vocab - 1)
                                _lp2.scatter_reduce_(0, _toks, _seg_pos, reduce='amax', include_self=True)
                                if os.environ.get('TABBY_LIB_TREEWB_INV', '1') == '1':
                                    try:
                                        _iv2 = _P3R_G.get('inv_tbl')
                                        if _iv2 is not None and _iv2.dim() == 2 and (_iv2.shape[1] >= 2):
                                            _K2 = int(_iv2.shape[1])
                                            _iv2[:, 1:] = _iv2[:, :-1].clone()
                                            _iv2[_toks, 0] = _seg_pos
                                    except Exception as _qerr:
                                        globals().setdefault('_QERR', [0])[0] += 1
                                        if globals()['_QERR'][0] <= 3:
                                            print('[QUERY-ERR] %r' % (_qerr,), flush=True)
                                            import traceback as _tbq
                                            _tbq_lines = str(_tbq.format_exc()).split(chr(10))
                                            print('[QUERY-TB] %s' % (' @@ '.join(_tbq_lines[-4:])[:400],), flush=True)
                                        pass
                        except Exception as _qerr:
                            globals().setdefault('_QERR', [0])[0] += 1
                            if globals()['_QERR'][0] <= 3:
                                print('[QUERY-ERR] %r' % (_qerr,), flush=True)
                                import traceback as _tbq
                                _tbq_lines = str(_tbq.format_exc()).split(chr(10))
                                print('[QUERY-TB] %s' % (' @@ '.join(_tbq_lines[-4:])[:400],), flush=True)
                            pass
                    self._prev_step_pos = None
                    self._prev_step_abs = None
                    _leafv = _sel_leaf.reshape(-1).to(torch.long) if _sel_leaf is not None else None
                    if _leafv is None:
                        return (pos, ok, 'four_tables')
                    _tpos = (_leafv * int(self.ch)).clamp(min=0)
                    _tok_ = tok.reshape(-1).to(torch.long).clamp(0, int(self.vocab) - 1)
                    _pmax = torch.full((int(self.vocab),), -1, dtype=torch.long, device=dev)
                    _pmax.scatter_reduce_(0, _tok_, _tpos, reduce='amax', include_self=True)
                    _pos_t = _pmax[_tok_].reshape(tok.shape)
                    _ok_t = (_pos_t >= 0) & (_pos_t < q_abs.reshape(-1).to(_pos_t.dtype).reshape(_pos_t.shape))
                    return (_pos_t, _ok_t, 'tree')
        except Exception as _tbe:
            if not globals().get('_TREEBACK_SAID'):
                globals()['_TREEBACK_SAID'] = True
                print('[LIB-TREEBACK] 树失败回退四表: %r' % (_tbe,), flush=True)
        self._prev_step_pos = None
        self._prev_step_abs = None
        return (pos, ok, 'four_tables')

    def tail(self, n):
        ids = _P3R_G.get('ids')
        if ids is None or self.p3r_n == 0:
            return None
        return ids.reshape(-1)[:int(n)]

    @staticmethod
    def tree_levels(nc, P):
        """① 层数 = ⌈log_P(段数)⌉ + 1 —— 由段数算出（AUDIT17 ① 判据：必须有循环推出）"""
        (L, n, P) = (1, int(nc), max(2, int(P)))
        while n > 1:
            n = (n + P - 1) // P
            L += 1
        return L

    @staticmethod
    def pyramid_build(S, P):
        """⑮ 摘要金字塔：第 0 层 = 段签名；第 l 层 = 每 P 个下层节点求和再归一化
           零可学参数（只有 sum + normalize，AUDIT17 ⑮ 判据：不能有 nn.Parameter 参与）"""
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
        """T1：段内直接比对 —— 逐段归约，不物化 65536 格
        CPU 等价：7/7 组配置逐位一致（nc=2/4/8/16 × ch=8/16/32/256 × V=8/16/64/50257）
        语义：(B,nc,ch,nc) —— [b,c,t,j] = 段 j 内、严格过去的、最后一个同字的全局位置
        """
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
        if _o.environ.get('TABBY_LIB_DBLOOM', '1') != '1':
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
        if bl is None or _o.environ.get('TABBY_LIB_DBLOOM', '1') != '1':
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
        """② 逐级下降：每层只在当前节点的 P 个子节点里比 ⇒ 总比较 = P × 层数
           ⑭ 树层用模糊匹配= 归一化摘要的点积（上层没有精确内容）
           因果：某节点可用 ⇔ 它覆盖的全部段都已退役（严格 < 查询所在段）"""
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
        """按环容量预分配索引；`proj` 是**固定随机投影**（零可学参数，⑮ 判据）。

        签名口径：段原文 → `_p3r_vec`（主干 embed + 本层 norm）→ 逐头求和 → 投影 → 再归一化。
          节点签名**对头取了和**（⑭：树只做"粗·模糊"筛，头维留给粥内哈希那级去精定）
          ⇒ 每节点 SIG 维（不是 PH×SIG）⇒ 内存再省 PH 倍。
        """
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
        """ TABBY_FIXCLEAR：随环预分配三张表
        ① 段摘要（segsig，IDF 加权，SIG 维 fp16）② 位图倒排（vbm，第2层往上）③ 双布隆（bloom，bit 打包）
        """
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
        """9-1：几何扩容。只增不改语义 —— 第 l 层节点下标 i 恒对应叶子集
        `[i·P^l, (i+1)·P^l)`，与总容量无关 ⇒ 扩容 = 换更大的数组 + **按下标原样搬**。
        """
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

    def _porridge_maint(self, step, dev, sig_force=False):
        if os.environ.get('TABBY_LIB_PORRIDGE_MAINT', '0') != '1':
            return 0
        g = _LIDX
        if g.get('proj') is None:
            return 0
        _N = max(1, int(os.environ.get('TABBY_LIB_PORRIDGE_EVERY', '2000')))
        try:
            globals().setdefault('_PORR_N', [0])
            _PORR_N[0] += 1
            if _PORR_N[0] <= 3 or _PORR_N[0] % 5 == 0:
                print('[PORRIDGE-RUN] 第%d次粥摘要重算 step=%d N=%d' % (_PORR_N[0], int(step), int(_N)), flush=True)
        except Exception:
            pass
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

    def _libidx_seg_sig(self, rows, ch, D, PH, HD, dev):
        _it0 = time.perf_counter() if os.environ.get('TABBY_LIB_INSTR') == '1' else None
        try:
            return self._libidx_seg_sig_impl(rows, ch, D, PH, HD, dev)
        finally:
            if _it0 is not None:
                _SEG['sig_cnt'] = _SEG.get('sig_cnt', 0) + 1
                _SEG['sig_ms'] = _SEG.get('sig_ms', 0.0) + (time.perf_counter() - _it0) * 1000.0

    def _libidx_seg_sig_impl(self, rows, ch, D, PH, HD, dev):
        """第 0 层签名（按需现算，不常驻）：段原文 → `_p3r_vec` → 求和（逐头+逐token）→
        固定投影 → **再归一化**。⑮ 口径：「求和再归一化，没有任何可学参数」。
        因果：`rows` 是**环行**，环里只有已退役段 ⇒ 签名只含严格过去的原文。"""
        g = _LIDX
        _r0 = rows.reshape(-1).to(torch.long)
        _BS = int(os.environ.get('TABBY_LIB_IDXBATCH', '512'))
        if _BS > 0 and int(_r0.numel()) > _BS:
            _outs = []
            for _i in range(0, int(_r0.numel()), _BS):
                _outs.append(self._libidx_seg_sig(_r0[_i:_i + _BS], ch, D, PH, HD, dev))
            return torch.cat(_outs, dim=0)
        _r = _r0
        _ids = self.p3r_ids[_r].to(torch.long)
        _x = self._p3r_vec(_ids.reshape(-1))
        _Dreal = int(_x.shape[-1])
        _xr = _x.reshape(_r.numel(), int(ch), _Dreal)
        if os.environ.get('TABBY_LIB_IDFW', '1' if os.environ.get('TABBY_ENIDF', '1') == '1' else '0') == '1':
            try:
                _n_now = int(getattr(self, 'p3r_n', 0) or 0)
                _cache = g.get('idf_cache')
                _inc_on = os.environ.get('TABBY_INCFREQ', '1') == '1'
                if _cache is None or _cache[0] != _n_now:
                    _prev = _cache
                    if _inc_on and _prev is not None and (_prev[0] < _n_now) and (_n_now - _prev[0] <= 4096) and (_prev[2] is not None):
                        _newids = self.p3r_ids[max(int(_prev[0]), 0):_n_now].reshape(-1).to(torch.long)
                        _cnt = _prev[2].clone()
                        if _newids.numel():
                            _cnt = _cnt + torch.bincount(_newids.clamp(min=0), minlength=50257).to(torch.float32)
                        _N = float(_prev[3]) + float(_newids.numel())
                    else:
                        _all = self.p3r_ids[:max(_n_now, 0)].reshape(-1).to(torch.long)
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
                    try:
                        if _idf is not None:
                            g['idf_cache'] = (_n_now, _idf, _cnt, _N)
                    except NameError:
                        pass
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
                _Dv = int(_xr.shape[-1])
                if int(PH) * int(HD) == _Dv:
                    _s = (_xr * _w.unsqueeze(-1)).sum(dim=1).reshape(_r.numel(), int(PH), int(HD)).sum(dim=1)
                else:
                    _s = (_xr * _w.unsqueeze(-1)).sum(dim=1)
            except Exception as _idf_e:
                _s = _xr.sum(dim=1).reshape(_r.numel(), int(PH), int(HD)).sum(dim=1)
                if g.get('idf_err') is None:
                    g['idf_err'] = repr(_idf_e)[:60]
        else:
            _Dv2 = int(_xr.shape[-1])
            if int(PH) * int(HD) == _Dv2:
                _s = _xr.sum(dim=1).reshape(_r.numel(), int(PH), int(HD)).sum(dim=1)
            else:
                _s = _xr.sum(dim=1)
        _din = int(_s.shape[-1])
        _pj = g.get('proj')
        if _pj is None or int(_pj.shape[0]) != _din:
            _sigg = max(4, int(LIB_IDX_SIG))
            _gg2 = torch.Generator().manual_seed(20260929)
            _pj = torch.randn(_din, _sigg, generator=_gg2).to(_s.device)
            g['proj'] = _pj
            if not globals().get('_PROJFIX_SAID'):
                globals()['_PROJFIX_SAID'] = True
                print('[LIBIDX] proj 已按实际输入维重建: in=%d out=%d' % (_din, _sigg), flush=True)
        _sp = _s @ g['proj']
        _sp = _sp / _sp.norm(dim=-1, keepdim=True).clamp(min=EPS)
        return _sp

    def _decay_maint(self, step, dev):
        """ TABBY_LIB_DECAYMAINT：新版衰减驱动的增量粥维护 
        ：「按照衰减做一个维护评分」「接近掉到0就得维护
          防止掉到容忍度下」「维护完后衰减预算就拉满了
          这时候就不是单调曲线了」「上层节点也要维护
          不过就维护牽扯到的就行」
        数学：锯齿波 s_i(t) in [1, 1-lambda*P]，P=N/B
          要求谷底 1-lambda*N/B >= theta => B >= lambda*N/(1-theta)
        实现：游标轮转（连续区间）+ 上层区间天然去重（总成本 B*(1+1/(P-1))）
        回退：TABBY_LIB_DECAYMAINT=0（默认）
        """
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
                    _r0 = _arange_c(1, device=dev) + int(_i0)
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
                try:
                    _sg = self._libidx_seg_sig(_idx, g['ch'], g['D'], g['PH'], g['HD'], dev)
                except Exception:
                    _sg = None
                if _sg is None:
                    _done += int(_b)
                    continue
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
                    _ch = torch.arange(int(_fs), int(_fe), device=dev)
                    if int(_ch.numel()) == 0:
                        break
                    _sub = self._libidx_seg_sig(_ch, g['ch'], g['D'], g['PH'], g['HD'], dev)
                    _cnt = int(_sub.shape[0]) // _pw
                    if _cnt <= 0:
                        break
                    _rows = int(_sub.shape[0]) // int(_pw)
                    if _rows <= 0:
                        continue
                    _sub = _sub[:_rows * _pw].reshape(_rows, _pw, -1).sum(dim=1)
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
            if not globals().get('_TBGATE_SAID'):
                globals()['_TBGATE_SAID'] = True
                try:
                    import traceback as _tbd
                    print('[DECAY-TB] %s' % (str(_tbd.format_exc()).replace('\n', ' | ')[:700],), flush=True)
                except Exception:
                    pass
            return 0

    def _porridge_maint(self, step, dev, sig_force=False):
        if os.environ.get('TABBY_LIB_PORRIDGE_MAINT', '0') != '1':
            return 0
        g = _LIDX
        if g.get('proj') is None:
            return 0
        _N = max(1, int(os.environ.get('TABBY_LIB_PORRIDGE_EVERY', '2000')))
        try:
            globals().setdefault('_PORR_N2', [0])
            _PORR_N2[0] += 1
            if _PORR_N2[0] <= 3 or _PORR_N2[0] % 5 == 0:
                print('[PORRIDGE-RUN] 第%d次 step=%d N=%d' % (_PORR_N2[0], int(step), int(_N)), flush=True)
        except Exception:
            pass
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
        _DB_ON = os.environ.get('TABBY_LIB_DBLOOM', '1') == '1'
        _t0 = time.perf_counter()
        _P = int(g['P'])
        lv = g['lv']
        try:
            self._vbm_alloc(g, lv, dev)
        except Exception as _ve2:
            if g.get('vbm_err') is None:
                g['vbm_err'] = repr(_ve2)[:80]
        _ar = _arange_c(_P, device=dev)
        par1 = torch.unique(torch.arange(int(m), int(n), device=dev) // _P)
        G = int(par1.numel())
        kids = (par1.reshape(-1, 1) * _P + _ar).reshape(-1)
        kvalid = kids < n
        sig = self._libidx_seg_sig(kids.clamp(max=max(n - 1, 0)), ch, D, PH, HD, dev)
        sig = torch.where(kvalid.reshape(-1, 1), sig, torch.zeros_like(sig))
        s = sig.reshape(G, _P, -1).sum(dim=1)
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
            s2 = kv.reshape(G2, _P, -1).sum(dim=1)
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

    def _vbm_alloc(self, g, lv_nodes, dev):
        """为每层分配词表位图：( 节点数, 798 ) int64（每格只用 63 位，避开符号位）"""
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
        chans = self.p3r_ids[m:n]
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
        chans = self.p3r_ids[m:n]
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

    def reset_p3r(self):
        """清空驻留区（自检 / A-B / 新会话**必须**调；否则跨次前向互相污染）。

         C5-1（2026-09-29）：环一清，**索引表 `last_pos` 必须一起清** 
          病根（源码级定位）：环内容清空 + 绝对原点归零，而 `last_pos` 仍留着
          「上一世」的绝对位置 ⇒ 表指向的格子在**新环里存的是别的字**
          ⇒ 不是"取不到"，是"取回来是错的字"⇒ 门/指针信它 = 抄错。
          回退：`TABBY_LIB_IDX_RESET=0`。
        """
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

    def _p3r_ensure(self, ch, D, dev, dt):
        """惰性建环：容量 LIB_P3R_SLOTS 段（与窗口 Tp 无关）。chunk 变了必须重建。

         坑（我已踩过并定位）：重建**只能清环内容，绝不能动会话绝对游标** `p3r_i0_win`。
           首版这里写的是 `self.reset_p3r()`，于是每次 chunk/D/dev 变化都顺带把"窗口绝对起点"
           清零 ⇒ 每个前向都从 0 重新起算 ⇒ `_nret = 0 - prev_end ≤ 0` 恒成立 ⇒
           **驻留区永远写不进任何段**（实测 8 个窗口后 used=0，跨窗取回率结构上恒 0）。
           地址原点是**会话级**语义，环容量是**存储级**语义，两者必须解耦。
        """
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
            _hostring = os.environ.get('TABBY_LIB_HOSTRING', '0') == '1'
            if _hostring:
                try:
                    _raw = torch.zeros(S, ch, dtype=torch.int32 if _ri32 else torch.int64, device='cpu', pin_memory=True)
                    self.p3r_ids = _HostRing(_raw, torch.device(dev))
                    print('[HOSTRING] 记忆环已放主机固定内存S=%d ch=%d dtype=%s ⇒ 省 %.2f GB 显存' % (S, ch, 'int32' if _ri32 else 'int64', S * ch * (4 if _ri32 else 8) / 2 ** 30), flush=True)
                except Exception as _he0:
                    print('[HOSTRING] 失败回退显存: %r' % (_he0,), flush=True)
                    _hostring = False
                    self.p3r_ids = torch.zeros(S, ch, dtype=torch.int32 if _ri32 else torch.int64, device=dev)
            else:
                self.p3r_ids = torch.zeros(S, ch, dtype=torch.int32 if _ri32 else torch.int64, device=dev)
            self._ring_host = _hostring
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

    def _range_match(self, lo, hi, q, ids_flat, inv_tbl, K=None):
        """在lo,hi)范围内找该字的位置（严格 < q）⇒ 返回最近的一个（-1=无）"""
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
        if os.environ.get('TABBY_LIB_CURDOC', '1') == '1':
            _pre = globals().get('_EOT_LAST_INBLK', None)
            _prep = globals().get('_EOT_POS0_OF', None)
            if _pre is not None and _prep is not None and (int(_prep) == int(pos0)):
                try:
                    if int(_pre) >= 0:
                        globals()['_CUR_DOC_START'] = int(_pre)
                    elif int(globals().get('_CUR_DOC_START', 0) or 0) == 0:
                        globals()['_CUR_DOC_START'] = int(pos0)
                except Exception:
                    pass
            else:
                try:
                    _eot = int(os.environ.get('TABBY_EOT_ID', '50256'))
                    _flat = ids_blk.reshape(-1).to(torch.long)
                    _is_eot = _flat == _eot
                    if bool(_is_eot.any()):
                        _idx = int(_is_eot.nonzero().reshape(-1)[-1].item())
                        globals()['_CUR_DOC_START'] = int(pos0) + _idx + 1
                    elif int(globals().get('_CUR_DOC_START', 0) or 0) == 0:
                        globals()['_CUR_DOC_START'] = int(pos0)
                except Exception:
                    pass
        if os.environ.get('TABBY_WRGUARD2', '1') == '1':
            try:
                _wg = globals().setdefault('_WR_GUARD2', {})
                _st = int(_P3R_G.get('_WR_STEP', globals().get('_WR_STEP', 0)) or 0)
                try:
                    globals().setdefault('_WSDBG_N', [0])
                    if _WSDBG_N[0] < 10:
                        _WSDBG_N[0] += 1
                        print('[WSDBG] _WR_STEP=%d guard_step=%r pos0=%d' % (_st, _wg.get('step'), int(pos0)), flush=True)
                except Exception:
                    pass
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
            try:
                globals().setdefault('_P3RDBG_N', [0])
                _P3RDBG_N[0] += 1
                if _P3RDBG_N[0] <= 8:
                    print('[P3RDBG] n=%d pos0=%d abs[min=%d max=%d] shape=%s' % (_P3RDBG_N[0], int(pos0), int(_abs.min()), int(_abs.max()), tuple(_abs.shape)), flush=True)
            except Exception:
                pass
            _flat_id = ids_blk.reshape(-1).clamp(0, _lp.numel() - 1)
            _flat_p = _abs.reshape(-1)
            _flat_id = _flat_id.to(torch.long)
            _flat_p = _flat_p.to(torch.long)
            try:
                _old_v = _lp.gather(0, _flat_id)
            except Exception:
                _old_v = None
            _lp.scatter_reduce_(0, _flat_id, _flat_p, reduce='amax', include_self=True)
            try:
                _K = int(os.environ.get('TABBY_LIB_CANDK', '8') or 8)
                _iv = _P3R_G.get('inv_tbl')
                if _iv is None or int(_iv.shape[0]) != int(_lp.numel()) or int(_iv.shape[1]) != _K:
                    _iv = torch.full((int(_lp.numel()), _K), -1, dtype=torch.long, device=_lp.device)
                    _P3R_G['inv_tbl'] = _iv
                if _K > 1:
                    _iv[:, 1:] = _iv[:, :-1].clone()
                _iv[:, 0] = _lp.clone()
            except Exception:
                pass
            _ck = int(os.environ.get('TABBY_LIB_CANDK', '1') or 1)
            if _ck >= 2:
                _lp2 = _P3R_G.get('last_pos2')
                if _lp2 is None or _lp2.numel() != _lp.numel():
                    _lp2 = torch.full_like(_lp, -1)
                    _P3R_G['last_pos2'] = _lp2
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
                if _old_v is not None:
                    _newer = _flat_p > _old_v
                    _lp2.scatter_reduce_(0, _flat_id[_newer], _old_v[_newer], reduce='amax', include_self=True)
            else:
                _lp.scatter_reduce_(0, _flat_id, _flat_p, reduce='amax', include_self=True)
        except Exception as _e:
            print('[V6-O1] 索引更新失败: %r' % _e, flush=True)
        _ev_hit = False
        a = int(pos0) // self.p3r_ch
        if globals().get('_LIB_FREEZE'):
            return
        for _o in range(x_blk.shape[0]):
            k = a + _o
            j = k - self.p3r_i0
            if 0 <= j < self.p3r_n and j < S:
                _HostRing.__getattribute__(self.p3r_ids, '_t')[j] = ids_blk[_o].to(torch.int32)
                continue
            w = (self.p3r_i0 + self.p3r_n) % S
            _HostRing.__getattribute__(self.p3r_ids, '_t')[w] = ids_blk[_o].to(torch.int32)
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

    def _p3r_prev_session(self, ip_win, win0, Tp, prev_in_win, W, dev):
        """架构令②后段：**会话级**"上次出现"查询（窗口内 ∪ 驻留区）。

        为什么必须有它（一手实测的根因，不是我推测的）：
          `_prev_and_trig` 只在**当前窗口**里找同 token 的上一次出现 ⇒
          窗口外的原文即使已被 P3R 逐字保存，`prev_pos` 仍是 −1 ⇒
          门（`gate_src=exact(有严格过去同字)`）根本不开 ⇒
          实测 `ptr_exact_frac=0.376`、跨窗副本区取字 = 0。
          ⇒ **驻留区让"取得到"，但"找得着"必须靠本函数补上。两者缺一不可。**

        参数
          prev_in_win : (B,Tp) 窗口内上次出现（相对位置，−1=无）—— 由 `_prev_and_trig` 给出
          W           : P6 触发窗口（token）
        返回
          (prev_abs, trig)
            prev_abs : (B,Tp) **绝对**位置的最近一次同字出现；无则 −1（严格 < 查询位置）
            trig     : (B,Tp) 「有同字 且 距离 > W」——窗口外命中必然满足距离 > W
        因果：窗口内候选严格 < q（老口径保证）；驻留区只含**已退役段**，
          其全部位置 < 本窗口起点 ≤ q ⇒ 两条来源都严格因果。
        """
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
            _tok = self.p3r_ids[:_n].reshape(-1).to(torch.long)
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
                _tk3 = self.p3r_ids[:_nn3].reshape(-1).to(torch.long)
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
                _tk = self.p3r_ids[:_nn].reshape(-1).to(torch.long)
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

    def _p3r_vec(self, ids):
        """V6（方案乙）：token id ⇒ 向量。
        用当前模型的 embedding（全局共享）+ 该层自己的 norm2当投影。
        ⇒ 每层天然不同（norm2 本来就是该层表示空间的入口），且不新增参数。
        ⇒ 永不陈旧：环里只存文字，向量每次现算。"""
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

    def _p3r_proj_ensure(self, D, dev, xp_dt=None):
        """V6：每层一个可学投影—— 把 embedding 映射到该层表示。惰性创建。"""
        pr = getattr(self, 'p3r_proj', None)
        _blk = os.environ.get('TABBY_P3R_BLKDIAG', '1') == '1'
        _PHb = int(getattr(self, 'lib_PH', 0) or 0) or 8
        if _blk and _PHb > 1 and (D % _PHb == 0):
            _HDb = D // _PHb
            pr = getattr(self, 'p3r_proj_blk', None)
            if pr is None or tuple(pr.shape) != (_PHb, _HDb, _HDb):
                pr = torch.eye(_HDb, device=dev, dtype=torch.float32).expand(_PHb, _HDb, _HDb).clone()
                if not hasattr(self, '_p3r_proj_blk_buf'):
                    self.register_buffer('_p3r_proj_blk_buf', pr.detach().clone(), persistent=False)
                self.p3r_proj_blk = self._p3r_proj_blk_buf
                try:
                    pass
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
__all__ = ['FullLibrary', '_P3R_G', '_LIDX', '_LIDX_NG']
