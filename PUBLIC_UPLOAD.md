# 公开发布清单：顶级论文公开什么，我们公开什么

两份汇总。第一份是从顶级会议/开源模型发布里查到的"应该公开什么"；第二份是我们两个包现在的实际状态。

---

# 一、顶级论文公开什么（查到的标准）

来源：[NeurIPS 代码与数据提交政策](https://neurips.cc/public/guides/CodeSubmissionPolicy)、
[NeurIPS 2025 数据集与基准 FAQ](https://neurips.cc/Conferences/2025/DatasetsBenchmarks-FAQ)、
[OLMo（AI2，"真正开放"的标杆）](https://arxiv.org/html/2402.00838)、
[OLMo 2](https://export.arxiv.org/abs/2501.00656v1)、
[Mamba 参考实现](https://archestack.com/best-of-ai/projects/mamba/)、
[可复现性评分表研究（ACM REP）](https://dl.acm.org/doi/full/10.1145/3820002.3828584)。

| # | 项 | 顶级发布怎么做 | 为什么 |
|--:|:--|:--|:--|
| 1 | 权重 | HuggingFace / Zenodo 公开，带 md5 清单 | 没有权重，"可复现"只剩"可信我" |
| 2 | 训练代码 | 完整训练器，公开仓库 | 架构主张的载体 |
| 3 | 每次运行的配置 | 每臂一份 config（或一条 `[CALIBER-JSON]` 式记录） | 复现的最小充分条件 |
| 4 | 数据配方 + 校验和 | 能发数据就发；不能发就给可重建的配方 + md5 | OLMo 连语料（Dolma）都发 |
| 5 | 训练日志 | 全量（OLMo 把 W&B 全上交） | 曲线本身就是证据 |
| 6 | 检查点 | 至少最终，最好中途 | 让"从权重复核"成为可能 |
| 7 | 评测代码 + 评测数据配方 | 参考实现，路径可配置 | 数字怎么来的 |
| 8 | 算力账 | GPU-时/天，按实验分项 | 审稿人第一个问的 |
| 9 | Model Card | 用途、限制、不该用来做什么 | Llama/OLMo 的标准件 |
| 10 | 复现声明 | 论文里一节，逐项指到文件 | 不是"代码已开源"一句话 |
| 11 | 一条命令 | Mamba 式的参考入口 | 让人真的跑得起来 |

评分表研究给的判据是"可检视(inspectable)"：至少四项条件成立。OLMo 是满配。

---

# 二、我们两个包现在公开什么

三态：shipped（包内可跑）/ archive（在 NAS，需下载）/ absent（没有）

## 实证篇 LIQOMIND

| # | 项 | 状态 | 位置 / 缺口 |
|--:|:--|:--|:--|
| 1 | 权重 | archive | huggingface.co/datasets/ShuhaoLou/liqomind（747/649/747/622 MB + `MD5SUMS`）；`G1_dense_124M.pt` 标着 "in transit" |
| 2 | 训练代码 | shipped | `code/SNAP_V7OPT/`，10 个模块，4,329 行注释 |
| 3 | 每臂配置 | shipped | `launch/launch_*.sh` 的 `TABBY_*` 段 + 各臂日志的 `[CALIBER-JSON]` 行 |
| 4 | 数据配方 + 校验和 | shipped | `data/README.md` + `data/checksums.txt`（不重发语料，给可重建配方）|
| 5 | 训练日志 | shipped | `results/arm_logs/`，S2 一条 1,831 行 |
| 6 | 中途检查点 | absent | 每臂只存了最终步 |
| 7 | 评测代码 | shipped（本次改成可配置路径） | `code/eval/` 5 个脚本 + `mkwt2.sh` |
| 8 | 算力账 | shipped | 论文 §6.4，86.5 GPU-天分项 |
| 9 | Model Card | shipped（本次新增） | `MODEL_CARD.md` |
| 10 | 复现声明 | shipped（本次新增） | `REPRODUCIBILITY.md`，11 项逐条 |
| 11 | 一条命令 | shipped（本次新增） | `verify-numbers.sh`（核数）/ `replicate-eval.sh`（从权重复核）/ `launch/`（重训）|

⇒ 11 项里：shipped 8 项、archive 1 项、absent 1 项（第 6），第 1 项取决于权重是否公开。

## 理论篇 LER

理论论文的公开问法不同：不是"权重在哪"，而是"每条断言的论证在哪"。

| # | 项 | 状态 | 位置 |
|--:|:--|:--|:--|
| 1 | 被推迟的证明 | shipped | §3.2 / §4.3 / §5.1 + `proofs/` |
| 2 | 19 条断言的认知地位 | shipped | §9 + 附录 F（proved/bounded/measured/argued + [a]/[b]/[c]）|
| 3 | 数值核验 | shipped | `verify/verify_theory.py` + `bash reproduce.sh` |
| 4 | 训练代码与权重 | 在实证包（不重复发布）| 明确指向姊妹篇 |
| 5 | 形式化 | absent，且不声称 | 无 Lean/Coq |

---

# 三、还缺的两件事

## ① 权重要不要公开（决定第 1 项是 shipped 还是 archive）

```
现在：内网 NAS，陌生审稿人拿不到 ⇒ 第十一项脚本给了他也用不了
选择：HuggingFace / Zenodo / 保持 NAS + 包内放 MD5SUMS 与下载说明
```

## ② 「实现代价与开关」没写（代码里有，论文里没有；旧编号 §3.8，现并入 §3.5 与附录 F.2）

```
代码注释里记着一条会误导复现的事实：
  torch.compile 编译预算耗尽后静默退回 eager，速度掉到约 1/4，且不报错
⇒ 已在 REPRODUCIBILITY.md 写清：健康态应落在 0.6–0.9 步/s
   （归档那次：27,636 步 / 33,249 s = 0.831 步/s）
⇒ 但论文正文里仍无这一节
```

---

# 四、一句话总结

> 顶级发布是"权重 + 代码 + 配置 + 数据配方 + 日志 + 检查点 + 评测 + 算力账 + 卡片 + 声明 + 一条命令"。
> 我们 11 项里 8 项已 shipped，缺的是：权重公开与否（1 项）、中途检查点（1 项），以及论文正文那一节实现代价。
