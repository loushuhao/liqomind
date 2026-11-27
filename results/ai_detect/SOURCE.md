# AI 检测自检的产物

对本仓四份稿件（实证篇中英、理论篇中英）跑困惑度类 AI 文本检测的记录。
方法依据 `v5000/AUDIT_20261123_图书馆成品校对/方法论_AI文本检测_20261123.md`。

脚本：`code/build/ai_detect.py`。

## 文件

| 文件 | 内容 |
|:--|:--|
| `calibration.json` | 方向校准：GPT-2 自生成 4 段 vs 2021 年 arXiv 人类正文 7 篇，两边的 `d` 与方向判定 |
| `control_A_pre2022.json` | 人类基准组 A：2021 年 12 月 arXiv `cat:cs.CL` 7 篇，逐篇 `d` 中位数与区间 |
| `control_B_2026.json` | 当代参照组 B：2026 年 11 月 arXiv `cat:cs.CL` 8 篇 |
| `target.json` | 被测四份稿件的 `d` 中位数与区间 |
| `sections_empirical.json`、`sections_theory.json` | 两份英文稿逐节（≥180 词）的 `d`，用于确认没有单节越过人类上界 |
| `zh_calibration.json` | 中文模型（uer/gpt2-chinese-cluecorpussmall, 102,068,736 参数）的方向校准：自生成 +0.8630 vs CNKI 中文摘要 +3.6407，**方向与英文模型相反** |
| — | `zh_calibration.json` md5 `5fd1ab685a37322aa1f93384cae4d327` |

## 统计量

```
d(x) = log p_θ(x) − log p_θ(x̃)
x̃ = 每个 token 以 0.15 概率保留，其余按模型分布重采样
θ  = OpenAI GPT-2 124M（124,439,808 参数）
```

**方向由 `calibration.json` 实测确定：`d` 越大越像机器。** 不得引用外部论文的阈值。

## 本次结果

| 组 / 文稿 | d 中位数 | 区间 |
|:--|--:|:--|
| 校准：GPT-2 自生成 | 4.059 | — |
| 校准：2021 年人类 | 3.466 | — |
| A：2021 arXiv（7 篇） | 3.474 | [3.241, 3.663] |
| B：2026 arXiv（8 篇） | 3.109 | [2.661, 3.428] |
| 实证 EN | 2.889 | [2.819, 3.158] |
| 理论 EN | 3.018 | [2.728, 3.406] |
| 实证 ZH | 3.904 | [3.569, 4.190] |
| 理论 ZH | 3.830 | [3.436, 3.962] |

**判读：**

- **英文两份低于人类基准下界** → 按方法论规则写「检测器在该文风上失效」，**不写**「更像人」也**不写**「更像机器」。
- **中文两份不适用**：GPT-2 是纯英文模型，中文被切成 0.50 字符/token 的字节碎片，分数与英文人类基准不可比。

## 局限

中文一侧无 2022 年前的中文 cs.CL 正文可作对照，故未做校准；只用了一个检测器（Binoculars 需同族两模型、DetectLLM 回归头不随包、GPTZero 需密钥）。


## 文件的指纹

| 文件 | 字节 | md5 |
|:--|--:|:--|
| `calibration.json` | 1489 | `c727a9efec948d777cbffce4e7d210f5` |
| `control_A_pre2022.json` | 1022 | `0f8ffe026ff9d3456e57b3e54c79db2f` |
| `control_B_2026.json` | 1133 | `ab217a8b38bbf9948c2203e232d0a016` |
| `target.json` | 656 | `784b2029aecf509de8a89afeafea6c9b` |

| `calibration.json` | 1489 | `c727a9efec948d777cbffce4e7d210f5` |
| `control_A_pre2022.json` | 1022 | `0f8ffe026ff9d3456e57b3e54c79db2f` |
| `control_B_2026.json` | 1133 | `ab217a8b38bbf9948c2203e232d0a016` |
| `sections_empirical.json` | 6226 | `7fc9b2f72a30448ca58c298c70960f29` |
| `sections_theory.json` | 3416 | `821b8aaf4330b5b1ed63f212766594b8` |
| `target.json` | 656 | `784b2029aecf509de8a89afeafea6c9b` |

## 复跑

见 `AI检测自检报告.md` 第六节的四条命令。对照组语料用 arXiv API 现取，不随包。
