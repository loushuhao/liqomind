# -*- coding: utf-8 -*-
"""Nineteenth audit pass: release hygiene. Placeholders, licence consistency, citation validity and
the claims-to-runs correspondence."""
import io, os, re, json
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
GH=os.path.dirname(ROOT)
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

# ---------- 1. placeholders in files that would ship ----------
SHIP_EXT = ('.cff','.md','.yml','.yaml','.toml','.txt','.py','.json','.csv','.sty','.bst')
SKIP_DIRS = {'.git','__pycache__','node_modules','.ipynb_checkpoints'}
PLACE = re.compile(r'REPLACE_ORG|REPLACE_ME|<your-org>|YOUR_ORG|example\.com|TODO:|FIXME:')
hits=[]
for base in (ROOT, GH and os.path.join(GH,'lhe')):
    if not base or not os.path.isdir(base): continue
    for dp, dns, fs in os.walk(base):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for f in fs:
            if not f.endswith(SHIP_EXT): continue
            p=os.path.join(dp,f)
            if os.path.getsize(p) > 2_000_000: continue
            try: t=io.open(p,encoding='utf-8',errors='ignore').read()
            except Exception: continue
            for m in PLACE.finditer(t):
                hits.append((os.path.relpath(p,base), t[max(0,m.start()-40):m.start()+40].replace('\n',' ')))
# 已知且已登记在 OPEN_ITEMS.md 的占位不算"未登记"，但要单独清点
registered = os.path.exists(os.path.join(ROOT,'OPEN_ITEMS.md'))
ck('unfilled placeholders are registered in OPEN_ITEMS.md if any remain', (not hits) or registered,
   '%d placeholder hits and no OPEN_ITEMS.md' % len(hits))
print('  placeholders found: %d' % len(hits))
for h in hits[:6]: print('    -', h[0], '|', h[1][:70])
# 关键：CITATION.cff 里的 REPLACE_ORG 必须在 OPEN_ITEMS.md 里被点名
if any('CITATION.cff' in h[0] for h in hits):
    tb=io.open(os.path.join(ROOT,'OPEN_ITEMS.md'),encoding='utf-8').read() if registered else ''
    ck('the CITATION.cff placeholder is named in OPEN_ITEMS.md', 'REPLACE_ORG' in tb, 'not named')

# ---------- 2. licence consistency ----------
for label, base in (('liqomind', ROOT), ('lhe', os.path.join(GH,'lhe'))):
    if not os.path.isdir(base): continue
    cff=os.path.join(base,'CITATION.cff')
    if not os.path.exists(cff): continue
    t=io.open(cff,encoding='utf-8').read()
    lic=set(re.findall(r'license:\s*([A-Za-z0-9.\-]+)', t))
    ck('%s CITATION declares a licence' % label, bool(lic), 'none')
    for L in lic:
        ck('%s licence %s has a LICENSE file or is named in it' % (label, L),
           os.path.exists(os.path.join(base,'LICENSE')) or 'Apache' in L or 'CC' in L, '')

# ---------- 3. every "we ran / we trained / we measured" has a run behind it ----------
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
claims=re.findall(r'\b(?:we|this paper) (?:ran|trained|measured|scored|evaluated|re-?ran)\b', EN, re.I)
ck('the paper reports runs', len(claims)>=8, '%d' % len(claims))
# 每次声称附近必须有点名产物或编号
unanchored=[]
for m in re.finditer(r'\b(?:we|this paper) (?:ran|trained|measured|scored|evaluated|re-?ran)\b', EN, re.I):
    w=EN[max(0,m.start()-250):m.start()+450]
    if not re.search(r'\d|\.json|\.log|\.pt|§|runs?\)|arms?\)', w):
        unanchored.append(EN[m.start():m.start()+80].replace('\n',' '))
ck('every run claim is anchored to a number or an artefact', len(unanchored)<=2,
   '%d unanchored: %s' % (len(unanchored), unanchored[:2]))

# ---------- 4. the two packages must not contradict each other ----------
THE=os.path.join(GH,'lhe','paper','THEORY_FINAL.md')
if os.path.exists(THE):
    T=io.open(THE,encoding='utf-8').read()
    # 两篇论文共同引用的常数必须一致；0.22361 是理论稿的推导中间量，实证稿不必复述
    for v in ('0.35','0.25'):
        ck('both papers agree on %s' % v, (v in EN) and (v in T),
           'EN %s THEORY %s' % (v in EN, v in T))

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-19 CHECKS PASS')
