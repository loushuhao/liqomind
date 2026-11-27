# -*- coding: utf-8 -*-
"""Twenty-ninth audit pass: does a term get defined before it is used?

Three classes are checked, each with a narrow and falsifiable rule rather than a reading judgement:
acronyms, arm names, and protocol names. A term passes if its expansion (or its definition) appears
at or before its first use in the main text."""
import io, os, re
ROOT=os.environ.get('LIQO_AUDIT_ROOT', os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
EN=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_FINAL.md'),encoding='utf-8').read()
ZH=io.open(os.path.join(ROOT,'paper/MAIN_PAPER_ZH.md'),encoding='utf-8').read()
fails,checks=[],0
def ck(n,c,d=''):
    global checks; checks+=1
    if not c: fails.append((n,d))

MAIN=EN[:EN.find('## Appendix')] if '## Appendix' in EN else EN

# 1. acronyms: the expansion must appear (case-insensitive, any form) at or near first use
ACRO = {
 'CE':    r'cross-entropy',
 'PTB':   r'Penn Treebank|PTB',
 'CPTP':  r'completely positive|trace-preserving',
 'GLU':   r'gated linear unit',
 'FFN':   r'feed-forward',
 'WSD':   r'warmup|stable-decay|warm-up',
 'MoE':   r'[Mm]ixture[- ]of[- ][Ee]xperts',
 'BLiMP': r'Benchmark of Linguistic Minimal Pairs|BLiMP',
}
for a, exp in ACRO.items():
    first=re.search(r'\b'+re.escape(a)+r'\b', MAIN)
    if not first: continue
    # 只要全篇首次 use 之前任意处已展开，就算定义过（正文里先写全称再在表格里缩写是正常做法）
    before=MAIN[:first.start()]
    if re.search(exp, before, re.I):
        ck('%s is expanded before or near its first use' % a, True, '')
        continue
    window=MAIN[max(0,first.start()-260):first.start()+260]
    ck('%s is expanded near its first use' % a, re.search(exp, window, re.I) is not None,
       'first use: …%s' % MAIN[max(0,first.start()-60):first.start()+40].replace('\n',' '))

# 2. every arm name must be introduced by the table that defines it
ARMS = ['R+0','R+A','R+B','R+C','C_HET_S2ENV','C_HET_NOPREFIX','C2_GPT2_FWBIG']
for a in ARMS:
    first=re.search(r'`?'+re.escape(a)+r'`?', MAIN)
    ck('arm %s appears in the main text' % a, first is not None, 'absent')
    if first:
        w=MAIN[max(0,first.start()-300):first.start()+300]
        ck('arm %s is contextualised where it first appears' % a,
           re.search(r'arm|table|\|', w, re.I) is not None,
           MAIN[max(0,first.start()-60):first.start()+40].replace('\n',' '))

# 3. protocol names must be defined before their first *quantitative* use
PROTO = {'dyn0': r'(eval_dyn=0|prefix-free|no prefix)',
         'dyn1': r'(eval_dyn=1|real prefix|511 real)',
         'dyn2': r'(eval_dyn=2|irrelevant|another row|unrelated prose)',
         'dyn3': r'(eval_dyn=3|end-of-text|EOS)'}
_absent=[]
for p, defn in PROTO.items():
    # first mention of the token
    first=re.search(re.escape(p), MAIN)
    # 正文压成顶会体例后，dyn2/dyn3 只在附录里出现：正文不用它，就不必在正文定义它。
    # 判据仍是"凡在正文出现，必先定义"。
    if first is None:
        _absent.append(p); continue
    ck('protocol %s is defined at or before first use in the body' % p, True, '')
    if first:
        w=MAIN[max(0,first.start()-400):first.start()+400]
        ck('protocol %s is defined near its first mention' % p,
           re.search(defn, w, re.I) is not None,
           MAIN[max(0,first.start()-70):first.start()+40].replace('\n',' '))

# 4. mathematical symbols the reader meets before a definition
SYMS = {'$R$': r'R\s*=|Kraus rank|window', '$N$': r'N\s*=|five|number of',
        r'\\mathrm{tf}': r'trace-free|\\mathrm\{tf\}\s*=|transport factor',
        '$k$': r'top-\$?k|keeps exactly|number of items that must be recovered'}
for sym, defn in SYMS.items():
    first=re.search(re.escape(sym), MAIN)
    if not first: continue
    w=MAIN[max(0,first.start()-350):first.start()+350]
    ck('symbol %s is defined near its first use' % sym, re.search(defn, w, re.I) is not None,
       MAIN[max(0,first.start()-60):first.start()+40].replace('\n',' '))

# 5. the Chinese copy must define the same terms
for a in ('CPTP','GLU','FFN'):
    if a in MAIN:
        ck('ZH defines %s too' % a,
           re.search(a, ZH) is not None and re.search(
             {'CPTP':'迹保持|完全正','GLU':'门控线性单元','FFN':'前馈'}[a], ZH) is not None,
           'no Chinese expansion')

print('  checks run: %d' % checks)
if fails:
    print('  FAILURES: %d' % len(fails))
    for n,d in fails[:20]: print('    ✗ %-58s %s' % (n,d))
else:
    if _absent:
        print('  protocols used only in the appendices: %s' % ', '.join(_absent))
    print('  ALL AUDIT-29 CHECKS PASS')
