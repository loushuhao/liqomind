# -*- coding: utf-8 -*-
"""Fifty-ninth audit pass: the parameter ledger, read from the run that counted.

The directory holds a log and (in quarantine) a stale JSON from a different build. The log reproduces
the arm's own `[params]` line to the digit; the JSON does not. This pass reads the log, requires it to
agree with the paper, and requires the stale JSON to be out of the way with an explanation."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
PA=os.path.join(ROOT,'results/param_accounting')
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 1. 计数日志必须给出与论文逐位一致的三个人数
LOG=os.path.join(PA,'deadparams_het5.log')
ck('the counting log ships', os.path.exists(LOG), '')
ifs = {}
if os.path.exists(LOG):
    T=io.open(LOG,encoding='utf-8',errors='ignore').read()
    m=re.search(r'total=(\d+) live=(\d+).*?dead_tensors=(\d+) dead_params=(\d+)', T)
    ck('the log records total, live, dead tensors and dead params', m is not None, '')
    if m:
        for label, got, want in (('total', m.group(1), '124498013'),
                                 ('live',  m.group(2), '120893153'),
                                 ('dead params', m.group(4), '3604860')):
            ck('the log %s is %s' % (label, want), got == want, got)
        ck('the log agrees with the paper on total', '124,498,013' in EN, '')
        ck('the log agrees with the paper on live', '120,893,153' in EN, '')
        ck('the log agrees with the paper on dead params', '3,604,860' in EN, '')

# 2. iso 那条
IL=os.path.join(PA,'live2_dense_iso.log')
if os.path.exists(IL):
    T=io.open(IL,encoding='utf-8',errors='ignore').read()
    ck('the iso log records live=121510589', 'live=121510589' in T, '')
    ck('the dense log records 124446468', 'DENSE total=124446468' in T, '')

# 3. 旧 JSON 不能在主目录里冒充记录
STALE=os.path.join(PA,'deadparams_het5.json')
ck('the stale JSON is out of the main directory', not os.path.exists(STALE), 'still present')
Q=os.path.join(PA,'_stale','SOURCE.md')
ck('the quarantine is explained', os.path.exists(Q), '')
if os.path.exists(Q):
    S=io.open(Q,encoding='utf-8').read()
    ck('the quarantine says why', 'different build' in S or 'stale' in S.lower(), '')
    ck('the quarantine says not to cite it', 'Do not cite' in S, '')

# 4. SOURCE 必须指向日志而不是旧 JSON
S2=io.open(os.path.join(PA,'SOURCE.md'),encoding='utf-8').read()
ck('the SOURCE points at the log', 'deadparams_het5.log' in S2, '')
ck('the SOURCE marks the JSON as quarantined', 'quarantined' in S2, '')

# 5. 三族账本的一手记录仍在
PL=os.path.join(PA,'arm_records','params_lines.txt')
ck('the three arms\' params lines ship', os.path.exists(PL), '')
if os.path.exists(PL):
    T=io.open(PL,encoding='utf-8').read()
    for arm, tot, live in (('S2_HET_V38','124498013','120893153'),
                           ('S1_ISO_V42','124534865','121510589'),
                           ('G1_C4_s42','124446468','124446468')):
        ck('%s params line carries %s' % (arm, tot), arm in T and tot in T, '')
        ck('%s params line carries %s' % (arm, live), live in T, '')

print('  ledger source: deadparams_het5.log ｜ stale JSON quarantined ｜ arm records: 3 families')
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-59 CHECKS PASS')
