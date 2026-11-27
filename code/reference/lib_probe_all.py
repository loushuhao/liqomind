"""Diagnostics for the library branch; not exercised by the released arms."""
import os, json, torch
_PB = {'n': 0, 'last': None}

def _mb(t):
    try:
        return round(t.numel() * t.element_size() / 2 ** 20, 4)
    except Exception:
        return 0.0

def probe_all(lib, info, step, out_dir=None, C=None):
    """在所有 forward 末尾调用（lib=库实例, info=机制字典, C=cascade 模块）"""
    if os.environ.get('TABBY_LIB_PROBE_ALL', '0') != '1':
        return
    _EVERY = int(os.environ.get('TABBY_LIB_PROBE_EVERY', '100') or '100')
    _PB['n'] += 1
    if _PB['n'] % max(1, _EVERY) != 1 and _PB['last'] is not None:
        return
    _PB['last'] = step
    try:
        G = getattr(C, '_P3R_G', {}) if C else {}
        L = getattr(C, '_LIDX', {}) if C else {}
        ST = getattr(lib, '_SEMTAB', None)
        r = {'step': int(step or 0), 'win0': int(getattr(lib, 'p3r_win0', 0) or 0), 'n': int(getattr(lib, 'p3r_n', 0) or 0)}
        (lp, lp2) = (G.get('last_pos'), G.get('last_pos2'))
        t = {}
        if lp is not None:
            t['pos'] = {'mb': _mb(lp), 'fill': round(float((lp >= 0).float().mean()), 4)}
        if lp2 is not None:
            t['pos2'] = {'mb': _mb(lp2), 'fill': round(float((lp2 >= 0).float().mean()), 4)}
        t['inv'] = {'entries': int(G.get('idx_entry') or 0), 'fill': G.get('idx_fill'), 'stale': G.get('idx_stale')}
        if ST:
            t['semB'] = {'cap': ST.get('cap'), 'K': ST.get('K'), 'mb': round(sum((_mb(v) for v in ST.values() if torch.is_tensor(v))), 4), 'n_upd': ST.get('n_upd'), 'last_rebuild': ST.get('last_rebuild'), 'assigned': int((ST['seg2clu'] >= 0).sum()) if 'seg2clu' in ST else 0, 'clu_used': int((ST['cnt'] > 0).sum()) if 'cnt' in ST else 0}
        else:
            t['semB'] = None
        t['curdoc'] = {'src': info.get('curdoc_src'), 'err': info.get('curdoc_err'), 'eot_n': info.get('curdoc_eot_n'), 'cross_n': info.get('curdoc_cross_n')}
        t['win'] = {'win0': int(getattr(lib, 'p3r_win0', 0) or 0), 'prev_end': int(getattr(lib, 'p3r_prev_end', -1) or -1)}
        r['t5'] = t
        lv = L.get('lv') or []
        bl = L.get('bloom')
        r['idx'] = {'P': L.get('P'), 'SIG': L.get('SIG'), 'alloc': L.get('alloc'), 'cap': L.get('cap'), 'm': L.get('m'), 'seg_n': L.get('seg_n'), 'levels': len(lv), 'lv_shapes': [tuple(x.shape) for x in lv[:9]], 'mb': round(sum((_mb(v) for v in L.values() if torch.is_tensor(v))), 4), 'dbloom': {'levels': len(bl), 'shapes': [tuple(x.shape) for x in bl[:9]], 'mb': round(sum((_mb(x) for x in bl)), 4), 'err': L.get('dbloom_err')} if bl else None}
        if lv:
            r['nodes'] = {'per_level': [int(x.shape[0]) for x in lv], 'total': int(sum((x.shape[0] for x in lv)))}
        c = G.get('idf_cache')
        r['idf'] = {'mb': _mb(c[1]), 'min': round(float(c[1].min()), 4), 'max': round(float(c[1].max()), 4), 'mean': round(float(c[1].mean()), 4), 'uniq': int(torch.unique(c[1]).numel()), 'n_at': c[0], 'err': L.get('idf_err')} if c else None
        nw = nt = 0
        for _m in getattr(lib, 'modules', lambda : [])():
            pass
        try:
            _par = getattr(lib, 'base', None)
            nw = 1 if getattr(lib, 'p3r_use_norm', None) is not None else 0
            nt = 1
        except Exception:
            pass
        r['vec'] = {'use_norm': nw, 'proj': type(getattr(lib, 'p3r_proj', None)).__name__, 'emb': 'set' if G.get('emb') is not None else None}
        r['sig'] = {'proj': 'torch%s' % (tuple(L['proj'].shape),) if L.get('proj') is not None else None, 'mb': _mb(L['proj']) if L.get('proj') is not None else 0}
        r['recall'] = {k: info.get(k) for k in ('ask_frac', 'hit_frac', 'miss_frac', 'valid_frac', 'ptr_hit_rate', 'ptr_uniq', 'ptr_hit_n', 'pnC_n', 'pnC_hit_rate', 'far_inject')}
        r['k5'] = info.get('k_multi')
        r['ent'] = {'lm_gate': info.get('lm_gate'), 'need_ent': info.get('need_ent'), 'gate_src': info.get('gate_src'), 'p3r_lm_src': info.get('p3r_lm_src')}
        r['g'] = {k: info.get(k) for k in ('P5_g_max', 'gmax', 'inject_mag', 'nofill', 'changed_pos', 'p5_carrier', 'inject_detach')}
        r['ngram'] = {k: info.get(k) for k in ('trig 位', 'frac_far', 'frac_near', 'ptr_choose', 'P2_kernel')}
        try:
            r['vram'] = {'alloc_gb': round(torch.cuda.memory_allocated() / 2 ** 30, 2), 'reserved_gb': round(torch.cuda.memory_reserved() / 2 ** 30, 2), 'peak_gb': round(torch.cuda.max_memory_allocated() / 2 ** 30, 2)}
        except Exception:
            r['vram'] = None
        _od = out_dir or os.environ.get('MX_OUT') or '/tmp'
        _p = os.path.join(_od, 'lib_probe.jsonl')
        with open(_p, 'a') as f:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + '\n')
    except Exception as _e:
        try:
            print('[PROBE-ALL] err %r' % (_e,), flush=True)
        except Exception:
            pass
