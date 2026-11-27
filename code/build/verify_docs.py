#!/usr/bin/env python3
"""docs/ and data/README describe the same protocol as the paper. Check they agree.

Every decimal number in a doc must appear in one of the two papers, unless it is listed
in ACCEPT with a reason. This catches the class of error where a shipped document drifts
away from the text it explains.
"""
import glob, io, os, re, sys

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

# numbers that are deliberately doc-only, with the reason
ACCEPT = {
    '3.10': 'Python version string, not a measurement',
}

def main():
    text = ''.join(io.open(p, encoding='utf-8').read() for p in PAPERS)
    gaps = accepted = checked = 0
    for f in sorted(glob.glob('docs/*.md')) + ['data/README.md']:
        if not os.path.exists(f):
            continue
        t = io.open(f, encoding='utf-8').read()
        # §4.15 is a section reference, not a measurement: the \b makes '4.15' look like a
        # decimal, so drop anything immediately preceded by a section sign.
        _num = [m.group(0) for m in re.finditer(r'(?<!§)\b\d+\.\d{2,6}\b', t)]
        for n in sorted(set(_num)):
            checked += 1
            if n in text:
                continue
            if n in ACCEPT:
                accepted += 1
                continue
            i = t.find(n)
            print("  GAP  %-24s %-10s ...%s..." % (f, n, t[max(0, i-50):i+30].replace('\n', ' ')))
            gaps += 1
    # the paper discloses four protocols; the protocol doc must name all four
    proto = io.open('docs/PROTOCOL.md', encoding='utf-8').read()
    for tok in ('dyn0', 'dyn1', 'dyn2', 'dyn3'):
        if tok not in proto:
            print("  GAP  docs/PROTOCOL.md does not mention %s (the paper does)" % tok)
            gaps += 1
    print("  checked %d decimal numbers and 4 protocol names in docs; "
          "%d unexplained; %d accepted with a reason" % (checked, gaps, accepted))
    for n, why in ACCEPT.items():
        print("    accepted %-6s %s" % (n, why))
    return 0 if gaps == 0 else 1

if __name__ == '__main__':
    sys.exit(main())
