# Pre-publish checklist (both repos)

> Shortcut: `bash code/build/final_check.sh` runs every gate below and prints a
> single PASS/FAIL report with an exit code. The manual steps are kept for when a gate
> fails and you need to see why.

# Pre-publish checklist (both repos)

Run from each repository root before `git push`. Nothing here needs the data center.

## 1. Arithmetic still passes

```bash
cd liqomind && python3 verify/verify_paper.py     # 199 checks
cd ../lhe   && python3 verify/verify_theory.py    # 69 checks
```

## 2. Papers rebuild from the markdown source

```bash
export PATH="$HOME/texlive/2026/bin/universal-darwin:$PATH"
cd liqomind/code/build
python3 md2tex.py ../../paper/MAIN_PAPER_FINAL.md MAIN.tex \
  "LiqoMind: A Trace-Preserving Router Beats Matched Dense Transformers" "Shuhao Lou"
xelatex -interaction=nonstopmode MAIN.tex && bibtex MAIN
python3 sync_refs.py MAIN.bbl ../../paper/MAIN_PAPER_FINAL.md
python3 md2tex.py ../../paper/MAIN_PAPER_FINAL.md MAIN.tex "<title>" "Shuhao Lou"
xelatex -interaction=nonstopmode MAIN.tex
xelatex -interaction=nonstopmode MAIN.tex

grep -cE '^!'              MAIN.log   # must be 0
grep -c Overfull           MAIN.log   # must be 0
grep -c 'Missing character' MAIN.log  # must be 0
grep -c undefined          MAIN.log   # must be 0
```

## 3. No secrets, no weights, no corpus

```bash
# note: `cmd | head` always exits 0 — test for empty OUTPUT, not for the exit code
out=$(grep -rniE 'password|api[_-]?key|sk-[A-Za-z0-9]{20}|116\.172\.' . 2>/dev/null | grep -v PREPUBLISH)
[ -z "$out" ] && echo "clean" || { echo "FOUND:"; echo "$out"; }
out=$(find . \( -name '*.pt' -o -name '*.npy' -o -name '*.bin' \) 2>/dev/null)
[ -z "$out" ] && echo "clean" || { echo "REMOVE THESE:"; echo "$out"; }
```

## 4. Byte-identical transfers

If you copy files rather than clone, verify with md5 on both ends:

```bash
md5sum paper/MAIN.pdf paper/MAIN_PAPER_FINAL.md
```

## 5. What a reader sees first

Open `README.md` and check, in this order:

1. the three-line claim (including line 3, which says the paper's own headline
   comparison was measuring the protocol at 2.49B — do not soften this)
2. the results table with 3.688281 / 3.808645 / 3.974068
3. the protocol-cost curve, and both sentences: *"re-measure the protocol cost at
   the budget you are comparing at"* and *"and at the state bound you are running
   at"* — the second one is newer and a reader who stops at the first will mis-size any
   comparison against a capped arm
4. the "three things we got wrong" section — keep it

## 6. Licence coherence

`LICENSE` grants CC BY 4.0 to text and figures, Apache-2.0 to code, and does not
redistribute corpora. `CITATION.cff` must match `LICENSE` on the text licence.
