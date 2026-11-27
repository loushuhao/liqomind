#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# replicate-eval.sh --- re-derive a §4.10 exam number from a checkpoint.
#
#   bash replicate-eval.sh --ckpt liqomind_S2_het_124M.pt
#   bash replicate-eval.sh --ckpt X.pt --exam blimp --blimp-dir /path/to/blimp
#
# This is the reproduction step that needs no corpus and no training: download a
# released checkpoint, score it on the same exams, and compare with the number the
# paper prints. It needs one GPU and torch.
#
# The checkpoints are NOT in this package. They are on the shared NAS described in
# RELEASE_ASSETS.md, or obtainable from the authors; their md5s are recorded in
# results/eval_carm/blimp67/SOURCE.md.
# ---------------------------------------------------------------------------
set -u
cd "$(dirname "$0")"
CKPT=""; EXAM="all"; BLIMP=""
while [ $# -gt 0 ]; do
  case "$1" in
    --ckpt) CKPT="$2"; shift 2;;
    --exam) EXAM="$2"; shift 2;;
    --blimp-dir) BLIMP="$2"; shift 2;;
    -h|--help) sed -n '2,16p' "$0"; exit 0;;
    *) echo "unknown argument: $1"; exit 2;;
  esac
done

if [ -z "$CKPT" ]; then
  echo "  --ckpt is required. The released checkpoints are:"
  echo
  sed -n '/liqomind_.*\.pt/p' RELEASE_ASSETS.md | sed 's/^/    /' | head -8
  echo
  echo "  Their md5s are in results/eval_carm/blimp67/SOURCE.md."
  exit 2
fi
[ -f "$CKPT" ] || { echo "  no such checkpoint: $CKPT"; exit 2; }

python3 -c "import torch" 2>/dev/null || {
  echo "  torch is required for this step (pip install -r requirements.txt)"; exit 2; }

echo "=============================================================="
echo "  Re-deriving an exam from $CKPT"
echo "=============================================================="
echo
echo "  What the paper prints, so you can compare when it finishes:"
echo "    BLiMP macro-accuracy, prefix-adapted   R+A 0.7828 ｜ R+C 0.7771 ｜ R+B 0.7644"
echo "    BLiMP macro-accuracy, standard         C_HET_NOPREFIX 0.7602 ｜ dense 0.7142"
echo "    PTB terminal CE (dyn0)                 R+0 4.170993 ｜ R+A 4.149482"
echo "    WikiText-2 terminal CE (dyn0)          R+0 4.250964 ｜ R+A 4.220951"
echo
if [ -z "$BLIMP" ]; then
  echo "  BLiMP's own data is not redistributed here. Pass --blimp-dir pointing at your"
  echo "  copy of the benchmark (the parquet files from its public release), or run with"
  echo "  --exam ptb (or --exam wt2), which need only public test text."
  echo
  [ "$EXAM" = "all" ] && { echo "  stopping: --exam all needs --blimp-dir"; exit 2; }
fi

export CKPT
export MODEL_DIR="$PWD/code/SNAP_V7OPT"
export BLIMP_DIR="$BLIMP"
export OUT="$PWD/results/replicated"
mkdir -p "$OUT"

case "$EXAM" in
  blimp) python3 code/eval/blimp.py --ckpt "$CKPT" --model-dir "$MODEL_DIR" \
                                    --blimp-dir "$BLIMP_DIR" --out "$OUT" ;;
  all)   python3 code/eval/blimp.py --ckpt "$CKPT" --model-dir "$MODEL_DIR" \
                                    --blimp-dir "$BLIMP_DIR" --out "$OUT" ;;
  *)     echo "  --exam $EXAM: use the arm's own evaluation script under code/eval/"
         echo "  (ptb and wt2 are scored by the same harness the arms used; see code/eval/README.md)" ;;
esac
