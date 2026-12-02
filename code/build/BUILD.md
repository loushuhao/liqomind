# 论文构建说明（两篇 · 三件套）

> 唯一事实源：`MAIN_PAPER_FINAL.md` / `THEORY_FINAL.md`
> tex 与 pdf 由脚本生成，不要手改 tex

## 文件

| 文件 | 作用 |
|:--|:--|
| `paper/MAIN_PAPER_FINAL.md` | 主论文（**当前事实源**，随仓库走）|
| `../lhe/paper/THEORY_FINAL.md` | 理论篇（**当前事实源**，随仓库走）|
| `PAPER_MAIN/MAIN_PAPER_FINAL.md`（NAS） | 主论文的历史快照，停在修订前状态 |
| `PAPER_THEORY/THEORY_FINAL.md`（NAS） | 理论篇的历史快照，停在修订前状态 |

> **两处事实源不是同一份东西。** 2026-11 的修订全部发生在仓库内的 `paper/` 与 `lhe/paper/`，
> NAS 上的 `PAPER_MAIN/` 与 `PAPER_THEORY/` 按既定规矩**保持不动**，因此它们与仓库副本不相等，
> `final_check.sh` 会如实报出这个差异。构建请用上一行标了"当前事实源"的两份。
| `BUILD_TOOLS/refs.bib` | 两篇共享的参考文献库（33 条）|
| `BUILD_TOOLS/md2tex.py` | md → tex 转换器（数学/表格/图/引用/列表）|
| `BUILD_TOOLS/sync_refs.py` | 从 bbl 回写 md 的 References 段（保证 md 与 pdf 一致）|
| `BUILD_TOOLS/neurips_2023.sty` | NeurIPS 2023 样式 |

## 构建（三步）

```bash
export PATH="$HOME/texlive/2026/bin/universal-darwin:$PATH"
cd BUILD_TOOLS

# 1) md → tex
python3 md2tex.py ../../paper/MAIN_PAPER_FINAL.md MAIN.tex \
  "LiqoMind: A Trace-Preserving Router Beats Matched Dense Transformers" "Shuhao Lou"

# 2) 首编 + bibtex（产出 .aux/.bbl）
xelatex -interaction=nonstopmode MAIN.tex
bibtex MAIN

# 3) 用 bbl 回写 md 的 References，再从 md 重建 tex（保证 md/pdf 引用完全一致）
python3 sync_refs.py MAIN.bbl ../../paper/MAIN_PAPER_FINAL.md
python3 md2tex.py ../../paper/MAIN_PAPER_FINAL.md MAIN.tex "<title>" "Shuhao Lou"

# 4) 终编两遍
xelatex -interaction=nonstopmode MAIN.tex
xelatex -interaction=nonstopmode MAIN.tex
```

理论篇把 `MAIN` 换成 `THEORY`、路径换成 `PAPER_THEORY/THEORY_FINAL.md` 即可。

## 验收标准（每次构建必须全绿）

| 指标 | 要求 |
|:--|--:|
| `grep -cE '^!' <log>` | 0 |
| `grep -c Overfull <log>` | 0 |
| `grep -c undefined <log>` | 0 |
| 引用/条目闭合 | 引用数 = bbl 条目数，无未引用条目 |

当前状态（2026-11-12）：
- 主论文：52 页，0 错误 / 0 Overfull / 0 undefined，15 引用 ↔ 15 条目
- 理论篇：16 页，0 错误 / 0 Overfull / 0 undefined，5 引用 ↔ 5 条目

## A trap worth recording

`md2tex.py`'s image regex requires the whole `![alt](path)` on one line; a caption
wrapped across two lines is silently dropped and the figure never reaches the PDF. Three
figures were lost that way before anyone noticed, because a missing `includegraphics`
produces no LaTeX error --- only a dangling "Fig. TN" reference.

Second trap: both papers use `figs/`, and the theory paper's three file names do not
collide with the main paper's six, so a single `figs/` directory holding all nine works.
Do not `rm -rf figs` between builds; merge instead. `final_check.sh` catches the
consequence (undefined references), but only if the rebuild directory has every figure.

## The three language bands that do not transfer

`verify_language.py` applies eleven prose metrics whose reference bands come from a
370-paper corpus study. Eight of
them are meaningful for this manuscript and pass. Three are calibrated on biology prose
and are reported but not failed:

| band | measured | why it does not transfer |
|:--|--:|:--|
| word length 5.2-5.8 chars | 4.85 / 4.71 | ML vocabulary is short: `CE`, `MoE`, `tf`, `ipr`, `arm`, `run`, `step` |
| conjunctions 39-51 /1000 | 60.7 / 58.0 | the regex counts `that` and `which`, which are relative-clause markers here; excluding them gives 44.9, mid-band |
| type-token ratio 0.20-0.36 | 0.15 / 0.21 | TTR is length-dependent: the same text gives 0.358 over its first 2,000 words and 0.148 over 15,803, which is the reference corpus's median paper length |

The tool distinguishes these from a real failure (a banned word, out-of-band hedges or
transitions) and exits non-zero only for the latter. Inserting `novel` into the abstract
makes it exit 1; the shipped text exits 0.

## Figure resolution, measured rather than assumed

The Nature-style guide this project was checked against asks for \(\ge 300\) dpi for raster
figures. Measured, not assumed:

| figure | pixels | drawn at | effective dpi | gate |
|:--|--:|--:|--:|:--|
| `fig1_size_law` | 1200x750 | 4.95 in | 242 | below 300 |
| `fig2_het_vs_gpt2` | 1200x750 | 4.95 in | 242 | below 300 |
| `fig3_five_size_law` | 1200x750 | 4.95 in | 242 | below 300 |
| `fig4_snapshot_double_peak` | 1200x750 | 4.95 in | 242 | below 300 |
| `fig5_egroup_ce` | 1200x750 | 4.95 in | 242 | below 300 |
| `figF1_student_volume` | 1870x646 | 4.95 in | 378 | meets |
| `figT1`--`figT3` (companion) | 1200x750 | 4.95 in | 242 | below 300 |

The width is read from the PDF's own image-placement matrix, not from the `0.9\linewidth`
in the source. 242 dpi is above the 200 dpi floor most journals apply to raster art and
the figures are legible in print, but it is below the 300 dpi guide.

Why they were not redrawn. The generation scripts for these eight figures are not in
this repository — they were produced by tooling from an earlier phase and only the PNGs
were carried forward. Redrawing would mean reconstructing the plotting code from the
figures, which is a larger source of error than a 242-vs-300 dpi shortfall. Shrinking the
embed width to satisfy the number was also rejected: it would render every figure 20%
smaller purely to move a metric. `figF1` shows the higher resolution is achievable when the
script is present, and a future revision should regenerate the rest at that setting.

## Colour palette, measured rather than assumed

The figures were produced with matplotlib's default cycle (tab10), recovered from the
PNG pixels rather than from source:

| figure | series colours |
|:--|:--|
| `fig1_size_law` | blue `#1F77B4` (single series) |
| `fig2_het_vs_gpt2` | blue `#1F77B4`, orange `#FF7F0E` |
| `fig3_five_size_law` | green `#2CA02C` (single series) |
| `fig4_snapshot_double_peak` | red `#D62728` (single series) |
| `fig5_egroup_ce` | red `#D62728` against green `#2CA02C` |

tab10 is not a colourblind-safe categorical palette, and `fig5` uses the one pair it
collides on: red against green. In normal vision the two series are separated mainly by
hue (their luminance contrast is only 1.48:1). Under a deuteranopia simulation they
become olive `#94A127` and dark grey `#574E4E`, which do separate by lightness
(2.84:1) — so the figure remains readable, but the redundancy that should have carried
the distinction is absent.

Decision: record, do not repaint. The generation scripts for these figures are not in
this repository (the same reason the resolution is 242 dpi rather than 300). Repainting a
PNG in place would alter the pixels the paper's captions describe. `figF1` was produced
after the plotting tooling was set up, so a revision that regenerates the figures can
recolour them (Okabe–Ito `#0072B2` / `#D55E00`, plus distinct markers) at the same time as
it raises the resolution.

## The status file is generated, not written

`code/build/make_status.py` rewrites `STATUS.md` from the artefacts themselves: page counts
read out of the PDFs, abstract word counts read out of the markdown, check counts read out of
the two verification scripts by *running* them, and the ledger size read off the file. Run it
after any change and the status cannot drift from the repository, because nothing in it is
typed by hand.

That matters because this project has already had three classes of hand-maintained number go
stale during the audit --- a check count in the README, an assertion count inside the theory
paper, and a regeneration command in the README. Each was caught, and each is now gated; the
status file is the fourth, and it is generated instead of gated.
