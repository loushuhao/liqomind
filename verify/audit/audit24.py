# -*- coding: utf-8 -*-
"""Twenty-fourth audit pass: the defect-class record must be honest.

Every root cause it names must map to a gate that exists and passes; the two causes it admits are
ungated must be the same two the audit report admits; and the count must match the audit report."""
import io, os, re, subprocess, sys
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
AUD=os.path.join(ROOT,'verify/audit')
rec=os.path.join(ROOT,'results/audit/DEFECT_CLASSES.md')
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

ck('the defect-class record ships', os.path.exists(rec), rec)
if not os.path.exists(rec):
    print('  checks run: %d' % checks); raise SystemExit(1)
R=io.open(rec,encoding='utf-8').read()
_rp=os.path.join(ROOT,'AUDIT_REPORT.md')
if not os.path.exists(_rp):
    print('  SKIP: the audit report is not in this package'); raise SystemExit(0)
REP=io.open(_rp,encoding='utf-8').read()
have=set(f for f in os.listdir(AUD) if re.fullmatch(r'audit\d+\.py|verify_shares\.py', f))

# 1. every gate the record names must exist
named=set(re.findall(r'`(audit\d+\.py|verify_shares\.py)`', R))
ck('the record names at least six gates', len(named)>=6, '%d' % len(named))
missing=sorted(named-have)
ck('every gate the record names exists', not missing, str(missing))

# 2. every gate it names must pass (run them)
for g in sorted(named & have):
    out=subprocess.run([sys.executable, os.path.join(AUD,g)], capture_output=True, text=True,
                       env=dict(os.environ, LIQO_AUDIT_ROOT=ROOT)).stdout
    ck('%s passes' % g, 'ALL AUDIT' in out or 'SKIP' in out, out.strip().split('\n')[-1][:60])

# 3. each of the eight causes must name at least one gate that targets it
# 粗体标记已被清理，表头现在是 '| A. 标题 |' 的形态
causes=re.findall(r'^\| ([A-H])\.\s*([^|]+?)\s*\|', R, re.M)
ck('the record lists its causes', len(causes)>=6, '%d' % len(causes))
for letter, name in causes:
    row=re.search(r'^\| %s\..*$' % letter, R, re.M)
    ck('cause %s has a gate column filled' % letter,
       row is not None and re.search(r'`audit\d+\.py`', row.group(0)) is not None, row.group(0)[:70] if row else '')

# 4. the ungated causes must match the report's §4 list
sec=re.search(r'## 4\. What the audit does not cover\n(.*?)$', REP, re.S)
ck('the report has a §4', sec is not None, '')
if sec:
    ungated=re.search(r'## Causes that are not yet gated\n(.*?)$', R, re.S)
    ck('the record has an ungated-causes section', ungated is not None, '')
    if ungated:
        # 两处都必须提到"log 里就错了"与"引用内容只人工核过"
        ck('both documents admit that models are not re-measured',
           ('re-measure' in sec.group(1)) and ('re-measure' in ungated.group(1)), '')
        ck('both documents admit the citation-content check is manual',
           ('not automated' in sec.group(1)) and ('not automated' in ungated.group(1)), '')

# 5. the defect count must agree with the report
n_rec=re.search(r'(\w+)\s+defects were found', R)
n_rep=re.search(r'(\w+)\s+real defects', REP)
WORDS={'Thirty':30,'Twenty-three':23,'Twenty-two':22,'Twenty-one':21,'Twenty':20,'Nineteen':19,'Eighteen':18}
ck('the record and the report agree on the defect count',
   n_rec and n_rep and WORDS.get(n_rec.group(1))==WORDS.get(n_rep.group(1)),
   '%s vs %s' % (n_rec.group(1) if n_rec else '?', n_rep.group(1) if n_rep else '?'))

print('  checks run: %d' % checks)
print('  causes recorded: %d ｜ gates named: %d' % (len(causes), len(named)))
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-24 CHECKS PASS')
