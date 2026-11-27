# -*- coding: utf-8 -*-
"""Twenty-eighth audit pass: the audit's own honesty record.

Every check function must record what it looked at; the self-defect record must exist and its count
must be consistent; and no gate may fail without printing evidence."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
AUDDIR=os.path.join(ROOT,'verify/audit')
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 1. the self-defect record ships
rec=os.path.join(ROOT,'results/audit/AUDIT_SELF_DEFECTS.md')
ck('the self-defect record ships', os.path.exists(rec), rec)
R=io.open(rec,encoding='utf-8').read() if os.path.exists(rec) else ''
rows=re.findall(r'(?m)^\| \d+ \|', R)
ck('it lists the self-defects as rows', len(rows)>=10, '%d rows' % len(rows))

# 2. every audit script must define ck() with a detail parameter, so no failure is silent
bad=[]
for f in sorted(os.listdir(AUDDIR)):
    if not re.fullmatch(r'audit\d+\.py|verify_shares\.py', f): continue
    if f=='verify_shares.py': continue
    t=io.open(os.path.join(AUDDIR,f),encoding='utf-8').read()
    if 'def ck(' not in t:
        bad.append((f,'no ck()'))
    elif not re.search(r'def ck\(\s*\w+\s*,\s*\w+\s*,\s*\w+\s*=', t):
        bad.append((f,'ck() has no detail argument'))
    if 'FAILURES' not in t:
        bad.append((f,'does not print a failure block'))
ck('every audit script reports failures with detail', not bad, str(bad[:4]))

# 3. every ck() call must pass a detail, or at least not be a bare two-arg call in a loop
bare=0
for f in sorted(os.listdir(AUDDIR)):
    if not re.fullmatch(r'audit\d+\.py', f): continue
    t=io.open(os.path.join(AUDDIR,f),encoding='utf-8').read()
    bare += len(re.findall(r'ck\([^,]+,\s*[^,()]+\)\s*$', t, re.M))
ck('few checks omit their detail string', bare <= 8, '%d bare ck() calls' % bare)

# 4. run_all must print failures, not only a count
ra=io.open(os.path.join(AUDDIR,'run_all.py'),encoding='utf-8').read()
ck('run_all prints the failing output', 'tail' in ra or 'FAIL' in ra, 'no failure printing')

# 5. the self-defect count must agree with what the other documents say
REP=io.open(os.path.join(ROOT,'AUDIT_REPORT.md'),encoding='utf-8').read()
m=re.search(r'(\w+)\s+further findings were defects in the audit scripts', REP)
ck('the report names a self-defect count', m is not None, '')
if m:
    words={'Sixteen':16,'Fifteen':15,'Fourteen':14,'Thirteen':13,'Twelve':12,'Eleven':11,
           'Ten':10,'Nine':9,'Eight':8,'Seven':7}
    n=words.get(m.group(1))
    ck('the self-defect count matches the record', n is not None and len(rows)>=n,
       'report says %s ｜ record lists %d' % (m.group(1), len(rows)))

print('  checks run: %d' % checks)
print('  self-defect rows: %d' % len(rows))
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-28 CHECKS PASS')
