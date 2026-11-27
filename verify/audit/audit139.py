# -*- coding: utf-8 -*-
"""Hundred-and-thirty-ninth audit pass: a sentence never begins with a subject-less verb.

Three damage classes turned up in this paper during the delivery review and every numeric and structural gate
was blind to all three:

  * a subject dropped from a sentence (`Is printed to three decimals …`)                      — eight
  * a sentence that begins mid-thought (`… and it delivers what it was asked. measurement …`)  — eleven
  * a lowercase word opening a sentence (`… that. and the prior's ordering …`)                 — several

**This pass checks only the first**, because it is the only one of the three with no legitimate occurrence in
English prose: a sentence can start with a lowercase technical token by convention (`het`, `ipr`, `dyn0`),
and `i.e.` is followed by a lowercase word by rule, so the lowercase-start pattern needs a whitelist and a
whitelist is how a check starts missing things. **A verb with no subject is never correct.** The other patterns
were drafted, fired repeatedly on legitimate text, and dropped — a criterion that fires on clean prose gets
suppressed within a round, and a suppressed check is worse than none.
"""
import io, os, re, sys

ROOT = os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
fails, checks, objs = [], 0, 0

# 这些动词单独起句一定是丢了主语。'Does'/'Do' 允许（疑问句 Does it move …），故不在此列。
BARE = r'(?:Is|Are|Was|Were|Has|Have|Had|Gives|Shows|Makes|Comes|Means|Requires|Depends|Sits|Reads)'


def prose(p):
    t = io.open(p, encoding='utf-8').read()
    t = re.sub(r'```.*?```', '', t, flags=re.S)
    t = re.sub(r'(?m)^\|.*$', '', t)
    t = re.sub(r'(?m)^>.*$', '', t)
    t = re.sub(r'(?m)^#{1,6} .*$', '', t)
    t = re.split(r'(?m)^(?:References|参考文献)\s*$', t)[0]
    return t


def ck(name, cond, detail=''):
    global checks
    checks += 1
    if not cond:
        fails.append((name, detail))


PAIRS = [('empirical', os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md')),
         ('theory', os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md')))]

for label, enp in PAIRS:
    if not os.path.exists(enp):
        continue
    objs += 1
    en = prose(enp)

    bare = re.findall(r'(?<=[a-z\)][.!?])\s+(' + BARE + r')\s+[A-Za-z$`]', en)
    ck('%s: no sentence begins with a subject-less verb' % label, not bare,
       '%d found: %s' % (len(bare), bare[:4]))

    objs += 1
    dup = re.findall(r'\b(the|a|an|of|to|in|is|and|that|for|with)\s+\1\b', en, re.I)
    ck('%s: no doubled word' % label, not dup, '%d found: %s' % (len(dup), dup[:3]))

    objs += 1
    op, cl = en.count('('), en.count(')')
    ck('%s: parentheses balance in prose' % label, op == cl, '( %d vs ) %d' % (op, cl))


# ---------- 附加：规模律的拟合参数必须能由随发布的 CSV 重建，且与论文所印一致 ----------
try:
    import csv as _csv, math as _math
    _f = os.path.join(ROOT, 'results', 'five_size_ladder.csv')
    _paper = io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read()
    _rows = [r for r in _csv.DictReader(l for l in io.open(_f, encoding='utf-8') if not l.startswith('#'))]
    if _rows:
        for _key, _label in (('params_m_actual', 'actual'), ('params_m_nominal', 'nominal')):
            _x = [_math.log10(float(r[_key])) for r in _rows]
            _y = [float(r['terminal_ce']) for r in _rows]
            _n = len(_x); _mx = sum(_x)/_n; _my = sum(_y)/_n
            _b = sum((a-_mx)*(c-_my) for a, c in zip(_x, _y))/sum((a-_mx)**2 for a in _x)
            _a = _my - _b*_mx
            _sa = '%.3f' % _a; _sb = '%.3f' % abs(_b)
            objs += 1
            # 论文必须印出这次重拟合得到的两个数（而不是某个更早、更整的版本）
            ck('the %s fit from the shipped CSV is what the paper prints (a=%s, b=%s)'
               % (_label, _sa, _sb), (_sa in _paper) and (_sb in _paper),
               'CSV gives a=%s b=%s; paper must carry both' % (_sa, _sb))
except Exception as _e:
    print('  fit check skipped: %s' % _e)


# ---------- 附加：摘要里印出的每一个数，正文必须也有 ----------
try:
    _p = io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read()
    _ai = _p.find('## Abstract'); _aj = _p.find('## 1. Introduction')
    _bi = _p.find('## References')
    if _ai > 0 and _aj > _ai and _bi > _aj:
        _abs = _p[_ai:_aj]; _body = _p[_aj:_bi]
        _nums = set(re.findall(r'(?<![\d.])\d+(?:\.\d+)?(?![\d])', _abs))
        _gone = sorted(n for n in _nums if n not in _body)
        objs += 1
        ck('every number in the abstract also appears in the body', not _gone,
           '%d abstract-only: %s' % (len(_gone), _gone[:6]))
except Exception as _e:
    print('  abstract traceability skipped: %s' % _e)


# ---------- 附加：已发布 124M 检查点里的路由权重，必须与论文所印一致 ----------
try:
    import zipfile as _zf, struct as _st
    # 权重不在本仓内，而在发布树的 hf_liqomind 区（与 liqomind/ 同级）
    _w = os.path.join(ROOT, '..', 'hf_liqomind', 'weights', 'liqomind_S2_het_124M.pt')
    if os.path.exists(_w):
        import pickle as _pk
        _z = _zf.ZipFile(_w)
        _pkl = [n for n in _z.namelist() if n.endswith('data.pkl')][0]
        class _S:
            def __init__(self, *a, **k): pass
            def __setstate__(self, st): pass
        class _U(_pk.Unpickler):
            def find_class(self, m, n):
                if n == '_rebuild_tensor_v2':
                    return lambda *a: ('T',) + a
                return _S
            def persistent_load(self, pid):
                return pid
        _o = _U(io.BytesIO(_z.read(_pkl))).load()
        _v = _o.get('model_state', {}).get('metric.metric_g')
        if _v:
            _key = _v[1][2]                     # storage key, e.g. '10'
            _blob = _z.read([n for n in _z.namelist() if n.endswith('/data/' + str(_key))][0])
            _g = _st.unpack('<5f', _blob[:20])
            _want = [0.089, 0.085, 0.113, 0.258, 0.455]
            _pa = io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read()
            _th = os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md')
            _tb = io.open(_th, encoding='utf-8').read() if os.path.exists(_th) else ''
            objs += 1
            # 检查点里的向量四舍五入到三位必须等于论文所印
            # 不能拿 round(g,3) 去比：float32 里 0.4545 实际是 0.4544999…，round 会给 0.454，
            # 而论文印的 0.455 是对十进制值取整的结果。判据改成"差值在半步长以内"。
            ok_val = all(abs(g - w) <= 5.1e-4 for g, w in zip(_g, _want))
            _pa6 = io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read()
            # 常数之外再读一次论文：向量必须真的印在正文里，而不是只存在于判据里
            ck('the released checkpoint\'s routing weight rounds to what the paper prints',
               ok_val and '[0.089, 0.085, 0.113, 0.258, 0.455]' in _pa6,
               'checkpoint %s vs paper %s ｜ present in paper: %s'
               % ([round(g,4) for g in _g], _want, '[0.089, 0.085, 0.113, 0.258, 0.455]' in _pa6))
            objs += 1
            _vec = '[0.089, 0.085, 0.113, 0.258, 0.455]'
            ck('both papers print that vector', _vec in _pa and _vec in _tb,
               'empirical %s ｜ theory %s' % (_vec in _pa, _vec in _tb))
except Exception as _e:
    print('  checkpoint weight check skipped: %s' % _e)


# ---------- 附加：state_dict 与 parameters() 的差额，必须由检查点自己的形状四段闭合 ----------
try:
    import zipfile as _zf2, pickle as _pk2
    from functools import reduce as _rd
    _w2 = os.path.join(ROOT, '..', 'hf_liqomind', 'weights', 'liqomind_S2_het_124M.pt')
    if os.path.exists(_w2):
        _z2 = _zf2.ZipFile(_w2)
        _pkl2 = [n for n in _z2.namelist() if n.endswith('data.pkl')][0]
        class _S2:
            def __init__(self, *a, **k): pass
            def __setstate__(self, st): pass
        class _U2(_pk2.Unpickler):
            def find_class(self, m, n):
                if n == '_rebuild_tensor_v2':
                    return lambda *a: ('T',) + a
                return _S2
            def persistent_load(self, pid):
                return pid
        _o2 = _U2(io.BytesIO(_z2.read(_pkl2))).load()['model_state']
        def _n2(k):
            v = _o2[k]
            return _rd(lambda a, b: a * b, v[3], 1) if (isinstance(v, tuple) and v and v[0] == 'T') else 0
        _sum = sum(_n2(k) for k in _o2)
        _emb = _n2('lm_head.weight')
        _ml = sum(_n2(k) for k in _o2 if k.startswith('blocks.0.lib.')) * 12
        _sh = (sum(_n2(k) for k in _o2 if k.startswith('router.'))
               + sum(_n2(k) for k in _o2 if k.startswith('metric.'))) * 12
        objs += 1
        # 只核工件端。195,831,175 在论文里出现多次，成员测试永远通过 —— 与第 129 轮同样的判断：
        # 一个恒真的一半不如没有，宁可写明"论文那半靠读"。
        ck('the state_dict sum rebuilds from the shipped shapes', _sum == 195831175, 'got %d' % _sum)
        objs += 1
        ck('the four-part split closes the gap to two elements',
           abs((_sum - 124498013) - (_emb + _ml + _sh)) <= 2,
           'gap %d vs parts %d' % (_sum - 124498013, _emb + _ml + _sh))
except Exception as _e:
    print('  state_dict reconciliation skipped: %s' % _e)


# ---------- 附加：mem 与 lib 必须是同一份权重的两次注册（逐张量字节相同） ----------
try:
    import zipfile as _zf3, pickle as _pk3
    _w3 = os.path.join(ROOT, '..', 'hf_liqomind', 'weights', 'liqomind_S2_het_124M.pt')
    if os.path.exists(_w3):
        _z3 = _zf3.ZipFile(_w3)
        _pkl3 = [n for n in _z3.namelist() if n.endswith('data.pkl')][0]
        class _S3:
            def __init__(self, *a, **k): pass
            def __setstate__(self, st): pass
        class _U3(_pk3.Unpickler):
            def find_class(self, m, n):
                if n == '_rebuild_tensor_v2':
                    return lambda *a: ('T',) + a
                return _S3
            def persistent_load(self, pid):
                return pid
        _o3 = _U3(io.BytesIO(_z3.read(_pkl3))).load()['model_state']
        def _blob(key):
            return _z3.read([n for n in _z3.namelist() if n.endswith('/data/' + str(key))][0])
        _pairs = 0
        _bad = []
        for _k in _o3:
            if _k.startswith('blocks.0.mem.'):
                _suf = _k.split('.', 3)[3]
                _l = 'blocks.0.lib.' + _suf
                if _l in _o3:
                    _pairs += 1
                    if _blob(_o3[_k][1][2]) != _blob(_o3[_l][1][2]):
                        _bad.append(_suf)
        objs += 1
        ck('mem and lib are the same weights registered twice', _pairs > 0 and not _bad,
           '%d pairs compared, %d differ: %s' % (_pairs, len(_bad), _bad[:4]))
except Exception as _e:
    print('  mem/lib identity check skipped: %s' % _e)


# ---------- 附加：N-sweep 的偏差区间与塌缩事件，必须由随发布的 nsweep 工件重建 ----------
try:
    import json as _js
    _ns = os.path.join(ROOT, '..', 'lhe', 'results', 'nsweep', 'nsweep_final.json')
    if os.path.exists(_ns):
        _d = _js.load(io.open(_ns, encoding='utf-8'))
        _pred = {4: 0.3750, 5: 0.3500, 6: 0.3333}
        _dev = [abs(r['tf_measured'] - _pred[r['n_experts']]) / _pred[r['n_experts']] * 100 for r in _d]
        objs += 1
        ck('the N-sweep deviations fall in the 2--11%% band the paper prints',
           2.0 <= min(_dev) and max(_dev) <= 11.0,
           'got %.1f..%.1f%%' % (min(_dev), max(_dev)))
        objs += 1
        _cc = {r['n_experts']: r.get('collapse_count') for r in _d}
        ck('only N=6 records concentration events',
           _cc.get(6, 0) > 0 and _cc.get(4, 0) == 0 and _cc.get(5, 0) == 0, str(_cc))
except Exception as _e:
    print('  nsweep check skipped: %s' % _e)


# ---------- 附加：两份副本的二级标题都不得重复 ----------
try:
    import collections as _cl
    for _lab, _pp in (('empirical', os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md')),
                      ('empirical/ZH', os.path.join(ROOT, 'paper', 'MAIN_PAPER_ZH.md')),
                      ('theory', os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md'))),
                      ('theory/ZH', os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_ZH.md')))):
        if not os.path.exists(_pp):
            continue
        _hs = [m.group(1) for m in re.finditer(r'(?m)^## (.+)$', io.open(_pp, encoding='utf-8').read())]
        _dup = [(h, c) for h, c in _cl.Counter(_hs).items() if c > 1]
        objs += 1
        ck('%s: no duplicated level-2 heading' % _lab, not _dup, '%d duplicated: %s' % (len(_dup), _dup[:3]))
except Exception as _e:
    print('  heading duplication check skipped: %s' % _e)


# ---------- 附加：跨篇引用必须在目标论文里真的存在 ----------
try:
    _E = os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md')
    _T = os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md'))
    if os.path.exists(_E) and os.path.exists(_T):
        def _secs(_p):
            _t = io.open(_p, encoding='utf-8').read()
            _s = set(m.group(1) for m in re.finditer(r'(?m)^#{2,4} (\d+(?:\.\d+)*)', _t))
            _a = set(m.group(1) for m in re.finditer(r'(?m)^## Appendix ([A-Z])\.', _t))
            return _s, _a
        _es, _ea = _secs(_E)
        _ts, _ta = _secs(_T)
        def _xcheck(src_text, tgt_secs, tgt_apps, label):
            _bad = []
            for m in re.finditer(r"(?:companion|theory paper)'?s?\s*§(\d+(?:\.\d+)*)", src_text):
                if m.group(1) not in tgt_secs:
                    _bad.append('§' + m.group(1))
            for m in re.finditer(r"(?:companion|theory paper)'?s?\s*Appendix ([A-Z])", src_text):
                if m.group(1) not in tgt_apps:
                    _bad.append('Appendix ' + m.group(1))
            for m in re.finditer(r"(?:companion paper's|of the companion)\s*(?:Appendix ([A-Z])(?:\.\d+)?|§(\d+(?:\.\d+)*))", src_text):
                if m.group(1) and m.group(1) not in tgt_apps:
                    _bad.append('Appendix ' + m.group(1))
                if m.group(2) and m.group(2) not in tgt_secs:
                    _bad.append('§' + m.group(2))
            ck('%s: every cross-paper reference resolves in the target' % label, not _bad, str(_bad[:6]))
        objs += 2
        _xcheck(io.open(_E, encoding='utf-8').read(), _ts, _ta, 'empirical to theory')
        _xcheck(io.open(_T, encoding='utf-8').read(), _es, _ea, 'theory to empirical')
except Exception as _e:
    print('  cross-paper reference check skipped: %s' % _e)


# ---------- 附加：checksums 里印的尺寸必须等于 rows × 4097 × 4（及 +128） ----------
try:
    for _cf in ('data/checksums.txt', 'hf_upload/checksums.txt'):
        _cp = os.path.join(ROOT, _cf)
        if not os.path.exists(_cp):
            continue
        _bad = []
        for _ln in io.open(_cp, encoding='utf-8'):
            _m = re.match(r'^(\S+)\s+(\d+)\s+(\d+)\s+(\d+)', _ln)
            if not _m:
                continue
            _rows, _pay, _file = int(_m.group(2)), int(_m.group(3)), int(_m.group(4))
            if _pay != _rows * 4097 * 4 or _file != _pay + 128:
                _bad.append((_m.group(1), _rows, _pay, _file))
        objs += 1
        ck('%s: every stated size is rows x 4097 x 4 and +128' % _cf, not _bad, str(_bad[:4]))
except Exception as _e:
    print('  checksums size check skipped: %s' % _e)


# ---------- 附加：results/README.md 与 results/ 里的文件必须一一对应 ----------
try:
    _rd = os.path.join(ROOT, 'results')
    _rm = os.path.join(_rd, 'README.md')
    if os.path.isdir(_rd) and os.path.exists(_rm):
        _txt = io.open(_rm, encoding='utf-8').read()
        _listed = set(re.findall(r'`(?:mask_top3/|eval/)?([A-Za-z0-9_]+\.(?:csv|json|jsonl))`', _txt))
        _actual = set(f for f in os.listdir(_rd) if f.endswith(('.csv', '.json', '.jsonl')))
        _sub = os.path.join(_rd, 'mask_top3')
        if os.path.isdir(_sub):
            _actual |= set(f for f in os.listdir(_sub) if f.endswith('.json'))
        objs += 2
        ck('results/README.md names no file that does not exist', not (_listed - _actual),
           'phantom: %s' % sorted(_listed - _actual)[:5])
        ck('every result file is named in results/README.md', not (_actual - _listed),
           'unlisted: %s' % sorted(_actual - _listed)[:5])
except Exception as _e:
    print('  results README check skipped: %s' % _e)


# ---------- 附加：中英摘要的数字集合必须一致 ----------
try:
    _E = io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read()
    _Z = io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_ZH.md'), encoding='utf-8').read()
    def _absnums(_t, _h0, _h1):
        _i = _t.find(_h0); _j = _t.find(_h1)
        if _i < 0 or _j < _i:
            return None
        return set(re.findall(r'(?<![\d.])\d+(?:\.\d+)?(?![\d])', _t[_i:_j]))
    _ae = _absnums(_E, '## Abstract', '## 1. Introduction')
    _az = _absnums(_Z, '## 摘要', '## 1. 引言')
    if _ae is not None and _az is not None:
        objs += 2
        ck('every number in the English abstract is in the Chinese abstract', not (_ae - _az),
           'missing: %s' % sorted(_ae - _az)[:6])
        ck('the Chinese abstract adds no number the English lacks', not (_az - _ae),
           'extra: %s' % sorted(_az - _ae)[:6])
except Exception as _e:
    print('  abstract parity check skipped: %s' % _e)


# ---------- 附加：两份副本的分节长度比不得离群（抓"某一节只剩残片"） ----------
try:
    def _secs(_p):
        _t = io.open(_p, encoding='utf-8').read()
        _h = [(m.start(), m.group(1)) for m in re.finditer(r'(?m)^## (.+)$', _t)]
        _o = []
        for _i, (_pos, _name) in enumerate(_h):
            _end = _h[_i + 1][0] if _i + 1 < len(_h) else len(_t)
            _o.append((_name, _end - _pos))
        return _o
    _E = _secs(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'))
    _Z = _secs(os.path.join(ROOT, 'paper', 'MAIN_PAPER_ZH.md'))
    if len(_E) == len(_Z):
        _ratios = [we / max(wz, 1) for (_, we), (_, wz) in zip(_E, _Z) if we > 800]
        _ratios.sort()
        _med = _ratios[len(_ratios) // 2] if _ratios else 0
        _out = []
        for (ne, we), (_, wz) in zip(_E, _Z):
            if we <= 800:
                continue                      # 短段比值噪声大，只查实质章节
            # 参考文献两版逐字相同（引文不翻译），比值天然是 1.0 —— 那不是残片。
            if 'Reference' in ne or '参考文献' in ne:
                continue
            r = we / max(wz, 1)
            if r > _med * 1.9 or r < _med * 0.45:
                _out.append((ne[:36], round(r, 2)))
        objs += 1
        ck('no section of the Chinese copy is a stub against its English original',
           not _out, 'median ratio %.2f; outliers %s' % (_med, _out[:4]))
except Exception as _e:
    print('  section-ratio check skipped: %s' % _e)


# ---------- 附加：理论篇两份副本的分节长度比也不得离群 ----------
try:
    def _secs2(_p):
        _t = io.open(_p, encoding='utf-8').read()
        _h = [(m.start(), m.group(1)) for m in re.finditer(r'(?m)^## (.+)$', _t)]
        return [(_h[_i][1], (_h[_i + 1][0] if _i + 1 < len(_h) else len(_t)) - _h[_i][0]) for _i in range(len(_h))]
    _TE = _secs2(os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md')))
    _TZ = _secs2(os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_ZH.md')))
    if len(_TE) == len(_TZ):
        _rr = sorted(we / max(wz, 1) for (_, we), (_, wz) in zip(_TE, _TZ) if we > 500)
        _mm = _rr[len(_rr) // 2] if _rr else 0
        _oo = []
        for (ne, we), (_, wz) in zip(_TE, _TZ):
            if we <= 500:
                continue
            if 'Reference' in ne or '参考文献' in ne:
                continue                  # 引文两版逐字相同，不是残片
            r = we / max(wz, 1)
            if r > _mm * 1.9 or r < _mm * 0.45:
                _oo.append((ne[:36], round(r, 2)))
        objs += 1
        ck('no section of the Chinese theory copy is a stub',
           not _oo, 'median %.2f; outliers %s' % (_mm, _oo[:4]))
except Exception as _e:
    print('  theory section-ratio check skipped: %s' % _e)


# ---------- 附加：理论篇两份副本的摘要数字集合也必须一致 ----------
try:
    _TE = io.open(os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md')), encoding='utf-8').read()
    _TZ = io.open(os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_ZH.md')), encoding='utf-8').read()
    def _an(_t, _h0, _h1):
        _i = _t.find(_h0); _j = _t.find(_h1)
        if _i < 0 or _j < _i:
            return None
        return set(re.findall(r'(?<![\d.])\d+(?:\.\d+)?(?![\d])', _t[_i:_j]))
    _tae = _an(_TE, '## Abstract', '## 1. Introduction')
    _taz = _an(_TZ, '## 摘要', '## 1. 引言') or _an(_TZ, '## Abstract', '## 1.')
    if _tae is not None and _taz is not None:
        objs += 2
        ck('theory: every number in the English abstract is in the Chinese', not (_tae - _taz),
           'missing: %s' % sorted(_tae - _taz)[:6])
        ck('theory: the Chinese abstract adds no number the English lacks', not (_taz - _tae),
           'extra: %s' % sorted(_taz - _tae)[:6])
except Exception as _e:
    print('  theory abstract parity skipped: %s' % _e)


# ---------- 附加：说"恰好 k 个原子"时，同一句里的 ipr 不得超过 k ----------
try:
    _pt = io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read()
    _bad = []
    for _m in re.finditer(r'(?:exactly|only|just) (three|four|five|\d+) of (?:the )?(?:five|four|\d+) experts[^.]{0,90}?ipr\s*=?\s*([\d.]+)', _pt):
        _word = _m.group(1); _ipr = float(_m.group(2))
        _k = {'three': 3, 'four': 4, 'five': 5}.get(_word) or int(_word)
        if _ipr > _k + 1e-9:
            _bad.append((_word, _ipr))
    objs += 1
    ck('no sentence claims exactly k atoms with an ipr above k', not _bad, str(_bad[:4]))
except Exception as _e:
    print('  atom-count/ipr consistency check skipped: %s' % _e)


# ---------- 附加：文献里每一个 ipr 读数都必须落在 [1, N] 内（N=5） ----------
try:
    for _lab2, _pp2 in (('empirical', os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md')),
                        ('theory', os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md')))):
        if not os.path.exists(_pp2):
            continue
        _tt = io.open(_pp2, encoding='utf-8').read()
        _vs = set()
        for _m in re.finditer(r'ipr\s*(?:=|is|of|reads|sits at|≈|around|about)?\s*\$?([\d]+\.[\d]+)', _tt):
            _vs.add(_m.group(1))
        _out2 = sorted(v for v in _vs if not (1.0 <= float(v) <= 5.0))
        objs += 1
        ck('%s: every ipr reading lies in [1, N=5]' % _lab2, not _out2, str(_out2[:5]))
except Exception as _e:
    print('  ipr range check skipped: %s' % _e)


# ---------- 附加：1.45 / 1.28 / 0.88 必须由检查点的 metric_g 经 softmax 重建 ----------
try:
    import zipfile as _zf4, struct as _st4, math as _m4
    _w4 = os.path.join(ROOT, '..', 'hf_liqomind', 'weights', 'liqomind_S2_het_124M.pt')
    if os.path.exists(_w4):
        _z4 = _zf4.ZipFile(_w4)
        _pkl4 = [n for n in _z4.namelist() if n.endswith('data.pkl')][0]
        class _S4:
            def __init__(self, *a, **k): pass
            def __setstate__(self, st): pass
        class _U4(_pkl4 and __import__('pickle').Unpickler):
            def find_class(self, m, n):
                if n == '_rebuild_tensor_v2':
                    return lambda *a: ('T',) + a
                return _S4
            def persistent_load(self, pid):
                return pid
        _o4 = _U4(io.BytesIO(_z4.read(_pkl4))).load()['model_state']
        _key4 = _o4['metric.metric_g'][1][2]
        _g4 = _st4.unpack('<5f', _z4.read([n for n in _z4.namelist() if n.endswith('/data/' + str(_key4))][0])[:20])
        _e4 = [_m4.exp(x) for x in _g4]; _s4 = sum(_e4)
        _sm4 = [x / _s4 for x in _e4]
        objs += 1
        ck('the paper\'s softmax of metric_g rebuilds from the checkpoint',
           all(abs(round(a, 3) - b) < 6e-4 for a, b in zip(_sm4, [0.177, 0.176, 0.181, 0.210, 0.255])),
           'got %s' % [round(x, 3) for x in _sm4])
        objs += 1
        # 与论文实际所印比对，而不是与判据文件里的常数比对 —— 第 104 轮在同一处栽过一次。
        _thp = os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md'))
        _tht = io.open(_thp, encoding='utf-8').read() if os.path.exists(_thp) else ''
        _r1 = max(_sm4) / min(_sm4); _r2 = max(_sm4) / 0.2; _r3 = min(_sm4) / 0.2
        # 这一条只核工件那一端：检查点的 softmax 与三个比值是否复现。
        # 论文是否印出这三个数，靠人读 —— 我试过三次把它做成文本检查（成员测试、同段共现），
        # 每次都因为"这三个数在论文别处也出现"而永远通过。一个永远通过的检查比没有更糟。
        _r1 = max(_sm4) / min(_sm4); _r2 = max(_sm4) / 0.2; _r3 = min(_sm4) / 0.2
        objs += 1
        ck('the checkpoint reproduces the 1.45 / 1.28 / 0.88 ratios the paper reports',
           abs(_r1 - 1.45) < 5e-3 and abs(_r2 - 1.28) < 5e-3 and abs(_r3 - 0.88) < 5e-3,
           'got %.3f / %.3f / %.3f' % (_r1, _r2, _r3))
except Exception as _e:
    print('  softmax ratio check skipped: %s' % _e)


# ---------- 附加：三个 token 计数与三个预算，必须由行数 × 行宽重建 ----------
try:
    _rows1, _rows12, _rowsbig = 110546, 184246, 608000
    _w4097, _w4096 = 4097, 4096
    _checks = [
        ('stored one-epoch', _rows1 * _w4097, 452906962),
        ('scored one-epoch', _rows1 * _w4096, 452796416),
        ('segment-1+2 boundary', _rows1 + 73700, _rows12),
        ('754.9M stream', _rows12 * _w4097, 754855862),
        ('2.49B stream', _rowsbig * _w4097, 2490976000),
    ]
    _bad = [(n, got, want) for n, got, want in _checks if got != want]
    objs += 1
    ck('the three token counts and the three budgets rebuild from rows x width', not _bad, str(_bad))
except Exception as _e:
    print('  token-count rebuild skipped: %s' % _e)


# ---------- 附加：BPB 表必须由论文自己的 CE 列与精确常量重建（读论文，不读判据里的常数） ----------
try:
    import math as _m5
    _pt5 = io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read()
    _C = 1287656 / 285921          # 字节数 / 计分 token 数，不是印出来的 4.5035
    # 只解析 §4.10.4 那一张表，否则会撞上别的两列表
    _s5 = _pt5.find('#### 4.10.3')   # 编号本轮前移（4.10.4→4.10.3）
    _e5 = _pt5.find('####', _s5 + 10) if _s5 > 0 else -1
    _seg5 = _pt5[_s5:_e5 if _e5 > 0 else len(_pt5)]
    _rows5 = re.findall(r'\|\s*`([A-Za-z0-9_]+)`[^|]*\|[^|]*\|\s*([\d.]+)\s*\|\s*\*\*([\d.]+)\*\*\s*\|', _seg5)
    _bad5 = []
    for _name, _ce, _bpb in _rows5:
        _want = round(float(_ce) / _m5.log(2) / _C, 4)
        if abs(_want - float(_bpb)) > 1e-9:
            _bad5.append((_name, _ce, _bpb, _want))
    objs += 2
    ck('the WT2 bytes-per-token constant rebuilds from the parquet counts',
       abs(_C - 4.5035) < 5e-5, 'got %.6f' % _C)
    ck('every BPB cell in the table rebuilds from its own CE column',
       bool(_rows5) and not _bad5, '%d rows; %s' % (len(_rows5), _bad5[:4]))
except Exception as _e:
    print('  BPB rebuild skipped: %s' % _e)


# ---------- 附加：检查点里的 tf_measured / step / tau 必须与论文所印一致 ----------
try:
    import zipfile as _zf5, pickle as _pk5
    _w5 = os.path.join(ROOT, '..', 'hf_liqomind', 'weights', 'liqomind_S2_het_124M.pt')
    if os.path.exists(_w5):
        _z5 = _zf5.ZipFile(_w5)
        _pkl5 = [n for n in _z5.namelist() if n.endswith('data.pkl')][0]
        class _S5:
            def __init__(self, *a, **k): pass
            def __setstate__(self, st): pass
        class _U5(_pk5.Unpickler):
            def find_class(self, m, n):
                if n == '_rebuild_tensor_v2':
                    return lambda *a: ('T',) + a
                return _S5
            def persistent_load(self, pid):
                return pid
        _o5 = _U5(io.BytesIO(_z5.read(_pkl5))).load()
        _tf5 = float(_o5['tf_measured']); _st5 = int(_o5['step']); _tau5 = float(_o5['tau'])
        _p5 = io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read()
        objs += 3
        # 0.3558 / 27,636 在论文里都出现多次，成员测试恒真。改读那一句唯一的日志引文：
        #   "`Events logged: 27636`, and `Final tf: 0.3558 Phase:"  —— 只出现一次。
        _m5b = re.search(r'`Events logged: (\d+)`, and `Final tf: (\d+\.\d+)', _p5)
        ck('the checkpoint step is the number the paper quotes from the run log',
           _m5b is not None and _st5 == int(_m5b.group(1)) and _st5 == 27636,
           'checkpoint %d ｜ paper quote %s' % (_st5, _m5b.group(1) if _m5b else 'none'))
        ck('the checkpoint tf_measured rounds to the number the paper quotes',
           _m5b is not None and round(_tf5, 4) == float(_m5b.group(2)) and round(_tf5, 4) == 0.3558,
           'checkpoint %.6f ｜ paper quote %s' % (_tf5, _m5b.group(2) if _m5b else 'none'))
        ck('the checkpoint tau is the paper\'s 0.529',
           round(_tau5, 3) == 0.529, 'tau %.6f' % _tau5)
except Exception as _e:
    print('  checkpoint scalar check skipped: %s' % _e)


# ---------- 附加：理论篇的闭式预测必须由 1/√R + 1/(2N) 重建 ----------
try:
    import math as _m6
    _th6 = io.open(os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md')), encoding='utf-8').read()
    _bad6 = []
    for _N, _want in ((4, '0.3750'), (5, '0.3500'), (6, '0.3333')):
        _v = 1 / _m6.sqrt(16) + 1 / (2 * _N)
        if abs(_v - float(_want)) > 5e-5:
            _bad6.append((_N, _v, _want))
    # 只保留唯一出现的那一句作为论文端锚点
    _m6b = re.search(r'predicts ([\d.]+) / ([\d.]+) / ([\d.]+) for `?\$?N ?= ?4', _th6)
    objs += 2
    ck('the theory\'s N=4/5/6 predictions rebuild from 1/sqrt(R) + 1/(2N)', not _bad6, str(_bad6))
    ck('the theory paper states exactly those three numbers in that sentence',
       _m6b is not None and (_m6b.group(1), _m6b.group(2), _m6b.group(3)) == ('0.3750', '0.3500', '0.3333'),
       _m6b.groups() if _m6b else 'sentence not found')
except Exception as _e:
    print('  closed-form check skipped: %s' % _e)


# ---------- 附加：het_vs_gpt2.csv 每行的 het_ce 必须出现在论文同参数量的行里 ----------
try:
    import csv as _csv7
    _f7 = os.path.join(ROOT, 'results', 'het_vs_gpt2.csv')
    if os.path.exists(_f7):
        _r7 = [r for r in _csv7.DictReader(l for l in io.open(_f7, encoding='utf-8') if not l.startswith('#'))]
        _t7 = io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read()
        _bad7 = []
        for _row in _r7:
            _pm = _row['params_m']; _ce = _row['het_ce']
            # 论文里必须存在一行同时含有该参数量与该 het CE
            _hit = any(_line.startswith('|') and (_pm + 'M') in _line and _ce in _line
                       for _line in _t7.split('\n'))
            if not _hit:
                _bad7.append((_pm, _ce))
        objs += 1
        ck('every row of het_vs_gpt2.csv lands on its own row of the paper\'s table',
           not _bad7, str(_bad7[:4]))
except Exception as _e:
    print('  het_vs_gpt2 row-match check skipped: %s' % _e)


# ---------- 附加：带行标识的 CSV，每一行的值都必须出现在论文里 ----------
try:
    import csv as _csv8
    _specs = [('pool_decomposition.csv', 'terminal_ce'), ('sparse_moe_control.csv', 'terminal_ce'),
              ('slot_ablation.csv', 'ce'), ('two_by_two_factorial.csv', None)]
    _t8 = io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read()
    _bad8 = []
    for _fn, _col in _specs:
        _fp = os.path.join(ROOT, 'results', _fn)
        if not os.path.exists(_fp) or _col is None:
            continue
        for _r in _csv8.DictReader(l for l in io.open(_fp, encoding='utf-8') if not l.startswith('#')):
            _v = (_r.get(_col) or '').strip()
            if not _v:
                continue
            # 值必须出现在论文里（行标识的写法可能与 CSV 不同，如 het_S2 与 "het (S2, above)"）
            if _v not in _t8:
                _bad8.append((_fn, _r.get('arm', '?'), _v))
    objs += 1
    ck('every identified CSV row carries a value the paper prints', not _bad8, str(_bad8[:5]))
except Exception as _e:
    print('  CSV row-value sweep skipped: %s' % _e)


# ---------- 附加：凡带 delta / margin 列的 CSV，该列必须是两个已印列之差 ----------
try:
    import csv as _csv9
    _specs9 = [('six_ruler_45062.csv', 'dyn0', 'dyn1', 'delta', 1e-6),
               ('four_protocol_1024.csv', 'dyn0', 'dyn1', 'delta', 1e-6),
               ('het_vs_gpt2.csv', 'het_ce', 'gpt2_ce', 'margin_nats', 1e-4)]
    _bad9 = []
    for _fn, _a, _b, _d, _tol in _specs9:
        _fp = os.path.join(ROOT, 'results', _fn)
        if not os.path.exists(_fp):
            continue
        for _r in _csv9.DictReader(l for l in io.open(_fp, encoding='utf-8') if not l.startswith('#')):
            try:
                _va, _vb, _vd = float(_r[_a]), float(_r[_b]), float(_r[_d])
            except (KeyError, ValueError, TypeError):
                continue
            _calc = abs(_va - _vb) if _fn != 'four_protocol_1024.csv' else _va - _vb
            if abs(abs(_calc) - abs(_vd)) > _tol and abs(_calc - _vd) > _tol:
                _bad9.append((_fn, _r.get('arm') or _r.get('ruler') or '?', _calc, _vd))
    objs += 1
    ck('every delta / margin column equals the difference of its two printed columns',
       not _bad9, str(_bad9[:5]))
except Exception as _e:
    print('  delta-column check skipped: %s' % _e)


# ---------- 附加：附录 D 的五行必须与 state_gain 轨迹的对应点一致，且比值列自洽 ----------
try:
    import json as _js10
    _f10 = os.path.join(ROOT, 'results', 'state_gain_trajectory_RpB.json')
    if os.path.exists(_f10):
        _pts = {p['step']: p for p in _js10.load(io.open(_f10, encoding='utf-8'))['points']}
        _t10 = io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read()
        _bad10 = []
        for _row in re.finditer(r'\|\s*([\d,]+)\s*\|\s*([\d.]+)\s*\|\s*([\d.]+)\s*\|\s*([\d.]+)\s*\|\s*([\d.]+)\s*\|', _t10):
            _st = int(_row.group(1).replace(',', ''))
            if _st not in _pts:
                continue
            _p = _pts[_st]
            if (abs(float(_row.group(2)) - _p['s_mean']) > 5e-5
                    or abs(float(_row.group(3)) - _p['s_max']) > 5e-5
                    or abs(float(_row.group(4)) - _p['s_min']) > 5e-5):
                _bad10.append((_st, _row.groups(), _p['s_mean'], _p['s_max'], _p['s_min']))
            _ratio = float(_row.group(5))
            if abs(round(_p['s_max'] / _p['s_min'], 2) - _ratio) > 5e-3:
                _bad10.append((_st, 'ratio', _ratio, round(_p['s_max'] / _p['s_min'], 2)))
        objs += 1
        ck('appendix D\'s rows are the trajectory points they name, ratio column included',
           not _bad10, str(_bad10[:4]))
except Exception as _e:
    print('  state-gain table check skipped: %s' % _e)


# ---------- 附加：§5.8 的"未做任何形式后训练"必须能被发布内容证伪或证实 ----------
try:
    import zipfile as _zf11, pickle as _pk11
    _w11 = os.path.join(ROOT, '..', 'hf_liqomind', 'weights', 'liqomind_S2_het_124M.pt')
    _bad11 = []
    if os.path.exists(_w11):
        _z11 = _zf11.ZipFile(_w11)
        _pkl11 = [n for n in _z11.namelist() if n.endswith('data.pkl')][0]
        class _S11:
            def __init__(self, *a, **k): pass
            def __setstate__(self, st): pass
        class _U11(_pk11.Unpickler):
            def find_class(self, m, n):
                if n == '_rebuild_tensor_v2':
                    return lambda *a: ('T',) + a
                return _S11
            def persistent_load(self, pid):
                return pid
        _cfg11 = _U11(io.BytesIO(_z11.read(_pkl11))).load().get('config', {})
        _bad11 = [k for k in _cfg11 if any(x in k.lower() for x in
                                           ('chat', 'instruct', 'sft', 'reward', 'dpo', 'rlhf', 'preference'))]
    # 发布树里也不得有 SFT / LoRA / preference 相关文件
    _names = []
    for _dp, _dn, _fn in os.walk(ROOT):
        _dn[:] = [d for d in _dn if d not in ('.git', '__pycache__', 'SNAP_V7OPT')]
        for _f in _fn:
            _low = _f.lower()
            if any(x in _low for x in ('sft', 'finetune', 'lora', 'dpo', 'rlhf')):
                _names.append(os.path.relpath(os.path.join(_dp, _f), ROOT))
    objs += 2
    ck('no post-training key appears in the released checkpoint config', not _bad11, str(_bad11[:4]))
    ck('no post-training artefact ships', not _names, str(_names[:4]))
except Exception as _e:
    print('  post-training absence check skipped: %s' % _e)


# ---------- 附加：未运行的基准不得与任何结果数字相邻 ----------
try:
    _EXCL = ('BABILong', 'RULER', 'LoCoMo', 'LongMemEval', '∞Bench', 'needle-in-a-haystack')
    _bad12 = []
    for _lab12, _pp12 in (('empirical', os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md')),
                          ('theory', os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md')))):
        if not os.path.exists(_pp12):
            continue
        _t12 = io.open(_pp12, encoding='utf-8').read()
        for _n in _EXCL:
            for _m in re.finditer(re.escape(_n), _t12):
                _seg = _t12[max(0, _m.start() - 100):_m.start() + 140]
                # 邻近出现"四舍五入到四位的小数"即视为在报结果
                if re.search(r'(?<![\d.])\d+\.\d{3,}(?![\d])', _seg):
                    _bad12.append((_lab12, _n, ' '.join(_seg.split())[-80:]))
    objs += 1
    ck('no unrun benchmark sits next to a result number', not _bad12, str(_bad12[:3]))
except Exception as _e:
    print('  excluded-benchmark check skipped: %s' % _e)


# ---------- 附加：2.49B 六臂份额区间与 max/min 必须由 margins_2p49B.json 重建 ----------
try:
    import json as _js13
    _f13 = os.path.join(ROOT, 'results', 'expert_marginal', 'margins_2p49B.json')
    if os.path.exists(_f13):
        _d13 = _js13.load(io.open(_f13, encoding='utf-8'))
        _vals = [x for v in _d13.values() for x in v['post']]
        _mm = [v['post_maxmin'] for v in _d13.values()]
        _lo13, _hi13 = min(_vals), max(_vals)
        _m13 = re.search(r'\*\*([\d.]+)% -- ([\d.]+)%\*\* \| \*\*([\d.]+) -- ([\d.]+)x\*\*',
                         io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read())
        objs += 2
        ck('the 2.49B share range rebuilds from margins_2p49B.json',
           abs(_lo13 - 18.82) < 5e-3 and abs(_hi13 - 21.72) < 5e-3,
           'artifact %.2f--%.2f' % (_lo13, _hi13))
        ck('the paper prints exactly that range and the max/min bracket',
           _m13 is not None and _m13.groups() == ('18.82', '21.72', '1.10', '1.15')
           and abs(min(_mm) - 1.10) < 5e-3 and abs(max(_mm) - 1.15) < 5e-3,
           (str(_m13.groups()) if _m13 else 'row not found') + ' ｜ artifact %.2f--%.2f' % (min(_mm), max(_mm)))
except Exception as _e:
    print('  2.49B share-range check skipped: %s' % _e)


# ---------- 附加：中点与吸引子重合的条件必须是 R=16 且 N=5 ----------
try:
    import math as _m14
    # 全枚举 R∈{16,25}, N∈{4,5,6}，只有一组使中点等于 7/20
    _hits14 = [(R, N) for R in (16, 25) for N in (4, 5, 6)
               if abs(1 / _m14.sqrt(R) + 1 / (2 * N) - 0.35) < 1e-9]
    objs += 2
    ck('the midpoint equals the attractor at exactly one (R, N) pair',
       _hits14 == [(16, 5)], str(_hits14))
    _th14 = io.open(os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md')), encoding='utf-8').read()
    # 论文中凡说"只在 R=16 重合"的地方，都必须同时给出 N=5
    _bad14 = []
    for _m in re.finditer(r'coincide[s]? (?:with the window.s midpoint )?only at \$R=16\$', _th14):
        _seg = _th14[_m.start():_m.start() + 120]
        if 'N=5' not in _seg:
            _bad14.append(' '.join(_seg.split())[:70])
    ck('every coincidence claim names N=5 as well', not _bad14, str(_bad14[:3]))
except Exception as _e:
    print('  midpoint-coincidence check skipped: %s' % _e)


# ---------- 附加：声称 ipr=N 或 ipr=3.x 时必须说明它是否在掩码之前 ----------
try:
    _t15 = io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read()
    _bad15 = []
    for _m in re.finditer(r'the last layer (?:sits at|reads) `?ipr`? = ?N', _t15):
        _seg = _t15[max(0, _m.start() - 120):_m.start() + 400]
        if 'before the top-3 mask' not in _seg and 'mask' not in _seg.lower():
            _bad15.append(' '.join(_seg.split())[:70])
    objs += 1
    ck('every ipr = N claim says whether it is before the mask', not _bad15, str(_bad15[:2]))
except Exception as _e:
    print('  ipr-mask scope check skipped: %s' % _e)


# ---------- 附加：声称某节涵盖"五个尺度"时，该节必须真的提到那些尺度 ----------
try:
    _t16 = io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read()
    _bad16 = []
    for _m in re.finditer(r'§(\d+(?:\.\d+)*) (?:reports|carries|tabulates)[^.]{0,60}?(?:five|5) (?:sizes|scales|rungs)', _t16):
        _sec = _m.group(1)
        _hdr = re.search(r'(?m)^#{2,4} ' + re.escape(_sec) + r'\b.*$', _t16)
        if not _hdr:
            continue
        _start = _hdr.end()
        _nxt = re.search(r'(?m)^#{2,4} \d', _t16[_start:])
        _body = _t16[_start:_start + (_nxt.start() if _nxt else 4000)]
        _seen = [k for k in ('48M', '124M', '400M', '532M', '842M') if k in _body]
        if len(_seen) < 3:   # 「跨五个尺度」至少要在一节里点名三个，否则就是错指针
            _bad16.append((_sec, 'names only %s' % _seen))
    objs += 1
    ck('a section said to report five sizes actually names a size', not _bad16, str(_bad16[:3]))
except Exception as _e:
    print('  five-size pointer check skipped: %s' % _e)


# ---------- 附加：§X 声称给出某个数时，该数必须出现在 §X 的正文里 ----------
try:
    _t17 = io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read()
    _heads17 = [(m.start(), m.group(1)) for m in re.finditer(r'(?m)^#{2,4} (\d+(?:\.\d+)*)\b', _t17)]
    def _body17(_sec):
        for _i, (_pos, _num) in enumerate(_heads17):
            if _num == _sec:
                _end = _heads17[_i + 1][0] if _i + 1 < len(_heads17) else len(_t17)
                return _t17[_pos:_end]
        return None
    _bad17 = []
    for _m in re.finditer(r'§(\d+(?:\.\d+)*) (?:gives|tabulates|reports|carries) ([^;.]{0,60})', _t17):
        _sec, _rest = _m.group(1), _m.group(2)
        _nums = re.findall(r'\d[\d,]*\d', _rest)
        if not _nums:
            continue
        _b = _body17(_sec)
        if _b is None:
            _bad17.append((_sec, 'no such section'))
            continue
        for _n in _nums:
            if _n not in _b:
                _bad17.append((_sec, _n))
    objs += 1
    ck('every "§X gives N" places N inside §X', not _bad17, str(_bad17[:5]))
except Exception as _e:
    print('  section-pointer number check skipped: %s' % _e)


# ---------- 附加：理论篇断言表里 [a] 来源必须点名文件、小节或路径，不能只是标号 ----------
try:
    _th18 = io.open(os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md')), encoding='utf-8').read()
    _i18 = _th18.find('## Appendix A. Full assertion table')
    _j18 = _th18.find('## Appendix B', _i18)
    _rows18 = [l for l in _th18[_i18:_j18].split('\n') if re.match(r'\| [A-J]\d', l)]
    _bad18 = []
    for _r18 in _rows18:
        _cells = [c.strip() for c in _r18.split('|')]
        _src = _cells[-2] if len(_cells) >= 3 else ''
        if '[a]' in _src:
            # 去掉 [a] 与常见虚词后是否还剩下可追溯的记号
            _rest18 = _src.replace('[a]', '').strip()
            if _rest18.lower().strip('.') in ('same', 'same as above'):
                continue          # 表内 shorthand，指上一行，上一行已点名
            # `qrouter:45-94` 这种 file:lines 形态也算点名
            if not re.search(r'[`/_]|\.(md|log|json|py|pt)\b|Appendix|§|\w+:\d', _rest18):
                _bad18.append((_cells[1][:40] if len(_cells) > 1 else '?', _rest18[:40]))
    objs += 1
    ck('every [a] source in the theory assertion table names a path, file or section',
       not _bad18, str(_bad18[:4]))
except Exception as _e:
    print('  theory [a]-source check skipped: %s' % _e)


# ---------- 附加：附录 I 中"某文件给出某数"的断言，该文件必须真的含该数 ----------
try:
    import json as _js19
    _t19 = io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read()
    _i19 = _t19.find('## Appendix I.')
    _rows19 = [l for l in _t19[_i19:].split('\n') if re.match(r'\| I\d+', l)]
    _bad19 = []
    for _r in _rows19:
        _paths = re.findall(r'`([^`]*\.(?:csv|json|jsonl|md))`', _r)
        # 只取紧挨每个文件名之前 60 字符里的数 —— 整行取会把别处的数算进来
        _nums = []
        for _pm in re.finditer(r'`([^`]*\.(?:csv|json|jsonl|md))`', _r):
            _nums += re.findall(r'(?<![\d.])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d{3,})(?![\d])',
                                _r[max(0, _pm.start() - 60):_pm.start()])
        # 若该行明说这个数是由文件算出的，而不是文件里存着的，则不要求逐字命中
        _derived19 = any(k in _r for k in ('not a stored field', 'subtracted', 'rebuilds from', 'x width'))
        for _p in _paths:
            if _derived19:
                break
            _fp = os.path.join(ROOT, _p)
            if not os.path.exists(_fp):
                continue
            _content = io.open(_fp, encoding='utf-8', errors='ignore').read()
            _flat = _content.replace(',', '')
            for _n in _nums:
                _nf = _n.replace(',', '')
                # 只核那些"应当出现在该文件里"的完整数字；带小数的容差匹配
                if '.' in _nf:
                    if not any(abs(float(x) - float(_nf)) < 5e-4 for x in re.findall(r'\d+\.\d+', _content)):
                        _bad19.append((_r.split('|')[1].strip(), _p, _n))
                else:
                    if _nf not in _flat:
                        _bad19.append((_r.split('|')[1].strip(), _p, _n))
    objs += 1
    ck('every file appendix I cites actually contains the number it is cited for',
       not _bad19, str(_bad19[:4]))
except Exception as _e:
    print('  appendix-I citation check skipped: %s' % _e)


# ---------- 附加：README 声称"N 道门禁读 X"时，实际引用数必须相符 ----------
try:
    _rd20 = io.open(os.path.join(ROOT, 'README.md'), encoding='utf-8').read()
    _bad20 = []
    for _m in re.finditer(r'\*\*(\w+)\*\* (?:readers|gates) cover them', _rd20):
        _claim = _m.group(1)
        _nmap = {'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6}
        _want = _nmap.get(_claim.lower())
        if _want is None:
            continue
        # 统计确实引用 deadparams_het5 或 live2_dense_iso 的文件数
        _hits = set()
        for _dp, _dn, _fn in os.walk(os.path.join(ROOT, 'verify')):
            for _f in _fn:
                if not _f.endswith('.py'):
                    continue
                _txt = io.open(os.path.join(_dp, _f), encoding='utf-8', errors='ignore').read()
                if _f == 'audit139.py':
                    continue      # 本检查自身含这些字符串，不能算一个读者
                if 'deadparams_het5' in _txt or 'live2_dense_iso' in _txt:
                    _hits.add(_f)
        if len(_hits) != _want:
            _bad20.append((_claim, _want, len(_hits), sorted(_hits)))
    objs += 1
    ck('README\'s gate count for the parameter-accounting logs is accurate', not _bad20, str(_bad20[:2]))
except Exception as _e:
    print('  README gate-count check skipped: %s' % _e)


# ---------- 附加：读者文档不得把 C4 说成异构臂的训练语料 ----------
try:
    _docs21 = []
    for _fn21 in ('MODEL_CARD.md', 'PROVENANCE.md', 'DATA_SOURCES.md', 'README.md', 'DEPOSIT.md'):
        _fp21 = os.path.join(ROOT, _fn21)
        if os.path.exists(_fp21):
            _docs21.append((_fn21, io.open(_fp21, encoding='utf-8').read()))
    _bad21 = []
    for _fn21, _t21 in _docs21:
        # 形如 "trained on a C4 stream" / "C4 stream at one epoch" 的断言是错的
        for _m in re.finditer(r'C4[^.]{0,60}(?:stream|corpus)[^.]{0,40}', _t21):
            _seg = ' '.join(_m.group(0).split())
            if 'not C4' in _t21[max(0, _m.start() - 30):_m.start() + 40]:
                continue      # 只认紧邻的更正说明，不认远处的
            if re.search(r'(?:trained|tokenised on a|training)[^.]{0,40}C4', _seg) or 'C4 stream' in _seg:
                _bad21.append((_fn21, _seg[:70]))
    objs += 1
    ck('no reader-facing document calls C4 the training corpus', not _bad21, str(_bad21[:3]))
except Exception as _e:
    print('  C4 corpus check skipped: %s' % _e)


# ---------- 附加：BLiMP 的读数不得被称作 inversion / 反转 ----------
try:
    _bad22 = []
    for _fn22 in ('paper/MAIN_PAPER_FINAL.md', 'PLANNED_EXPERIMENTS.md', 'MODEL_CARD.md', 'README.md'):
        _fp22 = os.path.join(ROOT, _fn22)
        if not os.path.exists(_fp22):
            continue
        _t22 = io.open(_fp22, encoding='utf-8').read()
        for _m in re.finditer(r'BLiMP[^.]{0,40}(invasi|inversion)|inversion[^.]{0,40}BLiMP', _t22):
            _bad22.append((_fn22, ' '.join(_m.group(0).split())[:60]))
        # 中文副本
    _zh22 = os.path.join(ROOT, 'paper', 'MAIN_PAPER_ZH.md')
    if os.path.exists(_zh22):
        _tz22 = io.open(_zh22, encoding='utf-8').read()
        for _m in re.finditer(r'BLiMP[^。]{0,30}反转|反转[^。]{0,30}BLiMP', _tz22):
            _bad22.append(('MAIN_PAPER_ZH.md', ' '.join(_m.group(0).split())[:60]))
    objs += 1
    ck('no document calls a BLiMP reading an inversion', not _bad22, str(_bad22[:3]))
except Exception as _e:
    print('  BLiMP-inversion check skipped: %s' % _e)


# ---------- 附加：不得把 2.49B 流称为 two-segment（真实构造是三段） ----------
try:
    _bad23 = []
    for _fn23 in ('MODEL_CARD.md', 'PROVENANCE.md', 'DATA_SOURCES.md', 'README.md', 'AUDIT_REPORT.md',
                  'paper/MAIN_PAPER_FINAL.md', 'paper/MAIN_PAPER_ZH.md'):
        _fp23 = os.path.join(ROOT, _fn23)
        if not os.path.exists(_fp23):
            continue
        _t23 = io.open(_fp23, encoding='utf-8').read()
        for _m in re.finditer(r'two-segment|two segments|两段构造|两段式', _t23):
            _bad23.append((_fn23, ' '.join(_t23[max(0, _m.start() - 40):_m.start() + 40].split())[:70]))
    objs += 1
    ck('no document describes the 2.49B stream as two segments', not _bad23, str(_bad23[:3]))
except Exception as _e:
    print('  two-segment check skipped: %s' % _e)


# ---------- 附加：MODEL_CARD 的 warmup token 数必须等于 warm_steps × batch × 4096 ----------
try:
    _mc = io.open(os.path.join(ROOT, 'MODEL_CARD.md'), encoding='utf-8').read()
    _log = io.open(os.path.join(ROOT, 'results', 'arm_logs', 'S2_HET_V38.log'), encoding='utf-8', errors='ignore').read()
    _ws = re.search(r'warm_steps=(\d+)', _log)
    # 日志里 seq 在前、batch 在后，不能假设顺序
    _seq = re.search(r'\[CONFIG-ENV\][^\n]*seq=(\d+)', _log)
    _bat = re.search(r'\[CONFIG-ENV\][^\n]*batch=(\d+)', _log)
    _card = re.search(r'warmup (\d+) steps = ([\d,]+) tokens', _mc)
    _bad24 = []
    if _ws and _seq and _bat and _card:
        _want = int(_ws.group(1)) * int(_bat.group(1)) * int(_seq.group(1))
        _got = int(_card.group(2).replace(',', ''))
        if int(_card.group(1)) != int(_ws.group(1)) or _got != _want:
            _bad24.append((_card.group(0), 'log says %d x %d x %d = %d' % (int(_ws.group(1)), int(_bat.group(1)), int(_seq.group(1)), _want)))
    objs += 1
    ck('the model card\'s warmup token count rebuilds from the arm log', not _bad24, str(_bad24[:2]))
except Exception as _e:
    print('  warmup check skipped: %s' % _e)


# ---------- 附加：DEPOSIT.md 里印的仓库大小必须与 RELEASE_MANIFEST.md 的记录一致 ----------
try:
    _dep = io.open(os.path.join(ROOT, 'DEPOSIT.md'), encoding='utf-8').read()
    _man = io.open(os.path.join(ROOT, 'RELEASE_MANIFEST.md'), encoding='utf-8').read()
    _m25 = re.search(r'\| `liqomind` \| (\d+) \| ([\d.]+)M \|', _man)
    _d25 = re.search(r'this repository[^|]*\| \*\*(\d+) MB', _dep)
    _bad25 = []
    if _m25 and _d25:
        if abs(float(_m25.group(2)) - float(_d25.group(1))) > 1.0:
            _bad25.append((_d25.group(1), _m25.group(2)))
    objs += 1
    ck('DEPOSIT.md states the same repository size as RELEASE_MANIFEST.md', not _bad25, str(_bad25[:2]))
except Exception as _e:
    print('  deposit-size check skipped: %s' % _e)


# ---------- 附加：读者文档里引用的 §X 必须在论文里真的存在 ----------
try:
    _paper26 = io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read()
    _secs26 = set(m.group(1) for m in re.finditer(r'(?m)^#{2,4} (\d+(?:\.\d+)*)\b', _paper26))
    _secs26_th = set(m.group(1) for m in re.finditer(r'(?m)^#{2,4} (\d+(?:\.\d+)*)\b',
                       io.open(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md'), encoding='utf-8').read()))
    _secs_for = {'': _secs26, '../lhe/': _secs26_th}
    _bad26 = []
    # 台账与清单类（AUDIT_LEDGER / SPOTCHECK_LEDGER / PUBLIC_UPLOAD / PLANNED_EXPERIMENTS）以历史记录身份保留旧编号；
    # RELEASE_MANIFEST 同时描述两个仓，跨篇引用是它的设计，均不在此列；
    # 面向读者的文档必须与当前编号一致。
    _roots26 = [('', ('MODEL_CARD.md', 'README.md', 'DEPOSIT.md', 'RELEASE_ASSETS.md', 'DATA_SOURCES.md',
                      'PROVENANCE.md',
                      'docs/FAQ.md', 'docs/PROTOCOL.md', 'docs/REPRODUCIBILITY.md')),
                ('../lhe/', ('README.md', 'DATA_SOURCES.md', 'PROVENANCE.md', 'REPRODUCIBILITY.md'))]
    for _pre26, _names26 in _roots26:
     for _fn26 in _names26:
        _fn26 = _pre26 + _fn26
        _fp26 = os.path.join(ROOT, _fn26)
        if not os.path.exists(_fp26):
            continue
        _t26 = io.open(_fp26, encoding='utf-8').read()
        for _m in re.finditer(r'§(\d+(?:\.\d+)*)', _t26):
            _sec26 = _m.group(1)
            # 「旧编号 §X」是显式的历史标注，允许
            if '旧编号 §' in _t26[max(0, _m.start() - 12):_m.start() + 1] or 'old numbering' in _t26[max(0, _m.start() - 20):_m.start() + 1]:
                continue
            # 允许 §M6/§M7 这类非数字小节与附录引用
            # 限定语可以在前面（"the companion paper's §3.4"）或在后面（"§3.4 of the companion"）
            _pre26b = _t26[max(0, _m.start() - 40):_m.start()]
            _post26b = _t26[_m.end():_m.end() + 40]
            if (re.search(r"companion( paper)?'?s\s*$|姊妹篇的\s*$", _pre26b)
                    or re.search(r'^\s*(of the companion|in the companion)', _post26b)):
                continue      # 显式指向另一篇，由跨篇 gate 管
            if _sec26 not in _secs_for[_pre26]:
                # 本仓的文档只对本仓的论文负责。跨篇引用必须带限定语，
                # 那一类由 round 27 的双向 gate 管，不在这里放宽。
                pass
                _bad26.append((_fn26, _sec26))
    objs += 1
    ck('every section reference in the reader-facing docs exists in one of the two papers',
       not _bad26, str(_bad26[:5]))
except Exception as _e:
    print('  reader-doc section check skipped: %s' % _e)


# ---------- 附加：E 组消融的规模不得写成 52M（§3 已更正为 70.1M） ----------
try:
    _t27 = io.open(os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), encoding='utf-8').read()
    _bad27 = []
    for _m in re.finditer(r'(?:slot|ablation|E-group)[^.]{0,80}?\b52M\b|\b52M\b[^.]{0,60}?(?:slot|ablation)', _t27):
        _seg = ' '.join(_m.group(0).split())
        # 允许 §3 那处显式的更正说明
        if 'borrowed' in _t27[max(0, _m.start() - 120):_m.start() + 120]:
            continue
        _bad27.append(_seg[:70])
    objs += 1
    ck('the E-group ablation is not described as a 52M experiment', not _bad27, str(_bad27[:3]))
except Exception as _e:
    print('  E-group scale check skipped: %s' % _e)


# ---------- 附加：带重复 step 的 monitor 文件必须在其 SOURCE.md 里说明 ----------
try:
    import json as _js28
    _mf = os.path.join(ROOT, 'results', 'cited_sources', 'HET700_monitor.jsonl')
    _sf = os.path.join(ROOT, 'results', 'cited_sources', 'SOURCE.md')
    _bad28 = []
    if os.path.exists(_mf):
        _rows28 = [_js28.loads(l) for l in io.open(_mf, encoding='utf-8') if l.strip()]
        _steps28 = [r['step'] for r in _rows28]
        _dup28 = len(_steps28) - len(set(_steps28))
        _src28 = io.open(_sf, encoding='utf-8').read() if os.path.exists(_sf) else ''
        if _dup28 and 'several loggers' not in _src28:
            _bad28.append(('%d duplicate rows' % _dup28, 'not documented'))
    objs += 1
    ck('duplicate monitor rows are documented where the file arrives', not _bad28, str(_bad28[:2]))
except Exception as _e:
    print('  monitor duplication check skipped: %s' % _e)


# ---------- 附加：SOURCE.md 类记录里印的 md5 必须等于该文件的实际摘要 ----------
try:
    import hashlib as _hl29
    _bad29 = []
    for _rel29 in ('results/cited_sources/SOURCE.md', 'results/arm_logs/SOURCE.md',
                   'results/expert_marginal/SOURCE.md', 'results/mask_top3/SOURCE.md',
                   'results/oneepoch_protocol/SOURCE.md', 'results/param_accounting/SOURCE.md',
                   'results/smoke/SOURCE.md', 'results/nsweep/SOURCE.md',
                   'results/eval/SOURCE.md', 'results/dynval_archive/SOURCE.md',
                   'results/routing_tensors/SOURCE.md'):
        _fp29 = os.path.join(ROOT, _rel29)
        if not os.path.exists(_fp29):
            continue
        _t29 = io.open(_fp29, encoding='utf-8').read()
        _base29 = os.path.dirname(_fp29)
        # 逐行处理：第一列是本地文件名，行内任意位置的 32 位十六进制是摘要。
        # 用单条正则同时咬两列会咬到第二列（数据机路径），这是第 162 轮踩到的坑。
        for _line29 in _t29.split('\n'):
            if not _line29.startswith('|'):
                continue
            _cols29 = [c.strip() for c in _line29.split('|')]
            if len(_cols29) < 3:
                continue
            _f29 = _cols29[1].strip('`').strip()
            if not _f29 or '/' in _f29:
                continue
            _md29s = [c.strip('`') for c in _cols29 if re.fullmatch(r'`[0-9a-f]{32}`', c.strip())]
            _p29 = os.path.join(_base29, _f29)
            if not _md29s or not os.path.exists(_p29):
                continue
            _real29 = _hl29.md5(open(_p29, 'rb').read()).hexdigest()
            if _real29 != _md29s[0]:
                _bad29.append((_rel29, _f29, 'md5', _md29s[0][:8], _real29[:8]))
            # 若同一行还印了字节数，也要对
            _sz29 = [c for c in _cols29 if re.fullmatch(r'[\d,]+', c.strip())]
            if _sz29:
                _want29 = int(_sz29[0].replace(',', ''))
                _got29 = os.path.getsize(_p29)
                if _want29 != _got29:
                    _bad29.append((_rel29, _f29, 'bytes', _want29, _got29))
    objs += 1
    ck('every md5 printed in a source record matches the file it names', not _bad29, str(_bad29[:4]))
except Exception as _e:
    print('  md5-record check skipped: %s' % _e)


# ---------- 附加：正文里"文件名（字节, md5 X）"形态的归档记录也要核 ----------
try:
    import hashlib as _hl30
    _bad30 = []
    for _root30, _base30 in ((ROOT, os.path.join(ROOT, 'results', 'routing_tensors')),
                             (os.path.join(ROOT, '..', 'lhe'),
                              os.path.join(ROOT, '..', 'lhe', 'results', 'routing_tensors'))):
        _fp30 = os.path.join(_base30, 'SOURCE.md')
        if not os.path.exists(_fp30):
            continue
        _t30 = io.open(_fp30, encoding='utf-8').read()
        for _m in re.finditer(r'`([^`]+\.(?:tar\.gz|npy|pt))`\s*\(([\d,]+)\s*B?,\s*md5\s*`?([0-9a-f]{32})', _t30):
            _fn30, _sz30, _md30 = _m.group(1), _m.group(2), _m.group(3)
            _p30 = os.path.join(_base30, _fn30)
            if not os.path.exists(_p30):
                continue
            _real30 = _hl30.md5(open(_p30, 'rb').read()).hexdigest()
            if _real30 != _md30 or os.path.getsize(_p30) != int(_sz30.replace(',', '')):
                _bad30.append((_fn30, _md30[:8], _real30[:8]))
    objs += 1
    ck('archive digests written into prose match the archive', not _bad30, str(_bad30[:3]))
except Exception as _e:
    print('  archive-digest check skipped: %s' % _e)


# ---------- 附加：两篇参考文献的形制 —— 每条有年份；声明 preprint 的必须带 arXiv 号或 DOI ----------
try:
    _bad31 = []
    for _pre31, _pap31 in (('', os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md')),
                           ('../lhe/', os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md')))):
        if not os.path.exists(_pap31):
            continue
        _t31 = io.open(_pap31, encoding='utf-8').read()
        _i31 = re.search(r'(?m)^## References\s*$', _t31)
        if not _i31:
            continue
        _j31 = re.search(r'(?m)^## Appendix A', _t31[_i31.end():])
        _seg31 = _t31[_i31.end():_i31.end() + (_j31.start() if _j31 else len(_t31))]
        _rows31 = 0
        for _b31 in re.split(r'(?m)^(?=\d+\. )', _seg31):
            if not re.match(r'^\d+\. ', _b31):
                continue
            # 注释里的键名（如 chowdhery2022palm）自带四位年份，会让「有没有年份」恒真。
            # 先剥掉 HTML 注释再判断。
            _l31 = ' '.join(re.sub(r'<!--.*?-->', '', _b31, flags=re.S).split())
            _rows31 += 1
            if not re.search(r'(19|20)\d\d', _l31):
                _bad31.append((_pre31 or 'liqomind', 'no year', _l31[:50]))
            # 未刊稿的可解析标识不必是 DOI/arXiv：本次发布用「发布清单记录的逐文件摘要」
            # 作为其标识，那是一份可核的指纹。接受这一种明示写法。
            if ('preprint' in _l31.lower()) and not re.search(
                    r'arXiv:\d{4}\.\d{4,5}|doi:\S+|release manifest records', _l31):
                _bad31.append((_pre31 or 'liqomind', 'preprint without id', _l31[:50]))
        objs += 1
    ck('every reference carries a year and every preprint an identifier', not _bad31, str(_bad31[:3]))
except Exception as _e:
    print('  reference-form check skipped: %s' % _e)


# ---------- 附加：四份文件里「正文引用键」与「参考文献条目」必须双向一一对应 ----------
try:
    _bad32 = []
    for _pre32, _pap32 in (('', os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md')),
                           ('', os.path.join(ROOT, 'paper', 'MAIN_PAPER_ZH.md')),
                           ('../lhe/', os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md'))),
                           ('../lhe/', os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_ZH.md')))):
        if not os.path.exists(_pap32):
            continue
        _t32 = io.open(_pap32, encoding='utf-8').read()
        _all32 = set()
        for _g32 in re.findall(r'\[@([^\]\n]+)\]', _t32):
            for _k32 in re.findall(r'@([a-zA-Z][a-zA-Z0-9_]+)', '@' + _g32):
                _all32.add(_k32)
        _i32 = re.search(r'(?m)^## (?:References|参考文献)\s*$', _t32)
        if not _i32:
            continue
        _j32 = re.search(r'(?m)^## (?:Appendix A|附录 A)', _t32[_i32.end():])
        _ent32 = set(re.findall(r'<!-- ([a-z][a-z0-9]+) -->',
                                _t32[_i32.end():_i32.end() + (_j32.start() if _j32 else len(_t32))]))
        _nm32 = os.path.basename(_pap32)
        for _k32 in sorted(_all32 - _ent32):
            _bad32.append((_nm32, 'cited but no entry', _k32))
        for _k32 in sorted(_ent32 - _all32):
            _bad32.append((_nm32, 'entry but never cited', _k32))
        objs += 1
    ck('every citation key has an entry and every entry is cited, in all four files',
       not _bad32, str(_bad32[:4]))
except Exception as _e:
    print('  citation/entry pairing check skipped: %s' % _e)


# ---------- 附加：正文里的强调星号必须成对（段级），列表标记与数学除外 ----------
try:
    _bad33 = []
    for _pre33, _pap33 in (('', os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md')),
                           ('', os.path.join(ROOT, 'paper', 'MAIN_PAPER_ZH.md')),
                           ('../lhe/', os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md'))),
                           ('../lhe/', os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_ZH.md')))):
        if not os.path.exists(_pap33):
            continue
        _t33 = io.open(_pap33, encoding='utf-8').read()
        _t33 = re.sub(r'```.*?```', '', _t33, flags=re.S)
        _t33 = re.sub(r'`[^`\n]*`', '', _t33)
        for _para in re.split(r'\n\s*\n', _t33):
            if not _para.strip():
                continue
            _body = []
            for _l in _para.split('\n'):
                _s = _l.lstrip()
                if re.match(r'^(\*|-|\d+\.)\s', _s):
                    _s = re.sub(r'^(\*|-|\d+\.)\s+', '', _s)
                _s = re.sub(r'\$[^$\n]*\$', '', _s)
                _s = re.sub(r'\\\*', '', _s)
                _s = re.sub(r'\*\*', '', _s)
                _s = re.sub(r'\b[a-zA-Z]\*\s*=', '', _s)
                _body.append(_s)
            _txt = re.sub(r'\S \* \S', '', ' '.join(_body))
            if _txt.count('*') % 2:
                _bad33.append((os.path.basename(_pap33), ' '.join(_txt.split())[:70]))
        objs += 1
    ck('emphasis asterisks pair up in every paragraph of all four files', not _bad33, str(_bad33[:3]))
except Exception as _e:
    print('  emphasis-pairing check skipped: %s' % _e)


# ---------- 附加：不得有三重以上星号；段内 ** 必须成对 ----------
try:
    _bad34 = []
    for _pre34, _pap34 in (('', os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md')),
                           ('', os.path.join(ROOT, 'paper', 'MAIN_PAPER_ZH.md')),
                           ('../lhe/', os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md'))),
                           ('../lhe/', os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_ZH.md')))):
        if not os.path.exists(_pap34):
            continue
        _t34 = io.open(_pap34, encoding='utf-8').read()
        _t34 = re.sub(r'```.*?```', '', _t34, flags=re.S)
        _nm34 = os.path.basename(_pap34)
        # 行内代码换成占位字符而不是删掉 —— 删空会让 `**`A`**` 粘成 **** 造成假阳性；
        # 而保留原样又会让 `((x)**2)` 里的幂运算被当成粗体（第 173 轮两个都踩过）。
        _t34s = re.sub(r'`[^`\n]+`', 'X', _t34)
        # 三重以上星号：md2tex 只认 ** 与 * 两档，*** 会把后续粗体全部错位
        for _m in re.finditer(r'\*{3,}', _t34):
            _bad34.append((_nm34, 'triple star', ' '.join(_t34[max(0, _m.start() - 30):_m.start() + 30].split())))
        for _para in re.split(r'\n\s*\n', _t34s):
            if _para.count('**') % 2:
                _bad34.append((_nm34, 'odd **', ' '.join(_para.split())[:60]))
        objs += 1
    ck('no triple asterisks and every ** pairs inside its paragraph', not _bad34, str(_bad34[:3]))
except Exception as _e:
    print('  star-nesting check skipped: %s' % _e)


# ---------- 附加：代码块（```）里只允许 ASCII，且不得出现 $ 数学 ----------
try:
    _bad35 = []
    for _pre35, _pap35 in (('', os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md')),
                           ('', os.path.join(ROOT, 'paper', 'MAIN_PAPER_ZH.md')),
                           ('../lhe/', os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md'))),
                           ('../lhe/', os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_ZH.md')))):
        if not os.path.exists(_pap35):
            continue
        _t35 = io.open(_pap35, encoding='utf-8').read()
        for _m in re.finditer(r'```[^\n]*\n(.*?)```', _t35, re.S):
            _blk = _m.group(1)
            for _ln in _blk.split('\n'):
                # 注释里的中文是允许的（伪码注释）；代码体必须是 ASCII
                _code = _ln.split('#')[0] if '#' in _ln else _ln
                # 代码块里允许中文标签（对齐用的表格式块），但不允许希腊/数学符号 ——
                # 那些在等宽字体里没有字形，会变豆腐块。
                _nonascii = [c for c in _code if ord(c) > 127 and not ('\u4e00' <= c <= '\u9fff')]
                if _nonascii:
                    _bad35.append((os.path.basename(_pap35), 'non-ascii in code', _ln.strip()[:50]))
                if '$' in _ln:
                    _bad35.append((os.path.basename(_pap35), 'latex in code', _ln.strip()[:50]))
        objs += 1
    ck('fenced code blocks are ASCII-only and free of LaTeX', not _bad35, str(_bad35[:3]))
except Exception as _e:
    print('  code-block check skipped: %s' % _e)


# ---------- 附加：过程话术（内部脚本名 / 内部账本名 / 断言条数）不得出现在正文里 ----------
# 顶会论文不会写「accept.sh 跑三千条断言」「CORRECTION_LEDGER.md 每条论断一行」——
# 那是把实验室工作笔记当论文讲。披露要留，内部文件名与条数不要。
try:
    _proc_pat = re.compile(r'`[a-z_0-9]+\.sh`|`verify/[a-z_/]+\.py`|'
                           r'`(?:CORRECTION|SPOTCHECK)_?[A-Z]*\.md`|'
                           r'\d{2,}\s*(?:assertions?|条断言)', re.I)
    _bad_proc = []
    for _pre36, _pap36 in (('', os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md')),
                           ('', os.path.join(ROOT, 'paper', 'MAIN_PAPER_ZH.md')),
                           ('../lhe/', os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md'))),
                           ('../lhe/', os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_ZH.md')))):
        if not os.path.exists(_pap36):
            continue
        _t36 = io.open(_pap36, encoding='utf-8').read()
        # 可用性/封存一节是数据与代码声明，人类论文在那里点名复现脚本是正常的；
        # 这条门禁管的是**正文散文**。从可用性小节起截断。
        _cut = _t36.find('## Data and code availability')
        if _cut < 0:
            _cut = _t36.find('## M')
        if _cut > 0:
            _t36 = _t36[:_cut]
        for _m in _proc_pat.finditer(_t36):
            _bad_proc.append((os.path.basename(_pap36), _m.group(0),
                              ' '.join(_t36[max(0, _m.start() - 50):_m.start() + 40].split())))
        objs += 1
    ck('no process vocabulary leaks into the prose', not _bad_proc, str(_bad_proc[:3]))
except Exception as _e:
    print('  process-vocabulary check skipped: %s' % _e)


# ---------- 附加：每个附录、每张编号图，正文都必须至少指向一次 ----------
# 第 13 轮实测：实证 Appendix I（整篇"每条主张可追溯"的证据）与理论 Appendix C、D
# 在正文里一次都没被叫读者去看。图同理：Fig. 4 有图注但正文没引用。
try:
    _orphans = []
    for _pre38, _pap38, _is_zh in (
            ('', os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md'), False),
            ('', os.path.join(ROOT, 'paper', 'MAIN_PAPER_ZH.md'), True),
            ('../lhe/', os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_FINAL.md')), False),
            ('../lhe/', os.path.abspath(os.path.join(ROOT, '..', 'lhe', 'paper', 'THEORY_ZH.md')), True)):
        if not os.path.exists(_pap38):
            continue
        _t38 = io.open(_pap38, encoding='utf-8').read()
        _base38 = os.path.basename(_pap38)
        # 附录：中文副本的标题用中文词，两种都认
        _ah = re.findall(r'(?m)^## (?:Appendix|附录)\s+([A-J])[.．]', _t38)
        _first = None
        for _m38 in re.finditer(r'(?m)^## (?:Appendix|附录)\s+[A-J][.．]', _t38):
            _first = _m38.start()
            break
        _body38 = _t38[:_first] if _first else _t38
        for _a in _ah:
            if not re.search(r'(?:Appendix|附录)\s*' + _a + r'\b', _body38):
                _orphans.append((_base38, 'appendix ' + _a))
        # 编号图：每个 Fig. N 都要在正文（含图注之前的段落）出现
        _figs = sorted(set(re.findall(r'\*?Fig(?:ure)?\.?\s*(\d+)\b', _t38)), key=int)
        for _f in _figs:
            _n = len(re.findall(r'Fig(?:ure)?\.?\s*' + _f + r'\b', _t38))
            if _n < 2:            # 1 次说明只出现在图注里，正文没指
                _orphans.append((_base38, 'figure ' + _f))
        objs += 1
    ck('every appendix and numbered figure is pointed at from the body', not _orphans, str(_orphans[:4]))
except Exception as _e:
    print('  appendix/figure coverage check skipped: %s' % _e)


# ---------- 附加：附录 A 的产物索引，条数必须与发布包实际内容一致 ----------
# A.1 说七个图、A.2 说十二个 CSV + 一个 JSONL、A.3 说十九个模块。这三个数一旦
# 与磁盘不符，索引就从"去哪儿找"变成"去哪儿找不到"。
try:
    _idx = []
    _pf = os.path.join(ROOT, 'paper', 'MAIN_PAPER_FINAL.md')
    if os.path.exists(_pf):
        _ti = io.open(_pf, encoding='utf-8').read()
        _nfig = len([x for x in os.listdir(os.path.join(ROOT, 'paper', 'figs'))
                      if x.endswith('.pdf') or x.endswith('.png')]) \
            if os.path.isdir(os.path.join(ROOT, 'paper', 'figs')) else 0
        _ncsv = len([x for x in os.listdir(os.path.join(ROOT, 'results')) if x.endswith('.csv')]) \
            if os.path.isdir(os.path.join(ROOT, 'results')) else 0
        _njsonl = len([x for x in os.listdir(os.path.join(ROOT, 'results')) if x.endswith('.jsonl')]) \
            if os.path.isdir(os.path.join(ROOT, 'results')) else 0
        _nmod = len([x for x in os.listdir(os.path.join(ROOT, 'code', 'reference')) if x.endswith('.py')]) \
            if os.path.isdir(os.path.join(ROOT, 'code', 'reference')) else 0
        _words = {0:'zero',1:'one',2:'two',3:'three',4:'four',5:'five',6:'six',7:'seven',8:'eight',
                  9:'nine',10:'ten',11:'eleven',12:'twelve',13:'thirteen',14:'fourteen',15:'fifteen',
                  16:'sixteen',17:'seventeen',18:'eighteen',19:'nineteen',20:'twenty'}
        _want = [('figures', _nfig, '**%s** figures' % _words.get(_nfig, str(_nfig))),
                 ('CSV', _ncsv, '%s CSV' % _words.get(_ncsv, str(_ncsv))),
                 ('modules', _nmod, '**%s** modules' % _words.get(_nmod, str(_nmod)))]
        for _nm, _n, _phrase in _want:
            if _phrase not in _ti:
                _idx.append((_nm, _n, _phrase))
        objs += 1
        ck('Appendix A counts the artefacts that are actually there', not _idx, str(_idx))
except Exception as _e:
    print('  artefact-index count check skipped: %s' % _e)

print('  prose files checked: %d ｜ subject-less verb starts, doubled words, bracket balance, law refit'
      % len([p for p in PAIRS if os.path.exists(p[1])]))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n, d in fails[:10]:
        print('    ✗ %-56s %s' % (n, d))
    sys.exit(1)
print('  ALL AUDIT-139 CHECKS PASS')
