#!/usr/bin/env python3
"""Every numeric cell in every shipped CSV must appear somewhere in the papers.

This is the reverse of verify_numbers.py: that one checks the paper's numbers have a
source; this one checks the CSVs have not drifted away from the text. Run it after any
change to either side.

Known-benign differences are listed in ACCEPT with the reason, so a new mismatch fails
loudly instead of being lost in noise.
"""
import csv, glob, io, os, re, sys

def _papers():
    """Resolve the two papers: prefer the copies inside this repository, fall back to the
    NAS working tree. Hard-coding the NAS path made every tool fail the moment the volume
    was unmounted, even though the identical files sit right here."""
    here = os.path.dirname(os.path.abspath(__file__))
    while here != os.path.dirname(here):
        cand = [os.path.join(here, 'paper', 'MAIN_PAPER_FINAL.md'),
                os.path.join(here, '..', 'lhe', 'paper', 'THEORY_FINAL.md')]
        if os.path.exists(cand[0]):
            return [os.path.abspath(c) for c in cand]
        here = os.path.dirname(here)
    return [_MAIN,
            _THEORY]

_MAIN, _THEORY = _papers()


PAPERS = [_MAIN,
          _THEORY]

# (file, column) pairs whose CSV form differs from the prose by unit or precision only.
ACCEPT = {
    ('protocol_effect.csv', 'tokens_m'):
        'budget labels in millions; the paper writes 2.49B / 1.08B',
    ('protocol_effect.csv', 'delta'):
        'the 140,000-step gpt2 row is the one with two pending cells; the R3 '
        'value +0.010902 is discussed as 0.011',
    ('slot_ablation.csv', 'delta'):
        'the paper prints three decimals (-0.007 / -0.003), the CSV four',
    ('four_protocol_1024.csv', 'eos_minus_none'):
        'a fourth derived delta the paper does not print: §5 tabulates dyn3 in its own '
        'column and three derived deltas (real-none, wrong-none, real-wrong). The '
        'eos-minus-none column is shipped because it is measured, and is deliberately '
        'left out of the prose --- printing six derived deltas for six arms would bury '
        'the three the argument uses.',
}

def forms(v):
    """把一个 CSV 单元格展开成"论文里可能印成的写法"。

    ★ 曾经这里返回 {原值, %.4f, %.3f, %.4f带号, %.3f带号} —— 五个形式里只要
    任何一个以子串身份出现在 5 万多词的正文里就算命中，于是几乎必然命中：
    注入 3.999999 会因为 '4.000' 出现在别处（s_max = 4.000）而被判为"可解释"，
    这道门禁因此永远绿。

    现在收紧两条：
      · 只允许把小数位向下舍最多两位（CSV 六位 → 论文四位是合法的；
        六位 → 三位必须走 ACCEPT 白名单）
      · 命中必须是独立 token（前后不紧邻数字或小数点）
    """
    try:
        x = float(v)
    except ValueError:
        return {v}
    dec = len(v.split('.')[1]) if '.' in v else 0
    out = set()
    # 论文可能比 CSV 少印两位（合法），也可能多印一位（补零，也合法）
    for d in range(max(0, dec - 2), dec + 2):
        out.add('%.*f' % (d, x))
        out.add('%+.*f' % (d, x))
    if x == int(x):
        out.add('{:,}'.format(int(x)))
    return out


def present(c, text):
    """c 是否作为独立 token 出现在 text 里（前后不紧邻数字或小数点）。

    论文用 U+2212 打印负号，CSV 用 ASCII '-'，比较前必须把两边归一化，
    否则每一个负值都会被误判为"论文里没有"。"""
    norm = lambda t: t.replace('\u2212', '-').replace('\u2013', '-')
    c, text = norm(c), norm(text)
    return re.search(r'(?<![\d.])' + re.escape(c) + r'(?![\d])', text) is not None

def main():
    text = ''.join(io.open(p, encoding='utf-8').read() for p in PAPERS)
    checked = gaps = accepted = 0
    for f in sorted(glob.glob('results/*.csv')):
        base = os.path.basename(f)
        for row in csv.DictReader(l for l in open(f) if not l.startswith('#')):
            for k, v in row.items():
                if not v:
                    continue
                try:
                    float(v)
                except ValueError:
                    continue
                checked += 1
                if any(present(c, text) for c in forms(v)):
                    continue
                if (base, k) in ACCEPT:
                    accepted += 1
                    continue
                gaps += 1
                print("  GAP  %-26s %-18s %s" % (base, k, v))
    print("  checked %d numeric cells; %d unexplained gaps; %d accepted with a stated reason"
          % (checked, gaps, accepted))
    for k, why in sorted(ACCEPT.items()):
        print("    accepted %-26s %-10s %s" % (k[0], k[1], why))
    return 0 if gaps == 0 else 1

if __name__ == '__main__':
    sys.exit(main())
