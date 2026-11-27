# Reference implementation

This directory is the **readable edition** of the code that produced the numbers in the paper. It is
mechanically derived from the archived sources (`../SNAP_V7OPT/`) by two transformations, both of which are
proved to change nothing that executes:

| step | what it does | how it is proved |
|:--|:--|:--|
| 1 | drops every `#` comment | the token stream with comments removed is byte-identical, and the AST is identical (`verify/audit/audit124.py`) |
| 2 | replaces the module docstrings with a one-line description, drops 88 function/class docstrings whose text was a dated engineering note, and strips the process markers out of 250 runtime strings (log lines, guard messages, dictionary descriptions) | the AST with docstrings excluded and marker-laden strings normalised line-wise is identical on both sides (`audit124.py`) |

**What that means:** the two trees compile to the same code. Not "runs the same on this input" — the same
abstract syntax tree. A docstring is not executed, so rewriting it cannot change a number.

## What is *not* changed

Runtime strings were edited only where they carried a process marker: the marker text was deleted and the rest
of the string, including its line breaks and indentation, was left alone. This is a change to *output*, so it is
declared here rather than hidden — but no numeric path reads these strings.

**Not yet done:** deleting the code paths the released arms never execute (the library line, the distillation
term, the volume penalty). That step cannot be proved by syntax; it has to be proved by running both trees on
the released checkpoints and comparing the numbers. Until it is done, this directory is a **cleaned** edition,
not a **pruned** one.

## The two paths

| path | entry point | what it is |
|:--|:--|:--|
| heterogeneous | `tabby8_het_train.py` → `tabby8_pool_mx.py` | the router, five distinct experts, the memory branch, the window attention |
| dense control | `gpt2_matrix.py` | matched depth and width, no router, no experts, no memory |

## Provenance

The md5s in the paper's §3.7 table are the sources **as archived at the data centre**, recorded per arm in
each arm's `caliber.json`. This directory does not claim to be those bytes; it claims to compute the same
function, and the claim is checked by `audit124.py` on every run.

## Files

`cascade_memory.py`, `cascade_memory_fast.py`, `comment_gate.py`, `gpt2_matrix.py`, `local_softmax.py`,
`mem_ts.py`, `mx_build.py`, `qrouter_v35_ext.py`, `tabby8_het_train.py`, `tabby8_iso_train.py`,
`tabby8_pool_het5.py`, `tabby8_pool_mx.py`, `tabby_matrix_run.py`.
