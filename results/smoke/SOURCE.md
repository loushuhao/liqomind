# The five-dimension micro-benchmark

A calibration run through the same measurement five times, on a fixed recipe, before an
experiment group is launched. Its purpose is narrow and worth stating plainly: **to establish
that the machines an experiment runs on are equivalent, so that a difference between arms is
not a difference between hosts.**

| file | bytes | md5 | what it is |
|:--|--:|:--|:--|
| `bc5.py` | 2,389 | `768e96afc1224068085294e47b3c69ff` | the calibration script: five dimensions, fixed shapes |
| `microbench_record.md` | 2,381 | `f1a61e1ce6997c898442ab97cb78002d` | the calibration log, 2026-10-22 |
| `MICROBENCH_THIS.json` | 185 | `4f691af5588878543b7a2875bcc3a7ed` | one machine's stamp, written at launch time |

Source: `data-disk/` on the data-centre host, copied 2026-11-14.

## The five dimensions

| dimension | tensor / loop | reported as |
|:--|:--|:--|
| D1 matmul | (2048, 2048) @ (2048, 2048) | TFLOP/s = 2N³/t |
| D2 elementwise | (4, 4608, 768), `x*2+x` | ms |
| D3 twelve GEMMs | 6 × (4, 4608, 768) @ (768, 768) | ms |
| D4 softmax | (4, 1024, 50257) over the last axis | ms |
| D5 synchronisation | 100 × `cuda.synchronize` | ms |

Shapes are fixed so that two runs are comparable; the D4 shape in particular is the vocabulary
size of the model these arms use, not a round number.

## The result that matters

Four machines, measured twice on the same day:

| machine | matmul TFLOP/s | D2 | D3 | D4 | D5 |
|:--|--:|--:|--:|--:|--:|
| A | 77.7 | 0.29 | 2.08 | 3.22 | 0.36 |
| B | 77.4 | 0.30 | 2.09 | 3.31 | 0.38 |
| C | 77.5 | 0.30 | 2.08 | 3.23 | 0.36 |
| E | 77.4 | 0.30 | 2.09 | 3.31 | 0.38 |

Spread under 3%, and the evening re-measurement of two of them agreed with the morning to
under 1%. That is what licenses putting arms on different hosts and comparing them.

## What it does not license, stated in the record itself

The log sets its own prediction against what the real runs measured, and both discrepancies are
attributed rather than explained away: micro-benchmark matmul predicts 77.4–77.9 TFLOP/s while
the training loop's own GEMMs reverse to 18.5 — because that GEMM has K = 768, not 2048; and the
per-step synchronisation cost (5.27 ms against D5's 0.36 ms) is a PyTorch-internal behaviour,
not a machine difference. **The micro-benchmark certifies the hosts are the same; it does not
predict the throughput of the training loop, and the record says so.**

## The launch-time stamp

`MICROBENCH_THIS.json` is what a machine writes about itself at launch: its GPU string, its
torch and CUDA versions, and its five numbers. That is what makes "this arm ran on an equivalent
host" checkable per arm rather than asserted once for the group.
