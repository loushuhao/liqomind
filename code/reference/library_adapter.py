"""Adapter between the model and the library branch. The released arms run with the library off, so this module is imported but not exercised."""
import os
import torch
from tabby_library_full import _P3R_G, _LIDX, _LIDX_NG
_LIB = {}
_EMB = {}

def _env(k, d=None):
    return os.environ.get(k, d)

def set_embedding(w):
    """matrix_run 的 embedding hook 调用（与 get_library 谁先都行）。"""
    _EMB['w'] = w
    lib = _LIB.get('main')
    if lib is not None:
        lib.attach_embedding(w)
    return True

def _lib_alpha(k):
    """库 K 的可学放大因子（初值 1.0 ⇒ 逐位不变）"""
    try:
        if str(os.environ.get('TABBY_LIB_ALPHA', '1')) != '1':
            return k
        _a = globals().get('_LIB_ALPHA_P')
        if _a is None:
            import torch as _t
            _a = _t.nn.Parameter(_t.ones(1, device=k.device))
            globals()['_LIB_ALPHA_P'] = _a
        return k * _a.reshape(())
    except Exception:
        return k

def get_library(dim=768, chunk=None, vocab=50257, ring_cap=None, N=8, K=8, device=None):
    """完整版单例。"""
    key = 'main'
    if key in _LIB:
        return _LIB[key]
    from tabby_library_full import FullLibrary
    ch = int(chunk if chunk is not None else _env('TABBY_CHUNK', '256'))
    cap = int(ring_cap if ring_cap is not None else _env('TABBY_LIB_P3R', '2122484'))
    lib = FullLibrary(dim=int(dim), chunk=ch, vocab=int(vocab), ring_cap=cap, P=int(_env('TABBY_LIB_IDX_P', '8')), nc=int(_env('TABBY_MEM_NC', '16')))
    try:
        if str(_env('TABBY_LIB_ALPHA', '1')) == '1' and globals().get('_LIB_ALPHA_P') is None:
            import torch as _t
            _dev0 = device if device is not None else None
            if _dev0 is None:
                _dev0 = 'cuda' if _t.cuda.is_available() else 'cpu'
            globals()['_LIB_ALPHA_P'] = _t.nn.Parameter(_t.ones(1, device=_dev0))
    except Exception:
        pass
    try:
        if str(_env('TABBY_LIB_BYPASS', '0')) == '1' and globals().get('_LIB_BETA_P') is None:
            import torch as _t
            _d0 = device if device is not None else 'cuda' if _t.cuda.is_available() else 'cpu'
            globals()['_LIB_BETA_P'] = _t.nn.Parameter(_t.ones(1, device=_d0))
    except Exception:
        pass
    try:
        if _env('TABBY_LIB_DOCBOUNDS', '1') == '1':
            import tabby_library_full as _tlf
            _tlf._load_doc_bounds(None)
    except Exception as _e_db:
        print('[DOCB] 自动加载失败：%r' % (_e_db,), flush=True)
    dev = device if device is not None else torch.device('cuda') if torch.cuda.is_available() else torch.device('cpu')
    _w = _EMB.get('w', None)
    if _w is not None:
        lib.attach_embedding(_w)
    _tgt = os.environ.get('TABBY_LIB_DEVICE', 'cuda')
    try:
        if _tgt.startswith('cuda') and torch.cuda.is_available():
            lib = lib.to(_tgt)
            _moved = True
        else:
            _moved = False
    except Exception:
        _moved = False
    _LIB[key] = lib
    print('[LIB-ADAPTER] 完整版图书馆已建：dim=%d ch=%d cap=%d emb=%s moved_to=%s' % (dim, ch, cap, lib._field_emb is not None, _tgt if _moved else 'cpu'), flush=True)
    return lib

def lib_write_ring(tok, pos0):
    lib = _LIB.get('main')
    if lib is None or not lib.enabled or lib._field_emb is None:
        return 0
    dev = lib._field_emb.device
    tok = tok.to(dev).to(torch.long)
    n = int(tok.shape[1])
    if n <= 0:
        return 0
    ch = int(lib.ch)
    D = int(lib.DIM)
    try:
        from tabby_library_full import _P3R_G as _PG
        _nc_ = max(1, int(tok.shape[1]) // max(1, ch))
        _t2 = tok[:, :_nc_ * ch]
        if _t2.shape[1] >= ch * 2 and os.environ.get('TABBY_LIB_LASTHASH', '0') == '1':
            _lh = lib._last_build(_t2.to(torch.long), int(_t2.shape[0]), _nc_, ch, dev)
            if _lh is not None:
                _PG['_LASTHASH'] = _lh
                if not globals().get('_LHK_SAID'):
                    globals()['_LHK_SAID'] = True
                    print('[LASTHASH] 粥内哈希表已建 shape=%s nc=%d' % (tuple(_lh.shape), _nc_), flush=True)
    except Exception as _lhe:
        if not globals().get('_LHK_ERR'):
            globals()['_LHK_ERR'] = True
            print('[LASTHASH] err %r' % (_lhe,), flush=True)
    try:
        if os.environ.get('TABBY_LIB_CURDOC', '1') == '1':
            _eot_ = int(os.environ.get('TABBY_EOT_ID', '50256'))
            _fl_ = tok[0:1].reshape(-1).to(torch.long)
            _ie_ = _fl_ == _eot_
            if bool(_ie_.any()):
                _ix_ = int(_ie_.nonzero().reshape(-1)[-1].item())
                globals()['_EOT_LAST_INBLK'] = int(pos0) + _ix_ + 1
            else:
                globals()['_EOT_LAST_INBLK'] = -1
            globals()['_EOT_POS0_OF'] = int(pos0)
    except Exception:
        globals()['_EOT_LAST_INBLK'] = -1
    total = 0
    p = int(pos0)
    i = 0
    while i < n:
        seg = tok[:, i:i + ch]
        m = int(seg.shape[1])
        rows = 1
        if m < ch:
            seg = torch.cat([seg, torch.zeros((seg.shape[0], ch - m), dtype=seg.dtype, device=dev)], dim=1)
        blk = seg[0:1].reshape(rows, ch).to(torch.int32)
        try:
            x_blk = torch.zeros((rows, ch, D), dtype=torch.float32, device=dev)
            lib._p3r_write(int(p), blk, x_blk)
        except Exception as _we:
            if not globals().get('_LIB_WR_ERR3'):
                globals()['_LIB_WR_ERR3'] = True
                print('[LIB-WR] err %r' % (_we,), flush=True)
                import traceback as _tb3
                print('[LIB-WR] tb=%s' % (str(_tb3.format_exc())[:600],), flush=True)
            return total
        total += m
        p += m
        i += ch
    return total

def lib_query(tok, hidden, qkv_fn, q_abs):
    """完整版查询：四表拦截 → 树 → p+1 → 8 路 → 空值不拼。"""
    lib = _LIB.get('main')
    if lib is None or not lib.enabled:
        if os.environ.get('LQ_PROBE') == '1':
            print('[LQ-PROBE] R1 lib/enabled', flush=True)
        return None
    if lib._field_emb is None:
        if os.environ.get('LQ_PROBE') == '1':
            print('[LQ-PROBE] R2 emb None', flush=True)
        return None
    from tabby_library_full import _P3R_G as _PG
    _dev = tok.device
    for _k in ('last_pos', 'inv_tbl'):
        _v = _PG.get(_k)
        if _v is not None and _v.device != _dev:
            _PG[_k] = _v.to(_dev)
    r = lib.query(tok, q_abs, hidden)
    if r is None:
        if os.environ.get('LQ_PROBE') == '1':
            print('[LQ-PROBE] R3 lib.query None', flush=True)
        return None
    (pos, ok, src) = r
    try:
        if str(os.environ.get('TABBY_LIB_SRCDIAG', '0')) == '1':
            globals().setdefault('_SD', {})[src] = globals()['_SD'].get(src, 0) + 1
            _n = sum(globals()['_SD'].values())
            if _n % 500 == 1:
                print('[SRCDIAG] n=%d %s' % (_n, dict(globals()['_SD'])), flush=True)
    except Exception:
        pass
    if src not in ('four_tables', 'tree'):
        if os.environ.get('LQ_PROBE') == '1':
            print('[LQ-PROBE] R4 src=%s' % src, flush=True)
        return None
    if os.environ.get('LQ_PROBE') == '1' and src == 'tree':
        print('[LQ-PROBE] R4b 树路径命中，正常拼 KV', flush=True)
    if os.environ.get('TABBY_LIB_P1CLAMP', '1') == '1':
        ok = ok & (pos + 1 < q_abs)
    try:
        if str(os.environ.get('TABBY_LIB_OVLP', '0')) == '1':
            globals().setdefault('_OVN', [0])[0] += 1
            if globals()['_OVN'][0] % 200 == 1:
                _gap = (q_abs - pos)[ok]
                _n = int(_gap.numel())
                if _n > 0:
                    _out = int((_gap > 512).sum())
                    _out2 = int((_gap > 1024).sum())
                    _out4 = int((_gap > 4096).sum())
                    print('[OVERLAP] 命中=%d 窗口外(>512)=%d(%.1f%%) >1024=%d(%.1f%%) >4096=%d(%.1f%%) 最远=%d' % (_n, _out, 100.0 * _out / max(_n, 1), _out2, 100.0 * _out2 / max(_n, 1), _out4, 100.0 * _out4 / max(_n, 1), int(_gap.max())), flush=True)
    except Exception:
        pass
    _oos = 0
    if str(os.environ.get('TABBY_LIB_OUTSIDE_ONLY', '0')) == '1':
        try:
            _oos = int(os.environ.get('TABBY_LOCALWIN', '512'))
            ok = ok & (q_abs - pos > _oos)
        except Exception:
            pass
    k_pos = torch.where(ok, pos + 1, torch.zeros_like(pos))
    ids = lib.p3r_ids
    if getattr(lib, '_ring_host', False):
        _ch = int(ids.shape[1])
        _fr = (k_pos.reshape(-1) // _ch).to(torch.long)
        _fc = (k_pos.reshape(-1) % _ch).to(torch.long)
        _rows = ids[_fr]
        flat = _rows.gather(1, _fc.unsqueeze(1)).squeeze(1)
        k_safe = None
    else:
        flat = ids.reshape(-1)
    if k_safe is not None:
        k_safe = k_pos.clamp(0, flat.numel() - 1)
    k_safe = k_pos.clamp(0, flat.numel() - 1)
    a_tok = torch.where(ok, flat[k_safe].long() if k_safe is not None else flat.long(), torch.zeros_like(pos))
    ok2 = ok & (pos + 1 < q_abs)
    if not bool(ok2.any()):
        if os.environ.get('LQ_PROBE') == '1':
            print('[LQ-PROBE] R5 ok2 none (ok=%d)' % int(ok.sum()), flush=True)
        return None
    if os.environ.get('LQ_PROBE') == '1':
        print('[LQ-PROBE] P1 ok2=%d B=%d T=%d' % (int(ok2.sum()), int(a_tok.shape[0]), int(a_tok.shape[1])), flush=True)
    (B_, T_) = (int(a_tok.shape[0]), int(a_tok.shape[1]))
    NSLOT = int(os.environ.get('TABBY_LIB_NSLOT', '8'))
    if str(os.environ.get('TABBY_LIB_CAUSEFIX2', '1')) == '1':
        try:
            _w0 = globals().get('_LIB_LAST_POS0')
            if _w0 is None:
                _w0 = globals().get('_LIB_WIN0')
            if _w0 is not None and int(_w0) > 0:
                ok = ok & (pos + 1 < int(_w0))
        except Exception:
            pass
    if int(q_abs.shape[0]) == 1 and int(pos.shape[0]) > 1:
        q_abs = q_abs.expand(int(pos.shape[0]), -1).contiguous()
    pos_flat = pos.reshape(-1)
    ok_flat = ok2.reshape(-1)
    ids_flat = flat
    D = int(lib.__dict__.get('DIM', 768))
    idx_all = ok_flat.nonzero().reshape(-1)
    M = int(idx_all.numel())
    if M == 0:
        if os.environ.get('LQ_PROBE') == '1':
            print('[LQ-PROBE] R6 M=0', flush=True)
        return None
    if str(os.environ.get('TABBY_NGRAM_PERPOS', '0')) == '1':
        try:
            import ngram_index as _NG
            _qa = q_abs.reshape(B_, T_)
            _tk = tok.reshape(B_, T_).to(torch.long)
            _st = int(_qa[0, 0].item()) if _qa.numel() > 0 else 0
            _NG.push(_tk[0], _st)
            slot_tok = torch.zeros((B_, T_, NSLOT), dtype=torch.long, device=pos.device)
            slot_ok = torch.zeros((B_, T_, NSLOT), dtype=torch.bool, device=pos.device)
            _hs = []
            for _s in range(int(NSLOT)):
                _n = _s + 1
                _p = _NG.query(_qa[0], _n)
                _good = _p >= 0
                _nx = _NG.next_token(_p, _n)
                slot_tok[:, :, _s] = _nx.unsqueeze(0).expand(B_, T_)
                slot_ok[:, :, _s] = _good.unsqueeze(0).expand(B_, T_)
                _hs.append(int(_good.sum()))
            globals().setdefault('_NGN', [0])[0] += 1
            if globals()['_NGN'][0] % 200 == 1:
                print('[NGRAM] K1..K%d 命中=%s（共 %d 位置，start_abs=%d）' % (int(NSLOT), _hs, int(_qa.numel()), _st), flush=True)
            _e = torch.nn.functional.embedding(slot_tok.reshape(1, -1), lib._field_emb)
            _e = _e.reshape(B_, T_ * NSLOT, int(_e.shape[-1]))
            (q, k, v) = qkv_fn(_e)
            h_ = int(getattr(lib, '_num_heads', 6))
            hd_ = int(k.shape[-1]) // h_
            k = k.reshape(B_, T_ * NSLOT, h_, hd_).permute(0, 2, 1, 3)
            v = v.reshape(B_, T_ * NSLOT, h_, hd_).permute(0, 2, 1, 3)
            _valid = slot_ok.reshape(B_, T_ * NSLOT)
            v = _lib_alpha(v)
            return (k, v, _valid)
        except Exception as _nge:
            if not globals().get('_NG_ERR'):
                globals()['_NG_ERR'] = True
                print('[NGRAM] err %r' % (_nge,), flush=True)
    if os.environ.get('TABBY_LIB_PERPOS', '1') == '1':
        pos_bT = pos.reshape(B_, T_)
        ok_bT = ok2.reshape(B_, T_)
        qa_bT = q_abs.reshape(B_, T_)
        kpos0 = torch.where(ok_bT, pos_bT + 1, torch.zeros_like(pos_bT))
        kpos0 = kpos0.clamp(0, int(ids_flat.numel()) - 1)
        t0 = torch.where(ok_bT, ids_flat[kpos0].long(), torch.zeros_like(pos_bT))
        slot_tok = torch.zeros((B_, T_, NSLOT), dtype=torch.long, device=pos.device)
        slot_ok = torch.zeros((B_, T_, NSLOT), dtype=torch.bool, device=pos.device)
        slot_tok[:, :, 0] = t0
        slot_ok[:, :, 0] = ok_bT
        inv0 = _P3R_G.get('inv_tbl', None)
        _iK = int(inv0.shape[1]) if inv0 is not None else 0
        if inv0 is not None and int(inv0.shape[0]) == int(lib.vocab) and (_iK >= 2):
            for s_ in range(1, min(NSLOT, _iK)):
                _pk = inv0[t0.clamp(0, lib.vocab - 1), s_]
                _ok = (_pk >= 0) & (_pk + 1 < qa_bT) & ok_bT
                _p1 = (_pk + 1).clamp(0, int(ids_flat.numel()) - 1)
                slot_tok[:, :, s_] = torch.where(_ok, ids_flat[_p1].long(), torch.zeros_like(_pk))
                slot_ok[:, :, s_] = _ok
        _e = torch.nn.functional.embedding(slot_tok.reshape(1, -1), lib._field_emb)
        _e = _e.reshape(B_, T_ * NSLOT, int(_e.shape[-1]))
        (q, k, v) = qkv_fn(_e)
        h_ = int(getattr(lib, '_num_heads', 6))
        hd_ = int(k.shape[-1]) // h_
        k = k.reshape(B_, T_ * NSLOT, h_, hd_).permute(0, 2, 1, 3)
        v = v.reshape(B_, T_ * NSLOT, h_, hd_).permute(0, 2, 1, 3)
        _valid = slot_ok.reshape(B_, T_ * NSLOT)
        v = _lib_alpha(v)
    v = _lib_alpha(v)
    return (k, v, _valid)
    _q_last = int(T_) - 1
    pos_b = pos.reshape(B_, T_)[:, _q_last]
    ok_b = ok2.reshape(B_, T_)[:, _q_last]
    qa_b = q_abs.reshape(B_, T_)[:, _q_last]
    kpos0 = torch.where(ok_b, pos_b + 1, torch.zeros_like(pos_b))
    kpos0 = kpos0.clamp(0, int(ids_flat.numel()) - 1)
    t1 = torch.where(ok_b, ids_flat[kpos0].long(), torch.zeros_like(pos_b))
    slot_tok = torch.zeros((B_, NSLOT), dtype=torch.long, device=pos.device)
    slot_ok = torch.zeros((B_, NSLOT), dtype=torch.bool, device=pos.device)
    slot_tok[:, 0] = t1
    slot_ok[:, 0] = ok_b
    inv = _P3R_G.get('inv_tbl', None)
    _inv_K = int(inv.shape[1]) if inv is not None else 0
    if inv is not None and int(inv.shape[0]) == int(lib.vocab) and (_inv_K >= 2):
        for s_ in range(1, min(NSLOT, _inv_K)):
            _pk = inv[t1.clamp(0, lib.vocab - 1), s_]
            _ok = (_pk >= 0) & (_pk + 1 < qa_b) & ok_b
            _p1 = (_pk + 1).clamp(0, int(ids_flat.numel()) - 1)
            slot_tok[:, s_] = torch.where(_ok, ids_flat[_p1].long(), torch.zeros_like(_pk))
            slot_ok[:, s_] = _ok
    else:
        for s_ in range(1, NSLOT):
            _p = (kpos0 + s_ * 7 + 1).clamp(0, int(ids_flat.numel()) - 1)
            _ok = ok_b & (_p < int(ids_flat.numel()))
            slot_tok[:, s_] = torch.where(_ok, ids_flat[_p].long(), torch.zeros_like(_p))
            slot_ok[:, s_] = _ok
    if os.environ.get('LQ_PROBE') == '1':
        print('[LQ-PROBE] S1 slots=%d valid=%d' % (NSLOT, int(slot_ok.sum())), flush=True)
    flat_tok = slot_tok.reshape(1, -1)
    _e = torch.nn.functional.embedding(flat_tok, lib._field_emb)
    _e = _e.reshape(B_, NSLOT, int(_e.shape[-1]))
    (q, k, v) = qkv_fn(_e)
    h_ = int(getattr(lib, '_num_heads', 6))
    hd_ = int(k.shape[-1]) // h_
    k = k.reshape(B_, NSLOT, h_, hd_).permute(0, 2, 1, 3)
    v = v.reshape(B_, NSLOT, h_, hd_).permute(0, 2, 1, 3)
    _valid = slot_ok.reshape(B_, NSLOT)
    if os.environ.get('LQ_PROBE') == '1':
        print('[LQ-PROBE] R0 OK k=%s valid=%d' % (tuple(k.shape), int(_valid.sum())), flush=True)
    v = _lib_alpha(v)
    return (k, v, _valid)

def lib_tail(n):
    lib = _LIB.get('main')
    return None if lib is None else lib.tail(int(n))

def lib_maintain(step=0):
    _lg = globals().setdefault('_MAINT_LAST', [-1])
    _st = int(step)
    if _st == int(_lg[0]):
        return
    _lg[0] = _st
    lib = _LIB.get('main')
    if lib is not None:
        lib.maintain(step)

def lib_enable(on=True):
    lib = _LIB.get('main')
    if lib is not None:
        lib.enable(bool(on))
__all__ = ['get_library', 'set_embedding', 'lib_query', 'lib_write_ring', 'lib_tail', 'lib_maintain', 'lib_enable']
