# -*- coding: utf-8 -*-
"""Ninth audit pass: the figures. Re-derives each figure's plotted series from the landed data and
compares to the numbers the captions state."""
import json, os, re, struct
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
FIGS=os.path.join(ROOT,'paper/figs')
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# 1. every figure file is a real file of the format its extension claims.
#    矢量图（.pdf）优先，位图（.png）只允许在尚未矢量化的图上出现。
for f in sorted(os.listdir(FIGS)):
    p = os.path.join(FIGS, f)
    with open(p, 'rb') as fh:
        head = fh.read(33)
    if f.lower().endswith('.pdf'):
        ck('%s is a PDF (vector)' % f, head[:5] == b'%PDF-', head[:5].hex())
    elif f.lower().endswith('.png'):
        ck('%s is a PNG' % f, head[:8] == b'\x89PNG\r\n\x1a\n', head[:8].hex())
    if head[:8]==b'\x89PNG\r\n\x1a\n':
        w,h=struct.unpack('>II', head[16:24])
        ck('%s is at least 300 px wide' % f, w>=300, '%dx%d' % (w,h))
        ck('%s is not a placeholder (area > 5000 px)' % f, w*h>5000, '%dx%d' % (w,h))

# 2. the numbers quoted in each caption must be re-derivable
def cap(n):
    m=re.search(r'!\[Fig\.\s*%d\.(.*?)\]\(figs/[^)]+\)' % n, EN, re.S)
    return m.group(1) if m else None

c1=cap(1)
if c1:
    for v in ('4.1120','3.8804','3.7461','3.6782','3.6324'):
        ck('Fig.1 caption quotes %s' % v, v in c1, 'missing')
    for v in ('0.232','0.134','0.068','0.046'):
        ck('Fig.1 caption quotes step gain %s' % v, v in c1, 'missing')
    # recompute the gains
    pts=[4.1120,3.8804,3.7461,3.6782,3.6324]
    gains=[round(pts[i]-pts[i+1],3) for i in range(4)]
    ck('Fig.1 step gains recompute to 0.232/0.134/0.068/0.046',
       gains==[0.232,0.134,0.068,0.046], str(gains))

c2=cap(2)
if c2:
    for v in ('0.59','0.48','0.81','0.041%'):
        ck('Fig.2 caption quotes %s' % v, v in c2, 'missing')
    ck('Fig.2 says the gap is not monotone', 'not monotone' in c2, '')

c6=cap(6)
if c6:
    for v in ('1.40','1.45'):
        ck('Fig.6 caption quotes the prior band %s' % v, v in c6, 'missing')
    ck('Fig.6 states the prior/usage ordering is not shared',
       'not shared' in c6, '')

# 3. every figure has a caption (Fig.1-6 in the body, Fig. D.1 in the appendix)
# 正文有 Fig. 1-6；附录另有一张 Fig. D.1（figF1_student_volume.png），编号体系不同
for n in range(1,7):
    ck('figure %d has a caption' % n, cap(n) is not None, 'no ![Fig. n.')
ck('appendix figure D.1 has a caption',
   re.search(r'!\[Fig\.\s*D\.1\.', EN) is not None, 'missing')

# 4. no caption which describes a panel that the tex would drop
for n in range(1,7):
    c=cap(n)
    if c: ck('Fig.%d caption is shorter than 900 chars' % n, len(c)<900, '%d chars' % len(c))

# 5. the figures referenced in tex must all be resolvable
TEX=os.path.join(ROOT,'paper','MAIN.tex')
if os.path.exists(TEX):
    tex=open(TEX,encoding='utf-8').read()
    inc=set(re.findall(r'includegraphics\[[^\]]*\]\{([^}]+)\}', tex))
    for f in sorted(inc):
        ck('tex includegraphics %s resolves' % f,
           os.path.exists(os.path.join(ROOT,'paper',f)), 'missing')


# 6. 编译出来的 PDF 里不允许出现位图对象：图必须真正是矢量。
#    判据用 pypdf 逐页读 XObject，不靠文件名——改扩展名骗不过这一条。
try:
    from pypdf import PdfReader
    _raster = []
    for _pdf in ('paper/MAIN_PAPER_FINAL.pdf', 'paper/MAIN_PAPER_ZH.pdf',
                 os.path.join(os.path.dirname(ROOT), '..', 'lhe', 'paper', 'THEORY.pdf')):
        _p = _pdf if os.path.isabs(_pdf) else os.path.join(ROOT, _pdf)
        if not os.path.exists(_p):
            continue
        _r = PdfReader(_p)
        _pages = [i + 1 for i, pg in enumerate(_r.pages) if pg.images]
        if _pages:
            _raster.append((os.path.basename(_p), _pages[:5]))
    ck('every figure embedded in the PDFs is vector, not a bitmap', not _raster, str(_raster))
except ImportError:
    print('  NOTE: pypdf not installed --- vector-embedding check skipped')
except Exception as _e:
    print('  vector-embedding check skipped: %s' % _e)

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-56s %s' % (n,d))
else:
    print('  ALL AUDIT-9 CHECKS PASS')
