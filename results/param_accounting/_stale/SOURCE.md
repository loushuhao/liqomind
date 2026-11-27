# Quarantined: a stale record, kept only so the quarantine can be explained

`deadparams_het5.STALE.json` records a build whose totals are not this arm's:

| figure | this stale JSON | `deadparams_het5.log` | the paper |
|:--|--:|--:|--:|
| het5 total | 124,498,001 | 124,498,013 | 124,498,013 |
| het5 live | 121,482,953 | 120,893,153 | 120,893,153 |
| het5 dead | 3,015,048 | 3,604,860 | 3,604,860 |
| iso live | 121,519,817 | 121,510,589 | 121,510,589 |

The `.log` beside it is the run that counts; it reproduces the arm's own `[params]` line to the digit.
The JSON was produced by a different build and was left in the directory where it could be mistaken for
the record. It was mistaken for the record --- by an audit round that then spent two passes explaining
a twelve-parameter gap that exists only in this file.

Do not cite it. If a per-tensor breakdown is needed, take it from `deadparams_het5.log`, which carries
the same 125-tensor listing alongside the totals that match the arm.

Source path. `data-disk/VAULT_V50B/S2_HET_V38/` was the arm; this JSON does not record which
command produced it, which is part of why it should not be cited.

md5

```
3b8990b9073a9701dd3e36c09a68aa16  deadparams_het5.STALE.json
```
