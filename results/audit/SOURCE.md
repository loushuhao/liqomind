# Audit-supporting records

| file | what it is |
|:--|:--|
| `DEFECT_CLASSES.md` | the twenty defects sorted by root cause, with the gate that now blocks each |

`DEFECT_CLASSES.md` is checked by `verify/audit/audit24.py`, which requires that every cause named
there maps to at least one existing audit script, that each of those scripts passes, and that the
two ungated causes are the same two `AUDIT_REPORT.md` §4 names.

## Per-file md5

| file | bytes | md5 |
|:--|--:|:--|
| `AUDIT_SELF_DEFECTS.md` | 3565 | `bfa0586e66f4d65058339d6f0f715408` |
| `CHECK_BASELINE.json` | 663 | `ea9d47f70daf49dc280c5df1d23e1915` |
| `CHECK_BASELINE_REF.json` | 663 | `ea9d47f70daf49dc280c5df1d23e1915` |
| `DEFECT_CLASSES.md` | 3653 | `a0813b247cdf8184e560852469ce83d0` |

| `CORRECTION_PAIRS.json` | the twenty-two (stale, current) pairs behind `audit67`: every correction this project made that a reader can see, with the text that must no longer appear and the text that must |
