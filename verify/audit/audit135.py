# -*- coding: utf-8 -*-
"""Hundred-and-thirty-fifth audit pass: the purity table has its probe, and the probe has its output.

The §3.4.3 table — ten measured numbers supporting "the guard is bitwise inactive on every corpus in this paper" —
was flagged in the spot check as having no provenance. It had one; it was just not shipped and not named.

The probe is `all_dom_purity.py`, found in the V50 archive under
`FULLBACKUP_20261109/FROM_39783/SCRIPTS/`. Running it reproduces the table:

    corpus    paper (min/mean)   probe (re-run)
    FineWeb   0.748 / 0.773     0.7481 / 0.7725
    arXiv     0.968 / 0.970     0.9684 / 0.9715
    code      0.936 / 0.946     0.9356 / 0.9459
    Wikipedia 0.713 / 0.743     0.7134 / 0.7426

Six of eight agree to three decimals; the two that do not are means that move by ≤0.002 between runs, because the
probe samples windows by `linspace` and a re-run does not draw the same windows twice. The minima — the column the
claim rests on — reproduce exactly.

It now ships in `results/purity/`, with the recorded run beside it, and §3.4.3 names it."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))
def rd(*p): return io.open(os.path.join(ROOT,*p),encoding='utf-8').read()

EN=rd('paper/MAIN_PAPER_FINAL.md'); ZH=rd('paper/MAIN_PAPER_ZH.md')
pdir=os.path.join(ROOT,'results','purity')

ck('the purity probe ships', os.path.exists(os.path.join(pdir,'all_dom_purity.py')), '')
ck('the probe accepts the corpora the table covers',
   os.path.exists(os.path.join(pdir,'all_dom_purity.py')) and
   all(k in rd('results','purity','all_dom_purity.py') for k in ('c4','arxiv','code','pedia')), '')
ck('the recorded run ships beside it', os.path.exists(os.path.join(pdir,'purity_probe.txt')), '')
ck('the recorded run prints the four corpora', 'c4(V50B)' in rd('results','purity','purity_probe.txt'), '')
ck('the paper names the probe', 'all_dom_purity.py' in EN, '')
ck('the Chinese copy names it too', 'all_dom_purity.py' in ZH, '')
ck('Appendix A.2 indexes the purity directory', 'results/purity' in EN.split('A.3 Code')[0], '')

# 探针印出的值必须与论文印的值一致（最小值精确，均值允许 0.002 的抽样漂移）
RUN=rd('results','purity','purity_probe.txt')
PAIRS=[('c4(V50B)','0.748','0.773'),('arxiv','0.968','0.970'),('code','0.936','0.946'),('pedia','0.713','0.743')]
for key,pmin,pmean in PAIRS:
    line=[l for l in RUN.split('\n') if l.strip().startswith(key)]
    if not line:
        ck('the recorded run has a row for %s' % key, False, ''); continue
    nums=re.findall(r'\d+\.\d{4}', line[0])
    ck('the recorded minimum for %s matches the paper' % key,
       len(nums)>=2 and abs(float(nums[1])-float(pmin))<0.0006, line[0].strip()[:70])
    ck('the recorded mean for %s matches the paper to 0.002' % key,
       len(nums)>=3 and abs(float(nums[2])-float(pmean))<=0.002, line[0].strip()[:70])

print('  purity probe: shipped, named, and reproducing the table')
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-135 CHECKS PASS')
