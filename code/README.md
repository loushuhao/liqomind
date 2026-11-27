# Code

The training stack, extracted from the codebase the paper's runs used. Seven files
carry the architecture and the two trainers; the rest of that codebase is
unrelated tooling and is not shipped.

| file | lines | what it is |
|:--|--:|:--|
| `SNAP_V7OPT/tabby_matrix_run.py` | 1,143 | entry point for the het arms: argument parsing, arm selection, launch |
| `SNAP_V7OPT/tabby8_het_train.py` | 1,587 | the het trainer: CPTP router, five experts, memory branch, WSD loop, evaluation |
| `SNAP_V7OPT/gpt2_matrix.py` | 354 | entry point for the dense control; architecture fully flag-specified |
| `SNAP_V7OPT/mem_ts.py` | 515 | the memory branch's student (MemTS), the pyramid, and the three guardrails of Appendix F.3 |
| `SNAP_V7OPT/local_softmax.py` | 557 | window attention backend |
| `SNAP_V7OPT/qrouter_v35_ext.py` | 206 | the CPTP router (Kraus family, Born readout, normalisation) |
| `SNAP_V7OPT/cascade_memory_fast.py` | 10,074 | the memory cascade; large because it carries several retired variants |
| `build/` | — | the toolchain that turns `paper/*.md` into `.tex` and `.pdf` |

## Module import assumptions

`tabby_matrix_run.py` inserts two absolute paths at import time:

```python
sys.path.insert(0, 'data-disk/V608_s1d')
sys.path.insert(0, 'data-disk/V608_s1d/r8c_ro')
```

Those reflect the container layout the runs happened in. **They are the only
environment-specific lines in the shipped code.** If you are running on a different
machine, either create those two directories and point them at the modules you need,
or replace the two lines with a single `sys.path.insert(0, os.path.dirname(__file__))`.
The latter is almost certainly what you want; we deliberately did not edit it here so
that the shipped file is byte-identical to the one the reported numbers came from.

The same applies to the `MX_DATA_DIR` / `MX_OUT` defaults, which point at
`data-disk/...`: they are overridden by environment variables, and the
`launch/` scripts do exactly that.

## What is *not* edited, on purpose

The code is shipped as it ran, not cleaned up. Where a comment references an
internal note (`表见 data-disk/NOISE_RESULT.md`), the reference is left in
rather than deleted, because a reader tracing a number back should be able to see
what the author was looking at. Nothing in the shipped code depends on reading
those notes.

Two retired mechanisms are present but off by default and are **negative
results**, not features: the row-shuffle variants and the dead-zone volume penalty
(the latter is the guardrail documented as never reaching the backward pass in
Appendix F.3). They are kept so that the appendix's claims about them can be
checked against a real implementation rather than a paraphrase.

## Smol sanity check

```bash
python3 -c "import ast,sys; [ast.parse(open(f).read()) for f in sys.argv[1:]]" \
  SNAP_V7OPT/*.py && echo "all files parse"
```
