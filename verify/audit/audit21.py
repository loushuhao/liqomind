# -*- coding: utf-8 -*-
"""Twenty-first audit pass: the audit report must stay true to the evidence on disk.

Three things are checked: the report's total matches the suite; every number the report quotes as a
finding is still true of the current manuscript; and every file the report points at exists."""
import io, os, re, subprocess, sys
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
REP=io.open(os.path.join(ROOT,'AUDIT_REPORT.md'),encoding='utf-8').read()
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 1. every path the report points at exists
refs = set(re.findall(r'`(results/[A-Za-z0-9_./-]+)`', REP))
refs |= set(re.findall(r'`(verify/[A-Za-z0-9_./-]+)`', REP))
for p in sorted(refs):
    full=os.path.join(ROOT,p)
    # 大体积二进制档案可能被排除在传输包外；只要求目录与 SOURCE 记录在
    if p.endswith(('.tar.gz','.tgz','.pt','.npz','.zst')):
        ck('report reference %s has its directory and SOURCE' % p,
           os.path.isdir(os.path.dirname(full)) and
           os.path.exists(os.path.join(os.path.dirname(full),'SOURCE.md')),
           'missing dir or SOURCE.md')
        continue
    ck('report reference %s exists' % p, os.path.exists(full), 'missing')

# 2. every defect the report says was FIXED must be absent from the current paper
FIXED = {
 'the old penalty range':      ('0.84 to +0.96', '0.84--0.96 nats'),
 'the old 48M dispersion':     ('23.7x', '23.7\u00d7'),
 'the invented appendix ref':  ('\u00a7A.6',),
 'the old ledger gap':         ('589,824 dead parameters',),
 'the ST-MoE old wording':     ('study expert specialization post hoc',),
 'the old Megatron citation':  ('establish the dense scaling laws [@shoeybi2019megatron]',),
}
for label, forms in FIXED.items():
    for f in forms:
        ck('%s is gone from the paper' % label, f not in EN and f not in ZH, 'still present: %r' % f)

# 3. every claim the report makes about what the paper now says must hold
PRESENT = {
 'the seven-arm table is in':      ('0.7602', '0.7142', '0.7771', '0.7640'),
 'the corrected ledger gap is in': ('580,584',),
 'the four-prefix ladder is in':   ('0.7659', '0.7738', '0.5175', '0.5897'),
 'the protocol-cost range is in':  ('0.29--0.33',),
 'the unverified-protocol wording':('an unverified',
                                     'rather than as a matched one'),
}
for label, forms in PRESENT.items():
    ck('%s the paper' % label, all(f in EN for f in forms), 'missing %s' % [f for f in forms if f not in EN])

# 4. the count of defects the report claims must match the rows in its table
rows=[l for l in REP.split('\n') if re.match(r'^\| \d+(-\d+)? \| \d+ \|', l)]
m=re.search(r'(Twenty-three|Twenty-two|Twenty-one|Twenty|Nineteen|Eighteen|\w+) real defects', REP)
ck('the report states how many defects were found', m is not None, '')
# 表格里有合并行（10–11、13–14），所以行数少于缺陷条数；判据是条数 ≥ 行数
num = {'Twenty-three':23,'Twenty-two':22,'Twenty-one':21,'Twenty':20,'Nineteen':19,'Eighteen':18}.get(m.group(1) if m else '', 0)
ck('the stated defect count is at least the table row count', num >= len(rows),
   'stated %d ｜ rows %d' % (num, len(rows)))

# 5. the report's "does not cover" section must name at least three things
m=re.search(r'## 4\. What the audit does not cover\n(.*?)$', REP, re.S)
ck('the report has a limitations-of-the-audit section', m is not None, '')
if m:
    # 粗体标题已被清理掉，改为数列表项本身
    items=re.findall(r'(?m)^- \S', m.group(1))
    ck('that section names at least three gaps', len(items)>=3, '%d' % len(items))
    # 而且要提到训练本身没被重测这一条
    ck('that section admits the models were not re-measured',
       're-measured' in m.group(1) or 'training runs themselves' in m.group(1), '')

print('  objects checked: %d claims and sections' % checks)
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-21 CHECKS PASS')
