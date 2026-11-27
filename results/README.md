# Result tables

Twelve CSVs and four JSONL/JSON files, each traceable to a section of the paper. They are
not a replacement for the paper's tables --- they are the machine-readable form so
that a reader can re-plot without retyping, and so that
`verify/verify_paper.py` has something to recompute against.

| file | paper section | protocol | note |
|:--|:--|:--|:--|
| `five_size_ladder.csv` | §4.2 | prefix-free (dyn0) | the ladder is a one-epoch measurement |
| `het_vs_gpt2.csv` | §4.3 | prefix-free (dyn0) | margins are lower bounds; see `docs/PROTOCOL.md` |
| `protocol_effect.csv` | §E.2, §E.2 | both | the only table where dyn0 and dyn1 both appear |
| `pool_decomposition.csv` | §4.3.2 | prefix-free (dyn0) | what heterogeneity alone is worth, and the caveat that it is not a single-variable swap |
| `six_ruler_45062.csv` | §E.3 | both | one checkpoint, six rulers, two protocols; flags `old4000` as contaminated for this arm |
| `f5_results.jsonl` | Appendix F.5 | both | the constraint arms at the 2.49B endpoint, on the two clean rulers. `R+A` is measured; `R+B` and `R+C` are added when they finish |
| `six_cell_native.csv` | §E.1 | native per arm | the 3x2 order matrix scored each arm in its own protocol. The complement of §E.1's shared-protocol matrix, and the reason the paper reports both: the sign of the carry-over's effect flips between them |
| `slot_ablation.csv` | §4.6 | one row per arm | the 13 tabulated slot-replacement arms. Every `delta` is recomputed from `ce - ce(E_BASE2)` rather than copied, so the arithmetic is checkable |
| `s2_chinchilla_fourcell.csv` | §E.2 | two rows (one per ruler) | the one-epoch anchor: the Chinchilla-budget arm's four cells. Its protocol cost, 0.037 / 0.056, is the denominator for the growth multipliers in §E.2 |
| `volume_constraint_2p49B.csv` | §D.5 | four arms + derived | the volume-constraint campaign at 2.49B. Four arms, identical geometry/schedule/seed; the constrained three agree to 0.007 nats despite completely different state trajectories |
| `sparse_moe_control.csv` | §4.2.5 | one row per arm, two instruments | the three standard-MoE controls. The three CE values are not all from the same file --- the top-1 arm's is its `eval_per_1k` end point and the two top-2 arms' are their `cross_domain_4000.log` figures --- which is why §4.2.5 carries a `which file` column. |
| `two_by_two_factorial.csv` | §E.1 | four cells + four derived | the training-by-inference factorial. The three effects and the total are derived rows, so the decomposition is verifiable without redoing the algebra |
| `four_protocol_1024.csv` | §E.2 | four | six arms x four protocols. `dyn2` supplies 511 tokens from a *different* row, so the count of context matches `dyn1` and the content does not; `dyn3` supplies 511 end-of-text ids. This is what separates 'more context' from 'the right context' |

| `top3_s2_T4096.json` | Appendix D.1 | k=3, 12 layers | the live forward on S2 at 4,096 tokens: pre- and post-mask five-vectors per block, selection rates, and the non-zero slot count. Produced by `code/collapse_sim/top3_live_4090.py`. |
| `mask_top3/top3_Rp0_152000.json` | §3.6(ii) | k=3, 12 layers | the same measurement on the 152,000-step arm, which is where the 1.164% minimum quoted in §3.6(ii) comes from. |
| `metric_g_trajectory_RpB.json` | §3.5 | fifteen checkpoints | `metric.metric_g` at every surviving `R+B` checkpoint (6,006 to 152,000 steps). The softmax of these is the prior plotted in Fig. 7; the band is 1.40 to 1.45 throughout. |
| `state_gain_trajectory_RpB.json` | §4.6 | the fifteen sampled `R+B` points of the student-volume gain, cited at §4.6 as the source for the 1.77-to-1 ceiling |

| `dynval_archive/evdyn_HET700_s45062.jsonl` | §E.3 | six rulers, one arm | one record per ruler for `HET700` at step 45,062: `dyn0_ce`, `dyn1_ce` and `delta` for R1/R3/R4/arXiv/code/pedia. Every cell of §E.3's table reconciles against this file to 1e-6. |

| `eval/{arm}_eval_per_1k.jsonl` | §4.2, §4.3 | 32 evaluation points per arm | the per-1,000-step evaluation log for each of the three matched 124M arms. The last line of each is the terminal CE the paper quotes: S2 3.688281, S1 3.808645, G1 3.974068. |

Column semantics for `protocol_effect.csv`: `delta = ce_dyn0 - ce_dyn1`, so a
positive delta means the arm scores *better* with its prefix restored, i.e. the
prefix-free protocol under-rates it. The dense control's delta is negative
because it has no prefix to miss and the restored-protocol evaluation gives it
slightly more context than it was trained on.

`five_size_ladder.csv` carries two parameter columns on purpose.
`params_m_actual` (51.8 / 124.5 / 341.5 / 501.8 / 842.1) is what the paper's §4.2.1
fit uses, and it reproduces `a = 4.745, b = 0.391, R^2 = 0.969`. `params_m_nominal`
(48 / 124 / 400 / 532 / 842) is the size label used in prose; fitting *those* returns
`a = 4.712, b = 0.375`. Both are in the file because the difference is a real trap ---
this release shipped with only the nominal column for a while, and `verify_paper.py`
now checks both outcomes so the trap stays documented rather than rediscovered.

`f5_results.jsonl` is JSON lines, not CSV, because the Appendix F.5 comparison is
two rulers x two protocols x N arms and reads better keyed than wide. Each record is
`{arm, constraint, ruler, dyn0, dyn1, delta}`. `verify/verify_paper.py` recomputes the
six checks that Appendix F.5 rests on from this file.

`NA` means not measured on a clean ruler. The early-epoch rows were measured
before the clean rulers existed and only the delta band is quoted in the paper;
we do not fill those cells with an estimate.
