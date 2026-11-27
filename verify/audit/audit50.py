# -*- coding: utf-8 -*-
"""Fiftieth audit pass: no gate may pass by matching nothing.

A check that iterates over an empty set reports success, and that failure mode is silent --- audit49
once reported "all pass" because its sentence splitter had destroyed every number it was meant to look
at. `run_all.py` records, for each pass, whether it printed the count of objects it examined. This pass
reads that record; it does not re-run the suite (re-running everything would be quadratic and too slow
to be worth having)."""
import io, json, os
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
CUR=os.path.join(ROOT,'results/audit/CHECK_BASELINE.json')
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

if not os.path.exists(CUR):
    print('  SKIP: the per-pass record does not exist yet (run_all writes it after this pass)')
    print('  checks run: 0'); raise SystemExit(0)

rec=json.load(io.open(CUR,encoding='utf-8'))
counts=rec.get('counts',{}); evid=rec.get('evidence',{}); skipped=rec.get('skipped',{})
ck('the record carries an evidence flag per pass', bool(evid), 'missing')
ck('the record covers every pass', set(evid) == set(counts), '')

zero=[f for f,n in counts.items() if n==0 and not skipped.get(f)]
ck('no pass runs zero checks', not zero, str(zero))
silent=[f for f,e in evid.items() if not e and not skipped.get(f)]
ck('every pass prints how many objects it examined', not silent, str(silent))

print('  passes: %d ｜ with object counts: %d ｜ skipped by design: %d'
      % (len(counts), len([f for f,e in evid.items() if e]),
         len([f for f,s in skipped.items() if s])))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-50 CHECKS PASS')
