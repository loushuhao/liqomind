# LIQOMIND — LiqoMind: Strong by Construction

## Start here, in one command

```bash
bash doctor.sh
```

It detects the machine (python3, torch, GPUs and their VRAM, memory, disk), runs every gate this
machine is able to run, prints a verdict, and writes **`ENVIRONMENT_REPORT.md`**. Nothing is
downloaded, installed, or trained; one file is written.

The verdict is a tier, and every tier has a complete path through this release:

| tier | needs | what runs |
|:--|:--|:--|
| **A** | `python3` 3.8+ | `verify_package.sh`; the artefact-level audits; the file checks in `load_check.py` |
| **B** | + `numpy`, `torch` | the above, plus `load_check.py`'s tensor checks and anything that reads a checkpoint |
| **C** | + a CUDA GPU with the arm's VRAM | the above, plus `launch/launch_s2_het.sh`, `launch_s1_iso.sh`, `launch_g1_gpt2.sh` |

Add `--data DIR` to check a downloaded data directory against `data/checksums.txt`, and
`--ckpt FILE` to check a downloaded checkpoint:

```bash
bash doctor.sh --data ~/liqomind_data --ckpt liqomind_S2_het_124M.pt
```

## What is in this package, in one line each

| | |
|:--|:--|
| `bash verify_package.sh` | **start here**: the package's own gate — reference modules, equivalence record, launch scripts, result files, no GPU, no data, no manuscript. ~2 s. |
| `bash verify-numbers.sh` | recompute every number the paper prints from the artefacts here. ~30 s, `python3` only, no GPU, no data, no LaTeX — **but it reads `paper/`, so it needs the manuscript tree; in this repository it reports those gates as SKIP.** |
| `python3 verify/load_check.py --ckpt X.pt` | **check a downloaded checkpoint before trusting it**: loads it, counts the parameters, checks the router and the five-component prior against what §3.1.2 (the Kraus family) and §3.2 (the five-atom pool) claim. No GPU, no data. Prints a plain diagnosis when the file is a truncated download. |
| `REPRODUCIBILITY.md` | the artifact table: what ships, what is on the archive, what is absent |
| `MODEL_CARD.md` | the 124M arm: size, training, intended use, known limitations |
| `bash replicate-eval.sh --ckpt X.pt` | re-derive a §4.10 exam number from a released checkpoint (needs a GPU; the checkpoints are on the archive, not here) |
| `launch/` | retrain an arm from the data recipe in `data/README.md` (~9.2 h on one RTX 6000 Pro, 96 GB — the measured figure is §3.5 of the paper) |
| `results/` | 17 directories of landed artefacts, each with a `SOURCE.md` naming its origin and md5 |

## If you are going to retrain or re-score, install the runtime first

```bash
python3 -m pip install -r requirements.txt      # torch>=2.1,<3 · numpy>=1.24 · matplotlib>=3.7
```

The gates in `verify/` and `verify_package.sh` need only the standard library, so they run before you
install anything. Training, scoring, and `verify/load_check.py`'s tensor checks need torch; with torch
absent those report SKIP rather than failing.

## Two acceptance entry points

| script | what it checks | needs the manuscript |
|:--|:--|:--|
| `bash verify_package.sh` | **this package alone**: the reference modules, the equivalence record, the launch bundles, the result tables, the documents, and that no file exceeds GitHub's 100 MB limit | no |
| `bash accept.sh` | the manuscript-level gates (numbers, CSV-to-text, language metrics, audit ledgers) | **yes** — it reads `paper/`, which ships with the manuscript release and not here |

Use `verify_package.sh` in the code repository. `accept.sh` is kept for the full manuscript tree.

## Before you start: two things the scripts assume

**A Python 3 interpreter on `PATH` as `python3`.** Every gate is standard-library-only, so any 3.8+ works, but
on a machine where the interpreter is installed under a different name or lives in a conda prefix that is not
exported, `bash accept.sh` fails at the first line with `python3: command not found`. If that is your case:

```bash
export PATH=/path/to/python/bin:$PATH    # or make a `python3` symlink
bash accept.sh
```

**Copy the package whole, do not strip `*.log`.** The eight `results/**/*.log` files are *evidence*, not build
logs: two of them (`results/param_accounting/deadparams_het5.log`, `live2_dense_iso.log`) are the records the
parameter-accounting claims are checked against, and **four** readers cover them; `audit2`, `audit3`,
`audit59` and `verify_paper`. A copy made with the usual
`--exclude='*.log'` convention turns `accept.sh` red with "the measurement log ships: missing".

**No LaTeX is required.** `accept.sh` rebuilds the PDFs when a TeX toolchain is present and verifies the
sources and their conversion when it is not; the check count in `AUDIT_REPORT.md` is the full-toolchain figure
and the report gate accepts the smaller count on a machine without `xelatex` (it says so when it does).

## Five minutes, no GPU, no data

```bash
git clone <this repo> && cd liqomind
bash verify-numbers.sh
```

That recomputes every number the paper prints --- cross-entropies, margins, the three-way decomposition,
the size-law fit, the expert shares --- from the files under `results/` and `paper/`, and re-derives the
paper's arithmetic against the CSVs. `python3` and nothing else.

`bash verify-numbers.sh --sims` adds the shipped simulations. **This script verifies the paper's numbers;
it does not reproduce the experiments.** For that, see `REPRODUCIBILITY.md` --- in short: `replicate-eval.sh`
re-derives an exam from a released checkpoint (no corpus, one GPU), and `launch/` retrains an arm (corpus,
~8 h per arm).

### Verified end to end

On 2026-11-17 this was run on a rented 48 GB vGPU from a clean copy, following only this README:

```
$ bash run.sh --yes --steps 60 --data /path/to/data_c4
✓ python3 3.12.3 ｜ ✓ torch 2.3.0+cu121 (cuda available: True, devices: 1)
✓ GPU: NVIDIA vGPU-48GB, 47 GB
✓ output root: data-disk (data disk, preferred over the code directory)
[PREFLIGHT] train_md5=4b91a25d66ac7d0aba6306d145704e78 val_md5=cbb6010471a466827ed718b2b0bc0419 rows=110546
[CONFIG-ENV] arm=A2 pool=het5 dim=768 layers=12 heads=12 seq=4096 batch=4
  step     1/60 | ce=9.785 | gini=0.439 | ipr=4.83
```

**`ce=9.785 gini=0.439 ipr=4.83` is the same first step the paper's `S2_HET_V38` arm recorded**; `results/arm_logs/S2_HET_V38.log` reads
`step 1/27636 | ce=9.785 | gini=0.439 | ipr=4.83`. The paper does not print this row; the log is the artefact. The step count was cut to 60 for the test, which changes the
WSD curve; a smoke test checks the plumbing, and this is the plumbing working.

Three defects were found by doing this rather than by reading the code, and all three are fixed: an unset
`S2_HET_V38_REPRO` that killed the launcher at line 12 under `set -u`; a README that pointed `CODE_DIR` at a
tree the release no longer ships; and `MX_DATA_DIR` never being exported, so the runner looked for its shards in
the authors' directory.

## Status

Every number in this repository is measured; nothing is invented. Two things are not yet settled and both
say so where they appear: two cells are marked `pending` in the paper and are filled when their arms finish
— the projection-cap and cap-plus-spring rows of Appendix F.5, and the dense control's R4 reading at
1018,1018 steps, and two shipped tables are labelled **provisional** in `RELEASE_MANIFEST.md`
(`slot_ablation.csv` and `four_protocol_1024.csv`) because the evaluations behind them are stored on the data
centre rather than beside the arm. Provisional is not placeholder: those tables hold measured values whose
re-derivation is pending, and the manifest states which columns and why.
The gate `code/build/final_check.sh` runs the checks listed below over both repositories and exits 0 only
when all of them pass --- including a rebuild of the manuscript from the files this
repository ships.

## The claim, in three lines

1. A router that is trace-preserving by construction cannot collapse, so it
   needs no load-balancing auxiliary loss. Its five experts are functional atoms,
   not interchangeable clones.
2. At matched depth, width and parameter count, this arm is **0.48–0.81 nats
   below a dense GPT-2 control at one epoch, and 24.7% lower** WikiText-2
   perplexity, at a measured cost of 2.4 points of BLiMP accuracy.
3. At a five-times-larger budget the advantage appears to reverse. It does not:
   the evaluation protocol used everywhere in the paper removes the very prefix the
   mechanism supplies, and at that budget the prefix is worth 0.29–0.33 nats to
   this arm and nothing to the dense one, more than the reversal itself.

Line 3 is the paper's most important contribution and its least comfortable one.
It says the paper's own headline comparison was, at 2.49B, measuring the protocol.

---

## Results at a glance

| arm | pool | tokens | terminal CE (prefix-free) |
|:--|:--|--:|--:|
| S2 | `het5` — 5 functional atoms | 452.8M | 3.688281 |
| S1 | `iso` — 5 identical FFNs | 452.8M | 3.808645 |
| G1 | dense GPT-2 | 452.8M | 3.974068 |

Values in this table are the checkpoints' terminal readings at six decimal places,
which is the precision the paper quotes and the precision `verify/verify_paper.py`
reproduces; the ladder below keeps the paper's four.

The three-way decomposition is the point of the S2/S1/G1 set: holding geometry,
budget, schedule and seed fixed and changing only the expert pool (het5 → iso)
costs 0.1204 nats, while replacing the whole architecture with a dense
transformer (S2 → G1) costs 0.2858 nats. Heterogeneity carries about 42% of the
total distance to a dense baseline, on its own.

Five-size ladder (het, one epoch):

| params | 48M | 124M | 400M | 532M | 842M |
|:--|--:|--:|--:|--:|--:|
| CE | 4.1120 | 3.8804 | 3.7461 | 3.6782 | 3.6324 |

The routing law, at 842M: ipr rises with depth and the readout is forced uniform —
L25 1.42 → L26 1.00 → L27 5.00.

---

## The protocol cost curve (read this before comparing anything)

For any arm trained with a cross-window prefix, the prefix-free protocol
under-rates it. The cost is not a constant:

| steps | tokens | cost (nats) |
|--:|--:|--:|
| 27,636 | 452.8M | 0.033–0.077 |
| 66,067 | 1.08B | 0.0525 |
| 132,134 | 2.17B | 0.310–0.331 |
| 152,000 | 2.49B | 0.287–0.306 |

⇒ Re-measure the protocol cost at the budget you are comparing at. A number
measured at one epoch is the wrong number everywhere else.

And at the state bound you are running at. The 2.49B rows above are all
*unbounded-state* arms. Cap the student state at 4.0 and the same budget returns
0.075–0.096, with the arm's prefix-restored reading unchanged to within 0.008, so
most of the growth from one epoch to 2.49B belongs to the unbounded state, not to the
budget. The paper's §E.2 states this as "the protocol cost is a property of the *pair*
(protocol, state bound)"; the measurement is Appendix F.5, and the raw cells are in
[`results/f5_results.jsonl`](results/f5_results.jsonl). Full ledger in
[`docs/PROTOCOL.md`](docs/PROTOCOL.md).

---

## Reproduce — one command

```bash
bash run.sh --data /path/to/data_c4        # s2 (the paper's 124M arm) by default
```

`run.sh` is the only entry point you need. It does five things in order, and it shows you each one before the
next:

1. **Detects** the machine, python, torch and its version, every GPU with its VRAM, free disk at the output
   path, and prints what it found.
2. **Compares** that against what the arm needs, reading the requirement from `launch/arms/<arm>.meta`:
   `S2` needs ≥24 GB VRAM (the authors used 48) and writes a 1.75 GB checkpoint, so it wants ≥10 GB free.
   If the machine cannot run it, `run.sh` says which item failed and exits **before** starting anything.
3. **Shows the environment** it is about to set; the 60 variables from `launch/arms/s2_het.env`, printed.
   That file is the single source of truth: the launcher sources it too.
4. **Asks** before starting. `--yes` skips the question; `--dry-run` stops after the plan.
5. **Runs** and writes `RESOLVED_ENV.txt` beside the run: the interpreter, torch version, GPU, data path, free
   disk and step count that this particular run actually used.

```bash
bash run.sh --dry-run --data DIR     # inspect only
bash run.sh --arm s1 --data DIR      # the §4.3.2 homogeneous control
bash run.sh --arm g1 --data DIR      # the dense GPT-2 control
bash run.sh --data DIR --steps 200   # smoke test; see the warning below
```

**Where the output goes.** On a rented GPU box the directory you cloned into is usually on a small system
disk, and this arm writes a **1.75 GB** checkpoint (plus its optimizer state). Writing that to `/` fills it and
the run dies at the first save with `PytorchStreamWriter failed writing`, which is how it was found. So
`run.sh` looks for a data disk first (`data-disk`, `/mnt/data`, `/data`, `$HOME/data`),
picks the writable one with the most free space, prints which one it chose, and creates
`<that disk>/liqomind_runs/<arm>/`. Override with `--out DIR` or `OUT_ROOT=DIR`.

**A smoke test is not a result.** The WSD schedule is computed from the step count, so `--steps 200` gives a
different learning-rate curve and different losses. Use it to check the plumbing, not to compare with the paper.

---

## Reproduce — the steps run.sh takes, if you prefer to drive manually

```bash
git clone <this repo> && cd liqomind

# 1. data (see data/README.md for the packing convention and checksums)
export DATA_DIR=/path/to/data_c4      # train_4096.npy + val_4096.npy

# 2. one of the three baselines
export CODE_DIR=$PWD/code/reference      # the readable edition; the archived tree is not in this package
export OUT_DIR=/path/to/out/S2
bash launch/launch_s2_het.sh          # ≈8 h on one 48GB GPU

# 3. read the two protocols, not one
grep 'EVAL-ONLY' $OUT_DIR/train.log
grep 'DELTA'     $OUT_DIR/train.log
```

Every launch script prints a `[PREFLIGHT]` line with the data checksums and the
computed warmup steps. **If that line is missing from your log, the preflight did
not run and the result is not comparable.**

---

## Check the arithmetic

`verify/verify_paper.py` re-derives, from `results/*.csv` and the definitions, the
numbers this paper's claims rest on, ladder monotonicity and its two endpoints, the
48/400/532M margin band, the pool decomposition summing to one, the protocol-cost
curve's shape, the flagged contamination in the six-ruler table, and the
inverse-participation ratios. 1017 arithmetic checks, standard library only.

```bash
python3 verify/verify_paper.py    # exit 0 iff every assertion passes; it prints the count
```

It has already earned its place: it caught a mismatched CSV schema, a comparator
that wrongly included cross-domain rulers in a C4 comparison, and a `detail`
argument that crashed on a list. A referee running it should get `all checks pass`.

Two further gates guard the things arithmetic cannot see.

`code/build/verify_artefacts.py` checks that **every filename either paper cites
actually ships**. It exists because Appendix A once sent readers to `ehe_arm.py`,
which was nowhere on disk, and to three working documents that were never packaged.

`../lhe/verify/verify_xrefs.py` checks that every `§X.Y` reference resolves to a
heading in one paper or the other. It exists because a section heading once ended up
glued to the sentence before it, leaving six references to a section markdown never
saw as a section, and because merging two subsections orphaned a third reference.

```bash
python3 code/build/verify_artefacts.py   # exit 0 iff every cited file ships
python3 code/build/nature_style.py       # the ten enforced style metrics; six pass, four are documented misses (the eleventh indicator the skill lists is structural and is not enforced here)
python3 code/build/verify_csv_vs_paper.py  # every shipped CSV cell traces to a paper
python3 code/build/verify_numbers.py       # every decimal in docs/ and data/ traces to a paper
python3 code/build/verify_docs.py          # every decimal in the papers traces to a source
python3 verify/audit/audit124.py          # the readable edition is the same code as the archived one
python3 verify/audit/audit125.py          # every import resolves inside the package
bash code/build/final_check.sh          # runs every gate above plus the LaTeX ones
```

## What was corrected, and where

`CORRECTION_LEDGER.md` lists every correction the project recorded on the data centre and
what this paper does about each, which ones changed a printed number, and which were checked
and found not to. Five changed a number: a dense arm scored from a mid-training checkpoint
(0.21 nats), a dense arm trained on a different corpus (C4 vs FineWeb, sharing only the
110k-row prefix), the reversal claim built from those two, two rung labels (600M→532M,
1B→842M), and an implementation floor of 0.12 nats that §3.2 now reports.

## What is not done

`PLANNED_EXPERIMENTS.md` gathers every experiment this paper names as future work or records
as not-run, nine of them, cheapest first, each with the checkpoints it would use, its rough
cost and what it would settle. Nothing in it has been run, and no result in the paper depends
on any of them.

## What is not here

- Weights. Available on request; the launch scripts rebuild them.
- Corpus text. Rebuild from public FineWeb per `data/README.md`.
- The companion theory paper. It lives in its own repository; it carries the
  CPTP algebra, the window theorem and the attractor ODE, and this paper only
  cites them.

---

## Three things we got wrong, kept in the record

1. §4.7 reported a reversal as a scale result. It was a protocol result. §E.2
   corrects it, and the correction is larger than the effect it corrects.
2. The 842M gpt2 control needed gradient checkpointing and batch 2 to fit
   96 GB, so it is not quite the same memory regime as the rest of the ladder.
   Stated in the paper's limitations, not buried.
3. The 400M gpt2 comparison uses a 28-layer control against a 23-layer het
   arm, extra depth that helps the control. Stated inline.

---

## Citation

```bibtex
@misc{lou2026liqomind,
  author = {Lou, Shuhao},
  title  = {LiqoMind: A Trace-Preserving Router Beats Matched Dense Transformers},
  year   = {2026},
  note   = {Preprint}
}
```

## Licence

Text and figures: CC BY 4.0. Code: Apache-2.0. See `LICENSE`.

## One-command acceptance

```bash
bash accept.sh        # exits 0 only if every gate passes
```

`accept.sh` runs the paper's own verifier, the theory companion's, the artefact and
number-traceability gates, the shipped simulations, a placeholder scan and the pdf
presence check. It needs only `python3`; a missing LaTeX toolchain or a missing
companion repo downgrades a gate to SKIP rather than failing it, so the script is
honest about what it could and could not check.


## What ships, and what does not

`code/reference/` is the readable edition, nineteen modules (eleven the paper's own, eight that the entry point imports and the archived tree never carried), no comments, no engineering notes, three
objective branches deleted because they cannot fire on these arms, and `EQUIVALENCE.md` recording the fifteen
hashes that show it computes what the source tree computed.

**The source tree those md5s belong to does not ship.** It is the archived copy at the data centre, thirteen
modules; §3.2 of the paper records the md5 of each, and it is available on request by those md5s. The release
carries the computation, not the project's working notes.
