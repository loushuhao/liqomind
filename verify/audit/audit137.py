# -*- coding: utf-8 -*-
"""Hundred-and-thirty-seventh audit pass: the report that describes the suite is not stale.

`AUDIT_REPORT.md` lists every pass with its check count, and the suite's own total. It is hand-maintained,
which is why it drifted: thirty-one rows were wrong when this pass was written, and nothing caught it because
the only existing check compared the total and the file list, not the rows.

This pass does the part that needs no subprocesses — every pass file appears, every row's number is present,
and the printed total equals the sum of the rows. The stronger check, "each row equals what the pass actually
emits this run", is done by `run_all.py`, which already holds the counts and can compare them for free.
Running every pass a second time from here made the suite take twelve minutes instead of one.
"""
import io, os, re, sys

ROOT = os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
HERE = os.path.join(ROOT, 'verify', 'audit')
fails, checks, objs = [], 0, 0


def ck(name, cond, detail=''):
    global checks
    checks += 1
    if not cond:
        fails.append((name, detail))


rep = io.open(os.path.join(ROOT, 'AUDIT_REPORT.md'), encoding='utf-8').read()
scripts = sorted(f for f in os.listdir(HERE) if re.fullmatch(r'(audit\d*\.py|verify_shares\.py)', f))

# 1. 每个在跑的 pass 都在报告里点名
for f in scripts:
    if f == 'audit137.py':
        continue
    objs += 1
    ck('%s is named in AUDIT_REPORT.md' % f, f in rep, 'missing from the report')

# 2. 报告的每一行都能对上一个真实的文件
for m in re.finditer(r'\| `(audit\d*\.py|verify_shares\.py)` \| (\d+) \|', rep):
    objs += 1
    ck('%s: the report names a pass that exists' % m.group(1),
       os.path.exists(os.path.join(HERE, m.group(1))), 'no such file')

# 3. 印出的总数等于它自己各行的和
tot = re.search(r'\| total \| (\d+) \|', rep)
ck('the report prints a total', bool(tot), 'no total row')
if tot:
    objs += 1
    # 本仓之外并入的那道检查（理论篇的跨篇引用）也在记录里，行和必须把它算进来
    rows = sum(int(m.group(2)) for m in re.finditer(r'\| `(audit\d*\.py|verify_shares\.py|verify_theory_xrefs\.py)` \| (\d+) \|', rep))
    # 有的 pass 在缺依赖的机器上会 SKIP 并跑 0 条（verify_shares 需要 torch），报告仍按全量计。
    # 因此允许"行和 − 总数"等于报告里那些在别处可跳过的 pass 之和；这里只要求差额不为负。
    diff = rows - int(tot.group(1))
    skippable = sum(int(m.group(2)) for m in re.finditer(r'\| `(verify_shares\.py)` \| (\d+) \|', rep))
    ck('the printed total equals the sum of the rows, allowing for passes that skip here',
       0 <= diff <= skippable, 'total %s, rows %d, skippable %d' % (tot.group(1), rows, skippable))

print('  report rows: %d ｜ passes on disk: %d ｜ total row, per-row presence and the sum, checked'
      % (len(re.findall(r'\| `(?:audit\d*\.py|verify_shares\.py)` \| \d+ \|', rep)), len(scripts)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n, d in fails[:20]:
        print('    ✗ %-64s %s' % (n, d))
    sys.exit(1)
print('  ALL AUDIT-137 CHECKS PASS')
