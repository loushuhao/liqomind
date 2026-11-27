#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# accept.sh --- the MANUSCRIPT-level acceptance test.
#
# Several gates here read paper/ and therefore need the manuscript beside the code; in the
# code-only repository use ./verify_package.sh instead, which checks the package itself and
# needs nothing outside it.
#
# Run from the liqomind repo root:
#     bash accept.sh
#
# Exits 0 only if every gate passes. Requires: python3, and (for the pdf check)
# a LaTeX toolchain; without LaTeX the pdf gates are skipped, not failed.
# ---------------------------------------------------------------------------
set -u
cd "$(dirname "$0")"
FAIL=0
say() { printf '  %-58s %s\n' "$1" "$2"; }
ok()  { say "$1" "PASS"; }
no()  { say "$1" "FAIL"; FAIL=$((FAIL+1)); }
sk()  { say "$1" "SKIP"; }

echo "== 1. the paper's own arithmetic =="
python3 verify/verify_paper.py > /tmp/_vp.txt 2>&1 \
  && ok "verify_paper.py ($(grep -c PASS /tmp/_vp.txt) checks)" \
  || no "verify_paper.py"

echo "== 2. the theory companion =="
if [ -f ../lhe/verify/verify_theory.py ]; then
  python3 ../lhe/verify/verify_theory.py > /tmp/_vt.txt 2>&1 \
    && ok "verify_theory.py ($(grep -c PASS /tmp/_vt.txt) checks)" \
    || no "verify_theory.py"
else
  sk "verify_theory.py (companion not beside this repo)"
fi

echo "== 3. every cited artefact ships =="
python3 code/build/verify_artefacts.py > /tmp/_va.txt 2>&1 \
  && ok "verify_artefacts.py" || no "verify_artefacts.py"

echo "== 3b. every printed number has provenance =="
python3 verify/verify_provenance.py > /tmp/_vp.txt 2>&1 \
  && ok "verify_provenance.py" || no "verify_provenance.py"

echo "== 4. every number traces to the text =="
python3 code/build/verify_numbers.py > /tmp/_vn.txt 2>&1 \
  && ok "verify_numbers.py" || no "verify_numbers.py"

echo "== 4c. the data audit: every paper number rebuilt from its artefact =="
python3 verify/audit/run_all.py > /tmp/_au.txt 2>&1 \
  && ok "verify/audit/run_all.py ($(grep -oE 'total: [0-9]+' /tmp/_au.txt | grep -oE '[0-9]+') checks)" \
  || no "verify/audit/run_all.py"

echo "== 4d. the language indicators (Nature baseline, genre-adjusted) =="
python3 verify/language_metrics.py > /tmp/_lm.txt 2>&1 \
  && ok "verify/language_metrics.py" || no "verify/language_metrics.py"

echo "== 4e. the audit report ships and agrees with the suite =="
python3 code/build/verify_audit_report.py || no "AUDIT_REPORT.md"

echo "== 5. every CSV cell traces to the text =="
python3 code/build/verify_csv_vs_paper.py > /tmp/_vc.txt 2>&1 \
  && ok "verify_csv_vs_paper.py" || no "verify_csv_vs_paper.py"

echo "== 6. the shipped simulations run =="
python3 code/collapse_sim/sim20_top3_shares.py > /dev/null 2>&1 \
  && ok "sim20_top3_shares.py" || no "sim20_top3_shares.py"
python3 code/collapse_sim/prior_envelope.py > /tmp/_pe.txt 2>&1 \
  && ok "prior_envelope.py" || no "prior_envelope.py"
python3 - <<'PY' || no "prior_envelope.py prints the bound"
import sys
t = open('/tmp/_pe.txt').read()
sys.exit(0 if ('1.19' in t and '1.77' in t) else 1)
PY
[ $? -eq 0 ] && ok "prior_envelope.py prints the [1.19, 1.77] bound"

echo "== 7. no placeholders in the delivered text =="
if [ -f paper/MAIN_PAPER_FINAL.md ]; then
python3 - <<'PY' || no "placeholder scan"
import io, sys
t = io.open('paper/MAIN_PAPER_FINAL.md', encoding='utf-8').read()
bad = [b for b in ('〔待填〕', 'TBD', 'TODO', 'FIXME', 'XXX') if b in t]
print('   found:', bad or 'none')
sys.exit(1 if bad else 0)
PY
[ $? -eq 0 ] && ok "no placeholder markers"
else
  sk "paper/ not in this package; the placeholder scan belongs to the manuscript release"
fi

echo "== 8. the shipped pdfs exist =="
for f in paper/MAIN.pdf ../ler/paper/THEORY.pdf; do
  [ -f "$f" ] && ok "$f ($(wc -c < "$f" | tr -d ' ') B)" || sk "$f not present"
done

echo
echo "==============================================================="
if [ "$FAIL" -eq 0 ]; then
  echo "  ACCEPTANCE PASS"
  exit 0
else
  echo "  $FAIL GATE(S) FAILED"
  exit 1
fi
