#!/usr/bin/env bash
# ============================================================================
#  Four-cell (six-ruler) evaluation of one checkpoint — the tool that fills
#  Appendix F.5 and §4.16 of the paper.
#
#  Usage:
#    bash eval_fourcell.sh <arm-name> <ckpt-path> <out-jsonl>
#
#  Reads two rulers, both protocols, 4,000 rows each, and appends one JSON line
#  per (ruler, protocol) pair. Refuses to run if either ruler's md5 is wrong.
# ============================================================================
set -euo pipefail

ARM="${1:?usage: eval_fourcell.sh <arm> <ckpt> <out.jsonl>}"
CKPT="${2:?}"
OUT="${3:?}"

CODE_DIR="${CODE_DIR:?set CODE_DIR to code/SNAP_V7OPT}"
VAL_DIR="${VAL_DIR:?set VAL_DIR to the directory holding val_big_4096.npy and val_unseen_4096.npy}"
PY="${PY:-python3}"
ROWS="${ROWS:-4000}"

VB="$VAL_DIR/val_big_4096.npy";    VB_MD5=eae966706ea2c19d8f24f4599319bcee
VU="$VAL_DIR/val_unseen_4096.npy"; VU_MD5=4f8c9bd62784652b946404b0aff70e87

[[ -f "$CKPT" ]] || { echo "missing ckpt: $CKPT"; exit 1; }
[[ -f "$VB"   ]] || { echo "missing val_big_4096.npy";    exit 1; }
[[ -f "$VU"   ]] || { echo "missing val_unseen_4096.npy"; exit 1; }
[[ "$(md5sum "$VB" | cut -d' ' -f1)" == "$VB_MD5" ]] || { echo "val_big md5 mismatch";    exit 1; }
[[ "$(md5sum "$VU" | cut -d' ' -f1)" == "$VU_MD5" ]] || { echo "val_unseen md5 mismatch"; exit 1; }

STEP=$(basename "$CKPT" | grep -oE '[0-9]+' | head -1)
echo "[PREFLIGHT] arm=$ARM step=$STEP ckpt_md5=$(md5sum "$CKPT" | cut -d' ' -f1) rows=$ROWS"
: > "$OUT.tmp"

run_pair () {           # $1=ruler tag  $2=val file
  local tag="$1" vf="$2" ce0 ce1
  echo "-- $ARM / $tag / dyn0 --"
  ce0=$($PY -u tabby8_het_train.py --eval_ckpt "$CKPT" --eval_dyn 0 \
        --val_data_path "$vf" --eval_rows "$ROWS" --seq_len 4096 2>&1 \
        | grep -oE 'CE=[0-9.]+' | tail -1 | cut -d= -f2)
  [[ -n "$ce0" ]] || { echo "FAILED: $ARM / $tag / dyn0 produced no CE"; exit 1; }
  echo "-- $ARM / $tag / dyn1 --"
  ce1=$($PY -u tabby8_het_train.py --eval_ckpt "$CKPT" --eval_dyn 1 \
        --val_data_path "$vf" --eval_rows "$ROWS" --seq_len 4096 2>&1 \
        | grep -oE 'CE=[0-9.]+' | tail -1 | cut -d= -f2)
  [[ -n "$ce1" ]] || { echo "FAILED: $ARM / $tag / dyn1 produced no CE"; exit 1; }
  $PY - "$ARM" "$STEP" "$tag" "$ROWS" "$ce0" "$ce1" >> "$OUT.tmp" <<'PY'
import json, sys
arm, step, ruler, rows, ce0, ce1 = sys.argv[1:7]
print(json.dumps({"arm": arm, "step": int(step), "ruler": ruler, "rows": int(rows),
                  "dyn0_ce": float(ce0), "dyn1_ce": float(ce1),
                  "delta": round(float(ce0) - float(ce1), 6)}, ensure_ascii=False))
PY
}

cd "$CODE_DIR"
run_pair R3_big4000  "$VB"
run_pair R4_seg4     "$VU"
mv "$OUT.tmp" "$OUT"
echo "════ $OUT ════"; cat "$OUT"
