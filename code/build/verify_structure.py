#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Catch duplicated paragraphs and dangling internal references after edits.
Both have bitten this project: a moved block left section 10.4's closing paragraph twice,
and a renumbered subsection left 12 references pointing one number off."""
import io, re, sys

COMPANION = re.compile(r"(of\s+)?the\s+companion(\s+paper)?('s)?\s*$|companion(\s+paper)?('s)?\s*$")
ITS = re.compile(r"\bits\s*$")

def check(path, label):
    s = io.open(path, encoding='utf-8').read()
    bad = 0
    # half-open interval notation like [0.85, 0.95) or [1/sqrt(R), inf) is not an
    # unbalanced parenthesis; strip those before counting
    _s_nomath = s   # count on raw text; half-open intervals balance on their own
    paras = [p.strip() for p in s.split('\n\n') if len(p.strip()) > 150]
    seen = {}
    for p in paras:
        seen[p] = seen.get(p, 0) + 1
    dups = [p for p, n in seen.items() if n > 1]
    print("  %s: %d long paragraphs, %d duplicated" % (label, len(paras), len(dups)))
    for d in dups[:3]:
        print("     x2: %s..." % d[:90].replace("\n", " "))
    bad += len(dups)

    imbal = [p for p in _s_nomath.split('\n\n') if len(p.strip()) > 80 and p.count('(') != p.count(')')]
    print("     paragraphs with unbalanced (): %d" % len(imbal))
    for p in imbal[:2]:
        print("     imbalanced: %s..." % p.strip().replace('\n', ' ')[:90])
    bad += len(imbal)

    heads = set(re.findall(r'^#{2,4}\s+([0-9]+(?:\.[0-9]+)*)\s', s, re.M))
    refs = set()
    for m in re.finditer(r'\u00a7([0-9]+(?:\.[0-9]+)+)', s):
        window = s[max(0, m.start() - 90):m.end() + 80]
        if 'companion' in window.lower() or ITS.search(s[max(0, m.start() - 20):m.start()]):
            continue          # points into the companion document, not this one
        refs.add(m.group(1))
    dang = sorted(r for r in refs if r not in heads)
    # appendix letters: same rule, skip companion-paper references
    arefs = set()
    for m in re.finditer(r'Appendix ([A-Z])(?:\.\d)?', s):
        w = s[max(0, m.start() - 100):m.end() + 40]
        if 'companion' in w.lower():
            continue
        arefs.add(m.group(1))
    adef = set(re.findall(r'^## Appendix ([A-Z])\.', s, re.M))
    adang = sorted(arefs - adef)
    print("     refs %d, headings %d, dangling %d" % (len(refs), len(heads), len(dang)))
    for d in dang[:5]:
        print("     dangling: \u00a7%s" % d)
    if adang:
        print("     dangling appendix: %s" % adang)
    # numbered mathematical statements: every reference must have a definition
    thm_pat = r'\b(Theorem|Proposition|Lemma|Corollary|Definition)\s+(\d+\.\d+)'
    thm_defs = set()
    for line in s.split('\n'):
        m = re.match(r'\*\*(Theorem|Proposition|Lemma|Corollary|Definition)\s+(\d+\.\d+)', line.strip())
        if m:
            thm_defs.add((m.group(1), m.group(2)))
    thm_refs = set()
    for m in re.finditer(thm_pat, s):
        w = s[max(0, m.start() - 110):m.end() + 60]
        if 'companion' in w.lower():
            continue          # names a statement in the other paper
        thm_refs.add((m.group(1), m.group(2)))
    thm_dang = sorted(k for k in thm_refs if k not in thm_defs)
    if thm_defs or thm_dang:
        print("     theorem rows %d, refs %d, dangling %d" % (len(thm_defs), len(thm_refs), len(thm_dang)))
    for k in thm_dang[:5]:
        print("     dangling: %s %s" % k)
    # every defined figure must also be cited somewhere other than its own caption
    figdef = re.findall(r'!\[Fig\.\s*([0-9A-Z]+(?:\.[0-9]+)?)\.', s)
    figref = re.findall(r'Fig(?:ure)?\.\s*([0-9A-Z]+(?:\.[0-9]+)?)', s)
    ncite = sum(1 for f in figdef if figref.count(f) < 2)
    print("     figures defined %d, never cited in prose %d" % (len(figdef), ncite))
    if ncite:
        for f in figdef:
            if figref.count(f) < 2:
                print("     uncited figure: Fig. %s" % f)
    bad += len(dang) + len(adang) + len(thm_dang) + ncite
    return bad

tot = 0
print("=" * 60)
tot += check('paper/MAIN_PAPER_FINAL.md', 'main')
tot += check('../lhe/paper/THEORY_FINAL.md', 'theory')
print("=" * 60)
print("  %d problem(s)" % tot)
sys.exit(0 if tot == 0 else 1)
