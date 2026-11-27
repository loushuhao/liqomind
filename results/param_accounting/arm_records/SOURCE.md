# The arms' own records of their own parameter counts

Each arm's `train.log` carries one `[CALIBER-JSON]` line, written by the trainer at startup from the
environment actually in force after `mx_build.apply_arm_env`. It records `total_params` and
`live_params` for that arm, which is the figure the paper quotes.

| file | arm | total_params | live_params |
|:--|:--|--:|--:|
| `S2_HET_V38.caliber.json` | `S2_HET_V38` (A2, het5) | 124,498,013 | 120,893,153 |

Why it is here. The dead-parameter analysis one directory up reconstructs the model from
`mx_build` and lands twelve parameters short of the arm (124,498,001). That reconstruction is what names
the dead tensors; it is not the ledger. This file is the ledger's primary record, quoted verbatim from
the arm's log on the data centre at `data-disk/VAULT_V50B/S2_HET_V38/S2_HET_V38.log`.

The rest of the line records the environment as it actually stood: 12 layers, 768 dim, 12 heads,
`ffn_h=376`, `pool=het5`, `seq=4096`, `steps=27636`, `tokens=452,788,224`, seed 42, and the md5 of each
of the seven source modules it ran. Those md5s are what §4.7's file table compares against.

md5

```
72f899dc77f33a9711f664d394439b49  S1_ISO_V42.caliber.json
3315d84f9c562a2a9fb650d12b5d3818  S2_HET_V38.caliber.json
42d1e86e5e1a17ef9493606b65195804  params_lines.txt
```

## The other two arms of the ledger

`params_lines.txt` quotes the `[params]` line each trainer printed, one per arm, taken from
`data-disk/VAULT_V50B/<arm>/<arm>.log`:

| arm | pool | total | live |
|:--|:--|--:|--:|
| `S2_HET_V38` | het5 | 124,498,013 | 120,893,153 |
| `S1_ISO_V42` | iso | 124,534,865 | 121,510,589 |
| `G1_C4_s42` | dense | 124,446,468 | 124,446,468 |

Those are the three families of §3.2, each read from the arm that produced it. `S1_ISO_V42.caliber.json`
additionally records the iso arm's configuration (`pool=iso`, `ffn_h=280`, 12 layers, 768 dim, 12 heads,
4,096 context, 27,636 steps) and the md5 of the seven modules it ran. Note that this arm's caliber line
does not carry `total_params` --- the older format omitted it --- so its ledger figure comes from the
`[params]` line, which prints both numbers.
