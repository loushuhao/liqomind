"""Implementation shims shared by the pool variants."""
import os
VALID = ('ref', 'fast', 'triton')
UNITS = ('cascade', 'gram', 'pool', 'router', 'metric')
_GLOBAL = os.environ.get('TABBY_IMPL', 'fast').strip().lower()
if _GLOBAL not in VALID:
    raise SystemExit(f'[TABBY_IMPL] 非法值 {_GLOBAL!r}, 只允许 {VALID}')
_OVERRIDE = {}
for _kv in os.environ.get('TABBY_IMPL_UNIT', '').split(','):
    _kv = _kv.strip()
    if not _kv:
        continue
    if ':' not in _kv:
        raise SystemExit(f'[TABBY_IMPL_UNIT] 格式应为 unit:impl, 收到 {_kv!r}')
    (_u, _v) = (x.strip().lower() for x in _kv.split(':', 1))
    if _u not in UNITS:
        raise SystemExit(f'[TABBY_IMPL_UNIT] 未知单元 {_u!r}, 只允许 {UNITS}')
    if _v not in VALID:
        raise SystemExit(f'[TABBY_IMPL_UNIT] 非法实现 {_v!r}, 只允许 {VALID}')
    _OVERRIDE[_u] = _v

def impl_of(unit):
    """返回该单元当前选用的实现名"""
    return _OVERRIDE.get(unit, _GLOBAL)

def summary():
    return {u: impl_of(u) for u in UNITS}

def banner():
    d = summary()
    diff = {k: v for (k, v) in d.items() if v != 'fast'}
    return '[IMPL] ' + ' '.join((f'{k}={v}' for (k, v) in d.items())) + (f'   非默认单元: {diff}' if diff else '')
if __name__ == '__main__':
    print(banner())
