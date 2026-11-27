"""Debugging hooks for the routing trace."""
import os
_INSTALLED = {'done': False}

def install():
    if _INSTALLED['done']:
        return True
    if os.environ.get('TABBY_LIB_PROBE_ALL', '0') != '1':
        return False
    try:
        import cascade_memory_fast as C
        import lib_probe_all as P
    except Exception as e:
        print('[PROBE-HOOK] import 失败 %r' % (e,), flush=True)
        return False
    _CLS = getattr(C, 'CascadePondMemory', None)
    if _CLS is None:
        print('[PROBE-HOOK] 找不到 CascadePondMemory', flush=True)
        return False
    _orig = _CLS.forward
    _st = {'n': 0}

    def _wrapped(self, x, token_ids=None, return_aux=False, cur_start=None, **kw):
        out = _orig(self, x, token_ids=token_ids, return_aux=return_aux, cur_start=cur_start, **kw)
        try:
            info = None
            if isinstance(out, tuple):
                for o in out:
                    if isinstance(o, dict):
                        info = o
                        break
            if info is None:
                info = getattr(self, '_last_info', None) or {}
            _st['n'] += 1
            P.probe_all(self, info, _st['n'], C=C)
        except Exception as _e:
            if _st['n'] <= 3:
                print('[PROBE-HOOK] probe err %r' % (_e,), flush=True)
        return out
    _CLS.forward = _wrapped
    _INSTALLED['done'] = True
    print('[PROBE-HOOK] 已安装（TABBY_LIB_PROBE_ALL=1）', flush=True)
    return True
