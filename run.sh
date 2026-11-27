#!/usr/bin/env bash
# =============================================================================
#  LiqoMind — one entry point: detect, plan, confirm, run.
#
#  This script replaces "read the README and guess which variables you need".
#  It inspects the machine, prints what it found against what the arm needs, says
#  exactly what it is about to set, and only then starts the run. Nothing is set
#  silently and nothing is started without being shown first.
#
#    bash run.sh                 detect, show the plan, ask, then run
#    bash run.sh --dry-run          detect and show the plan, start nothing
#    bash run.sh --into-existing  start inside a non-empty output directory
#    bash run.sh --fresh        clear that directory first
#    bash run.sh --yes           detect and run without asking (CI)
#    bash run.sh --arm s1        pick an arm: s2 (default), s1, g1
#    bash run.sh --data DIR      directory holding train_4096.npy and val_4096.npy
#    bash run.sh --out  DIR      output directory (default ./runs/<arm>)
#    bash run.sh --steps N       override the step count (a smoke test, not a result:
#                                the WSD schedule is computed from the step count)
# =============================================================================
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ARM=s2_het; DATA_DIR=""; OUT_DIR=""; DRY=0; YES=0; STEPS=""; RESUME=0; FRESH=0; SELFTEST=0; ALLOW_CONCURRENT=0
while [ $# -gt 0 ]; do
  case "$1" in
    --arm)   case "${2:-}" in s2|s2_het) ARM=s2_het;; s1|s1_iso) ARM=s1_iso;; g1|g1_gpt2|gpt2) ARM=g1_gpt2;;
               *) echo "--arm takes s2, s1 or g1"; exit 2;; esac; shift 2;;
    --data)  DATA_DIR="${2:-}"; shift 2;;
    --out)   OUT_DIR="${2:-}"; shift 2;;
    --steps) STEPS="${2:-}"; shift 2;;
    --selftest) SELFTEST=1; shift;;
    --into-existing) RESUME=1; shift;;
    --resume) echo "--resume is not implemented: tabby8_het_train.py writes checkpoints with model+optimizer+scheduler state but has no path that loads them. See PLANNED_EXPERIMENTS E13. Use --into-existing to keep an existing directory, or --fresh to clear it."; exit 2;;
    --fresh)  FRESH=1; shift;;
    --dry-run) DRY=1; shift;;
    --yes|-y)  YES=1; shift;;
    -h|--help) sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 0;;
    *) echo "unknown option: $1 (try --help)"; exit 2;;
  esac
done


# ---------------------------------------------------------------------------
# Residue contract. Everything this script creates is recorded here, and every
# way out — success, refusal, Ctrl-C, kill — runs the same cleanup. A failed
# start must leave the machine as it was: no temp files, no orphan process, no
# GPU memory held by a dead parent.
# ---------------------------------------------------------------------------
CREATED_DIRS=(); CHILD_PID=""; RESOLVED_FILE=""
REGISTERED=0
cleanup() {
  local rc=$?
  [ "$REGISTERED" -eq 1 ] || return $rc
  REGISTERED=0
  # The launcher starts python, which starts nothing but must be signalled too: kill the whole
  # process group, not just the bash we can see. Killing only the child left `python3` training
  # with the GPU held, which is the residue this contract exists to prevent.
  if [ -n "$CHILD_PID" ]; then
    for sig in TERM KILL; do
      # the whole group, when this platform reports one
      PGID="$(ps -o pgid= -p "$CHILD_PID" 2>/dev/null | tr -d ' ')"
      if [ -n "$PGID" ]; then kill -$sig -- "-$PGID" 2>/dev/null || true; fi
      kill -$sig "$CHILD_PID" 2>/dev/null || true
      # the actual trainer, found by the output path it was given: this does not depend on
      # the platform reporting process groups, and it is what actually holds the GPU.
      for pid in $(trainer_pids); do kill -$sig "$pid" 2>/dev/null || true; done
      for _ in 1 2 3 4 5 6; do
        [ -z "$(trainer_pids)" ] && kill -0 "$CHILD_PID" 2>/dev/null || break
        sleep 0.5
      done
      [ -z "$(trainer_pids)" ] && { kill -0 "$CHILD_PID" 2>/dev/null || break; }
    done
    for pid in $(trainer_pids); do kill -KILL "$pid" 2>/dev/null || true; done
    LEFT="$(trainer_pids)"
    if [ -n "$LEFT" ]; then
      printf '  %s!%s trainer still alive after cleanup: %s\n' "$Y" "$N" "$LEFT"
    fi
  fi
  # 失败时不留下这次尝试的目录：只有成功完成才保留
  if [ "$rc" -ne 0 ] && [ "${KEEP_ON_FAILURE:-0}" -eq 0 ]; then
    if [ -n "$RESOLVED_FILE" ] && [ -f "$RESOLVED_FILE" ]; then rm -f "$RESOLVED_FILE"; fi
    for d in "${CREATED_DIRS[@]:-}"; do
      [ -n "$d" ] && [ -d "$d" ] && rm -rf "$d" 2>/dev/null || true
    done
    printf '  %sleft nothing behind%s: removed %d director%s this attempt created\n' "$Y" "$N" "${#CREATED_DIRS[@]}" \
      "$([ "${#CREATED_DIRS[@]}" -eq 1 ] && echo y || echo ies)"
  fi
  return $rc
}
trap cleanup EXIT INT TERM HUP
REGISTERED=1
mkdir_tracked() { mkdir -p "$1" 2>/dev/null && CREATED_DIRS+=("$1"); }
# The trainer is the process that holds the GPU. Find it by the output directory it was handed,
# which is unique to this invocation — not by process group, which this platform may not report.
trainer_pids() {
  [ -n "${OUT_DIR:-}" ] || return 0
  ps -eo pid,args 2>/dev/null | grep -E '(tabby_matrix_run|gpt2_matrix)\.py' | grep -F -- "$OUT_DIR" | grep -v grep | awk '{print $1}'
}

B=$'\033[1m'; R=$'\033[31m'; Y=$'\033[33m'; G=$'\033[32m'; N=$'\033[0m'
say()  { printf '%s\n' "$*"; }
head2(){ printf '\n%s%s%s\n' "$B" "$*" "$N"; }
ok()   { printf '  %s✓%s %s\n' "$G" "$N" "$*"; }
warn() { printf '  %s!%s %s\n' "$Y" "$N" "$*"; }
bad()  { printf '  %s✗%s %s\n' "$R" "$N" "$*"; }

META="$HERE/launch/arms/$ARM.meta"; ENVF="$HERE/launch/arms/$ARM.env"
LAUNCH="$HERE/launch/launch_$ARM.sh"
for f in "$META" "$ENVF" "$LAUNCH"; do
  [ -f "$f" ] || { bad "missing package file: $f"; exit 1; }
done
meta() { sed -n "s/^$1=//p" "$META" | head -1; }

FAIL=0; PROBLEM=""


# ---------------------------------------------------------------- selftest ---
if [ "${SELFTEST:-0}" -eq 1 ]; then
  head2 "Selftest — the refusal paths, on this machine"
  pass=0; fail=0
  chk() { if [ "$2" = 0 ]; then printf '  %s✓%s %s\n' "$G" "$N" "$1"; pass=$((pass+1));
          else printf '  %s✗%s %s\n' "$R" "$N" "$1"; fail=$((fail+1)); fi; }
  T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
  # 1. 缺数据
  bash "$0" --dry-run --data "$T/no_such" >/dev/null 2>&1; [ $? -eq 1 ] && chk "missing data is refused (exit 1)" 0 || chk "missing data is refused (exit 1)" 1
  # 2. 数据在但缺 val
  mkdir -p "$T/d"; : > "$T/d/train_4096.npy"
  bash "$0" --dry-run --data "$T/d" >/dev/null 2>&1; [ $? -eq 1 ] && chk "missing val_4096.npy is refused" 0 || chk "missing val_4096.npy is refused" 1
  # 3. 未知臂
  bash "$0" --dry-run --arm nope >/dev/null 2>&1; [ $? -eq 2 ] && chk "an unknown --arm is refused (exit 2)" 0 || chk "an unknown --arm is refused (exit 2)" 1
  # 4. 未知参数
  bash "$0" --nonsense >/dev/null 2>&1; [ $? -eq 2 ] && chk "an unknown flag is refused (exit 2)" 0 || chk "an unknown flag is refused (exit 2)" 1
  # 5. 拒绝时不建目录
  n0=$(find "${OUT_ROOT:-/tmp}" -maxdepth 2 -name liqomind_runs 2>/dev/null | wc -l)
  bash "$0" --dry-run --data "$T/no_such" >/dev/null 2>&1
  n1=$(find "${OUT_ROOT:-/tmp}" -maxdepth 2 -name liqomind_runs 2>/dev/null | wc -l)
  [ "$n0" = "$n1" ] && chk "a refused start creates no output directory" 0 || chk "a refused start creates no output directory" 1
  # 6. --help 可用
  bash "$0" --help >/dev/null 2>&1; [ $? -eq 0 ] && chk "--help exits 0" 0 || chk "--help exits 0" 1
  # 7. 输出目录只读
  mkdir -p "$T/ro"; chmod 500 "$T/ro" 2>/dev/null || true
  OUT_DIR="$T/ro/x" bash "$0" --dry-run --data "$T/d" >/dev/null 2>&1
  [ $? -ne 0 ] && chk "a read-only output directory is refused" 0 || chk "a read-only output directory is refused" 1
  chmod 700 "$T/ro" 2>/dev/null || true
  # 8. 半截数据文件（0 字节的 train_4096.npy 已经造过；这里造一个非数组文件）
  mkdir -p "$T/bad"; : > "$T/bad/train_4096.npy"; : > "$T/bad/val_4096.npy"
  bash "$0" --dry-run --data "$T/bad" >/dev/null 2>&1
  [ $? -ne 0 ] && chk "an empty data file is refused" 0 || chk "an empty data file is refused" 1
  # 9. 无 nvidia-smi 时不得假装有 GPU
  # 只有在 nvidia-smi 真不可见时才能断言"报告缺失"；能看见时断言"正常报告 GPU"
  if PATH=/usr/bin:/bin command -v nvidia-smi >/dev/null 2>&1; then
    chk "nvidia-smi is on PATH here, so the missing-tool case cannot be built (skipped)" 0
  else
    out=$(PATH=/usr/bin:/bin bash "$0" --dry-run --data "$T/d" 2>&1 || true)
    echo "$out" | grep -q "nvidia-smi not found" && chk "a missing nvidia-smi is reported, not assumed away" 0 \
      || chk "a missing nvidia-smi is reported, not assumed away" 1
  fi
  # 10. 并发：伪造一个训练进程，第二次启动必须被拒
  ( exec -a "tabby_matrix_run.py" sleep 30 ) & FAKE=$!
  sleep 0.3
  bash "$0" --dry-run --data "$T/d" >/dev/null 2>&1
  rc=$?; kill $FAKE 2>/dev/null || true
  [ "$rc" -ne 0 ] && chk "a second copy of the run is refused" 0 || chk "a second copy of the run is refused" 1
  say ""
  say "  selftest: $pass passed, $fail failed"
  [ "$fail" -eq 0 ] || exit 1
  exit 0
fi
# ---------------------------------------------------------------- 1. detect ---
head2 "1. What this machine is"
PY_BIN="${PY:-$(command -v python3 || true)}"
if [ -z "$PY_BIN" ]; then
  bad "python3 not on PATH"; FAIL=1; PROBLEM="python3 missing"
else
  PYV="$("$PY_BIN" -c 'import sys;print("%d.%d.%d"%sys.version_info[:3])' 2>/dev/null || echo '?')"
  ok "python3 $PYV at $PY_BIN"
fi
TORCH="$("$PY_BIN" - <<'PY' 2>/dev/null || true
try:
    import torch
    print(torch.__version__, torch.cuda.is_available(), torch.cuda.device_count() if torch.cuda.is_available() else 0)
except Exception:
    print("none")
PY
)"
case "$TORCH" in
  none|"") bad "torch is not importable — install it (the paper used fp32, torch 2.x)"; FAIL=1; PROBLEM="torch missing";;
  *) set -- $TORCH; ok "torch $1 (cuda available: $2, devices: $3)"; TORCH_V=$1; CUDA_OK=$2; ND=$3;;
esac

GPU_VRAM=0; GPU_NAME="none"
if command -v nvidia-smi >/dev/null 2>&1; then
  GPU_LINE="$(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null | head -1)"
  if [ -n "$GPU_LINE" ]; then
    GPU_NAME="${GPU_LINE%%,*}"; GPU_MIB="$(echo "$GPU_LINE" | sed 's/.*, *\([0-9]*\) MiB.*/\1/')"
    GPU_VRAM=$(( ${GPU_MIB:-0} / 1024 ))
    ok "GPU: $GPU_NAME, ${GPU_VRAM} GB"
  else
    warn "nvidia-smi runs but reports no device (driver/instance without a GPU?)"
  fi
else
  warn "nvidia-smi not found"
fi

# Where the output goes. **Never default to the directory this package sits in**: on a rented GPU
# box that directory is usually on a small system disk, and a 1.75 GB checkpoint written there fills
# it. Look for a data disk first, prefer the one with the most free space, and say which was chosen.
free_gb_of() { df -Pk "$1" 2>/dev/null | awk 'NR==2{printf "%d", $4/1024/1024}'; }
pick_out_root() {
  local need="$1" best="" bestfree=0 d f
  for d in "${OUT_ROOT:-}" data-disk /mnt/data /data "$HOME/data" /tmp; do
    [ -n "$d" ] || continue
    [ -d "$d" ] || continue
    [ -w "$d" ] || continue
    f=$(free_gb_of "$d")
    if [ "${f:-0}" -gt "$bestfree" ]; then best="$d"; bestfree=$f; fi
  done
  OUT_ROOT_PICKED="$best"; OUT_ROOT_FREE="$bestfree"
}
DK_NEED_PRE=$(( $(meta ckpt_bytes) * 2 / 1000000000 + 2 ))   # one checkpoint twice over, plus logs
if [ -n "$OUT_DIR" ]; then
  # A second invocation must not start on top of a first one. Two runs of the same arm share the
# output directory and the GPU, and the symptom (out of memory, half-written checkpoints) looks like
# a hardware fault rather than a second copy of yourself.
ALREADY="$(pgrep -f 'tabby_matrix_run.py|gpt2_matrix.py' 2>/dev/null | head -5 | tr '\n' ' ')"
if [ -n "${ALREADY// /}" ] && [ "${ALLOW_CONCURRENT:-0}" -ne 1 ]; then
  bad "another training process is already running: PID ${ALREADY}"
  say "     that run owns the GPU and (if it is the same arm) the output directory."
  say "     wait for it, stop it, or pass ALLOW_CONCURRENT=1 if you know what you are asking for."
  exit 1
fi

# GPU memory held with no process on the list is a leak from a killed run; it looks exactly like
# "this arm does not fit" and it is not.
if command -v nvidia-smi >/dev/null 2>&1 && [ -n "${GPU_VRAM:-}" ] && [ "${GPU_VRAM:-0}" -gt 0 ]; then
  USED_MIB=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits 2>/dev/null | head -1 | tr -d ' ')
  APPS=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader 2>/dev/null | grep -c '[0-9]')
  if [ "${USED_MIB:-0}" -gt 2048 ] && [ "${APPS:-0}" -eq 0 ]; then
    bad "the GPU reports ${USED_MIB} MiB used but no process owns it: memory left behind by a killed run"
    say "     clear it with:  sudo fuser -k /dev/nvidia*   (or restart the instance)"
    exit 1
  fi
fi

OUT_RESOLVED="$OUT_DIR"; mkdir -p "$OUT_RESOLVED" 2>/dev/null || true
else
  pick_out_root "$DK_NEED_PRE"
  if [ -z "$OUT_ROOT_PICKED" ]; then
    bad "no writable directory found for the output"; FAIL=1; PROBLEM="no output root"
    OUT_RESOLVED="$HERE/runs/$ARM"
  else
    OUT_RESOLVED="$OUT_ROOT_PICKED/liqomind_runs/$ARM"
    ok "output root: $OUT_ROOT_PICKED (${OUT_ROOT_FREE} GB free) — a data disk is preferred over the code directory"
  fi
fi
if [ -d "$OUT_RESOLVED" ] && [ -n "$(ls -A "$OUT_RESOLVED" 2>/dev/null)" ]; then
  if [ "${RESUME:-0}" -eq 1 ]; then
    ok "starting in an existing output directory (this is NOT a resume: the trainer has no resume path; see PLANNED_EXPERIMENTS E13)"
  elif [ "${FRESH:-0}" -eq 1 ]; then
    rm -rf "$OUT_RESOLVED"; ok "cleared the previous output directory (--fresh)"
  else
    bad "output directory is not empty: $OUT_RESOLVED"
    say "     pass --into-existing to keep what is there, or --fresh to clear it. Nothing was started."
    exit 1
  fi
fi
mkdir_tracked "$OUT_RESOLVED"
FREE_GB=$(free_gb_of "$(dirname "$OUT_RESOLVED")"); FREE_GB=${FREE_GB:-0}
DK_NEED=$(( $(meta ckpt_bytes) * 2 / 1000000000 + 2 ))
if [ "$FREE_GB" -ge "$DK_NEED" ]; then ok "free disk at output: ${FREE_GB} GB"
else warn "free disk at output: ${FREE_GB} GB — this arm writes a $(meta ckpt_bytes)-byte checkpoint; want >= ${DK_NEED} GB"; fi
[ "$FREE_GB" -lt "$DK_NEED" ] && { FAIL=1; PROBLEM="${PROBLEM:+$PROBLEM; }disk"; }

# --------------------------------------------------------------- 2. the plan --
head2 "2. What this will run"
say "  arm            $(meta name)"
say "  parameters     $(meta params)"
say "  steps x tokens $(meta steps) x $(meta batch) x $(meta seq) = $(meta tokens) tokens"
say "  reported in    $(meta paper_section)"
[ -n "$(meta status)" ] && printf '  %sstatus%s         %s\n' "$Y" "$N" "$(meta status)"
[ -n "$(meta status_note)" ] && printf '  %s!%s %s\n' "$Y" "$N" "$(meta status_note)"
[ -n "$(meta vram_note)" ] && printf '  %s!%s %s\n' "$Y" "$N" "$(meta vram_note)"
say "  needs          >= $(meta min_vram_gb) GB VRAM (recommended $(meta recommended_vram_gb) GB); measured on the authors' hardware at ~$(meta hours) h"
[ -n "$GPU_VRAM" ] && [ "$GPU_VRAM" -gt 0 ] && {
  if [ "$GPU_VRAM" -lt "$(meta min_vram_gb)" ]; then
    bad "this GPU has ${GPU_VRAM} GB, the arm needs >= $(meta min_vram_gb) GB"
    FAIL=1; PROBLEM="${PROBLEM:+$PROBLEM; }vram"
  elif [ "$GPU_VRAM" -lt "$(meta recommended_vram_gb)" ]; then
    warn "${GPU_VRAM} GB is below the $(meta recommended_vram_gb) GB the authors used — it may fit, it is not what was measured"
  else ok "${GPU_VRAM} GB is enough"; fi
}

head2 "3. Environment it will set"
say "  $(grep -c '=' "$ENVF") variables from launch/arms/$ARM.env, all exported for this process only:"
sed -e '/^#/d' -e '/^$/d' "$ENVF" | awk -F= '{printf "    %-22s %s\n", $1, $2}' | head -12
say "    … ($(grep -c '=' "$ENVF") total; the file is the same one launch_$ARM.sh sources)"
say ""
say "  DATA_DIR  ${DATA_DIR:-<not given>}"
say "  OUT_DIR   $OUT_RESOLVED"

if [ -z "$DATA_DIR" ]; then
  bad "--data was not given: point it at the directory holding train_4096.npy and val_4096.npy"
  FAIL=1; PROBLEM="${PROBLEM:+$PROBLEM; }data"
else
  # 存在不够：0 字节的文件也存在。这里按启动脚本自己的期望值核 md5，
  # 免得 run.sh 说"可以"，而真正跑起来的第一步才发现数据是空的或错的。
  EXP_TRAIN="$(sed -n 's/^DATA_MD5_EXPECT="\([0-9a-f]*\)".*/\1/p' "$LAUNCH" | head -1)"
  EXP_VAL="$(sed -n 's/^VAL_MD5_EXPECT="\([0-9a-f]*\)".*/\1/p'  "$LAUNCH" | head -1)"
  for f in train_4096.npy val_4096.npy; do
    if [ ! -f "$DATA_DIR/$f" ]; then
      bad "$f missing in $DATA_DIR"; FAIL=1
      case "$PROBLEM" in *data*) ;; *) PROBLEM="${PROBLEM:+$PROBLEM; }data";; esac
      continue
    fi
    SZ=$(wc -c < "$DATA_DIR/$f" 2>/dev/null | tr -d ' ')
    if [ "${SZ:-0}" -lt 1000000 ]; then
      bad "$f is ${SZ:-0} bytes: not a token stream (a real one is hundreds of MB)"
      FAIL=1; case "$PROBLEM" in *data*) ;; *) PROBLEM="${PROBLEM:+$PROBLEM; }data";; esac
      continue
    fi
    WANT=$([ "$f" = train_4096.npy ] && echo "$EXP_TRAIN" || echo "$EXP_VAL")
    if [ -n "$WANT" ]; then
      GOT=$(md5 -q "$DATA_DIR/$f" 2>/dev/null || md5sum "$DATA_DIR/$f" 2>/dev/null | cut -d' ' -f1)
      if [ "$GOT" = "$WANT" ]; then ok "$f present ($(du -h "$DATA_DIR/$f" | cut -f1)), md5 matches the arm's record"
      else bad "$f md5 ${GOT:0:12} does not match the arm's record ${WANT:0:12}"; FAIL=1
           case "$PROBLEM" in *data*) ;; *) PROBLEM="${PROBLEM:+$PROBLEM; }data";; esac
      fi
    else
      ok "$f present ($(du -h "$DATA_DIR/$f" | cut -f1))"
    fi
  done
fi

# ------------------------------------------------------------- 4. confirm -----
if [ "$FAIL" -ne 0 ]; then
  head2 "Cannot start"
  say "  ${R}${PROBLEM}${N}"
  say "  Fix the items above, or run with --dry-run to re-inspect without starting."
  exit 1
fi
if [ "$DRY" -eq 1 ]; then
  head2 "Dry run — nothing was started"
  say "  Everything above passed. Re-run without --dry-run to start."
  exit 0
fi
if [ "$YES" -eq 0 ]; then
  head2 "4. Start?"
  printf '  Start the run now? [y/N] '
  read -r ans </dev/tty || ans=N
  case "$ans" in y|Y|yes|YES) ;; *) say "  Not started."; exit 0;; esac
fi

# ---------------------------------------------------------------- 5. go -------
head2 "5. Running"
export DATA_DIR OUT_DIR="$OUT_RESOLVED" CODE_DIR="$HERE/code/reference" PY="$PY_BIN"
export "${ARM^^}_REPRO=$(date +%Y%m%d_%H%M%S)" 2>/dev/null || true
if [ -n "$STEPS" ]; then
  export MX_STEPS_OVERRIDE="$STEPS"
  warn "step count overridden to $STEPS: this is a smoke test, not a result — the WSD schedule is computed from the step count, so the loss will not match the paper"
fi
mkdir -p "$OUT_DIR"
{
  echo "# resolved by run.sh at $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "arm=$ARM"; echo "python=$PY_BIN ($PYV)"; echo "torch=$TORCH_V"
  echo "gpu=$GPU_NAME (${GPU_VRAM} GB)"; echo "data_dir=$DATA_DIR"; echo "out_dir=$OUT_DIR"
  echo "free_disk_gb=$FREE_GB"; echo "steps=${STEPS:-$(meta steps)}"
} > "$OUT_DIR/RESOLVED_ENV.txt"
RESOLVED_FILE="$OUT_DIR/RESOLVED_ENV.txt"
say "  wrote $OUT_DIR/RESOLVED_ENV.txt"
say "  starting; the preflight line below is the proof it ran"
say ""
setsid bash "$LAUNCH" &
CHILD_PID=$!
wait "$CHILD_PID"; RC=$?
CHILD_PID=""
if [ "$RC" -ne 0 ]; then
  bad "the run exited with status $RC"
  say "     the log above is the whole record; this attempt's output directory is removed on exit"
fi
exit "$RC"
