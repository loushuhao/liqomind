# -*- coding: utf-8 -*-
"""Thirty-seventh audit pass: figure integrity.

Every figure must have a caption, every caption must be cited in the text, every cited number must
exist, panel references (a)/(b) must exist in the caption, and the image file the markdown points at
must actually ship. A figure that is cited but has no file renders as a broken box, which is the one
failure mode a reader notices immediately."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# ---------- 1. captions and citations ----------
caps=set(re.findall(r'!\[Fig\.\s*([A-Z0-9.]+)\.', EN))
ck('the paper has figures', len(caps)>=6, str(sorted(caps)))
cited=set()
for m in re.finditer(r'Fig\.\s*([0-9]+|D\.1)', EN):
    cited.add(m.group(1))
ck('every caption is cited in the text', not (caps-cited), str(sorted(caps-cited)))
ck('every cited figure has a caption', not (cited-caps), str(sorted(cited-caps)))
print('  figures: %s' % sorted(caps))

# ---------- 2. the image files ship ----------
imgs=re.findall(r'!\[[^\]]*\]\(([^)]+)\)', EN)
ck('the paper embeds image paths', len(imgs)>=6, '%d' % len(imgs))
missing=[p for p in imgs if not os.path.exists(os.path.join(ROOT,'paper',p)) and not os.path.exists(os.path.join(ROOT,p))]
ck('every embedded image file exists', not missing, str(missing[:4]))
print('  embedded images: %d ｜ missing: %d' % (len(imgs), len(missing)))

# ---------- 3. panel references exist in their caption ----------
panel_refs=set(re.findall(r'Fig\.\s*([0-9]+|D\.1)([ab])', EN))
for num, pan in sorted(panel_refs):
    cap=re.search(r'!\[Fig\.\s*%s\.[^\]]*\]' % re.escape(num), EN)
    ck('Fig. %s%s is cited and its caption has panel %s' % (num, pan, pan),
       cap is not None and ('(%s)' % pan) in cap.group(0),
       'caption lacks (%s)' % pan if cap else 'no caption')

# ---------- 4. the Chinese copy cites the same figures ----------
zh_caps=set(re.findall(r'!\[图\s*([0-9A-Z.]+)', ZH)) | set(re.findall(r'图\s*([0-9]+|D\.1)', ZH))
for num in sorted(caps):
    ck('the Chinese copy carries figure %s' % num,
       re.search(r'图\s*%s' % re.escape(num), ZH) is not None, 'missing')

# ---------- 5. the companion paper's figure is named as the companion's ----------
if 'Fig. T3' in EN:
    ck('Fig. T3 is attributed to the companion paper',
       re.search(r'companion (theory )?paper[^.]{0,60}Fig\. T3', EN) is not None, 'not attributed')

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-37 CHECKS PASS')
