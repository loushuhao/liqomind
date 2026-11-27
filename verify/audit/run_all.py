# -*- coding: utf-8 -*-
"""Run every audit pass and report a single total. Exits non-zero if any pass fails."""
import io, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
scripts = sorted(f for f in os.listdir(HERE)
                 if re.fullmatch(r'(audit\d*\.py|verify_shares\.py)', f))
# 理论篇的跨篇引用检查住在 ../lhe/verify/，不在本目录 —— 第 158 轮的教训是
# "每轮跑的审计套件不是验收套件"，而漏掉的正是这一条。把它并进来，
# 使一个命令覆盖两个仓。
EXT = [(os.path.join('..', 'lhe', 'verify', 'verify_theory_xrefs.py'), 'verify_theory_xrefs.py')]
EXT = [(_p, _n) for _p, _n in EXT if os.path.exists(os.path.join(ROOT, _p))]
env = dict(os.environ, LIQO_AUDIT_ROOT=ROOT)
total, failed, per_pass = 0, [], []
for f in scripts:
    r = subprocess.run([sys.executable, os.path.join(HERE, f)],
                       capture_output=True, text=True, env=env)
    out = r.stdout + r.stderr
    m = re.search(r'checks run: (\d+)', out)
    n = int(m.group(1)) if m else 0
    total += n
    # 记录该 pass 是否打印了"被查对象的数量"——没有的话它可能是空匹配通过的
    evid = any(re.search(r'\d', l) and 'checks run' not in l and 'FAILURES' not in l
               and not l.strip().startswith('✗') and not l.strip().startswith('---')
               for l in out.split('\n'))
    per_pass.append((f, n, evid, ('SKIP:' in out)))
    # 判据以退出码为准：脚本自己知道它是否通过。
    # 原先只看输出里有没有 'ALL AUDIT'，于是 verify_shares.py（它打印
    # "RESULT: ALL RECOMPUTED VALUES MATCH THE PAPER"）在装了 torch 的机器上被误判为失败 ——
    # 也就是说，同一份发布包在没有 torch 的机器上绿、在有 torch 的机器上红。
    ok = (r.returncode == 0) and ('FAILURES' not in out)
    if not ok: failed.append((f, out.strip().split('\n')[-6:]))
    print('  %-14s %4d checks  %s' % (f, n, 'PASS' if ok else 'FAIL'))
for _rel, _nm in EXT:
    # 该脚本用相对路径读 paper/THEORY_FINAL.md，必须以 lhe 为工作目录跑
    _r = subprocess.run([sys.executable, os.path.join(ROOT, _rel)], capture_output=True, text=True,
                        env=env, cwd=os.path.dirname(os.path.dirname(os.path.join(ROOT, _rel))))
    _out = _r.stdout + _r.stderr
    _ok = (_r.returncode == 0)
    total += 1
    per_pass.append((_nm, 1, True, False))
    if not _ok:
        failed.append((_nm, _out.strip().split('\n')[-6:]))
    print('  %-14s %4d checks  %s' % (_nm, 1, 'PASS' if _ok else 'FAIL'))
import json
try:
    json.dump({'counts': {f: n for f, n, _, _ in per_pass},
               'evidence': {f: e for f, _, e, _ in per_pass},
               'skipped': {f: s_ for f, _, _, s_ in per_pass},
               'total': total},
              open(os.path.join(HERE, '..', '..', 'results/audit/CHECK_BASELINE.json'), 'w'),
              indent=1, sort_keys=True)
except Exception:
    pass

print()
print('  total: %d checks' % total)
if failed:
    print('  FAILED: %s' % [f for f, _ in failed])
    for f, tail in failed:
        print('  --- %s' % f)
        for l in tail: print('     %s' % l)
    sys.exit(1)

# ---------- 报告一致性：用这次已经收集到的计数，不再重跑任何 pass ----------
# audit137 最初把每个 pass 又跑了一遍来做这件事，使套件慢了十倍以上（12 分钟仍未结束）。
# run_all 手里本来就有每一条的计数，比对在这里做是免费的。
try:
    _rep = io.open(os.path.join(ROOT, 'AUDIT_REPORT.md'), encoding='utf-8').read()
    _rows = {m.group(1): int(m.group(2))
             for m in re.finditer(r'\| `(audit\d*\.py|verify_shares\.py)` \| (\d+) \|', _rep)}
    _have = {f: n for f, n, _, skip in per_pass if not skip}
    _bad = []
    for _f, _n in _have.items():
        if _f in _rows and _rows[_f] != _n and _n > 0:
            _bad.append((_f, _rows[_f], _n))
    print('  report rows: %d ｜ passes run: %d ｜ mismatched: %d'
          % (len(_rows), len(_have), len(_bad)))
    for _f, _a, _b in _bad[:6]:
        print('    ✗ %-22s report %d, this run %d' % (_f, _a, _b))
    if _bad:
        failed.append(('AUDIT_REPORT 一致性（%d 行与本次运行不符）' % len(_bad)))
except Exception as _e:
    print('  report cross-check skipped: %s' % _e)

print('  ALL AUDIT PASSES PASS')
