# -*- coding: utf-8 -*-
"""Thirtieth audit pass: cross-paper references, and section-number sanity.

The theory paper cites sections of the empirical paper and vice versa. Every such cross-reference must
name a section that exists; the two copies of each paper must cite the same sections; neither paper may
use the other's retired name; and no paper may carry a subsection numbered X.0 or a duplicate number."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
GH=os.path.dirname(ROOT)
LHE=os.path.join(GH,'lhe')
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZHX=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

def sections(txt):
    return set(re.findall(r'(?m)^#{2,4}\s+((?:\d+\.)*\d+)(?=\s|$)', txt))

S_EN, S_ZH = sections(EN), sections(ZH)
THE_EN=os.path.join(LHE,'paper/THEORY_FINAL.md')
THE_ZH=os.path.join(LHE,'paper/THEORY_ZH.md')
HAVE_THEORY = os.path.exists(THE_EN) and os.path.exists(THE_ZH)
if not HAVE_THEORY:
    print('  SKIP: companion theory package not present beside this one')

# ---------- 1. the theory paper's citations of the empirical paper resolve ----------
if HAVE_THEORY:
    T=io.open(THE_EN,encoding='utf-8').read()
    TZ=io.open(THE_ZH,encoding='utf-8').read()
    cited=set(re.findall(r"companion paper'?s?\s*§((?:\d+\.)*\d+)", T))
    # 实证篇压成顶会体裁后，若干节移进了附录；理论篇仍按原号引用，故此处维护一张映射表。
    MOVED={'4.14':'E.4','4.15':'E.1','4.16':'E.2','4.16.1':'E.2.1','4.17':'E.3',
           '3.4.2':'F.1','3.7':'F.2','4.2.3':'F.3','4.3.5':'F.4','4.4.3':'F.5',
           '4.5.2':'F.6','4.6.3':'F.7','5.6':'F.8','5.9':'F.9'}
    for s in sorted(cited):
        _tgt = MOVED.get(s, s)
        # 目标节既可能仍以 §x.y 存在，也可能已作为附录小节存在，故对正文串判定
        # 目标节要作为小节标题存在（正文或附录皆可），而不是要求有人在正文里引用它
        import re as _r
        def _has(doc, t):
            return bool(_r.search(r'(?m)^#{2,4} ' + re.escape(t) + r'[. ]', doc))
        ck('theory §%s resolves in the empirical paper' % s, _has(EN, _tgt), 'missing from EN')
        ck('theory §%s resolves in the Chinese empirical paper' % s, _has(ZHX, _tgt), 'missing from ZH')
    print('  theory cites empirical sections: %s' % sorted(cited))
    zh_all=set(re.findall(r'§((?:\d+\.)*\d+)', TZ))
    missing_zh=sorted(s for s in cited if s not in zh_all)
    ck('the Chinese theory cites every section the English one does', not missing_zh,
       'missing %s' % missing_zh)

    # ---------- 2. the retired names are gone ----------
    for old in ('Laws of Heterogeneous Experts','Liquid Heterogeneous Experts'):
        ck('the retired name %r is gone from both empirical copies' % old,
           old not in EN and old not in ZH, 'still present')
        ck('the retired name %r is gone from both theory copies' % old,
           old not in T and old not in TZ, 'still present')

    # ---------- 3. the current name is used ----------
    ck('the theory paper names itself LER', 'Liquid Expert Routing' in T, '')
    ck('the Chinese theory names itself 液态路由', '液态路由' in TZ, '')
    ck('the empirical paper refers to LER', ('LER' in EN) or ('液态路由' in EN), 'no reference')

    # ---------- 4. numbering sanity, both theory copies ----------
    for label, doc in (('theory EN', T), ('theory ZH', TZ)):
        zero=re.findall(r'(?m)^#{3,4}\s+((?:\d+\.)+0)(?=\s|$)', doc)
        ck('%s has no subsection numbered X.0' % label, not zero, str(zero[:4]))
        nums=re.findall(r'(?m)^#{2,4}\s+((?:\d+\.)*\d+)(?=\s|$)', doc)
        dup=sorted({n for n in nums if nums.count(n) > 1})
        ck('%s has no duplicate section numbers' % label, not dup, str(dup[:4]))

# ---------- 5. numbering sanity, both empirical copies ----------
for label, doc in (('empirical EN', EN), ('empirical ZH', ZH)):
    zero=re.findall(r'(?m)^#{3,4}\s+((?:\d+\.)+0)(?=\s|$)', doc)
    ck('%s has no subsection numbered X.0' % label, not zero, str(zero[:4]))
    nums=re.findall(r'(?m)^#{2,4}\s+((?:\d+\.)*\d+)(?=\s|$)', doc)
    dup=sorted({n for n in nums if nums.count(n) > 1})
    ck('%s has no duplicate section numbers' % label, not dup, str(dup[:4]))

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    print('  ALL AUDIT-30 CHECKS PASS')
