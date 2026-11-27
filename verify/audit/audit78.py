# -*- coding: utf-8 -*-
"""Seventy-eighth audit pass: a limitation about the data is disclosed where the data is described.

"The data stream, stated in full" is a promise. It described the 110,546-row stream and said nothing about
the fact that the 2.49B stream the §4.7 arms consume is that stream **plus 17 additional shards prepared by
a different procedure** --- a fact that appeared only in §5's limitations and in §4.7's splice analysis.
A reader who took §F.1 at its word would believe the 2.49B arms trained on more of the same corpus.

This pass requires the stream's multi-segment construction to be stated in the data section itself, and requires the
claim that no one-epoch arm crosses the seam --- which is what makes the one-epoch results single-segment."""
import io,os,re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

i=EN.find('### F.1'); j=EN.find('### F.2', i)
D=EN[i:j] if i>=0 and j>i else ''
ck('the data section is found', len(D) > 1000, '%d chars' % len(D))

ck('the data section says the stream is a prefix of a longer one',
   'prefix of a longer one' in D, '')
# 这两条原先把"17 个 allenai/c4 分片"和"两段用不同流程制备"钉死，而两者都是错的：
# 真实构造是同一批 FineWeb 分片的三段，唯一差异是第 184,246 行起的 token_count ≥ 300 筛选。
ck('it states the true three-segment construction', 'three-segment' in D.replace('\n',' ') or '73,700 rows' in D.replace('\n',' '), '')
ck('it names the filter and where it begins',
   '184,246' in D and 'token_count' in D, '')
ck('it says no one-epoch arm crosses the seam', 'crosses\nthe seam' in D or 'crosses the seam' in D.replace('\n',' '), '')
ck('it points at the limitation', 'limitation v' in D, '')

zi=ZH.find('### F.1'); zj=ZH.find('### F.2', zi)
ZD=ZH[zi:zj] if zi>=0 and zj>zi else ''
# 旧判据要求中文段里出现 "17"——那是被删掉的、错误的 C4 分片数。
# 改成要求三段构造的真实标志：分片 001–003 与 ≥300 的筛选。
ck('the Chinese data section states the true three-segment construction',
   '前缀' in ZD and '184,246' in ZD and '三段' in ZD, 'ZH section %d chars' % len(ZD))
ck('the Chinese copy says no arm crosses the seam',
   '跨过' in ZD and '接缝' in ZD, '')

# 这条限制本身必须仍在 §5
ck('the limitation is still listed', 'three-segment construction' in EN, '')

print('  data section length: EN %d chars' % len(D))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-78 CHECKS PASS')
