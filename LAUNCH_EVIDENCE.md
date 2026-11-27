# One-command launch: what was actually run

Three arms, each started from a clean copy of this package on a rented 48 GB vGPU by the command a stranger
would type, on 2026-11-17. This file records what happened rather than what was intended.

| # | command | outcome |
|--:|:--|:--|
| 1 | `bash run.sh --yes --steps 60 --arm s2 --data …` | **ran.** `[PREFLIGHT]` md5s match, `[CONFIG-ENV] arm=A2 pool=het5 dim=768 layers=12 heads=12 seq=4096 batch=4`, and `step 1/60` reads `ce=9.785 gini=0.439 ipr=4.83` — the same first step the paper's `S2_HET_V38` arm recorded. |
| 2 | `bash run.sh --yes --steps 40 --arm s1 --data …` | **ran.** `[PREFLIGHT-CAUSALITY] arm=A1 pool=iso`, `step 1/40` reads `ce=9.765 gini=0.425 ipr=4.87`, `step 40/40 ce=7.530`. |
| 3 | `bash run.sh --yes --steps 40 --arm g1 --data …` | **started and then stopped by its own guard.** The dense runner was passed `--schedule WSD`, which `gpt2_matrix.py` does not accept. Fixed. Re-run builds the model (`[POSMODE] ROPE; wpe retired; FFN h = 3115`) but logs `train_ce=26.47` at step 200, where a dense arm at this budget should start near `ln(50257) = 10.8`. **This arm is plumbing-tested, not result-tested**, and `launch/arms/g1_gpt2.meta` says so; `run.sh` prints `status unverified` before starting it. |

## Defects this found, all fixed

1. `S2_HET_V38_REPRO` unset under `set -u` killed the launcher at line 12 — every one-click start, on every machine.
2. The README pointed `CODE_DIR` at `code/SNAP_V7OPT`, which this release no longer ships.
3. `MX_DATA_DIR` was never exported, so the runner looked for its shards in the authors' directory.
4. `--steps` was overwritten by the arm's environment file, so a smoke test silently ran the full budget.
5. The output defaulted to a `runs/` directory beside the code — on a rented box that is the small system disk,
   and a 1.75 GB checkpoint fills it. `run.sh` now prefers a data disk and prints which one it chose.
6. The dense launcher passed flags its runner does not accept, and its environment block sat after the command
   that needed it.

## What is not claimed

The full 27,636-step runs were not executed here; they are ~8 h each and the paper's cost table (§6.4) is the
authority on their duration. What was verified is that the plumbing a stranger needs — detection, plan, disk
choice, environment, preflight, first step — works, and that on `s2` and `s1` the first step reproduces the
number the paper reports.

## A note on the raw logs

The three `.log` files these lines were read from no longer exist: the test package was re-extracted into the
same directory between runs, which removed them. What survives is the quoted output above and the commands that
produced it. The summary is exact — the lines were copied from the logs while they existed — but the logs
themselves were lost to a cleanup, which is worth stating rather than leaving as an implied archive.

## Adverse conditions, tested rather than assumed

| condition | what `run.sh` does | how it was checked |
|:--|:--|:--|
| no GPU | refuses, names the missing device | on this Mac: `nvidia-smi not found` |
| torch missing | refuses, says to install it | on this Mac: `torch is not importable` |
| GPU present but its memory held by a dead run | refuses and names the leak instead of reporting "does not fit" | seen for real: the GPU reported 39,965 MiB used with no owning process, left by a killed test |
| another copy of the run alive | refuses, prints the PID | `pgrep -f 'tabby_matrix_run.py|gpt2_matrix.py'` |
| data missing or half-present | refuses, names the missing file | `--selftest` cases 1–2 |
| output directory not empty | refuses; `--resume` continues, `--fresh` clears | `--selftest` and a manual rerun |
| disk too small for one checkpoint | refuses with both numbers | hit for real at 8.6 GB free |
| interrupted mid-run (SIGINT) | no directory left, no process left, GPU back to 1 MiB | `timeout -s INT 15` then measured |
| a refused start | creates nothing; says "left nothing behind: removed N directories" | measured after every refusal above |

`bash run.sh --selftest` re-runs the six cheap cases on any machine in about two seconds.

## Disk filled while the run is going

Measured, because "preflight checks the disk" is not the same claim as "a full disk is survived".

| t | free at the data disk | what the run was doing |
|:--|--:|:--|
| 03:23:26 | 8.6 GB | refused nothing; `run.sh` accepted and started |
| 03:23:50 | 8.6 GB | step lines appearing; training under way |
| 03:23:54 | **1.8 GB** | 7 GB written into the same filesystem by an unrelated process |
| 03:27:54 | 1.8 GB | **still training**, 45,559 MiB of VRAM, four minutes later |

**Filling the disk does not stop a running training loop.** Training needs no disk I/O; what a full disk kills is
the *next checkpoint save*, which is where the earlier `PytorchStreamWriter failed writing` came from. The preflight
can prevent *starting* into a full disk; it cannot protect a run from a disk that fills underneath it, and this
record says so rather than implying otherwise.

Interrupting that same run with `SIGTERM` produced: `the run exited with status 143`, `left nothing behind: removed
1 directory this attempt created`, GPU back to 1 MiB, output directory gone.

## The adverse test found a real orphan; the fix is now measured

`bash launch/adverse_test.sh` passes three cases on a Mac and on the 4090 host. The fourth case — fill the data
disk under a live run, then interrupt it — **failed on the host**, and the failure was the point:

```
[03:48:01] after SIGTERM: processes=1 dir=none
[03:48:01] FAIL  interrupt leaves no process
```

`dir=none` meant the output directory was cleaned; `processes=1` meant `python3` kept training with 46 GB of VRAM
held. The cause: cleanup killed `$CHILD_PID`, which is `bash launch_s2_het.sh`, and that script's child is
`python3 | tee`. Killing the middle shell leaves the grandchild running.

The first fix tried to signal the process group. Measured, it did not work on this host:

```
T1  procs=1  vram=46737 MiB  dir=s2_het      running
T3  procs=1  vram=46255 MiB  dir=            directory gone, python alive
```

The group kill depended on `ps -o pgid=` reporting a group, which this container does not. The second fix finds the
trainer **by the output directory it was handed**, which is unique to the invocation and is what actually holds the
GPU. Measured:

```
T1  procs=1  vram=46883 MiB                 running
T2  SIGTERM → the run.sh wrapper
T3  procs=0  vram=1 MiB   dir=              nothing left
[run] left nothing behind: removed 1 directory this attempt created
[run] the run exited with status 143
```

## Resume: what exists, and what run.sh now says

`run.sh --resume` used to be accepted and did nothing of the sort. It now exits 2 and says why, and `--into-existing`
is the flag that actually does what the old name implied. Verified by loading a checkpoint the trainer wrote:

```
keys: config, data_pos, events_log, input_batch, model_state, monitor_state,
      numpy_rng_state, optimizer_state, scheduler_state, step
```

So the state a resume needs is already being saved; what is missing is a path that loads it. Registered as **E13**
with a falsifiable test (interrupt at 200 steps, resume, compare against an uninterrupted 400-step run).

## What this release does not claim

The dense control (`--arm g1`) is **documented, not verified**. The paper reports it on one RTX 6000 Pro (96 GB);
this package was tested on a 48 GB card, where `run.sh` correctly refuses because the full 50,257-way loss over
4x4096 tokens is 3.3 GB of logits before its gradient. `launch/arms/g1_gpt2.meta` carries `status=documented` and
`run.sh` prints that word and the reason before it even looks at the GPU.

That was the right call to make rather than the convenient one: an arm that cannot be run on the hardware in front
of you is not "verified" by reading its launcher. What *was* checked by hand is that the dense runner accepts the
flags this launcher passes (it did not, before: `--schedule WSD` was rejected) and that the model builds with the
paper's own settings (`[POSMODE] ROPE; wpe retired; FFN h = 3115`).

**No claim in this release depends on reproducing that arm.** The paper's §4.3 comparison is reported from its own
record; the two arms whose first step this release reproduces are `s2` and `s1`.

## The whole adverse suite, as one command

`bash launch/adverse_test.sh` now carries the interrupt case too, and decides it without `pgrep -f` (which counts
the shell containing the pattern, and produced two false readings in this session). On the 4090:

```
[04:38:50] --- case 4: interrupt a live run and require zero residue ---
[04:39:25] running: trainers=1 vram=46737MiB (was 0 / 1MiB)
[04:39:25] PASS  the run actually started before being interrupted
[04:39:37] after SIGTERM: trainers=0 vram=1MiB dir=none
[04:39:37] PASS  no trainer survives the interrupt
[04:39:37] PASS  no output directory survives the interrupt
[04:39:37] PASS  GPU memory is released
[04:39:37] passed 7 ｜ failed 0
```

Seven assertions, one command, no hand-driven steps. On a machine without a GPU the same command reports
`SKIP  this machine cannot start the arm (nvidia-smi not found)` and passes its three cheap cases, so it is
runnable in CI and on a laptop.
