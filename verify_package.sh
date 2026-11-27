#!/bin/bash
# 代码包自检：只验证「模型复现包」本身该有的东西，不依赖论文。
# 论文级核验（verify_paper / verify_numbers / verify_csv_vs_paper / language_metrics /
# audit/run_all / word_budget）随稿件发布，不在这条产线里。
set -u
cd "$(dirname "$0")"

OK=0; FAIL=0; SKIP=0
ok() { printf "  %-58s PASS\n" "$1"; OK=$((OK+1)); }
no() { printf "  %-58s FAIL\n" "$1"; FAIL=$((FAIL+1)); }
sk() { printf "  %-58s SKIP\n" "$1"; SKIP=$((SKIP+1)); }

echo "==============================================================="
echo "  LiqoMind 代码包自检"
echo "==============================================================="

echo "== 1. 参考实现：19 个模块 + 等价性记录 =="
n=$(ls code/reference/*.py 2>/dev/null | wc -l | tr -d ' ')
[ "$n" = "19" ] && ok "code/reference 模块数 = 19" || no "code/reference 模块数 = $n（应为 19）"
[ -f code/reference/EQUIVALENCE.md ] && ok "EQUIVALENCE.md 在位" || no "EQUIVALENCE.md 缺失"
h=$(grep -oE "[0-9a-f]{32}" code/reference/EQUIVALENCE.md 2>/dev/null | wc -l | tr -d ' ')
[ "$h" -ge 15 ] && ok "EQUIVALENCE.md 记录的哈希数 = $h（≥15）" || no "EQUIVALENCE.md 哈希数 = $h（应 ≥15）"

echo "== 2. 纯净度：参考实现无注释、无内部流程批注 =="
bad=0
for f in code/reference/*.py; do
  c=$(grep -cE "^\s*#" "$f" 2>/dev/null || echo 0)
  [ "$c" -gt 0 ] && { echo "       $f 有 $c 行注释"; bad=$((bad+1)); }
done
[ "$bad" -eq 0 ] && ok "19 个模块注释行合计 0" || no "$bad 个模块仍带注释"
m=$(grep -lE "\\u8001\\u677f|\\u88c1\\u51b3|\\u4e3b\\u63a7\\u4f4d|/root/|/Volumes/" code/reference/*.py 2>/dev/null | wc -l | tr -d ' ')
[ "$m" -eq 0 ] && ok "no internal-process annotations or absolute machine paths" || no "$m modules carry internal annotations"

echo "== 3. 三个臂的一键发车包 =="
for s in launch_s2_het.sh launch_s1_iso.sh launch_g1_gpt2.sh; do
  [ -f "launch/$s" ] && ok "launch/$s" || no "launch/$s 缺失"
done
[ -f launch/README.md ] && ok "launch/README.md（三包差异说明）" || no "launch/README.md 缺失"

echo "== 3b. 一键环境检测 =="
[ -f doctor.sh ] && ok "doctor.sh" || no "doctor.sh 缺失"
[ -x doctor.sh ] && ok "doctor.sh 可执行" || no "doctor.sh 无执行位"
bash -n doctor.sh 2>/dev/null && ok "doctor.sh 语法" || no "doctor.sh 语法错误"
grep -q "ENVIRONMENT_REPORT.md" doctor.sh && ok "doctor.sh 写 ENVIRONMENT_REPORT.md" || no "报告文件名未约定"

echo "== 4. 结果表：论文印出的每张表都有 CSV =="
c=$(ls results/*.csv results/*.jsonl 2>/dev/null | wc -l | tr -d ' ')
[ "$c" -ge 12 ] && ok "results/ 文件数 = $c（≥12）" || no "results/ 文件数 = $c（应 ≥12）"
[ -f results/README.md ] && ok "results/README.md（文件→章节映射）" || no "results/README.md 缺失"

echo "== 5. 数据规格（不含语料，语料在数据集发布） =="
[ -f data/README.md ] && ok "data/README.md（重建方法与打包约定）" || no "data/README.md 缺失"
[ -f data/checksums.txt ] && ok "data/checksums.txt" || no "data/checksums.txt 缺失"

echo "== 6. 文档三件 =="
for d in docs/PROTOCOL.md docs/REPRODUCIBILITY.md docs/FAQ.md; do
  [ -f "$d" ] && ok "$d" || no "$d 缺失"
done

echo "== 7. 仓库不该包含的东西 =="
[ -d paper ] && no "paper/ 仍在（论文归 arXiv）" || ok "无 paper/"
[ -d hf_upload ] && no "hf_upload/ 仍在（数据归 HF）" || ok "无 hf_upload/"
big=$(find . -type f -size +100M 2>/dev/null | wc -l | tr -d ' ')
[ "$big" -eq 0 ] && ok "无 >100 MB 文件（GitHub 单文件上限）" || no "$big 个文件 >100 MB"

echo "== 8. 模拟脚本可运行 =="
python3 code/collapse_sim/sim20_top3_shares.py >/dev/null 2>&1 && ok "sim20_top3_shares.py" || no "sim20_top3_shares.py"
python3 code/collapse_sim/prior_envelope.py >/dev/null 2>&1 && ok "prior_envelope.py" || no "prior_envelope.py"

echo
echo "==============================================================="
printf "  PASS %d   FAIL %d   SKIP %d\n" "$OK" "$FAIL" "$SKIP"
if [ "$FAIL" -eq 0 ]; then
  echo "  PACKAGE ACCEPTANCE PASS"
  exit 0
else
  echo "  $FAIL GATE(S) FAILED"
  exit 1
fi
