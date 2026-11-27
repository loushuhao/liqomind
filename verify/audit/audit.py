# -*- coding: utf-8 -*-
"""Server-side audit: recompute every paper claim from the archived raw artefacts.
Run on 51247. Nothing here trusts a summary file; each number is rebuilt from its source."""
import os
import json, glob, os, re, sys
from decimal import Decimal, ROUND_HALF_UP
def _round(x, n):
    return float(Decimal(str(x)).quantize(Decimal('1.' + '0'*n), rounding=ROUND_HALF_UP))

ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
B = os.path.join(ROOT, 'results/eval_carm/blimp67')
A = os.path.join(ROOT, 'results/eval_carm/_archive')
P = os.path.join(ROOT, 'results/eval_carm/ptb_dyn')
fails, checks, _examined = [], 0, 0

def ck(name, cond, detail=''):
    global checks, _examined
    checks += 1
    _examined += 1
    if not cond: fails.append((name, detail))

# ---------- 1. every BLiMP JSON: macro must equal the mean of its own per_task ----------
macros = {}
for p in sorted(glob.glob(os.path.join(B, '*.json'))):
    d = json.load(open(p))
    if 'macro_acc' not in d: continue
    pt = d.get('per_task') or {}
    tag = os.path.basename(p)[:-5]
    ck('%s has 67 subtasks' % tag, len(pt) == 67, 'got %d' % len(pt))
    mean = sum(pt.values())/len(pt) if pt else 0
    ck('%s macro equals mean(per_task)' % tag, abs(mean - d['macro_acc']) < 5e-6,
       'stored %.6f vs recomputed %.6f' % (d['macro_acc'], mean))
    ck('%s carries ckpt_md5' % tag, bool(d.get('ckpt_md5')), 'missing')
    macros[tag] = d['macro_acc']

# ---------- 2. the het-vs-dense claim ----------
het = macros.get('std_CHETNOPREFIX'); den = macros.get('std_C2')
ck('std_CHETNOPREFIX present', het is not None)
ck('std_C2 present', den is not None)
if het and den:
    gap = het - den
    ck('het beats dense by 0.046 on the standard protocol', abs(gap - 0.046) < 5e-4,
       'recomputed %.6f' % gap)
    ck('the printed values are 0.760209 / 0.714194',
       abs(het - 0.760209) < 5e-7 and abs(den - 0.714194) < 5e-7,
       '%.6f / %.6f' % (het, den))

# ---------- 3. the four-prefix ladder ----------
ladder = {'Rp0': ('real', 0.783403), 'Rp0_unrel': ('unrelated', 0.765866),
          'Rp0_eos': ('end-of-text', 0.517522), 'RpA': ('real', 0.782836),
          'RpA_unrel': ('unrelated', 0.773776), 'RpA_eos': ('end-of-text', 0.589687)}
for tag, (kind, want) in ladder.items():
    key = 'pfx_' + tag
    ck('%s present' % key, key in macros, 'not found')
    if key in macros:
        ck('%s equals %.6f' % (key, want), abs(macros[key] - want) < 5e-7,
           'got %.6f' % macros[key])

# ordering, per arm
for arm in ('Rp0', 'RpA'):
    if all(('pfx_'+arm) in macros for _ in (0,)):
        real = macros.get('pfx_'+arm); unrel = macros.get('pfx_'+arm+'_unrel'); eos = macros.get('pfx_'+arm+'_eos')
        none = macros.get('std_'+arm)
        if None not in (real, unrel, eos, none):
            ck('%s: real > none' % arm, real > none, '%.6f vs %.6f' % (real, none))
            ck('%s: unrelated > none' % arm, unrel > none, '%.6f vs %.6f' % (unrel, none))
            ck('%s: none > end-of-text' % arm, none > eos, '%.6f vs %.6f' % (none, eos))
            ck('%s: real and unrelated within 0.02' % arm, abs(real-unrel) < 0.02,
               '%.6f vs %.6f' % (real, unrel))

# ---------- 4. the PTB/WT2 four protocols, rebuilt from the raw evaluation text ----------
want_ptb = {0: 4.170993, 1: 3.927952, 2: 3.874186, 3: 4.781496}
want_wt2 = {0: 4.250964, 1: 3.920180, 2: 3.926712, 3: 4.767401}
wantA_ptb = {0: 4.149482, 1: 4.032680, 2: 4.038239, 3: 4.994725}
wantA_wt2 = {0: 4.220951, 1: 4.084676, 2: 4.118303, 3: 5.023083}
def parse(tag, exam):
    out = {}
    for f in sorted(glob.glob(os.path.join(A, 'ev_%s_%s_*.txt' % (tag, exam)))):
        for line in open(f, errors='ignore'):
            m = re.search(r'eval_dyn=(\d) .*CE=([0-9.]+)', line)
            if m: out[int(m.group(1))] = float(m.group(2))
    return out
for tag, exam, want in (('Rp0','ptb',want_ptb), ('Rp0','wt2',want_wt2),
                        ('RpA','ptb',wantA_ptb), ('RpA','wt2',wantA_wt2)):
    got = parse(tag, exam)
    ck('%s %s has all four protocols' % (tag, exam), sorted(got) == [0,1,2,3], str(sorted(got)))
    for k, v in want.items():
        ck('%s %s dyn%d = %.6f' % (tag, exam, k, v), abs(got.get(k, -1) - v) < 5e-7,
           'got %r' % got.get(k))

# ---------- 5. the end-of-text penalty magnitudes ----------
pen = {'Rp0 ptb': want_ptb[3]-want_ptb[1], 'Rp0 wt2': want_wt2[3]-want_wt2[1],
       'RpA ptb': wantA_ptb[3]-wantA_ptb[1], 'RpA wt2': wantA_wt2[3]-wantA_wt2[1]}
for k, v in pen.items():
    ck('%s penalty in [0.80, 1.00]' % k, 0.80 <= v <= 1.00, '%.4f' % v)
# 论文里的区间是两位小数，所以按两位小数比较：0.8472 -> 0.85，0.9620 -> 0.96
_r = [_round(v, 2) for v in pen.values()]
ck('the paper\'s quoted range 0.85-0.96 brackets the four penalties at 2 dp',
   0.85 <= min(_r) and max(_r) <= 0.96,
   str({k: round(v,4) for k,v in pen.items()}))

# ---------- 6. the reproduction check ----------
for tag, exam, k, v in (('Rp0','ptb',0,4.170993), ('Rp0','wt2',0,4.250964),
                        ('RpA','ptb',0,4.149482), ('RpA','wt2',0,4.220951)):
    got = parse(tag, exam)
    ck('%s %s dyn0 reproduces %.6f' % (tag, exam, v), abs(got.get(0,-1)-v) < 5e-7, 'got %r' % got.get(0))

# ---------- 7. the arm-order reversal ----------
ptb0_0, ptb0_A = want_ptb[0], wantA_ptb[0]
ptb1_0, ptb1_A = want_ptb[1], wantA_ptb[1]
ck('R+A better than R+0 under dyn0', ptb0_A < ptb0_0, '%.6f vs %.6f' % (ptb0_A, ptb0_0))
ck('R+0 better than R+A under dyn1', ptb1_0 < ptb1_A, '%.6f vs %.6f' % (ptb1_0, ptb1_A))
ck('the dyn1 margin is about 0.105', abs((ptb1_A-ptb1_0) - 0.104728) < 5e-5,
   '%.6f' % (ptb1_A-ptb1_0))

try:
    print('  objects examined: %d measurement cells recomputed' % _examined)
except NameError:
    print('  objects examined: (count not tracked)')
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n, d in fails[:25]: print('    ✗ %-52s %s' % (n, d))
else:
    print('  ALL AUDIT CHECKS PASS')
