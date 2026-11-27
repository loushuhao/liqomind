#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Each printed number must be either verbatim in shipped data, or arithmetic over
numbers that are. Anything else is unaccounted and fails the build.

Three classes:
  SHIPPED   the value appears in a file under results/ **with a boundary on both sides**

            The boundary matters. A substring test counts "8.48" as shipped when the only
            occurrence is inside "5.8848", and 117 of the 534 values this check once called
            shipped were matches of exactly that kind. A number is traced when it is a value,
            not when its digits occur inside another value.
  DERIVED   it equals a +/- b (or a/b) over two other printed numbers, to 1e-9
  UNACCOUNTED  neither -- these are printed and cannot be traced, so they fail
"""
import io, os, re, sys, glob

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NUM = re.compile(r'(?<![\d.])\d+\.\d{3,}(?![\d])')
TOL = 1e-9


def shipped_blob():
    out = []
    for pat in ('liqomind/results/**/*', 'lhe/results/**/*', 'liqomind/data/*'):
        for p in glob.glob(os.path.join(ROOT, pat), recursive=True):
            if os.path.isfile(p) and os.path.getsize(p) < 80_000_000:
                try:
                    out.append(open(p, encoding='utf-8', errors='ignore').read())
                except Exception:
                    pass
    return '\n'.join(out)


def audit(path, label, data):
    s = io.open(path, encoding='utf-8').read()
    vals = sorted(set(NUM.findall(s)))
    # 一次性把 data 里所有"带边界的数"抽成集合，再查表；逐值跑正则会慢到不可用
    DATA_NUMS = set(re.findall(r'(?<![\d.])\d+\.\d+(?![\d])', data)) | \
                set(re.findall(r'(?<![\d.,])\d{1,3}(?:,\d{3})+(?![\d])', data))
    shipped = [v for v in vals if v in DATA_NUMS]
    rest = [v for v in vals if v not in DATA_NUMS]
    fl = {}
    for v in vals:
        try:
            fl[v] = float(v.replace(',', ''))
        except ValueError:
            pass
    derived, unacc = [], []
    for v in rest:
        if v not in fl:
            unacc.append(v)
            continue
        f = fl[v]
        ok = False
        for a in fl.values():
            for b in fl.values():
                if abs(a - b - f) <= TOL or abs(a + b - f) <= TOL:
                    ok = True
                    break
            if ok:
                break
        (derived if ok else unacc).append(v)
    print("  %-8s %4d values  shipped %4d  derived %4d  UNACCOUNTED %3d"
          % (label, len(vals), len(shipped), len(derived), len(unacc)))
    if unacc:
        print("      unaccounted:", ', '.join(unacc[:15]))
    return len(unacc)


def main():
    data = shipped_blob()
    bad = 0
    _p = os.path.join(ROOT, 'liqomind/paper/MAIN_PAPER_FINAL.md')
    if os.path.exists(_p):
        bad += audit(_p, 'liqomind', data)
    _q = os.path.join(ROOT, 'ler/paper/THEORY_FINAL.md')
    if not os.path.exists(_q):
        _q = os.path.join(ROOT, 'lhe/paper/THEORY_FINAL.md')
    if os.path.exists(_q):
        bad += audit(_q, 'lhe', data)
    print("  %s" % ("every printed number is traceable" if bad == 0
                    else "%d numbers have no provenance" % bad))
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
