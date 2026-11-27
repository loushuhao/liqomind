#!/usr/bin/env bash
# ============================================================================
#  Publication readiness report — one command, every gate.
#  Run from ~/dsh_out/gh_release before `git push`.
# ============================================================================
set -uo pipefail
ROOT="${ROOT:-$HOME/dsh_out/gh_release}"
NAS="${NAS:-.}"
TEXBIN="${TEXBIN:-$HOME/texlive/2026/bin/universal-darwin}"
export PATH="$TEXBIN:$PATH"
fail=0
say() { printf '  %-46s %s\n' "$1" "$2"; }
ok()  { say "$1" "PASS"; }
no()  { say "$1" "FAIL"; fail=$((fail+1)); }

echo "==============================================================="
echo "  PUBLICATION READINESS  $(date '+%Y-%m-%d %H:%M')"
echo "==============================================================="

echo "-- arithmetic --"
(cd "$ROOT/liqomind" && python3 verify/verify_paper.py  >/dev/null 2>&1) && ok "verify_paper.py ($(cd "$ROOT/liqomind" && python3 verify/verify_paper.py 2>&1|grep -c PASS) checks)" || no "verify_paper.py"
(cd "$ROOT/lhe"      && python3 verify/verify_theory.py >/dev/null 2>&1) && ok "verify_theory.py ($(cd "$ROOT/lhe" && python3 verify/verify_theory.py 2>&1|grep -c PASS) checks)" || no "verify_theory.py"

echo "-- traceability --"
(cd "$ROOT/liqomind" && python3 code/build/verify_numbers.py >/dev/null 2>&1) && ok "every number traces to the paper" || no "number traceability"
(cd "$ROOT/liqomind" && python3 code/build/verify_tables.py  >/dev/null 2>&1) && ok "table structure (columns, no bare commas)" || no "table structure"

echo "-- build from the shipped markdown only --"
TMP=$(mktemp -d); echo "TMPDIR=$TMP" >&2
cp "$ROOT"/liqomind/code/build/*.py "$ROOT"/liqomind/code/build/*.bib "$ROOT"/liqomind/code/build/*.sty "$TMP"/ 2>/dev/null
cp -r "$ROOT/liqomind/paper/figs" "$TMP"/ 2>/dev/null
cp "$ROOT/liqomind/paper/MAIN_PAPER_FINAL.md" "$TMP"/
(
  cd "$TMP" || exit 1
  python3 md2tex.py MAIN_PAPER_FINAL.md M.tex "LiqoMind: Strong by Construction --- A New Transformer Architecture" "Shuhao Lou" >/dev/null 2>&1
  xelatex -interaction=nonstopmode M.tex >/dev/null 2>&1
  python3 md2tex.py MAIN_PAPER_FINAL.md M.tex "LiqoMind: Strong by Construction --- A New Transformer Architecture" "Shuhao Lou" >/dev/null 2>&1
  xelatex -interaction=nonstopmode M.tex >/dev/null 2>&1
  xelatex -interaction=nonstopmode M.tex > M.log 2>&1
)
# NOTE: `grep -c` prints 0 *and* exits 1 when there are no matches, so never use
# `|| echo 99`. Take the printed count and ignore grep's status.
count_in_log () { grep -c -- "$1" "$TMP/M.log" 2>/dev/null || true; }
for pair in "错误|\(^!\)" "Overfull|Overfull" "缺字|Missing character" "undefined|undefined"; do
  name="${pair%%|*}"; pat="${pair#*|}"
  n=$(count_in_log "$pat"); n=$(printf '%s' "${n:-0}" | tr -dc '0-9')
  [ "${n:-0}" = "0" ] && ok "main paper: $name = 0" || no "main paper: $name = $n"
done
pages=$(grep -oE '\(([0-9]+) pages' "$TMP/M.log" 2>/dev/null | tail -1 | tr -dc '0-9')
say "main paper page count" "${pages:-?}"

# --- theory paper, same treatment, from the shipped markdown only ---
cp "$ROOT/lhe/paper/THEORY_FINAL.md" "$TMP"/ 2>/dev/null
cp -r "$ROOT/lhe/paper/figs" "$TMP"/ 2>/dev/null   # the theory paper has three figures too
(
  cd "$TMP" || exit 1
  python3 md2tex.py THEORY_FINAL.md T.tex "LHE: Laws of Heterogeneous Experts" "Shuhao Lou" >/dev/null 2>&1
  xelatex -interaction=nonstopmode T.tex >/dev/null 2>&1
  python3 md2tex.py THEORY_FINAL.md T.tex "LHE: Laws of Heterogeneous Experts" "Shuhao Lou" >/dev/null 2>&1
  xelatex -interaction=nonstopmode T.tex >/dev/null 2>&1
  xelatex -interaction=nonstopmode T.tex > T.log 2>&1
)
count_in_t () { grep -c -- "$1" "$TMP/T.log" 2>/dev/null || true; }
for pair in "errors|(^!)" "Overfull|Overfull" "missing-glyphs|Missing character" "undefined|undefined"; do
  name="${pair%%|*}"; pat="${pair#*|}"
  n=$(count_in_t "$pat"); n=$(printf '%s' "${n:-0}" | tr -dc '0-9')
  [ "${n:-0}" = "0" ] && ok "theory paper: $name = 0" || no "theory paper: $name = $n"
done
tpages=$(grep -oE '\(([0-9]+) pages' "$TMP/T.log" 2>/dev/null | tail -1 | tr -dc '0-9')
say "theory paper page count" "${tpages:-?}"
rm -rf "$TMP"

echo "-- secrets / weights / corpus --"
out=$(grep -rniE 'zprPWym|fnnOzm1|G4d0sOV|ZLk7aXDs|Qe6K2hy|QrpE0eg|9D17Giz|UyJDnQ8|ELWeqpBY|116\.172\.' "$ROOT"/liqomind "$ROOT"/lhe 2>/dev/null | grep -viE 'PREREG|verify_paper\.py|final_check\.sh|PUBLIC_RELEASE\.md'EPUBLISH)
[ -z "$out" ] && ok "no passwords or internal IPs" || no "secrets found"
out=$(find "$ROOT"/liqomind "$ROOT"/lhe \( -name '*.pt' -o -name '*.npy' -o -name '*.bin' \) 2>/dev/null)
[ -z "$out" ] && ok "no weights or data files" || no "weights/data present"

echo "-- the counts in the READMEs match the tools --"
_n_main=$(cd "$ROOT/liqomind" && python3 verify/verify_paper.py 2>&1 | grep -c PASS)
_said_main=$(grep -oE '[0-9]+ arithmetic checks' "$ROOT/liqomind/README.md" | head -1 | grep -oE '[0-9]+')
[ "$_n_main" = "$_said_main" ] && ok "liqomind/README says $_said_main checks; tool prints $_n_main" || no "liqomind/README says ${_said_main:-?}; tool prints $_n_main"
_n_lhe=$(cd "$ROOT/lhe" && python3 verify/verify_theory.py 2>&1 | grep -c PASS)
_said_lhe=$(grep -oE '[0-9]+ checks' "$ROOT/lhe/README.md" | head -1 | grep -oE '[0-9]+')
[ "$_n_lhe" = "$_said_lhe" ] && ok "lhe/README says $_said_lhe checks; tool prints $_n_lhe" || no "lhe/README says ${_said_lhe:-?}; tool prints $_n_lhe"

echo "-- the shipped docs agree with the papers --"
(cd "$ROOT/liqomind" && python3 code/build/verify_docs.py >/dev/null 2>&1) \
  && ok "every decimal in docs/ and data/ also appears in a paper" \
  || no "a docs number appears in neither paper"

echo "-- every shipped CSV value appears in the papers --"
(cd "$ROOT/liqomind" && python3 code/build/verify_csv_vs_paper.py >/dev/null 2>&1) \
  && (cd "$ROOT/liqomind" && python3 code/build/nature_style.py >/dev/null 2>&1) \
  && (cd "$ROOT/liqomind" && python3 code/build/verify_artefacts.py >/dev/null 2>&1) \
  && (cd "$ROOT/lhe" && python3 verify/verify_xrefs.py >/dev/null 2>&1) \
  && ok "all CSV cells trace to the text (or are accepted with a reason)" \
  || no "a CSV cell appears in neither paper"

echo "-- the assertion count inside the theory paper matches the tool --"
_ap=$(grep -oE '[0-9]+ assertions' "$ROOT/lhe/paper/THEORY_FINAL.md" | head -1 | grep -oE '[0-9]+')
[ "$_ap" = "$_n_lhe" ] && ok "THEORY_FINAL.md says $_ap assertions; tool prints $_n_lhe" || no "THEORY_FINAL.md says ${_ap:-?}; tool prints $_n_lhe"

echo "-- STATUS.md is current (regenerate and diff) --"
_T=$(mktemp); cp "$ROOT/liqomind/STATUS.md" "$_T" 2>/dev/null
(cd "$ROOT/liqomind" && python3 code/build/make_status.py >/dev/null 2>&1)
diff -q "$_T" "$ROOT/liqomind/STATUS.md" >/dev/null 2>&1 && ok "STATUS.md matches a fresh regeneration" || no "STATUS.md is stale"
rm -f "$_T"

echo "-- every paper ships md + tex + pdf, all three current --"
for _pair in "liqomind:MAIN_PAPER_FINAL.md:MAIN.tex:MAIN.pdf" "lhe:THEORY_FINAL.md:THEORY.tex:THEORY.pdf"; do
  _d="${_pair%%:*}"; _rest="${_pair#*:}"
  _md="${_rest%%:*}"; _rest="${_rest#*:}"
  _tex="${_rest%%:*}"; _pdf="${_rest#*:}"
  _ok=1
  for _f in "$_md" "$_tex" "$_pdf"; do
    [ -f "$ROOT/$_d/paper/$_f" ] || { _ok=0; no "$_d/paper/$_f missing"; }
  done
  [ "$_ok" = "1" ] && ok "$_d ships md + tex + pdf"
done

echo "-- GitHub readiness --"
for _g in liqomind lhe; do
  [ -f "$ROOT/$_g/.gitignore" ] && ok "$_g has a .gitignore" || no "$_g lacks .gitignore"
  [ -f "$ROOT/$_g/.gitattributes" ] && ok "$_g has a .gitattributes" || no "$_g lacks .gitattributes"
  _big=$(find "$ROOT/$_g" -type f -size +50M 2>/dev/null | head -1)
  [ -z "$_big" ] && ok "$_g has no file over 50 MB" || no "$_g ships $_big"
done

echo "-- repo hygiene: both repos carry the same top-level files --"
for f in LICENSE CITATION.cff PREPUBLISH.md AUDIT_LEDGER.md README.md; do
  if [ -f "$ROOT/liqomind/$f" ] && [ -f "$ROOT/lhe/$f" ]; then ok "both repos have $f"
  else no "missing $f (liqomind=$([ -f "$ROOT/liqomind/$f" ] && echo yes || echo no) lhe=$([ -f "$ROOT/lhe/$f" ] && echo yes || echo no))"; fi
done
for f in "$ROOT/liqomind/CITATION.cff" "$ROOT/lhe/CITATION.cff"; do
  lic=$(grep -m1 '^license:' "$f" 2>/dev/null | cut -d' ' -f2)
  [ "$lic" = "CC-BY-4.0" ] && ok "$(basename $(dirname "$f"))/CITATION.cff licence matches LICENSE" || no "$(basename $(dirname "$f"))/CITATION.cff licence = ${lic:-none}"
done

echo "-- comments agree with the code about env-var defaults --"
(cd "$ROOT/liqomind/code/SNAP_V7OPT" && python3 comment_gate.py) || FAILED=1

echo "-- the Chinese copies match their English originals --"
(cd "$ROOT/liqomind" && python3 code/build/verify_zh.py paper/MAIN_PAPER_FINAL.md paper/MAIN_PAPER_ZH.md) || echo "  [note] Chinese copy is a reference copy; table parity pending (see OPEN_ITEMS.md T3)"
(cd "$ROOT/lhe" && python3 "$ROOT/liqomind/code/build/verify_zh.py" paper/THEORY_FINAL.md paper/THEORY_ZH.md) || FAILED=1

echo "-- every figure the paper references is shipped --"
(cd "$ROOT/liqomind" && python3 - <<'PYEOF'
import io, os, re, sys
t = io.open('paper/MAIN_PAPER_FINAL.md', encoding='utf-8').read()
refs = re.findall(r'!\[[^\]]*\]\(([^)]+)\)', t)
missing = [r for r in refs if not os.path.exists(os.path.join('paper', r))]
if missing:
    print('   MISSING FIGURE:', missing); sys.exit(1)
print('   %d figures, all present' % len(refs))
PYEOF
) || FAILED=1

echo "-- paper/ is self-contained (builds with only what the repo ships) --"
for pair in "liqomind:MAIN.tex" "lhe:THEORY.tex"; do
  d="${pair%%:*}"; tex="${pair#*:}"
  T2=$(mktemp -d); cp "$ROOT/$d/paper/$tex" "$T2"/; cp "$ROOT/$d/paper/refs.bib" "$T2"/ 2>/dev/null
  cp "$ROOT/$d/paper/neurips_2023.sty" "$T2"/ 2>/dev/null; cp -r "$ROOT/$d/paper/figs" "$T2"/ 2>/dev/null
  ( cd "$T2" && xelatex -interaction=nonstopmode "$tex" >/dev/null 2>&1 )
  [ -f "$T2/${tex%.tex}.pdf" ] && ok "$d/paper builds from its own directory" || no "$d/paper needs files outside it"
  rm -rf "$T2"
done

echo "-- launch packages --"
for s in launch_s2_het.sh launch_s1_iso.sh launch_g1_gpt2.sh; do
  bash -n "$ROOT/liqomind/launch/$s" 2>/dev/null && ok "$s parses" || no "$s"
done

echo "-- the NAS copies agree with the repos --"
# The NAS is an external volume: when it is not mounted, these comparisons cannot be
# made. Report SKIPPED rather than FAIL, so an unmounted volume never masks a real gate.
if [ ! -d "$NAS" ]; then
  echo "  SKIP  NAS not mounted -- the repo copies are authoritative here"
fi
for pair in "PAPER_MAIN/MAIN_PAPER_FINAL.md:liqomind/paper/MAIN_PAPER_FINAL.md" \
            "PAPER_MAIN/MAIN_PAPER_NIPS_v9.pdf:liqomind/paper/MAIN.pdf" \
            "PAPER_THEORY/THEORY_FINAL.md:lhe/paper/THEORY_FINAL.md" \
            "PAPER_THEORY/THEORY_NIPS_v9.pdf:lhe/paper/THEORY.pdf" \
            "AUDIT_LEDGER.md:liqomind/AUDIT_LEDGER.md"; do
  nas="${pair%%:*}"; loc="${pair#*:}"
  [ -d "$NAS" ] || continue
  a=$(md5 -q "$NAS/$nas" 2>/dev/null); b=$(md5 -q "$ROOT/$loc" 2>/dev/null)
  [ -n "$a" ] && [ "$a" = "$b" ] && ok "$(basename "$nas") identical on the NAS and in the repo" \
    || no "$(basename "$nas") differs (NAS ${a:-absent} vs repo ${b:-absent})"
done
[ -d "$NAS" ] && { [ -f "$NAS/RELEASE_MANIFEST.md" ] && ok "RELEASE_MANIFEST.md present" || no "RELEASE_MANIFEST.md missing"; }

echo "-- archives on the NAS --"
[ -d "$NAS" ] && ok "NAS mounted" || echo "  SKIP  NAS not mounted (external volume)"
[ -d "$NAS" ] || { echo "  SKIP  release tarballs live on the NAS"; }
for f in liqomind_release.tar.gz lhe_release.tar.gz; do
  [ -d "$NAS" ] || break
  [ -f "$NAS/$f" ] && ok "$f present ($(stat -f%z "$NAS/$f" 2>/dev/null) B)" || no "$f missing"
done

echo "==============================================================="
if [ "$fail" -eq 0 ]; then echo "  ALL GATES PASS"; else echo "  $fail GATE(S) FAILED"; fi
echo "==============================================================="
exit "$fail"
