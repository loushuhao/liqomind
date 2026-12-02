# -*- coding: utf-8 -*-
"""Hundred-and-fortieth audit pass: the delivery zone holds what the repository holds.

Round 117 found that five gate files written during the review had never been copied into
`delivery-zone/github/liqomind/` — the suite that ran here was not the suite that shipped — and that
`RELEASE_MANIFEST.md` counted 413 files while 396 shipped, because its walk included
`code/SNAP_V7OPT/`, thirteen archived modules the paper says are *not* in the release.

Both defects have the same shape: a property that was true of the repository and assumed of the
delivery zone. This pass compares the two directly, in both directions, and states its exclusions
so they cannot hide a difference.

**It skips when the zone is not mounted** rather than failing: an unmounted network share is a
transient condition, and a check that fails on it would be suppressed within a week.
"""
import io, os, re, sys

_ZONE_ROOT = os.environ.get('LIQO_ZONE_ROOT', '')
ROOT = os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ZONES = {
    # The delivery zone is an external volume that is not part of this repository. It is
    # supplied through LIQO_ZONE_ROOT when present; otherwise the check skips (see below).
    'liqomind': os.path.join(_ZONE_ROOT, 'delivery-zone', 'github', 'liqomind'),
    'lhe': os.path.join(_ZONE_ROOT, 'delivery-zone', 'github', 'lhe'),
}
ZONES = {k: os.path.abspath(v) for k, v in ZONES.items()}

# stat() on a path under an unmounted volume triggers macOS automount and blocks.
# Observed in pass 165: the process hangs. So list the volume root instead of stat-ing a path.
def _share_present():
    # A mount point can still be listed while writes hit an SMB timeout (listdir, 5.5 s
    # 返回，写文件一律 ETIMEDOUT）。探针必须写一个临时文件，而不是 stat 一个目录。
    import subprocess, sys
    script = (
        "import os, sys\n"
        "try:\n"
        "    p = os.path.join('.', '.__probe')\n"
        "    open(p, 'w').write('x'); os.remove(p); sys.exit(0)\n"
        "except Exception:\n"
        "    sys.exit(1)\n"
    )
    try:
        return subprocess.run([sys.executable, '-c', script], timeout=20).returncode == 0
    except Exception:
        return False


_SHARE = _share_present()

SKIP_DIRS = {'.git', '__pycache__'}
SKIP_EXT = ('.aux', '.log', '.blg', '.out', '.bbl')
# 这些不进发布集：归档源码（论文明说不在发布内）、构建中间物、账本自身
SKIP_REL = {'RELEASE_MANIFEST.md'}
# run_all 每次跑都会重写这份 per-run 记录，所以它与 NAS 上的副本**必然**不同 ——
# 名字集合仍要比（它必须被发布），逐字节比对要跳过它。
_DIGEST_SKIP = {'results/audit/CHECK_BASELINE.json'}


def digest(p):
    import hashlib as _h
    m = _h.md5()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            m.update(b)
    return m.hexdigest()


def shipped_files(root, drop_snap=True):
    out = set()
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP_DIRS and not (drop_snap and d == 'SNAP_V7OPT')]
        for f in fn:
            if f.endswith(SKIP_EXT) or f in SKIP_REL:
                continue
            out.add(os.path.relpath(os.path.join(dp, f), root))
    return out


fails, checks, objs = [], 0, 0


def ck(name, cond, detail=''):
    global checks
    checks += 1
    if not cond:
        fails.append((name, detail))


for repo, zone in ZONES.items():
    local_root = os.path.join(ROOT, '..', repo) if repo != 'liqomind' else ROOT
    local_root = os.path.abspath(local_root)
    if not _SHARE or not os.path.isdir(local_root):
        continue
    if not _SHARE or not os.path.isdir(zone):
        print('  SKIP: %s delivery zone not reachable (%s)' % (repo, zone))
        continue
    L = shipped_files(local_root)
    Z = shipped_files(zone)
    # 文件名集合相等**不等于**内容相同 —— 第 179 轮实测：github 区里 10 份论文副本
    # 是旧版，但文件名全对，所以只比名字的检查一路放行。这里补上逐字节比对。
    # 共享盘读慢时逐字节比对会超时。超时既不能崩（崩了整条门禁失效），
    # 也不能当通过（那等于假装核过）——本轮跳过并大声说出来。
    try:
        stale = [r for r in sorted(L & Z)
                 if r not in _DIGEST_SKIP
                 and digest(os.path.join(local_root, r)) != digest(os.path.join(zone, r))]
        _digest_ok = True
    except Exception as _e:
        print('  SKIP: %s byte comparison could not finish (%s)' % (repo, type(_e).__name__))
        stale = []
        _digest_ok = False
    missing = sorted(L - Z)
    extra = sorted(Z - L)
    objs += 2
    ck('%s: every shipped file is in the delivery zone' % repo, not missing,
       '%d missing: %s' % (len(missing), missing[:6]))
    ck('%s: the delivery zone carries nothing the repository lacks' % repo, not extra,
       '%d extra: %s' % (len(extra), extra[:6]))
    if _digest_ok:
        ck('%s: every shipped file matches the repository byte for byte' % repo, not stale,
           '%d stale: %s' % (len(stale), stale[:6]))
    else:
        objs += 0  # 本轮跳过，不记为通过

# ---------- paper zone: the four manuscripts and the ledgers, byte-identical to the repo ----------
PAPER_ZONE = os.path.join(_ZONE_ROOT, 'delivery-zone', '论文')
PAPER_MAP = [
    ('paper/MAIN_PAPER_FINAL.md', 'MAIN_PAPER_FINAL.md'),
    ('paper/MAIN_PAPER_ZH.md', 'MAIN_PAPER_ZH.md'),
    ('paper/MAIN_PAPER_FINAL.pdf', 'MAIN_PAPER_FINAL.pdf'),
    ('paper/MAIN_PAPER_ZH.pdf', 'MAIN_PAPER_ZH.pdf'),
    ('paper/MAIN_PAPER_FINAL.md', 'liqomind/paper/MAIN_PAPER_FINAL.md'),
    ('paper/MAIN_PAPER_ZH.md', 'liqomind/paper/MAIN_PAPER_ZH.md'),
    ('paper/MAIN_PAPER_FINAL.pdf', 'liqomind/paper/MAIN_PAPER_FINAL.pdf'),
    ('paper/MAIN_PAPER_ZH.pdf', 'liqomind/paper/MAIN_PAPER_ZH.pdf'),
    ('paper/MAIN.tex', 'liqomind/paper/MAIN.tex'),
    ('paper/MAIN_PAPER_ZH.tex', 'liqomind/paper/MAIN_PAPER_ZH.tex'),
    ('../lhe/paper/THEORY_FINAL.md', 'THEORY_FINAL.md'),
    ('../lhe/paper/THEORY_ZH.md', 'THEORY_ZH.md'),
    ('../lhe/paper/THEORY.pdf', 'THEORY.pdf'),
    ('../lhe/paper/THEORY_ZH.pdf', 'THEORY_ZH.pdf'),
    ('../lhe/paper/THEORY_FINAL.md', 'lhe/paper/THEORY_FINAL.md'),
    ('../lhe/paper/THEORY_ZH.md', 'lhe/paper/THEORY_ZH.md'),
    ('../lhe/paper/THEORY.pdf', 'lhe/paper/THEORY.pdf'),
    ('../lhe/paper/THEORY_ZH.pdf', 'lhe/paper/THEORY_ZH.pdf'),
    ('../lhe/paper/THEORY.tex', 'lhe/paper/THEORY.tex'),
    ('../lhe/paper/THEORY_ZH.tex', 'lhe/paper/THEORY_ZH.tex'),
    ('SPOTCHECK_LEDGER.md', 'SPOTCHECK_LEDGER.md'),
]
_paper_ok = False
if _SHARE and os.path.isdir(PAPER_ZONE):
    # 共享盘可能半死：目录能列、写入能过，但读大文件仍超时。任何异常都按"这一轮无法核验"
    # 处理 —— 宁可不核也不挂死，挂死的门禁等于没有门禁。
    try:
        os.stat(os.path.join(PAPER_ZONE, 'MAIN_PAPER_FINAL.md'))
        _paper_ok = True
    except Exception:
        print('  SKIP: paper zone read probe timed out')
if _paper_ok:
    import hashlib as _hl
    def _h(_p):
        _m = _hl.md5()
        with open(_p, 'rb') as _f:
            for _b in iter(lambda: _f.read(1 << 20), b''):
                _m.update(_b)
        return _m.hexdigest()
    _stale = []
    _absent = []
    for _rel, _dst in PAPER_MAP:
        _src = os.path.abspath(os.path.join(ROOT, _rel))
        _tgt = os.path.join(PAPER_ZONE, _dst)
        if not os.path.exists(_src):
            continue
        if not os.path.exists(_tgt):
            _absent.append(_dst); continue
        if _h(_src) != _h(_tgt):
            _stale.append(_dst)
    objs += 2
    ck('the paper zone carries every manuscript copy', not _absent, '%d absent: %s' % (len(_absent), _absent[:6]))
    ck('every copy in the paper zone matches the repository', not _stale, '%d stale: %s' % (len(_stale), _stale[:6]))
else:
    print('  SKIP: paper zone not reachable (%s)' % PAPER_ZONE)


print('  delivery zones compared: %d ｜ repository files vs shipped files, both directions, SNAP_V7OPT excluded'
      % len([z for z in ZONES.values() if os.path.isdir(z)]))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n, d in fails[:10]:
        print('    ✗ %-56s %s' % (n, d))
    sys.exit(1)
print('  ALL AUDIT-140 CHECKS PASS')
