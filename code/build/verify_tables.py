#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Structural audit of every markdown table in both papers:
   - header / separator / data rows must all have the same column count
   - no cell may be a bare comma (a defect the papers once had in nine places)
Exit 0 iff clean."""
import io, re, sys, os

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


def audit(path, label):
    s = io.open(path, encoding='utf-8').read().splitlines()
    i = 0; bad = 0; n = 0; bare = 0
    while i < len(s):
        if s[i].strip().startswith('|') and i + 1 < len(s) and re.match(r'^\s*\|[\s:|-]+\|', s[i+1]):
            hdr = [c for c in s[i].strip().strip('|').split('|')]
            sep = [c for c in s[i+1].strip().strip('|').split('|')]
            n += 1
            if len(hdr) != len(sep):
                print(f"  {label} L{i+1}: header {len(hdr)} cols vs separator {len(sep)}"); bad += 1
            j = i + 2
            while j < len(s) and s[j].strip().startswith('|'):
                cells = [c.strip() for c in s[j].strip().strip('|').split('|')]
                if len(cells) != len(hdr):
                    print(f"  {label} L{j+1}: {len(cells)} cols, header has {len(hdr)}"); bad += 1
                for c in cells:
                    if c == ',':
                        print(f"  {label} L{j+1}: bare-comma cell (use --- for 'no measurement')"); bare += 1
                j += 1
            i = j
        else:
            i += 1
    print(f"  {label}: {n} tables, {bad} column mismatches, {bare} bare-comma cells")
    return bad + bare

BASE = os.path.expanduser('~/dsh_out/gh_release')
tot = 0
tot += audit(_MAIN, 'main')
tot += audit(_THEORY, 'theory')
print("  all tables structurally sound" if tot == 0 else f"  {tot} ISSUE(S)")
sys.exit(1 if tot else 0)
