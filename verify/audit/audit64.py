# -*- coding: utf-8 -*-
"""Sixty-fourth audit pass: the dataset upload area carries dataset content, and only that.

An upload area is separable only if nothing in it belongs to the paper. This pass requires the card to be
complete about the data --- source subset, tokeniser, packing, checksums, licence --- and requires it to
contain no paper content: no architecture, no training configuration, no results. A dataset card that
mentions cross-entropy has stopped being a dataset card."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
U=os.path.join(ROOT,'hf_upload')
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

ck('the upload area exists', os.path.isdir(U), '')
CARD=os.path.join(U,'README.md')
ck('the dataset card ships', os.path.exists(CARD), '')
if os.path.exists(CARD):
    T=io.open(CARD,encoding='utf-8').read()

    # 1. 数据集该说的，必须都有
    ck('it names the source subset', 'sample/10BT' in T, '')
    ck('it names the tokeniser', 'byte-pair' in T.lower() or 'BPE' in T, '')
    ck('it gives the vocabulary and the separator id', '50,257' in T and '50,256' in T, '')
    ck('it states the packing convention (4,097 stored, 4,096 scored)',
       '4,097' in T and '4,096' in T, '')
    ck('it explains the extra column', 'before' in T and 'prefix' in T, '')
    ck('it gives both md5s', '4b91a25d66ac7d0aba6306d145704e78' in T
       and '37725bba1d7396b5195fad67ec6bb5b1' in T, '')
    ck('it states the licence and points upstream',
       re.search(r'ODC|ODbL|CC-BY', T) is not None and 'huggingface.co/datasets/HuggingFaceFW' in T, '')
    ck('it warns that repacking changes the meaning', 'repack' in T.lower(), '')
    ck('it says the two files are prefix-related', 'first 110,546 rows' in T, '')

    # 2. 论文内容一律不许出现
    FORBIDDEN={
      'cross-entropy': r'cross-entropy|\bCE\b',
      'perplexity': r'perplexity|\bPPL\b',
      'architecture / routing': r'routing|router|expert pool|atom',
      'training configuration': r'learning rate|warmup|WSD|AdamW|batch size|\bsteps\b',
      'results': r'\bnats?\b|accuracy|BLiMP|WikiText|PTB',
      'model': r'parameter|checkpoint|weights',
    }
    for name, pat in FORBIDDEN.items():
        ck('the card carries no %s' % name, re.search(pat, T, re.I) is None,
           (re.search(pat, T, re.I).group(0) if re.search(pat, T, re.I) else ''))

    # 3. 它必须自报边界
    ck('the card says what it is not', 'What is not in here' in T, '')

# 4. 上传区的清单必须与卡片一致
CHK=os.path.join(U,'checksums.txt')
ck('the upload area has a checksums file', os.path.exists(CHK), '')
if os.path.exists(CHK):
    C=io.open(CHK,encoding='utf-8').read()
    for h in ('4b91a25d66ac7d0aba6306d145704e78','37725bba1d7396b5195fad67ec6bb5b1'):
        ck('checksums.txt lists %s' % h[:8], h in C, '')
ck('the upload area declares LFS for the arrays', os.path.exists(os.path.join(U,'.gitattributes')), '')
ck('the package data README points at the upload area',
   'hf_upload' in io.open(os.path.join(ROOT,'data/README.md'),encoding='utf-8').read(), '')


# ---------- 装饰性标记：文档与代码里不许再出现 ----------
import glob
BAD_K=[]; BAD_B=[]
for pat in ('**/*.md','**/*.py','**/*.sh'):
    for f in glob.glob(os.path.join(ROOT,pat),recursive=True):
        if '/paper/' in f or '/.git/' in f: continue
        # code/SNAP_V7OPT 是被发布的证据：它必须与臂运行时逐字节相同，
        # 不为排版而改动（audit65 在守这一点）
        if '/code/SNAP_V7OPT/' in f: continue
        try: T2=io.open(f,encoding='utf-8').read()
        except Exception: continue
        if chr(0x3010) in T2 or chr(0x3011) in T2: BAD_K.append(os.path.relpath(f,ROOT))
ck('no CJK lenticular brackets in prose documents and tooling', not BAD_K, str(BAD_K[:4]))
print('  decorative markup: %d files with brackets' % len(BAD_K))

print('  upload area: %s' % sorted(f for f in os.listdir(U) if not f.startswith('.'))
      if os.path.isdir(U) else '')
print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n_,d in fails[:20]: print('    ✗ %-58s %s' % (n_,d))
else:
    print('  ALL AUDIT-64 CHECKS PASS')
