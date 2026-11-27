# -*- coding: utf-8 -*-
"""Fifteenth audit pass: the citation claim ledger. Every citation in the paper must appear in the
ledger, and every ledger row that records a correction must have that correction reflected in the
paper's current text."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
LEDGER_P=os.path.join(ROOT,'results/cited_sources/CLAIM_LEDGER.md')
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

ck('the claim ledger ships', os.path.exists(LEDGER_P), str(LEDGER_P))
L=io.open(LEDGER_P,encoding='utf-8').read() if os.path.exists(LEDGER_P) else ''

cited=set(re.findall(r'@([A-Za-z0-9_:.-]+)', EN))
led=set(re.findall(r'`([A-Za-z0-9_:-]+)`', L))
missing=sorted(cited-led)
ck('every cited key appears in the ledger', not missing,
   '%d missing: %s' % (len(missing), missing[:6]))

# 记录过的两处改正，必须真的落到正文里
ck('the Megatron mis-citation is gone from the scaling-law sentence',
   '[ @shoeybi2019megatron] establish the dense scaling laws' not in EN
   and 'establish the dense scaling laws [@shoeybi2019megatron]' not in EN, '')
ck('Megatron is instead cited for model parallelism',
   'model-parallelism techniques for large models [@rajbhandari2020zero, @shoeybi2019megatron]' in EN,
   'not in the memory/parallelism sentence')
ck('the ST-MoE attribution is reworded',
   'analyse expert specialization empirically after training' in EN
   or 'analyses expert specialization empirically after training' in EN, 'old wording still present')
ck('the old ST-MoE wording is gone', 'study expert specialization post hoc' not in EN, '')

# ledger 里的 "NO — fixed" / "PARTLY — reworded" 各至少一条，且总数不超过 4（不可能是大面积问题）
n_no=len(re.findall(r'NO — fixed', L))
n_part=len(re.findall(r'PARTLY — reworded', L))
ck('the ledger records its corrections explicitly', n_no+n_part>=2, 'NO %d PARTLY %d' % (n_no,n_part))
ck('the correction count is small (a healthy bibliography)', n_no+n_part<=4, '%d' % (n_no+n_part))

print('  checks run: %d' % checks)
print('  cited keys %d ｜ ledger keys %d ｜ corrections %d' % (len(cited), len(led), n_no+n_part))
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-15 CHECKS PASS')
