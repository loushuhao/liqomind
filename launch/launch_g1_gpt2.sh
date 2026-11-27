#!/usr/bin/env bash
# ============================================================================
#  LIQOMIND · one-click launch — G1 (dense GPT-2 control, 1 epoch, seed 42)
#  The matched dense control: same depth (12), same width (768), same 124.4M
#  parameters (ffn_h chosen to land on the same count), same tokens, same WSD.
#  Reported in: MAIN_PAPER §4.3 (het vs gpt2), §4.15 (carry-over control)
# ============================================================================
set -euo pipefail

CODE_DIR="${CODE_DIR:?set CODE_DIR to the code/reference directory of this package}"
DATA_DIR="${DATA_DIR:?set DATA_DIR to the directory holding train_4096.npy and val_4096.npy}"
OUT_DIR="${OUT_DIR:?set OUT_DIR to a writable directory}/${G1_C4_s42_REPRO:-G1_gpt2}"
PY="${PY:-python3}"

DATA_MD5_EXPECT="4b91a25d66ac7d0aba6306d145704e78"
VAL_MD5_EXPECT="cbb6010471a466827ed718b2b0bc0419"

# ---- the arm's configuration ---------------------------------------------
#  This trainer takes no TABBY_* env: the architecture is fully specified by
#  flags. ffn_h=3115 is not arbitrary — it is the value that makes the dense
#  model land on 124,446,468 parameters, i.e. 0.0054% above OpenAI GPT-2's
#  124,439,808, so that "matched parameters" is a measurement and not a claim.
#  --rope retires wpe and switches absolute positions to rotary embeddings.
FFN_H=3115
PARAMS_EXPECT=124446468

[[ -f "$DATA_DIR/train_4096.npy" ]] || { echo "missing train_4096.npy"; exit 1; }
[[ -f "$DATA_DIR/val_4096.npy"   ]] || { echo "missing val_4096.npy";   exit 1; }
# PARAMS_EXPECT was declared but never checked. Check it against the count the
# trainer itself reports -- do NOT re-derive it here: the parameter formula depends on
# details of this codebase's block (it is not 4d^2 + 2*d*ffn + embeddings, and an
# earlier attempt to hard-code that guess produced 127.5M against a true 124.4M).
echo "[PREFLIGHT] ffn_h=$FFN_H params_expect=$PARAMS_EXPECT"
echo "[PREFLIGHT] the trainer prints its own parameter count on start-up; compare it"
echo "[PREFLIGHT] against $PARAMS_EXPECT before letting the run continue."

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
export MX_OUT="$OUT_DIR"   # the runner writes its traces and checkpoints here
mkdir -p "$OUT_DIR"
echo "[PREFLIGHT] train_md5=$TRAIN_MD5 val_md5=$VAL_MD5 rows=110546 steps=27636 ffn_h=$FFN_H rope=1"

# ---- the arm environment lives in one file, sourced here and read by run.sh ----
ARM_ENV_FILE="${ARM_ENV_FILE:-$(dirname "${BASH_SOURCE[0]}")/arms/g1_gpt2.env}"
if [ -f "$ARM_ENV_FILE" ]; then set -a; . "$ARM_ENV_FILE"; set +a; fi

cd "$CODE_DIR"
$PY -u gpt2_matrix.py \
  --data "$DATA_DIR/train_4096.npy" \
  --val  "$DATA_DIR/val_4096.npy" \
  --out  "$OUT_DIR" \
  --layers 12 --dim 768 --heads 12 --ffn-h "$FFN_H" \
  --seq 4096 --batch 4 --steps "${MX_STEPS:-27636}" \
  --peak 3e-4 --eta-min 1e-5 \
  --warm-tokens 1024000 --decay-frac 0.1 \
  --wd 0.1 --clip 1.0 --seed 42 --rope \
  2>&1 | tee "$OUT_DIR/train.log"

# ---- what you should see -------------------------------------------------
#   [CONFIG-ENV] model=gpt2-public-config params=124446468 ...
#   [POSMODE] ROPE; wpe retired; FFN h = 3115 (ffn_ratio=4.055990)
#   terminal eval CE (prefix-free)  ~ 3.9741
#   log ends with  [DONE] G1_700  ckpt=... md5=...
#
#   NOTE: this arm has no carry-over by construction, so its prefix-free and
#   prefix-restored readings differ by +0.011 (it is not helped by a prefix it
#   never had). See docs/PROTOCOL.md.

# ---- 2b. the runner reads MX_* only; it has no argument parser ------------------
#   Passing --arm/--pool/--steps on the command line does nothing: tabby_matrix_run.py
#   takes every setting from the environment. These exports are the launch.
export MX_ARM=A2
export MX_POOL=dense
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

