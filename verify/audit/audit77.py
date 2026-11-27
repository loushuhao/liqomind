# -*- coding: utf-8 -*-
"""Seventy-seventh audit pass: the two copies deliver the same four contributions.

§1 promises four contributions, "each resting on a separate experiment". The English conclusion answers all
four; the Chinese conclusion answered three and, worse, said of the fourth that the measurement *does not
exist* --- while the English said it exists and §4.7 prints it. A reader of one copy would have drawn the
opposite conclusion from a reader of the other.

This pass requires each of the four to be identifiable in both conclusions, by its own numbers."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def section(doc, start_pat, end_pat):
    i=doc.find(start_pat)
    j=doc.find(end_pat, i) if i>=0 else -1
    return doc[i:j] if i>=0 and j>i else ''

E=section(EN,'## 6. Conclusion','### 6.1')
Z=section(ZH,'## 6. 结论','### 6.1')
ck('the English conclusion is found', len(E) > 2000, '%d chars' % len(E))
ck('the Chinese conclusion is found', len(Z) > 500, '%d chars' % len(Z))

# 四条贡献，各带自己的数
CONTR={
 'size law':      (['4.112','3.632'],            ['4.112','3.632']),
 'transfer':      (['24.7','2.4'],               ['24.7','2.4']),
 # 结论里的读数已从 5.00 改为实测 4.99（与 §F.6 的 4.987/4.9966 一致），
 # 门禁跟着走 —— 它不该把"印 5.00"锁成正确。
 'routing law':   (['ipr','4.99','1.42'],        ['ipr','4.99','1.42']),
 'attribution':   (['ExConv'],                   ['ExConv']),
}
for name,(ek,zk) in CONTR.items():
    miss_e=[k for k in ek if k not in E]
    miss_z=[k for k in zk if k not in Z]
    ck('the English conclusion answers the %s' % name, not miss_e, str(miss_e))
    ck('the Chinese conclusion answers the %s' % name, not miss_z, str(miss_z))

# 明确禁止：中文不得再说"匹配步数测量不存在"（英文说它存在，§4.7 印着四格）
BAN=['匹配步数测量并不存在','已列入计划但未运行']
for b in BAN:
    ck('the Chinese conclusion does not deny the matched measurement: %r' % b, b not in Z, 'still present')
ck('the English conclusion says the matched measurement exists',
   'matched-step measurement now exists' in E or 'now exists' in E, '')
ck('the Chinese conclusion says so too', '匹配步数的测量现在已经存在' in Z, '')

# 两个结论都必须提 2.49B 的四个限定不能少
ck('the English conclusion carries the 2.49B qualifications', '152,000-step' in E, '')
ck('the Chinese conclusion carries them too', '152,000 步' in Z, '')

print('  conclusions: EN %d chars ｜ ZH %d chars ｜ four contributions checked' % (len(E), len(Z)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-77 CHECKS PASS')
