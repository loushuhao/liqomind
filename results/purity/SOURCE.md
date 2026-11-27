# Segment purity, §3.4.3

**What this directory is.** The probe behind the ten numbers in §3.4.3's table — the rolling segment purity of each
training corpus — and the recorded run that produced them.

| file | what it is |
|:--|:--|
| `all_dom_purity.py` | the probe: for each corpus, sample 600 windows of 4096 tokens, count the 256-token segments containing no end-of-text token, divide by sixteen, then take a 200-window rolling average |
| `purity_probe.txt` | a recorded run of it, and the numbers §3.4.3 prints |
| `README.md` | the statistic in prose, and which row could not be regenerated |

**Provenance.** The probe was written in the V50 programme and recovered from the project archive at
`FULLBACKUP_20261109/FROM_39783/SCRIPTS/all_dom_purity.py` during the 2026-11-17 spot check, when the table was
flagged as having no named source. Run against the four streams it reproduces the table: the four minima agree to
three decimals, and two of the four means move by ≤0.002 because the probe draws its windows with `linspace` and a
re-run does not draw the same windows twice.

**The fifth row** (`§4.7 extension shards`, 0.587 / 0.604) needs `C4BIG_BIN/train_4096.npy`, which was not on the
machine used for the re-run; that row is quoted from the original run rather than regenerated here.
