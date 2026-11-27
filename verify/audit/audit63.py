# -*- coding: utf-8 -*-
"""Sixty-third audit pass: the data recipe must name the subset and give the whole md5.

Two failure modes a reader hits before any training starts. First, "rebuild from FineWeb" is not a
recipe: FineWeb ships in samples, the runs used one of them, and another sample gives a different
stream. Second, a truncated md5 cannot verify anything. This pass requires both to be stated, and
requires the arithmetic of what shipping the stream would cost to be written down rather than implied."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
_D=io.open(os.path.join(ROOT,'data/README.md'),encoding='utf-8').read()
# 换行会把 "HuggingFace\nDatasets" 切成两个词，比较前必须压平（这已经是第四次栽在这上面）
D=re.sub(r'\s+', ' ', _D)
C=re.sub(r'\s+', ' ', io.open(os.path.join(ROOT,'data/checksums.txt'),encoding='utf-8').read())
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 1. 子集必须点名
ck('the recipe names the FineWeb subset', 'sample/10BT' in D, 'subset not named')
ck('the recipe warns that the subset matters', 'subset matters' in D or 'different sample' in D, '')

# 2. 完整 md5 必须给全，不能只有前缀
ck('the big stream has a full 32-hex md5',
   '37725bba1d7396b5195fad67ec6bb5b1' in D, 'only a prefix is given')
for name, h in (('train_4096.npy','4b91a25d66ac7d0aba6306d145704e78'),
                ('fineweb_4096_2490M.npy','37725bba1d7396b5195fad67ec6bb5b1')):
    ck('%s md5 is 32 hex' % name, bool(re.search(h, D+C)), '')

# 3. 前缀关系必须写明（1-epoch 流是大流的前 110,546 行）
ck('the recipe says the 1-epoch stream is a prefix of the big one',
   'first 110,546 rows' in D, 'prefix relation not stated')

# 4. 体积账必须写出来
ck('the recipe gives the byte cost of shipping each stream', '9.96 GB' in D, '')
# 主张必须是 int32 原样；uint16 只能作为退回方案出现
# int32 的主张与平台选择现在写在 data/README 的"Where the arrays actually are"
ck('the recipe ships int32 as used', 'int32' in D and 'unmodified' in D, 'int32 is not the stated format')
ck('the recipe argues for int32 over a smaller encoding',
   'not in this package' in D and 'int32' in D, '')
ck('the recipe says where the bytes go', 'HuggingFace Datasets' in D, '')
ck('the recipe names GitHub\'s file limit', '100 MB per-file limit' in D or '100 MB per file' in D, '')
ck('the recipe points at the upload area', 'hf_upload' in D, '')
ck('the sizes of both arrays are stated', '9.96 GB' in D and '1.81 GB' in D, '')

# 5. checksums.txt 与 README 不得互相矛盾
ck('the checksum file and the recipe agree on the 1-epoch md5',
   '4b91a25d66ac7d0aba6306d145704e78' in C, '')

print('  data files: %d rows in the big stream, %d in the one-epoch stream'
      % (608000, 110546))
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d_ in fails[:20]: print('    ✗ %-58s %s' % (n_,d_))
else:
    print('  ALL AUDIT-63 CHECKS PASS')
