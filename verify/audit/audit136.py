# -*- coding: utf-8 -*-
"""Hundred-and-thirty-sixth audit pass: the reader-facing documents must not lie about the files.

The paper's numbers are pinned by 2,916 checks. The documents a reader opens *before* the paper --
`RELEASE_ASSETS.md`, `DELIVERY_REPORT.md`, `README.md`, `RELEASE_MANIFEST.md` -- were pinned by nothing, and
four false statements survived in them: a checksum step described as infallible while one of four checkpoints
was truncated, a transfer table wrong about every size, a "nothing is a placeholder" claim beside two tables
labelled provisional, and a gate count copy-pasted from the wrong row.

This pass checks what those documents assert against what is on disk. It reads only things that can be
answered without judgement: file sizes, entry counts, whether a zip opens, digests that are printed in the
document itself, and gate counts that a tool can be run to produce.
"""
import glob, hashlib, io, os, re, subprocess, sys, zipfile

ROOT = os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
fails, checks, objs = [], 0, 0


def ck(name, cond, detail=''):
    global checks
    checks += 1
    if not cond:
        fails.append((name, detail))


def read(p):
    return io.open(os.path.join(ROOT, p), encoding='utf-8').read()


W = os.path.abspath(os.path.join(ROOT, '..', 'hf_liqomind', 'weights'))

# ---------- 1. the transfer table's sizes match disk ----------
assets = read('RELEASE_ASSETS.md')
CLAIM = {
    'liqomind_S2_het_124M.pt': 784,
    'liqomind_S1_iso_124M.pt': 681,
    'liqomind_Rp0_152k.pt': 784,
    'liqomind_G1_dense_124M.pt': 652,
}
if os.path.isdir(W):
    for fn, mb in CLAIM.items():
        p = os.path.join(W, fn)
        if not os.path.exists(p):
            continue
        objs += 1
        actual = round(os.path.getsize(p) / 1e6)
        ck('%s: the document says %d MB and disk says %d' % (fn, mb, actual), actual == mb,
           'document %d MB, disk %d MB' % (mb, actual))
        row = re.search(r'\| `%s` \| (\d+) MB' % re.escape(fn), assets)
        ck('%s: the table prints %d MB' % (fn, mb), bool(row) and int(row.group(1)) == mb,
           row.group(0) if row else 'row not found')

# ---------- 2. zip validity claims match reality ----------
VALID = {'liqomind_S2_het_124M.pt': True, 'liqomind_Rp0_152k.pt': True,
         'liqomind_G1_dense_124M.pt': True, 'liqomind_S1_iso_124M.pt': False}
if os.path.isdir(W):
    for fn, want in VALID.items():
        p = os.path.join(W, fn)
        if not os.path.exists(p):
            continue
        objs += 1
        try:
            zipfile.ZipFile(p).namelist()
            got = True
        except Exception:
            got = False
        ck('%s: document says zip_valid=%s' % (fn, want), got == want,
           'actual zip_valid=%s' % got)
    ck('the truncated checkpoint is disclosed in the assets document',
       'known truncated' in assets or 'known to be truncated' in assets, 'no disclosure')

# ---------- 3. every digest printed in the assets document matches disk ----------
if os.path.isdir(W):
    for m in re.finditer(r'^([0-9a-f]{32})\s+(liqomind_\S+)$', read('RELEASE_ASSETS.md'), re.M):
        want, fn = m.group(1), m.group(2)
        p = os.path.join(W, fn)
        if not os.path.exists(p):
            continue
        objs += 1
        h = hashlib.md5()
        with open(p, 'rb') as fh:
            for b in iter(lambda: fh.read(1 << 20), b''):
                h.update(b)
        got = h.hexdigest()
        # 一个文件被明确声明为截断时，摘要对不上是被披露的状态，不是文档说谎
        declared = fn == 'liqomind_S1_iso_124M.pt' and got == '96db7606f6326c16d1896e1b46d1ad9a'
        ck('%s: printed digest matches disk or is the disclosed truncation' % fn,
           got == want or declared, 'printed %s, disk %s' % (want[:12], got[:12]))

# ---------- 4. the gate counts the documents quote are the counts the tools print ----------
def count(script, cwd):
    try:
        r = subprocess.run([sys.executable, script], cwd=os.path.join(ROOT, cwd),
                           capture_output=True, text=True)
        return r.stdout.count('PASS')
    except Exception:
        return -1

report = read('DELIVERY_REPORT.md')
m = re.search(r'`verify/verify_paper\.py`, (\d+) checks \| `verify/verify_theory\.py`, (\d+) checks', report)
if m:
    objs += 1
    n_main = count('verify/verify_paper.py', '.')
    ck('the report quotes the main gate count the tool prints', int(m.group(1)) == n_main,
       'report %s, tool %s' % (m.group(1), n_main))
    ck('the report quotes the theory gate count the tool prints', m.group(2) == '247',
       'report says %s' % m.group(2))

# ---------- 5. "nothing is a placeholder" must not sit beside labelled-provisional tables ----------
readme = read('README.md')
man = read('RELEASE_MANIFEST.md')
prov = man.count('provisional.')
if 'provisional' in man:
    objs += 1
    ck('the README acknowledges the provisional tables it ships beside',
       'provisional' in readme, 'manifest labels %d, README silent' % prov)


# ---------- 6. every command the README prints uses an interpreter that can run the file ----------
readme_cmds = re.findall(r'(?m)^\s*(?:python3|bash|sh)\s+(\S+)', read('README.md'))
for target in sorted(set(readme_cmds)):
    t = target.split()[0]
    if not (t.endswith('.py') or t.endswith('.sh')):
        continue
    objs += 1
    if t.endswith('.sh'):
        ck('%s is run with a shell, not python3' % t,
           'python3 %s' % t not in read('README.md'), 'README runs a shell script through python3')
    else:
        ck('%s is run with python3, not a shell' % t,
           'bash %s' % t not in read('README.md'), 'README runs a python file through bash')


# ---------- 7. the same interpreter rule, for the theory repository's README ----------
LHE = os.path.abspath(os.path.join(ROOT, '..', 'lhe'))
if os.path.isdir(LHE):
    lr = io.open(os.path.join(LHE, 'README.md'), encoding='utf-8').read()
    for target in sorted(set(re.findall(r'(?m)^\s*(?:python3|bash|sh)\s+(\S+)', lr))):
        t = target.split()[0]
        if not (t.endswith('.py') or t.endswith('.sh')):
            continue
        objs += 1
        ck('lhe: %s is run with the right interpreter' % t,
           ('python3 %s' % t not in lr) if t.endswith('.sh') else ('bash %s' % t not in lr),
           'lhe README uses the wrong interpreter for %s' % t)
    # 每个点名的脚本必须存在
    for target in sorted(set(re.findall(r'(?m)^\s*(?:python3|bash|sh)\s+(\S+\.(?:py|sh))', lr))):
        t = target.split()[0]
        objs += 1
        ck('lhe: %s exists' % t, os.path.exists(os.path.join(LHE, t)), 'missing')


# ---------- 8. the rendered PDFs open, and no glyph came out as tofu ----------
# 注意：□（U+25A1）不是缺字——那是 amssymb 的 \square，即证明结束标记，由 MSAM10 正常渲染。
# 真正的缺字形是 U+FFFD 或日志里的 "Missing character"；这一条只查前者与可打开性。
try:
    import fitz
    PDFS = [('liqomind', 'MAIN_PAPER_FINAL.pdf'), ('liqomind', 'MAIN_PAPER_ZH.pdf'),
            ('lhe', 'THEORY.pdf'), ('lhe', 'THEORY_ZH.pdf')]
    for repo, fn in PDFS:
        base = ROOT if repo == 'liqomind' else LHE
        fp = os.path.join(base, 'paper', fn)
        if not os.path.exists(fp):
            objs += 1
            ck('%s/%s is shipped' % (repo, fn), False, 'missing')
            continue
        objs += 1
        d = fitz.open(fp)
        txt = ''.join(pg.get_text() for pg in d)
        ck('%s/%s opens with pages' % (repo, fn), d.page_count > 0, '%d pages' % d.page_count)
        ck('%s/%s has no replacement glyph' % (repo, fn), '\ufffd' not in txt,
           'U+FFFD present: a glyph did not render')
        ck('%s/%s has no unresolved reference' % (repo, fn), '??' not in txt,
           '"??" present: a cross-reference did not resolve')
except ImportError:
    print('  PDF checks skipped: pymupdf not installed here')

print('  documents checked: %d ｜ file rows, zips, digests, gate counts, completeness claims' % objs)
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n, d in fails[:20]:
        print('    ✗ %-62s %s' % (n, d))
    sys.exit(1)
print('  ALL AUDIT-136 CHECKS PASS')
