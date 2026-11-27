#!/usr/bin/env bash
# ============================================================================
#  LIQOMIND · one-click launch — S2 (het, 1 epoch, 452.8M tokens, seed 42)
#  This is the arm whose terminal CE (3.6882812) is the paper's 1-epoch anchor.
#  Reported in: MAIN_PAPER §4.2, §4.15.5, Appendix F.5
# ============================================================================
set -euo pipefail

# ---- 0. paths (edit to your checkout) --------------------------------------
CODE_DIR="${CODE_DIR:?set CODE_DIR to the code/reference directory of this package}"
DATA_DIR="${DATA_DIR:?set DATA_DIR to the directory holding train_4096.npy and val_4096.npy}"
OUT_DIR="${OUT_DIR:?set OUT_DIR to a writable directory}/${S2_HET_V38_REPRO:-S2_het}"
PY="${PY:-python3}"

# ---- 1. data checksums (see data/checksums.txt) ---------------------------
DATA_MD5_EXPECT="4b91a25d66ac7d0aba6306d145704e78"   # train_4096.npy, 110,546 rows
VAL_MD5_EXPECT="cbb6010471a466827ed718b2b0bc0419"    # val_4096.npy,    4,000 rows

# ---- 2. the arm's environment, verbatim (45 vars) -------------------------
#   Anything not listed here is left at the trainer default.
export TABBY_CHUNK=256           TABBY_COMPILE=0        TABBY_DYNEXP=1
export TABBY_EC_THRESH=45.0      TABBY_EXCONV_CKPT=1    TABBY_FFN_H=376
export TABBY_FREECACHE=0         TABBY_FUSECE=0         TABBY_GEN5=1
export TABBY_GEN5_BIAS=1.5       TABBY_GEN5_FAST=1      TABBY_GRADCKPT=1
export TABBY_HET_CAP=1.0         TABBY_HET_CONV=1       TABBY_HET_CONV_HW=500
export TABBY_HET_CONV_K=2        TABBY_HET_MINCAP=0     TABBY_HET_RET=1
export TABBY_HET_RET_HW=64       TABBY_IPRREUSE=1       TABBY_LAST40=0
export TABBY_LIB=0               TABBY_LOCALWIN=512     TABBY_LOCK_K=8
export TABBY_MEM_CLASS=memts     TABBY_MEM_LEVELS=3     TABBY_MEM_NC=16
export TABBY_MEM_NOGRAD=0        TABBY_MEM_ON=1         TABBY_MEM_OUTSIDE_CKPT=1
export TABBY_MEM_P=8             TABBY_NOF6HOOK=1       TABBY_NOITEM=0
export TABBY_NU_W=384,0,0,725,0  TABBY_READ=mem+win     TABBY_RET_EPSMAX=0.05
export TABBY_ROUTEP=0            TABBY_SCALE_MODE=n_free TABBY_STU_INPOOL=1
export TABBY_STU_WD=1.0          TABBY_TOPK=3           TABBY_WIN_BACKEND=fused
export TABBY_WIN_DA=384          TABBY_WKMASK=1         TABBY_WSTU_OFF=1


# ---- 2b. the runner reads MX_* only; it has no argument parser ------------------
#   Passing --arm/--pool/--steps on the command line does nothing: tabby_matrix_run.py
#   takes every setting from the environment. These exports are the launch.
export MX_ARM=A2
export MX_POOL=het5
export MX_SEQ=4096
export MX_BATCH=4
export MX_STEPS=27636
export MX_LAYERS=12
export MX_DIM=768
export MX_HEADS=12
export MX_PEAK=3e-4
export MX_ETA_MIN=1e-5
export MX_WARM_TOKENS=1024000
export MX_DECAY_FRAC=0.1
export MX_WD=0.1
export MX_CLIP=1.0
export MX_SEED=42


# ---- 2c. the arm environment lives in one file, sourced here and read by run.sh ----
ARM_ENV_FILE="${ARM_ENV_FILE:-$(dirname "${BASH_SOURCE[0]}")/arms/s2_het.env}"
if [ -f "$ARM_ENV_FILE" ]; then
  set -a; . "$ARM_ENV_FILE"; set +a
fi

# ---- 3. preflight (refuses to start on a mismatch) ------------------------
[[ -f "$DATA_DIR/train_4096.npy" ]] || { echo "missing train_4096.npy in $DATA_DIR"; exit 1; }
[[ -f "$DATA_DIR/val_4096.npy"   ]] || { echo "missing val_4096.npy in $DATA_DIR";   exit 1; }
TRAIN_MD5=$(md5sum "$DATA_DIR/train_4096.npy" | cut -d' ' -f1)
VAL_MD5=$(md5sum   "$DATA_DIR/val_4096.npy"   | cut -d' ' -f1)
[[ "$TRAIN_MD5" == "$DATA_MD5_EXPECT" ]] || { echo "train md5 mismatch: $TRAIN_MD5"; exit 1; }
[[ "$VAL_MD5"   == "$VAL_MD5_EXPECT"   ]] || { echo "val md5 mismatch: $VAL_MD5";     exit 1; }
# the runner resolves train_{MX_SEQ}.npy and val_{MX_SEQ}.npy under MX_DATA_DIR;
# --data/--val are passed for the record, not read by it.
# a smoke test overrides the step count AFTER the arm environment is sourced, otherwise the
# environment file (which is the source of truth for a real run) would put it back.
[ -n "${MX_STEPS_OVERRIDE:-}" ] && export MX_STEPS="$MX_STEPS_OVERRIDE"
export MX_DATA_DIR="$DATA_DIR"
mkdir -p "$OUT_DIR"
export MX_OUT="$OUT_DIR"
echo "[PREFLIGHT] train_md5=$TRAIN_MD5 val_md5=$VAL_MD5 rows=110546 steps=27636"

# ---- 4. launch ------------------------------------------------------------
cd "$CODE_DIR"
$PY -u tabby_matrix_run.py \
  --data "$DATA_DIR/train_4096.npy" \
  --val  "$DATA_DIR/val_4096.npy" \
  --out  "$OUT_DIR" \
  --arm A2 --pool het5 --layers 12 --dim 768 --heads 12 \
  --seq 4096 --batch 4 --steps 27636 \
  --schedule WSD --peak 3e-4 --eta-min 1e-5 \
  --warm-tokens 1024000 --decay-frac 0.1 \
  --wd 0.1 --clip 1.0 --seed 42 --compile 0 \
  2>&1 | tee "$OUT_DIR/train.log"

# ---- 5. what you should see ----------------------------------------------
#   terminal eval CE (prefix-free, 4,000 rows)  ~ 3.6883
#   log ends with  [TABBY-MATRIX-A2-4096-DONE] elapsed=<s>
#   Under the native 4,608 protocol the same checkpoint reads 3.6318
#   (protocol cost 0.0565; see docs/PROTOCOL.md and paper §4.15.5)
