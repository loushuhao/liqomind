# BLiMP 67 subtasks, one protocol per arm — status at the end of round 40

## The rule

An arm is examined the way it was trained. Five of the six 2.49B heterogeneous arms are
`DYNEXP=1`: they were trained on a 511-token prefix followed by a 4,096-token window, and a BLiMP
minimal pair is nine tokens. Scoring them alone asks a question they were never trained to answer.
So:

| arms | protocol |
|:--|:--|
| `R+0`, `R+A`, `R+B`, `R+C`, `C_HET_S2ENV` (`DYNEXP=1`) | prefix-adapted — the same 511-token neutral prefix on both members of every pair, only the sentence's own positions scored |
| `C_HET_NOPREFIX` (`DYNEXP=0`), `C2_GPT2_FWBIG` (dense, no prefix branch) | standard — each sentence alone |

The two protocols are never ranked against each other.

## Results so far

Seven arms, one protocol each, all 67/67.

| arm | `DYNEXP` | protocol | macro | ckpt md5 |
|:--|:--:|:--|--:|:--|
| `R+0` | 1 | prefix-adapted | 0.783403 | `d11137caaca22ae2` |
| `R+A` | 1 | prefix-adapted | 0.782836 | `4fe8473e5afd342d` |
| `R+C` | 1 | prefix-adapted | 0.777090 | `9d5e01bf24537faf` |
| `R+B` | 1 | prefix-adapted | 0.764418 | `7a5310faf1323d1b` |
| `C_HET_S2ENV` | 1 | prefix-adapted | 0.764015 | `e4d29f8fedb4944a` |
| `C_HET_NOPREFIX` | 0 | standard | 0.760209 | `2040e3cd9a4e25a0` |
| `C2_GPT2_FWBIG` | — | standard | 0.714194 | `238fbd935f5f85d6` |

**The only clean het-against-dense comparison is the last two rows, because they are the only pair
scored under a protocol both were trained for: 0.760209 against 0.714194, a gain of 0.046 for the
heterogeneous arm.** The two `R+0`/`R+A` rows under the standard protocol (0.6495, 0.6184) are not
usable for that comparison and are reported only to show what a mismatched protocol costs.

## The four-prefix ladder

Same checkpoint, four prefixes, `R+0`:

| prefix (511 tokens) | macro |
|:--|--:|
| real WikiText-2 prose | 0.783403 |
| unrelated real prose | 0.765866 |
| none | 0.649478 |
| 511 x end-of-text | 0.517522 |

Unrelated prose recovers almost the whole gain (0.018 below the real prefix), so the effect is
real language rather than a prefix *about* the sentence. Removing the positions costs 0.117;
filling them with a language-less token costs 0.132 more than removing them. **Neither direction
is a length effect.**

`R+A` on the same ladder: real 0.782836, none 0.618388, end-of-text 0.589687. **Its
end-of-text penalty is only 0.029 against `R+0`'s 0.132**, and the unrelated-prose reading is what
decides whether that is robustness or a floor effect --- it has not landed.

## What is still running on 51247

```
<data-centre>/pfx_queue.sh     prefix protocol: R+A (in progress) → R+B → R+C → C_HET_S2ENV
<data-centre>/std_noprefix.sh  standard protocol: C_HET_NOPREFIX (transferring)
<data-centre>/g2blimp.sh       standard protocol: C2_GPT2_FWBIG  (queued, not started)
<data-centre>/pfx_queue.log    <data-centre>/std_noprefix.log    <data-centre>/blimp_pfx_*.json
```

Disk is the live risk — two 1.63 GB checkpoints can be present at once and the machine has
4.0 GB free. If it drops below 1 GB, serialise: let the prefix queue finish, then run the two
standard-protocol arms.

## What is already in the paper

- §4.10.3 rewritten for the two-protocol design, both languages, with the 0.7834 / 0.6495 / 0.6184
  table and an explicit "this is not the conventional BLiMP number".
- §3.2 carries the code-version matrix: `R+0`'s `cascade_memory_fast.py` is `8a2b576fe00f`
  while `R+A`/`R+B`/`R+C` are `7561399725b8`; `R+A`/`R+B`/`R+C` are one generation and their
  mutual ordering is clean, while "the cap is worth 0.12 nats" crosses a code version and is
  reported as an across-generation difference.
- The eight-subtask numbers are gone from both languages (0 occurrences) along with the seven
  gates that asserted them.

## What remains

1. Four prefix-adapted arms and two standard-protocol arms still to finish.
2. The seven-arm table in §4.10.3, split by protocol, once they do.
3. `results/eval_carm/blimp67/SOURCE.md` records the prefix source (WikiText-2 train, first 511
   tokens) and the four things this measurement does and does not license.

## Traps found in this run, recorded so they are not repeated

- `collect.py` reports "md5s distinct" on an empty result set — confirm the arm count is 6,
  not 0.
- `pgrep -f <script>` matches the ssh command line that started it. Twice I concluded a run was
  alive when it was not. Check the log file and the process table together.
- `verify_artefacts.py` defined a `DECLARED_OUTSIDE` table that its loop never consulted, so
  declarations made no difference. Fixed.
- A `timeout 900` written for a timing test killed a full run at 45/67.

## The perplexity cross-check, and the bug that delayed it

`<data-centre>/dynq2.sh` on 51247 runs `ptb_4096.npy` (26 rows) and `wt2_4096.npy` (70 rows) at
`eval_dyn = 1 / 2 / 3` for `R+0` and `R+A`, to see whether the BLiMP ladder — real language helps,
language-less tokens hurt more than nothing — reproduces on perplexity.

Three things went wrong before it ran, recorded so they are not repeated.

1. **The first version never exported the arm's `TABBY_*` environment.** `tabby8_het_train.py`
   builds the model from the environment, not from the checkpoint, so a default environment gives
   a different architecture (`live` 121,482,953 instead of 120,893,153) and `load_state_dict`
   raises. Six evaluations ran and printed nothing.
2. The failure was invisible because the command was `2>&1 | grep ...`, which discarded the
   traceback; the log showed only the echo markers.
3. `pgrep -f <script>` matched the ssh command line that started it, so a dead queue looked
   alive. Check the log file, not the process name.

Fixed in `dynq2.sh`: it parses the arm's `TABBY_*` variables out of `train.log` and exports
them (logging `env_exported=N`), writes each evaluation's full output to `/tmp/ev_*.txt`, and
logs the return code and any traceback rather than filtering for numbers only.

Read the results with: `grep -E 'eval_dyn=|env_exported|rc=|Error' <data-centre>/dynq2.log`.

## The perplexity cross-check: exact state and exact fix

Status: not obtained. Two driver versions ran and neither produced a number. The causes are
both mine and both are recorded here so the next attempt is one pass.

### Version 1 (`dynq.sh`)

Never exported the arm's `TABBY_*` environment. `tabby8_het_train.py` builds the model from the
environment, not the checkpoint, so a default environment gives a different architecture
(`live` 121,482,953 against the arm's 120,893,153) and `load_state_dict` raises. Six evaluations
ran, printed nothing, and the traceback was discarded by `2>&1 | grep ...`.

### Version 2 (`dynq2.sh`)

Fixed the environment (the log shows `env_exported=50`), then died at line 23:

```
<data-centre>/dynq2.sh: line 23: n2_: unbound variable
```

`OUT=/tmp/ev_$2_$n2_$dy.txt` is evaluated before `n2` is assigned inside the exam loop, and
`set -u` turns that into an immediate exit. **The environment fix worked; an ordering bug killed
the run one line later.**

### The fix, exactly

Move the `OUT=` assignment inside the `for ex` loop, after `n2=${ex%%:*}`:

```bash
for ex in ptb:26 wt2:70; do
  n2=${ex%%:*}; r=${ex##*:}
  OUT=/tmp/ev_$2_$n2_$dy.txt          # after n2 exists
  python3 tabby8_het_train.py --eval_ckpt <data-centre>/pd_$2.pt \
    --val_data_path <data-centre>/${n2}_4096.npy --eval_rows $r --eval_dyn $dy \
    --dim 768 --num_heads 12 > $OUT 2>&1
  echo "  --- $n2 dyn$dy rc=$?" >> $LOG
  grep -E 'eval_dyn=[0-9]' $OUT | tail -2 >> $LOG
  grep -iE 'Error|Traceback' $OUT | head -2 >> $LOG
done
```

### What is already in place for the retry

- `<data-centre>/ptb_4096.npy` (26 rows) and `<data-centre>/wt2_4096.npy` (70 rows) are on 51247, **the same files
  the earlier dyn0/dyn1 readings used**, so the four protocols stay comparable.
- `<data-centre>/dynq2.sh` parses the arm's `TABBY_*` variables out of `train.log` and exports them; that
  part is verified by `env_exported=50`.
- Each evaluation writes its full output to `/tmp/ev_*.txt`, so an exception can no longer be
  filtered away.
- Check for the log file to confirm a launch, not `pgrep` --- the process name matched the ssh
  command line three times in this session and reported a dead queue as alive.

### Why this item does not hold up anything else

The BLiMP results in this directory are complete and independent of it. The cross-check would only
test whether the same prefix ladder appears on perplexity; no claim in the paper depends on it.
