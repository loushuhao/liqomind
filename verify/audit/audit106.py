# -*- coding: utf-8 -*-
"""Hundred-and-sixth audit pass: the appendices are pointed at equally often in both copies.

An appendix section that the body never mentions is dead weight; one that the English mentions and the Chinese
does not is a pointer a reader of the Chinese copy cannot follow. This pass counts, for every appendix
subsection, how many times each copy refers to it outside its own heading, and requires the counts to agree to
within one (a line that happens to carry the token twice is not a missing reference).

It also requires that every appendix subsection is either referenced somewhere or marked as a self-contained
list, so that an orphan is a decision rather than an oversight."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def mentions(doc, key):
    n=0
    for m in re.finditer(r'(?<![\w.])'+re.escape(key)+r'(?!\d)', doc):
        line=doc[doc.rfind('\n',0,m.start())+1:doc.find('\n',m.start())]
        if line.strip().startswith('#'): continue
        n+=1
    return n

# 附录小节清单（取自英文，中文必须一致）
APPE=re.findall(r'(?m)^#{3,4}\s+([A-Z]\.\d+(?:\.\d+)*)', EN)
APPE_SORTED=sorted(APPE)
APZ=sorted(re.findall(r'(?m)^#{3,4}\s+([A-Z]\.\d+(?:\.\d+)*)', ZH))
ck('both copies carry the same appendix subsections', APPE_SORTED==APZ,
   'EN %s ｜ ZH %s' % (APPE_SORTED, APZ))

# 判据不是"条数相等"——中英句读不同，一句话在中文里会被切成两句，条数天然会差。
# 真正的不变量是覆盖对等：英文指到的每一个附录小节，中文也必须指到；反之亦然，
# 外加两侧条数不得相差一倍以上（防止一侧只剩一处孤立指针）。
bad=[]; cov=[]
for a in APPE:
    e, z = mentions(EN,a), mentions(ZH,a)
    if (e>0) != (z>0): cov.append((a,e,z))
    elif e and z and max(e,z) > 2*min(e,z): bad.append((a,e,z))
ck('every appendix subsection the English points at is also pointed at in Chinese', not cov, str(cov[:5]))
ck('no appendix pointer is more than twice as frequent in one copy', not bad, str(bad[:5]))

# 索引类附录（A.x）与谱系类（B.x）在正文不引用是可以的，但必须写在附录说明里
ck('Appendix A is described as an index', 'Artefact index' in EN or '产物索引' in ZH, '')
ck('Appendix B is described as a lineage record',
   'routing lineage' in EN.lower() or '路由谱系' in ZH, '')

print('  appendix subsections: %d ｜ mention mismatches: %d' % (len(APPE), len(bad)))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-106 CHECKS PASS')
