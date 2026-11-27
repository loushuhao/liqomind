#!/usr/bin/env bash
# LiqoMind — one command that answers "can this machine reproduce anything, and what exactly can it do?"
#
#   bash doctor.sh              detect, print a verdict, and write ENVIRONMENT_REPORT.md
#   bash doctor.sh --quiet      write the report only, print the one-line verdict
#   bash doctor.sh --data DIR   also check a data directory against data/checksums.txt
#   bash doctor.sh --ckpt F.pt  also check a downloaded checkpoint
#
# Exit status is 0 whenever the report was produced, including on a machine that can only run
# the standard-library gates. A non-zero status means the reporter itself could not run.
#
# Nothing here downloads, installs, trains, or writes outside the report file.
set -u

QUIET=0
DATA_DIR=""
CKPT=""
OUT="ENVIRONMENT_REPORT.md"

while [ $# -gt 0 ]; do
  case "$1" in
    --quiet) QUIET=1; shift ;;
    --data)  DATA_DIR="${2:-}"; shift 2 ;;
    --ckpt)  CKPT="${2:-}"; shift 2 ;;
    --out)   OUT="${2:-ENVIRONMENT_REPORT.md}"; shift 2 ;;
    -h|--help) sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown argument: $1 (try --help)" >&2; exit 2 ;;
  esac
done

HERE="$(cd "$(dirname "$0")" && pwd)"
STAMP="$(date -u '+%Y-%m-%d %H:%M:%S UTC')"

say() { [ "$QUIET" -eq 1 ] || printf '%s\n' "$*"; }

# ---------------------------------------------------------------- probes
# Each probe writes a value and never fails the script.

probe_os() {
  if [ "$(uname -s 2>/dev/null)" = "Darwin" ]; then
    printf 'macOS %s (%s)' "$(sw_vers -productVersion 2>/dev/null)" "$(uname -m)"
  else
    printf '%s %s (%s)' "$(uname -s 2>/dev/null)" "$(uname -r 2>/dev/null)" "$(uname -m)"
  fi
}

probe_python() {
  command -v python3 >/dev/null 2>&1 || { printf 'absent'; return; }
  python3 -c 'import sys;print("%d.%d.%d"%sys.version_info[:3])' 2>/dev/null || printf 'present, version unreadable'
}

probe_torch() {
  command -v python3 >/dev/null 2>&1 || { printf 'absent (no python3)'; return; }
  python3 - <<'PY' 2>/dev/null || printf 'absent'
try:
    import torch
    cuda = ""
    try:
        cuda = ", cuda available: %s" % torch.cuda.is_available()
    except Exception:
        cuda = ", cuda state unreadable"
    print("%s%s" % (torch.__version__, cuda))
except Exception:
    print("absent")
PY
}

probe_numpy() {
  command -v python3 >/dev/null 2>&1 || { printf 'absent'; return; }
  python3 -c 'import numpy;print(numpy.__version__)' 2>/dev/null || printf 'absent'
}

probe_gpus() {
  if command -v nvidia-smi >/dev/null 2>&1; then
    nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null \
      | awk -F', ' '{printf "%s (%s)\n", $1, $2}' | sed 's/^/    /' || printf '    nvidia-smi present but reported nothing'
  else
    printf '    no nvidia-smi on PATH'
    if [ "$(uname -s 2>/dev/null)" = "Darwin" ]; then
      printf ' (Apple GPU; not usable by the PyTorch-CUDA path this package trains with)'
    fi
    printf '\n'
  fi
}

probe_mem() {
  if [ -r /proc/meminfo ]; then
    awk '/MemTotal/{printf "%.1f GB", $2/1048576}' /proc/meminfo
  elif command -v sysctl >/dev/null 2>&1; then
    b="$(sysctl -n hw.memsize 2>/dev/null || echo 0)"
    [ "$b" -gt 0 ] 2>/dev/null && awk -v b="$b" 'BEGIN{printf "%.1f GB", b/1073741824}' || printf 'unreadable'
  else
    printf 'unreadable'
  fi
}

probe_disk() {
  df -Pk . 2>/dev/null | awk 'NR==2{printf "%.1f GB free", $4/1048576}' || printf 'unreadable'
}

probe_cores() {
  if command -v nproc >/dev/null 2>&1; then nproc
  elif command -v sysctl >/dev/null 2>&1; then sysctl -n hw.ncpu 2>/dev/null || echo unreadable
  else echo unreadable; fi
}

# ---------------------------------------------------------------- capability tiers
# Three tiers, in the order a reader meets them. A machine in any tier has a complete,
# non-blocking path through the release.

TIER_A="standard-library gates"     # python3 only
TIER_B="evaluation and checkpoint checks"  # + numpy, torch
TIER_C="training and retraining"     # + a CUDA GPU with enough VRAM

PY_VER="$(probe_python)"
TORCH="$(probe_torch)"
NUMPY="$(probe_numpy)"

have_py=0;  [ "$PY_VER" != "absent" ] && have_py=1
have_np=0;  [ "$NUMPY" != "absent" ] && have_np=1
have_torch=0; case "$TORCH" in absent*) ;; *) have_torch=1 ;; esac

# ---------------------------------------------------------------- the gates, actually run
say "LiqoMind — environment report"
say "  host     : $(probe_os)"
say "  python3  : $PY_VER"
say "  torch    : $TORCH"
say "  numpy    : $NUMPY"
say "  memory   : $(probe_mem)"
say "  disk     : $(probe_disk) at $(pwd)"
say "  CPUs     : $(probe_cores)"
say "  GPUs     :"
probe_gpus | sed 's/^/  /'

# ---------------------------------------------------------------- run the gates that this machine can run
say ""
say "Running the gates this machine can run …"

PASS_N=0; FAIL_N=0; SKIP_N=0
GATE_ROWS=""

run_gate() {  # label, needs(0=none), shell command
  label="$1"; needs="$2"; cmd="$3"
  if [ "$needs" -eq 1 ] && [ "$have_torch" -eq 0 ]; then
    GATE_ROWS="$GATE_ROWS| $label | SKIP | torch not installed |"$'\n'
    SKIP_N=$((SKIP_N+1)); return
  fi
  out="$(cd "$HERE" && eval "$cmd" 2>&1)"; rc=$?
  last="$(printf '%s' "$out" | grep -v '^[[:space:]]*$' | tail -1 | cut -c1-90)"
  if [ "$rc" -eq 0 ]; then
    GATE_ROWS="$GATE_ROWS| $label | PASS | $last |"$'\n'
    PASS_N=$((PASS_N+1))
  else
    GATE_ROWS="$GATE_ROWS| $label | FAIL | $last |"$'\n'
    FAIL_N=$((FAIL_N+1))
  fi
}

run_gate "verify_package.sh (package alone)" 0 "bash verify_package.sh"
run_gate "load_check.py --help (reporting path)" 0 "python3 verify/load_check.py --help"
run_gate "verify-numbers.sh (paper gates SKIP here)" 0 "bash verify-numbers.sh"

if [ -n "$DATA_DIR" ] && [ -d "$DATA_DIR" ]; then
  run_gate "data directory vs data/checksums.txt" 0 "python3 - '$DATA_DIR' <<'PY'
import hashlib,io,os,sys
d=sys.argv[1]; man=os.path.join('data','checksums.txt')
ok=bad=miss=0
for line in io.open(man,encoding='utf-8'):
    line=line.strip()
    if not line or line.startswith('#'): continue
    parts=line.split()
    if len(parts)<2: continue
    rel=parts[0].lstrip('*').lstrip('./')
    h=next((x for x in reversed(parts) if len(x)==32 and all(c in '0123456789abcdef' for c in x)), None)
    if h is None: continue
    p=os.path.join(d,os.path.basename(rel))
    if not os.path.exists(p): miss+=1; continue
    if hashlib.md5(open(p,'rb').read()).hexdigest()==h: ok+=1
    else: bad+=1
print('%d match, %d mismatch, %d absent' % (ok,bad,miss))
sys.exit(0 if bad==0 else 1)
PY"
fi

if [ -n "$CKPT" ] && [ -f "$CKPT" ]; then
  run_gate "load_check.py on $(basename "$CKPT")" 0 "python3 verify/load_check.py --ckpt '$CKPT'"
fi

# ---------------------------------------------------------------- verdict
verdict_tier="C"
[ "$have_torch" -eq 0 ] && verdict_tier="A"
[ "$have_py" -eq 0 ] && verdict_tier="none"

case "$verdict_tier" in
  A) WAY="**Tier A — ${TIER_A}.** This machine has python3 but no torch. Every standard-library gate runs: \`verify_package.sh\`, the arithmetic checks in \`verify/\`, and the file-level part of \`load_check.py\`. Training, scoring, and the tensor checks in \`load_check.py\` will report SKIP. To reach Tier B: \`python3 -m pip install -r requirements.txt\`." ;;
  C) WAY="**Tier C — ${TIER_C}.** torch is present. Everything except a full retrain runs here; check GPU VRAM against the arm's \`launch/arms/<arm>.meta\` before starting one." ;;
  *) WAY="**No tier — python3 is missing.** Install python3 3.8 or newer; every gate in this package is standard-library-only, so nothing else is required for Tier A." ;;
esac

say ""
say "Gates run: $PASS_N pass, $FAIL_N fail, $SKIP_N skip"
say "Verdict  : Tier $verdict_tier"

# ---------------------------------------------------------------- report file
{
  printf '# Environment report\n\n'
  printf 'Generated %s by `bash doctor.sh`.\n\n' "$STAMP"
  printf '## This machine\n\n'
  printf '| | |\n|:--|:--|\n'
  printf '| host | %s |\n' "$(probe_os)"
  printf '| python3 | %s |\n' "$PY_VER"
  printf '| torch | %s |\n' "$TORCH"
  printf '| numpy | %s |\n' "$NUMPY"
  printf '| memory | %s |\n' "$(probe_mem)"
  printf '| disk at the working directory | %s |\n' "$(probe_disk)"
  printf '| CPUs | %s |\n' "$(probe_cores)"
  printf '\n### GPUs\n\n```\n'
  probe_gpus
  printf '```\n\n'
  printf '## What this machine can run\n\n%s\n\n' "$WAY"
  printf '## Gates\n\n| gate | result | detail |\n|:--|:--|:--|\n'
  printf '%s' "$GATE_ROWS"
  printf '\n## What each tier means\n\n'
  printf '| tier | needs | what runs |\n|:--|:--|:--|\n'
  printf '| **A** | python3 (3.8+) | `verify_package.sh`; the arithmetic and structure gates under `verify/`; the file-level part of `load_check.py`. No GPU, no data, no manuscript. |\n'
  printf '| **B** | + numpy, torch | the above, plus `load_check.py`'"'"'s tensor checks and any scoring that reads a checkpoint. Still no GPU required for the file-level checks. |\n'
  printf '| **C** | + a CUDA GPU with the arm'"'"'s VRAM | the above, plus `launch/launch_s2_het.sh`, `launch_s1_iso.sh`, `launch_g1_gpt2.sh`. Check `launch/arms/<arm>.meta` before starting. |\n'
  printf '\n## Notes on what this package promises\n\n'
  printf -- '- **The standard-library gates never need torch.** If you are on Tier A, nothing in `verify/` fails because torch is absent; it reports SKIP where torch is genuinely required.\n'
  printf -- '- **Only three arms are offered as runnable here**: `S2`, `S1`, `G1`, through `launch/`. Their readings reproduce from the data in the dataset release. The other arms'"'"' readings verify against the shipped CSV and logs, not by re-running.\n'
  printf -- '- **No download happens in this script.** Data comes from `huggingface.co/datasets/ShuhaoLou/liqomind`; checkpoints from the same release.\n'
  printf -- '- **This report writes nothing else.** One file, named `%s`, in the working directory.\n' "$OUT"
} > "$OUT" 2>/dev/null || { echo "could not write $OUT" >&2; exit 3; }

say ""
say "Report written to $(pwd)/$OUT"
[ "$FAIL_N" -gt 0 ] && say "($FAIL_N gate(s) reported FAIL above; read the detail column before treating them as blockers.)"
exit 0
