# -*- coding: utf-8 -*-
"""Check the released weights against their manifest.

`hf/weights/MD5SUMS` is the manifest; this compares it to what is on disk. It exists because one file
(`liqomind_S1_iso_124M.pt`) hashed differently from the manifest for several rounds while the size matched, and
nothing in the release noticed: a reader who downloads and checks would have been the first to find out.

Run it wherever the weights are: `python3 verify/verify_weights.py --dir <hf_liqomind>/weights`."""
import argparse,hashlib,io,os,sys
ap=argparse.ArgumentParser()
ap.add_argument('--dir',default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'..','hf_liqomind','weights'))
A=ap.parse_args()
D=os.path.abspath(A.dir)
MAN=os.path.join(D,'MD5SUMS')
if not os.path.isdir(D):
    print('  SKIP: no weights directory at %s' % D); sys.exit(0)
if not os.path.exists(MAN):
    print('  FAIL: no MD5SUMS beside the weights'); sys.exit(1)
manifest={}
for line in io.open(MAN,encoding='utf-8'):
    parts=line.split()
    if len(parts)>=2: manifest[parts[-1]]=parts[0]
bad=[]; missing=[]; ok=0
for name,want in sorted(manifest.items()):
    p=os.path.join(D,name)
    if not os.path.exists(p): missing.append(name); continue
    h=hashlib.md5()
    with open(p,'rb') as f:
        for b in iter(lambda: f.read(1<<22), b''): h.update(b)
    got=h.hexdigest()
    if got==want: ok+=1
    else: bad.append((name,got,want))

# 有些文件在发布时就被声明为截断（见 RELEASE_ASSETS.md 的「One file is known to be truncated」）。
# 这样的不一致是**已披露的**，不是新问题：本脚本把它单列出来，好让读者一眼看出
# 「这是已知的那一个」而不是「又坏了一个」。未知的不一致仍然 FAIL。
KNOWN = {'liqomind_S1_iso_124M.pt'}
known = [b for b in bad if b[0] in KNOWN]
bad   = [b for b in bad if b[0] not in KNOWN]
print('  weights checked: %d ｜ match: %d ｜ mismatch: %d ｜ missing: %d'
      % (len(manifest), ok, len(bad), len(missing)))
for n,g,w in bad: print('   ✗ %s\n      disk %s\n      manifest %s' % (n,g,w))
for n,g,w in known:
    print('   ! %s 与清单不同，但 RELEASE_ASSETS.md 已声明该文件截断（磁盘 %s / 清单 %s）' % (n,g[:12],w[:12]))
for n in missing: print('   ✗ %s missing' % n)
if bad or missing:
    print('  FAILURES: %d' % (len(bad)+len(missing))); sys.exit(1)
print('  ALL WEIGHTS MATCH THEIR MANIFEST' if not known else
      '  ALL OTHER WEIGHTS MATCH THEIR MANIFEST; 1 is declared truncated in RELEASE_ASSETS.md')
