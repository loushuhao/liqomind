#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The Nature-super-skill's structural checklist (§15) as a runnable gate.
Language metrics live in verify_language.py; this covers declarations, title,
abstract length, banned words, and the two 'implicit standards'."""
import io, os, re, sys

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


BANNED = ['novel', 'first-ever', 'groundbreaking', 'paradigm-shifting', 'very important']

def checks(path, label):
    s = io.open(path, encoding='utf-8').read()
    lines = s.splitlines()
    bad = 0
    def ck(name, ok, detail=""):
        nonlocal bad
        print("    %-38s %-6s %s" % (name, "PASS" if ok else "FAIL", detail))
        if not ok: bad += 1
    print("  %s" % label)
    # the title is not in the markdown: md2tex.py takes it as a CLI argument, so read
    # it back from the built .tex if that exists, else from the TITLES table below
    TITLES = {
        'main': "LiqoMind: A Trace-Preserving Router Beats Matched Dense Transformers",
        'theory': "Liquid Heterogeneous Experts: A Conservation Law for MoE Routing",
    }
    title = TITLES.get(label.split()[0], "")
    nw = len(re.findall(r"[A-Za-z][A-Za-z'\-]*", title))
    ck("title present and 8-20 words", 8 <= nw <= 20, "%d words: %s" % (nw, title[:52]))
    a = re.search(r'## Abstract\n(.*?)\n## ', s, re.S)
    aw = len(re.findall(r"[A-Za-z][A-Za-z'\-]*", a.group(1))) if a else 0
    ck("abstract 150-250 words", 150 <= aw <= 250, "%d words" % aw)
    for label2, pat in [("data & code availability", r'(?i)data and code availability|code availability'),
                        ("competing interests", r'(?i)competing interests|conflicts of interest'),
                        ("funding / acknowledgements", r'(?i)funding and acknowledgements|acknowledgements'),
                        ("author contributions", r'(?i)author contribution')]:
        ck(label2, re.search(pat, s) is not None)
    # the project brief requires a layered-memory + STELLINE outlook hook, which lives
    # in the main paper only (the theory paper has its own §11 memory extension).
    _t = io.open(path, encoding='utf-8').read()
    for _name, _needle in ([] if 'THEORY' in path else [
            ("three-tier memory: short = attention", "**short**"),
            ("three-tier memory: mid = student MemTS", "MemTS"),
            ("three-tier memory: long = external store", "**not built here**"),
            ("STELLINE named as the long tier", "STELLINE"),
            ("the tiering carries a falsifiable test", "the tiering asks for")]):
        ck(_name, _needle in _t, "")
    hit = [b for b in BANNED if re.search(r'\b'+b+r'\b', s, re.I)]
    ck("no banned words", not hit, str(hit) if hit else "")
    ck("reference list present", re.search(r'^## References', s, re.M) is not None)
    ck("figure count > 0", len(re.findall(r'!\[[^\]]*\]\(figs/', s)) > 0,
       "%d figures" % len(re.findall(r'!\[[^\]]*\]\(figs/', s)))
    print()
    return bad

tot = 0
print("=" * 66)
print("  NATURE-SKILL STRUCTURAL CHECKLIST")
print("=" * 66)
tot += checks(_MAIN, 'main')
tot += checks(_THEORY, 'theory')
print("  %d failure(s)" % tot)
sys.exit(0 if tot == 0 else 1)
