# What is known about the one-epoch evaluation protocol

Question. The one-epoch WikiText-2 row in §4.10.3 was produced by a script that is no longer on
the data centre. Can the protocol it used be recovered?

Answer: partly. The exact `dyn` value the WikiText-2 exam passed is not recorded anywhere
reachable. What is recorded is that the *family* of evaluation scripts takes the protocol as a
parameter.

## Evidence

`EVAL_BATCH_S2_dyn0.log` is one log out of `ORDERS/EVAL_BATCH_1109_1423.tgz` on the data centre
(3.2 GB; 64 `.log`, 58 `.json`, 23 `.done`, 2 `.pt`, 2 `.out`, 0 `.py`). Its first line reads

```
[Y1] dev=cuda dyn=0
```

and the sibling result JSONs carry a `dyn` field whose observed values are:

| file | `dyn` | `nwin` | mean CE |
|:--|:--:|--:|--:|
| `S2_dyn0.json` | 0 | 1024 | 3.646535 |
| `S2_dyn1.json` | 1 | 1024 | 3.584900 |
| `S2v3_dyn0.json` | 0 | 1024 | 3.622000 |

So the parameter exists and both values were used in practice. But:

- the archive contains no script, so the code path is still unrecoverable;
- it contains no WikiText-2 material — no file matches `wt2` or `wiki`, and none carries
  the exam's 285,921-token count. Those readings are 1024-window × 4096-position evaluations,
  which is a different exam.

## What the paper therefore says

§4.10.3 reports the one-epoch row as an unverified protocol, not a matched one, and states
exactly this: the parameter exists, the value used for WikiText-2 is not recorded. That is stronger
than the earlier "the script is gone" and weaker than a claim of alignment — which is where the
evidence actually sits.

md5 of `EVAL_BATCH_S2_dyn0.log` is recorded in the release manifest with the other artefacts.

## Per-file md5

| file | bytes | md5 |
|:--|--:|:--|
| `EVAL_BATCH_S2_dyn0.log` | 6186 | `63e4a9417ecb3d92442ae4f03c7fff71` |
