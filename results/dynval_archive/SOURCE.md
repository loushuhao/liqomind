# Where these three files came from, and what they are

This directory holds the working orders and verdicts that produced the `dyn2` / six-cell readings the
paper quotes. They are project records, not measurements — the numbers live in the CSVs and JSON
that the paper cites, and these files record what was asked for and what was decided.

| file | what it is | how to read it |
|:--|:--|:--|
| `VERDICT_DYN2_source.md` | the ruling that fixed `dyn=2` as a repaired-protocol condition and ordered the six arms run in one pass | an instruction, dated 2026-11-09; its claims are verified against the files it names |
| `FINAL_6CELL_REVIEW_source.md` | the review of the six-cell readings after that run | a review record; the readings it discusses are in `results/eval_carm/` |
| `F51_APPENDIX_SOURCE.md` | the appendix-F.5.1 cross-hardware replication record | a source note for Appendix F.5.1, whose numbers are re-derived by `verify/audit/audit2.py` |
| `evdyn_HET700_s45062.jsonl` | the per-step evaluation log for the HET700 arm run 45062 | a primary artefact: one JSON object per logged step, and the readings Appendix F.5.1 quotes are recomputed from it |

None of these is a primary artefact. Every number the paper takes from this line of work is traced,
in the body, to the arm files under `results/eval_carm/` and to `VAULT_RPLUS/`; the records here are
included so that a reader can see the decisions that produced those arms, not so that a reader has to
trust them.

md5

```
78558792274424f70f936627f1063028  F51_APPENDIX_SOURCE.md
8fb406a5575a391769eae00d2cde49d5  FINAL_6CELL_REVIEW_source.md
d12441e46a4f50590482e2cc2e2ea4c1  VERDICT_DYN2_source.md
c251b3024b181c861511a214648bf1d0  evdyn_HET700_s45062.jsonl
```
