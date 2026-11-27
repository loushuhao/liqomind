# Expert shares, recomputed from the archived tensors

Produced by `verify/audit/verify_shares.py` on the compute host (51247), where torch and the
routing archive both live. The pass SKIPs on a machine without torch, so this file is the record of
the one run that could actually recompute the twelve numbers §4.7 prints.

```
  psi_batch keys: ['real', 'imag']
  real shape (4, 4608, 5, 25) ｜ imag shape (4, 4608, 5, 25)
  weights shape (4, 4608, 5)
  expert     recomputed      paper       diff
  before 0       0.2222     0.2222     0.0000
  before 1       0.2096     0.2096     0.0000
  before 2       0.2138     0.2138     0.0000
  before 3       0.1864     0.1864     0.0000
  before 4       0.1680     0.1680     0.0000
  after  0       0.1909     0.1909     0.0000
  after  1       0.2005     0.2005     0.0000
  after  2       0.2035     0.2035     0.0000
  after  3       0.2152     0.2152     0.0000
  after  4       0.1899     0.1899     0.0000
  max/min before: recomputed 1.322  paper 1.322
  max/min after : recomputed 1.133  paper 1.133
  RESULT: ALL RECOMPUTED VALUES MATCH THE PAPER
```

Input. `results/routing_tensors/Rp0_allpoints_step152000.tar.gz`, members
`allpoints/step_152000/{psi_batch.pt,weights.pt}`; psi is complex `(4, 4608, 5, 25)` and weights is
`(4, 4608, 5)`, i.e. four batches, 4,608 tokens, five atoms, 25 Kraus components.

Result. All twelve shares and both max/min ratios match the paper to four decimals.
