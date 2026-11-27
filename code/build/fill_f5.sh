#!/usr/bin/env bash
# ============================================================================
#  Fill Appendix F.5 as the constraint arms finish.
#
#  F.5 asks whether a volume constraint moves the 2.49B endpoint relative to
#  constraints-off (R+0, whose endpoint is 3.896481 / 3.923922 on R3 / R4).
#  Three arms answer it: R+A (softcap, recorded), R+B (projection cap),
#  R+C (cap + spring).
#
#  CORRECTED 2026-11-12: this script used to call a data-centre reeval script,
#  which does not exist on 40747 or 45134. The evaluation actually used for
#  the G-arms is data-disk/analyze.py (see data-disk/postrun.sh),
#  against data-disk/RULERS_B, and neither arm has a running postrun
#  hook -- so nothing evaluates them automatically.
#
#  Idempotent: evaluates only arms that finished AND are not already recorded.
#
#  usage: bash fill_f5.sh
# ============================================================================
set -uo pipefail
OUT="${OUT:-$HOME/dsh_out/paper_work/f5_results.jsonl}"
mkdir -p "$(dirname "$OUT")"; touch "$OUT"

# port:zone:arm
ARMS=("40747:westc:R+B" "45134:westc:R+C")

ssh_arm () { local port="$1" zone="$2"; shift 2
  SSH_ASKPASS="/tmp/ap_${port}.sh" SSH_ASKPASS_REQUIRE=force \
    ssh -p "$port" -o StrictHostKeyChecking=no -o ConnectTimeout=20 \
    "${SSH_TARGET:?set SSH_TARGET to user@host}" "$@" < /dev/null 2>&1
}

for spec in "${ARMS[@]}"; do
  port="${spec%%:*}"; rest="${spec#*:}"; zone="${rest%%:*}"; arm="${rest#*:}"
  if grep -q "\"arm\":\"$arm\"" "$OUT" 2>/dev/null; then
    echo "  $arm: already recorded"; continue
  fi

  done_ct=$(ssh_arm "$port" "$zone" "grep -ac 'TABBY-MATRIX-A2-4096-DONE' data-disk/$arm/train.log 2>/dev/null | head -1")
  if [ "${done_ct:-0}" = "0" ]; then
    step=$(ssh_arm "$port" "$zone" "grep -aoE 'step +[0-9]+/152000' data-disk/$arm/train.log 2>/dev/null | tail -1")
    echo "  $arm: still training (${step:-?})"; continue
  fi

  # The terminal checkpoint's name is not fixed: other arms in this project wrote
  # <arm>/step_final.pt, while the milestone saves land in <arm>/checkpoints/ as
  # step_<N>.pt plus step_latest.pt. Try all three, newest first.
  ck=$(ssh_arm "$port" "$zone" "for c in data-disk/$arm/checkpoints/step_152000.pt data-disk/$arm/step_final.pt data-disk/$arm/checkpoints/step_latest.pt; do [ -f \"\$c\" ] && echo \"\$c\" && break; done")
  if [ -z "$ck" ]; then
    echo "  $arm: finished but no terminal checkpoint found"; continue
  fi

  # NOTE: the two arms were trained from DIFFERENT code revisions (visible in each
  # arm's caliber.json: R+B d112862ae328, R+C 8db8736b6b04). Each machine therefore
  # carries its own arm's trainer, and evaluating with it is correct -- but a CE
  # difference between the arms is confounded with the revision, so it must not be
  # attributed to the constraint alone.
  echo "  $arm: finished -> eval_fourcell.sh on R3 + R4, both protocols"
  # The four-cell harness is code/build/eval_fourcell.sh, which this script ships to
  # the host. It calls tabby8_het_train.py --eval_ckpt --eval_dyn {0,1} on
  # val_big_4096.npy (R3) and val_unseen_4096.npy (R4), 4,000 rows each, and refuses
  # to run if either ruler's md5 is wrong.
  scp_arm() { SSH_ASKPASS="/tmp/ap_${port}.sh" SSH_ASKPASS_REQUIRE=force       scp -P "$port" -o StrictHostKeyChecking=no "$@" < /dev/null 2>&1; }
  scp_arm "$(dirname "$0")/eval_fourcell.sh" "${SSH_TARGET}:eval_fourcell.sh"
  ssh_arm "$port" "$zone" "cd /root && CODE_DIR=data-disk/V8_PKG/code/SNAP_V7OPT \
      VAL_DIR=data-disk/VAL PY=${PYTHON:-python3} \
      bash eval_fourcell.sh $arm $ck data-disk/${arm}_fourcell.jsonl" 2>&1 | tail -8

  # eval_fourcell.sh already writes one complete JSON object per ruler:
  #   {"arm": ..., "step": ..., "ruler": ..., "rows": ..., "dyn0_ce": ..., "dyn1_ce": ..., "delta": ...}
  # so it is appended verbatim. An earlier version prefixed '{"arm":"<arm>",' to each
  # line, which produced invalid JSON like {"arm":"R+B",{"arm": "R+B", ...}.
  ssh_arm "$port" "$zone" "cat data-disk/${arm}_fourcell.jsonl 2>/dev/null" \
    > /tmp/_rows.$$ || true
  if [ -s /tmp/_rows.$$ ]; then
    cat /tmp/_rows.$$ >> "$OUT"
    echo "    merged $(wc -l < /tmp/_rows.$$ | tr -d ' ') rows into $OUT"
  else
    echo "    WARNING: eval produced no rows -- check the fourcell log on the host"
  fi
  rm -f /tmp/_rows.$$
done

echo
echo "=== F.5 rows so far ==="
python3 - "$OUT" <<'PY'
import json, sys, io
BASE = {'R3_big4000': 3.896481, 'R4_seg4': 3.923922,
        'R3': 3.896481, 'R4': 3.923922}
seen = {}
for l in io.open(sys.argv[1], encoding='utf-8'):
    if not l.strip(): continue
    r = json.loads(l)
    _ce = r.get('dyn0_ce') or r.get('ce_dyn0')
    if _ce:
        seen[(r['arm'], r['ruler'])] = _ce
for (arm, ruler), ce in sorted(seen.items()):
    try:
        d = float(ce) - BASE.get(ruler, float('nan'))
        print("  %-4s %-3s dyn0=%s  vs constraints-off %+.6f" % (arm, ruler, ce, d))
    except ValueError:
        print("  %-4s %-3s dyn0=%s  (unparsed)" % (arm, ruler, ce))
print()
print("  tolerance fixed before the numbers arrive: |delta vs constraints-off| <= 0.01 on both rulers")
print("  (the R+A row met it: -0.0752 / -0.0960 both exceed 0.01, i.e. the constraint DOES move the endpoint)")
PY
