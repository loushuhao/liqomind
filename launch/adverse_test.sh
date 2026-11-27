#!/usr/bin/env bash
# =============================================================================
#  adverse_test.sh — run the one-command launcher against conditions that are
#  meant to break it, and record what happened in a timeline.
#
#    bash launch/adverse_test.sh                 the cheap cases, no GPU needed
#    bash launch/adverse_test.sh --with-disk     also fill the disk under a live run
#    bash launch/adverse_test.sh --out FILE      where to write the timeline (default ./adverse_test.log)
#
#  Every case asserts one of two things: the run starts, or it refuses and leaves
#  nothing behind. "It crashed somewhere in the middle" is a failure of this test,
#  not an outcome.
# =============================================================================
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; ROOT="$(dirname "$HERE")"
OUT="${ROOT}/adverse_test.log"; WITH_DISK=0
while [ $# -gt 0 ]; do
  case "$1" in
    --with-disk) WITH_DISK=1; shift;;
    --out) OUT="$2"; shift 2;;
    *) echo "unknown option $1"; exit 2;;
  esac
done
: > "$OUT"
log() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*" | tee -a "$OUT"; }
pass=0; fail=0
# Counting processes with `pgrep -f <pattern>` counts the shell that contains the pattern too, and
# that produced two false readings in this session. Match on the interpreter and the script name
# instead, and never on the string being searched for.
trainers() { ps -eo pid,args 2>/dev/null | grep -E 'python[0-9.]* -u (tabby_matrix_run|gpt2_matrix)\.py' | grep -v grep; }
trainer_count() { trainers | wc -l | tr -d ' '; }
vram_used() { nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits 2>/dev/null | head -1 | tr -d ' '; }
verdict() { if [ "$2" -eq 0 ]; then log "PASS  $1"; pass=$((pass+1)); else log "FAIL  $1"; fail=$((fail+1)); fi; }

log "host: $(uname -srm)"
log "python: $(command -v python3 || echo none) ｜ nvidia-smi: $(command -v nvidia-smi || echo none)"

log "--- case 1: run.sh selftest (the refusal paths) ---"
bash "$ROOT/run.sh" --selftest >>"$OUT" 2>&1; verdict "selftest" $?

log "--- case 2: a refused start leaves no directory ---"
T=$(mktemp -d); before=$(find "${OUT_ROOT:-/tmp}" -maxdepth 2 -name liqomind_runs 2>/dev/null | wc -l)
bash "$ROOT/run.sh" --dry-run --data "$T/nonexistent" >>"$OUT" 2>&1; rc=$?
after=$(find "${OUT_ROOT:-/tmp}" -maxdepth 2 -name liqomind_runs 2>/dev/null | wc -l)
[ "$rc" -ne 0 ] && [ "$before" = "$after" ]; verdict "refused start creates nothing" $?

log "--- case 3: --resume is refused rather than silently misbehaving ---"
bash "$ROOT/run.sh" --resume >>"$OUT" 2>&1; [ $? -eq 2 ]; verdict "--resume exits 2 with an explanation" $?

log "--- case 4: interrupt a live run and require zero residue ---"
_dry="$("$ROOT/run.sh" --dry-run --data "${DATA_DIR:-data-disk/V50B_DATA/data_c4}" 2>&1)"; _rc=$?
D="$(echo "$_dry" | sed -n 's/^  OUT_DIR   //p')"
if [ "$_rc" -ne 0 ] || [ -z "$D" ]; then
  log "SKIP  this machine cannot start the arm ($(echo "$_dry" | grep -oE 'torch missing|nvidia-smi not found|data|disk|vram' | head -1)), so the interrupt case cannot be built"
else
  before_n=$(trainer_count); before_v=$(vram_used)
  setsid bash "$ROOT/run.sh" --yes --steps 2000 --arm s2 --data "${DATA_DIR:-data-disk/V50B_DATA/data_c4}" \
      > "$(dirname "$OUT")/interrupt_run.log" 2>&1 &
  for _ in $(seq 1 30); do grep -qE "step +[0-9]+/" "$(dirname "$OUT")/interrupt_run.log" 2>/dev/null && break; sleep 2; done
  mid_n=$(trainer_count); mid_v=$(vram_used)
  log "running: trainers=$mid_n vram=${mid_v}MiB (was $before_n / ${before_v}MiB)"
  [ "$mid_n" -ge 1 ]; verdict "the run actually started before being interrupted" $?
  WRAP=$(ps -eo pid,args | grep 'bash .*run.sh --yes --steps 2000' | grep -v grep | awk '{print $1}' | head -1)
  kill -TERM "$WRAP" 2>/dev/null
  sleep 12
  after_n=$(trainer_count); after_v=$(vram_used); after_d=$(ls "$D" 2>/dev/null | head -1)
  log "after SIGTERM: trainers=$after_n vram=${after_v}MiB dir=${after_d:-none}"
  [ "$after_n" -eq 0 ]; verdict "no trainer survives the interrupt" $?
  [ -z "$after_d" ];   verdict "no output directory survives the interrupt" $?
  if [ -z "$after_v" ]; then log "SKIP  no nvidia-smi here, GPU memory not measurable"
  else [ "$after_v" -lt 2048 ]; verdict "GPU memory is released" $?; fi
fi

if [ "$WITH_DISK" -eq 1 ]; then
  log "--- case 4: fill the data disk under a live run ---"
  D="$("$ROOT/run.sh" --dry-run --data "${DATA_DIR:-data-disk/V50B_DATA/data_c4}" 2>/dev/null | sed -n 's/^  OUT_DIR   //p')"
  log "output directory would be: ${D:-<unknown>}"
  free_before=$(df -Pk "${D:-/tmp}" 2>/dev/null | awk 'NR==2{printf "%d", $4/1024/1024}')
  log "free before: ${free_before} GB"
  setsid nohup bash "$ROOT/run.sh" --yes --steps 2000 --arm s2 --data "${DATA_DIR:-data-disk/V50B_DATA/data_c4}" \
      > "$(dirname "$OUT")/adverse_run.log" 2>&1 &
  for _ in $(seq 1 40); do grep -qE "step +[0-9]+/" "$(dirname "$OUT")/adverse_run.log" 2>/dev/null && break; sleep 3; done
  log "training started: $(grep -cE 'step +[0-9]+/' "$(dirname "$OUT")/adverse_run.log") step lines"
  FILL="$(dirname "${D:-/tmp}")/_adverse_fill.bin"
  dd if=/dev/zero of="$FILL" bs=1M count=7000 status=none 2>/dev/null
  log "filled: free now $(df -Pk "${D:-/tmp}" 2>/dev/null | awk 'NR==2{printf "%d", $4/1024/1024}') GB"
  sleep 60
  procs=$(pgrep -fc 'tabby_matrix_run|gpt2_matrix' || true)
  log "one minute under a full disk: processes=$procs (a running loop survives; the next checkpoint save does not)"
  pkill -TERM -f 'bash .*run.sh' 2>/dev/null; sleep 8
  rm -f "$FILL"
  log "after SIGTERM: processes=$(pgrep -fc 'tabby_matrix_run' || true) dir=$(ls "${D:-/tmp}" 2>/dev/null | head -1 || echo none)"
  [ "$(pgrep -fc 'tabby_matrix_run' || true)" = "0" ]; verdict "interrupt leaves no process" $?
fi

log "--- summary ---"
log "passed $pass ｜ failed $fail"
[ "$fail" -eq 0 ] || exit 1
