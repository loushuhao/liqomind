#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# verify-numbers.sh --- recompute the paper's numbers from the artefacts shipped beside it.
#
#   bash verify-numbers.sh        the paper's numbers, recomputed.  ~30 s, no GPU,
#                                 no data, no LaTeX.  This is where to start.
#   bash verify-numbers.sh --sims  also run the shipped simulations.  ~2 min.
#
# This script does NOT reproduce the experiments. It checks that every number the
# paper prints follows from the artefacts in this package. Re-deriving a number
# from a checkpoint is `replicate-eval.sh`; retraining an arm is `launch/`.
#
# Everything in levels 0 and 1 uses only python3's standard library plus numpy
# and matplotlib; see requirements.txt.
# ---------------------------------------------------------------------------
set -u
cd "$(dirname "$0")"
MODE="${1:-}"
FAIL=0
hr() { printf '%s\n' "------------------------------------------------------------"; }
say() { printf '  %-58s %s\n' "$1" "$2"; }
ok()  { say "$1" "PASS"; }
no()  { say "$1" "FAIL"; FAIL=$((FAIL+1)); }

echo "=============================================================="
echo "  LiqoMind — verify the paper's numbers"
echo "=============================================================="


if [ "${MODE:-}" = "--sims" ]; then WITH_SIMS=1; else WITH_SIMS=0; fi

# ---------------------------------------------------------------- the paper's numbers
hr; echo "  THE PAPER'S NUMBERS, recomputed from the artefacts beside this file"
hr
echo
echo "  This runs verify/verify_paper.py (the paper's own arithmetic), the number-to-"
echo "  artefact provenance check, and the full data audit. None of it needs a GPU, the"
echo "  corpus, or a checkpoint: every figure is recomputed from files under results/"
echo "  and paper/."
echo
# accept.sh is the manuscript-level gate: it reads paper/. In the code repository that
# tree is deliberately absent, so those gates are reported as SKIP rather than FAIL --- a
# reader who clones the code release should not meet a red result they cannot act on.
if [ -d paper ]; then
  bash accept.sh
  FAIL=$?
else
  echo "  paper/ is not in this repository: the manuscript-level gates are SKIP."
  echo "  What still runs here, and does run:"
  echo
  bash verify_package.sh || FAIL=1
  if [ -f verify/audit/audit40.py ]; then
    for a in 27 40 58 128 139; do
      f="verify/audit/audit${a}.py"
      [ -f "$f" ] || continue
      if python3 "$f" >/tmp/_a.txt 2>&1; then ok "audit${a}.py"; else
        if grep -qi "No such file" /tmp/_a.txt; then say "audit${a}.py" "SKIP (needs a tree outside this repo)"
        else no "audit${a}.py"; fi
      fi
    done
  fi
  echo
  echo "  For the manuscript-level gates, use the full manuscript tree, or see"
  echo "  REPRODUCIBILITY.md for which artefacts back which number."
  echo
  echo "  SKIP is not a pass: it says the gate needs something this repository does not carry."
  echo "  Treat it as 'unverified here', not as 'verified'."
fi

if [ "$WITH_SIMS" = "1" ]; then
  hr; echo "  THE SHIPPED SIMULATIONS"
  hr; echo
  for s in code/collapse_sim/prior_envelope.py \
           code/collapse_sim/sim20_top3_shares.py \
           code/collapse_sim/sim14_gauge_sign.py \
           code/collapse_sim/sim17_prior_strength.py; do
    [ -f "$s" ] || { say "$(basename $s)" "absent"; continue; }
    if python3 "$s" > /tmp/_sim.txt 2>&1; then ok "$(basename $s)"; else no "$(basename $s)"; fi
  done
fi

hr
if [ "$FAIL" -eq 0 ] && [ -d paper ]; then
  echo "  PASS — every number this paper prints was recomputed from the artefacts"
  echo "  beside it, and every provenance gate held."
elif [ "$FAIL" -eq 0 ]; then
  echo "  PASS (code release scope) — the package gate and the artefact-level audits held."
  echo "  The manuscript-level gates did not run here: this repository ships the code and"
  echo "  the artefacts, not the manuscript. Saying 'every number was recomputed' would be"
  echo "  a stronger claim than this tree supports, so it is not made."
  echo
  echo "  This is verification, not reproduction. To re-derive a number from a"
  echo "  checkpoint: bash replicate-eval.sh --ckpt FILE   (see REPRODUCIBILITY.md)"
else
  echo "  FAIL — $FAIL gate(s) failed above."
fi
exit $FAIL
